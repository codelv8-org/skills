"""Bounded CPU position-based guide proxy. Not a dense groom or anatomical solver."""
import argparse, json, math, time
from pathlib import Path
import numpy as np
import hair_ir as hi
import native_strands as ns


def require(ok,msg):
    if not ok:raise ValueError(msg)


def root_distribution(ir,scalp_path,allowed=None):
    require(hi.verify_bindings(ir,scalp_path)['status']=='PASS','verify scalp first');sc=hi.load(scalp_path);v=np.asarray(sc['vertices_m']);f=np.asarray(sc['triangles']);areas=np.linalg.norm(np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]),axis=1)/2;rows=[]
    for region in ir['regions']:
        rid=region['id'];g=[x for x in ir['guides'] if x['region']==rid];roots=[x for x in g if x['root_binding']['kind']=='scalp_barycentric'];occupied={x['root_binding']['triangle'] for x in roots};p=np.array([x['points_m'][0] for x in roots]);row={'region':rid,'guide_count':len(g),'scalp_root_count':len(roots),'tie_root_count':len(g)-len(roots),'occupied_triangles':len(occupied),'occupied_area_m2':float(areas[list(occupied)].sum()),'target_coverage':'UNKNOWN_NO_APPROVED_REGION_MASK'}
        if len(p)>1:
            d=np.linalg.norm(p[:,None]-p[None,:],axis=2);np.fill_diagonal(d,np.inf);row.update({'nearest_root_min_m':float(d.min()),'nearest_root_median_m':float(np.median(d.min(axis=1)))})
        if allowed is not None and rid in allowed:
            a=allowed[rid];require(isinstance(a,list) and len(a)==len(set(a)) and all(type(i)==int and 0<=i<len(f) for i in a),'invalid approved faces');target=set(a);require(occupied<=target,'root outside approved region');missing=sorted(target-occupied);row.update({'target_coverage':'APPROVED_FACE_OCCUPANCY_ONLY','approved_face_count':len(target),'occupied_face_fraction':len(occupied)/len(target) if target else None,'occupied_area_fraction':float(areas[list(occupied)].sum()/areas[list(target)].sum()) if target else None,'unoccupied_approved_faces':missing,'repair':'REVIEW_ROOT_DISTRIBUTION' if missing else 'NO_EMPTY_APPROVED_TRIANGLE'})
        rows.append(row)
    return {'scope':'face occupancy and root spacing only; not visual hair coverage or automatic repair','regions':rows}


