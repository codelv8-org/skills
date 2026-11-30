"""Build v3.2 diagnostic surface/deformation candidate from immutable v3.1 body.
Free CPU backend. Never overwrite accepted master or claim production anatomy.
"""
import argparse,json,time,platform,subprocess,sys
from pathlib import Path
import numpy as np
from hair_ready import need,sha,dump,load,export,verify
from native_mesh import compile_ir,mesh_part
from verify_export import compare
from inspect_glb import inspect
from render_clay import render,png
from anatomical_body import surface_metrics
from surface_atlas import reduce_body,make_charts,repair_pack,normal_data,uv_metrics,vtk_mesh
from surface_bake import tangent_basis,high_samples,ao_rays,raster_bake
from body_rig import landmark_rig,skin_weights,continuous_weights,clips,read_exact,evaluate,pose_metrics
from body_fixture import binding_probe


def sampled_distance(v,t,points):
    from vtkmodules.vtkCommonDataModel import vtkStaticCellLocator,vtkGenericCell
    from vtkmodules.vtkCommonCore import reference
    loc=vtkStaticCellLocator();mesh=vtk_mesh(v,t);loc.SetDataSet(mesh);loc.BuildLocator();cell=vtkGenericCell();ds=[]
    for p in points:
        d=reference(0.);ci=reference(0);sid=reference(0);cp=[0.,0.,0.];loc.FindClosestPoint(tuple(p),cp,cell,ci,sid,d);ds.append(float(d)**.5)
    return {'samples':len(ds),'rms_m':float(np.sqrt(np.mean(np.square(ds)))),'p95_m':float(np.percentile(ds,95)),'max_sampled_m':max(ds),'method':'exact nearest triangle distance for deterministic sampled vertices and face centroids; not a Hausdorff bound'}


