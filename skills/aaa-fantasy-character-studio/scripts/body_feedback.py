"""Evaluate immutable anatomical candidates against approved fixed-camera masks.
No segmentation, camera fitting, inferred depth, or image-to-mesh claim.
Synthetic authored masks are diagnostic only; do not certify reference likeness.
"""
import argparse, json, math
from pathlib import Path
from hair_ready import load, dump, sha, need
from anatomical_body import settings, surface_metrics
from render_clay import read_native, render
from verify_export import compare

CAMERA={'center_m':[0,.93,0],'pixels_per_meter':230,'resolution':512}
DIRECTIONS={'front':(0,0,1),'side':(1,0,0),'back':(0,0,-1),'three_quarter':(1,.12,1)}

def mask_metrics(a,b):
    import numpy as np
    from scipy.ndimage import binary_erosion,distance_transform_edt
    need(a.shape==b.shape and a.ndim==2 and a.dtype==bool and b.dtype==bool and a.any() and b.any(),'nonempty boolean masks of equal shape required')
    ae=a&~binary_erosion(a);be=b&~binary_erosion(b);need(ae.any() and be.any(),'empty contour')
    iou=float((a&b).sum()/(a|b).sum());ab=distance_transform_edt(~be)[ae];ba=distance_transform_edt(~ae)[be]
    return {'iou':iou,'symmetric_contour_error_px':float((ab.mean()+ba.mean())/2),'normalized_contour_error':float((ab.mean()+ba.mean())/(2*math.hypot(*a.shape))),'target_pixels':int(b.sum()),'render_pixels':int(a.sum())}

def targets(path):
    import numpy as np
    m=load(path);need(set(m)=={'schema_version','approved','basis','camera','views','allowed_parameter_delta','min_mean_iou_gain','max_per_view_iou_drop','max_contour_increase_px'},'invalid feedback contract fields')
    need(m['schema_version']=='1.0.0' and m['approved'] is True and isinstance(m['basis'],str) and m['basis'].strip(),'approved reference and basis required')
    need(m['camera']==CAMERA,'camera must match locked native view contract; no auto calibration')
    from anatomical_body import PARAMS
    d=m['allowed_parameter_delta'];need(isinstance(d,dict) and d and set(d)<=set(PARAMS) and all(type(x) in (int,float) and math.isfinite(x) and 0<x<=.35 for x in d.values()),'invalid allowed parameter delta')
    for k,lo,hi in [('min_mean_iou_gain',0,.2),('max_per_view_iou_drop',0,.05),('max_contour_increase_px',0,2)]:need(type(m[k]) in (int,float) and math.isfinite(m[k]) and lo<=m[k]<=hi,'invalid acceptance threshold')
    vs=m['views'];need(isinstance(vs,list) and 2<=len(vs)<=4,'two to four reviewed distinct views required');names=set();out=[]
    for v in vs:
        need(set(v)=={'view','mask','sha256','roi_xyxy','evidence','basis'},'invalid view fields');n=v['view'];need(n in DIRECTIONS and n not in names,'unknown/duplicate view');names.add(n)
        need(v['evidence'] in ('authored_target','reviewed_observed') and isinstance(v['basis'],str) and v['basis'].strip(),'mask evidence provenance required')
        r=v['roi_xyxy'];need(isinstance(r,list) and len(r)==4 and all(type(x) is int for x in r) and 0<=r[0]<r[2]<=512 and 0<=r[1]<r[3]<=512 and r[2]-r[0]>=16 and r[3]-r[1]>=16,'invalid ROI')
        q=(path.parent/v['mask']).resolve();need(not Path(v['mask']).is_absolute() and q.is_relative_to(path.parent.resolve()) and q.stat().st_size<=300000,'mask outside root or byte limit');raw=q.read_bytes();need(sha(raw)==v['sha256'],'mask hash mismatch')
        mask=np.load(q,allow_pickle=False);need(mask.shape==(512,512) and mask.dtype in (np.uint8,np.bool_) and np.isin(mask,[0,1]).all(),'expected 512x512 binary uint8/bool NPY mask')
        x0,y0,x1,y1=r;crop=mask[y0:y1,x0:x1].astype(bool);need(crop.any() and not crop.all(),'ROI mask empty or full');out.append((v,crop))
    return m,out

