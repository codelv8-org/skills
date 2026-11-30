"""Bounded offline render density on retained Half-up HairIR, not a new runtime mesh."""
import argparse, json, shutil, time
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from scipy.ndimage import binary_dilation
from PIL import Image, ImageDraw
import trimesh
import hair_ir as hi
import anatomical_groom as ag
import regional_groom as rg
import native_strands as ns
import strand_preview as sp

MAX_CURVES=8192
VIEWS=(('front',0,0),('side',90,0),('rear',180,0),('hero',145,18))


def require(ok,msg):
    if not ok: raise ValueError(msg)


def load_source(source,scalp):
    source=Path(source);ir=hi.load(source/'hairir.json');require(hi.verify_bindings(ir,scalp)['status']=='PASS','exact HairIR/scalp binding required');sc=hi.load(scalp);v=np.array(sc['vertices_m']);f=np.array(sc['triangles']);ag.scalp_planes(v,f)
    require(np.max(abs(np.linalg.norm((v-rg.CENTER)/rg.AXES,axis=1)-1))<1e-6,'only retained ellipsoid scalp supported');meta=hi.load(source/'bindings.json');data=np.load(source/'curves.npz',allow_pickle=False);p=data['points_m'];r=data['radius_m'];require(p.shape==(768,36,3) and r.shape==p.shape[:2] and len(meta)==768 and np.isfinite(p).all() and np.all(np.isfinite(r)&(r>0)),'invalid exact prior');by={g['id']:g for g in ir['guides']};labels=rg.labels((v[f].mean(1)-rg.CENTER)/rg.AXES)
    for i,m in enumerate(meta):
        g=by[f'fiber-{i:04d}'];j=m['tie_index'];q=g['points_m'] if j is None else g['points_m']+by[g['id']+'-tail']['points_m'][1:];rb=g['root_binding'];require(j in (None,rg.J) and labels[m['triangle']]>=0 and m['region']==rg.REGIONS[labels[m['triangle']]] and np.array_equal(p[i],q) and rb['triangle']==m['triangle'] and rb['barycentric']==m['barycentric'],'source binding/region/curve mismatch')
    V,F=ns.tube_mesh(p,r,4);G=V[:,[0,2,1]].copy();G[:,2]*=-1;m=trimesh.load(source/'hair.glb',force='mesh',process=False);require(np.array_equal(m.faces,F) and m.vertices.shape==G.shape and np.max(abs(m.vertices-G))<1e-6,'runtime GLB differs from source curves')
    return p,r,meta,v,f,labels


