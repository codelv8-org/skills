"""Deterministic region-local hierarchical guide expansion and tube mesh export.
CPU-only diagnostic strand master; NOT Blender/GroomLab native graph, physics or LOD.
"""
import argparse, hashlib, math, time, json
from pathlib import Path
import numpy as np
import hair_ir as hi


def require(ok,msg):
    if not ok:raise ValueError(msg)


def unit(x):
    l=np.linalg.norm(x,axis=-1,keepdims=True);require(np.all(l>1e-12),'zero vector');return x/l


def frames(p):
    seg=unit(np.diff(p,axis=0));t=unit(np.vstack([seg[0],seg[:-1]+seg[1:],seg[-1]]));a=np.eye(3)[np.argmin(np.abs(t[0]))];w=unit(a-t[0]*np.dot(a,t[0]));ws=[w]
    for prev,cur in zip(t,t[1:]):
        ax=np.cross(prev,cur);c=float(np.dot(prev,cur));require(c>-.999999,'antiparallel tangent');w=w+np.cross(ax,w)+np.cross(ax,np.cross(ax,w))/(1+c);w=unit(w-cur*np.dot(w,cur));ws.append(w)
    w=np.array(ws);return t,w,unit(np.cross(t,w))


def resample(p,n):
    p=np.asarray(p,float);s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))];require(s[-1]>1e-7 and np.all(np.diff(s)>1e-9),'zero segment');u=np.linspace(0,s[-1],n);return np.column_stack([np.interp(u,s,p[:,k]) for k in range(3)])


def sample_bary(rng,base,spread):
    u,v=rng.random(2);u,v=(1-u,1-v) if u+v>1 else (u,v);return (1-spread)*base+spread*np.array([1-u-v,u,v])


def validate_settings(s):
    require(s.get('schema_version')=='0.4.0','settings version'); ranges={'fibers_per_guide':(1,128),'subclumps':(1,16),'samples':(4,128),'sides':(3,12),'max_triangles':(1,3_000_000)}
    for k,(lo,hi_) in ranges.items():require(type(s.get(k))==int and lo<=s[k]<=hi_,'invalid '+k)
    require(s['subclumps']<=s['fibers_per_guide'],'subclumps > fibers')
    for k,lo,high in [('radius_m',.00001,.001),('bundle_spread_m',0,.025),('root_spread',0,1),('tip_clump',0,1),('micro_wave_m',0,.003),('parent_blend',0,.35)]:require(type(s.get(k)) in (int,float) and math.isfinite(s[k]) and lo<=s[k]<=high,'invalid '+k)


