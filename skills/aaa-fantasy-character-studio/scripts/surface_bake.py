"""CPU diagnostic UV raster bake. Sampled high vertex normals and bounded AO rays.
Original procedural skin tint/roughness; not photographic skin or dense ray-projected normals.
"""
from pathlib import Path
import numpy as np
from scipy.ndimage import distance_transform_edt
from scipy.spatial import cKDTree
from PIL import Image
from hair_ready import need,sha
from surface_atlas import normal_data,vtk_mesh


def normalize(a):
    l=np.linalg.norm(a,axis=-1,keepdims=True);need(np.all(l>1e-12),'zero vector');return a/l


def tangent_basis(v,t,uv,n):
    e1=v[t[:,1]]-v[t[:,0]];e2=v[t[:,2]]-v[t[:,0]];d1=uv[t[:,1]]-uv[t[:,0]];d2=uv[t[:,2]]-uv[t[:,0]];det=d1[:,0]*d2[:,1]-d1[:,1]*d2[:,0];need(np.all(det>1e-15),'invalid UV tangent determinant')
    ta=(e1*d2[:,1,None]-e2*d1[:,1,None])/det[:,None];bi=(-e1*d2[:,0,None]+e2*d1[:,0,None])/det[:,None];area=np.linalg.norm(np.cross(e1,e2),axis=1);a=np.zeros_like(v);b=np.zeros_like(v)
    for k in range(3):np.add.at(a,t[:,k],ta*area[:,None]);np.add.at(b,t[:,k],bi*area[:,None])
    a=normalize(a-n*np.sum(a*n,axis=1)[:,None]);w=np.where(np.sum(np.cross(n,a)*b,axis=1)<0,-1.,1.);return np.column_stack((a,w))


def high_samples(high_v,high_t,low_v):
    _,hn,_=normal_data(high_v,high_t);d,idx=cKDTree(high_v).query(low_v,k=1);need(d.max()<1e-6,'decimator moved vertices; exact high vertex correspondence unavailable');return hn[idx],{'max_correspondence_error_m':float(d.max()),'samples':len(idx),'method':'exact retained high-vertex area-weighted normals; interpolated per UV pixel, not dense cage ray bake'}


def ao_rays(high_v,high_t,low_v,n,radius=.06,rays=6):
    from vtkmodules.vtkCommonDataModel import vtkStaticCellLocator,vtkGenericCell
    from vtkmodules.vtkCommonCore import reference
    need(rays in (4,6,8) and .01<=radius<=.10 and len(low_v)*rays<=400000,'AO ray budget exceeded');locator=vtkStaticCellLocator();mesh=vtk_mesh(high_v,high_t);locator.SetDataSet(mesh);locator.BuildLocator();cell=vtkGenericCell();u=normalize(np.cross(n,np.where((np.abs(n[:,1])<.9)[:,None],[0.,1.,0.],[1.,0.,0.])));b=np.cross(n,u);starts=low_v+n*.001;hits=np.zeros(len(low_v),int);ang=np.arange(rays)*2*np.pi/rays
    for i in range(len(low_v)):
        p=tuple(starts[i]);dirs=.72*n[i]+.694*(np.cos(ang)[:,None]*u[i]+np.sin(ang)[:,None]*b[i]);
        for d in dirs:
            ts=reference(0.);sub=reference(0);cid=reference(0);point=[0.,0.,0.];coords=[0.,0.,0.];hit=locator.IntersectWithLine(p,tuple(starts[i]+d*radius),1e-7,ts,point,coords,sub,cid,cell)
            hits[i]+=bool(hit)
    ao=1-hits/rays
    return ao,{'rays':int(len(low_v)*rays),'occluded_rays':int(hits.sum()),'radius_m':radius,'origin_bias_m':.001,'rays_per_retained_vertex':rays,'min_mean_max':list(map(float,[ao.min(),ao.mean(),ao.max()])),'method':'bounded ray visibility on exact high geometry; vertex samples interpolated in UV, not full hemispherical AO'}


def skin_values(v,h):
    x,y,z=v.T/h; # original authored neutral skin tint, no external images
    blush=np.exp(-((y-.925)/.035)**2)*np.clip(z*8,0,1)*np.exp(-((np.abs(x)-.027)/.03)**2)
    variation=.015*np.sin(31*x+12*y)*np.sin(37*z-5*y)
    base=np.column_stack((.79+.05*blush+variation,.61-.035*blush+variation,.53-.025*blush+variation));rough=np.clip(.56+.07*np.sin(12*y)*np.cos(9*x),.43,.71)
    return np.clip(base,0,1),rough


