"""Bounded triangle reduction and non-overlapping projected UV charts. CPU only.
Not deformation-aware quad retopology or an artist-approved atlas.
"""
from collections import defaultdict, deque
import math
import numpy as np
from hair_ready import need, overlap
from anatomical_body import surface_metrics


def vtk_mesh(v,t):
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkPolyData,vtkCellArray
    from vtkmodules.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray
    p=vtkPoints();p.SetData(numpy_to_vtk(np.ascontiguousarray(v,dtype=np.float64),deep=True))
    c=vtkCellArray();c.SetData(numpy_to_vtkIdTypeArray(np.arange(0,3*len(t)+1,3,dtype=np.int64),deep=True),numpy_to_vtkIdTypeArray(np.ascontiguousarray(t,dtype=np.int64).ravel(),deep=True))
    m=vtkPolyData();m.SetPoints(p);m.SetPolys(c);return m


def reduce_body(v,t,protected,cut,ratio=.80):
    """Preserve whole upper patch and exact shared boundary; weld exact coordinates only."""
    from vtkmodules.vtkFiltersCore import vtkDecimatePro
    from vtkmodules.util.numpy_support import vtk_to_numpy
    need(.0<=ratio<=.85,'reduction outside bounded range')
    h=np.flatnonzero(v[t,1].min(axis=1)>=cut);need(len(h) and set(protected)<=set(h),'protected scalp not inside preserved patch')
    mask=np.ones(len(t),bool);mask[h]=False;need(mask.any(),'empty reducible body')
    body=t[mask];ids,inv=np.unique(body.ravel(),return_inverse=True);mesh=vtk_mesh(v[ids],inv.reshape(-1,3))
    dec=vtkDecimatePro();dec.SetInputData(mesh);dec.SetTargetReduction(ratio);dec.PreserveTopologyOn();dec.SplittingOff();dec.BoundaryVertexDeletionOff();dec.Update();o=dec.GetOutput()
    vv=vtk_to_numpy(o.GetPoints().GetData()).copy();ff=vtk_to_numpy(o.GetPolys().GetConnectivityArray()).reshape(-1,3).copy()
    hi,iv=np.unique(t[h].ravel(),return_inverse=True);both=np.concatenate((v[hi],vv));bf=np.concatenate((iv.reshape(-1,3),ff+len(hi)))
    u,i=np.unique(both,axis=0,return_inverse=True);f=i[bf];s=surface_metrics(u,f);need(s['status']=='PASS' and s['euler_characteristic']==2,'reduced/welded body topology failed')
    need(np.array_equal(u[f[:len(h)]],v[t[h]]),'protected patch changed')
    sf=np.searchsorted(h,protected);need(np.array_equal(h[sf],protected),'scalp mapping mismatch')
    return u,f,sf,{'protected_triangles':len(h),'input_triangles':len(t),'output_triangles':len(f),'body_target_reduction':ratio,'actual_total_reduction':1-len(f)/len(t),'welded_topology':s}


def normal_data(v,t):
    n=np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]]);area=np.linalg.norm(n,axis=1)/2;need(np.all(area>1e-12),'degenerate geometric triangle')
    accum=np.zeros_like(v)
    for k in range(3):np.add.at(accum,t[:,k],n)
    length=np.linalg.norm(accum,axis=1);need(np.all(length>1e-12),'invalid vertex normals');return n,accum/length[:,None],area


def adjacency(t):
    edges={};adj=[[] for _ in t]
    for i,tri in enumerate(t):
        for a,b in zip(tri,np.roll(tri,-1)):
            key=(int(min(a,b)),int(max(a,b)))
            if key in edges:
                j=edges.pop(key);adj[i].append(j);adj[j].append(i)
            else:edges[key]=i
    need(not edges,'atlas needs closed welded mesh');return adj


def axes_projection(axis,sign):
    # u cross v faces the signed dominant normal.
    a=(axis+1)%3;b=(axis+2)%3
    return a,b,sign


