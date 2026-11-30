"""Pinned layered-head eyelid margin diagnostic: skin-anchored open overlays.
Not a physical tear film, caruncle, blink rig or anatomical acceptance.
"""
import argparse, copy, json, time, shutil
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from PIL import Image, ImageDraw
from native_mesh import compile_ir, GLB
from textured_assembly import parse_glb, acc
from reference_head import require, sha, dump, SOURCE_SHA, LICENSE_SHA, BLOB, UPSTREAM
from ocular_refine import read_parts, read_cage, POSES
from ocular_layers import read_layered, layer_gate, samples, distance, mesh, render_layers, visible_optical_parts
from reference_wireframe import depth_part

SCALE=20000.; SIZE=768; NX=97; NY=5
TRIALS=(('buried',-.00012,.00036),('near',.00006,.00036),('balanced',.00010,.00036),('raised',.00035,.00036),('wide',.00010,.00150))
TARGET_MM=.095


def front_depth(part,pivot):
    pts=(part['v'].astype(float)-pivot)*[1.,-1.,1.];pts[:,:2]=pts[:,:2]*SCALE+SIZE/2
    d=np.full((SIZE,SIZE),-np.inf);depth_part(pts,part['t'],d);return d


def aperture(skin,env,pivot):
    sd,ed=front_depth(skin,pivot),front_depth(env,pivot);mask=np.isfinite(ed)&(ed>sd);ys,xs=np.where(mask)
    require(len(xs)>40000 and xs.min()>2 and xs.max()<SIZE-3 and ys.min()>2 and ys.max()<SIZE-3,'invalid visible aperture')
    lo,hi=int(xs.min()),int(xs.max());span=hi-lo;cols=np.arange(lo+int(.12*span),hi-int(.12*span)+1);bounds=[]
    for x in cols:
        row=np.flatnonzero(mask[:,x]);require(len(row)>35 and len(row)==row[-1]-row[0]+1,'fragmented aperture');bounds.append([row[0],row[-1]+1.])
    bounds=np.asarray(bounds,float);x=np.linspace(cols[0],cols[-1],NX);paths=np.column_stack((np.interp(x,cols,bounds[:,0]),np.interp(x,cols,bounds[:,1])))
    return {'x':(x+.5-SIZE/2)/SCALE+pivot[0],'upper':pivot[1]-(paths[:,0]-SIZE/2)/SCALE,'lower':pivot[1]-(paths[:,1]-SIZE/2)/SCALE,'pixels':int(mask.sum()),'span_mm':span/SCALE*1000},mask,sd


class FrontSampler:
    def __init__(self,skin,pivot):
        v=skin['v'].astype(float);t=skin['t'];xyz=v[t];lo=xyz.min(1);hi=xyz.max(1)
        ok=(hi[:,0]>pivot[0]-.020)&(lo[:,0]<pivot[0]+.020)&(hi[:,1]>pivot[1]-.018)&(lo[:,1]<pivot[1]+.018)&(hi[:,2]>pivot[2]+.003)
        self.ids=np.flatnonzero(ok);self.tri=xyz[ok];self.a=self.tri[:,0];self.b=self.tri[:,1]-self.a;self.c=self.tri[:,2]-self.a;self.det=self.b[:,0]*self.c[:,1]-self.b[:,1]*self.c[:,0];self.valid=self.det>1e-13
        require(self.valid.sum()>100,'no front-facing orbital surface')
    def hit(self,xy):
        d=xy-self.a[:,:2];det=np.where(self.valid,self.det,1.);u=(d[:,0]*self.c[:,1]-d[:,1]*self.c[:,0])/det;v=(self.b[:,0]*d[:,1]-self.b[:,1]*d[:,0])/det
        good=self.valid&(u>=-1e-10)&(v>=-1e-10)&(u+v<=1+1e-10);z=np.where(good,self.a[:,2]+u*self.b[:,2]+v*self.c[:,2],-np.inf);i=int(z.argmax());require(np.isfinite(z[i]),'missing front skin anchor')
        w=np.array([1-u[i]-v[i],u[i],v[i]]);p=w@self.tri[i];require(np.max(abs(p[:2]-xy))<1e-10,'anchor projection drift');return p,int(self.ids[i]),w


