"""Metric pinhole calibration and robust matched-knot reconstruction. No auto correspondence.
Synthetic benchmark uses a subset of the retained photo-derived prior, not actual multiview photos.
"""
import argparse, itertools, json, time
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares
from scipy.linalg import rq
from PIL import Image, ImageDraw
import trimesh
import hair_ir as hi
import photo_tail_fit as pt
import native_strands as ns
import strand_preview as sp

ROOT=Path(__file__).resolve().parents[1]
SIZE=640
MIN_VIEWS=3
GATE_PX=1.5


def require(ok,msg):
    if not ok: raise ValueError(msg)


def project(P,X):
    X=np.asarray(X,float);q=X@P[:,:3].T+P[:,3];return q[...,:2]/q[...,2:3],q[...,2]


def normalise(X):
    d=X.shape[1];c=X.mean(0);spread=np.sqrt(np.mean(np.sum((X-c)**2,axis=1)));require(spread>1e-10,'degenerate normalization');s=np.sqrt(d)/spread;T=np.eye(d+1);T[:d,:d]*=s;T[:d,d]=-s*c;return (X-c)*s,T


def calibrate(world,uv,hold_world,hold_uv):
    X=np.asarray(world,float);u=np.asarray(uv,float);H=np.asarray(hold_world,float);hu=np.asarray(hold_uv,float)
    require(X.ndim==2 and X.shape[1]==3 and 8<=len(X)<=256 and u.shape==(len(X),2) and H.ndim==2 and H.shape[1]==3 and 4<=len(H)<=256 and hu.shape==(len(H),2),'invalid calibration dimensions')
    require(all(np.isfinite(a).all() for a in (X,u,H,hu)) and np.all((u>=0)&(u<SIZE)) and np.all((hu>=0)&(hu<SIZE)),'invalid landmark values')
    require(np.linalg.matrix_rank(X-X.mean(0))==3 and np.min(np.linalg.svd(X-X.mean(0),compute_uv=False))/np.max(np.linalg.svd(X-X.mean(0),compute_uv=False))>.025,'degenerate calibration world points')
    require(np.min(np.linalg.norm(X[:,None]-H[None,:],axis=2))>1e-8,'calibration holdout overlaps fit')
    x,T=normalise(X);y,U=normalise(u);h=np.c_[x,np.ones(len(x))];z=np.zeros_like(h);A=np.stack([np.c_[h,z,-y[:,0,None]*h],np.c_[z,h,-y[:,1,None]*h]],axis=1).reshape(-1,12)
    _,s,v=np.linalg.svd(A,full_matrices=False);require(s[-2]/s[0]>.01 and s[-2]/max(s[-1],1e-12)>20,'ill-conditioned calibration')
    P=np.linalg.inv(U)@v[-1].reshape(3,4)@T;P/=np.linalg.norm(P[2,:3]);P*=1 if np.median(project(P,X)[1])>0 else -1
    K,R=rq(P[:,:3]);D=np.diag(np.where(np.diag(K)>=0,1.,-1.));K=K@D;R=D@R;require(np.linalg.det(R)>.999 and np.min(np.diag(K))>0,'invalid pinhole camera orientation');K/=K[2,2];require(100<=K[0,0]<=4000 and 100<=K[1,1]<=4000 and abs(K[0,1])<40 and 0<=K[0,2]<SIZE and 0<=K[1,2]<SIZE,'invalid camera intrinsics')
    a,za=project(P,X);b,zb=project(P,H);ea=np.linalg.norm(a-u,axis=1);eb=np.linalg.norm(b-hu,axis=1);require(np.min(za)>0 and np.min(zb)>0 and ea.max()<=2 and eb.max()<=2,'calibration reprojection/cheirality failed')
    return P,{'fit_rms_px':float(np.sqrt(np.mean(ea**2))),'heldout_rms_px':float(np.sqrt(np.mean(eb**2))),'heldout_max_px':float(eb.max()),'K':K.tolist(),'center_m':camera_center(P).tolist()}


def camera_center(P):return np.linalg.solve(P[:,:3],-P[:,3])