def tri_cells(q,cell=.008):
    lo=np.floor(np.min(q,axis=0)/cell).astype(int);hi=np.floor(np.max(q,axis=0)/cell).astype(int)
    return [(x,y) for x in range(lo[0],hi[0]+1) for y in range(lo[1],hi[1]+1)]


def make_charts(v,t,scalp_faces,scalp_uv,patch_m=.22):
    """Greedy connected same-axis charts; reject positive-area overlaps via SAT.
    The protected scalp has an independent authored attachment UV, used as one chart.
    """
    fn,_,_=normal_data(v,t);axis=np.argmax(np.abs(fn),axis=1);sign=np.where(fn[np.arange(len(t)),axis]>0,1,-1);adj=adjacency(t)
    done=np.zeros(len(t),bool);scalp=np.asarray(scalp_faces,dtype=int);done[scalp]=True
    cv=np.unique(t[scalp]);need(set(cv)==set(scalp_uv),'incomplete scalp UV mapping');uv=np.array([scalp_uv[int(i)] for i in cv],float)
    # Scale the crown chart to physical units; preserve independent attachment UV untouched.
    extent=max(np.ptp(v[cv,0]),np.ptp(v[cv,2]))/max(np.ptp(uv,axis=0));uv*=extent
    qs=uv[np.searchsorted(cv,t[scalp])];cross=lambda q:(q[:,1,0]-q[:,0,0])*(q[:,2,1]-q[:,0,1])-(q[:,1,1]-q[:,0,1])*(q[:,2,0]-q[:,0,0])
    s=cross(qs);need(np.all(s>0) or np.all(s<0),'invalid crown projection');
    if s[0]<0:uv[:,1]*=-1
    charts=[{'faces':scalp.tolist(),'vertices':cv,'uv':uv,'kind':'crown'}];checks=0
    # Precompute positive oriented planar projections by face direction.
    for ax in range(3):
        for sg in (-1,1):
            a,b,sg=axes_projection(ax,sg);vp=np.column_stack((v[:,a],v[:,b]*sg));q=vp[t];members=np.flatnonzero((axis==ax)&(sign==sg)&~done)
            for seed in members:
                if done[seed]:continue
                fs=[];grid=defaultdict(list);queued={int(seed)};queue=deque([int(seed)]);lo=np.array([np.inf,np.inf]);hi=-lo
                while queue:
                    i=queue.popleft()
                    if done[i] or axis[i]!=ax or sign[i]!=sg:continue
                    tri=q[i];l=np.minimum(lo,tri.min(axis=0));h=np.maximum(hi,tri.max(axis=0))
                    if fs and np.max(h-l)>patch_m:continue
                    cells=tri_cells(tri);neighbors={j for c in cells for j in grid[c]};blocked=False
                    for j in neighbors:
                        checks+=1;need(checks<=4_000_000,'chart overlap check budget exceeded')
                        # Fast bounding box rejection before the exact separating-axis predicate.
                        other=q[j]
                        if np.any(np.minimum(tri.max(axis=0),other.max(axis=0))-np.maximum(tri.min(axis=0),other.min(axis=0))<=1e-12):continue
                        if overlap(tri.tolist(),other.tolist()):blocked=True;break
                    if blocked:continue
                    fs.append(i);done[i]=True;lo,hi=l,h
                    for c in cells:grid[c].append(i)
                    for j in adj[i]:
                        if j not in queued and not done[j] and axis[j]==ax and sign[j]==sg:queue.append(j);queued.add(j)
                need(fs,'empty chart');ids=np.unique(t[fs]);charts.append({'faces':fs,'vertices':ids,'uv':vp[ids],'kind':f'projection_{ax}_{sg}'})
    need(done.all(),'UV faces omitted');need(len(charts)<=5000,'chart count budget exceeded');return charts,checks


