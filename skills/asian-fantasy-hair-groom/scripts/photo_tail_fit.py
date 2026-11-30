"""Bounded single-view visible ponytail cross-section benchmark; no 3D camera recovery."""
import argparse, json, time
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
from PIL import Image, ImageDraw
import trimesh
import hair_ir as hi
import native_strands as ns
import strand_preview as sp

ROOT=Path(__file__).resolve().parents[1]
N=768; K=40; SIDES=4


def require(ok,msg):
    if not ok:raise ValueError(msg)


def validate(c):
    require(c.get('schema')=='0.8-photo-tail-1' and c.get('source_kind')=='public_photo' and c.get('review_status') in ('DRAFT_TRACE','HUMAN_REVIEWED') and c.get('camera_status')=='ASSUMED_REAR_ORTHOGRAPHIC','unsupported photo annotation contract')
    require(all(isinstance(c.get(k),str) and c[k].strip() for k in ('source_page','source_url','creator','license','license_url','annotation_basis')),'missing provenance')
    require(c.get('annotation_size')==[750,1000] and c.get('crop')==[0,240,640,880],'unsupported fixture framing')
    require(.0002<=c['assumed_m_per_px']<=.002 and .1<=c['assumed_depth_ratio']<=1 and .03<=c['assumed_posterior_m']<=.3,'invalid unobserved geometry prior')
    f=np.asarray(c['fit'],float);h=np.asarray(c['holdout'],float)
    for a in (f,h):
        require(a.ndim==2 and a.shape[1]==3 and 3<=len(a)<=64 and np.isfinite(a).all() and np.all(np.diff(a[:,0])>0) and np.all(a[:,1]<a[:,2]) and np.all(a[:,1:]>=0) and np.all(a[:,1:]<640),'invalid ordered sections')
    require(240<=f[0,0]<h[0,0]<h[-1,0]<f[-1,0]<880 and not set(f[:,0])&set(h[:,0]) and f[-1,0]-f[0,0]>=100,'fit/holdout rows must be disjoint and in crop')
    return f,h


def profile(c,candidate):
    f,_=validate(c);y=f[:,0];center=f[:,1:].mean(1);half=(f[:,2]-f[:,1])/2
    if not candidate:
        # Generic taper shares observed tie/tip only; no internal fitted rows.
        u=np.array([0,.2,.5,.8,1]);y=y[0]+u*(y[-1]-y[0]);center=np.linspace(center[0],center[-1],len(u));half=np.array([half[0],45.,42.,23.,half[-1]])
    return PchipInterpolator(y,center),PchipInterpolator(y,half)


def geometry(c,candidate,n=N,k=K):
    f,_=validate(c);require(type(n)==int and 32<=n<=1024 and type(k)==int and 12<=k<=96,'invalid budget')
    center,width=profile(c,candidate);scale=c['assumed_m_per_px'];base=f[0,0];end=f[-1,0];u=np.linspace(0,1,k);i=np.arange(n);gold=np.pi*(3-np.sqrt(5));theta=i*gold;rr=np.sqrt((i+.5)/n)
    # Identical deterministic disk slots and modest twist for both candidates.
    tip_u=1-.018*(.5+.5*np.sin(theta*1.37));Y=base+(end-base)*tip_u[:,None]*u;phase=theta[:,None]+.28*np.sin(np.pi*u)[None,:];X=center(Y)+width(Y)*rr[:,None]*np.cos(phase);depth=c['assumed_posterior_m']+scale*width(Y)*c['assumed_depth_ratio']*rr[:,None]*np.sin(phase)
    p=np.stack([(265-X)*scale,depth,(264-Y)*scale],axis=-1);r=np.broadcast_to(np.linspace(.00072,.00015,k),p.shape[:2]).copy();require(np.isfinite(p).all() and np.all(np.linalg.norm(np.diff(p,axis=1),axis=2)>1e-8),'invalid strand geometry')
    return p,r


def trace_mask(c):
    f,h=validate(c);q=np.vstack([f,h]);q=q[np.argsort(q[:,0])];im=Image.new('L',(640,640));points=[(float(x),float(y-240)) for y,x,_ in q]+[(float(x),float(y-240)) for y,_,x in q[::-1]];ImageDraw.Draw(im).polygon(points,fill=255);return im


def evaluate(mask,c):
    _,h=validate(c);target=np.asarray(trace_mask(c))>0;pred=np.asarray(mask)>0;require(pred.shape==target.shape,'mask size mismatch');inter=np.count_nonzero(target&pred);union=np.count_nonzero(target|pred);rows=[]
    for y,l,r in h:
        idx=int(y-240);xs=np.flatnonzero(pred[idx]);require(len(xs)>0,'missing holdout cross section');edge=[float(xs[0]),float(xs[-1])];rows.append({'y':float(y),'target':[float(l),float(r)],'rendered_edges':edge,'edge_mae_px':float((abs(edge[0]-l)+abs(edge[1]-r))/2)})
    return {'mask_iou':float(inter/union),'holdout_mean_edge_error_px':float(np.mean([q['edge_mae_px'] for q in rows])),'holdout_max_edge_error_px':float(max(q['edge_mae_px'] for q in rows)),'holdout':rows,'rendered_mask_pixels':int(pred.sum()),'trace_mask_pixels':int(target.sum())}