def strip(trace,skin,pivot,kind,lift,width):
    require(kind in ('upper','lower') and np.isfinite([lift,width]).all() and -.0003<=lift<=.0005 and .0001<=width<=.002,'strip configuration')
    sign=1. if kind=='upper' else -1.;sampler=FrontSampler(skin,pivot);points=[];records=[]
    for i,(x,y) in enumerate(zip(trace['x'],trace[kind])):
        taper=.35+.65*np.sin(np.pi*i/(NX-1))**.65
        for j in range(NY):
            offset=.00018+width*taper*j/(NY-1);p,idx,w=sampler.hit(np.array([x,y+sign*offset]));n=w@skin['n'][skin['t'][idx]];n=n/np.linalg.norm(n);points.append(p+lift*n);records.append([idx,*w.tolist()])
    t=[]
    for i in range(NX-1):
        for j in range(NY-1):
            a=i*NY+j;b=a+NY;c=b+1;d=a+1;t.extend([[a,b,c],[a,c,d]] if sign>0 else [[a,c,b],[a,d,c]])
    uv=np.array([[i/(NX-1),j/(NY-1)] for i in range(NX) for j in range(NY)],np.float32)
    return {'v':np.asarray(points,np.float32),'t':np.asarray(t,np.int64),'uv':uv},np.asarray(records,float)


def open_strip_topology(p):
    v,t=p['v'].astype(float),p['t'];require(v.shape==(NX*NY,3) and t.shape==((NX-1)*(NY-1)*2,3) and np.isfinite(v).all() and t.min()>=0 and t.max()<len(v),'strip dimensions')
    e=np.concatenate([t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]]);u,inv,counts=np.unique(np.sort(e,axis=1),axis=0,return_inverse=True,return_counts=True);area=np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]]);imbalance=np.bincount(inv,weights=np.where(e[:,0]<e[:,1],1,-1))
    q={'vertices':len(v),'triangles':len(t),'boundary_edges':int((counts==1).sum()),'nonmanifold_edges':int((counts>2).sum()),'winding_errors':int(((counts==2)&(imbalance!=0)).sum()),'degenerate_faces':int((np.linalg.norm(area,axis=1)<1e-12).sum()),'nonfront_faces':int((area[:,2]<=0).sum())};q['pass']=q['boundary_edges']==2*(NX+NY-2) and all(q[k]==0 for k in ('nonmanifold_edges','winding_errors','degenerate_faces','nonfront_faces'));return q


def qualify(q):
    return bool(q['topology']['pass'] and np.isfinite([q['skin_min_mm'],q['skin_max_mm'],q['anchor_error_mm'],q['width_mm']]).all() and q['skin_min_mm']<=q['skin_max_mm'] and q['skin_min_mm']>=.015 and q['skin_max_mm']<=.20 and q['anchor_error_mm']<=.001 and .10<=q['width_mm']<=.60 and [x['pose'] for x in q['gaze']]==[x[0] for x in POSES] and all(x['min_mm']>=.10 and x['inside']==0 for x in q['gaze']) and q['rest_occluded_pixels']==0 and q['visible_pixels']>=80)