def pack_charts(charts,res=2048,pad=4):
    """Deterministic non-overlapping padded shelves; maximize common texel density."""
    need(res in (1024,2048,4096) and 2<=pad<=8,'invalid atlas settings')
    spans=[np.ptp(c['uv'],axis=0) for c in charts]
    def attempt(density):
        wh=[tuple(np.maximum(1,np.ceil(s*density).astype(int))+2*pad+1) for s in spans];order=sorted(range(len(wh)),key=lambda i:(-wh[i][1],-wh[i][0],i));rect=[None]*len(wh);x=y=row=0
        for i in order:
            w,h=wh[i]
            if w>res or h>res:return None
            if x+w>res:y+=row;x=0;row=0
            if y+h>res:return None
            rect[i]=(x,y,int(w),int(h));x+=w;row=max(row,h)
        return rect
    lo,hi=1.,12000.;need(attempt(lo) is not None,'atlas padding budget exceeded')
    for _ in range(22):
        mid=(lo+hi)/2
        if attempt(mid) is None:hi=mid
        else:lo=mid
    rect=attempt(lo);need(rect is not None,'atlas pack failure');return rect,lo


def split_atlas(v,t,charts,rect,density,res,pad,scalp_order):
    """Split only at chart seams; place crown vertices in original scalp order.
    Face order is unchanged and every runtime vertex maps to welded source index.
    """
    positions=[];uv=[];mapping=[];runtime=np.full_like(t,-1);chart_ids=np.full(len(t),-1,dtype=np.int64);seams=defaultdict(list)
    for i,c in enumerate(charts):
        ids=c['vertices'];coords=c['uv'];
        if i==0:
            need(set(scalp_order)==set(ids),'scalp order mismatch');order=np.searchsorted(ids,scalp_order);ids=ids[order];coords=coords[order]
        x,y,w,h=rect[i];packed=(coords-coords.min(axis=0))*density+[x+pad+.5,y+pad+.5];packed/=res
        start=len(positions);positions.extend(v[ids].tolist());uv.extend(packed.tolist());mapping.extend(ids.tolist());lut={int(k):start+j for j,k in enumerate(ids)}
        for k in ids:seams[int(k)].append(lut[int(k)])
        for f in c['faces']:
            runtime[f]=[lut[int(k)] for k in t[f]];chart_ids[f]=i
    need(np.all(runtime>=0) and np.all(chart_ids>=0),'missing runtime faces');need(np.array_equal(np.array(mapping)[runtime],t),'weld mapping mismatch')
    return np.asarray(positions),runtime,np.asarray(uv),np.array(mapping),chart_ids,[a for a in seams.values() if len(a)>1]


def exact_uv_overlap(a,b):
    # Inputs are float32 UV mapped to pixel coordinates. The dyadic lattice is
    # exact within the bounded atlas (pixel >= 0.5). Integer SAT avoids false
    # positive area on exactly shared edges from floating dot products.
    def integer(q):return [tuple(int(round(float(x)*2**40)) for x in v) for v in q]
    a,b=integer(a),integer(b)
    for tri in (a,b):
        for p,r in zip(tri,tri[1:]+tri[:1]):
            dx,dy=r[1]-p[1],p[0]-r[0]
            pa=[dx*x+dy*y for x,y in a];pb=[dx*x+dy*y for x,y in b]
            if min(max(pa),max(pb))<=max(min(pa),min(pb)):return False
    return True

