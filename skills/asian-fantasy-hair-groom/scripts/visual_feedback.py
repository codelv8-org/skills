"""Bounded render-and-compare coordinate search. Reviewed calibrated orthographic masks only.
No differentiable rendering, automatic semantic segmentation, hidden-depth recovery or native DCC claim.
"""
import argparse, copy, math, shutil, time
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
import hair_ir as hi
import native_strands as ns
import strand_preview as sp
from vision_reference import compare_masks


def require(ok,msg):
    if not ok:raise ValueError(msg)


def deform(ir,original,region,axis,delta,limit,length_limit):
    """Smooth root fade, fixed tie roots/endpoints; never relocate roots or add guides."""
    out=copy.deepcopy(ir); base={g['id']:g for g in original['guides']};anchors=[np.array(a['position_m']) for a in ir['anchors']]; changed=0
    require(axis in (0,1,2) and np.isfinite(delta) and 0<limit<=.06 and 0<length_limit<=.35,'invalid bounded edit')
    for g in out['guides']:
        if g['region']!=region:continue
        p=np.array(g['points_m']);p0=np.array(base[g['id']]['points_m']);arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))];u=arc/arc[-1];fade=u*u*(3-2*u)
        pinned_end=any(np.linalg.norm(p[-1]-a)<=.0005 for a in anchors)
        if pinned_end:fade*=1-u*u*(3-2*u)
        q=p.copy();q[:,axis]+=delta*fade;q[0]=p[0]
        if pinned_end:q[-1]=p[-1]
        require(np.linalg.norm(q-p0,axis=1).max()<=limit+1e-12,'displacement exceeds baseline bound')
        seg=np.linalg.norm(np.diff(q,axis=0),axis=1);length0=np.linalg.norm(np.diff(p0,axis=0),axis=1).sum();require(seg.min()>1e-8 and abs(seg.sum()/length0-1)<=length_limit,'guide length constraint')
        # Conservative reversal check; not a scalp/body collision test.
        require(np.min(np.sum(ns.unit(np.diff(q,axis=0))*ns.unit(np.diff(p0,axis=0)),axis=1))>0,'local direction reversal')
        g['points_m']=q.tolist();g['evidence']={'status':'inferred','basis':'bounded render feedback candidate; not observed 3D recovery','view_ids':[]};changed+=1
    require(changed>0,'region has no guide');hi.validate_ir(out);return out


