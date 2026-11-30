"""Authored synthetic half-up regional flow, exact HairIR and bounded rest collision diagnostics.
Not reference reconstruction, arbitrary scalp fitting, or dense physics.
"""
import argparse, json, math, time
from pathlib import Path
import numpy as np
import trimesh
from scipy.spatial import cKDTree
from numba import njit
import hair_ir as hi
import anatomical_groom as ag
import native_strands as ns
import strand_preview as sp
from PIL import Image, ImageDraw
from game_fixture import font

ROOT=Path(__file__).resolve().parents[1]
SCALP=ROOT/'examples/native-strands/inputs/scalp.json'
CENTER=np.array([0.,0.,.13]); AXES=np.array([.075,.085,.10]); TIE=np.array([0.,.114,.192])
N=768; K=36; J=18; RING=.012
REGIONS=('hairline','temple','crown','side','nape')
DENSITY=np.array([1.05,1.0,1.4,.95,.85])


def unit(a):
    l=np.linalg.norm(a,axis=-1,keepdims=True)
    ag.require(np.all(l>1e-10),'zero vector');return a/l


def labels(p):
    x,y,z=p.T
    cap=z>np.where(y<0,.38+.20*(-y),-.65+.22*abs(x))
    # Front hairline, temples, upper crown, lower side and rear nape.
    out=np.full(len(p),-1,dtype=int)
    out[cap]=3;out[cap&(y>.22)&(z<.43)]=4
    out[cap&(z>.66)]=2;out[cap&(y<-.38)&(z<.84)]=0
    out[cap&(abs(x)>.60)&(y<.18)&(z<.72)]=1
    return out


def allocate(area,weights,n):
    raw=np.asarray(area)*np.asarray(weights);ag.require(np.all(raw>0) and type(n)==int and n>=len(raw),'invalid region allocation')
    target=(n-len(raw))*raw/raw.sum();q=np.floor(target).astype(int)+1
    q[np.argsort(-(target-np.floor(target)))[:n-int(q.sum())]]+=1
    return q


def roots(v,f,n=N,seed=41,adaptive=True):
    tri=v[f];mid=(tri.mean(axis=1)-CENTER)/AXES;lab=labels(mid);area=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)/2
    ids=[np.flatnonzero(lab==j) for j in range(5)];q=allocate([area[x].sum() for x in ids],DENSITY if adaptive else np.ones(5),n);rng=np.random.default_rng(seed);rows=[]
    for r,face,count in zip(range(5),ids,q):
        pool=rng.choice(face,max(2048,int(count)*20),p=area[face]/area[face].sum());bc=rng.dirichlet([1,1,1],len(pool));p=np.einsum('ni,nij->nj',bc,tri[pool])
        if adaptive:
            # Area-weighted candidate pool; farthest point sampling within region.
            j=int(rng.integers(len(pool)));score=np.full(len(pool),np.inf);take=[]
            for _ in range(count):
                take.append(j);score=np.minimum(score,np.linalg.norm(p-p[j],axis=1));score[j]=-1;j=int(np.argmax(score))
        else:take=list(range(count))
        rows.extend((p[j],int(pool[j]),bc[j],r) for j in take)
    return rows,ids,q


def slerp(a,b,u):
    angle=np.arccos(np.clip(a@b,-.999999, .999999));return (np.sin((1-u)*angle)[:,None]*a+np.sin(u*angle)[:,None]*b)/np.sin(angle)


