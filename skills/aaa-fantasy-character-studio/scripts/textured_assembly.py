"""Restricted companion strand-card GLB -> native shared-skin assembly, exact asset QA.
No arbitrary glTF import, DCC/PBR renderer, full collision or production certification.
"""
import argparse, copy, io, json, struct, subprocess, sys, time
from pathlib import Path
import numpy as np
from PIL import Image
from hair_ready import need, load, dump, sha
from assemble_character import (pinned_companion, git_blob, read_master, binding_check,
    run_companion, file_hashes, deform, ROOT_TOL, PENETRATION_TOL)
from native_mesh import GLB
from body_rig import evaluate
from surface_atlas import vtk_mesh

STRAND_BLOBS={'native_strands.py':'eb1b1dcdb8b322e382dba415a1dd4acdc8ee055d','strand_cards.py':'360674708a5cf235972b24e99f6f8f8fc81b9006'}
MAX_SAMPLES=3000000


def pin_strands(companion):
    p=pinned_companion(companion)
    for name,expected in STRAND_BLOBS.items():
        raw=(companion/'scripts'/name).read_bytes();need(len(raw)<256*1024 and git_blob(raw)==expected,'untested companion '+name);p[name]={'git_blob':expected,'sha256':sha(raw)}
    return p

def parse_glb(path):
    raw=path.read_bytes();need(28<=len(raw)<=128*1024*1024,'GLB size limit');magic,ver,total=struct.unpack_from('<4sII',raw);need((magic,ver,total)==(b'glTF',2,len(raw)),'invalid GLB header');n,typ=struct.unpack_from('<I4s',raw,12);need(typ==b'JSON' and 28+n<=len(raw),'missing JSON');d=json.loads(raw[20:20+n]);nb,typ=struct.unpack_from('<I4s',raw,20+n);data=raw[28+n:];need(typ==b'BIN\0' and len(data)==nb and len(d['buffers'])==1 and 'uri' not in d['buffers'][0] and 0<=nb-d['buffers'][0]['byteLength']<=3,'invalid GLB buffer');return raw,d,data

def acc(d,data,i,typ,comps):
    a=d['accessors'][i];b=d['bufferViews'][a['bufferView']];ct=a['componentType'];need(a['type']==typ and ct in comps and 'sparse' not in a and not a.get('normalized',False) and 'byteStride' not in b and b['buffer']==0,'unsupported accessor');k={'VEC2':2,'VEC3':3,'VEC4':4,'SCALAR':1}[typ];dt=np.dtype({5126:'<f4',5125:'<u4',5123:'<u2'}[ct]);off=b.get('byteOffset',0)+a.get('byteOffset',0);sz=a['count']*k*dt.itemsize;need(0<a['count']<=900000 and 0<=off<=len(data)-sz and off+sz<=b.get('byteOffset',0)+b['byteLength'],'bad accessor bounds');return np.frombuffer(data,dtype=dt,count=a['count']*k,offset=off).reshape(-1,k).copy()

def png_bytes(d,data,index):
    tex=d['textures'][index];need(set(tex)=={'source'},'non-default sampler/texture unsupported');im=d['images'][tex['source']];need(im['mimeType']=='image/png' and 'uri' not in im,'embedded PNG required');v=d['bufferViews'][im['bufferView']];start=v.get('byteOffset',0);n=v['byteLength'];need(v['buffer']==0 and 0<n<=20*1024*1024 and 0<=start<=len(data)-n,'bad PNG buffer');raw=data[start:start+n];need(raw.startswith(b'\x89PNG\r\n\x1a\n'),'invalid PNG signature');return raw

