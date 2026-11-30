"""CPU rasterizer of exact reimported GLB; not a DCC or game-engine renderer.
Common orthographic cameras, z-buffer, neutral shading, optional embedded alpha mask.
"""
import argparse, math, json
from pathlib import Path
import numpy as np
from PIL import Image
import trimesh
from numba import njit

@njit(cache=True)
def raster(P,F,N,U,texture,color,buf,depth,mask,view,light,fill,is_hair,alpha_texture):
    h,w=depth.shape;th,tw=texture.shape[:2]
    for f in F:
        a,b,c=f; x0,y0,z0=P[a];x1,y1,z1=P[b];x2,y2,z2=P[c];den=(y1-y2)*(x0-x2)+(x2-x1)*(y0-y2)
        if abs(den)<1e-10:continue
        xmin=max(0,int(math.floor(min(x0,x1,x2))));xmax=min(w-1,int(math.ceil(max(x0,x1,x2))));ymin=max(0,int(math.floor(min(y0,y1,y2))));ymax=min(h-1,int(math.ceil(max(y0,y1,y2))))
        for iy in range(ymin,ymax+1):
            for ix in range(xmin,xmax+1):
                x=ix+.5;y=iy+.5;wa=((y1-y2)*(x-x2)+(x2-x1)*(y-y2))/den;wb=((y2-y0)*(x-x2)+(x0-x2)*(y-y2))/den;wc=1-wa-wb
                if min(wa,wb,wc)<0:continue
                z=wa*z0+wb*z1+wc*z2
                if z<=depth[iy,ix]:continue
                if alpha_texture:
                    u=wa*U[a,0]+wb*U[b,0]+wc*U[c,0];v=wa*U[a,1]+wb*U[b,1]+wc*U[c,1];xx=max(0,min(tw-1,int(u*(tw-1))));yy=max(0,min(th-1,int((1-v)*(th-1))))
                    if texture[yy,xx,3]<90:continue
                nx=N[a,0]*wa+N[b,0]*wb+N[c,0]*wc;ny=N[a,1]*wa+N[b,1]*wb+N[c,1]*wc;nz=N[a,2]*wa+N[b,2]*wb+N[c,2]*wc;ln=max(1e-12,math.sqrt(nx*nx+ny*ny+nz*nz));nx/=ln;ny/=ln;nz/=ln;ndv=nx*view[0]+ny*view[1]+nz*view[2]
                if ndv<0:nx=-nx;ny=-ny;nz=-nz;ndv=-ndv
                lum=.48+.44*max(0.,nx*light[0]+ny*light[1]+nz*light[2])+.14*max(0.,nx*fill[0]+ny*fill[1]+nz*fill[2])+.10*(1-ndv)**2
                for k in range(3):buf[iy,ix,k]=min(255.,color[k]*lum)
                mask[iy,ix]=1 if is_hair else 0;depth[iy,ix]=z


def exact_mesh(path):
    m=trimesh.load(path,force='mesh',process=False);v=np.asarray(m.vertices)[:,[0,2,1]].copy();v[:,1]*=-1;f=np.asarray(m.faces,dtype=np.int32);n=np.asarray(trimesh.Trimesh(vertices=v,faces=f,process=False).vertex_normals);u=np.zeros((len(v),2));tex=np.ones((1,1,4),np.uint8)*255;has=False
    if getattr(m.visual,'kind',None)=='texture' and getattr(m.visual,'uv',None) is not None:
        t=getattr(m.visual.material,'baseColorTexture',None)
        if t is not None:tex=np.asarray(t.convert('RGBA'));u=np.asarray(m.visual.uv);has=True
    return v,f,n,u,tex,has


def render(mesh,scalp_path,origin,extent,angle,pitch=0,size=900,proxy=True):
    v,f,n,u,tex,alpha=mesh;a=np.radians(angle);p=np.radians(pitch);view=np.array([np.sin(a)*np.cos(p),-np.cos(a)*np.cos(p),np.sin(p)]);r=np.cross([0,0,1.],view);r/=np.linalg.norm(r);up=np.cross(view,r);basis=np.stack([r,up,view],axis=1)
    def proj(v):
        q=(v-origin)@basis;return np.column_stack([q[:,0]*size/extent+size/2,-q[:,1]*size/extent+size/2,q[:,2]])
    yy,xx=np.mgrid[:size,:size];g=np.clip(1-(((xx-size*.5)/(size*.9))**2+((yy-size*.43)/(size*.9))**2),0,1);buf=np.stack([13+10*g,19+13*g,30+19*g],axis=2).astype(np.float64);depth=np.full((size,size),-1e6);mask=np.zeros((size,size),np.uint8);light=-.45*r+.65*up+.65*view;light/=np.linalg.norm(light);fill=.75*r+.25*up+.2*view;fill/=np.linalg.norm(fill)
    if proxy:
        s=json.loads(Path(scalp_path).read_text());sv=np.asarray(s['vertices_m']);sf=np.asarray(s['triangles'],np.int32);sn=np.asarray(trimesh.Trimesh(vertices=sv,faces=sf,process=False).vertex_normals);raster(proj(sv),sf,sn,np.zeros((len(sv),2)),tex,np.array([126,136,153.]),buf,depth,mask,view,light,fill,False,False)
    raster(proj(v),f,n,u,tex,np.array([190.,196.,216.]),buf,depth,mask,view,light,fill,True,alpha)
    return Image.fromarray(np.clip(buf,0,255).astype(np.uint8)),Image.fromarray(mask*255)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('glb');p.add_argument('scalp');p.add_argument('output');p.add_argument('--origin',type=float,nargs=3,required=True);p.add_argument('--extent',type=float,required=True);p.add_argument('--size',type=int,default=900);a=p.parse_args();out=Path(a.output);out.mkdir(parents=True,exist_ok=False);m=exact_mesh(a.glb)
    if not 256<=a.size<=2400 or not .02<=a.extent<=5:raise ValueError('invalid preview settings')
    for name,angle,pitch in [('front',0,0),('side',90,0),('back',180,0),('hero',-34,7)]:
        im,mask=render(m,a.scalp,np.array(a.origin),a.extent,angle,pitch,a.size);im.save(out/(name+'.png'));mask.save(out/(name+'-mask.png'))
if __name__=='__main__':main()
