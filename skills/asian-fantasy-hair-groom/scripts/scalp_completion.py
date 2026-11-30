"""Metric registration, approved-region binding and bounded prior completion.
Synthetic known-ID half-up benchmark; not real-image correspondence or anatomical inference.
"""
import argparse, json, time
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation
from PIL import Image, ImageDraw
import trimesh
import hair_ir as hi
import regional_groom as rg
import anatomical_groom as ag
import multiview_guides as mv
import strand_preview as sp


def require(ok,msg):
    if not ok: raise ValueError(msg)


def transform(p,T):
    return np.asarray(p)@T[:3,:3].T+T[:3,3]


def register(src,dst,hs,hd):
    a,b,c,d=(np.asarray(x,float) for x in (src,dst,hs,hd))
    require(a.ndim==2 and a.shape[1]==3 and 6<=len(a)<=256 and a.shape==b.shape and c.ndim==2 and c.shape[1]==3 and 4<=len(c)<=256 and c.shape==d.shape,'invalid landmark arrays')
    require(all(np.isfinite(x).all() for x in (a,b,c,d)) and np.min(np.linalg.norm(a[:,None]-c[None,:],axis=2))>1e-6 and np.min(np.linalg.norm(b[:,None]-d[None,:],axis=2))>1e-6,'nonfinite or overlapping holdout')
    x=a-a.mean(0);y=b-b.mean(0);s=np.linalg.svd(x,compute_uv=False);require(s[-1]/max(s[0],1e-12)>.04,'degenerate registration');U,S,V=np.linalg.svd(y.T@x);R=U@V;require(np.linalg.det(R)>.999999,'mirrored landmark frame');scale=float(S.sum()/np.sum(x*x));require(.8<=scale<=1.25,'scale bound');T=np.eye(4);T[:3,:3]=scale*R;T[:3,3]=b.mean(0)-scale*R@a.mean(0);e=np.linalg.norm(transform(a,T)-b,axis=1);h=np.linalg.norm(transform(c,T)-d,axis=1);require(e.max()<=.002 and h.max()<=.002,'registration residual gate');return T,{'scale':scale,'det_rotation':float(np.linalg.det(R)),'fit_rms_m':float(np.sqrt(np.mean(e*e))),'holdout_rms_m':float(np.sqrt(np.mean(h*h))),'holdout_max_m':float(h.max())}


def bind_root(point,v,f,approved,expected):
    point=np.asarray(point,float);approved=np.asarray(approved);require(point.shape==(3,) and np.isfinite(point).all() and np.linalg.norm(point-expected)<=.004 and approved.ndim==1 and len(approved)>0 and approved.dtype.kind in 'iu' and approved.min()>=0 and approved.max()<len(f),'invalid or distant root');tri=v[f];q=trimesh.triangles.closest_point(tri,np.broadcast_to(point,(len(tri),3)));dist=np.linalg.norm(q-point,axis=1);i=int(approved[np.argmin(dist[approved])]);require(dist[i]<=.002 and dist[i]<=dist.min()+.0005,'root outside approved region or snap bound');bc=trimesh.triangles.points_to_barycentric(tri[i:i+1],q[i:i+1])[0];bc=np.maximum(bc,0);bc/=bc.sum();root=bc@tri[i];require(np.linalg.norm(root-expected)<=.004,'root movement bound');return root,i,bc,float(np.linalg.norm(root-point))


def short_gap(delta,valid):
    d=delta.copy();ok=valid.copy();state=np.where(valid,'triangulated','prior').astype('<U24');inds=np.flatnonzero(valid)
    for l,r in zip(inds[:-1],inds[1:]):
        if 1<r-l<=4:
            for j in range(l+1,r):d[j]=d[l]*(r-j)/(r-l)+d[r]*(j-l)/(r-l);ok[j]=True;state[j]='inferred_short_gap'
    den=gaussian_filter1d(ok.astype(float),.85,mode='nearest');num=gaussian_filter1d(np.where(ok[:,None],d,0.),.85,axis=0,mode='nearest');d=np.divide(num,den[:,None],out=np.zeros_like(num),where=den[:,None]>1e-9);d[~ok]=0;return d,ok,state