def expand(ir,scalp_path,settings):
    hi.validate_ir(ir);validate_settings(settings);require(bool(ir['guides']),'analysis-only HairIR has no guides');rootcheck=hi.verify_bindings(ir,scalp_path);require(rootcheck['status']=='PASS','verified scalp roots required');mesh=hi.load(scalp_path);V=np.array(mesh['vertices_m']);F=np.array(mesh['triangles']);n=settings['samples'];k=settings['fibers_per_guide'];sides=settings['sides'];count=len(ir['guides'])*k;tris=count*(2*sides*(n-1)+2*sides)
    require(tris<=settings['max_triangles'],'strand triangle budget exceeded; reduce density/sides/samples explicitly')
    rng=np.random.default_rng(ir['seed']);u=np.linspace(0,1,n);f=u[:,None];P={g['id']:resample(g['points_m'],n) for g in ir['guides']};by={g['id']:g for g in ir['guides']};strands=[];radii=[];meta=[];roots=[];collider=settings.get('proxy_ellipsoid');corrections=0
    if collider is not None:
        require(collider.get('scope')=='authored_proxy_only','proxy must be explicitly labeled');center=np.asarray(collider['center_m'],float);axes=np.asarray(collider['axes_m'],float);require(center.shape==axes.shape==(3,) and np.isfinite(center).all() and np.isfinite(axes).all() and np.all(axes>0),'invalid proxy collider')
    allowed=settings.get('allowed_triangles_by_region',{});require(isinstance(allowed,dict),'invalid region triangle map')
    for g in ir['guides']:
        p=P[g['id']].copy();b=g['root_binding'];parent=g.get('clump_parent');is_tie=b['kind']=='tie';base_root=np.array(g['points_m'][0]);end_anchors=[np.asarray(a['position_m']) for a in ir['anchors'] if np.linalg.norm(p[-1]-np.asarray(a['position_m']))<=.0005];is_anchor_end=bool(end_anchors)
        require(len(end_anchors)<=1,'ambiguous tie endpoint')
        if is_anchor_end:p[-1]=end_anchors[0]
        # Only explicit same-region parent is allowed to pull an unanchored tip.
        if parent and not is_tie and not is_anchor_end and by[parent]['region']==g['region']:
            blend=settings['parent_blend']*(np.sin(np.pi*u/2)**2)[:,None];p=p*(1-blend)+P[parent]*blend
        _,w,z=frames(p);widths=g['card_profile'].get('widths_m',[]);maxspread=settings['bundle_spread_m'];spread=min(maxspread,float(np.median(widths))*.45) if widths else maxspread
        # Limit very thin flyaways; use radial subclump centers and independent finer offsets.
        groups=settings['subclumps'];theta=rng.uniform(0,2*np.pi,groups);rr=np.sqrt(rng.random(groups));centers=np.column_stack([rr*np.cos(theta),rr*np.sin(theta)])*spread*.7
        for j in range(k):
            if is_tie:root=np.asarray(next(a['position_m'] for a in ir['anchors'] if a['id']==b['anchor_id']));binding={'kind':'tie','anchor_id':b['anchor_id']}
            else:
                require(g['region'] not in allowed or b['triangle'] in allowed[g['region']],'source root outside approved region triangles');tri=V[F[b['triangle']]];bary=sample_bary(rng,np.asarray(b['barycentric']),settings['root_spread']);root=bary@tri;binding={'kind':'scalp_barycentric','triangle':b['triangle'],'barycentric':bary.tolist()}
            group=j%groups;angle=rng.uniform(0,2*np.pi);rad=np.sqrt(rng.random())*spread*.45;micro=np.array([np.cos(angle),np.sin(angle)])*rad
            # Each group has a shared broad offset; tips converge locally, no cross-part interpolation.
            fade=np.sin(np.pi*np.minimum(u/.23,1)/2);tip=1-settings['tip_clump']*u**2
            if is_anchor_end:tip=tip*(1-u)**1.3
            clump=fade*tip;off=centers[group];wave=settings['micro_wave_m']*np.sin(2*np.pi*(1.3+rng.random())*u+rng.uniform(0,2*np.pi))*np.sin(np.pi*u)**2
            x=(clump*off[0]+fade*tip*micro[0]+wave)[:,None]*w+(clump*off[1]+fade*tip*micro[1])[:,None]*z
            q=p+(root-base_root)*(1-f)**2+x;q[0]=root
            if is_anchor_end:q[-1]=p[-1]
            if collider is not None:
                # Only interior centerline samples. Root and tie positions remain fixed.
                sl=slice(1,-1 if is_anchor_end else None);r=(q[sl]-center)/axes;norm=np.linalg.norm(r,axis=1);bad=norm<1.002
                if bad.any():
                    require(np.all(norm[bad]>1e-9),'proxy center collision cannot be repaired');part=q[sl].copy();part[bad]=center+(part[bad]-center)/norm[bad,None]*1.002;q[sl]=part;corrections+=int(bad.sum())
            require(np.all(np.linalg.norm(np.diff(q,axis=0),axis=1)>1e-8),'generated repeated points')
            radius=settings['radius_m']*rng.uniform(.82,1.18)*(1-.86*u**2.2);strands.append(q);radii.append(radius);roots.append(root);meta.append({'id':f"{g['id']}:{j:03d}",'guide_id':g['id'],'region':g['region'],'subclump':group,'root_binding':binding,'tie_downstream':is_tie})
    return np.asarray(strands),np.asarray(radii),meta,{'scope':'verified rest-pose source binding; generated sibling barycentric roots; sampled analytic proxy only if specified','source_root_status':rootcheck['status'],'strand_count':count,'scalp_root_count':sum(x['root_binding']['kind']=='scalp_barycentric' for x in meta),'tie_root_count':sum(x['tie_downstream'] for x in meta),'proxy_centerline_samples_corrected':corrections,'triangle_budget':settings['max_triangles'],'planned_triangles':tris,'full_collision':'NOT_TESTED','dynamic':'NOT_TESTED','root_sampling':'same bound triangle only; region face map optional; no geodesic coverage claim'}


