"""Optional Numba raster for the exact diagnostic MASK/label algorithm, not PBR.
Validate label parity with the reference raster on the actual candidate before use.
"""
import numpy as np
from numba import njit
from render_masked import unit
from hair_ready import need

@njit(cache=False)
def _part(pts,triangles,n,uv,rgba,cutoff,factor,light,hair,label,img,depth,labels,budget):
    size=len(depth);h,w=rgba.shape[:2]
    for tri in triangles:
        i,j,k=tri;p=pts[i];a=pts[j]-p;b=pts[k]-p
        x0=max(0,int(np.floor(min(p[0],pts[j,0],pts[k,0]))));x1=min(size-1,int(np.ceil(max(p[0],pts[j,0],pts[k,0]))))
        y0=max(0,int(np.floor(min(p[1],pts[j,1],pts[k,1]))));y1=min(size-1,int(np.ceil(max(p[1],pts[j,1],pts[k,1]))))
        det=a[0]*b[1]-a[1]*b[0]
        if x0>x1 or y0>y1 or abs(det)<1e-10:continue
        budget-=(x1-x0+1)*(y1-y0+1)
        if budget<0:return budget
        for y in range(y0,y1+1):
            for x in range(x0,x1+1):
                dx=x+.5-p[0];dy=y+.5-p[1];u=(dx*b[1]-dy*b[0])/det;v=(a[0]*dy-a[1]*dx)/det
                if u<0 or v<0 or u+v>1:continue
                z=p[2]+u*a[2]+v*b[2]
                if z<=depth[y,x]:continue
                c=1-u-v;nr=c*n[i]+u*n[j]+v*n[k];norm=max(np.sqrt(np.sum(nr*nr)),1e-8);nl=np.sum(nr*light)/norm
                shade=.33+.63*min(1.,max(0.,abs(nl) if hair else nl));color=np.ones(3)*shade*.84
                if hair:
                    color=factor[:3]*shade
                    if cutoff>=0:
                        tc=c*uv[i]+u*uv[j]+v*uv[k];px=min(w-1.,max(0.,tc[0]*w-.5));py=min(h-1.,max(0.,tc[1]*h-.5));xx=int(np.floor(px));yy=int(np.floor(py));xx1=min(xx+1,w-1);yy1=min(yy+1,h-1);fx=px-xx;fy=py-yy
                        sample=rgba[yy,xx]*(1-fx)*(1-fy)+rgba[yy,xx1]*fx*(1-fy)+rgba[yy1,xx]*(1-fx)*fy+rgba[yy1,xx1]*fx*fy
                        if sample[3]*factor[3]<cutoff:continue
                        for q in range(3):
                            val=sample[q];color[q]=(val/12.92 if val<=.04045 else ((val+.055)/1.055)**2.4)*factor[q]*shade
                    for q in range(3):
                        val=color[q];color[q]=12.92*val if val<=.0031308 else 1.055*max(val,0.)**(1/2.4)-.055
                depth[y,x]=z;labels[y,x]=2 if hair else label
                for q in range(3):img[y,x,q]=np.uint8(min(255.,max(0.,color[q]*255+.5)))
    return budget

def raster_fast(parts,view,center,scale,size=512):
    cam=unit(np.asarray(view,float));right=unit(np.cross([0,1.,0],cam));up=np.cross(cam,right);basis=np.column_stack((right,-up,cam));light=unit(.3*right+.55*up+cam);img=np.full((size,size,3),[238,240,242],dtype=np.uint8);depth=np.full((size,size),-np.inf);labels=np.zeros((size,size),np.uint8);budget=35000000
    for part in parts:
        pts=(part['v']-np.asarray(center))@basis;pts[:,:2]=pts[:,:2]*scale+size*.5
        budget=_part(pts,part['t'],part['n'],part['uv'] if part['uv'] is not None else np.zeros((1,2)),part['rgba'] if part['rgba'] is not None else np.zeros((1,1,4)),float(part['cutoff']) if part['cutoff'] is not None else -1.,np.asarray(part['factor'],float),light,bool(part['hair']),int(part.get('label',1)),img,depth,labels,budget)
        need(budget>=0,'raster budget exceeded')
    return img,labels