def read_card_asset(path):
    raw,d,data=parse_glb(path);need(len(d['meshes'])==1 and len(d['meshes'][0]['primitives'])==1 and not d.get('skins') and not d.get('animations') and not d.get('extensionsRequired'),'expected static companion card asset');need(all(not ({'matrix','rotation','scale','translation'}&set(n)) for n in d['nodes']),'source node transforms unsupported');p=d['meshes'][0]['primitives'][0];need(p.get('mode',4)==4 and set(p['attributes'])=={'POSITION','NORMAL','TEXCOORD_0'},'unexpected companion primitive');a=p['attributes'];v=acc(d,data,a['POSITION'],'VEC3',(5126,)).astype(float);n=acc(d,data,a['NORMAL'],'VEC3',(5126,)).astype(float);uv=acc(d,data,a['TEXCOORD_0'],'VEC2',(5126,)).astype(float);t=acc(d,data,p['indices'],'SCALAR',(5123,5125)).reshape(-1,3).astype(int);need(len(v)==len(n)==len(uv) and np.isfinite(v).all() and np.isfinite(n).all() and np.isfinite(uv).all() and t.min()>=0 and t.max()<len(v) and np.all((uv>=0)&(uv<=1)),'bad card attributes');need(np.max(abs(np.linalg.norm(n,axis=1)-1))<1e-5,'bad source normals');m=d['materials'][p['material']];pbr=m['pbrMetallicRoughness'];need(m.get('alphaMode')=='MASK' and m.get('doubleSided') is True and 0<m['alphaCutoff']<1,'source alpha material required');slots=[pbr['baseColorTexture']['index'],m['normalTexture']['index'],pbr['metallicRoughnessTexture']['index']];tex=[png_bytes(d,data,i) for i in slots];need(len(set(slots))==3,'expected three unique texture slots');return {'sha256':sha(raw),'vertices':v,'normal':n,'uv':uv,'triangles':t,'material':m,'textures':tex}

def tangents(v,t,uv,n):
    a=v[t[:,1]]-v[t[:,0]];b=v[t[:,2]]-v[t[:,0]];u=uv[t[:,1]]-uv[t[:,0]];w=uv[t[:,2]]-uv[t[:,0]];det=u[:,0]*w[:,1]-u[:,1]*w[:,0];need(np.all(abs(det)>1e-15),'zero UV determinant');ta=(a*w[:,1,None]-b*u[:,1,None])/det[:,None];bt=(-a*w[:,0,None]+b*u[:,0,None])/det[:,None];x=np.zeros_like(v);y=np.zeros_like(v);area=np.linalg.norm(np.cross(a,b),axis=1);need(np.all(area>1e-12),'degenerate card triangle')
    for i in range(3):np.add.at(x,t[:,i],ta*area[:,None]);np.add.at(y,t[:,i],bt*area[:,None])
    x-=n*np.sum(x*n,axis=1,keepdims=True);length=np.linalg.norm(x,axis=1);need(np.all(length>1e-12),'tangent collapse');x/=length[:,None];sign=np.where(np.sum(np.cross(n,x)*y,axis=1)<0,-1.,1.);return np.column_stack((x,sign))

def append_textured(body,h,card):
    v=card['vertices']+np.asarray(h['head_origin_body_m']);t=card['triangles'];n=card['normal'];uv=card['uv'];tan=tangents(v,t,uv,n);g=GLB();g.d=copy.deepcopy(body['document']);g.bin=bytearray(body['data']);head=body['names'].index(h['head_joint']);oldnode=next(x for x in g.d['nodes'] if 'mesh'in x)
    attrs={'POSITION':g.accessor(v.tolist(),'VEC3',target=34962,bounds=True),'NORMAL':g.accessor(n.tolist(),'VEC3',target=34962),'TEXCOORD_0':g.accessor(uv.tolist(),'VEC2',target=34962),'TANGENT':g.accessor(tan.tolist(),'VEC4',target=34962),'JOINTS_0':g.accessor([(head,0,0,0)]*len(v),'VEC4',5123,34962),'WEIGHTS_0':g.accessor([(1.,0.,0.,0.)]*len(v),'VEC4',target=34962)}
    # Keep original PNG bytes, only reindex the texture references. Authored tint is explicit.
    slot=[]
    for i,raw in enumerate(card['textures']):
        g.d['images'].append({'bufferView':g.view(raw),'mimeType':'image/png','name':('hair_basecolor_alpha','hair_normal','hair_roughness')[i]});g.d['textures'].append({'source':len(g.d['images'])-1});slot.append(len(g.d['textures'])-1)
    mat=copy.deepcopy(card['material']);mat['name']='companion_strand_mask';pbr=mat['pbrMetallicRoughness'];pbr['baseColorTexture']['index']=slot[0];pbr['metallicRoughnessTexture']['index']=slot[2];pbr['baseColorFactor']=[.055,.035,.024,1.];mat['normalTexture']['index']=slot[1];mi=len(g.d['materials']);g.d['materials'].append(mat)
    prim={'attributes':attrs,'indices':g.accessor(t.ravel().tolist(),'SCALAR',5125,34963),'material':mi,'mode':4};g.d['meshes'].append({'name':'companion_strand_hair','primitives':[prim]});g.d['scenes'][g.d['scene']]['nodes'].append(g.node({'name':'companion_strand_hair','mesh':len(g.d['meshes'])-1,'skin':oldnode['skin']}));return g.bytes(),v