def tube_mesh(strands,radii,sides):
    require(type(sides)==int and 3<=sides<=12 and strands.ndim==3 and strands.shape[0]>0 and strands.shape[1]>=2 and strands.shape[2]==3 and radii.shape==strands.shape[:2] and np.isfinite(strands).all() and np.isfinite(radii).all() and np.all(radii>0),'invalid strand arrays');ns,n,_=strands.shape
    # Batched rotation-minimizing frames, no per-fiber Python face loop.
    seg=unit(np.diff(strands,axis=1));t=unit(np.concatenate([seg[:,:1],seg[:,:-1]+seg[:,1:],seg[:,-1:]],axis=1));a=np.eye(3)[np.argmin(np.abs(t[:,0]),axis=1)];w=unit(a-t[:,0]*np.sum(a*t[:,0],axis=1,keepdims=True));ws=[w]
    for j in range(1,n):
        prev,cur=t[:,j-1],t[:,j];ax=np.cross(prev,cur);c=np.sum(prev*cur,axis=1,keepdims=True);require(np.all(c>-.999999),'antiparallel tangent');w=w+np.cross(ax,w)+np.cross(ax,np.cross(ax,w))/(1+c);w=unit(w-cur*np.sum(w*cur,axis=1,keepdims=True));ws.append(w)
    w=np.stack(ws,axis=1);b=unit(np.cross(t,w));ang=np.arange(sides)*2*np.pi/sides;cs=np.cos(ang)[None,None,:,None];sn=np.sin(ang)[None,None,:,None]
    ring=strands[:,:,None,:]+radii[:,:,None,None]*(w[:,:,None,:]*cs+b[:,:,None,:]*sn);V=np.concatenate([ring.reshape(ns,n*sides,3),strands[:,:1],strands[:,-1:]],axis=1).reshape(-1,3)
    faces=[]
    for j in range(n-1):
        for l in range(sides):
            a=j*sides+l;bb=j*sides+(l+1)%sides;c=bb+sides;d=a+sides;faces.extend([(a,bb,c),(a,c,d)])
    for l in range(sides):faces.extend([(n*sides,(l+1)%sides,l),(n*sides+1,(n-1)*sides+l,(n-1)*sides+(l+1)%sides)])
    F=(np.asarray(faces,dtype=np.uint32)[None,:,:]+(np.arange(ns,dtype=np.uint32)*(n*sides+2))[:,None,None]).reshape(-1,3);area=np.linalg.norm(np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]),axis=1);require(np.all(area>1e-15),'degenerate strand triangles');return V,F


