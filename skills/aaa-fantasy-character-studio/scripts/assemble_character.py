"""v3.3 restricted native Body + companion HairIR card assembly, exact GLB QA.
No groom construction, alpha atlas, hair dynamics, or continuous collision certificate.
"""
import argparse,copy,hashlib,json,math,struct,subprocess,sys,time,tempfile
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from hair_ready import need,sha,dump,load,verify
from verify_export import compare as verify_body_export
from native_mesh import GLB,mesh_part
from body_rig import read_exact,evaluate
from surface_atlas import vtk_mesh
from inspect_glb import inspect

# Exact compatible modules from Hair Groom 0.6.0; also present in installed 0.3.0.
COMPANION_BLOBS={'hair_ir.py':'8b4d5f83517f8e1e54c940d987c774abbafb4d8d','card_core.py':'a20a567f795b2de89ad76ae77a038c529b9e8664'}
ROOT_TOL=1e-6
PENETRATION_TOL=.001
MAX_GUIDES=256
MAX_POINTS=128
MAX_HAIR_TRIANGLES=60000
MAX_COLLISION_SAMPLES=2500000

def git_blob(raw): return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()

def pinned_companion(root):
    out={}
    for name,expected in COMPANION_BLOBS.items():
        p=root/'scripts'/name;need(p.is_file() and p.stat().st_size<256*1024,'missing or oversized companion module '+name);raw=p.read_bytes()
        need(git_blob(raw)==expected,'untested companion module revision: '+name);out[name]={'git_blob':expected,'sha256':sha(raw)}
    return out

def run_companion(root,script,*args):
    # Run only exact reviewed modules; no shell, external service or arbitrary addon.
    result=subprocess.run([sys.executable,'-B',str((root/'scripts'/script).resolve()),*map(str,args)],capture_output=True,text=True,timeout=90)
    need(result.returncode==0,'companion '+script+' rejected input: '+result.stderr[-1200:]+result.stdout[-500:])

def file_hashes(root):
    files=sorted(p for p in root.rglob('*') if p.is_file())
    need(0<len(files)<=128 and all(not p.is_symlink() and p.stat().st_size<=128*1024*1024 for p in files) and sum(p.stat().st_size for p in files)<=256*1024*1024,'master file budget or symlink')
    return {p.relative_to(root).as_posix():sha(p.read_bytes()) for p in files}

def read_master(root):
    manifest=file_hashes(root); h=verify(root/'body.meshir.json',root/'scalp-selection.json',root/'scalp');q=load(root/'qa.json')
    need(q.get('runtime_glb_sha256')==manifest['body.glb'],'body GLB does not match v3.2 QA');need(q.get('scalp_sha256')==h['scalp']['sha256'],'body QA scalp hash mismatch')
    v=verify_body_export(root/'body.meshir.json',root/'scalp-selection.json',root/'scalp',root/'body.glb');need(v['status']=='PASS','body export gate')
    b=read_exact(root/'body.glb');need(h['head_joint'] in b['names'] and len(b['tracks'])>0,'expected animated head rig');need(len(b['tracks'])<=8,'animation budget')
    s=load(root/'scalp/scalp.json');return manifest,h,b,s

def read_hair_contract(path,h):
    need(path.stat().st_size<=8*1024*1024,'HairIR byte budget'); ir=load(path)
    need(ir.get('schema_version')=='0.3.0' and ir.get('scalp')==h['scalp'],'stale/mismatched scalp descriptor; explicit rebind required')
    guides=ir['guides'];need(0<len(guides)<=MAX_GUIDES,'guide count budget')
    nv=nt=0
    for g in guides:
        p=g['points_m'];c=g['card_profile'];n=c.get('cross_segments',2)
        need(2<=len(p)<=MAX_POINTS and type(n) is int and n in (2,4,6,8),'require bounded guides and even cross segments')
        need(c.get('bow',.15)==0,'zero-bow cards required for exact center-root correspondence in this adapter')
        need(g['root_binding']['kind'] in ('scalp_barycentric','tie'),'unverified root blocked')
        need(all(len(row)==3 and all(type(x) in (int,float) and math.isfinite(x) and abs(x)<=2 for x in row) for row in p),'nonfinite or out-of-budget points')
        nv+=len(p)*(n+1);nt+=(len(p)-1)*n*2
    need(nt<=MAX_HAIR_TRIANGLES and nv<=MAX_HAIR_TRIANGLES,'hair geometry budget');return ir