def expand(p,r,meta,v,f,labels,count=6144,seed=903):
    require(type(count)==int and len(p)<=count<=MAX_CURVES and type(seed)==int and 0<=seed<2**32,'render density budget');require(p.shape==(768,36,3) and r.shape==p.shape[:2] and len(meta)==len(p),'prior shape');rng=np.random.default_rng(seed);n0=len(p);tri=v[f];area=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)/2;regions=np.array([rg.REGIONS.index(m['region']) for m in meta]);extra=count-n0;require(extra==0 or extra>=5,'at least one child per region');alloc=rg.allocate([area[labels==i].sum() for i in range(5)],[1.30,1.15,1.1,.95,1.],extra) if extra else np.zeros(5,int);planes=ag.scalp_planes(v,f);u=np.linspace(0,1,rg.K);rootfade=np.maximum(1-u*3,0)**2;tail=np.clip((np.arange(rg.K)-rg.J)/(rg.K-1-rg.J),0,1);wave=np.sin(np.pi*tail)**2
    paths=[p];rad=[np.broadcast_to(np.linspace(.00029,.000065,rg.K),(n0,rg.K)).copy()];bindings=[{**m,'parents':[i],'weights':[1.],'method':'retained_guide','flyaway':False} for i,m in enumerate(meta)];rejects=0;repairs=0
    for rid,n in enumerate(alloc):
        if not n:continue
        ii=np.flatnonzero(regions==rid);approved=np.flatnonzero(labels==rid);a=area[approved];cdf=np.cumsum(a)/a.sum();tree=cKDTree(p[ii,0]);j=np.searchsorted(cdf,(np.arange(n)+rng.random(n))/n);faces=approved[j];b=rng.dirichlet([1.6,1.6,1.6],n);root=np.einsum('ni,nij->nj',b,tri[faces]);ds,near=tree.query(root,k=3);parents=ii[near];w=1/np.maximum(ds,.0025)**2;w/=w.sum(1)[:,None];w*=.35;w[:,0]+=.65
        require(np.max(ds[:,0])<.035 and all(len({meta[k]['tie_index'] for k in row})==1 for row in parents),'unsupported root or tie class blend')
        q=np.einsum('ni,nijk->njk',w,p[parents]);q+=(root-q[:,0])[:,None,:]*rootfade[None,:,None];q[:,0]=root
        phase=rng.uniform(0,2*np.pi,n);off=(.00065*np.sin(2*np.pi*tail[None,:]+phase[:,None])+.00022*np.sin(5*np.pi*tail[None,:]+phase[:,None]*.7))*wave;fly=rng.random(n)<.018;off+=fly[:,None]*.004*np.sin(phase[:,None])*tail**2;q[:,:,0]+=off;q[:,:,1]+=.35*off*np.cos(phase[:,None]);rr=np.linspace(.00029,.000065,rg.K)[None,:]*rng.uniform(.82,1.18,(n,1));rr[fly]*=.62
        bad=ag.segment_hits(q[:,:-1],q[:,1:],*planes[:2]).any(1)
        for k in np.flatnonzero(bad):
            old=q[k].copy();tie=meta[int(parents[k,0])]['tie_index'];norm,d=planes[:2]
            if tie is None:fixed=ag.repair(old,norm,d,.008)
            else:
                aa=ag.repair(old[:tie+1],norm,d,.008);bb=ag.repair(old[tie:],norm,d,.008);fixed=None if aa is None or bb is None else np.vstack([aa,bb[1:]])
            if fixed is None:rejects+=1;continue
            q[k]=fixed;bad[k]=False;repairs+=1
        keep=~bad;paths.append(q[keep]);rad.append(rr[keep])
        for k in np.flatnonzero(keep):bindings.append({'region':rg.REGIONS[rid],'triangle':int(faces[k]),'barycentric':b[k].tolist(),'tie_index':meta[int(parents[k,0])]['tie_index'],'parents':parents[k].tolist(),'weights':w[k].tolist(),'method':'inferred_child','flyaway':bool(fly[k])})
    q=np.concatenate(paths);rr=np.concatenate(rad);require(len(q)+rejects==count and len(q)==len(bindings) and np.array_equal(q[:n0],p) and np.min(np.linalg.norm(np.diff(q,axis=1),axis=2))>1e-8,'invalid expansion');root_error=max(np.linalg.norm(np.asarray(m['barycentric'])@tri[m['triangle']]-a[0]) for m,a in zip(bindings,q));require(root_error<1e-8,'invalid child root');cross=int(ag.segment_hits(q[:,:-1],q[:,1:],*planes[:2]).sum());require(cross==0,'strict convex crossing');return q,rr,bindings,{'requested_curves':count,'curves':len(q),'points':len(q)*rg.K,'retained_guides':n0,'children':len(q)-n0,'rejected_children':rejects,'repaired_children':repairs,'max_root_error_m':float(root_error),'centerline_crossings':cross,'tie_slots':sum(m['tie_index'] is not None for m in bindings),'flyaway_children':sum(m['flyaway'] for m in bindings),'radius_range_mm':[float(rr.min()*1000),float(rr.max()*1000)],'array_bytes':q.nbytes+rr.nbytes,'inferred_only':True,'regions':{name:int(sum(m['region']==name for m in bindings)) for name in rg.REGIONS}}


def draw_views(p,r,v,f,labels,out,size=640):
    """Raster exact four-sided tubes in bounded chunks; dark diagnostic, not Cycles."""
    out.mkdir(parents=True,exist_ok=False);tex=np.ones((1,1,4),np.uint8)*255;scnorm=trimesh.Trimesh(v,f,process=False).vertex_normals;result={};buffers=[];origin=np.array([0,.025,.04]);extent=.45
    for name,a,b in VIEWS:
        a,b=np.radians([a,b]);view=np.array([np.sin(a)*np.cos(b),-np.cos(a)*np.cos(b),np.sin(b)]);right=np.cross([0,0,1.],view);right/=np.linalg.norm(right);up=np.cross(view,right);basis=np.stack([right,up,view],axis=1);light=-.45*right+.65*up+.65*view;light/=np.linalg.norm(light);fill=.75*right+.25*up+.2*view;fill/=np.linalg.norm(fill);buf=np.empty((size,size,3));buf[:]=[19,27,39];depth=np.full((size,size),-1e6);mask=np.zeros((size,size),np.uint8);q=(v-origin)@basis;sv=np.c_[q[:,0]*size/extent+size/2,-q[:,1]*size/extent+size/2,q[:,2]];uv=np.zeros((len(v),2));sp.raster(sv,f,scnorm,uv,tex,np.array([126,136,153.]),buf,depth,mask,view,light,fill,False,False);sd=depth.copy();capdepth=np.full_like(depth,-1e6);cap=np.zeros_like(mask);dummy=buf.copy();sp.raster(sv,f[labels>=0],scnorm,uv,tex,np.array([126,136,153.]),dummy,capdepth,cap,view,light,fill,True,False);cap=(cap>0)&(abs(capdepth-sd)<1e-9);buffers.append((name,basis,view,light,fill,buf,depth,mask,cap))
    for start in range(0,len(p),384):
        V,F=ns.tube_mesh(p[start:start+384],r[start:start+384],4);N=trimesh.Trimesh(V,F,process=False).vertex_normals;uv=np.zeros((len(V),2))
        for name,basis,view,light,fill,buf,depth,mask,cap in buffers:
            q=(V-origin)@basis;P=np.c_[q[:,0]*size/extent+size/2,-q[:,1]*size/extent+size/2,q[:,2]];sp.raster(P,F,N,uv,tex,np.array([35.,29.,26.]),buf,depth,mask,view,light,fill,True,False)
    for name,basis,view,light,fill,buf,depth,mask,cap in buffers:
        hair=mask>0;require(cap.sum()>0,'empty visible approved cap');Image.fromarray(np.clip(buf,0,255).astype(np.uint8)).save(out/(name+'.png'));Image.fromarray(mask*255).save(out/(name+'-mask.png'));Image.fromarray(cap.astype(np.uint8)*255).save(out/(name+'-cap.png'));result[name]={'visible_cap_pixels':int(cap.sum()),'covered_cap_pixels':int((cap&hair).sum()),'coverage':float((cap&hair).sum()/cap.sum()),'visible_hair_pixels':int(hair.sum())}
    return result


