"""Bounded multi-view landmark fitting of an isolated head ROI, not a likeness or production gate.
Uses reviewed orthographic pixel observations and immutable vertex correspondences.
The synthetic fixture authors targets from a design delta; it is not observed anatomy.
"""
import argparse, copy, hashlib, json, math, time
from pathlib import Path
import numpy as np
from scipy.spatial.distance import cdist
from face_roi import metrics, CAMERA, VIEWS
from native_mesh import compile_ir
from render_clay import read_native, render, png

MAX_MOVE=.012
SUPPORT=.038
MIN_GAIN=.50
MAX_FIT_PX=3.
MAX_HOLDOUT_PX=3.

def need(ok,msg):
    if not ok: raise ValueError(msg)

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def dump(path,obj):path.write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')

def camera(c):
    need(set(c)=={'direction','center_m','pixels_per_meter','resolution'},'camera fields')
    d=np.asarray(c['direction'],float);ctr=np.asarray(c['center_m'],float);scale=c['pixels_per_meter'];size=c['resolution']
    need(d.shape==ctr.shape==(3,) and np.isfinite(d).all() and np.isfinite(ctr).all() and np.linalg.norm(d)>1e-9,'invalid camera vector')
    need(type(size) is int and 128<=size<=4096 and type(scale) in (int,float) and math.isfinite(scale) and 100<=scale<=20000,'invalid camera scale')
    d=d/np.linalg.norm(d);r=np.cross([0,1,0],d);need(np.linalg.norm(r)>1e-6,'camera parallel to up');r/=np.linalg.norm(r);u=np.cross(d,r)
    A=scale*np.stack([r,-u]);return A,np.full(2,size/2)-A@ctr

def project(p,c):
    A,b=camera(c);return np.asarray(p)@A.T+b

def triangulate(obs,cams):
    fit=[o for o in obs if o['role']=='fit'];hold=[o for o in obs if o['role']=='holdout']
    need(len(fit)>=2 and hold,'two fit and one held-out view required')
    mats=[];rhs=[]
    for o in fit:
        A,b=camera(cams[o['view']]);mats.append(A);rhs.append(np.asarray(o['px'])-b)
    A=np.concatenate(mats);b=np.concatenate(rhs);p,_,rank,s=np.linalg.lstsq(A,b,rcond=None)
    need(rank==3 and s[-1]>0 and s[0]/s[-1]<=20,'ill-conditioned fit cameras')
    fit_err=max(float(np.linalg.norm(project(p,cams[o['view']])-o['px'])) for o in fit)
    hold_err=max(float(np.linalg.norm(project(p,cams[o['view']])-o['px'])) for o in hold)
    need(fit_err<=MAX_FIT_PX and hold_err<=MAX_HOLDOUT_PX,'inconsistent multi-view target')
    return p,fit_err,hold_err

def smooth(x):
    x=np.clip(x,0,1);return x*x*(3-2*x)

def mask(p):
    # ROI coordinates only for the exact synthetic design-space head. Lock scalp,
    # posterior, neck and orbital apertures; do not apply to arbitrary heads.
    w=smooth((p[:,1]-1.585)/.025)*smooth((1.755-p[:,1])/.025)*smooth((p[:,2]-.025)/.035)
    for s in (-1,1):
        d=np.linalg.norm(p-np.array([s*.040,1.701,.085]),axis=1)
        w*=smooth((d-.016)/.015)
    return w

def kernel(d):
    r=np.clip(d/SUPPORT,0,1);return (1-r)**4*(4*r+1)

def solve_warp(v,ids,target,amplitude=1.):
    centers=v[ids];w=mask(centers);need(np.min(w)>.15,'control in protected/transition area')
    K=kernel(cdist(centers,centers));need(np.linalg.cond(K)<1e5,'ill-conditioned landmark controls')
    coeff=np.linalg.solve(K,(target-centers)*amplitude/w[:,None]);delta=(kernel(cdist(v,centers))@coeff)*mask(v)[:,None]
    return (v+delta).astype(np.float32)

