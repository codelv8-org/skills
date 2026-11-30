"""Bounded actual-GLB appearance + regional mask refinement. Experimental, no likeness claim."""
import argparse, copy, json, time
from pathlib import Path
import numpy as np
from PIL import Image
import hair_ir as hi
import native_strands as ns
import strand_preview as sp
import visual_feedback as vf
import root_repair as rr
import fidelity as fd


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_image(base, spec, size, binary=False):
    p=(base/spec['path']).resolve()
    require(p.is_relative_to(base) and p.is_file() and hi.digest(p)==spec['sha256'], 'image path/hash mismatch')
    with Image.open(p) as im:
        require(im.size==(size,size) and im.format=='PNG', 'lossless matched-size PNG required')
        a=np.asarray(im.convert('L' if binary else 'RGB')).copy()
    if binary:
        require(np.all(np.isin(a,[0,255])) and a.any(), 'invalid binary ROI')
        return a>0
    return a


def metrics_ok(baseline, incumbent, candidate, cfg):
    """Preserve original mask and per-view contour guards plus all ROI and scale evidence."""
    drop=cfg['per_view_iou_drop_limit']
    for old in (baseline, incumbent):
        if candidate['mask']['score'] < old['mask']['score']-drop:
            return False,'mask objective regression'
        for k,n in candidate['mask']['views'].items():
            o=old['mask']['views'][k]
            if n['iou']<o['iou']-drop or n['symmetric_boundary_p95_head_fraction']>o['symmetric_boundary_p95_head_fraction']+.005:
                return False,'mask/contour regression: '+k
        for k,n in candidate['appearance'].items():
            o=old['appearance'][k]
            if n['appearance_status']!='COMPARABLE_DIAGNOSTIC' or o['appearance_status']!='COMPARABLE_DIAGNOSTIC':
                return False,'insufficient appearance evidence: '+k
            if any(n['region_iou'][r]<v-drop for r,v in o['region_iou'].items()):
                return False,'regional regression: '+k
            if any(a['axial_agreement']<b['axial_agreement']-drop or a['coverage']<b['coverage']-drop for a,b in zip(n['scales'],o['scales'])):
                return False,'orientation/coverage regression: '+k
    return (True,'combined diagnostic gain') if candidate['score']>incumbent['score']+cfg['min_gain'] else (False,'no minimum combined gain')


def invariant(original, candidate, cfg, allowed_moves):
    """Check cumulative movement and guide identity. Only reviewed root moves may change binding."""
    hi.validate_ir(candidate)
    require(original['anchors']==candidate['anchors'] and original['scalp']==candidate['scalp'], 'anchor/scalp changed')
    require([g['id'] for g in original['guides']]==[g['id'] for g in candidate['guides']], 'guide count/order changed')
    anchors=[np.asarray(a['position_m']) for a in original['anchors']]
    for g,n in zip(original['guides'],candidate['guides']):
        p,q=np.asarray(g['points_m']),np.asarray(n['points_m'])
        require(p.shape==q.shape and g['region']==n['region'] and g.get('clump_parent')==n.get('clump_parent'), 'guide hierarchy changed')
        require(np.max(np.linalg.norm(p-q,axis=1))<=cfg['max_displacement_m']+1e-12, 'cumulative displacement exceeded')
        a,b=np.diff(p,axis=0),np.diff(q,axis=0);la,lb=np.linalg.norm(a,axis=1),np.linalg.norm(b,axis=1)
        require(lb.min()>1e-8 and abs(lb.sum()/la.sum()-1)<=cfg['max_length_relative_change'] and np.all(np.sum(a*b,axis=1)>0), 'length/direction bound')
        if g['id'] not in allowed_moves:
            require(g['root_binding']==n['root_binding'] and np.array_equal(p[0],q[0]), 'unapproved root change')
        if g['root_binding']['kind']=='tie':
            require(g['root_binding']==n['root_binding'] and np.array_equal(p[0],q[0]), 'tie root changed')
        if any(np.linalg.norm(p[-1]-a)<=.0005 for a in anchors):
            require(np.array_equal(p[-1],q[-1]), 'tie endpoint changed')


