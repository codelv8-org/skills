"""Scoped photo-tail axial field vs exact visible tube tangents; no physical strand identity."""
import argparse, shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from numba import njit
import trimesh
import hair_ir as hi
import photo_tail_fit as pt
import native_strands as ns
import strand_preview as sp
import fidelity

PHOTO_SHA='e91b796337a6da7fd3c2897088c04273f22dbb730a67e22b76d5530c9bb5ac6d'
ORIGINAL_SHA='757d0522bf668c4bae764679cf60d6fd3da3e7daf5db0f9c54b89e87d303b175'
SCALES=(1.,2.,4.)


def require(ok,msg):
    if not ok: raise ValueError(msg)


def split(c):
    f,h=pt.validate(c);dist=np.min(abs(np.arange(640)[:,None]+240-h[:,0]),axis=1)
    # Gaussian truncate=4 plus preblur and gradient: >22 px guard.
    train=np.broadcast_to((dist>28)[:,None],(640,640)).copy();hold=np.broadcast_to((dist<=6)[:,None],(640,640)).copy()
    im=Image.new('L',(640,640));ImageDraw.Draw(im).polygon([(float(l),float(y-240)) for y,l,r in f]+[(float(r),float(y-240)) for y,l,r in f[::-1]],fill=255)
    return train,hold,np.asarray(im)>0,np.asarray(pt.trace_mask(c))>0


def load_photo(path):
    require(hi.digest(path)==PHOTO_SHA,'exact retained photo crop required')
    with Image.open(path) as im:
        require(im.size==(640,640),'crop size');return np.asarray(im.convert('RGB'))


@njit(cache=True)
def face_raster(v,f):
    ids=np.full((640,640),-1,np.int32);depth=np.full((640,640),-1e6)
    for i in range(len(f)):
        a,b,c=v[f[i,0]],v[f[i,1]],v[f[i,2]];den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        if abs(den)<1e-10:continue
        for y in range(max(0,int(np.floor(min(a[1],b[1],c[1])))),min(639,int(np.ceil(max(a[1],b[1],c[1]))))+1):
            for x in range(max(0,int(np.floor(min(a[0],b[0],c[0])))),min(639,int(np.ceil(max(a[0],b[0],c[0]))))+1):
                u=((b[1]-c[1])*(x+.5-c[0])+(c[0]-b[0])*(y+.5-c[1]))/den;w=((c[1]-a[1])*(x+.5-c[0])+(a[0]-c[0])*(y+.5-c[1]))/den;t=1-u-w
                if min(u,w,t)<0:continue
                z=u*a[2]+w*b[2]+t*c[2]
                if z>depth[y,x]:depth[y,x]=z;ids[y,x]=i
    return ids


def screen(p,c):
    s=c['assumed_m_per_px'];return np.stack([265-p[...,0]/s,24-p[...,2]/s,p[...,1]],axis=-1)


def basis(p,c):
    xy=screen(p,c);y=xy[...,1]+240;center,width=pt.profile(c,True);f,_=pt.validate(c);u=np.clip((y-f[0,0])/(f[-1,0]-f[0,0]),0,1);z=np.clip((xy[...,0]-center(y))/width(y),-1,1);envelope=(1-z*z)**2*4*u*(1-u)
    return np.stack([envelope*u**i*z**j for i in range(3) for j in range(3)],axis=-1)