def sliver_repair(v,t,new):
    # Repair only affected near-collinear triangles. Smoothly blend a rigid
    # binary-grid translation over a local patch so short adjacent edges do
    # not acquire a discontinuity. Keep all original quality thresholds.
    f=v[t].astype(float);n=np.cross(f[:,1]-f[:,0],f[:,2]-f[:,0]);a=np.linalg.norm(n,axis=1)
    corrected=new.copy();locked=mask(v)==0;patches=[];unrepairable=[]
    for _ in range(3):
        g=corrected[t].astype(float);m=np.cross(g[:,1]-g[:,0],g[:,2]-g[:,0]);b=np.linalg.norm(m,axis=1)
        ratio=b/a;dot=(n*m).sum(axis=1)/np.maximum(a*b,1e-30)
        bad=np.flatnonzero((ratio<.35)|(ratio>2.5)|(dot<.2))
        if not len(bad):break
        if len(bad)>32 or np.any(a[bad]>=1e-9):unrepairable=bad.tolist();break
        for face in bad:
            ix=t[face];center=v[ix].astype(float).mean(axis=0);distance=np.linalg.norm(v-center,axis=1)
            inner=float(distance[ix].max()+.0001);outer=inner+.002
            w=1-smooth((distance-inner)/(outer-inner));d=(corrected[ix].astype(float)-v[ix]).mean(axis=0)
            if locked[distance<=inner].any():d[:]=0
            d=np.rint(d*2**20)/2**20
            delta=corrected.astype(float)-v;delta=delta*(1-w[:,None])+d*w[:,None];delta[locked]=0
            corrected=(v.astype(float)+delta).astype(np.float32);patches.append(int(face))
    shift=np.linalg.norm(corrected-new,axis=1);return corrected,{'patch_faces':patches,'unrepairable_faces':unrepairable,'adjusted_vertices':int(np.count_nonzero(shift)),'max_adjustment_mm':float(shift.max()*1000),'pass':bool(not unrepairable and shift.max()<=.0005)}

def shape_gate(v,t,new):
    t=np.asarray(t,dtype=int);p=v[t].astype(float);q=new[t].astype(float)
    n=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]);m=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]);a=np.linalg.norm(n,axis=1);b=np.linalg.norm(m,axis=1)
    ratio=b/a;dot=(n*m).sum(axis=1)/np.maximum(a*b,1e-30)
    er=np.concatenate([np.linalg.norm(q[:,i]-q[:,j],axis=1)/np.linalg.norm(p[:,i]-p[:,j],axis=1) for i,j in [(0,1),(1,2),(2,0)]])
    delta=np.linalg.norm(new-v,axis=1);locked=mask(v)==0
    stats={'max_displacement_mm':float(delta.max()*1000),'locked_vertices':int(locked.sum()),'locked_exact':bool(np.array_equal(new[locked],v[locked])),'area_ratio_min':float(ratio.min()),'area_ratio_max':float(ratio.max()),'normal_dot_min':float(dot.min()),'edge_ratio_min':float(er.min()),'edge_ratio_max':float(er.max())}
    stats['pass']=bool(delta.max()<=MAX_MOVE and stats['locked_exact'] and ratio.min()>=.35 and ratio.max()<=2.5 and dot.min()>=.2 and er.min()>=.5 and er.max()<=1.8)
    return stats

def load_source(src):
    need(src.stat().st_size<=32*1024*1024,'source exceeds ROI byte budget')
    ir=json.loads(src.read_text());need(ir.get('version')==1 and ir.get('axes')=='Y_UP_Z_FORWARD_METERS' and ir.get('joints')==[],'unsupported source axes/rig')
    need([p['id'] for p in ir['parts']]==['head_roi','eye_R','eye_L'],'only isolated head ROI allowed')
    need(all(not m.get('textures') for m in ir['materials']),'external textures not supported by diagnostic')
    for p in ir['parts']:
        need(set(p)=={'id','kind','material','positions','faces','uv'} and p['kind']=='mesh','unexpected ROI part fields')
        need(len(p['positions'])<=100000 and len(p['faces'])<=200000,'ROI geometry budget')
        v=np.asarray(p['positions'],np.float32);t=np.asarray(p['faces']);need(v.ndim==2 and v.shape[1]==3 and len(v)>0 and np.isfinite(v).all(),'invalid positions')
        need(np.all(v>=[-.13,1.48,-.13]) and np.all(v<=[.13,1.86,.15]),'outside diagnostic design envelope')
        need(metrics(v,t)['status']=='PASS','baseline topology invalid')
    return ir

