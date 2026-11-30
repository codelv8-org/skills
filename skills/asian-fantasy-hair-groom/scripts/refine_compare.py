"""Compare v0.6 mask-only and dev2 on identical input, views, strand settings and trial cap."""
import argparse, json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
import hair_ir as hi
import visual_feedback as vf
import fidelity as fd
import refine_appearance as ra
from refine_fixture import ROOT
from game_fixture import font


def run(folder):
    folder=Path(folder);cfg=hi.load(folder/'contract.json');scalp=ROOT/'examples/native-strands/inputs/scalp.json'
    old=vf.execute(folder/'baseline.hairir.json',scalp,folder/'settings.json',folder/'contract.json',folder/'mask-only')
    new=hi.load(folder/'refine/report.json');selected=folder/'mask-only'/old['selected'];views={};scores=[];base=folder.resolve();size=cfg['size_px']
    for v in cfg['views']:
        k=v['id'];ref=ra.read_image(base,v['rgb'],size);m=np.asarray(Image.open(folder/v['mask']).convert('L'))>0
        # Use lossless exact render, not v0.6 lossy WebP preview, to evaluate appearance.
        mesh=ra.sp.exact_mesh(selected/'master/strands.glb');im,ma=ra.sp.render(mesh,scalp,np.asarray(cfg['origin_m']),cfg['extent_m'],v['angle_deg'],v['pitch_deg'],size=size);im.save(selected/(k+'.png'))
        roi={r:ra.read_image(base,s,size,True) for r,s in v['rois'].items()};views[k]=fd.compare(ref,np.asarray(im),m,np.asarray(ma)>0,roi,matched_appearance=True)
        if views[k]['appearance_status']=='COMPARABLE_DIAGNOSTIC':scores.append(views[k]['axial_agreement'])
    app=float(np.mean(scores)) if len(scores)==len(views) else None
    combined=(1-cfg['appearance_weight'])*old['selected_metrics']['score']+cfg['appearance_weight']*app if app is not None else None
    q={'scope':'same synthetic rear-curtain scenario, 6-candidate cap, same settings/cameras; v0.6 has no root move operator','v06':{'selected':old['selected'],'actual_proposals':old['candidate_count'],'mask':old['selected_metrics'],'appearance':views,'appearance_mean':app,'combined_score':combined},'v07_dev2':{'selected':new['selected']['id'],'actual_proposals':len(new['proposals']),'mask':new['selected']['mask'],'appearance':new['selected']['appearance'],'appearance_mean':new['selected']['appearance_mean'],'combined_score':new['selected']['score']},'release_gate':'REVIEW_REQUIRED','matched_real_reference':'NOT_TESTED','independent_AI_Agent':'NOT_TESTED'};hi.dump(folder/'version-comparison.json',q)
    tile=300;sheet=Image.new('RGB',(3*tile+32,3*(tile+32)+64),(15,23,35));d=ImageDraw.Draw(sheet);d.text((8,10),'Same input | v0.6 vs v0.7-dev2',font=font(22),fill='white');d.text((8,36),'Actual GLBs | fixed geometry settings | synthetic rear curtain only',font=font(13),fill=(170,190,210))
    for j,v in enumerate(cfg['views']):
        k=v['id'];paths=[folder/'target'/(k+'.png'),selected/(k+'.png'),folder/'refine'/new['selected']['id']/(k+'.png')]
        for i,path in enumerate(paths):
            x=8+i*(tile+8);y=64+j*(tile+32);sheet.paste(Image.open(path).resize((tile,tile),Image.Resampling.LANCZOS),(x,y));d.text((x,y+tile+4),[k+' target',f"v0.6 IoU {old['selected_metrics']['views'][k]['iou']:.4f}",f"dev2 IoU {new['selected']['mask']['views'][k]['iou']:.4f}"][i],font=font(14),fill='white')
    sheet.save(folder/'version-comparison.webp',quality=90);return q

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('folder');a=p.parse_args();print(json.dumps(run(a.folder),indent=2))
