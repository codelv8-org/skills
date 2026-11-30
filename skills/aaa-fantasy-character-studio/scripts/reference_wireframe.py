"""Depth-tested quad wire overlay on actual native GLB normals/geometry."""
import numpy as np
from numba import njit
from PIL import Image
from fast_masked import raster_fast
from render_masked import unit


@njit(cache=False)
def depth_part(pts,t,depth):
    size=len(depth)
    for tri in t:
        p=pts[tri[0]];a=pts[tri[1]]-p;b=pts[tri[2]]-p
        det=a[0]*b[1]-a[1]*b[0]
        if abs(det)<1e-10:continue
        x0=max(0,int(np.floor(min(p[0],p[0]+a[0],p[0]+b[0]))));x1=min(size-1,int(np.ceil(max(p[0],p[0]+a[0],p[0]+b[0]))))
        y0=max(0,int(np.floor(min(p[1],p[1]+a[1],p[1]+b[1]))));y1=min(size-1,int(np.ceil(max(p[1],p[1]+a[1],p[1]+b[1]))))
        for y in range(y0,y1+1):
            for x in range(x0,x1+1):
                dx=x+.5-p[0];dy=y+.5-p[1];u=(dx*b[1]-dy*b[0])/det;v=(a[0]*dy-a[1]*dx)/det
                if u<0 or v<0 or u+v>1:continue
                z=p[2]+u*a[2]+v*b[2]
                if z>depth[y,x]:depth[y,x]=z


@njit(cache=False)
def edges_visible(pts,edges,depth,im,tol):
    size=len(depth)
    for a,b in edges:
        p=pts[a];q=pts[b];n=max(2,int(np.ceil(np.linalg.norm(q[:2]-p[:2])*2)))
        for j in range(n+1):
            f=j/n;r=p*(1-f)+q*f;x=int(np.floor(r[0]));y=int(np.floor(r[1]))
            if x<0 or y<0 or x>=size or y>=size:continue
            if r[2]+tol<depth[y,x]:continue
            im[y,x,0]=46;im[y,x,1]=58;im[y,x,2]=74


def render_wireframe(parts,quads,view,camera,path):
    assert quads.ndim==2 and quads.shape[1]==4 and quads.min()>=0 and quads.max()<len(parts[0]['v'])
    size=camera['resolution']*2;scale=camera['pixels_per_meter']*2;center=np.asarray(camera['center_m']);cam=unit(np.asarray(view,float));right=unit(np.cross([0,1.,0],cam));up=np.cross(cam,right);basis=np.column_stack((right,-up,cam));image,_=raster_fast(parts,view,center,scale,size);depth=np.full((size,size),-np.inf);skin=None
    for i,part in enumerate(parts):
        pts=(part['v']-center)@basis;pts[:,:2]=pts[:,:2]*scale+size*.5;depth_part(pts,part['t'],depth)
        if i==0:skin=pts
    edges=np.unique(np.sort(np.concatenate([quads[:,[i,(i+1)%4]] for i in range(4)]),axis=1),axis=0)
    # One-pixel world tolerance for depth discretization. This is a visual
    # wire overlay, not exact hidden-line classification or a topology gate.
    edges_visible(skin,edges,depth,image,1/scale);Image.fromarray(image).save(path)