def decode_assembly(path,body,h,card):
    raw,d,data=parse_glb(path);old=body['document'];need(data[:len(body['data'])]==body['data'] and set(d)==set(old),'body BIN or root schema changed');delta={'nodes':1,'meshes':1,'materials':1,'accessors':7,'bufferViews':10,'images':3,'textures':3}
    for k,value in old.items():
        if k in delta:need(d[k][:len(value)]==value and len(d[k])==len(value)+delta[k],'body descriptor changed: '+k)
        elif k=='scenes':rest=copy.deepcopy(d[k]);need(rest[old['scene']]['nodes'].pop()==len(old['nodes']) and rest==value,'body scenes changed')
        elif k=='buffers':need(d[k]==[{'byteLength':len(data)}],'assembled buffer mismatch')
        else:need(d[k]==value,'body '+k+' changed')
    node=d['nodes'][-1];need(node=={'name':'companion_strand_hair','mesh':len(old['meshes']),'skin':0},'hair skin mismatch');p=d['meshes'][-1]['primitives'][0];a=p['attributes'];v=acc(d,data,a['POSITION'],'VEC3',(5126,)).astype(float);t=acc(d,data,p['indices'],'SCALAR',(5125,)).reshape(-1,3).astype(int);n=acc(d,data,a['NORMAL'],'VEC3',(5126,));uv=acc(d,data,a['TEXCOORD_0'],'VEC2',(5126,));tan=acc(d,data,a['TANGENT'],'VEC4',(5126,));j=acc(d,data,a['JOINTS_0'],'VEC4',(5123,));w=acc(d,data,a['WEIGHTS_0'],'VEC4',(5126,));err=float(np.max(np.linalg.norm(v-card['vertices']-np.asarray(h['head_origin_body_m']),axis=1)));need(err<=ROOT_TOL and np.array_equal(t,card['triangles']) and np.array_equal(uv,card['uv']) and np.array_equal(n,card['normal']),'card attributes changed');need(np.all(j[:,0]==body['names'].index(h['head_joint'])) and np.all(w[:,0]==1) and np.all(w[:,1:]==0),'hair weights changed');need(np.max(abs(np.linalg.norm(tan[:,:3],axis=1)-1))<1e-5 and np.max(abs(np.sum(tan[:,:3]*n,axis=1)))<1e-5 and np.all(abs(tan[:,3])==1),'tangent check failed');mat=d['materials'][p['material']];pr=mat['pbrMetallicRoughness'];need(mat['alphaMode']=='MASK' and mat['alphaCutoff']==card['material']['alphaCutoff'] and mat['doubleSided'] is True,'alpha descriptor changed');tex=[png_bytes(d,data,i) for i in [pr['baseColorTexture']['index'],mat['normalTexture']['index'],pr['metallicRoughnessTexture']['index']]];need(tex==card['textures'],'embedded PNG bytes changed');return {'vertices':v,'triangles':t,'uv':uv,'material':mat,'textures':tex,'source_position_max_error_m':err,'sha256':sha(raw),'body_prefix_exact':True}

def card_sample_count(binding,settings,allocation):
    need(allocation in ('uniform','adaptive'),'unknown segment allocation')
    samples=settings['samples'];cross=settings['cross_segments']
    if allocation=='adaptive':
        k=np.asarray(binding.get('longitudinal_knots',[]),float)
        need(k.ndim==1 and 3<=len(k)<=64 and np.isfinite(k).all() and k[0]==0 and k[-1]==1 and np.all(np.diff(k)>0),'invalid adaptive knots')
        samples=len(k)
    else:need('longitudinal_knots' not in binding,'unexpected adaptive knots')
    need(binding['triangle_count']==2*(samples-1)*cross,'card triangle count mismatch')
    return samples

