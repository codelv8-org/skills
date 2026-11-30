"""Budget-preserving sampled swept-ribbon simplification; no engine certification."""
import heapq
import numpy as np


def require(ok,msg):
    if not ok: raise ValueError(msg)


def allocate(fits, samples):
    """Distribute a fixed global number of knots; endpoints preserved per card.

    At each step split the segment having greatest sampled 3D deviation over
    center and both edge curves (longitudinal UV correspondence preserved).
    Compare on a common dense parameter grid; not a continuous error bound.
    """
    require(bool(fits) and type(samples)==int and 3<=samples<=64,'invalid allocation')
    grids=[]; traces=[]; chosen=[]; heap=[]
    def interval(i,a,b):
        if b-a<=1:return
        t=grids[i];p=traces[i];v=(t[a+1:b]-t[a])/(t[b]-t[a]);linear=p[a]+v[:,None,None]*(p[b]-p[a]);err=np.linalg.norm(p[a+1:b]-linear,axis=2).max(axis=1);j=int(np.argmax(err))+a+1
        # Longest-span tie break distributes knots on exactly straight cards.
        heapq.heappush(heap,(-float(err[j-a-1]),-float(t[b]-t[a]),i,a,b,j))
    for i,fit in enumerate(fits):
        c,w,_,width,u,*_=fit
        t=np.unique(np.r_[u,np.linspace(0,1,129)]);center=np.column_stack([np.interp(t,u,c[:,k]) for k in range(3)]);axis=np.column_stack([np.interp(t,u,w[:,k]) for k in range(3)]);axis/=np.maximum(1e-12,np.linalg.norm(axis,axis=1,keepdims=True));half=axis*np.interp(t,u,width)[:,None]/2
        require(np.isfinite(center).all() and np.isfinite(half).all(),'invalid fitted card')
        grids.append(t);traces.append(np.stack([center,center-half,center+half],axis=1));chosen.append({0,len(t)-1});interval(i,0,len(t)-1)
    # Guarantee at least three samples per card before global allocation.
    for i in range(len(fits)):
        rows=[x for x in heap if x[2]==i];require(bool(rows),'no interior candidate');best=min(rows);heap.remove(best);heapq.heapify(heap);_,_,_,a,b,j=best;chosen[i].add(j);interval(i,a,j);interval(i,j,b)
    total=len(fits)*samples
    for _ in range(total-3*len(fits)):
        while heap:
            row=heapq.heappop(heap);_,_,i,a,b,j=row
            if len(chosen[i])<64:break
        else:raise ValueError('insufficient adaptive sample capacity')
        chosen[i].add(j);interval(i,a,j);interval(i,j,b)
    knots=[grids[i][sorted(k)] for i,k in enumerate(chosen)]
    def error(i,s):
        t=grids[i];p=traces[i];# sampled swept-edge correspondence, not silhouette
        at=np.stack([np.interp(s,t,p[:,j,k]) for j in range(3) for k in range(3)],axis=1)
        rec=np.stack([np.interp(t,s,at[:,j]) for j in range(9)],axis=1).reshape(-1,3,3)
        return float(np.linalg.norm(p-rec,axis=2).max())
    uniform=[error(i,np.linspace(0,1,samples)) for i in range(len(fits))];adapt=[error(i,k) for i,k in enumerate(knots)]
    return knots,{'scope':'sampled 3D center and swept edge chord error, not visual match','total_samples':sum(map(len,knots)),'min_samples':min(map(len,knots)),'max_samples':max(map(len,knots)),'uniform_max_error_m':max(uniform),'adaptive_max_error_m':max(adapt),'uniform_mean_card_max_error_m':float(np.mean(uniform)),'adaptive_mean_card_max_error_m':float(np.mean(adapt))}