def verify_strip(p,anchors,skin,env,pivot,lift,width,mask,sd):
    require(anchors.shape==(NX*NY,4) and np.isfinite(anchors).all(),'anchor records');ids=anchors[:,0].astype(int);w=anchors[:,1:];require(np.array_equal(ids,anchors[:,0]) and ids.min()>=0 and ids.max()<len(skin['t']) and np.all(w>=-1e-8) and np.max(abs(w.sum(1)-1))<1e-8,'invalid barycentric anchors')
    original=np.einsum('ij,ijk->ik',w,skin['v'].astype(float)[skin['t'][ids]]);delta=p['v'].astype(float)-original;n=np.einsum('ij,ijk->ik',w,skin['n'][skin['t'][ids]]);n=n/np.linalg.norm(n,axis=1)[:,None];err=float(np.linalg.norm(delta-lift*n,axis=1).max()*1000)
    s=samples(p);d=distance(s,skin);gaze=[]
    for n,pitch,yaw in POSES:
        rot=Rotation.from_euler('xy',[pitch,yaw],degrees=True).as_matrix();ev=((env['v'].astype(float)-pivot)@rot.T+pivot).astype(np.float32);ds=distance(s,{'v':ev,'t':env['t']});gaze.append({'pose':n,'samples':len(ds),'min_mm':float(ds.min()),'inside':int((ds<0).sum())})
    pd=front_depth(p,pivot);show=np.isfinite(pd)&(pd>sd);q={'topology':open_strip_topology(p),'samples':len(s),'skin_min_mm':float(d.min()),'skin_max_mm':float(d.max()),'skin_p05_mm':float(np.percentile(d,5)),'skin_p95_mm':float(np.percentile(d,95)),'anchor_error_mm':err,'width_mm':width*1000,'gaze':gaze,'visible_pixels':int(show.sum()),'rest_occluded_pixels':int((show&mask).sum()),'min_eye_gap_mm':min(x['min_mm'] for x in gaze)};q['pass']=qualify(q);return q


def read_input(layered,ocular):
    paths=[layered/'report.json',layered/'selected/head.glb',layered/'selected/head.meshir.json',layered/'selected/iris-planar.png',layered/'selected-quad-cage.obj',ocular/'report.json',ocular/'fit_a/head.glb'];require(all(p.is_file() and not p.is_symlink() and 0<p.stat().st_size<=16*1024*1024 for p in paths),'input budget');hashes=[sha(p) for p in paths];r=json.loads(paths[0].read_text());o=json.loads(paths[5].read_text());require(r['status']=='LAYERED_OCULAR_DIAGNOSTIC_PASS' and r['selected']=='balanced_plane' and r['production_visual']=='REVIEW_REQUIRED' and r['exact_pose_rows_equal_baseline'] and r['exact_total_samples']==80130 and r['baseline_unchanged'] and o['status']=='OCULAR_DIAGNOSTIC_PASS' and r['source_provenance']==o['source_provenance'] and r['exact_pose_rows']==o['exact_pose_rows'],'unsupported prior diagnostic')
    prov=r['source_provenance'];require(prov['license']=='CC0-1.0' and prov['sha256']==SOURCE_SHA and prov['license_sha256']==LICENSE_SHA and prov['git_blob_sha1']==BLOB and prov['commit']==UPSTREAM,'unapproved reference provenance')
    require(len(r['exact_pose_rows'])==10 and sum(q['samples'] for q in r['exact_pose_rows'])==80130 and all(q['pass'] and q['inside_samples']==0 for q in r['exact_pose_rows']),'invalid previous pose rows')
    for k,i in [('selected_glb_sha256',1),('selected_meshir_sha256',2),('selected_iris_texture_sha256',3),('selected_cage_sha256',4),('baseline_glb_sha256',6)]:require(r[k]==hashes[i],'stale input '+k)
    require(o['selected_glb_sha256']==hashes[6],'stale ocular envelope');ir=json.loads(paths[2].read_text());parts=read_layered(paths[1],ir,paths[3]);old=read_parts(paths[6]);quads=read_cage(paths[4],parts[0]['v'],parts[0]['t']);require(len(quads)==17246 and len(parts)==9 and all(np.array_equal(parts[0][k],old[0][k]) for k in ('v','t','n','uv')),'skin parity');envs=[];pivots=[]
    for i,e in enumerate(old[1:]):
        q,env=layer_gate(parts[1+4*i:5+4*i],r['layer_meta'][i],e);require(q['pass'] and q==r['exact_layer_gates'][i],'stale layer evidence');envs.append(env);pivots.append(np.asarray(r['layer_meta'][i]['pivot']))
    return paths,hashes,r,ir,parts,old,envs,pivots


