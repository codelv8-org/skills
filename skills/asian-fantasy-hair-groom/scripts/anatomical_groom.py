"""Reviewed-region root distribution, local flow and convex-scalp segment QA.
Diagnostic only; refuses nonconvex/open meshes, tie roots in dense interpolation.
"""
import numpy as np
from scipy.spatial import cKDTree, ConvexHull
import trimesh
import hair_ir as hi


def require(ok,msg):
    if not ok: raise ValueError(msg)


def scalp_planes(v,f):
    m=trimesh.Trimesh(v,f,process=False)
    require(m.is_watertight and m.is_winding_consistent and m.volume>0,'closed outward oriented scalp required')
    h=ConvexHull(v);a=np.asarray(h.equations);n=m.face_normals;d=-np.sum(n*v[f[:,0]],axis=1)
    require(abs(m.volume-h.volume)<=h.volume*1e-6 and np.max(v@n.T+d)<=1e-8,'nonconvex scalp unsupported')
    return a[:,:3],a[:,3],n


def segment_hits(a,b,n,d,eps=1e-7):
    """Exact line clipping against strict convex interior; boundary contact is allowed."""
    a=np.asarray(a);b=np.asarray(b);shape=a.shape[:-1];a=a.reshape(-1,3);b=b.reshape(-1,3);result=[]
    for i in range(0,len(a),256):
        x=a[i:i+256]@n.T+d+eps; y=b[i:i+256]@n.T+d+eps;delta=y-x
        t=np.divide(-x,delta,out=np.zeros_like(x),where=np.abs(delta)>1e-14)
        lower=np.maximum(0,np.max(np.where(delta< -1e-14,t,-np.inf),axis=1));upper=np.minimum(1,np.min(np.where(delta>1e-14,t,np.inf),axis=1))
        result.extend((lower<upper-1e-10)&~np.any((np.abs(delta)<=1e-14)&(x>=0),axis=1))
    return np.asarray(result,bool).reshape(shape)


def contract(ir,scalp,config):
    require(hi.verify_bindings(ir,scalp)['status']=='PASS','verified root bindings required')
    require(config.get('schema')=='0.7-dev5' and config.get('approved') is True and hi.text(config.get('basis')) and config.get('scalp_sha256')==hi.digest(scalp),'reviewed exact scalp contract required')
    sc=hi.load(scalp);v=np.array(sc['vertices_m']);f=np.array(sc['triangles']);planes=scalp_planes(v,f)
    g=ir['guides'];require(0<len(g)<=128 and all(x['root_binding']['kind']=='scalp_barycentric' for x in g) and not ir['anchors'],'dense operator supports scalp-only, no ties')
    require(len({len(x['points_m']) for x in g})==1,'matched guide samples required')
    regions=config['regions'];require(set(regions)=={x['region'] for x in g},'approved region map mismatch');seen=set()
    for r,c in regions.items():
        ids=c['faces'];flow=np.asarray(c['flow'],float);require(isinstance(ids,list) and len(ids)==len(set(ids)) and len(ids)>0 and all(type(i)==int and 0<=i<len(f) for i in ids) and not (set(ids)&seen),'invalid or overlapping approved faces');seen.update(ids)
        require(flow.shape==(3,) and np.isfinite(flow).all() and abs(np.linalg.norm(flow)-1)<1e-6,'unit authored flow required')
        require(all(x['root_binding']['triangle'] in ids for x in g if x['region']==r),'source root outside approved region')
    require(hi.bounded(config['max_root_neighbor_m'],.005,.10) and hi.bounded(config['max_repair_m'],.001,.04),'invalid bounds')
    return v,f,planes


def repair(p,n,d,max_move):
    """Keep root and tip; project penetrated segment endpoints to one supporting halfspace.
    Reject infeasible candidate; not a general collision solver.
    """
    p=p.copy();original=p.copy();pins=np.zeros(len(p),bool);pins[[0,-1]]=True
    for _ in range(12):
        bad=segment_hits(p[:-1],p[1:],n,d)
        if not bad.any():break
        for j in np.flatnonzero(bad):
            a=p[j:j+2];s=a@n.T+d
            # Select feasible plane nearest both endpoints; a pinned endpoint cannot move.
            score=np.min(s,axis=0);feasible=np.all(s[pins[j:j+2]]>=-1e-8,axis=0) if pins[j:j+2].any() else np.ones(len(n),bool)
            if not feasible.any():return None
            k=int(np.argmax(np.where(feasible,score,-np.inf)))
            for i in (j,j+1):
                if not pins[i]:p[i]+=n[k]*max(0,.00015-(p[i]@n[k]+d[k]))
        if np.max(np.linalg.norm(p-original,axis=1))>max_move:return None
    if segment_hits(p[:-1],p[1:],n,d).any() or np.min(np.linalg.norm(np.diff(p,axis=0),axis=1))<1e-8:return None
    length=lambda q:np.linalg.norm(np.diff(q,axis=0),axis=1).sum()
    if abs(length(p)/length(original)-1)>.15:return None
    return p