def visible(p,r,c,out):
    out.mkdir();v,f=ns.tube_mesh(p,r,pt.SIDES);g=v[:,[0,2,1]].copy();g[:,2]*=-1;m=trimesh.Trimesh(g,f,process=False);m.visual.vertex_colors=np.tile([75,50,38,255],(len(v),1)).astype(np.uint8);glb=out/'tail.glb';glb.write_bytes(m.export(file_type='glb',include_normals=True));mesh=sp.exact_mesh(glb);vv,ff=mesh[:2];require(np.array_equal(ff,f) and np.max(abs(vv-v))<1e-6,'exact GLB reimport failed');ids=face_raster(screen(vv,c),ff);s=c['assumed_m_per_px'];origin=np.array([(265-320)*s,c['assumed_posterior_m'],(264-560)*s]);im,mask=sp.render(mesh,None,origin,640*s,180,0,size=640,proxy=False);im.save(out/'rear.png');mask.save(out/'rear-mask.png');require(np.count_nonzero((ids>=0)!=(np.asarray(mask)>0))<=4,'face/mask disagreement');np.savez_compressed(out/'curves.npz',points_m=p,radius_m=r)
    per=pt.K*pt.SIDES*2;strand=np.maximum(ids,0)//per;face=np.maximum(ids,0)%per;valid=(ids>=0)&(face<(pt.K-1)*pt.SIDES*2);seg=np.minimum(face//(pt.SIDES*2),pt.K-2);xy=screen(p,c);d=np.diff(xy[...,:2],axis=1);dx,dy=d[strand,seg].transpose(2,0,1);den=np.maximum(dx*dx+dy*dy,1e-12);q=np.stack([(dx*dx-dy*dy)/den,2*dx*dy/den],axis=-1);return {'strand':strand,'segment':seg,'valid':valid,'q':q,'slope':dx/np.maximum(dy,1e-6),'mask':np.asarray(mask)>0,'metrics':{**pt.evaluate(mask,c),'glb_sha256':hi.digest(glb),'vertices':len(v),'triangles':len(f)}}


def field_set(photo,mask):return [fidelity.field(photo,mask,s)[:2] for s in SCALES]


def score(ref,splitmask,base,new):
    rows=[]
    for sigma,(q,ok) in zip(SCALES,ref):
        refok=ok&splitmask;support=refok&base['valid'];common=support&new['valid'];n=int(common.sum());require(n>=64,'insufficient common orientation evidence');b=(np.sum(q[common]*base['q'][common],axis=1)+1)/2;a=(np.sum(q[common]*new['q'][common],axis=1)+1)/2;rows.append({'sigma':sigma,'reference_pixels':int(refok.sum()),'baseline_support':int(support.sum()),'common_pixels':n,'coverage':n/max(1,int(refok.sum())),'retained':n/max(1,int(support.sum())),'baseline':float(b.mean()),'candidate':float(a.mean())})
    return rows


def learn(p,c,ref,train,base):
    q,valid=ref[1];ok=valid&train&base['valid']&(q[...,0]<-.25);require(ok.sum()>=256,'insufficient near-vertical training evidence');slope=q[...,1]/np.maximum(1-q[...,0],1e-6);b=basis(p,c);dy=np.diff(screen(p,c)[...,1],axis=1);db=np.diff(b,axis=1)/dy[...,None];A=db[base['strand'][ok],base['segment'][ok]];y=slope[ok]-base['slope'][ok];coef=np.linalg.solve(A.T@A+np.eye(A.shape[1])*.08,A.T@y);require(np.isfinite(coef).all(),'nonfinite fit');return coef,int(ok.sum())