def complete(prior,meta,obs,indices,v,f,approved):
    prior=np.asarray(prior,float);obs=np.asarray(obs,float);indices=np.asarray(indices);N,K,_=prior.shape
    require(K==rg.K and 1<=N<=1024 and N==len(meta) and 1<=len(indices)<=128 and indices.dtype.kind in 'iu' and len(set(indices))==len(indices) and indices.min()>=0 and indices.max()<N and obs.shape==(len(indices),K,3) and np.isfinite(prior).all() and np.all(np.isnan(obs).all(-1)|np.isfinite(obs).all(-1)),'invalid matched-guide arrays')
    region=np.array([m['region'] for m in meta]);ties=np.array([m['tie_index'] is not None for m in meta]);require(set(region)==set(approved) and set(region)<=set(rg.REGIONS),'reviewed region map required');seen=set()
    for r,faces in approved.items():
        require(len(faces)>0 and len(set(faces))==len(faces) and not set(faces)&seen and all(isinstance(x,(int,np.integer)) and 0<=x<len(f) for x in faces) and all(m['triangle'] in faces for m in meta if m['region']==r),'invalid region map');seen.update(faces)
    for path,m in zip(prior,meta):
        bc=np.asarray(m['barycentric'],float);require(bc.shape==(3,) and np.isfinite(bc).all() and np.all(bc>=0) and abs(bc.sum()-1)<1e-6 and np.linalg.norm(bc@v[f[m['triangle']]]-path[0])<1e-6 and m['tie_index'] in (None,rg.J),'invalid prior binding or tie')
    require(np.min(np.linalg.norm(np.diff(prior,axis=1),axis=2))>1e-8,'degenerate prior')
    paths=prior.copy();metadata=[dict(m) for m in meta];states=np.full((N,K),'authored_prior',dtype='<U24');sources={};residual=[];support=[];labels=[];bound={}
    for j,i in enumerate(indices):
        good=np.isfinite(obs[j]).all(-1);require(good[0],'triangulated root required');root,face,bc,snap=bind_root(obs[j,0],v,f,approved[region[i]],prior[i,0]);d=np.where(good[:,None],obs[j]-prior[i],0.);d[0]=root-prior[i,0];require(np.max(np.linalg.norm(d,axis=1))<=.05,'observed guide displacement budget');d,ok,state=short_gap(d,good);residual.append(d);support.append(ok);labels.append(state);bound[int(i)]=(root,face,bc,snap);sources[int(i)]=j
    residual=np.array(residual);support=np.array(support);labels=np.array(labels);n,d,_=ag.scalp_planes(v,f);neighbors=[]
    for i in range(N):
        cand=np.flatnonzero((region[indices]==region[i])&(ties[indices]==ties[i]));dist=np.linalg.norm(prior[indices[cand],0]-prior[i,0],axis=1);order=np.argsort(dist)[:4];cand=cand[order];dist=dist[order];sel=dist<=.045;cand=cand[sel];dist=dist[sel];neighbors.append([int(indices[x]) for x in cand]);offset=np.zeros((K,3))
        if len(cand):
            w=1/np.maximum(dist,.003)**2;ww=w[:,None]*support[cand];den=ww.sum(0);valid=den>0;offset=np.divide(np.einsum('ij,ijk->jk',ww,residual[cand]),den[:,None],out=offset,where=den[:,None]>0);states[i,valid]='inferred_neighbor'
        if i in sources:
            j=sources[i];ok=support[j];offset[ok]=residual[j,ok];states[i,ok]=np.where(labels[j,ok]=='triangulated','smoothed_triangulated',labels[j,ok]);root,face,bc,_=bound[i];offset[0]=root-prior[i,0];metadata[i].update(triangle=face,barycentric=bc.tolist());states[i,0]='snapped_triangulated'
        else:offset[0]=0;states[i,0]='authored_prior'
        if ties[i]:offset[rg.J]=0;states[i,rg.J]='authored_tie_constraint'
        require(np.max(np.linalg.norm(offset,axis=1))<=.05,'completion displacement budget');paths[i]+=offset
    bad=ag.segment_hits(paths[:,:-1],paths[:,1:],n,d).any(1);rollbacks=[];repairs=[]
    for i in np.flatnonzero(bad):
        p=paths[i];j=meta[i]['tie_index']
        if j is None:q=ag.repair(p,n,d,.004)
        else:
            a=ag.repair(p[:j+1],n,d,.004);b=ag.repair(p[j:],n,d,.004);q=None if a is None or b is None else np.vstack([a,b[1:]])
        if q is None:paths[i]=prior[i];metadata[i]=dict(meta[i]);states[i]='rollback_prior';rollbacks.append(int(i))
        else:states[i,np.linalg.norm(q-p,axis=1)>1e-9]='collision_repaired';paths[i]=q;repairs.append(int(i))
    require(not ag.segment_hits(paths[:,:-1],paths[:,1:],n,d).any(),'convex crossing gate');require(np.array_equal(paths[ties,rg.J],prior[ties,rg.J]),'tie anchor changed');require(np.max(np.linalg.norm(paths-prior,axis=2))<=.054 and np.min(np.linalg.norm(np.diff(paths,axis=1),axis=2))>1e-8,'final displacement or degeneracy bound');return paths,metadata,states,{'snaps':[{'index':i,'distance_m':bound[i][3],'retained':i not in rollbacks} for i in bound],'neighbors':neighbors,'repairs':repairs,'rollbacks':rollbacks,'unknown_observed_knots':int(np.isnan(obs[...,0]).sum())}


