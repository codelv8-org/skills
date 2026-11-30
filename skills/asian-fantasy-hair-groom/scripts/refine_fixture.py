"""Synthetic curtain root/guide recovery, fixed-budget actual GLB; not crown anatomy."""
import argparse, copy, json, platform
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
import hair_ir as hi
import native_strands as ns
import strand_preview as sp
import visual_feedback as vf
import root_repair as rr
import refine_appearance as ra
from game_fixture import font

ROOT=Path(__file__).resolve().parents[1]


def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False);src=ROOT/'examples/native-strands';scalp=src/'inputs/scalp.json';ir=hi.load(src/'fitted.hairir.json');s=hi.load(src/'strand-settings.json')
    # Deliberately enlarged diagnostic fibers improve pixel sampling; not physical hair radius.
    s.update(fibers_per_guide=48,radius_m=.0009,bundle_spread_m=.004,max_triangles=150000,tip_clump=.3)
    hi.dump(out/'settings.json',s);settings=out/'settings.json';target=out/'target';target.mkdir();hi.dump(target/'hairir.json',ir)
    ns.execute(target/'hairir.json',scalp,settings,target/'master');mesh=sp.exact_mesh(target/'master/strands.glb')
    # Perturb one root within reviewed synthetic region and all curtain guide interiors.
    patch=hi.load(ROOT/'examples/game-lod/reviewed-root-patch.json');patch['operations'][0]['op']='move';patch['operations'][0].pop('new_id',None)
    op=patch['operations'][0];g=ir['guides'][0];op['triangle']=g['root_binding']['triangle'];op['barycentric']=[.15,.15,.7];op['max_shift_m']=.01
    disturbed,_=rr.apply(ir,scalp,patch);disturbed=vf.deform(disturbed,disturbed,'curtain',0,.003,.015,.2);hi.dump(out/'baseline.hairir.json',disturbed)
    restore=copy.deepcopy(patch);restore['operations'][0]['barycentric']=g['root_binding']['barycentric'];wrong=copy.deepcopy(patch);wrong['operations'][0]['barycentric']=[.5,.5,0.]
    # Three orthographic views; ROI bands stand in for review of crown/hairline, not anatomical segmentation.
    size=720;origin=[0,.025,.09];extent=.43;views=[]
    for key,a,p in [('side',90,0),('back',180,0),('hero',145,7)]:
        im,ma=sp.render(mesh,scalp,np.asarray(origin),extent,a,p,size=size);im.save(target/(key+'.png'));ma.save(target/(key+'-mask.png'));m=np.asarray(ma)>0;ys=np.where(m)[0];low,high=ys.min(),ys.max();yy,xx=np.mgrid[:size,:size];rois={}
        for name,roi in [('crown',yy<low+(high-low)*.35),('hairline',(yy>=low+(high-low)*.15)&(yy<low+(high-low)*.55))]:
            rp=target/(key+'-'+name+'.png');Image.fromarray(roi.astype(np.uint8)*255).save(rp);rois[name]={'path':str(rp.relative_to(out)),'sha256':hi.digest(rp)}
        views.append({'id':key,'angle_deg':a,'pitch_deg':p,'mask':'target/'+key+'-mask.png','mask_sha256':hi.digest(target/(key+'-mask.png')),'reviewed':True,'confidence':1.,'basis':'synthetic exact camera','rgb':{'path':'target/'+key+'.png','sha256':hi.digest(target/(key+'.png'))},'rois':rois,'roi_reviewed':True})
    cfg={'schema_version':'0.6.0','appearance_schema':'0.7-dev2','approved':True,'camera_verified':True,'basis':'synthetic perturbation; known target','matched_appearance':True,'appearance_basis':'same exact CPU renderer, settings, cameras and exposure','appearance_weight':.35,'strand_settings_sha256':hi.digest(settings),'source_hairir_sha256':hi.digest(out/'baseline.hairir.json'),'scalp_sha256':hi.digest(scalp),'mask_semantics':'visible_hair_with_same_proxy','origin_m':origin,'extent_m':extent,'size_px':size,'head_height_px':.2/extent*size,'views':views,'approved_regions':['curtain'],'axes':[0],'steps_m':[.003,.0015],'max_candidates':6,'max_displacement_m':.015,'max_length_relative_change':.2,'min_gain':.0002,'per_view_iou_drop_limit':.01,'target_min_iou':.9,'target_max_p95_head_fraction':.035,'root_proposals':[wrong,restore]}
    hi.dump(out/'contract.json',cfg);r=ra.execute(out/'baseline.hairir.json',scalp,settings,out/'contract.json',out/'refine')
    selected=r['selected']['id'];b=r['baseline'];n=r['selected'];tile=300;sheet=Image.new('RGB',(3*tile+32,3*(tile+32)+64),(15,23,35));d=ImageDraw.Draw(sheet);d.text((8,10),'v0.7-dev2 | actual fixed-budget strand GLB',font=font(22),fill='white');d.text((8,36),'Synthetic curtain / reviewed root zone; not anatomical crown or reference match',font=font(13),fill=(170,190,210))
    for j,v in enumerate(views):
        k=v['id'];paths=[target/(k+'.png'),out/'refine/baseline'/(k+'.png'),out/'refine'/selected/(k+'.png')]
        for i,path in enumerate(paths):
            x=8+i*(tile+8);y=64+j*(tile+32);sheet.paste(Image.open(path).resize((tile,tile),Image.Resampling.LANCZOS),(x,y));d.text((x,y+tile+4),[k+' target',f"baseline IoU {b['mask']['views'][k]['iou']:.3f}",f"selected IoU {n['mask']['views'][k]['iou']:.3f}"][i],font=font(14),fill='white')
    sheet.save(out/'comparison.webp',quality=90);summary={'scope':'synthetic curtain; proxy root zone only; no real-reference or native certification','environment':{'python':platform.python_version(),'numpy':np.__version__},'baseline':{k:b[k] for k in ['score','appearance_mean','triangles','mask']},'selected':{k:n[k] for k in ['id','score','appearance_mean','triangles','mask']},'accepted':r['accepted_count'],'moved_roots':r['moved_roots'],'decisions':[{k:q[k] for k in ('id','decision','reason')} for q in r['proposals']],'elapsed_seconds':r['elapsed_seconds'],'release_gate':'REVIEW_REQUIRED'};hi.dump(out/'summary.json',summary);return summary

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output');a=p.parse_args();print(json.dumps(run(a.output),indent=2))