def run(source,scalp,out,count=6144):
    start=time.perf_counter();source=Path(source);out=Path(out);out.mkdir(parents=True,exist_ok=False);p,r,m,v,f,labels=load_source(source,scalp);q,s,bind,stats=expand(p,r,m,v,f,labels,count);np.savez_compressed(out/'dense-curves.npz',points_m=q,radius_m=s);hi.dump(out/'dense-bindings.json',bind);shutil.copy2(source/'hairir.json',out/'master.hairir.json');shutil.copy2(source/'hair.glb',out/'runtime.glb');np.savez_compressed(out/'baseline-curves.npz',points_m=p,radius_m=r);hi.dump(out/'baseline-bindings.json',m)
    b=draw_views(p,r,v,f,labels,out/'baseline');c=draw_views(q,s,v,f,labels,out/'dense');outside={}
    for name,_,_ in VIEWS:
        a=np.asarray(Image.open(out/'baseline'/(name+'-mask.png')))>0;z=np.asarray(Image.open(out/'dense'/(name+'-mask.png')))>0;outside[name]=float((z&~binary_dilation(a,iterations=14)).sum()/max(1,z.sum()))
    gain=float(np.mean([c[k]['coverage']-b[k]['coverage'] for k in b]));accepted=stats['curves']>=.97*count and gain>=.10 and all(c[k]['coverage']>=b[k]['coverage']-.02 and outside[k]<=.08 for k in b);sheet=Image.new('RGB',(4*300+40,2*324+56),(16,23,35));d=ImageDraw.Draw(sheet);d.text((10,10),'Exact curve tube diagnostic | same dark shading, camera, scalp',fill='white');d.text((10,27),'Dev4 guide budget vs inferred dense render layer; not game LOD or photoreal claim',fill=(180,195,210))
    for row,name in enumerate(('baseline','dense')):
        for col,(key,_,_) in enumerate(VIEWS):
            x=8+col*308;y=48+row*324;sheet.paste(Image.open(out/name/(key+'.png')).resize((300,300),Image.Resampling.LANCZOS),(x,y));d.text((x,y+302),f'{name} {key} | cap {100*(b if row==0 else c)[key]["coverage"]:.1f}%',fill='white')
    sheet.save(out/'comparison.webp',quality=92);report={'scope':'retained synthetic ellipsoid and half-up prior; inferred offline render layer, not real-reference or arbitrary scalp','decision':'ACCEPT_SCOPED_DENSITY' if accepted else 'ROLLBACK','source_hairir_sha256':hi.digest(source/'hairir.json'),'scalp_sha256':hi.digest(scalp),'runtime_glb_sha256':hi.digest(out/'runtime.glb'),'master_unchanged':hi.digest(source/'hairir.json')==hi.digest(out/'master.hairir.json') and hi.digest(source/'hair.glb')==hi.digest(out/'runtime.glb'),'baseline_curves':len(p),'baseline':b,'dense':c,'density':stats,'mean_coverage_gain':gain,'outside_dilated_baseline_fraction':outside,'render_layer_selected':bool(accepted),'sidecar_sha256':{name:hi.digest(out/name) for name in ('dense-curves.npz','dense-bindings.json','baseline-curves.npz','baseline-bindings.json','master.hairir.json','runtime.glb')},'visual_gate':'REVIEW_REQUIRED','physical_radius_clearance':'NOT_TESTED','self_collision':'NOT_TESTED','native':'NOT_TESTED','elapsed_seconds':round(time.perf_counter()-start,3)};hi.dump(out/'report.json',report);return report

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('source');a.add_argument('scalp');a.add_argument('out');a.add_argument('--count',type=int,default=6144);q=a.parse_args();print(json.dumps(run(q.source,q.scalp,q.out,q.count),indent=2))