def validate_contract(cfg,base,ip,scalp):
    require(cfg.get('schema_version')=='0.6.0' and cfg.get('approved') is True and cfg.get('camera_verified') is True and hi.text(cfg.get('basis')),'reviewed calibrated approval required')
    require(cfg.get('source_hairir_sha256')==hi.digest(ip) and cfg.get('scalp_sha256')==hi.digest(scalp),'source hash mismatch')
    size=cfg['size_px'];extent=cfg['extent_m'];origin=np.asarray(cfg['origin_m'],float);head=cfg['head_height_px'];require(type(size)==int and 128<=size<=720 and .02<=extent<=5 and origin.shape==(3,) and np.isfinite(origin).all() and 0<head<=size,'bad camera dimensions')
    require(cfg.get('mask_semantics')=='visible_hair_with_same_proxy','matching visibility convention required')
    require(isinstance(cfg['views'],list) and 2<=len(cfg['views'])<=5,'two or more independent views required')
    ids=set();angles=[];masks={};views=[]
    for v in cfg['views']:
        vid=v['id'];require(isinstance(vid,str) and vid in ('front','side','back','hero','other') and vid not in ids,'invalid/duplicate view id');ids.add(vid)
        require(v.get('reviewed') is True and hi.text(v.get('basis')) and .5<=v['confidence']<=1 and -360<=v['angle_deg']<=360 and -80<=v['pitch_deg']<=80,'unreviewed view or invalid confidence/camera')
        path=(base/v['mask']).resolve();require(path.is_relative_to(base.resolve()) and path.is_file() and hi.digest(path)==v['mask_sha256'],'mask path/hash mismatch')
        m=np.asarray(Image.open(path).convert('L'));require(m.shape==(size,size) and np.all(np.isin(m,[0,255])) and m.any() and not (m[0].any() or m[-1].any() or m[:,0].any() or m[:,-1].any()),'mask must be nonempty binary and not clipped')
        masks[vid]=m>0;views.append(v);angles.append(np.radians(v['angle_deg']))
    require(max(abs(np.sin(a-b)) for a in angles for b in angles)>.3,'views lack independent lateral evidence')
    regions=cfg['approved_regions'];require(isinstance(regions,list) and 1<=len(regions)<=4 and len(set(regions))==len(regions),'invalid reviewed regions')
    for k,lo,high in [('max_displacement_m',.0001,.06),('max_length_relative_change',.001,.35),('min_gain',0,.1),('per_view_iou_drop_limit',0,.05),('target_min_iou',.1,1),('target_max_p95_head_fraction',.001,.2)]:require(hi.bounded(cfg[k],lo,high),'invalid '+k)
    steps=cfg['steps_m'];require(isinstance(steps,list) and 1<=len(steps)<=4 and all(hi.bounded(x,.0001,.03) for x in steps) and all(a>b for a,b in zip(steps,steps[1:])),'invalid search schedule')
    axes=cfg['axes'];require(isinstance(axes,list) and 1<=len(axes)<=3 and all(type(x)==int and x in (0,1,2) for x in axes) and len(set(axes))==len(axes),'invalid axes');require(type(cfg['max_candidates'])==int and 1<=cfg['max_candidates']<=24,'invalid candidate cap')
    return masks,views


def evaluate(masks,rendered,views,head):
    result={}
    for v in views:
        k=v['id'];a=masks[k];b=rendered[k];require(b.any() and not (b[0].any() or b[-1].any() or b[:,0].any() or b[:,-1].any()),'empty or clipped candidate mask')
        m=compare_masks(a,b,head_height_px=head,camera_verified=True);m.update(missing_fraction=float((a&~b).sum()/a.sum()),excess_fraction=float((b&~a).sum()/a.sum()));result[k]=m
    w=np.array([v['confidence'] for v in views]);w/=w.sum();vals=np.array([result[v['id']]['iou']-.35*result[v['id']]['symmetric_boundary_p95_head_fraction'] for v in views]);return {'views':result,'score':float(w@vals),'min_iou':min(x['iou'] for x in result.values()),'max_p95_head_fraction':max(x['symmetric_boundary_p95_head_fraction'] for x in result.values())}


def accepts(before,after,cfg):
    return after['score']>before['score']+cfg['min_gain'] and all(after['views'][k]['iou']>=v['iou']-cfg['per_view_iou_drop_limit'] for k,v in before['views'].items()) and after['max_p95_head_fraction']<=before['max_p95_head_fraction']+.005