def export(c,name,out):
    out.mkdir();p,r=geometry(c,name=='fitted');v,f=ns.tube_mesh(p,r,SIDES);g=v[:,[0,2,1]].copy();g[:,2]*=-1;m=trimesh.Trimesh(g,f,process=False);m.visual.vertex_colors=np.tile([75,50,38,255],(len(v),1)).astype(np.uint8);glb=out/'tail.glb';glb.write_bytes(m.export(file_type='glb',include_normals=True));m2=trimesh.load(glb,force='mesh',process=False);err=float(np.max(np.abs(m2.vertices-g)));require(np.array_equal(m2.faces,f) and err<1e-6,'GLB exact reimport mismatch');np.savez_compressed(out/'curves.npz',points_m=p,radius_m=r);scale=c['assumed_m_per_px'];origin=np.array([(265-320)*scale,c['assumed_posterior_m'],(264-560)*scale]);im,mask=sp.render(sp.exact_mesh(glb),None,origin,640*scale,180,0,size=640,proxy=False);im.save(out/'rear.png');mask.save(out/'rear-mask.png');ob,_=sp.render(sp.exact_mesh(glb),None,origin,640*scale,140,10,size=640,proxy=False);ob.save(out/'inferred-oblique.png');return {'curves':len(p),'points':p.shape[0]*p.shape[1],'triangles':len(f),'vertices':len(v),'reimport_max_error_m':err,'glb_sha256':hi.digest(glb),**evaluate(mask,c)}


def run(annotation,out,photo=None):
    start=time.perf_counter();c=hi.load(annotation);validate(c);out=Path(out);out.mkdir(parents=True,exist_ok=False);hi.dump(out/'annotation.json',c);trace_mask(c).save(out/'trace-mask.png');source={'status':'VISUALLY_INSPECTED_WEB_TRACE_ONLY','sha256':None,'license':c['license'],'source_page':c['source_page']}
    if photo is not None:
        with Image.open(photo) as im:
            require(list(im.size)==c['original_size'],'photo dimensions changed');im=im.convert('RGB').resize(tuple(c['annotation_size']),Image.Resampling.LANCZOS);im.crop(tuple(c['crop'])).save(out/'photo-crop.png')
        source.update(status='PHOTO_BYTES_VERIFIED_DIMENSIONS_AND_HASH_RECORDED',sha256=hi.digest(photo))
    b=export(c,'control',out/'control');f=export(c,'fitted',out/'fitted');decision='ACCEPT_SCOPED_TRACE_FIT' if f['mask_iou']>=b['mask_iou']+.05 and f['holdout_mean_edge_error_px']<=.7*b['holdout_mean_edge_error_px'] else 'ROLLBACK';require(b['triangles']==f['triangles'] and b['curves']==f['curves'],'unequal budget');sheet=Image.new('RGB',(4*320+36,388),(15,23,35));d=ImageDraw.Draw(sheet);d.text((10,9),'Single-view photo-tail benchmark | draft trace / assumed depth',fill='white');d.text((10,27),'No calibrated scale, hidden-view reconstruction or full hairstyle approval',fill=(177,193,215));ims=[('photo crop' if photo else 'draft trace (photo not mounted)',out/('photo-crop.png' if photo else 'trace-mask.png')),('trace mask',out/'trace-mask.png'),('generic control',out/'control/rear.png'),('fitted candidate',out/'fitted/rear.png')]
    for i,(label,path) in enumerate(ims):
        x=8+i*328;sheet.paste(Image.open(path).convert('RGB').resize((320,320),Image.Resampling.LANCZOS),(x,48));d.text((x,372),label,fill='white')
    sheet.save(out/'comparison.webp',quality=92);report={'scope':'rear-view visible tail only, manually traced approximate target; held-out rows from same photo are not independent views','annotation_sha256':hi.digest(annotation),'source':source,'camera':'ASSUMED_REAR_ORTHOGRAPHIC','geometry_prior':'elliptical depth and meter scale inferred, no recovered 3D','control':b,'fitted':f,'decision':decision,'visual_gate':'REVIEW_REQUIRED','human_annotation_review':'NOT_TESTED','multiview_calibration':'NOT_TESTED','hairir_scalp_binding':'NOT_TESTED','native':'NOT_TESTED','independent_agent':'NOT_TESTED','elapsed_seconds':round(time.perf_counter()-start,3)};hi.dump(out/'report.json',report);return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('annotation');p.add_argument('out');p.add_argument('--photo');a=p.parse_args();print(json.dumps(run(a.annotation,a.out,a.photo),indent=2))
