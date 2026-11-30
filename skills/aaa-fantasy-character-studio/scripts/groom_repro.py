"""Fail-closed numerical replay gate for the ONE v3.4 dense synthetic fixture.
Never substitute a hash in a generic repair spec. Re-author a new, hash-bound
candidate only after the canonical fingerprint and exact collision evidence agree.
"""
import argparse, copy, json, math
from pathlib import Path
from hair_ready import load, dump, sha, need
from assemble_character import file_hashes, read_master, binding_check
from textured_assembly import pin_strands, verify_source, decode_assembly
from coverage_repair import rest_collisions
from groom_repair import run as apply_repair

ORIGINAL='9385f2ba8e62d0f65acc97ccc48d7b9e3409895259b9b2e5dbccaef110b8d3ca'
FINGERPRINT='42b6316a983b1e44c348081c09be89dbedc30588eb9c25888bbf5071b3ef5d0d'
BODY='d9a1d50df703acd653f1fc18d503ca9eacd32fc038b9a9e85b79ed1aadb39a0b'
SCALP='a5d38db7c560aa33a26e209fe8bba2e082c548753753b103f2da5ebfb3dc3a6e'
SETTINGS={'fixture-spec.json':'741e283bb9af0cfd871856fb1b38fb600b9a00369062df3b36c4fd1c04a26059','strand-settings.json':'75175a982bff69b6eb049a4361d01c0e6c37dd21b871e2d858c12202be6258a9','card-settings.json':'af278b0256f8a4e902dbe3e3a6755a582b97bf2be7b2c750e8a62ea975abe983'}
RECIPE='21e36c424c6f8ffb7dcc331b5207ae66d31c5e2ea24f2bf86f703cb82c4209e9'
QUANT=10**12


def fingerprint(ir):
    """Exact metadata/roots; quantize only known floating replay fields.
    Identical bins imply component differences <= 1e-12 (m or unitless).
    Bin-boundary drift may fail closed. This is not exact source equivalence.
    """
    def q(x):
        need(type(x) is float and math.isfinite(x) and abs(x)<=2.,'invalid replay float')
        return round(x*QUANT)
    c=copy.deepcopy(ir)
    need(c['schema_version']=='0.3.0' and c['scope']=='diagnostic' and len(c['guides'])==224,'not the dense synthetic fixture')
    for g in c['guides']:
        for row in g['points_m'][1:]:
            need(len(row)==3,'invalid point');row[:]=[q(x) for x in row]
        for k in ('width_axis','widths_m'):g['card_profile'][k]=[q(x) for x in g['card_profile'][k]]
    return sha(json.dumps(c,sort_keys=True,separators=(',',':'),allow_nan=False).encode())


def validate_fixture(raw,ir,body_sha,scalp_sha,settings,recipe_raw):
    need(body_sha==BODY and scalp_sha==SCALP,'not the exact v3.4 body/scalp')
    need(settings==SETTINGS,'fixture settings changed')
    need(sha(recipe_raw)==RECIPE,'historical repair recipe changed')
    need(fingerprint(ir)==FINGERPRINT,'non-equivalent fixture; require fresh reviewed repair')
    return 'EXACT_SOURCE' if sha(raw)==ORIGINAL else 'NUMERIC_REPLAY_VARIANT'