def binding_record(h,groom):
    return {'schema_version':'1.0.0','character_id':h['character_id'],'scalp_revision':h['scalp_revision'],'scalp_sha256':h['scalp']['sha256'],'head_joint':h['head_joint'],'hairir_sha256':sha(groom.read_bytes())}

def binding_check(h,groom,binding):
    need(binding.is_file() and binding.stat().st_size<=4096,'explicit groom binding manifest required')
    need(load(binding)==binding_record(h,groom),'stale groom binding manifest; review and explicitly rebind')

def prepare_binding(master,groom,companion,out):
    need(not out.exists() and not out.resolve().is_relative_to(master.resolve()),'binding output must be new and outside master')
    pinned_companion(companion);_,h,_,_=read_master(master);read_hair_contract(groom,h)
    with tempfile.TemporaryDirectory() as tmp:
        report=Path(tmp)/'root-check.json';run_companion(companion,'hair_ir.py','verify-bindings',groom,master/'scalp/scalp.json','--output',report);need(load(report)['status']=='PASS','root binding not verified')
    out.write_bytes(dump(binding_record(h,groom)))

def card_layout(ir,mesh):
    """Confirm exact guide order and row layout from companion compiler; return root/tie indices."""
    v=np.array(mesh['vertices'],float);t=np.array(mesh['triangles'],int);uv=np.array(mesh['uv'],float)
    need(v.ndim==2 and v.shape[1]==3 and np.isfinite(v).all(),'invalid companion vertices');need(t.ndim==2 and t.shape[1]==3 and t.min()>=0 and t.max()<len(v),'invalid companion indices');need(uv.shape==(len(v),2) and np.isfinite(uv).all() and np.all((uv>=0)&(uv<=1)),'invalid companion UV')
    need(len(mesh['groups'])==len(ir['guides']),'guide/group count mismatch');offset=tri_offset=0;root={};end={}
    for g,group in zip(ir['guides'],mesh['groups']):
        n=g['card_profile'].get('cross_segments',2);p=np.array(g['points_m']);count=(len(p)-1)*n*2
        need(group['id']==g['id'] and group['region']==g['region'] and group['triangle_start']==tri_offset and group['triangle_count']==count,'companion group mismatch')
        rows=offset+np.arange(len(p))*(n+1)+n//2;need(rows[-1]<len(v),'companion row range');need(np.max(np.linalg.norm(v[rows]-p,axis=1))<1e-9,'guide center mapping mismatch')
        root[g['id']]=int(rows[0]);end[g['id']]=int(rows[-1]);hi=offset+len(p)*(n+1)
        need(np.all((t[tri_offset:tri_offset+count]>=offset)&(t[tri_offset:tri_offset+count]<hi)),'cross-guide indices')
        offset=hi;tri_offset+=count
    need(offset==len(v) and tri_offset==len(t),'unexpected companion mesh rows');return v,t,uv,root,end

def append_glb(body,h,mesh,ir):
    v,t,uv,_,_=card_layout(ir,mesh);m=np.asarray(h['head_local_to_body_row_major'],float);v=v@m[:3,:3].T+m[:3,3]
    part=mesh_part({'kind':'mesh','positions':v.tolist(),'faces':t.tolist(),'uv':uv.tolist()})
    g=GLB();g.d=copy.deepcopy(body['document']);g.bin=bytearray(body['data']);node=[n for n in g.d['nodes'] if 'mesh' in n][0];skin=node['skin'];head=body['names'].index(h['head_joint'])
    attr={'POSITION':g.accessor(part['positions'],'VEC3',target=34962,bounds=True),'NORMAL':g.accessor(part['normals'],'VEC3',target=34962),'TEXCOORD_0':g.accessor(part['uv'],'VEC2',target=34962),'JOINTS_0':g.accessor([(head,0,0,0)]*len(v),'VEC4',5123,34962),'WEIGHTS_0':g.accessor([(1.,0.,0.,0.)]*len(v),'VEC4',target=34962)}
    mat=len(g.d['materials']);g.d['materials'].append({'name':'hair_opaque_diagnostic','pbrMetallicRoughness':{'baseColorFactor':[.028,.019,.014,1],'metallicFactor':0,'roughnessFactor':.57},'doubleSided':True,'alphaMode':'OPAQUE'})
    prim={'attributes':attr,'indices':g.accessor(t.ravel().tolist(),'SCALAR',5125,34963),'material':mat,'mode':4}
    mesh_id=len(g.d['meshes']);g.d['meshes'].append({'name':'companion_hair','primitives':[prim]});g.d['scenes'][g.d['scene']]['nodes'].append(g.node({'name':'companion_hair','mesh':mesh_id,'skin':skin}));return g.bytes(),v,t

