"""Reproduce maintenance LOD repairs with unchanged v3.4 HairIR and strands."""
import argparse, shutil
from pathlib import Path
from hair_ready import need, load, dump, sha
from assemble_character import file_hashes, run_companion, git_blob
from repair_elbow_weights import run as repair_body
from textured_assembly import run as assemble


def run(body,groom,out,companion):
    need(not out.exists() and not out.resolve().is_relative_to(body.resolve()) and not out.resolve().is_relative_to(groom.resolve()),'new external output required')
    before_body=file_hashes(body);before_groom=file_hashes(groom);out.mkdir(parents=True)
    new=out/'body';weights=repair_body(body,new,companion)
    old=assemble(body,groom,companion,out/'lod2-uniform10','LOD2');need(old['status']=='REVIEW_REQUIRED','expected baseline LOD2 regression not reproduced')
    settings=load(groom/'card-settings.json');need(settings.get('segment_allocation')=='uniform' and settings['lods'][2]['samples']==10,'expected v3.4 selected settings');settings['lods'][2]['samples']=12
    for allocation in ('uniform','adaptive'):
        dest=out/('groom-'+allocation);dest.mkdir()
        for name in ('groom.hairir.json','groom-binding.json','strand-settings.json','fixture-spec.json'):shutil.copy2(groom/name,dest/name)
        shutil.copytree(groom/'strands',dest/'strands');settings['segment_allocation']=allocation;(dest/'card-settings.json').write_bytes(dump(settings))
        if allocation=='adaptive':need(git_blob((companion/'scripts/adaptive_lod.py').read_bytes())=='bcff5bc5365fd8a138425daea1dd6cba0fa96661','untested adaptive allocator')
        run_companion(companion,'strand_cards.py',dest/'groom.hairir.json',new/'scalp/scalp.json',dest/'strands',dest/'card-settings.json',dest/'atlas')
        q=assemble(new,dest,companion,out/('lod2-'+allocation+'12'),'LOD2')
        need(q['status']==('DIAGNOSTIC_PASS' if allocation=='adaptive' else 'REVIEW_REQUIRED'),'LOD2 repair result changed')
    for lod in ('LOD0','LOD1'):
        q=assemble(new,groom,companion,out/lod.lower(),lod);need(q['status']=='DIAGNOSTIC_PASS','retained LOD failed')
    need(file_hashes(body)==before_body and file_hashes(groom)==before_groom,'original master changed')
    rows={name:load(out/name/'qa.json') for name in ('lod0','lod1','lod2-uniform10','lod2-uniform12','lod2-adaptive12')};need(sum(rows[n]['qa']['penetrating_samples'] for n in ('lod0','lod1','lod2-adaptive12'))==0,'selected LOD penetration')
    report={'status':'PASS_SAMPLED_MAINTENANCE','selected_lods':['lod0','lod1','lod2-adaptive12'],'weight_repair':weights,'master_unchanged':True,'qa':{n:{'status':r['status'],'glb_sha256':r['glb_sha256'],'triangles':r['hair_triangles'],'qa':r['qa']} for n,r in rows.items()},'limitations':'No independent anatomical/visual acceptance, continuous collision, dense dynamics or device certification. LOD2 uses adaptive allocation; LOD0/1 use original uniform cards.'};(out/'maintenance-report.json').write_bytes(dump(report));return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('body',type=Path);p.add_argument('groom',type=Path);p.add_argument('out',type=Path);p.add_argument('--hair-skill',required=True,type=Path);a=p.parse_args();print(run(a.body,a.groom,a.out,a.hair_skill)['status'])