def uv_metrics(v,t,uv,res,chart_ids,rect,strict=True):
    """Independent positive area SAT checks on float32 atlas, plus density metrics."""
    q=np.asarray(uv,dtype=np.float32).astype(float)[t];area=(q[:,1,0]-q[:,0,0])*(q[:,2,1]-q[:,0,1])-(q[:,1,1]-q[:,0,1])*(q[:,2,0]-q[:,0,0]);need(np.all(area>1e-15),'folded/zero atlas triangles');need(q.min()>=0 and q.max()<=1,'atlas out of bounds')
    # Chart rectangles are disjoint by packing. Independently verify all rectangles and
    # then all candidate overlapping triangle AABBs inside each chart.
    for i,(x,y,w,h) in enumerate(rect):
        need(0<=x and 0<=y and x+w<=res and y+h<=res,'bad chart bounds');
        for a,b,c,d in rect[:i]:need(x+w<=a or a+c<=x or y+h<=b or b+d<=y,'packed rectangles overlap')
    checks=0;overlaps=0;bad=[]
    for i in range(len(rect)):
        grid=defaultdict(list);fs=np.flatnonzero(chart_ids==i);x,y,w,h=rect[i];p=q[fs]*res;need(np.all(p[:,:,0]>=x) and np.all(p[:,:,0]<=x+w) and np.all(p[:,:,1]>=y) and np.all(p[:,:,1]<=y+h),'triangle outside chart')
        for j,tri in zip(fs,p):
            cells=tri_cells(tri,cell=12);neighbors={k for c in cells for k in grid[c]}
            for k in neighbors:
                checks+=1;need(checks<=6_000_000,'atlas QA budget exceeded');other=q[k]*res
                if np.any(np.minimum(tri.max(axis=0),other.max(axis=0))-np.maximum(tri.min(axis=0),other.min(axis=0))<=1e-8):continue
                # Shared vertices use exactly the same packed coordinates. SAT uses float64.
                if exact_uv_overlap(tri,other):overlaps+=1;bad.append([int(k),int(j),i])
            for c in cells:grid[c].append(int(j))
    need(not strict or overlaps==0,f'atlas positive-area overlap count {overlaps}');_,_,ga=normal_data(v,t);density=np.sqrt((area/2)*res*res/ga)
    return {'status':'PASS' if overlaps==0 else 'FAIL','triangles':len(t),'chart_count':len(rect),'overlap_pairs':overlaps,'bad_pairs':bad,'candidate_checks':checks,'flipped_or_zero_uv_faces':0,'uv_triangle_area_fraction':float(area.sum()/2),'texels_per_meter_percentiles':dict(zip(('p01','p50','p99'),np.percentile(density,[1,50,99]).tolist())),'limitations':'Exact dyadic-integer positive-area SAT on packed float32 UV; chart projection atlas, not semantic artist unwrap.'}

def repair_pack(v,t,charts,scalp_order,res=2048,pad=4,max_passes=5):
    """Isolate offending faces after exact float32 checks; never split crown."""
    history=[]
    for attempt in range(max_passes+1):
        rect,density=pack_charts(charts,res,pad)
        p,ft,uv,m,ci,groups=split_atlas(v,t,charts,rect,density,res,pad,scalp_order)
        r=uv_metrics(p,ft,uv,res,ci,rect,strict=False)
        history.append({'pass':attempt,'charts':len(charts),'overlap_pairs':r['overlap_pairs'],'density':density})
        if r['overlap_pairs']==0:return p,ft,uv,m,ci,groups,rect,r,history
        need(attempt<max_passes,'float32 atlas repair limit exceeded')
        bad=defaultdict(set)
        for a,b,c in r['bad_pairs']:
            need(c!=0,'protected crown UV overlap; reauthor atlas without changing attachment UV')
            bad[c].add(b)
        new=[];singles=[]
        for i,c in enumerate(charts):
            if i not in bad:new.append(c);continue
            ids=c['vertices'];q=c['uv'];fs=[f for f in c['faces'] if f not in bad[i]]
            if fs:
                keep=np.unique(t[fs]);new.append({'faces':fs,'vertices':keep,'uv':q[np.searchsorted(ids,keep)],'kind':c['kind']})
            for f in sorted(bad[i]):
                keep=np.unique(t[f]);singles.append({'faces':[f],'vertices':keep,'uv':q[np.searchsorted(ids,keep)],'kind':'repair_island'})
        charts=new+singles
        need(len(charts)<=5000,'atlas chart limit exceeded')
    raise ValueError('unreachable atlas state')