def execute(ip, scalp, settings, contract, out):
    start=time.perf_counter(); cfg=hi.load(contract);base=Path(contract).resolve().parent
    require(cfg.get('appearance_schema')=='0.7-dev2' and cfg.get('matched_appearance') is True and hi.text(cfg.get('appearance_basis')), 'matched reviewed appearance required')
    require(cfg.get('strand_settings_sha256')==hi.digest(settings), 'settings hash mismatch')
    weight=cfg['appearance_weight'];require(hi.bounded(weight,.1,.8),'invalid appearance weight')
    masks,views=vf.validate_contract(cfg,base,ip,scalp);original=hi.load(ip);hi.validate_ir(original)
    require(hi.verify_bindings(original,scalp)['status']=='PASS','verified root bindings required')
    require(set(cfg['approved_regions'])<=set(g['region'] for g in original['guides']), 'unknown region')
    refs={};rois={};size=cfg['size_px']
    for v in views:
        k=v['id'];refs[k]=read_image(base,v['rgb'],size)
        require(v.get('roi_reviewed') is True and set(v['rois'])=={'crown','hairline'}, 'reviewed crown/hairline ROIs required')
        rois[k]={r:read_image(base,s,size,True) for r,s in v['rois'].items()}
        require(all((masks[k]&r).sum()>=16 for r in rois[k].values()), 'insufficient ROI evidence')
    patches=cfg.get('root_proposals',[]);require(isinstance(patches,list) and len(patches)<=min(8,cfg['max_candidates']), 'root proposal cap')
    require(all(isinstance(p,dict) and len(p.get('operations',[]))==1 and p['operations'][0].get('op')=='move' for p in patches), 'single reviewed move only; clone changes budget')
    out=Path(out);out.mkdir(parents=True,exist_ok=False);hi.dump(out/'contract.json',cfg)
    def render(ir,label,op):
        d=out/label;d.mkdir();f=d/'candidate.hairir.json';hi.dump(f,ir)
        q=ns.execute(f,scalp,settings,d/'master');mesh=sp.exact_mesh(d/'master/strands.glb');mm={};aa={}
        for v in views:
            k=v['id'];im,ma=sp.render(mesh,scalp,np.asarray(cfg['origin_m']),cfg['extent_m'],v['angle_deg'],v['pitch_deg'],size=size)
            im.save(d/(k+'.png'));ma.save(d/(k+'-mask.png'));mm[k]=np.asarray(ma)>0
            aa[k]=fd.compare(refs[k],np.asarray(im),masks[k],mm[k],rois[k],matched_appearance=True)
        mask=vf.evaluate(masks,mm,views,cfg['head_height_px']);comparable=all(a['appearance_status']=='COMPARABLE_DIAGNOSTIC' for a in aa.values())
        appearance=float(np.mean([a['axial_agreement'] for a in aa.values()])) if comparable else None
        score=(1-weight)*mask['score']+weight*appearance if comparable else None
        return {'id':label,'operation':op,'mask':mask,'appearance':aa,'appearance_mean':appearance,'score':score,'glb_sha256':q['glb_sha256'],'hairir_sha256':hi.digest(f),'triangles':q['triangles'],'root_error_m':q['max_generated_root_error_m']}
    b=render(original,'baseline',None);current=original;winner=b;moved=set();records=[]
    hi.dump(out/'baseline-metrics.json',b)
    require(b['score'] is not None,'baseline appearance insufficient; review masks/resolution; no optimization')
    ops=[{'type':'root','patch':p} for p in patches]
    ops.extend({'type':'guide','region':r,'axis':a,'delta_m':s*step} for step in cfg['steps_m'] for r in cfg['approved_regions'] for a in cfg['axes'] for s in (-1,1))
    for i,op in enumerate(ops[:cfg['max_candidates']],1):
        label=f'trial-{i:02d}';rec={'id':label,'operation':op,'parent':winner['id']};new_moved=set(moved)
        try:
            if op['type']=='root':
                p=op['patch'];gid=p['operations'][0]['guide_id'];g=next((g for g in current['guides'] if g['id']==gid),None)
                require(g is not None and g['region'] in cfg['approved_regions'] and gid not in moved,'root not approved or already moved')
                candidate,root=rr.apply(current,scalp,p);new_moved.add(gid);rec['root_repair']=root
            else:
                candidate=vf.deform(current,original,op['region'],op['axis'],op['delta_m'],cfg['max_displacement_m'],cfg['max_length_relative_change'])
            invariant(original,candidate,cfg,new_moved);require(hi.verify_bindings(candidate,scalp)['status']=='PASS','candidate bindings failed')
            rec.update(render(candidate,label,op));require(rec['triangles']==b['triangles'] and rec['root_error_m']<1e-5,'geometry budget/root error')
            ok,reason=metrics_ok(b,winner,rec,cfg);rec.update(decision='ACCEPT' if ok else 'ROLLBACK',reason=reason)
            if ok:current=candidate;winner=rec;moved=new_moved
        except ValueError as e:
            rec.update(decision='REJECT_CONSTRAINT',reason=str(e))
        records.append(rec);hi.dump(out/(label+'-metrics.json'),rec)
    hi.dump(out/'selected.hairir.json',current)
    report={'scope':'bounded actual GLB CPU matched appearance diagnostic; no anatomical or real-reference approval','status':'REVIEW_REQUIRED','baseline':b,'selected':winner,'proposals':records,'accepted_count':sum(r['decision']=='ACCEPT' for r in records),'moved_roots':sorted(moved),'full_collision':'NOT_TESTED','native_DCC':'NOT_TESTED','engine_runtime':'NOT_TESTED','independent_agent':'NOT_TESTED','elapsed_seconds':round(time.perf_counter()-start,3)}
    hi.dump(out/'report.json',report);return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('hairir');p.add_argument('scalp');p.add_argument('settings');p.add_argument('contract');p.add_argument('output');a=p.parse_args();print(json.dumps(execute(a.hairir,a.scalp,a.settings,a.contract,a.output),indent=2))