def solve_registered(prior,meta,scalp,approved,training,registration):
    require(registration.get('schema')=='0.8-scalp-registration-1' and registration.get('scalp_sha256')==hi.digest(scalp) and hi.text(registration.get('basis')),'exact scalp registration contract required')
    sc=hi.load(scalp);require(sc.get('coordinate_system')==hi.FRAME,'canonical scalp frame required');v=np.asarray(sc['vertices_m'],float);f=np.asarray(sc['triangles']);require(v.ndim==2 and v.shape[1]==3 and np.isfinite(v).all() and f.ndim==2 and f.shape[1]==3 and f.dtype.kind in 'iu' and f.min()>=0 and f.max()<len(v),'invalid scalp arrays');ag.scalp_planes(v,f)
    # This adapter uses exact target scalp vertices as paired landmarks. Reject free or stale points.
    targets=np.asarray(registration['target_m']+registration['holdout_target_m'],float);require(targets.ndim==2 and targets.shape[1]==3 and np.isfinite(targets).all() and np.max(np.min(np.linalg.norm(targets[:,None]-v[None,:],axis=2),axis=1))<=1e-6,'registration targets must be current scalp vertices')
    ids=training['guide_ids'];allowed={f'fiber-{i:04d}':i for i in range(len(prior))};require(all(x in allowed for x in ids),'unknown prior guide ID');indices=np.array([allowed[x] for x in ids]);T,reg=register(registration['source_m'],registration['target_m'],registration['holdout_source_m'],registration['holdout_target_m']);q,_,qa=mv.reconstruct(training);aligned=transform(q,T);p,m,state,details=complete(prior,meta,aligned,indices,v,f,approved);return p,m,state,details,aligned,qa,reg,indices,T