def fixture(src,glb,out):
    need(not out.exists(),'manifest output must be new');ir=load_source(src);v=np.asarray(ir['parts'][0]['positions'],np.float32);cams={k:{'direction':list(d),**CAMERA} for k,d in VIEWS.items()}
    # Original authored design adjustments, not independent human measurements.
    specs=[('bridge',0,1.687,(0,0,-.003)),('tip',0,1.668,(0,.002,-.006)),('subnasale',0,1.657,(0,.001,-.004)),('upperlip',0,1.645,(0,0,-.0015)),('lowerlip',0,1.635,(0,0,-.001)),('chin',0,1.616,(0,-.003,.0015))]
    for s in (-1,1):
        specs += [(f'cheek_{s}',s*.067,1.678,(-s*.004,0,-.003)),(f'jaw_{s}',s*.045,1.63,(-s*.003,-.001,0)),(f'mouth_{s}',s*.025,1.64,(-s*.001,0,-.001)),(f'alar_{s}',s*.016,1.665,(-s*.0015,.001,-.003)),(f'brow_{s}',s*.065,1.727,(-s*.001,-.001,-.004))]
    landmarks=[]
    for name,x,y,d in specs:
        near=np.flatnonzero(np.linalg.norm(v[:,:2]-[x,y],axis=1)<.0025);need(len(near)>0,'no surface landmark');i=int(near[v[near,2].argmax()]);p=v[i].astype(float)+d
        landmarks.append({'id':name,'vertex':i,'source_m':v[i].tolist(),'observations':[{'view':k,'role':'holdout' if k=='three_quarter' else 'fit','px':project(p,cams[k]).round(6).tolist()} for k in ('front','side','three_quarter')]})
    m={'schema_version':'1.0.0','evidence_class':'SYNTHETIC_DESIGN','basis':'Author-selected design-space vertex anchors and desired deltas projected to locked cameras; hidden points may be projected; holdout is consistency only. No real-reference or independent review.','source_sha256':sha(src),'baseline_glb_sha256':sha(glb),'cameras':cams,'landmarks':landmarks}
    dump(out,m);return m

def check_reference_images(m,reference_dir):
    # Explicitly supplied calibrated observations only; no network, automatic
    # pose inference, or assertion that a review record is independently true.
    from PIL import Image
    need(reference_dir is not None and reference_dir.is_dir(),'reference directory required')
    records=m['reference_views'];need(set(records)==set(VIEWS),'reference view records required')
    for k,r in records.items():
        need(set(r)=={'filename','sha256','provenance','rights','calibration_review'},'reference record fields')
        name=r['filename'];need(isinstance(name,str) and Path(name).name==name and Path(name).suffix.lower() in ('.png','.jpg','.jpeg'),'unsafe reference filename')
        path=reference_dir/name;need(path.is_file() and not path.is_symlink() and path.stat().st_size<=32*1024*1024,'missing or oversized reference')
        need(all(isinstance(r[key],str) and len(r[key].strip())>=8 for key in ('provenance','rights','calibration_review')),'reference review and rights required')
        need(sha(path)==r['sha256'],'reference hash mismatch')
        with Image.open(path) as im:
            size=m['cameras'][k]['resolution'];need(im.size==(size,size) and im.format in ('PNG','JPEG'),'reference image/camera mismatch');im.verify()

