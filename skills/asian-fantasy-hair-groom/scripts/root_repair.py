"""Apply explicitly reviewed region-local root edits on exact scalp. No automatic segmentation or crown coverage claim."""
import argparse,copy,json
from pathlib import Path
import numpy as np
import hair_ir as hi
from guide_physics import root_distribution

def apply(ir,scalp_path,patch):
    hi.validate_ir(ir);hi.check(hi.verify_bindings(ir,scalp_path)['status']=='PASS','verify source bindings');hi.check(patch.get('schema_version')=='0.5.0' and patch.get('approved') is True and hi.text(patch.get('basis')),'reviewed patch required');hi.check(patch.get('scalp_sha256')==hi.digest(scalp_path),'scalp hash mismatch');sc=hi.load(scalp_path);v=np.asarray(sc['vertices_m']);f=np.asarray(sc['triangles']);allowed=patch['approved_triangles_by_region'];hi.check(isinstance(allowed,dict) and allowed,'approved face map required');before=root_distribution(ir,scalp_path,allowed);out=copy.deepcopy(ir);gmap={x['id']:x for x in out['guides']};anchors=[np.asarray(a['position_m']) for a in out['anchors']];changes=[];seen=set();ops=patch['operations'];hi.check(isinstance(ops,list) and 0<len(ops)<=128,'invalid patch count')
    for op in ops:
        src=op['guide_id'];kind=op['op'];hi.check(src in gmap and src not in seen and kind in ('move','clone'),'invalid or repeated source');seen.add(src);g=gmap[src];region=g['region'];hi.check(g['root_binding']['kind']=='scalp_barycentric' and region in allowed,'do not relocate tie roots or unreviewed region');tr=op['triangle'];bc=np.asarray(op['barycentric'],float);hi.check(type(tr)==int and tr in allowed[region] and bc.shape==(3,) and np.isfinite(bc).all() and np.all((bc>=0)&(bc<=1)) and abs(bc.sum()-1)<1e-6,'target root outside approved mask or invalid barycentric');p=np.asarray(g['points_m']);new=bc@v[f[tr]];delta=new-p[0];limit=op.get('max_shift_m',.02);frac=op.get('blend_fraction',.25);hi.check(hi.bounded(limit,1e-5,.06) and hi.bounded(frac,.05,.75) and np.linalg.norm(delta)<=limit,'root move exceeds approved distance');n=copy.deepcopy(g)
        if kind=='clone':
            new_id=op.get('new_id');hi.check(hi.text(new_id) and new_id not in gmap and not any(np.linalg.norm(p[-1]-a)<1e-5 for a in anchors),'do not clone tie endpoints / duplicate IDs');n['id']=new_id;n['clump_parent']=src
        arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))];u=np.clip(arc/(arc[-1]*frac),0,1);w=1-u*u*(3-2*u);q=p+w[:,None]*delta;n['points_m']=q.tolist();n['root_binding']={'kind':'scalp_barycentric','triangle':tr,'barycentric':bc.tolist(),'basis':'explicit reviewed root repair: '+patch['basis']};n['evidence']={'status':'inferred','basis':'authored geometry repair, not measured image recovery; '+patch['basis'],'view_ids':[]}
        if kind=='move':out['guides'][out['guides'].index(g)]=n
        else:out['guides'].append(n)
        gmap[n['id']]=n;changes.append({'op':kind,'source':src,'result':n['id'],'region':region,'from_triangle':g['root_binding']['triangle'],'to_triangle':tr,'root_shift_m':float(np.linalg.norm(delta)),'tip_shift_m':float(np.linalg.norm(q[-1]-p[-1]))})
    hi.validate_ir(out);hi.check(hi.verify_bindings(out,scalp_path)['status']=='PASS','patched bindings failed');after=root_distribution(out,scalp_path,allowed);return out,{'status':'PASS_BINDING_ONLY','scope':'reviewed local edits; no automatic crown or visual match','changes':changes,'before':before,'after':after,'visual_review':'REQUIRED','collision':'NOT_TESTED','requires_regenerate_strand_master':True}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('hairir');p.add_argument('scalp');p.add_argument('patch');p.add_argument('output');a=p.parse_args();out=Path(a.output);out.mkdir(parents=True,exist_ok=False);ir,r=apply(hi.load(a.hairir),a.scalp,hi.load(a.patch));hi.dump(out/'patched.hairir.json',ir);hi.dump(out/'root-repair-report.json',r);print(json.dumps(r,indent=2))