def execute(ip,scalp,strand_settings,config,out):
    cfg=hi.load(config);base=Path(config).resolve().parent;original=hi.load(ip);hi.validate_ir(original);require(hi.verify_bindings(original,scalp)['status']=='PASS','verified bindings required');masks,views=validate_contract(cfg,base,ip,scalp);require(set(cfg['approved_regions'])<=set(g['region'] for g in original['guides']),'unknown region');out=Path(out);out.mkdir(parents=True,exist_ok=False);t=time.perf_counter();hi.dump(out/'contract.json',cfg);hi.dump(out/'baseline.hairir.json',original);records=[];current=original
    def run(ir,label,operation):
        folder=out/label;folder.mkdir();irfile=folder/'candidate.hairir.json';hi.dump(irfile,ir);q=ns.execute(irfile,scalp,strand_settings,folder/'master');mesh=sp.exact_mesh(folder/'master/strands.glb');rendered={}
        for v in views:
            k=v['id'];im,ma=sp.render(mesh,scalp,np.array(cfg['origin_m']),cfg['extent_m'],v['angle_deg'],v['pitch_deg'],size=cfg['size_px']);rendered[k]=np.asarray(ma)>0;im.save(folder/(k+'.webp'),quality=85);ma.save(folder/(k+'-mask.png'));a=masks[k];b=rendered[k];overlay=np.zeros((*a.shape,3),np.uint8);overlay[a&b]=[113,170,140];overlay[a&~b]=[238,151,78];overlay[b&~a]=[113,161,240];Image.fromarray(overlay).save(folder/(k+'-residual.png'))
        metrics=evaluate(masks,rendered,views,cfg['head_height_px']);rec={'id':label,'operation':operation,'metrics':metrics,'hairir_sha256':hi.digest(irfile),'glb_sha256':q['glb_sha256'],'geometry_triangles':q['triangles'],'root_error_m':q['max_generated_root_error_m'],'proxy_centerline_samples_corrected':q['proxy_centerline_samples_corrected']};hi.dump(folder/'metrics.json',rec);records.append(rec);return rec
    winner=run(current,'baseline',None);baseline=winner;count=0
    # Coordinate search, evaluate actual exact GLB, accept only monotonically improving proposals.
    for step in cfg['steps_m']:
        for region in cfg['approved_regions']:
            for axis in cfg['axes']:
                for sign in (-1,1):
                    if count>=cfg['max_candidates']:break
                    count+=1;label=f'trial-{count:02d}';op={'region':region,'axis':axis,'delta_m':sign*step,'parent':winner['id']}
                    try:
                        candidate=deform(current,original,region,axis,sign*step,cfg['max_displacement_m'],cfg['max_length_relative_change']);rec=run(candidate,label,op)
                    except ValueError as e:
                        records.append({'id':label,'operation':op,'decision':'REJECT_CONSTRAINT','reason':str(e)});continue
                    if accepts(winner['metrics'],rec['metrics'],cfg) and all(rec['metrics']['views'][k]['iou']>=v['iou']-cfg['per_view_iou_drop_limit'] for k,v in baseline['metrics']['views'].items()):rec['decision']='ACCEPT';winner=rec;current=candidate
                    else:rec['decision']='ROLLBACK'
                    hi.dump(out/label/'metrics.json',rec)
                if count>=cfg['max_candidates']:break
            if count>=cfg['max_candidates']:break
        if count>=cfg['max_candidates']:break
    hi.dump(out/'selected.hairir.json',current);m=winner['metrics'];# retain masks, renders, candidate IR, report + exact selected/baseline GLB; other masters reproducible from hashes and settings.
    for rec in records:
        if 'metrics' in rec and rec['id'] not in {'baseline',winner['id']}:
            shutil.rmtree(out/rec['id']/'master')
    report={'skill_version':'0.6.0','scope':'reviewed calibrated visible 2D mask objective; not appearance, anatomy or hidden 3D fidelity','status':'PARTIAL_DIAGNOSTIC','selected':winner['id'],'baseline':baseline['metrics'],'selected_metrics':m,'proposals':records,'candidate_count':count,'target_mask_gate':'PASS_2D_ONLY' if m['min_iou']>=cfg['target_min_iou'] and m['max_p95_head_fraction']<=cfg['target_max_p95_head_fraction'] else 'REVIEW_REQUIRED','requires_human_visual_approval':True,'full_collision':'NOT_TESTED','native_DCC':'NOT_TESTED','engine_performance':'NOT_TESTED','elapsed_seconds':round(time.perf_counter()-t,3),'source_hairir_sha256':hi.digest(ip),'scalp_sha256':hi.digest(scalp),'strand_settings_sha256':hi.digest(strand_settings)};hi.dump(out/'feedback-report.json',report);return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('hairir');p.add_argument('scalp');p.add_argument('strand_settings');p.add_argument('contract');p.add_argument('output');a=p.parse_args();print(execute(a.hairir,a.scalp,a.strand_settings,a.contract,a.output)['selected'])