def linear(P,uv):
    A=np.stack([uv[:,0,None]*P[:,2]-P[:,0],uv[:,1,None]*P[:,2]-P[:,1]],axis=1).reshape(-1,4);_,s,v=np.linalg.svd(A,full_matrices=False)
    if s[-2]<1e-10 or abs(v[-1,3])<1e-9:return None
    return v[-1,:3]/v[-1,3]


def residual(P,uv,X):
    q=np.einsum('vij,j->vi',P,np.r_[X,1.]);return q[:,:2]/q[:,2:3]-uv,q[:,2]


def parallax(P,X):
    r=X-np.array([camera_center(p) for p in P]);r/=np.linalg.norm(r,axis=1)[:,None];a=np.clip(abs(r@r.T),0,1);return float(np.degrees(np.arccos(a.min())))


def triangulate(P,uv):
    P=np.asarray(P,float);u=np.asarray(uv,float);require(P.ndim==3 and P.shape[1:]==(3,4) and 3<=len(P)<=12 and u.shape==(len(P),2) and np.isfinite(P).all(),'invalid triangulation arrays');require(not np.isinf(u).any() and np.all(np.isnan(u).all(1)|np.isfinite(u).all(1)),'use complete missing pairs')
    present=np.isfinite(u).all(1);ids=np.flatnonzero(present);P=P[present];u=u[present]
    require(len(P)>=MIN_VIEWS and np.all((u>=0)&(u<SIZE)),'insufficient valid observations');best=None
    for i,j in itertools.combinations(range(len(P)),2):
        q=linear(P[[i,j]],u[[i,j]])
        if q is None or not np.isfinite(q).all():continue
        e,z=residual(P,u,q);d=np.linalg.norm(e,axis=1);inlier=(d<=GATE_PX)&(z>0);n=int(inlier.sum())
        if n<MIN_VIEWS or parallax(P[inlier],q)<5:continue
        key=(n,-float(np.sum(d[inlier]**2)))
        if best is None or key>best[0]:best=(key,q,inlier)
    require(best is not None,'no sufficient parallax/consensus');_,q,mask=best
    # A single refinement on consensus; do not use held-out cameras or known geometry.
    q=least_squares(lambda x:residual(P[mask],u[mask],x)[0].ravel(),q,method='lm',max_nfev=40).x;e,z=residual(P,u,q);d=np.linalg.norm(e,axis=1);ok=(d<=GATE_PX)&(z>0);require(np.isfinite(q).all() and ok.sum()>=MIN_VIEWS and parallax(P[ok],q)>=5 and np.all(z[ok]>0),'refinement failed')
    return q,{'inliers':ids[ok].tolist(),'rejected':ids[~ok].tolist(),'missing':np.flatnonzero(~present).tolist(),'rms_px':float(np.sqrt(np.mean(d[ok]**2))),'parallax_deg':parallax(P[ok],q)}


def reconstruct(contract):
    require(contract.get('schema')=='0.8-multiview-guides-1' and contract.get('units')=='m' and contract.get('image_size')==[SIZE,SIZE] and contract.get('distortion_status')=='NONE_OR_PREUNDISTORTED' and contract.get('correspondence_status') in ('SYNTHETIC_KNOWN_IDS','HUMAN_REVIEWED_IDS'),'reviewed metric undistorted correspondence contract required')
    views=contract['training_views'];require(3<=len(views)<=12 and len({v['id'] for v in views})==len(views),'invalid training views');require('holdout_views' not in contract and 'ground_truth' not in contract,'audit evidence must be separate')
    ids=contract['guide_ids'];require(1<=len(ids)<=256 and len(set(ids))==len(ids) and all(isinstance(s,str) and s for s in ids),'invalid guide IDs');K=contract['knots'];require(type(K)==int and 2<=K<=96,'invalid sample count');P=[];obs=[];cal={}
    for v in views:
        require(v.get('role')=='FIT' and isinstance(v.get('basis'),str) and v['basis'],'audit view not permitted');p,rep=calibrate(v['fit_world_m'],v['fit_uv_px'],v['calibration_holdout_world_m'],v['calibration_holdout_uv_px']);P.append(p);cal[v['id']]=rep;a=np.asarray(v['guide_uv_px'],float);require(a.shape==(len(ids),K,2),'correspondence shape mismatch');require(np.all(np.isnan(a).all(-1)|np.isfinite(a).all(-1)) and np.all((a[np.isfinite(a)]>=0)&(a[np.isfinite(a)]<SIZE)),'invalid correspondence coordinates');obs.append(a)
        if contract['correspondence_status']=='HUMAN_REVIEWED_IDS':require(isinstance(v.get('image_sha256'),str) and len(v['image_sha256'])==64 and all(ch in '0123456789abcdef' for ch in v['image_sha256']),'reviewed view image digest required (caller must verify bytes)')
    P=np.array(P);obs=np.array(obs);q=np.full((len(ids),K,3),np.nan);records=[]
    for i,j in itertools.product(range(len(ids)),range(K)):
        try:q[i,j],r=triangulate(P,obs[:,i,j]);records.append({'guide':ids[i],'knot':j,'status':'SYNTHETIC_TRIANGULATED' if contract['correspondence_status']=='SYNTHETIC_KNOWN_IDS' else 'REVIEWED_IDS_TRIANGULATED',**r})
        except ValueError as e:records.append({'guide':ids[i],'knot':j,'status':'UNKNOWN','reason':str(e)})
    return q,P,{'calibration':cal,'knots':records,'unknown_knots':int(np.isnan(q[...,0]).sum())}