def run(master,out,hair_skill=None,res=2048,weight_method="continuous"):
    start=time.perf_counter();need(not out.exists(),'output exists');out.mkdir(parents=True);spec=load(master/'spec.json');source=master/'body.meshir.json';selection=master/'scalp-selection.json';old=verify(source,selection,master/'scalp');ir=load(source);sel=load(selection);need(len(ir['parts'])==1,'v3.1 continuous single body required');part=ir['parts'][0];v=np.array(part['positions']);t=np.array(part['faces'],dtype=int);need(surface_metrics(v,t)['status']=='PASS','master surface failed');head=old['head_origin_body_m'];master_sha=sha(source.read_bytes());scalp_sha=old['scalp']['sha256'];print('master',len(v),len(t),flush=True)
    u,f,sf,red=reduce_body(v,t,sel['scalp_faces'],head[1]-.0424*spec['parameters']['height_m']/1.833);print('reduction',len(f),flush=True)
    # Check both directions using sampled vertex and triangle-center points.
    def points(v,t):return np.concatenate((v[np.linspace(0,len(v)-1,min(5000,len(v)),dtype=int)],v[t[np.linspace(0,len(t)-1,min(5000,len(t)),dtype=int)]].mean(axis=1)))
    red['master_to_runtime']=sampled_distance(u,f,points(v,t));red['runtime_to_master']=sampled_distance(v,t,points(u,f));need(red['master_to_runtime']['p95_m']<=.003 and red['runtime_to_master']['p95_m']<=.003,'surface sampled p95 error exceeds 3 mm')
    lookup={tuple(x):i for i,x in enumerate(u)};old_ids=old['source_vertex_indices'];order=[lookup[tuple(v[i])] for i in old_ids];su={lookup[tuple(v[i])]:sel['attachment_uv_by_source_vertex'][str(i)] for i in old_ids};charts,checks=make_charts(u,f,sf,su);p,ft,uv,m,ci,groups,rect,uvqa,history=repair_pack(u,f,charts,order,res=res);print('atlas',len(rect),history,flush=True)
    uv=np.asarray(uv,dtype=np.float32).astype(float);joints,world,segments=landmark_rig(spec,head);need(weight_method in ("continuous","graph"),"unsupported weight method");weights,rig=(continuous_weights if weight_method=="continuous" else skin_weights)(u,f,joints,segments,head,order);w=[weights[i] for i in m];_,wn,_=normal_data(u,f);n=wn[m];tangent=tangent_basis(p,ft,uv,n);high_n,normalqa=high_samples(v,t,u);ao,aoqa=ao_rays(v,t,u,high_n);print('bake rays',aoqa,flush=True)
    tex=out/'textures';tex.mkdir();bake=raster_bake(tex,p,ft,uv,n,tangent,high_n[m],ao[m],ci,rect,res=res);print('bake',bake['coverage_fraction'],flush=True)
    body={'id':'body','kind':'mesh','material':'skin','positions':p.tolist(),'faces':ft.tolist(),'uv':uv.tolist(),'weights':w,'smooth_seam_groups':groups,'tangents':tangent.tolist()};new={'version':1,'axes':ir['axes'],'purpose':'v3.2 diagnostic reduced surface, UV atlas and humanoid body rig; not certified anatomy','materials':[{'id':'skin','base_color':[1,1,1,1],'metallic':1,'roughness':1,'textures':{'base_color':'textures/basecolor.png','normal':'textures/normal.png','orm':'textures/orm.png'}}],'joints':joints,'parts':[body],'animations':clips()};src=out/'body.meshir.json';src.write_bytes(dump(new));newsel=dict(sel);newsel.update({'source_sha256':sha(src.read_bytes()),'head_part':'body','part_roles':{'body':'body'},'scalp_faces':sf.tolist(),'face_regions':{str(int(k)):sel['face_regions'][str(j)] for k,j in zip(sf,sel['scalp_faces'])},'attachment_uv_by_source_vertex':{str(i):sel['attachment_uv_by_source_vertex'][str(j)] for i,j in enumerate(old_ids)},'basis':'Preserved source crown and original attachment UV; runtime chart seam split mapping, diagnostic.'});sp=out/'scalp-selection.json';sp.write_bytes(dump(newsel));handoff=export(src,sp,out/'scalp');need(handoff['scalp']['sha256']==scalp_sha,'preserved scalp hash changed; no silent rebind');need(handoff['attachment_uv']==old['attachment_uv'],'attachment UV changed');verify(src,sp,out/'scalp');(out/'spec.json').write_bytes(dump(spec));np.savez_compressed(out/'weld-map.npz',runtime_to_weld=m,face_chart=ci,chart_rect=np.array(rect),welded_triangles=f)
    raw,comp=compile_ir(new,out);g=out/'body.glb';g.write_bytes(raw);(out/'compiler.json').write_bytes(dump(comp));(out/'inspect.json').write_bytes(dump(inspect(g,True)));surface=compare(src,sp,out/'scalp',g);(out/'export-surface-check.json').write_bytes(dump(surface));dec=read_exact(g);need(np.array_equal(dec['triangles'],ft) and np.array_equal(dec['uv'],uv),'exported UV or topology differs');need(np.max(np.abs(dec['vertices']-p))<1e-6,'runtime position mismatch');need(np.max(np.abs(dec['normal']-n))<2e-6,'welded normals differ from exported smooth normals');need(np.max(np.abs(dec['tangent']-tangent))<2e-6,'tangent export mismatch')
    # Validate embedded texture bytes and all texture assignments from actual GLB.
    doc=dec['document'];images=doc['images'];mat=doc['materials'][0];slots=[('basecolor.png',mat['pbrMetallicRoughness']['baseColorTexture']['index']),('normal.png',mat['normalTexture']['index']),('orm.png',mat['pbrMetallicRoughness']['metallicRoughnessTexture']['index'])];need(mat['occlusionTexture']['index']==slots[-1][1],'AO slot mismatch')
    for name,idx in slots:
        b=doc['bufferViews'][images[doc['textures'][idx]['source']]['bufferView']];s=b.get('byteOffset',0);need(dec['data'][s:s+b['byteLength']]==(tex/name).read_bytes(),'embedded texture bytes mismatch')
    rest,_,_=evaluate(dec);rest_err=float(np.max(np.linalg.norm(rest-dec['vertices'],axis=1)));need(rest_err<1e-6,'bind matrix mismatch');head_i=dec['names'].index('head');ids=np.array(handoff['source_vertex_indices']);scalp=load(out/'scalp/scalp.json');sc=np.array(scalp['vertices_m']);sc=np.column_stack((sc[:,0],sc[:,2],-sc[:,1]));pose_reports={};seam_group=np.array([a[0] for a in groups]);pairs=[(a[0],i) for a in groups for i in a[1:]];pairs=np.array(pairs,dtype=int);cam=(1,.12,1);center=(0,.93,0);frames=[]
    for name in dec['tracks']:
        frames_report=[]
        for timestamp in (0,.25,.5,.75,1):
            posed,world,trans=evaluate(dec,name,timestamp);q=pose_metrics(dec['vertices'],posed,ft);expected=(np.column_stack((sc,np.ones(len(sc))))@world[head_i].T)[:,:3];q['scalp_max_animated_error_m']=float(np.max(np.linalg.norm(posed[ids]-expected,axis=1)));q['max_uv_seam_gap_m']=float(np.max(np.linalg.norm(posed[pairs[:,0]]-posed[pairs[:,1]],axis=1))) if len(pairs) else 0.;q['time_s']=timestamp;need(q['scalp_max_animated_error_m']<1e-6 and q['max_uv_seam_gap_m']<1e-6 and q['collapsed_faces']==0,'animated attachment/seam/collapse gate failed');frames_report.append(q)
            if timestamp==.5:
                img,_=render([(posed.tolist(),ft.tolist())],cam,center,230,512);png(out/(name+'.png'),512,512,img)
        pose_reports[name]=frames_report
    for name,camdir in [('front',(0,0,1)),('side',(1,0,0)),('back',(0,0,-1)),('three_quarter',cam)]:
        img,px=render([(dec['vertices'].tolist(),ft.tolist())],camdir,center,230,512);png(out/(name+'.png'),512,512,img)
    (out/'binding-probe.hairir.json').write_bytes(dump(binding_probe(scalp,handoff)));cross={'status':'NOT_TESTED','reason':'companion validator not supplied'}
    if hair_skill:
        script=hair_skill/'scripts/hair_ir.py';report=out/'companion-root-check.json';r=subprocess.run([sys.executable,str(script),'verify-bindings',str(out/'binding-probe.hairir.json'),str(out/'scalp/scalp.json'),'--output',str(report)],capture_output=True,text=True,timeout=60);need(r.returncode==0 and report.exists(),'companion validation failed '+r.stderr);cross=load(report);need(cross['status']=='PASS','companion root failure')
    import importlib.metadata as md
    qa={'status':'PROTOTYPE','skill_version':'3.2.0-alpha','master_source_sha256':master_sha,'master_glb_sha256':sha((master/'body.glb').read_bytes()),'runtime_glb_sha256':sha(raw),'scalp_sha256':scalp_sha,'scalp_hash_unchanged':True,'scalp_revision':sel['scalp_revision'],'reduction':red,'uv':uvqa,'uv_repair_history':history,'atlas_resolution':res,'runtime_vertices':len(p),'welded_vertices':len(u),'uv_seam_groups':len(groups),'atlas_padding_px':4,'rig':rig,'weight_method':weight_method,'bind_error_m':rest_err,'normal_transfer':normalqa,'ao':aoqa,'bake':bake,'poses':pose_reports,'surface_check':surface,'companion':cross,'python':platform.python_version(),'dependencies':{k:md.version(k) for k in ('numpy','scipy','scikit-image','vtk','pillow')},'additional_paid_api_calls':0,'provider_free_entitlement':'UNVERIFIED','duration_s':round(time.perf_counter()-start,3),'limitations':['No independent anatomy approval, facial/finger bones or deformation-aware quad retopology. Reduced triangle mesh only.','UV atlas is projected technical atlas with many charts; no artist-quality layout or full mip test.','High normal transfer and AO sampled at retained vertices, not dense ray bake; original procedural tint, no photographic skin.','Exact native GLB CPU linear blend skinning of authored discrete test clips; no collision, volume preservation, full glTF validator, independent Agent or game engine.','Crown only, no actual hair groom/assembly.']};need(sha(source.read_bytes())==master_sha and sha((master/'scalp/scalp.json').read_bytes())==scalp_sha,'master mutated');(out/'qa.json').write_bytes(dump(qa));return qa

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('master',type=Path);p.add_argument('out',type=Path);p.add_argument('--hair-skill',type=Path);p.add_argument('--resolution',type=int,default=2048);p.add_argument('--weight-method',choices=('continuous','graph'),default='continuous');a=p.parse_args()
    try:
        q=run(a.master,a.out,a.hair_skill,a.resolution,a.weight_method);print(json.dumps({'status':q['status'],'triangles':q['reduction']['output_triangles'],'scalp_unchanged':q['scalp_hash_unchanged'],'uv':q['uv']['status'],'joints':q['rig']['joints'],'duration_s':q['duration_s']},indent=2))
    except Exception as e: print('BLOCKED:',e);raise