def propose(p,c,coef,factor,detail):
    xy=screen(p,c);center,width=pt.profile(c,True);y=xy[...,1]+240;z=np.clip((xy[...,0]-center(y))/width(y),-1,1);u=np.linspace(0,1,p.shape[1]);off=(basis(p,c)@coef)*factor
    # Small correlated two-scale clump wave. No extra flyaways/fibers.
    phase=(np.arange(len(p))//12)[:,None]*2.399963;off+=detail*(np.sin(2*np.pi*u+phase)+.3*np.sin(5*np.pi*u+phase*.7))*np.sin(np.pi*u)**2*(1-z*z)**2;off=np.clip(off,-6,6);off[:,[0,-1]]=0;new=p.copy();new[...,0]-=off*c['assumed_m_per_px'];require(np.array_equal(new[:,[0,-1]],p[:,[0,-1]]) and np.array_equal(new[...,1:],p[...,1:]),'root/tip/depth changed');return new


def guard(rows):return all(r['retained']>=.95 and r['coverage']>=.60 and r['candidate']>=r['baseline']-.003 for r in rows)


def run(photo,annotation,out):
    c=hi.load(annotation);rgb=load_photo(photo);out=Path(out);out.mkdir(parents=True,exist_ok=False);train,hold,fit_mask,trace=split(c);p,r=pt.geometry(c,True);base=visible(p,r,c,out/'baseline');ref=field_set(rgb,fit_mask);coef,n=learn(p,c,ref,train,base);trials=[];best=None;bestgain=.0005;chosen=None
    for i,(factor,detail) in enumerate([(0.5,0.),(1.,0.),(1.5,0.),(1.,.8)]):
        name=f'trial-{i}';q=propose(p,c,coef,factor,detail);new=visible(q,r,c,out/name);rows=score(ref,train,base,new);gain=float(np.mean([x['candidate']-x['baseline'] for x in rows]));train_iou=float(((fit_mask&new['mask'])&train).sum()/((fit_mask|new['mask'])&train).sum());b_iou=float(((fit_mask&base['mask'])&train).sum()/((fit_mask|base['mask'])&train).sum());ok=train_iou>=b_iou-.01 and guard(rows);trials.append({'name':name,'factor':factor,'detail_px':detail,'train':rows,'train_gain':gain,'train_iou':train_iou,'baseline_train_iou':b_iou,'training_gate':bool(ok),'max_displacement_m':float(np.max(np.linalg.norm(q-p,axis=2))),'metrics':new['metrics']})
        if ok and gain>bestgain:bestgain=gain;best=name;chosen=new
    # Only now inspect held-out orientation; no second selection after audit.
    evalref=field_set(rgb,trace);audit=chosen or base;hold_rows=score(evalref,hold,base,audit);hold_gain=float(np.mean([x['candidate']-x['baseline'] for x in hold_rows]));accepted=bool(best and guard(hold_rows) and hold_gain>=.0005 and audit['metrics']['mask_iou']>=base['metrics']['mask_iou']-.01 and audit['metrics']['holdout_mean_edge_error_px']<=base['metrics']['holdout_mean_edge_error_px']+1);final=best if accepted else 'baseline';shutil.copytree(out/final,out/'selected');selected_data=audit if accepted else base
    q,valid=evalref[1];theta=np.arctan2(q[...,1],q[...,0])/2;im=Image.fromarray(rgb.copy());d=ImageDraw.Draw(im)
    for y in range(12,640,12):
        for x in range(12,640,12):
            if valid[y,x]:a=theta[y,x];dx,dy=5*np.cos(a),5*np.sin(a);d.line((x-dx,y-dy,x+dx,y+dy),fill=(45,230,220) if not hold[y,x] else (255,180,45),width=1)
    im.save(out/'orientation-overlay.png');report={'scope':'draft same-photo trace, assumed projection, image-gradient axes vs visible reimported tube tangent; not physical strand identity','photo_crop_sha256':hi.digest(photo),'annotation_sha256':hi.digest(annotation),'train_samples_sigma2':n,'fit_coefficients':coef.tolist(),'scales':list(SCALES),'holdout_band_halfwidth_px':6,'training_exclusion_radius_px':28,'baseline':base['metrics'],'trials':trials,'training_choice':best or 'baseline','holdout_audit':hold_rows,'holdout_gain':hold_gain,'selected':final,'decision':'ACCEPT_SCOPED_FLOW' if accepted else 'ROLLBACK','selected_metrics':selected_data['metrics'],'visual_gate':'REVIEW_REQUIRED','physical_clearance':'NOT_TESTED','flyaways':'NOT_TESTED','hidden_views':'NOT_TESTED'};hi.dump(out/'flow-report.json',report);return report

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('photo_crop');a.add_argument('annotation');a.add_argument('out');q=a.parse_args();run(q.photo_crop,q.annotation,q.out)