def verify_source(groomdir,master,h,scalp,lod):
    irpath=groomdir/'groom.hairir.json';binding_check(h,irpath,groomdir/'groom-binding.json');ir=load(irpath);need(ir['scalp']==h['scalp'] and ir['schema_version']=='0.3.0','stale HairIR');need(all(x['root_binding']['kind']=='scalp_barycentric' for x in ir['guides']),'only scalp roots in textured diagnostic');sdir=groomdir/'strands';adir=groomdir/'atlas';sr=load(sdir/'strand-report.json');ar=load(adir/'card-lod-report.json');need(sr['status']=='PASS_GEOMETRY_ONLY' and sr['source_hairir_sha256']==sha(irpath.read_bytes()) and sr['scalp_sha256']==h['scalp']['sha256'] and sr['glb_sha256']==sha((sdir/'strands.glb').read_bytes()),'stale strand master');need(ar['status']=='PASS_GEOMETRY_ATLAS_DIAGNOSTIC' and ar['source_npz_sha256']==sha((sdir/'strands.npz').read_bytes()),'stale atlas');q=next(x for x in ar['lods'] if x['id']==lod);card=read_card_asset(adir/(lod+'.glb'));need(q['glb_sha256']==card['sha256'] and q['triangles']==len(card['triangles']) and q['vertices']==len(card['vertices']),'atlas card export mismatch');atlas=load(adir/'atlas-manifest.json');need(atlas['source_hashes']['strands.npz']==sha((sdir/'strands.npz').read_bytes()) and atlas['source_hashes']['strand-bindings.json']==sha((sdir/'strand-bindings.json').read_bytes()),'atlas source hash mismatch')
    for raw,filename,mode in zip(card['textures'],('basecolor-alpha.png','normal.png','metallic-roughness.png'),('RGBA','RGB','RGB')):
        need(np.array_equal(np.asarray(Image.open(io.BytesIO(raw)).convert(mode)),np.asarray(Image.open(adir/filename).convert(mode))),'atlas pixels changed')
    meta=load(sdir/'strand-bindings.json');need(0<len(meta)<=10000 and len(meta)==sr['strand_count'],'fiber count mismatch');guide={x['id']:x for x in ir['guides']};scv=np.asarray(scalp['vertices_m']);sct=np.asarray(scalp['triangles']);ftri=[];fbary=[];root=[]
    with np.load(sdir/'strands.npz',allow_pickle=False) as f:
        points=np.array(f['points_m']);radii=np.array(f['radius_m']);need(points.ndim==3 and points.shape[0]==len(meta) and points.shape[2]==3 and radii.shape==points.shape[:2] and np.isfinite(points).all(),'bad fibers');fiber_roots=points[:,0]
    for m in meta:
        b=m['root_binding'];g=guide[m['guide_id']];need(b['kind']=='scalp_barycentric' and b['triangle']==g['root_binding']['triangle'] and m['region']==g['region'],'fiber source changed');tr=b['triangle'];w=np.array(b['barycentric']);need(0<=tr<len(sct) and np.min(w)>=0 and abs(w.sum()-1)<1e-6,'fiber barycentric failure');ftri.append(tr);fbary.append(w);root.append(w@scv[sct[tr]])
    root=np.array(root);need(np.max(np.linalg.norm(fiber_roots-root,axis=1))<=ROOT_TOL,'fiber rest roots changed');bindings=load(adir/(lod+'-bindings.json'));all_settings=load(groomdir/'card-settings.json');settings=next(x for x in all_settings['lods'] if x['id']==lod);allocation=all_settings.get('segment_allocation','uniform');need(all_settings['projection_mode']=='split_subclumps','unsupported clustering');cross=settings['cross_segments'];split=settings['split'];swatches={tuple(x['key']):x for x in atlas['swatches']};by_id={m['id']:i for i,m in enumerate(meta)};groups=[];rows=[];offset=0;tri_offset=0;used=set()
    for x in bindings:
        key=(split,x['region'],x['guide_id'],x['subcluster']);fiber=[by_id[i] for i in swatches[key]['fiber_ids']];need(len(fiber)==x['source_fiber_count'] and all(meta[i]['guide_id']==x['guide_id'] and meta[i]['subclump']%split==x['subcluster'] for i in fiber),'card membership changed');need(not used.intersection(fiber),'duplicate fiber membership');used.update(fiber);need(x['first_vertex']==offset and x['first_triangle']==tri_offset  ,'card layout mismatch');n=card_sample_count(x,settings,allocation)*(cross+1);need(np.all((card['triangles'][tri_offset:tri_offset+x['triangle_count']]>=offset)&(card['triangles'][tri_offset:tri_offset+x['triangle_count']]<offset+n)),'card index membership');rows.append(list(range(offset,offset+cross+1)));groups.append(fiber);offset+=n;tri_offset+=x['triangle_count']
    need(used==set(range(len(meta))) and offset==len(card['vertices']) and tri_offset==len(card['triangles']),'incomplete card layout');need(tri_offset==len(bindings)*2*(settings['samples']-1)*cross and tri_offset<=settings['triangle_budget'],'adaptive global budget mismatch');return card,np.array(ftri),np.array(fbary),np.array(root),rows,groups,sr,ar