def bezier(a,b,c,d,u):
    t=u[:,None];return (1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*d


def shape(root,r,phase,adaptive):
    a=unit((root-CENTER)/AXES);tied=(r in (0,1,2));u=np.linspace(0,1,J+1)
    # Author the swept-back cap with a continuous crown swirl modulation.
    if tied:
        target=unit(np.array([.30*a[0],.86,.63]));d=slerp(a,target,u)
        # Rotate azimuth gently near crown; no automatic whorl inference.
        w=(.28 if adaptive else 0.)*max(0.,a[2])**2*np.sin(np.pi*u)**2
        x=d[:,0].copy();y=d[:,1].copy();d[:,0]=x*np.cos(w)-y*np.sin(w);d[:,1]=x*np.sin(w)+y*np.cos(w)
        p=CENTER+d*AXES*(1+.10*np.sin(np.pi*u/2)[:,None]);p[0]=root
        # Distinct tie bundle slots; preserve the join as an explicit per-strand anchor.
        ring=RING*np.sqrt(.18+.82*phase);theta=2*np.pi*phase
        tie=TIE+np.array([ring*np.cos(theta),0,ring*np.sin(theta)])
        fade=np.clip((u-.68)/.32,0,1);fade=fade*fade*(3-2*fade);p=(1-fade[:,None])*p+fade[:,None]*tie;p[-1]=tie
        direction=unit(p[-1]-p[-2]);tip=np.array([.026*np.sin(theta)+.20*tie[0],.144+.025*np.cos(theta),-.155+.045*phase]);tail=bezier(tie,tie+direction*.034,np.array([tip[0]*1.45,.160,.03]),tip,np.linspace(0,1,K-J));return np.vstack([p,tail[1:]]),True
    # Loose underlayer: move around the side/back rather than through the scalp.
    sign=1 if a[0]>=0 else -1;target=unit(np.array([.90*a[0]+.28*sign,.77,-.55]));d=slerp(a,target,u)
    p=CENTER+d*AXES*(1+.11*np.sin(np.pi*u/2)[:,None]);p[0]=root
    tip=np.array([p[-1,0]*1.18+.011*np.sin(phase*6.28),p[-1,1]+.035,-.15+.055*phase]);direction=unit(p[-1]-p[-2]);tail=bezier(p[-1],p[-1]+direction*.035,np.array([tip[0]*1.13,tip[1]-.014,-.015]),tip,np.linspace(0,1,K-J));return np.vstack([p,tail[1:]]),False


def build(v,f,adaptive=True,n=N,seed=41):
    ag.require(type(n)==int and 32<=n<=1024 and type(seed)==int and 0<=seed<2**32,'invalid fixture budget/seed')
    ag.require(np.max(np.abs(np.linalg.norm((v-CENTER)/AXES,axis=1)-1))<1e-6,'authored ellipsoid template only')
    rows,ids,q=roots(v,f,n,seed,adaptive);planes=ag.scalp_planes(v,f);norm,off,_=planes;rng=np.random.default_rng(seed+9);paths=[];meta=[]
    for root,face,bc,r in rows:
        p,tied=shape(root,r,float(rng.random()),adaptive)
        # Collision repair must preserve the tie knot as well as root and tip.
        if tied:
            a=ag.repair(p[:J+1],norm,off,.025);b=ag.repair(p[J:],norm,off,.025);ag.require(a is not None and b is not None,'unresolved tied path');p=np.vstack([a,b[1:]])
        else:
            p=ag.repair(p,norm,off,.025);ag.require(p is not None,'unresolved loose path')
        paths.append(p);meta.append({'region':REGIONS[r],'triangle':face,'barycentric':bc.tolist(),'tie_index':J if tied else None})
    return np.array(paths),meta,ids,q


@njit(cache=True)
def mesh_segments(a,b,tri,mins,maxs):
    """Interior nonparallel surface crossings and midpoint winding test.
    Boundary/coplanar/tangent cases are not certified clearance.
    """
    result=np.zeros(len(a),np.uint8)
    for i in range(len(a)):
        p=a[i];d=b[i]-p;mid=(p+b[i])*.5;total=0.;crossing=False
        for j in range(len(tri)):
            x,y,z=tri[j];e=y-x;f=z-x
            if np.all(np.maximum(p,b[i])>=mins[j]-1e-10) and np.all(np.minimum(p,b[i])<=maxs[j]+1e-10):
                h=np.cross(d,f);det=np.dot(e,h)
                if abs(det)>1e-13:
                    s=p-x;u=np.dot(s,h)/det;w=np.cross(s,e);v=np.dot(d,w)/det;t=np.dot(f,w)/det
                    if u>=-1e-9 and v>=-1e-9 and u+v<=1+1e-9 and t>1e-5 and t<1-1e-5:crossing=True
            r=x-mid;s=y-mid;t0=z-mid;lr=np.linalg.norm(r);ls=np.linalg.norm(s);lt=np.linalg.norm(t0)
            if min(lr,ls,lt)>1e-10:
                den=lr*ls*lt+np.dot(r,s)*lt+np.dot(s,t0)*lr+np.dot(t0,r)*ls
                total+=2*np.arctan2(np.dot(r,np.cross(s,t0)),den)
        if crossing:result[i]|=1
        if abs(total)>2*np.pi:result[i]|=2
    return result


def nonconvex_audit(v,f,a,b):
    v=np.asarray(v,float);f=np.asarray(f);ag.require(v.ndim==2 and v.shape[1]==3 and len(v)>3 and np.isfinite(v).all() and f.ndim==2 and f.shape[1]==3 and f.dtype.kind in 'iu' and len(f)>3 and f.min()>=0 and f.max()<len(v),'invalid mesh')
    m=trimesh.Trimesh(v,f,process=False);ag.require(np.all(m.area_faces>1e-12) and m.is_watertight and m.is_winding_consistent and m.volume>0,'closed outward mesh required')
    a=np.asarray(a,float);b=np.asarray(b,float);ag.require(a.shape==b.shape and a.ndim==2 and a.shape[1]==3 and np.isfinite(a).all() and np.isfinite(b).all() and np.all(np.linalg.norm(a-b,axis=1)>1e-10),'invalid segments')
    ag.require(len(a)*len(f)<=2_000_000,'nonconvex diagnostic pair budget exceeded')
    tri=np.asarray(v)[f];r=mesh_segments(a,b,tri,tri.min(1),tri.max(1));return {'surface_crossing_segments':int(np.count_nonzero(r&1)),'midpoint_inside_segments':int(np.count_nonzero(r&2)),'flagged_segments':int(np.count_nonzero(r)),'flags':r.tolist(),'scope':'nonparallel interior crossings + midpoint winding; no coplanar, exact boundary, self-intersection, clearance or continuous-time certification'}


def coupon():
    # Closed concave extruded L-shaped prism, deterministic authored triangles.
    xy=np.array([[0,0],[2,0],[2,1],[1,1],[1,2],[0,2]],float)*.01;v=np.vstack([np.c_[xy,np.zeros(6)],np.c_[xy,np.full(6,.01)]]);top=[(0,1,3),(1,2,3),(0,3,5),(3,4,5)];f=[tuple(reversed(t)) for t in top]+[tuple(i+6 for i in t) for t in top]
    for i in range(6):j=(i+1)%6;f.extend([(i,j,j+6),(i,j+6,i+6)])
    f=np.array(f);a=np.array([[-.005,.005,.005],[.015,.015,.005],[.003,.003,.005],[.015,.015,.005]]);b=np.array([[.025,.005,.005],[.025,.025,.005],[.006,.006,.005],[.007,.015,.005]]);r=nonconvex_audit(v,f,a,b);ag.require(r['flags']==[3,0,2,1],'nonconvex coupon mismatch');return r


def move_bundle(p,meta,delta,planes):
    """Kinematic common translation of all authored tie slots, fixed scalp roots and tips."""
    delta=np.asarray(delta,float);ag.require(delta.shape==(3,) and np.isfinite(delta).all() and np.linalg.norm(delta)<=.015,'tie displacement bound')
    q=p.copy();idx=np.array([i for i,m in enumerate(meta) if m['tie_index'] is not None]);ag.require(len(idx)>0 and all(meta[i]['tie_index']==J for i in idx),'invalid tie slots')
    u=np.r_[np.linspace(0,1,J+1),np.linspace(1,0,K-J)[1:]];w=u*u*(3-2*u);q[idx]+=w[None,:,None]*delta
    n,d,_=planes;hits=ag.segment_hits(q[:,:-1],q[:,1:],n,d);lens=np.linalg.norm(np.diff(p,axis=1),axis=2).sum(1);new=np.linalg.norm(np.diff(q,axis=1),axis=2).sum(1);err=float(np.max(np.linalg.norm(q[idx,J]-p[idx,J]-delta,axis=1)));change=float(np.max(abs(new/lens-1)))
    ag.require(np.array_equal(q[:,0],p[:,0]) and np.array_equal(q[:,-1],p[:,-1]) and err<1e-8 and change<=.15 and not hits.any() and np.min(np.linalg.norm(np.diff(q,axis=1),axis=2))>1e-8,'tie motion geometry gate')
    return q,{'moved_slots':len(idx),'max_junction_error_m':err,'max_relative_length_change':change,'crossing_segments':int(hits.sum()),'delta_m':delta.tolist(),'scope':'sampled kinematic pose; no continuous-time or self-collision proof'}


def hairir(p,meta,scalp):
    ir={'schema_version':hi.VERSION,'coordinate_system':hi.FRAME,'scope':'authored_candidate','seed':41,'scalp':{'sha256':hi.digest(scalp),'triangle_count':len(hi.load(scalp)['triangles']),'format':'triangulated_head_local_json','source':'synthetic known ellipsoid'},'regions':[{'id':r,'status':'authored','basis':'synthetic region map; no reference inference'} for r in REGIONS]+[{'id':'ponytail','status':'authored','basis':'synthetic bundle slots'}],'anchors':[],'guides':[],'reference':None,'legacy_card_metadata':{'units':'m'},'material_intent':{'status':'not_specified'},'physics_intent':{'status':'not_specified'},'native_backend_status':'NOT_TESTED'}
    for i,(path,m) in enumerate(zip(p,meta)):
        gid=f'fiber-{i:04d}';j=m['tie_index'];g={'id':gid,'region':m['region'],'points_m':path.tolist() if j is None else path[:j+1].tolist(),'root_binding':{'kind':'scalp_barycentric','triangle':m['triangle'],'barycentric':m['barycentric'],'basis':'exact sampled triangle'},'evidence':{'status':'authored','basis':'synthetic regional flow','view_ids':[]},'card_profile':{},'legacy_extensions':{}};ir['guides'].append(g)
        if j is not None:
            anchor=gid+'-tie';ir['anchors'].append({'id':anchor,'kind':'tie','position_m':path[j].tolist(),'basis':'explicit per-fiber bundle slot'});ir['guides'].append({**g,'id':gid+'-tail','region':'ponytail','clump_parent':gid,'points_m':path[j:].tolist(),'root_binding':{'kind':'tie','anchor_id':anchor,'basis':'exact shared junction'}})
    ag.require(hi.verify_bindings(ir,scalp)['status']=='PASS','HairIR root validation failed');return ir


def export(p,meta,ids,q,v,f,scalp,out):
    out.mkdir();r=np.broadcast_to(np.linspace(.00055,.00010,K),p.shape[:2]);V,F=ns.tube_mesh(p,r,4);g=V[:,[0,2,1]].copy();g[:,2]*=-1;m=trimesh.Trimesh(g,F,process=False);m.visual.vertex_colors=np.tile([67,46,38,255],(len(g),1)).astype(np.uint8);glb=out/'hair.glb';glb.write_bytes(m.export(file_type='glb',include_normals=True));check=trimesh.load(glb,force='mesh',process=False);ag.require(np.array_equal(check.faces,F) and np.max(np.abs(check.vertices-g))<1e-6,'exact reimport failed');np.savez_compressed(out/'curves.npz',points_m=p,radius_m=r);hi.dump(out/'bindings.json',meta);hi.dump(out/'hairir.json',hairir(p,meta,scalp));n,d,_=ag.scalp_planes(v,f);hits=ag.segment_hits(p[:,:-1],p[:,1:],n,d);nearest=cKDTree(p[:,0]).query(p[:,0],k=2)[0][:,1];tied=[i for i,m in enumerate(meta) if m['tie_index'] is not None];area=np.linalg.norm(np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]),axis=1)/2;occ={m['triangle'] for m in meta};return {'curves':len(p),'points':len(p)*K,'triangles':len(F),'vertices':len(V),'tie_slots':len(tied),'max_tie_ring_m':float(np.max(np.linalg.norm(p[tied,J]-TIE,axis=1))),'crossing_segments':int(hits.sum()),'root_spacing_p05_m':float(np.percentile(nearest,5)),'root_spacing_median_m':float(np.median(nearest)),'regions':{name:{'roots':int(count),'approved_faces':len(ii),'occupied_faces':len(set(ii)&occ),'occupied_area_fraction':float(area[list(set(ii)&occ)].sum()/area[ii].sum())} for name,count,ii in zip(REGIONS,q,ids)},'glb_sha256':hi.digest(glb)}