def decode_appended(raw,body,expected_v,expected_t):
    magic,ver,total=struct.unpack_from('<4sII',raw);need((magic,ver,total)==(b'glTF',2,len(raw)),'bad assembly header');n,tag=struct.unpack_from('<I4s',raw,12);need(tag==b'JSON','bad JSON chunk');d=json.loads(raw[20:20+n]);nb,tag=struct.unpack_from('<I4s',raw,20+n);data=raw[28+n:];need(tag==b'BIN\0' and nb==len(data),'bad BIN')
    old=body['document'];need(data[:len(body['data'])]==body['data'],'body BIN prefix changed')
    append={'nodes':1,'meshes':1,'materials':1,'accessors':6,'bufferViews':6}
    for key,old_value in old.items():
        if key in append:need(d[key][:len(old_value)]==old_value and len(d[key])==len(old_value)+append[key],'body '+key+' modified')
        elif key=='scenes':
            restored=copy.deepcopy(d[key]);need(restored[old['scene']]['nodes'].pop()==len(old['nodes']),'hair scene node missing');need(restored==old_value,'body scene changed')
        elif key=='buffers':need(d[key]==[{'byteLength':len(data)}],'invalid assembly buffer')
        else:need(d[key]==old_value,'body '+key+' modified')
    need(set(d)==set(old),'unexpected GLB root fields');node=d['nodes'][-1];need(node=={'name':'companion_hair','mesh':len(old['meshes']),'skin':0},'hair node/skin mismatch');p=d['meshes'][-1]['primitives'][0]
    def acc(i,typ,comp,k):
        a=d['accessors'][i];b=d['bufferViews'][a['bufferView']];need(i>=len(old['accessors']) and a['type']==typ and a['componentType']==comp and 'byteStride' not in b and 'sparse' not in a and b['buffer']==0,'unsupported hair accessor');dt=np.dtype({5126:'<f4',5125:'<u4',5123:'<u2'}[comp]);off=b.get('byteOffset',0)+a.get('byteOffset',0);size=a['count']*k*dt.itemsize;need(len(body['data'])<=off<=len(data)-size and off+size<=b.get('byteOffset',0)+b['byteLength'],'bad hair buffer range');return np.frombuffer(data,dtype=dt,count=a['count']*k,offset=off).reshape(-1,k).copy()
    a=p['attributes'];v=acc(a['POSITION'],'VEC3',5126,3).astype(float);t=acc(p['indices'],'SCALAR',5125,1).reshape(-1,3).astype(int);j=acc(a['JOINTS_0'],'VEC4',5123,4);w=acc(a['WEIGHTS_0'],'VEC4',5126,4);uv=acc(a['TEXCOORD_0'],'VEC2',5126,2);normals=acc(a['NORMAL'],'VEC3',5126,3)
    need(v.shape==expected_v.shape and np.max(np.linalg.norm(v-expected_v,axis=1))<=ROOT_TOL and np.array_equal(t,expected_t),'hair export differs from companion geometry')
    need(np.all(j[:,0]==body['names'].index('head')) and np.all(w[:,0]==1) and np.all(w[:,1:]==0),'hair weights not rigid head');need(np.isfinite(normals).all() and np.max(np.abs(np.linalg.norm(normals,axis=1)-1))<1e-5 and np.all((uv>=0)&(uv<=1)),'hair attribute failure');return v,t