def benchmark_inputs(v,f):
    p,m,ids,counts=rg.build(v,f,True);truth=p.copy();region=np.array([x['region'] for x in m]);ties=np.array([x['tie_index'] is not None for x in m]);t=np.clip((np.arange(rg.K)-rg.J)/(rg.K-1-rg.J),0,1);w=np.sin(t*np.pi/2)**2;z=p[:,0,0]/.075
    truth[:,:,0]+=(np.where(ties,.035,np.where(region=='nape',-.012,.025))+.009*z)[:,None]*w;truth[:,:,1]+=(.012+.004*z[:,None])*w;truth[:,:,2]+=.008*w
    planes=ag.scalp_planes(v,f);require(not ag.segment_hits(truth[:,:-1],truth[:,1:],*planes[:2]).any(),'invalid synthetic target');rng=np.random.default_rng(141);train=[];audit=[]
    for r in rg.REGIONS:
        ii=rng.permutation(np.flatnonzero(region==r));n=0 if r=='nape' else 16;train.extend(ii[:n]);audit.extend(ii[n:n+16])
    train=np.array(train);audit=np.array(audit);R=Rotation.from_euler('zx',[21,-11],degrees=True).as_matrix();T=np.eye(4);T[:3,:3]=1.07*R;T[:3,3]=[.029,-.023,.016];inv=np.linalg.inv(T);land=v[rng.choice(len(v),24,replace=False)];src=transform(land,inv)+rng.normal(0,.00012,land.shape);X=transform(truth[train],inv);center=X.mean((0,1));cal=center+rng.uniform([-.13,-.09,-.18],[.13,.09,.18],(32,3));views=[];missing=np.zeros(X.shape[:2],bool);missing[:,7:12]=True;missing[::3,24]=True
    for k,(a,b) in enumerate([(180,0),(120,10),(240,-5),(90,4)]):
        P=mv.camera(a,b,center);u=mv.project(P,cal)[0]+rng.normal(0,.10,(len(cal),2));g=mv.project(P,X)[0]+rng.normal(0,.18,X.shape[:2]+(2,));g[missing]=np.nan
        views.append({'id':f'fit-{k}','role':'FIT','basis':'synthetic ordered IDs; visibility not measured','fit_world_m':cal[:24].tolist(),'fit_uv_px':u[:24].tolist(),'calibration_holdout_world_m':cal[24:].tolist(),'calibration_holdout_uv_px':u[24:].tolist(),'guide_uv_px':np.where(np.isnan(g),None,g).tolist()})
    c={'schema':'0.8-multiview-guides-1','units':'m','image_size':[640,640],'distortion_status':'NONE_OR_PREUNDISTORTED','correspondence_status':'SYNTHETIC_KNOWN_IDS','guide_ids':[f'fiber-{i:04d}' for i in train],'knots':rg.K,'training_views':views};reg={'schema':'0.8-scalp-registration-1','scalp_sha256':hi.digest(rg.SCALP),'basis':'synthetic paired scalp landmarks','source_m':src[:16].tolist(),'target_m':land[:16].tolist(),'holdout_source_m':src[16:].tolist(),'holdout_target_m':land[16:].tolist()};return p,m,ids,counts,truth,train,audit,c,reg,missing


def save_variant(p,meta,ids,counts,v,f,out,states=None):
    report=rg.export(p,meta,ids,counts,v,f,rg.SCALP,out)
    if states is not None:
        ir=hi.load(out/'hairir.json');by={g['id']:g for g in ir['guides']}
        for i,m in enumerate(meta):
            j=m['tie_index'];gid=f'fiber-{i:04d}';parts=[(gid,states[i] if j is None else states[i,:j+1])]+([] if j is None else [(gid+'-tail',states[i,j:])])
            for key,part in parts:
                inferred=any(x not in ('authored_prior','authored_tie_constraint','rollback_prior') for x in part);by[key]['evidence']={'status':'inferred' if inferred else 'authored','basis':'synthetic registered guide evidence and regional prior completion; see knot-provenance.json' if inferred else 'authored prior or rollback; not observed','view_ids':[]}
        hi.dump(out/'hairir.json',ir);hi.dump(out/'knot-provenance.json',{'scope':'per-knot method, not confidence or actual image visibility','states':states.tolist()});require(hi.verify_bindings(ir,rg.SCALP)['status']=='PASS','final binding validation')
    return report