def sampled_qa(body,h,scalp,decoded,ftri,fbary,root,rows,groups,collision=True):
    from vtkmodules.vtkFiltersCore import vtkImplicitPolyDataDistance
    v=decoded['vertices'];t=decoded['triangles'];sf=np.asarray(scalp['triangles']);mapping=np.asarray(h['source_vertex_indices']);head=body['names'].index(h['head_joint']);_,first,inv=np.unique(body['vertices'],axis=0,return_index=True,return_inverse=True);faces=inv[body['triangles']];edges=np.unique(np.sort(np.concatenate((faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]])),axis=1),axis=0,return_counts=True)[1];need(np.all(edges==2),'closed welded collision body required');he=np.unique(np.sort(np.concatenate((t[:,[0,1]],t[:,[1,2]],t[:,[2,0]])),axis=1),axis=0);poses=[('rest',None,0.)]+[(f'{c}@{s:.2f}',c,s) for c in body['tracks'] for s in (.25,.5,.75)];npts=len(v)+len(t)+len(he);need(npts*len(poses)<=MAX_SAMPLES,'collision sample budget exceeded');reports=[];maxroot=0.;maxpen=0.;sumhits=0;rootworld=root[:,[0,2,1]].copy();rootworld[:,2]*=-1;rootworld+=np.asarray(h['head_origin_body_m'])
    for name,clip,ts in poses:
        bv,_,m=evaluate(body,clip,ts);hp=deform(v,m[head]);expect=np.einsum('ni,nij->nj',fbary,bv[mapping[sf[ftri]]]);fiber=deform(rootworld,m[head]);e=float(np.max(np.linalg.norm(fiber-expect,axis=1)));actual=np.array([hp[r].mean(axis=0) for r in rows]);targets=np.array([expect[g].mean(axis=0) for g in groups]);e=max(e,float(np.max(np.linalg.norm(actual-targets,axis=1))));need(e<=ROOT_TOL,'animated card/fiber root residual exceeds 1 um');maxroot=max(e,maxroot);need(np.max(np.linalg.norm(bv-bv[first][inv],axis=1))<=ROOT_TOL,'posed seam gap');row={'pose':name,'max_root_error_m':e}
        if collision:
            dist=vtkImplicitPolyDataDistance();mesh=vtk_mesh(bv[first],faces);dist.SetInput(mesh);points=np.concatenate((hp,hp[t].mean(axis=1),hp[he].mean(axis=1)));ds=np.array([dist.EvaluateFunction(p) for p in points]);need(np.isfinite(ds).all(),'signed distance failure');hits=int((ds < -PENETRATION_TOL).sum());pen=max(0.,float(-ds.min()));maxpen=max(maxpen,pen);sumhits+=hits;row.update({'samples':len(points),'penetrating_samples':hits,'max_penetration_m':pen});
        reports.append(row);print(name,row,flush=True)
    return {'status':('PASS_SAMPLED' if sumhits==0 else 'FAIL_SAMPLED') if collision else 'NOT_TESTED','pose_count':len(poses),'fiber_roots':len(root),'card_roots':len(rows),'max_root_error_m':maxroot,'total_samples':npts*len(poses) if collision else 0,'penetrating_samples':sumhits if collision else None,'max_penetration_m':maxpen if collision else None,'penetration_threshold_m':PENETRATION_TOL,'poses':reports,'scope':'Rigid-head, sampled card geometry incl transparent portions, no continuous triangle/time, dynamics, self or hair-hair collision certification.'}