def check_evidence(report,rest,glb_sha,ir_sha,body_sha,scalp_sha):
    need(report['glb_sha256']==rest['glb_sha256']==glb_sha and rest['hairir_sha256']==ir_sha,'stale GLB/guide evidence')
    need(report['body_sha256']==body_sha==BODY and report['scalp_sha256']==scalp_sha==SCALP and report['scalp_revision']==3,'stale body evidence')
    need(report['status']=='REVIEW_REQUIRED' and report['selected_lod']=='LOD0' and report['alpha_mode']=='MASK' and report['alpha_cutoff']==.35 and report['hair_triangles']==55552 and report['body_prefix_exact'] is True,'not the rejected exact assembly')
    a=report['qa']; rows=a['poses']; expected={'rest'}|{f'{name}@{t:.2f}' for name in ('head_turn','arm_flex','leg_step','torso_turn') for t in (.25,.5,.75)}
    need(a['status']=='FAIL_SAMPLED' and a['penetration_threshold_m']==.001 and a['pose_count']==len(rows)==13 and {r['pose'] for r in rows}==expected,'wrong pose battery or threshold')
    need(all(r['samples']==196672 and r['penetrating_samples']==1 and .001<r['max_penetration_m']<.004 and 0<=r['max_root_error_m']<=1e-6 for r in rows),'unexpected failure pattern; review required')
    need(a['total_samples']==2556736 and a['penetrating_samples']==13 and a['max_penetration_m']==max(r['max_penetration_m'] for r in rows) and a['max_root_error_m']==max(r['max_root_error_m'] for r in rows),'inconsistent pose evidence')
    need(rest['samples']==196672 and rest['penetrating_samples']==1 and set(rest['depth_by_guide_m'])=={'wrap-004'},'unexpected rest collision guide')
    depth=rest['max_penetration_m']; r=next(x for x in rows if x['pose']=='rest')
    need(.001<depth<.004 and abs(rest['depth_by_guide_m']['wrap-004']-depth)<1e-12 and abs(r['max_penetration_m']-depth)<1e-9,'rest collision mismatch')
    return depth


def prepare(master,source,assembly,recipe,out,companion):
    need(not out.exists() and all(not out.resolve().is_relative_to(p.resolve()) for p in (master,source,assembly)),'new external evidence directory required')
    old,h,b,scalp=read_master(master); original=file_hashes(source); assembled=file_hashes(assembly)
    irpath=source/'groom.hairir.json';raw=irpath.read_bytes();ir=load(irpath);binding_check(h,irpath,source/'groom-binding.json');pins=pin_strands(companion)
    mode=validate_fixture(raw,ir,old['body.glb'],h['scalp']['sha256'],{k:original[k] for k in SETTINGS},recipe.read_bytes())
    card,*_=verify_source(source,master,h,scalp,'LOD0');glb=assembly/'character.glb';decode_assembly(glb,b,h,card)
    q=load(assembly/'qa.json');need(q['companion_modules']==pins,'companion pins changed');rest=rest_collisions(master,source,glb)
    depth=check_evidence(q,rest,assembled['character.glb'],sha(raw),old['body.glb'],h['scalp']['sha256'])
    spec=load(recipe)
    if mode!='EXACT_SOURCE':
        spec['source_hairir_sha256']=sha(raw)
        spec['basis']='New bounded synthetic replay candidate: canonical fixture fingerprint verified; exact LOD0 rest collision remeasured on wrap-004 at %.9f m; repeat original local displacement, then recompile and rerun all pose/LOD gates.'%depth
    out.mkdir(parents=True);p=out/'repair-spec.json';p.write_bytes(recipe.read_bytes() if mode=='EXACT_SOURCE' else dump(spec))
    report={'status':'CANDIDATE_ONLY','source_class':mode,'original_hairir_sha256':ORIGINAL,'current_hairir_sha256':sha(raw),'canonical_fingerprint':FINGERPRINT,'quantization_component_bound':1e-12,'original_recipe_sha256':RECIPE,'new_recipe_sha256':sha(p.read_bytes()),'body_sha256':old['body.glb'],'scalp_sha256':h['scalp']['sha256'],'rejected_glb_sha256':assembled['character.glb'],'rest_evidence':rest,'source_qa_sha256':assembled['qa.json'],'requires_recompile_and_all_gates':True,'source_unchanged':file_hashes(source)==original and file_hashes(master)==old and file_hashes(assembly)==assembled}
    need(report['source_unchanged'],'immutable input changed');(out/'replay-report.json').write_bytes(dump(report));return p


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('master','source','assembly','recipe','evidence','out'):p.add_argument(n,type=Path)
    p.add_argument('--hair-skill',type=Path,required=True);a=p.parse_args();s=prepare(a.master,a.source,a.assembly,a.recipe,a.evidence,a.hair_skill);print(apply_repair(a.master,a.source,s,a.out))