def deform(v,m): return v@m[:3,:3].T+m[:3,3]

def pose_collision(body,h,scalp,ir,mesh,hv,ht):
    from vtkmodules.vtkFiltersCore import vtkImplicitPolyDataDistance
    _,_,_,roots,ends=card_layout(ir,mesh);sf=np.asarray(scalp['triangles'],int);mapping=np.asarray(h['source_vertex_indices'],int)
    head=body['names'].index(h['head_joint']);need(h['head_joint']=='head','current rig head identity must be head')
    _,first,inv=np.unique(body['vertices'],axis=0,return_index=True,return_inverse=True);faces=inv[body['triangles']];need(np.all(np.diff(np.sort(faces,axis=1),axis=1)>0),'welded body degeneracy')
    edges=np.unique(np.sort(np.concatenate((faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]])),axis=1),axis=0,return_counts=True)[1];need(np.all(edges==2),'collision requires closed welded surface')
    hair_edges=np.unique(np.sort(np.concatenate((ht[:,[0,1]],ht[:,[1,2]],ht[:,[2,0]])),axis=1),axis=0)
    rows=[('rest',None,0.)]+[(f'{c}@{t:.2f}',c,t) for c in body['tracks'] for t in (.25,.5,.75)]
    npoints=len(hv)+len(ht)+len(hair_edges);need(npoints*len(rows)<=MAX_COLLISION_SAMPLES,'collision sample budget')
    reports=[];maxerr=0.;maxpen=0.;sumhits=0;region_total={};root_total=sum(g['root_binding']['kind']=='scalp_barycentric' for g in ir['guides'])
    for label,clip,ts in rows:
        bv,world,m=evaluate(body,clip,ts);hp=deform(hv,m[head]);e=[];tie=[]
        for g in ir['guides']:
            b=g['root_binding'];root=hp[roots[g['id']]]
            if b['kind']=='scalp_barycentric':target=np.asarray(b['barycentric'])@bv[mapping[sf[b['triangle']]]];e.append(float(np.linalg.norm(root-target)))
            else:tie.append(float(np.linalg.norm(root-hp[ends[g['clump_parent']]])))
        er=max(e+tie+[0]);maxerr=max(maxerr,er);need(er<=ROOT_TOL,'animated root/tie residual exceeds 1 um')
        welded=bv[first];need(np.max(np.linalg.norm(bv-welded[inv],axis=1))<=ROOT_TOL,'body seam opened in collision pose')
        meshvtk=vtk_mesh(welded,faces);dist=vtkImplicitPolyDataDistance();dist.SetInput(meshvtk)
        points=np.concatenate([hp,hp[ht].mean(axis=1),hp[hair_edges].mean(axis=1)]);ds=np.array([dist.EvaluateFunction(p) for p in points]);need(np.isfinite(ds).all(),'invalid signed distance');bad=ds < -PENETRATION_TOL;hits=int(bad.sum());max_depth=float(max(0.,-ds.min()));maxpen=max(maxpen,max_depth);sumhits+=hits;region={}
        if hits:
            # Approximate anatomical label only: nearest posed body vertex mapped back to rest.
            _,idx=cKDTree(welded).query(points[bad]);rest=body['vertices'][first[idx]]
            for x,y,z in rest:
                name='head' if y>=1.61 else 'neck' if y>=1.49 and abs(x)<.08 else 'shoulder' if y>=1.34 else 'back_or_body'
                region[name]=region.get(name,0)+1;region_total[name]=region_total.get(name,0)+1
        reports.append({'pose':label,'scalp_roots':len(e),'ties':len(tie),'max_root_or_tie_error_m':er,'samples':npoints,'penetrating_samples_over_1mm':hits,'max_sample_penetration_m':max_depth,'approximate_regions':region})
    return {'status':'PASS_SAMPLED' if sumhits==0 else 'FAIL_SAMPLED','sampled_poses':len(rows),'root_count':root_total,'max_root_error_m':maxerr,'root_tolerance_m':ROOT_TOL,'penetration_threshold_m':PENETRATION_TOL,'total_samples':npoints*len(rows),'penetrating_samples':sumhits,'max_sample_penetration_m':maxpen,'approximate_hit_regions':region_total,'poses':reports,'limitations':'Rigid head-only hair, exact CPU LBS poses; signed distance to welded deformed body, all hair vertices, triangle centroids and unique edge midpoints. 1 mm threshold includes small root contact; no continuous triangle/time, hair-hair, self-intersection or dynamics certificate. Regional labels approximate.'}