def validate(m,v,src,glb,reference_dir=None):
    reviewed=m.get('evidence_class')=='REVIEWED_ORTHOGRAPHIC'
    fields={'schema_version','evidence_class','basis','source_sha256','baseline_glb_sha256','cameras','landmarks'}
    if reviewed:fields.add('reference_views')
    need(set(m)==fields,'manifest fields')
    need(m['schema_version']=='1.0.0' and m['evidence_class'] in ('SYNTHETIC_DESIGN','REVIEWED_ORTHOGRAPHIC'),'invalid evidence class')
    need(isinstance(m['basis'],str) and len(m['basis'])>=30,'provenance required')
    need(sha(src)==m['source_sha256'] and sha(glb)==m['baseline_glb_sha256'],'stale source or GLB')
    cams=m['cameras'];need(set(cams)==set(VIEWS),'locked camera set')
    for k,c in cams.items():
        camera(c);need(c=={'direction':list(VIEWS[k]),**CAMERA},'camera changed')
    if reviewed:check_reference_images(m,reference_dir)
    need(4<=len(m['landmarks'])<=32,'landmark count');names=set();ids=[];targets=[];reproj=[]
    for l in m['landmarks']:
        need(set(l)=={'id','vertex','source_m','observations'} and isinstance(l['id'],str) and l['id'] not in names,'duplicate or invalid landmark');names.add(l['id']);i=l['vertex']
        need(type(i) is int and 0<=i<len(v) and i not in ids and np.array_equal(v[i],np.asarray(l['source_m'],np.float32)),'stale vertex binding');ids.append(i)
        seen=set()
        for o in l['observations']:
            need(set(o)==({'view','role','px','visibility'} if reviewed else {'view','role','px'}) and o['view'] in cams and o['view'] not in seen and o['role'] in ('fit','holdout'),'invalid/duplicate observation');need(not reviewed or o['visibility']=='observed','unobserved reference landmark');seen.add(o['view']);p=np.asarray(o['px'],float);size=cams[o['view']]['resolution'];need(p.shape==(2,) and np.isfinite(p).all() and np.all((p>=0)&(p<size)),'observation outside image')
        p,a,b=triangulate(l['observations'],cams);targets.append(p);reproj.append({'id':l['id'],'fit_px':a,'holdout_px':b})
    return np.array(ids),np.asarray(targets),reproj

def score(v,ids,m):
    errors={'fit':[],'holdout':[]}
    for i,l in zip(ids,m['landmarks']):
        for o in l['observations']:errors[o['role']].append(float(np.linalg.norm(project(v[i],m['cameras'][o['view']])-o['px'])))
    return {k:{'rms_px':float(np.sqrt(np.mean(np.square(a)))),'max_px':max(a)} for k,a in errors.items()}