def execute(irpath,scalp,settings_path,out):
    import trimesh
    start=time.perf_counter();ir=hi.load(irpath);settings=hi.load(settings_path);S,R,M,Q=expand(ir,scalp,settings);V,F=tube_mesh(S,R,settings['sides']);out=Path(out);out.mkdir(parents=True,exist_ok=False)
    np.savez_compressed(out/'strands.npz',points_m=S,radius_m=R);hi.dump(out/'strand-bindings.json',M);hi.dump(out/'settings.json',settings)
    # GLTF meters, Y up; source head-local Z up, Y posterior -> -Z.
    G=V[:,[0,2,1]].copy();G[:,2]*=-1;mesh=trimesh.Trimesh(vertices=G,faces=F,process=False);mesh.visual.vertex_colors=np.tile(np.array([178,183,201,255],np.uint8),(len(G),1));(out/'strands.glb').write_bytes(mesh.export(file_type='glb',include_normals=True));r=trimesh.load(out/'strands.glb',force='mesh',process=False)
    require(len(r.vertices)==len(V) and len(r.faces)==len(F) and np.array_equal(r.faces,F),'exact GLB geometry reimport count/index mismatch');err=float(np.max(np.abs(r.vertices-G)));require(err<1e-6,'GLB positions changed');rv=np.asarray(r.vertices);rf=np.asarray(r.faces);area=np.linalg.norm(np.cross(rv[rf[:,1]]-rv[rf[:,0]],rv[rf[:,2]]-rv[rf[:,0]]),axis=1);require(np.all(area>1e-15),'reimport degenerate triangles');
    # Verify generated barycentric roots against exact scalp after export.
    sm=hi.load(scalp);sv=np.asarray(sm['vertices_m']);sf=np.asarray(sm['triangles']);errs=[float(np.linalg.norm(S[i,0]-np.asarray(m['root_binding']['barycentric'])@sv[sf[m['root_binding']['triangle']]])) for i,m in enumerate(M) if m['root_binding']['kind']=='scalp_barycentric'];
    Q.update({'status':'PASS_GEOMETRY_ONLY','source_hairir_sha256':hi.digest(irpath),'scalp_sha256':hi.digest(scalp),'guide_count':len(ir['guides']),'vertices':len(V),'triangles':len(F),'degenerate_triangles':0,'max_generated_root_error_m':max(errs,default=0),'glb_reimport':'PASS','reimport_degenerate_triangles':0,'glb_max_position_error_m':err,'glb_sha256':hi.digest(out/'strands.glb'),'elapsed_seconds':round(time.perf_counter()-start,3),'atlas':'NOT_TESTED','engine_performance':'NOT_TESTED','reference_fidelity':'NOT_TESTED','representation':'offline tubular strand geometry, not game hair cards or physical fibers shader'})
    hi.dump(out/'strand-report.json',Q);return Q


def smoke():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d);sc=folder/'scalp.json';ip=folder/'ir.json';sp=folder/'settings.json'
        hi.dump(sc,{'coordinate_system':hi.FRAME,'vertices_m':[[0,0,0],[.01,0,0],[0,.01,0]],'triangles':[[0,1,2]]})
        ir=hi.from_legacy({'units':'m','seed':1,'guides':[{'id':'smoke','region':'r','points':[[0,0,0],[0,0,.03]],'widths_m':[.003,.001],'uv_rect':[0,0,1,1]}]},confirm_frame=True);ir['scalp']={'format':'triangulated_head_local_json','sha256':hi.digest(sc),'triangle_count':1,'source':'synthetic smoke'};ir['guides'][0]['root_binding']={'kind':'scalp_barycentric','triangle':0,'barycentric':[1,0,0],'basis':'synthetic smoke'};hi.dump(ip,ir)
        hi.dump(sp,{'schema_version':'0.4.0','fibers_per_guide':2,'subclumps':1,'samples':4,'sides':3,'radius_m':.0001,'bundle_spread_m':.001,'root_spread':.5,'tip_clump':.5,'micro_wave_m':0.,'parent_blend':0.,'max_triangles':100})
        q=execute(ip,sc,sp,folder/'out');require(q['triangles']==48 and q['glb_reimport']=='PASS','strand smoke failed');return 'in-process 2-fiber bound strand smoke: 48 triangles; exact GLB reimport'

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('hairir');p.add_argument('scalp');p.add_argument('settings');p.add_argument('output');a=p.parse_args();print(json.dumps(execute(a.hairir,a.scalp,a.settings,a.output),indent=2))
if __name__=='__main__':main()
