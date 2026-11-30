"""XPBD guide bake on the retained synthetic ellipsoid; discrete capsule/scalp contact.
Prescribed head-driven ties, not free tie physics, self-contact or continuous CCD.
"""
import argparse, json, time
from pathlib import Path
import numpy as np
from numba import njit
import hair_ir as hi
import regional_groom as rg
import anatomical_groom as ag

CENTER=rg.CENTER; AXES=rg.AXES; FPS=24; SUB=4; STEPS=24; DT=1/(FPS*SUB)
FILES={'dense-curves.npz','dense-bindings.json','baseline-curves.npz','baseline-bindings.json','master.hairir.json','runtime.glb'}

def require(ok,msg):
    if not ok:raise ValueError(msg)

def length(p,h=1):return np.linalg.norm(p[:,h:]-p[:,:-h],axis=-1)

def pins(meta,k):
    pin=np.zeros((len(meta),k),bool);pin[:,0]=True
    for i,m in enumerate(meta):
        j=m['tie_index'];require(j is None or type(j)==int and 1<=j<k-1,'invalid tie')
        if j is not None:pin[i,j]=True
    return pin

@njit
def solve(p,r,pin,target,normal,L,B,iterations,stiff=False):
    """Sequential XPBD distance/chord constraints, with accumulated lambdas per substep."""
    repairs=0;k=p.shape[1];ax,ay,az=AXES;cx,cy,cz=CENTER
    for i in range(len(p)):
        lag=np.zeros(k-1);bend=np.zeros(k-2)
        for it in range(iterations+8):
            if it<iterations:
                for h in ((2,1) if stiff else (1,2)):
                    alpha=(1e-12 if stiff else 1e-9)/DT**2 if h==1 else (4e-6 if stiff else 8e-7)/DT**2;rest=L if h==1 else B;lam=lag if h==1 else bend
                    for j in range(k-h):
                        z=j+h;w0=0. if pin[i,j] else 1.;w1=0. if pin[i,z] else 1.
                        dx=p[i,z,0]-p[i,j,0];dy=p[i,z,1]-p[i,j,1];dz=p[i,z,2]-p[i,j,2];ll=np.sqrt(dx*dx+dy*dy+dz*dz)
                        dl=(-(ll-rest[i,j])-alpha*lam[j])/(w0+w1+alpha);lam[j]+=dl;scale=dl/max(ll,1e-12)
                        for t,d in ((0,dx),(1,dy),(2,dz)):
                            p[i,j,t]-=w0*scale*d;p[i,z,t]+=w1*scale*d
            for j in range(k):
                if pin[i,j]:
                    for t in range(3):p[i,j,t]=target[i,j,t]
            # Root capsule is intentionally attached; centerline remains outward.
            s=0.
            for t in range(3):s+=(p[i,1,t]-p[i,0,t])*normal[i,t]
            if s<1e-7 and not pin[i,1]:
                for t in range(3):p[i,1,t]+=(1e-7-s)*normal[i,t]
            # Exact conservative ellipsoid bound for every free segment capsule.
            for j in range(1,k-1):
                x=(p[i,j,0]-cx)/ax;y=(p[i,j,1]-cy)/ay;z=(p[i,j,2]-cz)/az
                u=(p[i,j+1,0]-cx)/ax;v=(p[i,j+1,1]-cy)/ay;w=(p[i,j+1,2]-cz)/az;dx=u-x;dy=v-y;dz=w-z
                t=min(1.,max(0.,-(x*dx+y*dy+z*dz)/max(dx*dx+dy*dy+dz*dz,1e-30)));nx=x+t*dx;ny=y+t*dy;nz=z+t*dz;rho=np.sqrt(nx*nx+ny*ny+nz*nz);bound=1+max(r[i,j],r[i,j+1])/min(ax,ay,az)+4e-6
                if rho<bound:
                    if rho<1e-9:raise ValueError('degenerate contact')
                    nx/=rho;ny/=rho;nz/=rho;repairs+=1
                    if not pin[i,j]:
                        h=max(0.,bound-x*nx-y*ny-z*nz);p[i,j,0]+=h*nx*ax;p[i,j,1]+=h*ny*ay;p[i,j,2]+=h*nz*az
                    if not pin[i,j+1]:
                        h=max(0.,bound-u*nx-v*ny-w*nz);p[i,j+1,0]+=h*nx*ax;p[i,j+1,1]+=h*ny*ay;p[i,j+1,2]+=h*nz*az
    return repairs