def evaluate_candidate(root,manifest,views):
    import numpy as np
    spec=load(root/'spec.json');settings(spec);qa=load(root/'qa.json');glb=root/'body.glb';need(sha(glb.read_bytes())==qa['body_sha256'],'candidate GLB hash mismatch')
    surface=compare(root/'body.meshir.json',root/'scalp-selection.json',root/'scalp',glb);parts=read_native(glb);need(len(parts)==1,'continuous skin part required');metric=surface_metrics(*parts[0]);need(metric['status']=='PASS' and metric['euler_characteristic']==2,'exact candidate topology failed')
    scores={}
    for v,target in views:
        img,_=render(parts,DIRECTIONS[v['view']],tuple(CAMERA['center_m']),CAMERA['pixels_per_meter'],CAMERA['resolution']);rgb=np.frombuffer(img,dtype=np.uint8).reshape(512,512,3);mask=np.any(rgb!=[238,240,242],axis=2);x0,y0,x1,y1=v['roi_xyxy'];scores[v['view']]=mask_metrics(mask[y0:y1,x0:x1],target)
    return {'candidate':root.name,'glb_sha256':qa['body_sha256'],'scalp_sha256':surface['scalp_sha256'],'scalp_revision':spec['scalp_revision'],'spec':spec,'scores':scores,'mean_iou':sum(s['iou'] for s in scores.values())/len(scores),'topology':'PASS','scalp':'PASS'}

def choose(base,trials,m):
    selected=base;records=[]
    for trial in trials:
        reasons=[];b=base['spec'];s=trial['spec']
        if b['character_id']!=s['character_id'] or b['step_m']!=s['step_m']:reasons.append('candidate changes identity or grid')
        for k,x in b['parameters'].items():
            if abs(s['parameters'][k]-x)>m['allowed_parameter_delta'].get(k,0)+1e-10:reasons.append('unapproved delta: '+k)
        if trial['scalp_sha256']!=base['scalp_sha256'] and trial['scalp_revision']<=base['scalp_revision']:reasons.append('scalp revision not incremented')
        if trial['mean_iou']-base['mean_iou']<m['min_mean_iou_gain']:reasons.append('insufficient mean IoU gain')
        for name,score in trial['scores'].items():
            prior=base['scores'][name]
            if prior['iou']-score['iou']>m['max_per_view_iou_drop']:reasons.append('IoU regression: '+name)
            if score['symmetric_contour_error_px']-prior['symmetric_contour_error_px']>m['max_contour_increase_px']:reasons.append('contour regression: '+name)
        if not reasons and trial['mean_iou']>selected['mean_iou']:selected=trial
        records.append({**trial,'eligible':not reasons,'reasons':reasons})
    return {'baseline':base,'trials':records,'selected':selected['candidate'],'selected_glb_sha256':selected['glb_sha256'],'decision':'ACCEPT_TRIAL' if selected is not base else 'ROLLBACK_BASELINE','scope':'Fixed-camera ROI mask score only; no independent anatomical acceptance. All other regions and face relief require visual review.'}

def run(manifest,baseline,candidates,out):
    need(1<=len(candidates)<=4,'one to four bounded candidates');need(not out.exists(),'new report path required');need(len({x.resolve() for x in [baseline,*candidates]})==len(candidates)+1,'candidate directories must be distinct')
    need(len({x.name for x in [baseline,*candidates]})==len(candidates)+1,'candidate directory names must be unique')
    m,v=targets(manifest);base=evaluate_candidate(baseline,m,v);trials=[];failed=[]
    for c in candidates:
        try:trials.append(evaluate_candidate(c,m,v))
        except (OSError,ValueError,RuntimeError,KeyError,TypeError,IndexError) as e:failed.append({'candidate':c.name,'eligible':False,'reasons':['invalid exact candidate: '+str(e)]})
    r=choose(base,trials,m);r['failed_candidates']=failed;r['manifest_sha256']=sha(manifest.read_bytes());r['reference_class']='SYNTHETIC_AUTHORED_TARGET' if any(x[0]['evidence']=='authored_target' for x in v) else 'REVIEWED_OBSERVED_MASKS';out.write_bytes(dump(r));return r

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('manifest',type=Path);p.add_argument('baseline',type=Path);p.add_argument('out',type=Path);p.add_argument('candidates',type=Path,nargs='+');a=p.parse_args()
    try:print(json.dumps(run(a.manifest,a.baseline,a.candidates,a.out),indent=2))
    except (ImportError,OSError,ValueError,RuntimeError,KeyError,TypeError) as e:print('BLOCKED:',e);raise SystemExit(1)