def raster_bake(out,v,t,uv,n,tangent,high_n,ao,chart_ids,rect,res=2048):
    # Interpolate actual sampled geometry attributes at pixel centers. Atlas
    # coordinates follow glTF upper-left image convention.
    b=tangent[:,3,None]*np.cross(n,tangent[:,:3]);local=np.column_stack((np.sum(high_n*tangent[:,:3],axis=1),np.sum(high_n*b,axis=1),np.sum(high_n*n,axis=1)));local=normalize(local);base,rough=skin_values(v,max(v[:,1]));attrs=np.column_stack((base,local,ao,rough));p=uv*res;tex=np.zeros((res,res,8),np.float32);owner=np.full((res,res),-1,np.int32);fallback=[];raster_faces=0
    for i,face in enumerate(t):
        q=p[face];x0,y0=np.maximum(np.floor(q.min(axis=0)).astype(int),0);x1,y1=np.minimum(np.ceil(q.max(axis=0)).astype(int),res-1);xx,yy=np.meshgrid(np.arange(x0,x1+1)+.5,np.arange(y0,y1+1)+.5);a=q[1]-q[0];b=q[2]-q[0];d=a[0]*b[1]-a[1]*b[0];u=((xx-q[0,0])*b[1]-(yy-q[0,1])*b[0])/d;w=(a[0]*(yy-q[0,1])-a[1]*(xx-q[0,0]))/d;m=(u>=-1e-10)&(w>=-1e-10)&(u+w<=1+1e-10)
        if not m.any():continue
        raster_faces+=1;iy,ix=np.nonzero(m);iy+=y0;ix+=x0;weights=np.column_stack((1-u[m]-w[m],u[m],w[m]));owner[iy,ix]=chart_ids[i];tex[iy,ix]=weights@attrs[face]
    original=int(np.count_nonzero(owner>=0));filled=0
    # Nearest valid pixel fill within each disjoint padded rectangle only.
    for i,(x,y,w,h) in enumerate(rect):
        tile=tex[y:y+h,x:x+w];own=owner[y:y+h,x:x+w];m=own==i
        if m.any():
            nearest=distance_transform_edt(~m,return_distances=False,return_indices=True);tile[:]=tile[nearest[0],nearest[1]]
        else:
            ids=np.unique(t[chart_ids==i]);need(len(ids)>0,'empty chart');tile[:]=attrs[ids].mean(axis=0);fallback.append(i)
        filled+=w*h
    nmap=tex[:,:,3:6];length=np.linalg.norm(nmap,axis=2);m=length>1e-8;nmap[m]/=length[m,None];nmap[~m]=[0,0,1]
    def save(name,a):
        path=out/name;Image.fromarray(np.uint8(np.clip(a,0,1)*255+.5)).save(path);return {'sha256':sha(path.read_bytes()),'bytes':path.stat().st_size,'resolution':res}
    base=save('basecolor.png',tex[:,:,:3]);normal=save('normal.png',nmap*.5+.5);orm=np.stack((tex[:,:,6],tex[:,:,7],np.zeros((res,res))),axis=-1);orm=save('orm.png',orm);mask=save('coverage.png',np.repeat((owner>=0)[:,:,None],3,axis=2))
    checker=(np.indices((res,res)).sum(axis=0)*0).astype(np.uint8);yy,xx=np.indices((res,res));checker=((xx//32+yy//32)%2)*.5+.25;checker=np.where(owner>=0,checker,.08);save('uv-checker.png',np.repeat(checker[:,:,None],3,axis=2))
    return {'maps':{'basecolor_srgb':base,'normal_linear':normal,'orm_linear':orm,'coverage':mask},'pixel_centers_covered':original,'coverage_fraction':original/(res*res),'padded_pixels':filled,'triangles_with_pixel_centers':raster_faces,'triangles_without_pixel_centers':len(t)-raster_faces,'subpixel_chart_fallback_count':len(fallback),'subpixel_chart_ids':fallback,'normal_map':'explicit tangent basis, transferred high vertex normals; interpolated samples','basecolor':'original procedural sRGB skin tint, no photographs','orm':'R=sampled AO; G=authored roughness; B=0 metallic','texture_bake_status':'DIAGNOSTIC_SAMPLED_ONLY'}