def run(out):
    start=time.perf_counter();out=Path(out);out.mkdir(parents=True,exist_ok=False);sc=hi.load(SCALP);v=np.array(sc['vertices_m']);f=np.array(sc['triangles']);reports={};sheet=Image.new('RGB',(4*340+40,2*365+72),(16,23,35));draw=ImageDraw.Draw(sheet);draw.text((10,8),'Regional half-up | matched authored fixture',font=font(24),fill='white');draw.text((10,38),'Uniform random roots / adaptive density + distributed roots + crown swirl | same geometry budget',font=font(15),fill=(180,195,214))
    for i,(name,adaptive) in enumerate([('control',False),('candidate',True)]):
        p,meta,ids,q=build(v,f,adaptive);reports[name]=export(p,meta,ids,q,v,f,SCALP,out/name);mesh=sp.exact_mesh(out/name/'hair.glb')
        for j,(key,angle,pitch) in enumerate([('front',0,0),('side',90,0),('rear',180,0),('hero',145,18)]):
            im,mask=sp.render(mesh,SCALP,np.array([0,.025,.04]),.45,angle,pitch,size=720);im.save(out/name/(key+'.png'));mask.save(out/name/(key+'-mask.png'));x=8+j*348;y=68+i*365;sheet.paste(im.resize((340,340),Image.Resampling.LANCZOS),(x,y));draw.text((x,y+343),name+' / '+key,font=font(15),fill='white')
    poses=[];planes=ag.scalp_planes(v,f)
    for t in (0.,.5,1.):
        moved,row=move_bundle(p,meta,np.array([.003,.004,.003])*t,planes);poses.append(row)
    hi.dump(out/'candidate'/'moved.hairir.json',hairir(moved,meta,SCALP));np.savez_compressed(out/'candidate'/'moved-curves.npz',points_m=moved)
    sheet.save(out/'comparison.webp',quality=91);b,c=reports['control'],reports['candidate'];decision='ACCEPT_SCOPED_GEOMETRY' if c['crossing_segments']==0 and c['root_spacing_p05_m']>b['root_spacing_p05_m'] and all(c['regions'][k]['occupied_area_fraction']>=b['regions'][k]['occupied_area_fraction']-.01 for k in REGIONS) else 'ROLLBACK';report={'scope':'new synthetic authored half-up fixture, not dev5 version comparison or real reference','scalp_sha256':hi.digest(SCALP),**reports,'decision':decision,'nonconvex_coupon':coupon(),'tie_motion_poses':poses,'visual_gate':'REVIEW_REQUIRED','native':'NOT_TESTED','dense_dynamics':'NOT_TESTED','independent_agent':'NOT_TESTED','elapsed_seconds':round(time.perf_counter()-start,3)};hi.dump(out/'report.json',report);return report

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('out');a=parser.parse_args();print(json.dumps(run(a.out),indent=2))