def distribute(ir,v,f,planes,config,children=32,seed=41):
    require(type(children)==int and 2<=children<=64 and len(ir['guides'])*children<=1024,'bounded child budget')
    g=ir['guides'];paths=np.asarray([x['points_m'] for x in g]);roots=paths[:,0];n,d,fn=planes;rng=np.random.default_rng(seed);rows=[];tri=v[f];areas=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)/2
    # Group by authored region AND clump parent, do not blend across hierarchy.
    for rid,spec in config['regions'].items():
        ii=np.array([i for i,x in enumerate(g) if x['region']==rid]);ids=np.array(spec['faces']);flow=np.asarray(spec['flow']);require(len({g[i].get('clump_parent') for i in ii})==1,'split reviewed face map by clump before interpolation')
        # Retain source roots and tips; only interior geometry may repair penetration.
        for i in ii:
            b=g[i]['root_binding'];p=repair(paths[i],n,d,config['max_repair_m']);require(p is not None,'source guide collision cannot be repaired within bounds')
            rows.append((p,b['triangle'],np.array(b['barycentric']),int(i),int(i),0.))
        count=len(ii)*(children-1);pool_n=min(20000,max(2048,count*24));face=rng.choice(ids,pool_n,p=areas[ids]/areas[ids].sum());bc=rng.dirichlet([1,1,1],pool_n);pool=np.einsum('ni,nij->nj',bc,tri[face]);dist=np.linalg.norm(pool[:,None]-roots[ii][None,:],axis=2);near=np.min(dist,axis=1);avail=near<=config['max_root_neighbor_m'];score=near.copy();score[~avail]=-1
        for _ in range(count):
            j=int(np.argmax(score));require(score[j]>0,'insufficient approved root samples');r=pool[j];tr=int(face[j]);b=bc[j];order=np.argsort(dist[j])[:min(3,len(ii))];sel=ii[order];w=1/np.maximum(dist[j,order],.003)**2;w/=w.sum();path=r+np.einsum('i,ijk->jk',w,paths[sel]-roots[sel,None,:]);path[0]=r
            # Authored direction projected to tangent plane with a slight outward bias.
            normal=fn[tr];t=flow-normal*np.dot(flow,normal);require(np.linalg.norm(t)>1e-8,'flow parallel to scalp normal');t=t/np.linalg.norm(t);first=np.linalg.norm(path[1]-r);target=r+first*(t+.23*normal)/np.linalg.norm(t+.23*normal);delta=target-path[1];path[1]=target
            if len(path)>3:path[2]+=delta*.4
            p=repair(path,n,d,config['max_repair_m']);require(p is not None,'child collision cannot be repaired within bounds')
            rows.append((p,tr,b,int(sel[0]),int(sel[-1]),float(1-w[0])))
            score=np.minimum(score,np.linalg.norm(pool-r,axis=1));score[j]=-1
    return rows


def segment_distance(a,b,c,d):
    """Vectorized minimum finite-segment distances incl parallel and degenerate endpoints."""
    u=b-a;v=d-c;w=a-c;uu=np.sum(u*u,axis=1);vv=np.sum(v*v,axis=1);uv=np.sum(u*v,axis=1);uw=np.sum(u*w,axis=1);vw=np.sum(v*w,axis=1);den=uu*vv-uv*uv
    def pt(p,x,y):
        z=y-x;h=np.clip(np.sum((p-x)*z,axis=1)/np.maximum(np.sum(z*z,axis=1),1e-30),0,1);return np.linalg.norm(p-x-h[:,None]*z,axis=1)
    q=np.minimum.reduce([pt(a,c,d),pt(b,c,d),pt(c,a,b),pt(d,a,b)]);s=np.divide(uv*vw-vv*uw,den,out=np.zeros_like(den),where=den>1e-24);t=np.divide(uu*vw-uv*uw,den,out=np.zeros_like(den),where=den>1e-24);ok=(den>1e-24)&(s>=0)&(s<=1)&(t>=0)&(t<=1);q[ok]=np.minimum(q[ok],np.linalg.norm(w[ok]+s[ok,None]*u[ok]-t[ok,None]*v[ok],axis=1));return q


