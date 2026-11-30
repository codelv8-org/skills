"""Fixed-camera CPU GLB diagnostic with actual alpha masking; not a PBR renderer."""
import argparse, io, math
from pathlib import Path
import numpy as np
from PIL import Image
from hair_ready import need, dump, sha
from textured_assembly import parse_glb, acc, png_bytes


def unit(x):return x/np.linalg.norm(x)
def srgb(x):return np.where(x<=.0031308,12.92*x,1.055*np.power(np.maximum(x,0),1/2.4)-.055)
def linear(x):return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)

def parts_from_glb(path):
    raw,d,data=parse_glb(path);parts=[]
    for node in d['nodes']:
        if 'mesh' not in node:continue
        need(not ({'matrix','rotation','translation','scale'}&set(node)),'mesh transform unsupported')
        for p in d['meshes'][node['mesh']]['primitives']:
            a=p['attributes'];v=acc(d,data,a['POSITION'],'VEC3',(5126,)).astype(float);t=acc(d,data,p['indices'],'SCALAR',(5123,5125)).reshape(-1,3).astype(int);mat=d['materials'][p['material']];pr=mat['pbrMetallicRoughness'];hair=node['name'].startswith('companion_');uv=None;rgba=None;cutoff=None;factor=pr.get('baseColorFactor',[1,1,1,1]);n=acc(d,data,a['NORMAL'],'VEC3',(5126,)).astype(float)
            if hair and mat.get('alphaMode')=='MASK':
                uv=acc(d,data,a['TEXCOORD_0'],'VEC2',(5126,)).astype(float);rgba=np.asarray(Image.open(io.BytesIO(png_bytes(d,data,pr['baseColorTexture']['index']))).convert('RGBA'))/255.;cutoff=mat['alphaCutoff']
            parts.append({'v':v,'t':t,'n':n,'uv':uv,'rgba':rgba,'cutoff':cutoff,'factor':factor,'hair':hair})
    return parts

def raster(parts,view,center,scale,size=512):
    cam=unit(np.asarray(view,float));right=unit(np.cross([0,1.,0],cam));up=np.cross(cam,right);basis=np.column_stack((right,-up,cam));light=unit(.3*right+.55*up+cam);img=np.full((size,size,3),[238,240,242],dtype=np.uint8);depth=np.full((size,size),-np.inf);labels=np.zeros((size,size),np.uint8);budget=35000000
    for part in parts:
        v,t,n,uv,rgba,cutoff,factor,hair=[part[k] for k in ('v','t','n','uv','rgba','cutoff','factor','hair')];pts=(v-np.asarray(center))@basis;pts[:,:2]=pts[:,:2]*scale+size*.5
        for tri in t:
            p=pts[tri];lo=np.maximum(np.floor(p[:,:2].min(0)).astype(int),0);hi=np.minimum(np.ceil(p[:,:2].max(0)).astype(int),size-1)
            if np.any(hi<lo):continue
            a,b=p[1,:2]-p[0,:2],p[2,:2]-p[0,:2];det=a[0]*b[1]-a[1]*b[0]
            if abs(det)<1e-10:continue
            budget-=int(np.prod(hi-lo+1));need(budget>=0,'raster budget exceeded');xx,yy=np.meshgrid(np.arange(lo[0],hi[0]+1)+.5,np.arange(lo[1],hi[1]+1)+.5);dx=xx-p[0,0];dy=yy-p[0,1];u=(dx*b[1]-dy*b[0])/det;w=(a[0]*dy-a[1]*dx)/det;inside=(u>=0)&(w>=0)&(u+w<=1);z=p[0,2]+u*(p[1,2]-p[0,2])+w*(p[2,2]-p[0,2]);dd=depth[lo[1]:hi[1]+1,lo[0]:hi[0]+1];m=inside&(z>dd)
            if not m.any():continue
            iy,ix=np.nonzero(m);bc=np.column_stack((1-u[m]-w[m],u[m],w[m]));nr=bc@n[tri];nr/=np.maximum(np.linalg.norm(nr,axis=1)[:,None],1e-8);shade=.33+.63*np.clip(np.abs(nr@light) if hair else nr@light,0,1)
            if hair:
                base=np.array(factor[:3]);color=np.broadcast_to(base,(len(iy),3)).copy()
                if rgba is not None:
                    coords=bc@uv[tri];h,wi=rgba.shape[:2];px=np.clip(coords[:,0]*wi-.5,0,wi-1);py=np.clip(coords[:,1]*h-.5,0,h-1);x0=np.floor(px).astype(int);y0=np.floor(py).astype(int);x1=np.minimum(x0+1,wi-1);y1=np.minimum(y0+1,h-1);fx=px-x0;fy=py-y0;sample=rgba[y0,x0]*(1-fx)[:,None]*(1-fy)[:,None]+rgba[y0,x1]*fx[:,None]*(1-fy)[:,None]+rgba[y1,x0]*(1-fx)[:,None]*fy[:,None]+rgba[y1,x1]*fx[:,None]*fy[:,None];valid=sample[:,3]*factor[3]>=cutoff;iy=iy[valid];ix=ix[valid];shade=shade[valid];color=linear(sample[valid,:3])*base
                rgb=srgb(color*shade[:,None]);label=2
            else:rgb=np.tile(shade[:,None]*.84,(1,3));label=part.get('label',1)
            dd[iy,ix]=z[iy,ix];img[lo[1]+iy,lo[0]+ix]=np.uint8(np.clip(rgb*255+.5,0,255));labels[lo[1]+iy,lo[0]+ix]=label
    return img,labels

def render_views(path,out):
    need(not out.exists(),'render directory exists');out.mkdir(parents=True);p=parts_from_glb(path);center=(0,1.65,0);scale=690;views={};
    for name,view in [('front',(0,0,1)),('three_quarter',(1,.12,1)),('side',(1,0,0)),('back',(0,0,-1))]:
        im,labels=raster(p,view,center,scale);Image.fromarray(im).save(out/(name+'.png'));Image.fromarray(labels).save(out/(name+'-labels.png'));views[name]={'camera':view,'visible_hair_pixels':int((labels==2).sum()),'visible_body_pixels':int((labels==1).sum())}
    q={'status':'MASKED_CPU_DIAGNOSTIC','glb_sha256':sha(path.read_bytes()),'center_m':center,'pixels_per_meter':scale,'size':512,'views':views,'limitations':'Exact mesh/UV/embedded basecolor-alpha with bilinear MASK discard, smooth-normal diagnostic lighting, gray body; no normal-map shading, PBR, mipmapping or engine.'};(out/'render-report.json').write_bytes(dump(q));return q
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('glb',type=Path);a.add_argument('out',type=Path);p=a.parse_args();print(render_views(p.glb,p.out))