def append_glb(base,newparts,dest):
    # Preserve nine original nodes, accessors, materials and binary data; append only.
    _,g,data=parse_glb(base);g=copy.deepcopy(g);buf=bytearray(data);base_len=len(buf);require(base_len%4==0 and len(g['buffers'])==1 and not g.get('skins') and not g.get('animations'),'unsupported source GLB')
    ir={'version':1,'axes':'Y_UP_Z_FORWARD_METERS','joints':[],'materials':[{'id':'upper_margin','base_color':[.38,.32,.33,1],'roughness':.50},{'id':'lower_tearline','base_color':[.64,.50,.47,1],'roughness':.18}],'parts':newparts}
    raw,comp=compile_ir(ir,dest.parent);tmp=dest.parent/'margin-only.glb';tmp.write_bytes(raw);_,q,b=parse_glb(tmp);require(not q.get('images') and len(q['nodes'])==4,'unexpected overlay payload');shifts={k:len(g[k]) for k in ('bufferViews','accessors','materials','meshes','nodes')};buf.extend(b)
    for x in q['bufferViews']:x['byteOffset']=x.get('byteOffset',0)+base_len
    for x in q['accessors']:x['bufferView']+=shifts['bufferViews']
    for m in q['meshes']:
        for x in m['primitives']:x['attributes']={k:v+shifts['accessors'] for k,v in x['attributes'].items()};x['indices']+=shifts['accessors'];x['material']+=shifts['materials']
    for x in q['nodes']:x['mesh']+=shifts['meshes']
    for k in shifts:g[k].extend(q[k])
    g['scenes'][g.get('scene',0)]['nodes'].extend(range(shifts['nodes'],len(g['nodes'])));g['buffers'][0]['byteLength']=len(buf);glb=GLB();glb.d=g;glb.bin=buf;dest.write_bytes(glb.bytes());return comp,ir


def exact_parts(base,dest,authored):
    _,g0,b0=parse_glb(base);_,g,b=parse_glb(dest);require(b[:len(b0)]==b0,'original BIN changed')
    for k in ('nodes','meshes','materials','bufferViews','accessors','images','textures','samplers'):require(g.get(k,[])[:len(g0.get(k,[]))]==g0.get(k,[]),'original '+k+' changed')
    require(g['extensionsUsed']==g0['extensionsUsed'] and g['extensionsRequired']==g0['extensionsRequired'] and len(g['nodes'])==13,'scope/material changed');out=[]
    for n,m in zip(g['nodes'][9:],authored):
        require(n['name']==m['id'] and set(n)=={'name','mesh'},'margin node transform');p=g['meshes'][n['mesh']]['primitives'][0];a=p['attributes'];v=acc(g,b,a['POSITION'],'VEC3',(5126,));t=acc(g,b,p['indices'],'SCALAR',(5125,5123)).reshape(-1,3).astype(np.int64);uv=acc(g,b,a['TEXCOORD_0'],'VEC2',(5126,));norm=acc(g,b,a['NORMAL'],'VEC3',(5126,));mat=g['materials'][p['material']];require(np.array_equal(v,np.asarray(m['positions'],np.float32)) and np.array_equal(t,np.asarray(m['faces'],np.int64)) and np.array_equal(uv,np.asarray(m['uv'],np.float32)) and np.max(abs(np.linalg.norm(norm,axis=1)-1))<1e-5 and mat['name']==m['material'] and mat['alphaMode']=='OPAQUE' and mat['doubleSided'] is False and mat['pbrMetallicRoughness']['roughnessFactor']==(.50 if m['material']=='upper_margin' else .18) and mat['pbrMetallicRoughness']['baseColorFactor']==([.38,.32,.33,1] if m['material']=='upper_margin' else [.64,.50,.47,1]),'margin export parity');out.append({'name':n['name'],'v':v,'t':t,'uv':uv,'n':norm.astype(float),'texture':None,'factor':np.array(mat['pbrMetallicRoughness']['baseColorFactor'][:3]),'material':m['material']})
    return out