def run(out):
    start=time.perf_counter();out=Path(out);out.mkdir(parents=True,exist_ok=False);s=hi.load(rg.SCALP);v=np.array(s['vertices_m']);f=np.array(s['triangles']);p,m,ids,counts,truth,train,audit,c,reg,missing=benchmark_inputs(v,f);approved=dict(zip(rg.REGIONS,ids));hi.dump(out/'training-contract.json',c);hi.dump(out/'registration-contract.json',reg);hi.dump(out/'approved-regions.json',{k:x.tolist() for k,x in approved.items()});candidate,cm,states,details,aligned,qa,registration,indices,T=solve_registered(p,m,rg.SCALP,approved,c,reg);require(np.array_equal(indices,train) and qa['unknown_knots']==int(missing.sum()),'unexpected unknown observations');hi.dump(out/'registration-transform.json',{'matrix':T.tolist(),'units':'m','direction':'source to scalp head-local'});hi.dump(out/'sparse-guide-evidence.json',{'source_sha256':hi.digest(out/'training-contract.json'),'registered_points_m':np.where(np.isnan(aligned),None,aligned).tolist(),'guide_indices':train.tolist(),'qa':qa});hi.dump(out/'completion-evidence.json',details);np.savez_compressed(out/'audit-only.npz',truth_points_m=truth,audit_indices=audit,training_indices=train,missing=missing)
    regnames=np.array([x['region'] for x in m]);error=lambda x,y:float(np.sqrt(np.mean(np.sum((x-y)**2,axis=-1)))*1000);report={'scope':'synthetic multi-view ordered knots and approved ellipsoid; not real reference or AAA body integration','registration':registration,'scalp_sha256':hi.digest(rg.SCALP),'scalp_triangles':len(f),'training_guides':len(train),'audit_guides':len(audit),'unknown_knots':qa['unknown_knots'],'registered_observed_rmse_mm':error(aligned[~missing],truth[train][~missing]),'root_snap_max_mm':1000*max(x['distance_m'] for x in details['snaps']),'retained_snaps':sum(x['retained'] for x in details['snaps']),'repaired_guides':len(details['repairs']),'rolled_back_guides':len(details['rollbacks']),'provenance_counts':dict(zip(*[a.tolist() for a in np.unique(states,return_counts=True)])),'region_audit':{},'visual_gate':'REVIEW_REQUIRED','real_multiview':'NOT_TESTED','live_deformation':'NOT_TESTED','independent_agent':'NOT_TESTED'}
    for r in rg.REGIONS:
        ii=audit[regnames[audit]==r];report['region_audit'][r]={'guides':len(ii),'prior_rmse_mm':error(p[ii],truth[ii]),'candidate_rmse_mm':error(candidate[ii],truth[ii]),'candidate_unchanged':bool(np.array_equal(candidate[ii],p[ii]))}
    require(np.array_equal(candidate[regnames=='nape'],p[regnames=='nape']),'unsupported region must retain prior');require(np.all(states[:,7:12]!='smoothed_triangulated'),'missing knot labelled triangulated');report['variants']={};masks={};sheet=Image.new('RGB',(3*320+32,4*344+64),(16,23,35));draw=ImageDraw.Draw(sheet);draw.text((10,10),'Synthetic reference-to-scalp | exact GLB | identical budgets',fill='white');draw.text((10,30),'Known target / authored prior / registered + completed; not real reference approval',fill=(185,195,210))
    for col,(name,paths,metadata) in enumerate([('truth',truth,m),('prior',p,m),('completed',candidate,cm)]):
        report['variants'][name]=save_variant(paths,metadata,ids,counts,v,f,out/name,states if name=='completed' else None);mesh=sp.exact_mesh(out/name/'hair.glb');masks[name]={}
        for row,(label,a,b) in enumerate([('front',0,0),('side',90,0),('rear',180,0),('hero',145,18)]):
            im,mask=sp.render(mesh,rg.SCALP,np.array([0,.025,.04]),.45,a,b,size=640);im.save(out/name/(label+'.png'));mask.save(out/name/(label+'-mask.png'));masks[name][label]=np.asarray(mask)>0;x=8+col*328;y=56+row*344;sheet.paste(im.resize((320,320),Image.Resampling.LANCZOS),(x,y));draw.text((x,y+323),name+' / '+label,fill='white')
    sheet.save(out/'comparison.webp',quality=91)
    for name,rep in report['variants'].items():rep['mask_iou_vs_truth']={k:float((a&masks['truth'][k]).sum()/(a|masks['truth'][k]).sum()) for k,a in masks[name].items()}
    valid=[x for k,x in report['region_audit'].items() if k!='nape'];ok=all(x['candidate_rmse_mm']<.55*x['prior_rmse_mm'] for x in valid) and report['variants']['completed']['crossing_segments']==0 and report['retained_snaps']==len(train) and len({x['triangles'] for x in report['variants'].values()})==1 and all(report['variants']['completed']['mask_iou_vs_truth'][k]>=v-.01 for k,v in report['variants']['prior']['mask_iou_vs_truth'].items());report['decision']='ACCEPT_SCOPED_COMPLETION' if ok else 'ROLLBACK';report['elapsed_seconds']=round(time.perf_counter()-start,3);hi.dump(out/'report.json',report);return report

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('output');q=a.parse_args();print(json.dumps(run(q.output),indent=2))
