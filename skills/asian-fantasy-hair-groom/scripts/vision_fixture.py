"""Reproducible same-geometry diagnostic. Synthetic images/masks, not user portraits.
Run from skill root: python scripts/vision_fixture.py NEW_OUTPUT_DIR
"""
import argparse
import json
import math
import platform
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import trimesh

import card_core as cc
import fixture
import hair_ir as hi
import vision_reference as vr

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'examples'/'diagnostic'


def camera(view):
    return {"kind":"orthographic_affine_px","status":"calibrated","basis":"synthetic known meter-space projection","matrix":[[750,0,0,160] if view=='front' else [0,750,0,100],[0,0,-750,135]]}


def synthetic_views(data,mesh,folder):
    folder.mkdir(parents=True,exist_ok=True);views=[];p=np.asarray(data['guides'][6]['points'][9]);v=np.asarray(mesh['vertices']);f=np.asarray(mesh['triangles']);size=(320,400)
    for label in ('front','left'):
        cam=camera(label);q=vr.project_points(v,cam);img=Image.new('RGB',size,(16,24,39));mask=Image.new('L',size,0);dr=ImageDraw.Draw(img);dm=ImageDraw.Draw(mask)
        depth=-v[:,1] if label=='front' else -v[:,0]
        # Render actual triangle surfaces with deterministic neutral color. Draw
        # longitudinal edges for visual texture, not physically shaded hair.
        for j in np.argsort(np.mean(depth[f],axis=1)):
            ix=f[j];xy=[tuple(t) for t in q[ix]];val=145+(int(j)*7)%48
            dr.polygon(xy,fill=(val,val+9,min(255,val+27)));dm.polygon(xy,fill=255)
        # Deliberate synthetic texture lines inside the union mask, from guide paths.
        lines=Image.new('RGB',size,(0,0,0));dl=ImageDraw.Draw(lines)
        for g in data['guides']:
            xy=[tuple(t) for t in vr.project_points(g['points'],cam)];dl.line(xy,fill=(240,242,252),width=1)
        rgb=np.asarray(img).copy();l=np.asarray(lines);m=np.asarray(mask)==255;use=(l[:,:,0]>0)&m;rgb[use]=l[use]
        Image.fromarray(rgb).save(folder/(label+'.png'));mask.save(folder/(label+'-mask.png'))
        xy=vr.project_points([p],cam)[0].tolist()
        views.append({"id":label,"label":label,"image":label+'.png',"mask":label+'-mask.png',"mask_method":"synthetic_ground_truth","camera":cam,"landmarks":[{"id":"guide_sample","status":"observed","xy_px":xy,"basis":"known correspondence from synthetic geometry projection"},{"id":"hidden_inner_root","status":"unknown","xy_px":None,"basis":"not visible in this diagnostic"}]})
    common={"schema_version":"0.3.0","unobserved":["occluded internal roots and dense strand structure","physical strand properties"]}
    single={**common,"mode":"single","views":[views[0]],"unobserved":common['unobserved']+["side and rear volume","hidden depth"]}
    multi={**common,"mode":"multiview","views":views,"correspondences":[{"id":"guide_sample","view_ids":["front","left"],"confirmed":True,"basis":"known same sampled 3D point in synthetic source"}]}
    vr.save_json(folder/'single.json',single);vr.save_json(folder/'multiview.json',multi)
    return p.tolist()


def font(size):
    try:return ImageFont.truetype('DejaVuSans.ttf',size)
    except OSError:return ImageFont.load_default()