def overlap(p,radius):
    """Cross-strand and nonadjacent same-strand constant-radius capsule overlap proxy.
    Radius per segment = max endpoint radius; excludes adjacent segments in same fiber.
    Exact distances on straight segments, no dynamics or continuous-time sweep.
    """
    a=p[:,:-1].reshape(-1,3);b=p[:,1:].reshape(-1,3);mid=(a+b)/2;rad=np.maximum(radius[:,:-1],radius[:,1:]).ravel();bound=np.linalg.norm(b-a,axis=1)/2+rad;N=p.shape[1]-1
    tree=cKDTree(mid);cut=2*float(bound.max());require((tree.count_neighbors(tree,cut)-len(mid))//2<=4000000,'collision pair budget exceeded');pairs=tree.query_pairs(cut,output_type='ndarray');i,j=pairs.T;valid=((i//N!=j//N)|(abs(i-j)>1))&(np.linalg.norm(mid[i]-mid[j],axis=1)<=bound[i]+bound[j]);i=i[valid];j=j[valid];gap=segment_distance(a[i],b[i],a[j],b[j])-rad[i]-rad[j];hit=gap< -1e-9;return {'pairs_tested':int(len(gap)),'overlap_pairs':int(hit.sum()),'cross_strand_pairs':int((hit&(i//N!=j//N)).sum()),'nonadjacent_same_strand_pairs':int((hit&(i//N==j//N)).sum()),'max_overlap_m':float(max(0,-gap.min())) if len(gap) else 0.}


def metrics(rows,v,f,planes,config):
    p=np.asarray([r[0] for r in rows]);radius=np.broadcast_to(np.linspace(.00065,.00012,p.shape[1]),p.shape[:2]);n,d,_=planes;hit=segment_hits(p[:,:-1],p[:,1:],n,d);tri=v[f];areas=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)/2;occ={r[1] for r in rows};approved=set(x for r in config['regions'].values() for x in r['faces']);require(occ<=approved,'root escaped region');roots=p[:,0];err=max(np.linalg.norm(r[0][0]-r[2]@tri[r[1]]) for r in rows);nearest=cKDTree(roots).query(roots,k=2)[0][:,1]
    return {'curves':len(rows),'points':int(p.shape[0]*p.shape[1]),'occupied_faces':len(occ),'approved_faces':len(approved),'occupied_area_fraction':float(areas[list(occ)].sum()/areas[list(approved)].sum()),'root_error_m':float(err),'root_nn_p05_m':float(np.percentile(nearest,5)),'root_nn_median_m':float(np.median(nearest)),'interior_crossing_segments':int(hit.sum()),'curves_crossing_scalp':int(hit.any(axis=1).sum()),'capsule_overlap':overlap(p,radius),'scope':'convex exact centerline segments; conservative constant-radius capsule overlap diagnostic; no scalp tube clearance or time sweep'}


def tie_translate(ir,scalp_path,new_anchors,limit=.025):
    """Translate explicit tie junctions with bounded smooth endpoint displacement.
    Preserve scalp roots and unrelated tips; no physical dynamics/skin binding.
    """
    import copy
    require(hi.verify_bindings(ir,scalp_path)['status']=='PASS','verified roots required');require(hi.bounded(limit,.001,.05),'invalid tie move bound');out=copy.deepcopy(ir);old={a['id']:np.asarray(a['position_m']) for a in ir['anchors']};require(bool(old) and set(new_anchors)==set(old),'explicit complete tie map required');delta={}
    for a in out['anchors']:
        q=np.asarray(new_anchors[a['id']],float);require(q.shape==(3,) and np.isfinite(q).all() and np.linalg.norm(q-old[a['id']])<=limit,'invalid tie target');delta[a['id']]=q-old[a['id']];a['position_m']=q.tolist()
    parents={}
    for g in ir['guides']:
        rb=g['root_binding'];
        if rb['kind']=='tie':
            k=g['clump_parent'];aid=rb['anchor_id'];require(k not in parents or parents[k]==aid,'conflicting parent tie');parents[k]=aid
    maxlen=0.;maxerr=0.
    for g in out['guides']:
        p=np.asarray(g['points_m']);u=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))];u/=u[-1];s=u*u*(3-2*u);q=p.copy();rb=g['root_binding']
        if rb['kind']=='tie':q+=(1-s[:,None])*delta[rb['anchor_id']];maxerr=max(maxerr,float(np.linalg.norm(q[0]-np.asarray(new_anchors[rb['anchor_id']]))))
        if g['id'] in parents:q+=s[:,None]*delta[parents[g['id']]];maxerr=max(maxerr,float(np.linalg.norm(q[-1]-np.asarray(new_anchors[parents[g['id']]]))))
        ratio=abs(np.linalg.norm(np.diff(q,axis=0),axis=1).sum()/np.linalg.norm(np.diff(p,axis=0),axis=1).sum()-1);maxlen=max(maxlen,float(ratio));require(ratio<=.15 and np.min(np.linalg.norm(np.diff(q,axis=0),axis=1))>1e-8,'tie deformation outside length bounds');g['points_m']=q.tolist()
    require(maxerr<=1e-7 and hi.verify_bindings(out,scalp_path)['status']=='PASS','tie/root error');sc=hi.load(scalp_path);n,d,_=scalp_planes(np.array(sc['vertices_m']),np.array(sc['triangles']));require(all(not segment_hits(np.array(g['points_m'])[:-1],np.array(g['points_m'])[1:],n,d).any() for g in out['guides']),'tie move crosses convex scalp');return out,{'status':'PASS_KINEMATIC_TIE_ONLY','max_junction_error_m':maxerr,'max_relative_length_change':maxlen,'motion':'explicit anchor displacement; no simulation, scalp deformation or dense tie interpolation'}
