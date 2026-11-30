"""Actual v3.3 cross-skill diagnostic, matched inputs, rollback and swap evidence."""
import argparse,copy,json,time
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from hair_ready import need,sha,dump,load
from assemble_character import assemble,binding_check,binding_record,file_hashes,read_master,append_glb,decode_appended,deform
from assembly_fixture import groom
from body_rig import evaluate
from render_clay import render,png

RUNS=('compact-baseline','compact','flowing-baseline','flowing','adverse')

def reproduce(master,companion,out):
    need(not out.exists() and not out.resolve().is_relative_to(master.resolve()),'benchmark output must be new and outside master');out.mkdir(parents=True)
    h=load(master/'scalp/body-hair-handoff.json')
    for name in RUNS:
        ir=out/(name+'.hairir.json');ir.write_bytes(dump(groom(master,name.split('-')[0],name.endswith('-baseline'))));ir.with_suffix('.binding.json').write_bytes(dump(binding_record(h,ir)))
        assemble(master,ir,companion,out/name)
    return finalize(master,companion,out)

def render_case(body,h,folder,name,center,scale,view,clip=None,ts=0):
    bv,_,m=evaluate(body,clip,ts);parts=[(bv.tolist(),body['triangles'].tolist())];pal=[(1,1,1)]
    if folder is not None:
        ir=load(folder/'groom.hairir.json');mesh=load(folder/'cards/card_mesh.json');_,v,t=append_glb(body,h,mesh,ir);hv,ht=decode_appended((folder/'character.glb').read_bytes(),body,v,t);hp=deform(hv,m[body['names'].index(h['head_joint'])]);parts.append((hp.tolist(),ht.tolist()));pal.append((.34,.29,.25))
    im,_=render(parts,view,center,scale,512,palette=pal);png(name,512,512,im)

def sheet(path,rows,title,subtitle):
    # Each cell is an actual rendered view from exact GLB. No concept replacement.
    n=len(rows[0]);w=420;h=480;canvas=Image.new('RGB',(n*w,104+len(rows)*h),(241,244,247));d=ImageDraw.Draw(canvas);font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    try:f1=ImageFont.truetype(bold,27);f2=ImageFont.truetype(font,15);f3=ImageFont.truetype(bold,17)
    except OSError:f1=f2=f3=ImageFont.load_default()
    d.text((20,15),title,fill=(22,37,55),font=f1);d.text((20,54),subtitle,fill=(66,82,99),font=f2)
    for iy,row in enumerate(rows):
        for ix,(p,label) in enumerate(row):
            x=ix*w;y=104+iy*h;im=Image.open(p).convert('RGB').resize((w-16,w-16),Image.Resampling.LANCZOS);canvas.paste(im,(x+8,y+4));d.text((x+12,y+421),label,fill=(22,37,55),font=f3)
    canvas.save(path,quality=90,optimize=True)

