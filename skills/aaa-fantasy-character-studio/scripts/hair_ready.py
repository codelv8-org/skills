"""Free-only, deterministic MeshIR v1 -> HairIR 0.3.0 scalp handoff.
No hair generation. Requires reviewed explicit mesh face and UV selection.
"""
import argparse, hashlib, json, math
from collections import Counter, defaultdict, deque
from pathlib import Path

FRAME = {'units':'m','handedness':'right','space':'head_local_rest','axes':{'x':'lateral','y':'posterior','z':'up'}}
AXES = 'Y_UP_Z_FORWARD_METERS'
REGIONS = {'frontal','temporal_left','temporal_right','superior','crown','occipital','nape'}
ROLES = {'body','head','eyes','teeth','eyebrows','eyelashes','garment','accessory','collider'}
MAX_FACES = 12000

def need(ok, msg):
    if not ok: raise ValueError(msg)

def vec(v, n):
    need(isinstance(v,(list,tuple)) and len(v)==n and all(type(x) in (int,float) and math.isfinite(x) for x in v),'invalid vector')
    return tuple(float(x) for x in v)

def sha(raw): return hashlib.sha256(raw).hexdigest()
def dump(obj): return (json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def load(path):
    need(path.stat().st_size<=100*1024*1024,'source exceeds 100 MiB')
    return json.loads(path.read_bytes())
def sub(a,b): return tuple(x-y for x,y in zip(a,b))
def dot(a,b): return sum(x*y for x,y in zip(a,b))
def cross(a,b): return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def orient(a,b,c): return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

def overlap(a,b):
    # Convex triangle separating axis: shared edge/vertex contact is permitted.
    for t in (a,b):
        for p,q in zip(t,t[1:]+t[:1]):
            d=(q[1]-p[1],p[0]-q[0]); pa=[dot(d,v) for v in a]; pb=[dot(d,v) for v in b]
            if min(max(pa),max(pb))-max(min(pa),min(pb))<=1e-12*math.hypot(*d): return False
    return True

def uv_check(uv, faces):
    grid=defaultdict(list); tested=set(); signs=set(); size=64; comparisons=0
    for i,face in enumerate(faces):
        t=[uv[v] for v in face]; area=orient(*t)
        need(abs(area)>1e-12,'degenerate attachment UV triangle'); signs.add(area>0)
        xs=[p[0] for p in t]; ys=[p[1] for p in t]
        for x in range(int(min(xs)*size),int(max(xs)*size)+1):
            for y in range(int(min(ys)*size),int(max(ys)*size)+1):
                for j in grid[x,y]:
                    key=(j,i)
                    if key in tested: continue
                    tested.add(key); comparisons+=1; need(comparisons<=3000000,'UV comparison budget exceeded')
                    need(not overlap(t,[uv[v] for v in faces[j]]),f'attachment UV overlap: {j},{i}')
                grid[x,y].append(i)
    need(len(signs)==1,'inconsistent attachment UV winding')
    return comparisons

def topology(vertices,faces):
    edges=defaultdict(list); adjacency=defaultdict(set); seen=set()
    for i,f in enumerate(faces):
        key=tuple(sorted(f)); need(key not in seen,'duplicate scalp face'); seen.add(key)
        a,b,c=[vertices[k] for k in f]; n=cross(sub(b,a),sub(c,a)); need(dot(n,n)>1e-20,'degenerate scalp face')
        for u,v in zip(f,f[1:]+f[:1]):
            edges[tuple(sorted((u,v)))].append((i,u,v))
    boundary=Counter()
    for e,uses in edges.items():
        need(len(uses)<=2,'nonmanifold scalp edge')
        if len(uses)==2:
            a,b=uses; need(a[1]==b[2] and a[2]==b[1],'inconsistent scalp face winding'); adjacency[a[0]].add(b[0]);adjacency[b[0]].add(a[0])
        else: boundary.update(e)
    need(boundary and all(v==2 for v in boundary.values()),'scalp must have regular open boundary')
    reached={0}; queue=deque([0])
    while queue:
        for j in adjacency[queue.popleft()]-reached: reached.add(j);queue.append(j)
    need(len(reached)==len(faces),'disconnected scalp faces')
    return {'boundary_edges':sum(len(v)==1 for v in edges.values()),'connected_components':1,'nonmanifold_edges':0}

def build(ir, selection, source_sha):
    need(ir.get('version')==1 and ir.get('axes')==AXES,'unsupported MeshIR axes or version')
    need(selection.get('schema_version')=='1.0.0' and selection.get('source_sha256')==source_sha,'selection source hash mismatch')
    need(selection.get('reviewed') is True and isinstance(selection.get('basis'),str) and selection['basis'].strip(),'reviewed face selection and basis required')
    need(selection.get('mode') in ('hair-ready','head-only','body-with-outfit'),'unsupported handoff mode')
    need(selection.get('anatomical_left_axis') in ('positive_x','negative_x'),'explicit anatomical left axis required')
    need(selection.get('pose')=='A_POSE','explicit A-pose required')
    need(selection.get('scope') in ('diagnostic','authored_candidate','production_candidate'),'invalid scope')
    parts=ir['parts']; ids=[p['id'] for p in parts]; need(len(ids)==len(set(ids)) and all(isinstance(i,str) and i for i in ids),'duplicate part ids')
    roles=selection['part_roles']; allowed=ROLES if selection['mode']=='body-with-outfit' else ROLES-{'garment','accessory'}
    need(set(roles)==set(ids) and all(r in allowed for r in roles.values()),'missing or prohibited part role (scalp hair excluded)')
    if selection['mode']=='head-only': need(set(roles.values())<={'head','eyes','teeth','eyebrows','eyelashes','collider'},'head-only excludes body parts')
    pid=selection['head_part']; need(pid in roles and roles[pid] in ('head','body'),'head part role invalid')
    part=next(p for p in parts if p['id']==pid); need(part.get('kind','mesh')=='mesh','explicit head mesh required; do not guess loft scalp indices')
    pos=[vec(p,3) for p in part['positions']]; origfaces=part['faces']
    selected=selection['scalp_faces']; need(0<len(selected)<=MAX_FACES,'scalp face count limit')
    need(all(type(i) is int and 0<=i<len(origfaces) for i in selected) and len(selected)==len(set(selected)),'invalid or duplicate face selection')
    joint=selection['head_joint']; world={}
    roots=0
    for bone in ir.get('joints',[]):
        need(set(bone)<={'id','parent','translation'},'only translation bind joints supported')
        parent=bone.get('parent');roots+=parent is None; need(bone['id'] not in world and (parent is None or parent in world),'invalid joint hierarchy')
        t=vec(bone['translation'],3); p=world[parent] if parent else (0,0,0); world[bone['id']]=tuple(a+b for a,b in zip(p,t))
    need(roots==1 and joint in world,'exactly one skeleton root and valid head joint required'); origin=world[joint]
    weights=part.get('weights'); need(isinstance(weights,list) and len(weights)==len(pos),'head skin weights required')
    regions=selection['face_regions']; need(set(regions)=={str(i) for i in selected} and all(r in REGIONS for r in regions.values()),'reviewed region per selected face required')
    uv_source=selection['attachment_uv_by_source_vertex']; source_ids=set(); tris=[]; face_map=[]; triangle_regions=[]
    for i in sorted(selected):
        face=origfaces[i];need(len(face) in (3,4) and len(set(face))==len(face) and all(type(j) is int and 0<=j<len(pos) for j in face),'bad source face')
        source_ids.update(face); split=[face[:3]]+([ [face[0],face[2],face[3]] ] if len(face)==4 else [])
        if len(split)==2:
            normals=[cross(sub(pos[b],pos[a]),sub(pos[c],pos[a])) for a,b,c in split];need(dot(*normals)>0,'folded source quad')
        for t in split: tris.append(t);face_map.append(i);triangle_regions.append(regions[str(i)])
    source_ids=sorted(source_ids); need(set(uv_source)=={str(i) for i in source_ids},'attachment UV must cover exact selected source vertices')
    remap={v:i for i,v in enumerate(source_ids)}; vertices=[]; uv=[]
    for i in source_ids:
        x,y,z=sub(pos[i],origin);vertices.append((x,-z,y));t=vec(uv_source[str(i)],2);need(all(0<=x<=1 for x in t),'attachment UV outside [0,1]');uv.append(t)
        need(weights[i]=={joint:1} or weights[i]=={joint:1.0},'scalp must be rigidly weighted to head in v1 adapter; blended scalp blocked')
    need(len(vertices)==len(set(vertices)),'duplicate scalp positions: explicitly resolve seams before extraction')
    faces=[tuple(remap[i] for i in t) for t in tris];stats=topology(vertices,faces);comparisons=uv_check(uv,faces)
    scalp={'coordinate_system':FRAME,'vertices_m':vertices,'triangles':faces}; raw=dump(scalp)
    char_id=selection['character_id'];need(isinstance(char_id,str) and char_id.strip(),'character id required')
    revision=selection['scalp_revision'];need(type(revision) is int and revision>0,'positive scalp revision required')
    # Row-major affine maps, inverse of one another. No rotations/scales in MeshIR v1 joint bind.
    ox,oy,oz=origin
    handoff={'schema_version':'1.0.0','character_id':char_id,'scalp_revision':revision,'scope':selection['scope'],'source_sha256':source_sha,'source_axes':AXES,'anatomical_left_axis':selection['anatomical_left_axis'],'mode':selection['mode'],'source_part':pid,'part_roles':roles,'selection_basis':selection['basis'],'pose':'A_POSE','head_joint':joint,'head_origin_body_m':origin,'body_to_head_local_row_major':[[1,0,0,-ox],[0,0,-1,oz],[0,1,0,-oy],[0,0,0,1]],'head_local_to_body_row_major':[[1,0,0,ox],[0,0,1,oy],[0,-1,0,oz],[0,0,0,1]],'scalp':{'sha256':sha(raw),'triangle_count':len(faces),'format':'triangulated_head_local_json','source':'scalp.json'},'source_vertex_indices':source_ids,'source_face_indices':face_map,'attachment_uv':uv,'triangle_regions':triangle_regions,'qa':{**stats,'scalp_vertices':len(vertices),'scalp_triangles':len(faces),'attachment_uv_overlap_pairs':0,'uv_candidate_comparisons':comparisons,'rigid_head_weights':'PASS','outward_normals_review':'NOT_TESTED','anatomical_review':'NOT_TESTED','collision':'NOT_TESTED','animated_attachment':'NOT_TESTED','hair_swap':'NOT_TESTED','production_quality':'NOT_TESTED'},'limitations':['Part roles and region selection are reviewed assertions, not semantic detection.','No hair, collision solver, native rig verification, or anatomy certification.','Rest-pose rigid head only; blended scalp and disconnected UV seams are blocked.']}
    return raw,handoff

def export(source, selection, out):
    need(source.stat().st_size<=100*1024*1024,'source exceeds 100 MiB'); data=source.read_bytes()
    raw,h=build(json.loads(data),load(selection),sha(data));out.mkdir(parents=True,exist_ok=False)
    (out/'scalp.json').write_bytes(raw);(out/'body-hair-handoff.json').write_bytes(dump(h));return h

def verify(source, selection, out):
    need(source.stat().st_size<=100*1024*1024,'source exceeds 100 MiB'); data=source.read_bytes()
    raw,h=build(json.loads(data),load(selection),sha(data))
    need((out/'scalp.json').read_bytes()==raw,'scalp bytes mismatch: rebind hair after change')
    need((out/'body-hair-handoff.json').read_bytes()==dump(h),'handoff mismatch: source or metadata changed')
    return h

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('command',choices=['export','verify']);p.add_argument('source',type=Path);p.add_argument('selection',type=Path);p.add_argument('outdir',type=Path);a=p.parse_args()
    try:
        h=(export if a.command=='export' else verify)(a.source,a.selection,a.outdir);print(json.dumps({'status':'REST_HANDOFF_PASS','scalp':h['scalp'],'qa':h['qa']},indent=2));return 0
    except (OSError,ValueError,KeyError,TypeError,IndexError) as e:print(f'BLOCKED: {e}');return 1
if __name__=='__main__':raise SystemExit(main())