def camera(angle,pitch,center):
    a,b=np.radians([angle,pitch]);C=center+.93*np.array([np.sin(a)*np.cos(b),-np.cos(a)*np.cos(b),np.sin(b)]);forward=(center-C)/np.linalg.norm(center-C);right=np.cross(forward,[0,0,1.]);right/=np.linalg.norm(right);down=np.cross(forward,right);R=np.stack([right,down,forward]);K=np.array([[900.,0,320],[0,900.,320],[0,0,1.] ]);return K@np.c_[R,-R@C]


def fixture():
    c=hi.load(ROOT/'examples/photo-tail/annotation.json');p,r=pt.geometry(c,True);ix=np.linspace(0,len(p)-1,64,dtype=int);jx=np.linspace(0,p.shape[1]-1,24,dtype=int);p=p[ix][:,jx];r=r[ix][:,jx];center=np.array([-.02,.12,-.225]);rng=np.random.default_rng(842);X=center+rng.uniform([- .135,-.09,-.215],[.135,.09,.215],(32,3));angles=[(180,0),(120,10),(240,-5),(90,4),(215,8)];Ps=np.array([camera(a,b,center) for a,b in angles]);views=[];audit=[];flags=np.zeros(p.shape[:2],np.int8);flat=flags.ravel();order=rng.permutation(len(flat));flat[order[:len(flat)//5]]=1;flat[order[len(flat)//5:len(flat)//3]]=2;chosen=rng.integers(1,4,flags.shape)
    for k,P in enumerate(Ps):
        u=project(P,X)[0]+rng.normal(0,.12,(len(X),2));raw=project(P,p)[0];z=raw+rng.normal(0,.25,raw.shape)
        if k<4:
            z[(flags==1)&(chosen==k)]=np.nan;z[(flags==2)&(chosen==k)]+=[18,-15]
        # JSON null pairs, never NaN.
        d={'id':f'view-{k}','role':'FIT' if k<4 else 'AUDIT','basis':'known synthetic projected coordinates plus seeded pixel noise; not image-detected or occlusion-verified','fit_world_m':X[:24].tolist(),'fit_uv_px':u[:24].tolist(),'calibration_holdout_world_m':X[24:].tolist(),'calibration_holdout_uv_px':u[24:].tolist(),'guide_uv_px':np.where(np.isnan(z),None,z).tolist()};(views if k<4 else audit).append(d)
    contract={'schema':'0.8-multiview-guides-1','units':'m','image_size':[SIZE,SIZE],'distortion_status':'NONE_OR_PREUNDISTORTED','correspondence_status':'SYNTHETIC_KNOWN_IDS','guide_ids':[f'guide-{i:03d}' for i in range(len(p))],'knots':p.shape[1],'training_views':views};return contract,audit,p,r,Ps,flags,chosen


def single_view(P,uv,y=.12):
    q=np.empty((*uv.shape[:-1],3));u=uv.reshape(-1,2);out=q.reshape(-1,3)
    for i,(x,z) in enumerate(u):
        A=np.stack([P[0]-x*P[2],P[1]-z*P[2],np.array([0.,1,0,-y])]);out[i]=np.linalg.solve(A[:,:3],-A[:,3])
    return q


def export(p,r,out):
    out.mkdir();v,f=ns.tube_mesh(p,r,4);g=v[:,[0,2,1]].copy();g[:,2]*=-1;m=trimesh.Trimesh(g,f,process=False);m.visual.vertex_colors=np.tile([75,50,38,255],(len(v),1)).astype(np.uint8);path=out/'guides.glb';path.write_bytes(m.export(file_type='glb',include_normals=True));vv,ff,*_=sp.exact_mesh(path);err=float(np.max(abs(vv-v)));require(np.array_equal(ff,f) and err<1e-6,'exact GLB roundtrip failed');np.savez_compressed(out/'curves.npz',points_m=p,radius_m=r);return path,{'curves':len(p),'points':int(p.shape[0]*p.shape[1]),'triangles':len(f),'vertices':len(v),'reimport_max_error_m':err,'glb_sha256':hi.digest(path)}


def render(path,P):
    v,f,n,u,tex,alpha=sp.exact_mesh(path);xy,z=project(P,v);require(np.min(z)>.1,'invalid render depth');C=camera_center(P);view=C-v.mean(0);view/=np.linalg.norm(view);light=view+np.array([-.4,0,.8]);light/=np.linalg.norm(light);fill=view+np.array([.6,0,.3]);fill/=np.linalg.norm(fill);buf=np.empty((SIZE,SIZE,3));buf[:]=[19,27,39];depth=np.full((SIZE,SIZE),-1e6);mask=np.zeros((SIZE,SIZE),np.uint8);sp.raster(np.c_[xy,1/z],f,n,u,tex,np.array([190.,196.,216.]),buf,depth,mask,view,light,fill,True,False);return Image.fromarray(np.clip(buf,0,255).astype(np.uint8)),mask>0


def errors(p,truth,P,audit):
    d=np.linalg.norm(p-truth,axis=2);xy,_=project(P,p);e=np.linalg.norm(xy-audit,axis=2);return {'rmse_mm':float(np.sqrt(np.mean(d*d))*1000),'p95_mm':float(np.percentile(d,95)*1000),'depth_rmse_mm':float(np.sqrt(np.mean((p[...,1]-truth[...,1])**2))*1000),'audit_reprojection_rms_px':float(np.sqrt(np.mean(e*e)))}


def run(out):
    start=time.perf_counter();out=Path(out);out.mkdir(parents=True,exist_ok=False);c,a,p,r,trueP,flags,chosen=fixture();hi.dump(out/'training-contract.json',c);hi.dump(out/'audit-only.json',{'views':a,'ground_truth_basis':'known photo-derived prior subset; not physical hair'});np.savez_compressed(out/'truth-and-corruption.npz',points_m=p,radius_m=r,flags=flags,corrupted_or_missing_view=chosen,true_cameras=trueP)
    q,P,qa=reconstruct(c);require(qa['unknown_knots']==0,'fixture reconstruction incomplete');u=np.asarray(c['training_views'][0]['guide_uv_px'],float);b=single_view(P[0],u);av=a[0];AP,ac=calibrate(av['fit_world_m'],av['fit_uv_px'],av['calibration_holdout_world_m'],av['calibration_holdout_uv_px']);au=np.asarray(av['guide_uv_px'],float);hi.dump(out/'calibrated-cameras.json',{'fit':P.tolist(),'audit_only':AP.tolist(),'units':'m'});bp=errors(b,p,AP,au);cp=errors(q,p,AP,au)
    rejected=np.array([chosen[i,j] in rec.get('rejected',[]) for (i,j),rec in zip(itertools.product(range(len(p)),range(p.shape[1])),qa['knots'])]).reshape(flags.shape);miss=np.array([chosen[i,j] in rec.get('missing',[]) for (i,j),rec in zip(itertools.product(range(len(p)),range(p.shape[1])),qa['knots'])]).reshape(flags.shape);detect=float(rejected[flags==2].mean());require(detect>=.99 and miss[flags==1].all(),'corruption diagnostic failed')
    names=['truth','single-view','multiview'];paths=[];metrics=[]
    for name,arr in zip(names,[p,b,q]):path,rep=export(arr,r,out/name);paths.append(path);metrics.append(rep)
    require(len({x['triangles'] for x in metrics})==1,'unequal budget');sheet=Image.new('RGB',(3*260+36,3*284+50),(16,23,35));d=ImageDraw.Draw(sheet);d.text((10,9),'Synthetic calibrated guides | actual reimported GLB | matched cameras',fill='white');d.text((10,27),'Known prior, single-view depth plane, robust multi-view | not real photo reconstruction',fill=(175,190,210));masks={}
    for j,(path,name) in enumerate(zip(paths,names)):
        masks[name]={}
        for i,(label,cam) in enumerate([('rear fit',trueP[0]),('side fit',trueP[3]),('held-out view',trueP[4])]):
            im,ma=render(path,cam);im.save(out/name/(label.replace(' ','-')+'.png'));Image.fromarray(ma.astype(np.uint8)*255).save(out/name/(label.replace(' ','-')+'-mask.png'));masks[name][label]=ma;x=8+j*272;y=48+i*284;sheet.paste(im.resize((260,260),Image.Resampling.LANCZOS),(x,y));d.text((x,y+264),name+' / '+label,fill='white')
    sheet.save(out/'comparison.webp',quality=92)
    for name,rep in zip(names,metrics):rep['mask_iou_vs_truth']={key:float((ma&masks['truth'][key]).sum()/(ma|masks['truth'][key]).sum()) for key,ma in masks[name].items()}
    accepted=cp['rmse_mm']<1 and cp['audit_reprojection_rms_px']<1.5 and cp['rmse_mm']<.2*bp['rmse_mm'] and detect>=.99;report={'scope':'synthetic known prior and correspondence IDs; no automated matching, real calibrated capture, scalp or hidden-region evidence','decision':'ACCEPT_SCOPED_MULTIVIEW' if accepted else 'ROLLBACK','training_contract_sha256':hi.digest(out/'training-contract.json'),'audit_sha256':hi.digest(out/'audit-only.json'),'truth':metrics[0],'single_view':{**metrics[1],**bp},'multiview':{**metrics[2],**cp},'calibration':qa['calibration'],'audit_camera_calibration':ac,'unknown_knots':qa['unknown_knots'],'missing_observations':int((flags==1).sum()),'injected_outliers':int((flags==2).sum()),'outlier_recall':detect,'clean_rejected_knots':sum(bool(x.get('rejected')) for (i,j),x in zip(itertools.product(range(len(p)),range(p.shape[1])),qa['knots']) if flags[i,j]!=2),'min_parallax_deg':min(x['parallax_deg'] for x in qa['knots']),'visual_gate':'REVIEW_REQUIRED','real_multiview':'NOT_TESTED','automatic_correspondence':'NOT_TESTED','elapsed_seconds':round(time.perf_counter()-start,3)};hi.dump(out/'knot-evidence.json',qa['knots']);hi.dump(out/'report.json',report);return report

def solve_file(contract_path,out):
    c=hi.load(contract_path);out=Path(out);out.mkdir(parents=True,exist_ok=False);q,P,rep=reconstruct(c);hi.dump(out/'reconstructed-guides.json',{'schema':'0.8-multiview-guide-result-1','units':'m','status':'PARTIAL_UNKNOWN_KNOTS' if rep['unknown_knots'] else 'TRIANGULATED_REVIEW_REQUIRED','source_sha256':hi.digest(contract_path),'guide_ids':c['guide_ids'],'points_m':np.where(np.isnan(q),None,q).tolist(),'projection_matrices':P.tolist(),'qa':rep,'scope':'correspondence triangulation only; not a scalp binding, HairIR or image review'})
    return {'unknown_knots':rep['unknown_knots'],'guides':len(q),'status':'REVIEW_REQUIRED'}

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('output');a.add_argument('--contract');q=a.parse_args();print(json.dumps(solve_file(q.contract,q.output) if q.contract else run(q.output),indent=2))