def finalize(master,companion,out):
    original,h,b,_=read_master(master);q={name:load(out/name/'qa.json') for name in RUNS};selected=('compact','flowing');neg=('compact-baseline','flowing-baseline','adverse')
    for name,a in q.items():
        need(a['body_hashes']==original and a['scalp_sha256']==h['scalp']['sha256'],'master binding mismatch');need(sha((out/name/'character.glb').read_bytes())==a['glb_sha256'],'candidate GLB hash mismatch')
        need(a['root_check_status']=='PASS' and a['collision']['max_root_error_m']<=1e-6,'root gate failed');need(a['status']==('DIAGNOSTIC_PASS' if name in selected else 'REJECT_COLLISION'),'unexpected diagnostic decision '+name)
    for name in selected:
        a=q[name+'-baseline'];c=q[name];need(a['hair_triangles']==c['hair_triangles'] and a['hair_vertices']==c['hair_vertices'] and a['collision']['total_samples']==c['collision']['total_samples'],'unmatched benchmark counts')
        need(c['collision']['max_sample_penetration_m']<a['collision']['max_sample_penetration_m'] and c['collision']['penetrating_samples']==0,'collision regression')
    # A -> B -> A: repeat real companion compilation and native assembly, not rename/copy.
    need(q['compact']['hairir_sha256']!=q['flowing']['hairir_sha256'] and q['compact']['glb_sha256']!=q['flowing']['glb_sha256'],'distinct assets required')
    repeat=assemble(master,out/'compact/groom.hairir.json',companion,out/'compact-restored',out/'compact/groom-binding.json');need(repeat['status']=='DIAGNOSTIC_PASS' and repeat['glb_sha256']==q['compact']['glb_sha256'],'A-B-A exact round trip failed')
    # Explicit stale revision and stale scalp bytes are rejected before any accepted output.
    wrong=load(out/'compact/groom-binding.json');wrong['scalp_revision']+=1;bad=out/'stale-revision.binding.json';bad.write_bytes(dump(wrong));reject={}
    for name,ir,bind in [('revision',out/'compact/groom.hairir.json',bad)]:
        dst=out/('blocked-'+name)
        try:assemble(master,ir,companion,dst,bind)
        except ValueError as e:reject[name]=str(e);need(not dst.exists(),'stale assembly wrote candidate')
        else:raise ValueError('stale binding accepted')
    ir=load(out/'compact/groom.hairir.json');ir['scalp']['sha256']='0'*64;stale=out/'stale-scalp.hairir.json';stale.write_bytes(dump(ir));dst=out/'blocked-scalp'
    try:assemble(master,stale,companion,dst,out/'compact/groom-binding.json')
    except ValueError as e:reject['scalp']=str(e);need(not dst.exists(),'stale scalp assembly wrote candidate')
    else:raise ValueError('stale scalp accepted')
    # Matched actual render sheets; separate gray body and brown hair for diagnosis.
    views=out/'renders';views.mkdir();center=(0,1.02,0);bust=(0,1.65,0);cam=(1,.12,1);side=(1,0,0);back=(0,0,-1)
    render_case(b,h,None,views/'v32-bald.png',center,225,cam)
    for name in selected:
        render_case(b,h,out/name,views/(name+'-body.png'),center,225,cam)
        render_case(b,h,out/name,views/(name+'-close.png'),bust,690,cam)
        render_case(b,h,out/name,views/(name+'-side.png'),bust,690,side)
        render_case(b,h,out/name,views/(name+'-back.png'),bust,690,back)
        render_case(b,h,out/name,views/(name+'-head-turn.png'),bust,690,cam,'head_turn',.5)
    for name in ('compact-baseline','flowing-baseline','adverse'):render_case(b,h,out/name,views/(name+'-side.png'),bust,690,side)
    sheet(out/'version-comparison.jpg',[[(views/'v32-bald.png','v3.2  |  Bald master'),(views/'compact-body.png','v3.3  |  Compact'),(views/'flowing-body.png','v3.3  |  Long flowing')]],'Same body, independent hair assets','Exact exported geometry | locked camera, scale and clay palette | technical comparison')
    sheet(out/'hair-swap.jpg',[[(views/'compact-close.png','Compact / front 3-4'),(views/'compact-side.png','Compact / side'),(views/'compact-back.png','Compact / back')],[(views/'flowing-close.png','Long flowing / front 3-4'),(views/'flowing-side.png','Long flowing / side'),(views/'flowing-back.png','Long flowing / back')]],'Two verified companion card assets','Conservative crown only | opaque ribbon diagnostic, no hairline or material certification')
    sheet(out/'collision-comparison.jpg',[[(views/'compact-baseline-side.png','Compact / rejected'),(views/'compact-side.png','Compact / selected'),(views/'adverse-side.png','Adverse / rejected')],[(views/'flowing-baseline-side.png','Long / rejected'),(views/'flowing-side.png','Long / selected'),(views/'flowing-head-turn.png','Long / 40 deg head turn')]],'Matched repair evidence','Same sampled threshold (1 mm); rendered meshes, not a continuous collision certificate')
    sheet(out/'animated-binding.jpg',[[(views/'compact-close.png','Compact / rest'),(views/'compact-head-turn.png','Compact / head turn'),(views/'flowing-close.png','Long / rest'),(views/'flowing-head-turn.png','Long / head turn')]],'Rigid-head animated attachment','Exact exported GLB CPU skin evaluation | shared skeleton | no hair dynamics')
    need(file_hashes(master)==original,'master changed during benchmark')
    report={'status':'DIAGNOSTIC_PASS','skill_version':'3.3.0-alpha','master_file_count':len(original),'master_unchanged':True,'body_sha256':original['body.glb'],'scalp_sha256':h['scalp']['sha256'],'scalp_revision':h['scalp_revision'],'body_triangles':len(b['triangles']),'joints':len(b['names']),'clip_count':len(b['tracks']),'selected':{name:{k:q[name][k] for k in ('glb_sha256','hairir_sha256','hair_triangles','hair_vertices','guides','root_check_status','collision')} for name in selected},'rejected':{name:{'status':q[name]['status'],'collision':q[name]['collision']} for name in neg},'matched_sample_count':True,'swap_sequence':['compact','flowing','compact-restored'],'swap_exact_sha_match':True,'restored_sha256':repeat['glb_sha256'],'stale_rejections':reject,'preview_camera':{'body_center_m':center,'body_pixels_per_meter':225,'bust_center_m':bust,'bust_pixels_per_meter':690,'camera':cam,'resolution':512,'palette':'gray body, brown cards; not PBR'},'full_scalp':'NOT_TESTED','production_anatomy':'REVIEW_REQUIRED','hair_dynamics':'NOT_TESTED','engine':'NOT_TESTED','independent_agent':'NOT_TESTED','additional_paid_api_calls':0,'provider_free_entitlement':'UNVERIFIED'}
    (out/'benchmark.json').write_bytes(dump(report));return report

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('master',type=Path);p.add_argument('out',type=Path);p.add_argument('--hair-skill',type=Path,required=True);p.add_argument('--finalize-existing',action='store_true');a=p.parse_args();r=(finalize if a.finalize_existing else reproduce)(a.master,a.hair_skill,a.out);print(json.dumps({k:r[k] for k in ('status','master_file_count','swap_exact_sha_match','stale_rejections')}))
if __name__=='__main__':main()