def execute(src,glb,manifest,out,reference_dir=None):
    start=time.perf_counter();need(not out.exists(),'output must be new');need(manifest.stat().st_size<=256*1024,'manifest byte budget');ir=load_source(src);m=json.loads(manifest.read_text());p=ir['parts'][0];v=np.array(p['positions'],np.float32);t=np.array(p['faces'],np.int64)
    baseline=read_native(glb);need(len(baseline)==3,'baseline part count')
    for part,(pos,faces) in zip(ir['parts'],baseline):need(np.array_equal(np.asarray(part['positions'],np.float32),np.asarray(pos,np.float32)) and np.array_equal(part['faces'],faces),'source/GLB geometry mismatch')
    ids,target,reproj=validate(m,v,src,glb,reference_dir);out.mkdir(parents=True);base_score=score(v,ids,m);trials=[];chosen=None
    for name,amp,repair in [('adverse',3.,False),('raw_full',1.,False),('full',1.,True),('reduced',.75,True),('half',.5,True)]:
        new=solve_warp(v,ids,target,amp);fix=None
        if repair:new,fix=sliver_repair(v,t,new)
        gate=shape_gate(v,t,new);q=metrics(new,t);s=score(new,ids,m);gain=1-s['fit']['rms_px']/max(base_score['fit']['rms_px'],1e-12)
        eligible=bool((fix is None or fix['pass']) and gate['pass'] and q['status']=='PASS' and gain>=MIN_GAIN and s['fit']['max_px']<=MAX_FIT_PX and s['holdout']['max_px']<=MAX_HOLDOUT_PX)
        trial={'name':name,'amplitude':amp,'shape':gate,'sliver_repair':fix,'topology':q,'score':s,'fit_gain':gain,'eligible':eligible};trials.append(trial)
        d=out/name;d.mkdir();candidate=copy.deepcopy(ir);candidate['parts'][0]['positions']=new.tolist();candidate['purpose']='Isolated landmark diagnostic; not accepted anatomy or master';(d/'head.meshir.json').write_text(json.dumps(candidate,separators=(',',':'))+'\n')
        if (fix is None or fix['pass']) and gate['pass'] and q['status']=='PASS':
            raw,_=compile_ir(candidate,d);g=d/'head.glb';g.write_bytes(raw);exact=read_native(g);need(len(exact)==3,'candidate part count');need(np.array_equal(exact[0][1],baseline[0][1]) and np.array_equal(np.array(exact[0][0],np.float32),new),'exact GLB geometry mismatch');need(all(np.array_equal(a[0],b[0]) and np.array_equal(a[1],b[1]) for a,b in zip(exact[1:],baseline[1:])),'eye geometry changed');need(all(metrics(np.array(a,np.float32),np.array(b,np.int64))['status']=='PASS' for a,b in exact),'exact topology failed');trial['glb_sha256']=sha(g);trial['exact_eye_geometry_unchanged']=True
            if eligible and (chosen is None or s['fit']['rms_px']<chosen['score']['fit']['rms_px']):chosen=trial
        dump(d/'qa.json',trial)
    selection=chosen['name'] if chosen else None
    for name,parts in [('baseline',baseline)]+([(selection,read_native(out/selection/'head.glb'))] if selection else []):
        d=out/name;d.mkdir(exist_ok=True)
        for k,view in VIEWS.items():
            rgb,_=render(parts,view,CAMERA['center_m'],CAMERA['pixels_per_meter'],CAMERA['resolution']);png(d/(k+'.png'),CAMERA['resolution'],CAMERA['resolution'],rgb)
    from PIL import Image,ImageDraw
    names=['baseline']+([selection] if selection else []);size=CAMERA['resolution'];sheet=Image.new('RGB',(4*size,54+len(names)*(size+30)),(25,32,43));draw=ImageDraw.Draw(sheet);draw.text((10,8),'Exact baseline vs bounded landmark trial | '+m['evidence_class'],fill='white');draw.text((10,28),'Locked views, unchanged eye geometry and protected vertices | not accepted anatomy',fill='white')
    for j,name in enumerate(names):
        for i,k in enumerate(VIEWS):
            y=54+j*(size+30);sheet.paste(Image.open(out/name/(k+'.png')),(i*size,y));draw.text((i*size+8,y+size+7),name+' / '+k,fill='white')
    sheet.save(out/'comparison.jpg',quality=92)
    report={'status':'DIAGNOSTIC_PASS' if selection else 'RETAIN_BASELINE','evidence_class':m['evidence_class'],'selected':selection,'source_sha256':sha(src),'baseline_glb_sha256':sha(glb),'manifest_sha256':sha(manifest),'camera':CAMERA,'baseline_score':base_score,'triangulation':reproj,'trials':trials,'seconds':round(time.perf_counter()-start,3),'compiler_sha256':sha(Path(compile_ir.__code__.co_filename)),'renderer_sha256':sha(Path(render.__code__.co_filename)),'production_visual':'REVIEW_REQUIRED','reference_fidelity':'NOT_TESTED' if m['evidence_class']=='SYNTHETIC_DESIGN' else 'REVIEW_REQUIRED','independent_agent':'NOT_TESTED','limitations':[('Synthetic targets and consistency holdout; no observed real reference.' if m['evidence_class']=='SYNTHETIC_DESIGN' else 'User-supplied orthographic review records are checked structurally, not independently authenticated; point reprojection is not surface likeness.'),'Protected region mask is specific to this ROI; no general head/scalp approval.','Topology and local distortion are not a self-intersection or eye/skin clearance proof.','UVs diagnostic; no full body, rig, hair or target-device test.']};dump(out/'report.json',report);return report

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
    for cmd in ('fixture','fit'):
        q=sub.add_parser(cmd);q.add_argument('source',type=Path);q.add_argument('baseline',type=Path);q.add_argument('manifest',type=Path)
        if cmd=='fit':q.add_argument('out',type=Path);q.add_argument('--reference-dir',type=Path)
    a=p.parse_args();r=fixture(a.source,a.baseline,a.manifest) if a.cmd=='fixture' else execute(a.source,a.baseline,a.manifest,a.out,a.reference_dir);print(json.dumps(r,indent=2))
if __name__=='__main__':main()