def run(master,groomdir,companion,out,lod='LOD1',compile_assets=False,collision=True):
    start=time.perf_counter();need(not out.exists() and not out.resolve().is_relative_to(master.resolve()),'output must be new and outside master');pins=pin_strands(companion);
    if load(groomdir/'card-settings.json').get('segment_allocation')=='adaptive':
        raw=(companion/'scripts/adaptive_lod.py').read_bytes();expected='bcff5bc5365fd8a138425daea1dd6cba0fa96661';need(git_blob(raw)==expected,'untested adaptive allocator');pins['adaptive_lod.py']={'git_blob':expected,'sha256':sha(raw)}
    original,h,b,scalp=read_master(master);binding_check(h,groomdir/'groom.hairir.json',groomdir/'groom-binding.json');need(load(groomdir/'groom.hairir.json')['scalp']==h['scalp'],'stale scalp descriptor');
    if compile_assets:
        run_companion(companion,'native_strands.py',groomdir/'groom.hairir.json',master/'scalp/scalp.json',groomdir/'strand-settings.json',groomdir/'strands');run_companion(companion,'strand_cards.py',groomdir/'groom.hairir.json',master/'scalp/scalp.json',groomdir/'strands',groomdir/'card-settings.json',groomdir/'atlas')
    card,ft,fb,r,rows,groups,sr,ar=verify_source(groomdir,master,h,scalp,lod);out.mkdir(parents=True);raw,_=append_textured(b,h,card);path=out/'character.glb';path.write_bytes(raw);dec=decode_assembly(path,b,h,card);q=sampled_qa(b,h,scalp,dec,ft,fb,r,rows,groups,collision);need(file_hashes(master)==original,'body master changed');qout={'skill_version':'3.4.0-alpha','status':'DIAGNOSTIC_PASS' if q['status']=='PASS_SAMPLED' else 'REVIEW_REQUIRED','body_sha256':original['body.glb'],'body_master_unchanged':True,'scalp_revision':h['scalp_revision'],'scalp_sha256':h['scalp']['sha256'],'companion_modules':pins,'strand_count':sr['strand_count'],'atlas_size_px':ar['atlas_size_px'],'mean_swatch_coverage':ar['mean_swatch_coverage'],'offline_mip_max_raw_drift':ar['offline_mip_max_raw_drift'],'offline_mip_max_scaled_drift':ar['offline_mip_max_scaled_drift'],'selected_lod':lod,'lods':ar['lods'],'hair_triangles':len(dec['triangles']),'body_triangles':len(b['triangles']),'glb_sha256':dec['sha256'],'source_card_glb_sha256':card['sha256'],'body_prefix_exact':True,'embedded_texture_sha256':[sha(x) for x in dec['textures']],'alpha_mode':'MASK','alpha_cutoff':dec['material']['alphaCutoff'],'source_card_position_error_m':dec['source_position_max_error_m'],'qa':q,'duration_s':round(time.perf_counter()-start,3),'additional_paid_api_calls':0,'provider_free_entitlement':'UNVERIFIED','limitations':['Authored synthetic scalp and guides; production anatomy and real reference likeness REVIEW_REQUIRED.','Companion swept fiber projection, not DCC/PBR or dense tangent-space bake; offline mip metrics only.','Rigid-head hair only; no hair dynamics, continuous collision, engine or independent Agent validation.']};(out/'qa.json').write_bytes(dump(qout));return qout

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('master',type=Path);p.add_argument('groomdir',type=Path);p.add_argument('out',type=Path);p.add_argument('--hair-skill',type=Path,required=True);p.add_argument('--lod',choices=('LOD0','LOD1','LOD2'),default='LOD1');p.add_argument('--compile',action='store_true');p.add_argument('--roots-only',action='store_true');a=p.parse_args();r=run(a.master,a.groomdir,a.hair_skill,a.out,a.lod,a.compile,not a.roots_only);print(json.dumps({k:r[k] for k in ('status','hair_triangles','strand_count','glb_sha256','duration_s')},indent=2))