def audit(p,r,pin,target,normal,L):
    a=(p[:,:-1]-CENTER)/AXES;d=(p[:,1:]-p[:,:-1])/AXES;t=np.clip(-np.sum(a*d,axis=-1)/np.maximum(np.sum(d*d,axis=-1),1e-30),0,1);rho=np.linalg.norm(a+t[...,None]*d,axis=-1);gap=(rho-1-np.maximum(r[:,:-1],r[:,1:])/AXES.min())*AXES.min();g=gap[:,1:];l=length(p);rel=abs(l-L)/np.maximum(L,1e-12)
    return {'root_error_m':float(np.max(np.linalg.norm(p[:,0]-target[:,0],axis=1))),'pin_error_m':float(np.max(np.linalg.norm(p[pin]-target[pin],axis=1))),'root_inward_segments':int(np.sum(np.sum((p[:,1]-p[:,0])*normal,axis=1)<-1e-8)),'free_radius_contacts':int(np.sum(g< -1e-7)),'min_conservative_gap_m':float(g.min()),'max_segment_relative_error':float(rel.max()),'p95_segment_relative_error':float(np.percentile(rel,95)),'max_curve_length_relative_error':float(np.max(abs(l.sum(1)/L.sum(1)-1)))}

def pose(t):
    yaw=.24*np.sin(2*np.pi*t);roll=.11*(np.sin(2*np.pi*t+.4)-np.sin(.4));c,s=np.cos(yaw),np.sin(yaw);a,b=np.cos(roll),np.sin(roll)
    return np.array([[c,-s,0],[s,c,0],[0,0,1.]])@np.array([[a,0,b],[0,1,0],[-b,0,a]]),np.array([.018*np.sin(2*np.pi*t),0,.006*(1-np.cos(2*np.pi*t))])

def load(fixture,scalp):
    fixture=Path(fixture);report=hi.load(fixture/'report.json');require(report['render_layer_selected'] and report['master_unchanged'] and report['scalp_sha256']==hi.digest(scalp),'selected retained source required');require(set(report['sidecar_sha256'])==FILES and all(hi.digest(fixture/k)==s for k,s in report['sidecar_sha256'].items()),'source hash mismatch');require(hi.verify_bindings(hi.load(fixture/'master.hairir.json'),scalp)['status']=='PASS','master binding mismatch')
    sc=hi.load(scalp);v=np.array(sc['vertices_m']);f=np.array(sc['triangles']);_,_,norm=ag.scalp_planes(v,f);require(np.max(abs(np.linalg.norm((v-CENTER)/AXES,axis=1)-1))<1e-6,'only exact convex ellipsoid supported')
    m=hi.load(fixture/'dense-bindings.json');d=np.load(fixture/'dense-curves.npz',allow_pickle=False);q=d['points_m'];r=d['radius_m'];p=np.load(fixture/'baseline-curves.npz',allow_pickle=False)['points_m'];require(q.shape==(6144,36,3) and p.shape==(768,36,3) and np.array_equal(q[:768],p) and r.shape==q.shape[:2] and np.isfinite(q).all() and np.all(np.isfinite(r)&(r>0)) and len(m)==6144,'prior shape')
    tri=np.array([x['triangle'] for x in m]);bc=np.array([x['barycentric'] for x in m]);require(np.max(abs(np.einsum('ni,nij->nj',bc,v[f[tri]])-q[:,0]))<1e-8,'root mismatch');parents=np.zeros((len(m),3),int);weights=np.zeros((len(m),3))
    for i,x in enumerate(m):
        j=x['parents'];w=x['weights'];require(1<=len(j)==len(w)<=3 and all(type(a)==int and 0<=a<768 for a in j) and all(np.isfinite(w)) and min(w)>=0 and abs(sum(w)-1)<1e-7 and all(m[a]['tie_index']==x['tie_index'] for a in j),'parent/tie mismatch');parents[i,:len(j)]=j;weights[i,:len(w)]=w
    return p,q,r,m,norm[tri],parents,weights,report