def relative_visibility(prior,current):
    require(set(prior)==set(current)=={'front','three_quarter'},'visibility view inventory');rows=[]
    for view in ('front','three_quarter'):
        require(len(prior[view])==len(current[view])==4,'visibility part count')
        for a,b in zip(prior[view],current[view]):
            require((a['eye'],a['part'])==(b['eye'],b['part']) and a['selected_pixels']>0,'visibility correspondence');ratio=b['selected_pixels']/a['selected_pixels'];rows.append({'view':view,'eye':a['eye'],'part':a['part'],'prior_pixels':a['selected_pixels'],'selected_pixels':b['selected_pixels'],'ratio':ratio,'pass':bool((ratio==1. if view=='front' else .98<=ratio<=1.02) and b['pass'])})
    require(all(q['pass'] for q in rows),'layered optical visibility regression');return rows


def make_images(out,base,exact,pivots):
    s=700;views=[('front',(0,0,1)),('three_quarter',(1,.05,1))];im=Image.new('RGB',(s*2,60+2*(s+32)),(24,30,41));d=ImageDraw.Draw(im);d.text((16,10),'Exact GLB | Layered ocular baseline vs anchored eyelid margins',fill='white');d.text((16,32),'Matched CPU diffuse + approximate shell highlight. No physical tear film or optical proof.',fill='white')
    for j,(label,parts) in enumerate([('Baseline',base),('Margin diagnostic',exact)]):
        for i,(view,cam) in enumerate(views):
            p=render_layers(parts,cam,(0,1.700,.082),5300.,s);p.save(out/(label.lower().replace(' ','-')+'-'+view+'.png'));y=60+j*(s+32);im.paste(p,(i*s,y));d.text((i*s+15,y+s+7),label+' / '+view,fill='white')
    im.save(out/'comparison.jpg',quality=90)
    # Actual magnified right/left margin surfaces; false color explicitly diagnostic.
    s=640;sheet=Image.new('RGB',(s*2,56+3*(s+30)),(24,30,41));d=ImageDraw.Draw(sheet);d.text((14,10),'Actual GLB | magnified eyelid regions, same cameras and scale',fill='white');d.text((14,32),'Third row: false-color upper/lower overlay surfaces only; not final skin or tear-film shader.',fill='white')
    marked=copy.deepcopy(exact)
    for m in marked[9:]:m['factor']=np.array([.08,.26,.55] if m['material']=='upper_margin' else [.75,.23,.06])
    for j,(label,parts) in enumerate([('Baseline',base),('Selected',exact),('False-color margin',marked)]):
        for i,c in enumerate(pivots):
            img=render_layers(parts,(0,0,1),c+[0,0,.012],19000.,s);y=56+j*(s+30);sheet.paste(img,(i*s,y));d.text((i*s+12,y+s+6),label+' / '+('L' if i==0 else 'R'),fill='white')
    sheet.save(out/'detail.jpg',quality=91)


