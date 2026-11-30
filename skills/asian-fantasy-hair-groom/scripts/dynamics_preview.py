"""Actual cached centerline diagnostic with triangle scalp depth and sampled capsule audit.
Not a surface renderer or full self-collision solver.
"""
import argparse,json
from pathlib import Path
import numpy as np
from numba import njit
from PIL import Image, ImageDraw
import trimesh
import hair_ir as hi
import dynamics_bake as db
import anatomical_groom as ag
import strand_preview as sp

@njit
def lines(p,r,buf,depth,scale):
    h,w=depth.shape
    for i in range(len(p)):
        for j in range(p.shape[1]-1):
            a=p[i,j];b=p[i,j+1];dx=b[0]-a[0];dy=b[1]-a[1];dz=b[2]-a[2];steps=max(1,int(np.ceil(max(abs(dx),abs(dy))*1.5)));width=max(.55,max(r[i,j],r[i,j+1])*scale);tone=28+24*abs(dx)/max(np.sqrt(dx*dx+dy*dy),1e-6)+(i%7)*2
            for k in range(steps+1):
                t=k/steps;x=a[0]+t*dx;y=a[1]+t*dy;z=a[2]+t*dz
                for py in range(int(np.floor(y-width)),int(np.ceil(y+width))+1):
                    for px in range(int(np.floor(x-width)),int(np.ceil(x+width))+1):
                        if 0<=px<w and 0<=py<h and (px-x)**2+(py-y)**2<=width*width and z>depth[py,px]:
                            depth[py,px]=z;buf[py,px,0]=tone+8;buf[py,px,1]=tone;buf[py,px,2]=tone-6

def run(fixture,scalp,bake,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False);bake=Path(bake);report=hi.load(bake/'report.json');db.require(hi.digest(bake/'dynamics.npz')==report['cache_sha256'],'cache hash mismatch');p,q,r,m,n,_,_,_=db.load(fixture,scalp);data=np.load(bake/'dynamics.npz',allow_pickle=False);sc=hi.load(scalp);v=np.array(sc['vertices_m']);f=np.array(sc['triangles']);norm=trimesh.Trimesh(v,f,process=False).vertex_normals;size=540;extent=.48;scale=size/extent;origin=np.array([0,.025,.04]);a,b=np.radians([145,18]);view=np.array([np.sin(a)*np.cos(b),-np.cos(a)*np.cos(b),np.sin(b)]);right=np.cross([0,0,1.],view);right/=np.linalg.norm(right);up=np.cross(view,right);basis=np.stack([right,up,view],axis=1);light=-.45*right+.65*up+.65*view;light/=np.linalg.norm(light);fill=.75*right+.25*up+.2*view;fill/=np.linalg.norm(fill);tex=np.ones((1,1,4),np.uint8)*255
    def project(x):
        z=(x-origin)@basis;z[...,0]=z[...,0]*scale+size/2;z[...,1]=-z[...,1]*scale+size/2;return z
    def render(pos,pose,i,label):
        R=pose[:,:3];T=pose[:,3];buf=np.empty((size,size,3));buf[:]=[19,27,39];depth=np.full((size,size),-1e6);mask=np.zeros((size,size),np.uint8);sp.raster(project(v@R.T+T),f,norm@R.T,np.zeros((len(v),2)),tex,np.array([126,136,153.]),buf,depth,mask,view,light,fill,False,False);lines(project(pos@R.T+T),r,buf,depth,scale);im=Image.fromarray(np.clip(buf,0,255).astype(np.uint8));d=ImageDraw.Draw(im);d.text((9,9),label+' | actual centerlines',fill='white');d.text((9,25),f'Frame {i+1:02d}/25 | 6144 curves | 24 fps',fill=(195,204,220));return im
    ims=[];selected=(0,6,12,18,24)
    for i,(pos,pose) in enumerate(zip(data['dense_m'],data['head_matrices'])):
        im=render(pos,pose,i,'DEV2 BAKED');ims.append(im)
        if i in selected:im.save(out/f'frame-{i+1:02d}.png')
    ims[0].save(out/'motion.gif',save_all=True,append_images=ims[1:],duration=42,loop=0,optimize=False);sheet=Image.new('RGB',(5*260+20,590),(16,23,35));d=ImageDraw.Draw(sheet);d.text((8,8),'Actual version comparison: prior rest geometry rigidly posed vs selected XPBD cache',fill='white');d.text((8,25),'Matched head pose, camera, scalp, strand count and diagnostic centerline raster; not Cycles',fill=(195,204,220))
    for j,i in enumerate(selected):
        x=8+j*260;old=render(q,data['head_matrices'][i],i,'DEV1 RIGID');old.save(out/f'baseline-frame-{i+1:02d}.png');sheet.paste(old.resize((250,250),Image.Resampling.LANCZOS),(x,45));sheet.paste(ims[i].resize((250,250),Image.Resampling.LANCZOS),(x,309));d.text((x,568),f'Frame {i+1:02d}',fill='white')
    sheet.save(out/'comparison.webp',quality=92)
    # Fixed uniformly spaced guide subset; exact finite-segment capsule distance, no all-fiber claim.
    ids=np.arange(0,768,12);rows={'rest':ag.overlap(q[ids],r[ids])}
    for i in (0,6,12,18,24):rows[str(i+1)]=ag.overlap(data['dense_m'][i,ids].astype(float),r[ids])
    hi.dump(out/'sampled-contact.json',{'scope':'64 uniformly selected master guides only, exact finite-segment capsule proxy, excludes adjacent same-fiber segments, no contact response or dense/continuous coverage','guide_indices':ids.tolist(),'metrics':rows,'status':'REVIEW_REQUIRED','cache_sha256':report['cache_sha256']});return rows

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('fixture');a.add_argument('scalp');a.add_argument('bake');a.add_argument('out');q=a.parse_args();print(json.dumps(run(q.fixture,q.scalp,q.bake,q.out),indent=2))