def evidence_board(folder):
    board=Image.new('RGB',(1320,1020),'#111a29');d=ImageDraw.Draw(board);d.text((28,19),'VISION REFERENCE ANALYSIS  |  v0.3.0',font=font(29),fill='#f4f7fc');d.text((28,62),'Synthetic known-camera diagnostic - reviewed masks, measured axial orientation; not a hairstyle reconstruction.',font=font(16),fill='#b8c6da')
    for j,label in enumerate(('front','left')):
        for i,(suffix,title) in enumerate([('crop','Source projection'),('mask','Hair mask'),('orientation','Axial field'),('overlay','Mask + landmarks')]):
            x=24+i*324;y=100+j*433
            im=Image.open(folder/'multiview'/(label+'-'+suffix+'.png')).convert('RGB');im.thumbnail((308,385));d.rounded_rectangle([x,y,x+308,y+416],radius=8,fill='#192637',outline='#42566e');d.text((x+9,y+7),label.upper()+' / '+title,font=font(16),fill='#dce7f6');board.paste(im,(x+(308-im.width)//2,y+29))
    d.text((28,976),'Orientation hue: axis modulo 180 degrees; black = insufficient texture evidence. No signed root-to-tip or hidden depth.',font=font(15),fill='#b8c6da');board.save(folder/'vision-evidence.webp',quality=90)


def comparison_board(old,new,output):
    a=Image.open(old).convert('RGB');b=Image.open(new).convert('RGB');w=780;h=round(a.height*w/a.width);a=a.resize((w,h));b=b.resize((w,h));out=Image.new('RGB',(w*2+60,h+140),'#101724');d=ImageDraw.Draw(out);d.text((20,18),'MATCHED FIXTURE REGRESSION  |  v0.2.0 vs v0.3.0',font=font(28),fill='white');d.text((20,59),'Original and HairIR round-trip -> unchanged compiler. Actual mesh projection, not visual quality improvement.',font=font(17),fill='#b8c6da');
    for i,(im,label) in enumerate([(a,'v0.2.0 baseline'),(b,'v0.3.0 round-trip')]):
        x=20+i*(w+20);d.text((x,91),label,font=font(19),fill='#e7effa');out.paste(im,(x,119))
    out.save(output,quality=88)


def main(output):
    start=time.perf_counter();out=Path(output).resolve();out.mkdir(parents=True,exist_ok=True)
    data=hi.load(BASE/'guides.json');mesh=cc.compile_mesh(data)
    exact=synthetic_views(data,mesh,out/'inputs')
    single=vr.analyze(out/'inputs'/'single.json',out/'single');multi=vr.analyze(out/'inputs'/'multiview.json',out/'multiview')
    fit=multi['sparse_landmark_estimates'][0];error=hi.distance(exact,fit['point_m'])
    assert fit['status']=='estimated' and error<1e-10
    ir=hi.from_legacy(data,out/'multiview'/'reference-analysis.json',confirm_frame=True);hi.dump(out/'hairir.json',ir);ir2=hi.load(out/'hairir.json');assert ir2==ir
    analysis_only=hi.from_legacy({'units':'m','guides':[]},out/'single'/'reference-analysis.json');hi.dump(out/'single-analysis-only.hairir.json',analysis_only)
    try:hi.to_cards(analysis_only)
    except ValueError:blocked=True
    else:blocked=False
    assert blocked
    migrated=hi.to_cards(ir2);assert migrated==data
    hi.dump(out/'handoff-report.json',hi.handoff_report(ir2));report=cc.write_outputs(migrated,out/'roundtrip');assert report['status']=='PASS'
    assert cc.compile_mesh(migrated)==mesh
    old_report=hi.load(BASE/'qa_evidence.json');assert old_report['mesh_sha256']==report['mesh_sha256']
    fixture.render(hi.load(out/'roundtrip'/'card_mesh.json'),out/'roundtrip'/'preview.png')
    a=np.asarray(Image.open(BASE/'preview.png').convert('RGB'));b=np.asarray(Image.open(out/'roundtrip'/'preview.png').convert('RGB'));pixel_equal=a.shape==b.shape and np.array_equal(a,b)
    obj=trimesh.load(out/'roundtrip'/'cards.obj',force='mesh',process=False);(out/'roundtrip'/'cards.glb').write_bytes(obj.export(file_type='glb'));glb=trimesh.load(out/'roundtrip'/'cards.glb',force='mesh',process=False)
    assert len(obj.vertices)==len(glb.vertices)==report['vertices'] and len(obj.faces)==len(glb.faces)==report['triangles']
    ref=vr.binary_mask(out/'inputs'/'front-mask.png',(400,320));shifted=np.zeros_like(ref);shifted[:,8:]=ref[:,:-8]
    same=vr.compare_masks(ref,ref,head_height_px=172.5,camera_verified=True);changed=vr.compare_masks(ref,shifted,head_height_px=172.5,camera_verified=True)
    assert same['iou']==1 and changed['iou']<1
    evidence_board(out);comparison_board(BASE/'preview.png',out/'roundtrip'/'preview.png',out/'version-comparison.webp')
    evidence={'skill_version':'0.3.0','status':'PASS','scope':'synthetic same-geometry vision and HairIR round-trip, not full hairstyle','execution_mode':'AI Chat hosted Python','environment':{'python':sys.version.split()[0],'platform':platform.platform(),'numpy':np.__version__,'opencv':cv2.__version__,'trimesh':trimesh.__version__},'single_view_count':single['view_count'],'multiview_count':multi['view_count'],'single_hidden_depth':'UNKNOWN','automatic_segmentation':'NOT_IMPLEMENTED','automatic_depth':'NOT_IMPLEMENTED','sparse_landmark_error_m':error,'sparse_landmark_max_reprojection_px':fit['max_reprojection_error_px'],'orientation_valid_fraction_by_view':{x['id']:x['orientation']['valid_fraction_of_mask'] for x in multi['views']},'reference_only_card_export_blocked':blocked,'legacy_roundtrip_equal':migrated==data,'mesh_sha256_previous':old_report['mesh_sha256'],'mesh_sha256_current':report['mesh_sha256'],'preview_pixels_identical':bool(pixel_equal),'geometry':{'guides':report['guide_count'],'vertices':report['vertices'],'triangles':report['triangles'],'obj_reimport':'PASS','glb_reimport':'PASS'},'mask_iou_identity':same,'mask_iou_shifted_8px':changed,'gates':{'G0_live_backend':'BLOCKED','G1_2d_evidence':'PASS_SYNTHETIC','G1_reference_match':'NOT_TESTED','G2_native_groom':'NOT_TESTED','G3_ribbon_geometry':'PASS','G3_atlas':'NOT_TESTED','G4_engine':'NOT_TESTED','independent_AI_Agent':'NOT_TESTED'},'elapsed_seconds':round(time.perf_counter()-start,3)}
    hi.dump(out/'qa_evidence.json',evidence);print(json.dumps(evidence,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output');main(p.parse_args().output)