def assemble(master,groom,companion,out,binding=None):
    start=time.perf_counter();need(not out.exists() and not out.resolve().is_relative_to(master.resolve()),'output must be new and outside master');pins=pinned_companion(companion);original,h,b,scalp=read_master(master);ir=read_hair_contract(groom,h);binding=binding or groom.with_suffix('.binding.json');binding_check(h,groom,binding);out.mkdir(parents=True);(out/'groom-binding.json').write_bytes(binding.read_bytes())
    hair=out/'groom.hairir.json';hair.write_bytes(groom.read_bytes());run_companion(companion,'hair_ir.py','verify-bindings',hair,master/'scalp/scalp.json','--output',out/'root-check.json');root=load(out/'root-check.json');need(root['status']=='PASS','all scalp roots must be verified')
    run_companion(companion,'hair_ir.py','to-cards',hair,out/'cards-input.json','--report',out/'card-handoff.json');run_companion(companion,'card_core.py',out/'cards-input.json',out/'cards');need(load(out/'cards/geometry_report.json')['status']=='PASS','card geometry failed')
    mesh=load(out/'cards/card_mesh.json');raw,v,t=append_glb(b,h,mesh,ir);hv,ht=decode_appended(raw,b,v,t);path=out/'character.glb';path.write_bytes(raw);col=pose_collision(b,h,scalp,ir,mesh,hv,ht)
    need(file_hashes(master)==original and sha(groom.read_bytes())==sha(hair.read_bytes()) and binding.read_bytes()==(out/'groom-binding.json').read_bytes(),'master or groom mutated')
    q={'status':'DIAGNOSTIC_PASS' if col['status']=='PASS_SAMPLED' else 'REJECT_COLLISION','skill_version':'3.3.0-alpha','body_hashes':original,'scalp_revision':h['scalp_revision'],'scalp_sha256':h['scalp']['sha256'],'hairir_sha256':sha(hair.read_bytes()),'groom_binding_sha256':sha((out/'groom-binding.json').read_bytes()),'companion_modules':pins,'body_bin_and_document_prefix_verified':True,'body_triangles':len(b['triangles']),'hair_triangles':len(ht),'hair_vertices':len(hv),'guides':len(ir['guides']),'root_check_status':root['status'],'collision':col,'glb_sha256':sha(raw),'glb_metadata':inspect(path,True,300000),'duration_s':round(time.perf_counter()-start,3),'additional_paid_api_calls':0,'provider_free_entitlement':'UNVERIFIED','limitations':['Conservative existing crown, not full hairline or likeness.','Companion actual guide-to-ribbon output, opaque diagnostic material, no strand atlas or photoreal groom.','No native DCC, hair motion beyond rigid head, full glTF validator, independent Agent or engine.','Production body and rig remain REVIEW_REQUIRED. Rejected candidate retained for evidence, not delivery approval.']}
    (out/'qa.json').write_bytes(dump(q));return q

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('master',type=Path);p.add_argument('groom',type=Path);p.add_argument('out',type=Path);p.add_argument('--hair-skill',type=Path,required=True);p.add_argument('--binding',type=Path);p.add_argument('--prepare-binding',action='store_true');a=p.parse_args()
    try:
        if a.prepare_binding:prepare_binding(a.master,a.groom,a.hair_skill,a.out);print('GROOM_BINDING_PREPARED');return 0
        r=assemble(a.master,a.groom,a.hair_skill,a.out,a.binding);print(json.dumps({k:r[k] for k in ('status','guides','hair_triangles','glb_sha256','duration_s')}));return 0 if r['status']=='DIAGNOSTIC_PASS' else 2
    except (OSError,ValueError,KeyError,TypeError,IndexError,struct.error,subprocess.TimeoutExpired) as e:print('BLOCKED:',e);return 1
if __name__=='__main__':raise SystemExit(main())