def run(fixture,scalp,out,variant="stiff"):
    require(variant in ("control","stiff"),"unknown variant");stiff=variant=="stiff"
    started=time.perf_counter();out=Path(out);out.mkdir(parents=True,exist_ok=False);p,q,r,m,n,parents,weights,source=load(fixture,scalp);g=len(p);pin=pins(m,36);gp=pin[:g];L=length(p);B=length(p,2);DL=length(q);DB=length(q,2);x=p.copy();vel=np.zeros_like(x);pos=x.copy();frames=[];guides=[];poses=[];reports=[];subreports=[]
    base=audit(q,r,pin,q,n,DL);repairs=solve(x,r[:g],gp,p,n[:g],L,B,48 if stiff else 32,stiff);pos=x.copy()
    for step in range(STEPS+1):
        if step:
            for j in range(SUB):
                t=((step-1)*SUB+j+1)*DT;R,T=pose(t);old=pos.copy();acc=np.array([2*np.sin(np.pi*t)**2,.45*np.sin(2*np.pi*t),-9.81]);x=(pos+vel*DT+acc*DT**2-T)@R;x+=(p-x)*(.05 if stiff else .025);x[gp]=p[gp];repairs+=solve(x,r[:g],gp,p,n[:g],L,B,64 if stiff else 24,stiff);pos=x@R.T+T;vel=(pos-old)/DT*.91;subreports.append(audit(x,r[:g],gp,p,n[:g],L))
        R,T=pose(step/FPS);dense=q+np.einsum('ni,nijk->njk',weights,(x-p)[parents]);dense[pin]=q[pin];child=slice(g,None);repairs+=solve(dense[child],r[child],pin[child],q[child],n[child],DL[child],DB[child],48 if stiff else 16,stiff);dense[:g]=x
        qa=audit(dense,r,pin,q,n,DL);qa['frame']=step;qa['max_local_displacement_m']=float(np.max(np.linalg.norm(dense-q,axis=-1)));reports.append(qa);frames.append(dense.astype(np.float32));guides.append(x.astype(np.float32));poses.append(np.c_[R,T]);print('FRAME',step,'contacts',qa['free_radius_contacts'],'length',round(qa['max_curve_length_relative_error'],5),'movement',round(qa['max_local_displacement_m'],4),flush=True)
    cache=np.array(frames);readback=[audit(a.astype(float),r,pin,q,n,DL) for a in cache];allrows=reports+readback+subreports;summary={k:max(z[k] for z in allrows) for k in ('root_error_m','pin_error_m','root_inward_segments','free_radius_contacts','max_segment_relative_error','p95_segment_relative_error','max_curve_length_relative_error')};summary['min_conservative_gap_m']=min(z['min_conservative_gap_m'] for z in allrows);motion=max(z['max_local_displacement_m'] for z in reports)
    passed=summary['pin_error_m']<1e-7 and summary['root_inward_segments']==0 and summary['free_radius_contacts']==0 and summary['max_curve_length_relative_error']<=.08 and summary['p95_segment_relative_error']<=.08 and .005<=motion<=.15
    np.savez_compressed(out/'dynamics.npz',dense_m=cache,guides_m=np.array(guides),head_matrices=np.array(poses),radius_m=r.astype(np.float32),fps=np.int32(FPS));require(all(hi.digest(Path(fixture)/k)==s for k,s in source['sidecar_sha256'].items()),'source modified')
    result={'scope':'CPU XPBD compliant distance/chord constraints; prescribed rigid head and head-driven tie pins; gravity/wind and authored rest tether; conservative inflated-ellipsoid segment capsules excluding attached root segment; dense child transfer with local repair; discrete samples only','variant':variant,'decision':'PASS_SCOPED_BAKE' if passed else 'REVIEW_REQUIRED','visual_gate':'REVIEW_REQUIRED','source_hashes':source['sidecar_sha256'],'scalp_sha256':source['scalp_sha256'],'frames':len(frames),'fps':FPS,'substeps':SUB,'simulated_guides':g,'dense_curves':len(q),'points_per_curve':36,'guide_tie_pins':int(gp[:,1:].sum()),'dense_tie_pins':int(pin[:,1:].sum()),'baseline':base,'worst':summary,'peak_displacement_m':motion,'repairs':repairs,'frame_metrics':reports,'substep_metrics':subreports,'float32_readback_metrics':readback,'cache_sha256':hi.digest(out/'dynamics.npz'),'elapsed_s':round(time.perf_counter()-started,3),'self_collision':'NOT_TESTED','continuous_time_ccd':'NOT_TESTED','free_tie_dynamics':'NOT_TESTED','native':'NOT_TESTED'};hi.dump(out/'report.json',result);return result

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('fixture');a.add_argument('scalp');a.add_argument('out');a.add_argument('--variant',choices=('control','stiff'),default='stiff');q=a.parse_args();r=run(q.fixture,q.scalp,q.out,q.variant);print(json.dumps({k:r[k] for k in ('decision','worst','peak_displacement_m','elapsed_s')},indent=2))