def simulate(ir,scalp_path,s):
    require(hi.verify_bindings(ir,scalp_path)['status']=='PASS','verified roots required');require(s.get('schema_version')=='0.5.0','settings version');n=s['samples'];steps=s['steps'];iterations=s['iterations'];dt=s['dt_s'];require(type(n)==int and 4<=n<=48 and type(steps)==int and 1<=steps<=240 and type(iterations)==int and 1<=iterations<=120 and 0<dt<=1/30,'invalid simulation budget');g=ir['guides'];require(0<len(g)<=2000,'guide budget');p=np.stack([ns.resample(x['points_m'],n) for x in g]);rest=p.copy();last=p.copy();L=np.linalg.norm(np.diff(rest,axis=1),axis=2);pins=np.zeros(p.shape[:2],bool);pins[:,0]=True;anchors={a['id']:np.asarray(a['position_m']) for a in ir['anchors']};guide_index={x['id']:i for i,x in enumerate(g)}
    # Preserve upstream guides with explicitly shared tie endpoint as well as downstream tie roots.
    for x in g:
        if x['root_binding']['kind']=='tie' and x.get('clump_parent') in guide_index:
            parent=guide_index[x['clump_parent']];anchor=anchors[x['root_binding']['anchor_id']]
            if np.linalg.norm(rest[parent,-1]-anchor)<1e-5:pins[parent,-1]=True
    # Pin any guide endpoint coincident with a declared tie (not arbitrary near points).
    for a in anchors.values():pins[:,-1]|=np.linalg.norm(rest[:,-1]-a,axis=1)<1e-5
    inv=(~pins).astype(float);gravity=np.asarray(s['gravity_m_s2'],float);wind=np.asarray(s['wind_m_s2'],float);damp=s['damping'];stiff=s['shape_stiffness_s2'];require(gravity.shape==wind.shape==(3,) and np.isfinite(gravity).all() and np.isfinite(wind).all() and np.linalg.norm(gravity)+np.linalg.norm(wind)<=100 and 0<=damp<1 and 0<=stiff<=1000,'invalid physics controls');col=s.get('proxy_ellipsoid');c=a=None
    if col is not None:
        require(col.get('scope')=='authored_proxy_only','explicit proxy required');c=np.asarray(col['center_m'],float);a=np.asarray(col['axes_m'],float);require(c.shape==a.shape==(3,) and np.isfinite(c).all() and np.isfinite(a).all() and np.all(a>0),'invalid collider')
    def project():
        if c is None:return
        d=p-c;q=np.linalg.norm(d/a,axis=2);inside=(q<1)&~pins
        if np.any(inside):
            # Explicit radial push, not exact nearest point or swept collision.
            safe=d[inside].copy();zero=q[inside]<1e-12;safe[zero]=[0,0,a[2]];den=np.linalg.norm(safe/a,axis=1);p[inside]=c+safe/den[:,None]
    frames=[rest.copy()];max_len=0.;max_pin=0.;max_pen=0.;corrections=0
    for step in range(steps):
        vel=(p-last)*(1-damp);last=p.copy();force=gravity+wind*math.sin(2*math.pi*step*dt)+stiff*(rest-p);p+= (vel+force*dt*dt)*inv[:,:,None];p[pins]=rest[pins]
        for _ in range(iterations):
            # Gauss-Seidel along alternating even/odd segment sets.
            for parity in (0,1):
                ids=np.arange(parity,n-1,2);d=p[:,ids+1]-p[:,ids];length=np.linalg.norm(d,axis=2);w0=inv[:,ids];w1=inv[:,ids+1];delta=d*((length-L[:,ids])/np.maximum(length,1e-12)/np.maximum(w0+w1,1e-12))[:,:,None];p[:,ids]+=delta*w0[:,:,None];p[:,ids+1]-=delta*w1[:,:,None]
            project();p[pins]=rest[pins]
        require(np.isfinite(p).all(),'simulation diverged');err=np.abs(np.linalg.norm(np.diff(p,axis=1),axis=2)/L-1);max_len=max(max_len,float(err.max()));max_pin=max(max_pin,float(np.max(np.linalg.norm(p[pins]-rest[pins],axis=1))));
        if c is not None:
            q=np.linalg.norm((p-c)/a,axis=2);max_pen=max(max_pen,float(np.max(np.maximum(0,1-q[~pins]))) if np.any(~pins) else 0)
        frames.append(p.copy())
    limit=s.get('max_segment_relative_error',.12);require(0<limit<=.5,'invalid QA limit');pass_=max_pin<1e-7 and max_len<=limit and max_pen<1e-6;report={'status':'PASS_PROXY_ONLY' if pass_ else 'FAIL_PROXY','scope':'guide sampled centerlines, PBD stretch constraints, rest-position force, analytic radial ellipsoid; no bending/twist physics, friction, self collision, anatomical or swept-segment collision','guide_count':len(g),'samples':n,'frames':steps+1,'dt_s':dt,'pinned_points':int(pins.sum()),'max_pin_error_m':max_pin,'max_segment_relative_error':max_len,'segment_error_limit':limit,'max_unpinned_radial_penetration_ratio':max_pen if c is not None else None,'collider':'authored_proxy_only' if c is not None else 'NONE','max_displacement_m':float(np.linalg.norm(np.asarray(frames)-rest,axis=3).max()),'dense_strands':'NOT_SIMULATED','engine_animation':'NOT_TESTED'};return np.asarray(frames),pins,report


def execute(irpath,scalp,settings,out):
    ir=hi.load(irpath);out=Path(out);out.mkdir(parents=True,exist_ok=False);s=hi.load(settings);t=time.perf_counter();p,pins,r=simulate(ir,scalp,s);r['elapsed_seconds']=round(time.perf_counter()-t,3);np.savez_compressed(out/'guide-motion.npz',points_m=p,pinned=pins,dt_s=s['dt_s']);hi.dump(out/'physics-report.json',r);hi.dump(out/'root-distribution.json',root_distribution(ir,scalp,s.get('approved_triangles_by_region')));return r

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('hairir');a.add_argument('scalp');a.add_argument('settings');a.add_argument('output');x=a.parse_args();print(json.dumps(execute(x.hairir,x.scalp,x.settings,x.output),indent=2))