def run(layered,ocular,out):
    start=time.perf_counter();require(not out.exists(),'new output required');paths,hashes,r,ir,base,old,envs,pivots=read_input(layered,ocular);skin=base[0];out.mkdir(parents=True);traces=[];masks=[];deps=[]
    for e,c in zip(envs,pivots):
        tr,ma,sd=aperture(skin,e,c);traces.append(tr);masks.append(ma);deps.append(sd)
    trials={};candidates={}
    for label,lift,width in TRIALS:
        rows=[];ps=[];aa=[]
        for i,(trace,env,c,mask,sd) in enumerate(zip(traces,envs,pivots,masks,deps)):
            for kind in ('upper','lower'):
                p,a=strip(trace,skin,c,kind,lift,width);q=verify_strip(p,a,skin,env,c,lift,width,mask,sd);q.update({'eye':old[i+1]['name'],'kind':kind});rows.append(q);ps.append(p);aa.append(a)
        trials[label]={'lift_m':lift,'width_m':width,'rows':rows,'eligible':all(q['pass'] for q in rows)};candidates[label]=(ps,aa);print(label,[(round(q['skin_min_mm'],4),round(q['skin_max_mm'],4),q['rest_occluded_pixels'],round(q['min_eye_gap_mm'],4),q['visible_pixels']) for q in rows],trials[label]['eligible'],flush=True)
    require(not trials['buried']['eligible'] and not trials['raised']['eligible'] and not trials['wide']['eligible'],'negative controls accepted');eligible=[k for k,q in trials.items() if q['eligible']];require(eligible,'no eligible margin strip');selected=min(eligible,key=lambda k:sum(abs((q['skin_p05_mm']+q['skin_p95_mm'])/2-TARGET_MM) for q in trials[k]['rows']));ps,aa=candidates[selected];lift=trials[selected]['lift_m'];width=trials[selected]['width_m'];folder=out/'selected';folder.mkdir();authored=[]
    for i,p in enumerate(ps):
        side=old[i//2+1]['name'];kind=('upper','lower')[i%2];authored.append(mesh(side+'-'+kind+'-margin',p,'upper_margin' if kind=='upper' else 'lower_tearline'))
    dest=folder/'head.glb';comp,overlay=append_glb(paths[1],authored,dest);exact=exact_parts(paths[1],dest,authored);rows=[]
    for i,(p,a) in enumerate(zip(exact,aa)):
        j=i//2;q=verify_strip(p,a,skin,envs[j],pivots[j],lift,width,masks[j],deps[j]);q.update({'eye':old[j+1]['name'],'kind':('upper','lower')[i%2]});require(q==trials[selected]['rows'][i] and q['pass'],'exact exported margin gate drift');rows.append(q)
    source=copy.deepcopy(ir);source['purpose']='Layered ocular with separate skin-anchored open-eye margin overlays; not tear fluid.';source['materials']+=overlay['materials'];source['parts']+=authored;dump(folder/'head.meshir.json',source);shutil.copyfile(paths[3],folder/'iris-planar.png');shutil.copyfile(paths[4],out/'selected-quad-cage.obj');dump(out/'anchors.json',{'schema':'lid-margin-anchors-1','source_glb_sha256':hashes[1],'lift_m':lift,'width_m':width,'parts':[{'id':m['id'],'triangle_barycentric':a.tolist()} for m,a in zip(authored,aa)]});vis=visible_optical_parts(old,base+exact);require(all(x['pass'] for a in vis.values() for x in a),'optical regions lost');relative=relative_visibility(r['optical_visibility_diagnostic'],vis);make_images(out,base,base+exact,pivots);require([sha(p) for p in paths]==hashes,'input changed');q={'status':'EYELID_MARGIN_DIAGNOSTIC_PASS','production_visual':'REVIEW_REQUIRED','selected':selected,'input_sha256':dict(zip(['layer_report','layer_glb','layer_meshir','iris_texture','quad_cage','ocular_report','ocular_glb'],hashes)),'selected_glb_sha256':sha(dest),'selected_meshir_sha256':sha(folder/'head.meshir.json'),'anchors_sha256':sha(out/'anchors.json'),'prior_attributes_and_bin_exact':True,'baseline_unchanged':True,'skin_quads':r['skin_quads'],'prior_triangles':r['selected_triangles'],'selected_triangles':r['selected_triangles']+comp['triangles'],'added_triangles':comp['triangles'],'added_vertices':comp['vertices'],'prior_pose_samples_unchanged_by_geometry':r['exact_total_samples'],'sampled_margin_skin_points':sum(x['samples'] for x in rows),'sampled_margin_eye_pose_points':sum(y['samples'] for x in rows for y in x['gaze']),'exact_rows':rows,'trials':trials,'optical_visibility_diagnostic':vis,'relative_layered_visibility':relative,'seconds':round(time.perf_counter()-start,3),'limits':['Skin-attached open surface overlays; not actual tear meniscus, caruncle or lid thickness/rig. Trimmed canthi, neutral projected contour; no character-specific target.','Sampled distances in five static gaze poses, no blink, continuous or exact global triangle intersection. No master or HairIR changes.','CPU diffuse with approximate shell highlight, not PBR tear-film or optical validation. Independent Agent, device and production visual acceptance NOT_TESTED.']};dump(out/'report.json',q);return q


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('layered','ocular','out'):p.add_argument(n,type=Path)
    a=p.parse_args();r=run(a.layered,a.ocular,a.out);print(json.dumps({k:r[k] for k in ('status','selected','selected_triangles','sampled_margin_eye_pose_points','seconds')},indent=2))
