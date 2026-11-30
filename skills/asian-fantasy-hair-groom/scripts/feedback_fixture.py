"""Matched synthetic exact-GLB target and bounded guide search + equal-budget LOD comparison."""
import argparse, json, time, platform, shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
import hair_ir as hi
import strand_preview as sp
import strand_cards as sc
import visual_feedback as vf
from game_fixture import font

def select_lods(uniform,adaptive,report,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False);selected={}
    for lod,r in report['lods'].items():
        folder=Path(adaptive if r['selection']=='adaptive' else uniform);path=folder/(lod+'.glb');dest=out/path.name;shutil.copy2(path,dest);selected[lod]={'source':r['selection'],'sha256':hi.digest(dest),'source_sha256':hi.digest(path),'visual_approval':'REVIEW_REQUIRED'}
        assert selected[lod]['sha256']==selected[lod]['source_sha256']
    hi.dump(out/'selection.json',{'scope':'offline same-master mask selection; no game certification','lods':selected});return selected


ROOT=Path(__file__).resolve().parents[1]
VIEWS=[('front',0,0),('side',90,0),('back',180,0),('hero',-34,7)]

def lod_compare(master,uniform,adaptive,scalp,out,origin,extent,size=480):
    out=Path(out);out.mkdir(parents=True,exist_ok=False);files=[('strand',Path(master))]+[(f'{label}-{lod}',Path(folder)/(lod+'.glb')) for lod in ('LOD0','LOD1','LOD2') for label,folder in [('uniform',uniform),('adaptive',adaptive)]];masks={};ims={}
    for name,path in files:
        mesh=sp.exact_mesh(path);masks[name]={};ims[name]={}
        for key,a,p in VIEWS:
            im,ma=sp.render(mesh,scalp,np.array(origin),extent,a,p,size=size);masks[name][key]=np.asarray(ma)>0;ims[name][key]=im
            im.save(out/(name+'-'+key+'.webp'),quality=85)
    stats={};tile=232;gap=10;w=3*tile+4*gap;h=118+len(VIEWS)*(tile+27)+10
    for lod in ('LOD0','LOD1','LOD2'):
        q={};base=Image.new('RGB',(w,h),(16,24,37));d=ImageDraw.Draw(base);d.text((gap,13),f'{lod}  |  Equal-budget comparison',font=font(25),fill=(245,247,249));d.text((gap,46),'Actual GLB previews | same cameras and alpha sampling',font=font(13),fill=(170,190,215));labs=['Strand target','v0.5 uniform','v0.6 adaptive']
        for i,l in enumerate(labs):d.text((gap+i*(tile+gap),86),l,font=font(17),fill=(226,233,243))
        for j,(k,_,_) in enumerate(VIEWS):
            target=masks['strand'][k];q[k]={}
            for i,name in enumerate(('strand','uniform-'+lod,'adaptive-'+lod)):
                b=masks[name][k];score=float((target&b).sum()/max(1,(target|b).sum()));x=gap+i*(tile+gap);y=118+j*(tile+27);base.paste(ims[name][k].resize((tile,tile),Image.Resampling.LANCZOS),(x,y));d.text((x+5,y+tile+4),k.upper() if i==0 else f'IoU {score:.3f}',font=font(14),fill=(190,205,223));
                if i:q[k][name.split('-')[0]]=score
        old=np.array([x['uniform'] for x in q.values()]);new=np.array([x['adaptive'] for x in q.values()]);
        stats[lod]={'views':q,'uniform_mean_iou':float(old.mean()),'adaptive_mean_iou':float(new.mean()),'min_view_delta':float((new-old).min()),'selection':'adaptive' if new.mean()>old.mean()+.001 and (new-old).min()>=-.01 else 'uniform','visual_approval':'REVIEW_REQUIRED'};base.save(out/(lod+'-comparison.webp'),quality=88)
    report={'scope':'same exact strand master, same proxy and orthographic cameras, offline alpha mask only; not blueprint likeness','size_px':size,'origin_m':list(origin),'extent_m':extent,'lods':stats};hi.dump(out/'lod-visual-report.json',report);return report


def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False);ref=ROOT/'examples/native-strands';game=ROOT/'examples/game-lod';scalp=ref/'inputs/scalp.json';ip=ref/'fitted.hairir.json';master=ref/'v04';s=ref/'strand-settings.json';t=time.perf_counter();target=out/'target';target.mkdir();origin=[0,.025,.09];extent=.43;size=320;mesh=sp.exact_mesh(master/'strands.glb');views=[]
    for key,a,p in VIEWS:
        im,ma=sp.render(mesh,scalp,np.array(origin),extent,a,p,size=size);im.save(target/(key+'.webp'),quality=85);ma.save(target/(key+'-mask.png'));views.append({'id':key,'angle_deg':a,'pitch_deg':p,'mask':'target/'+key+'-mask.png','mask_sha256':hi.digest(target/(key+'-mask.png')),'reviewed':True,'confidence':1.,'basis':'synthetic exact matched orthographic render with same proxy'})
    ir=hi.load(ip);perturbed=vf.deform(ir,ir,'curtain',0,.018,.025,.2);hi.dump(out/'perturbed.hairir.json',perturbed);cfg={'schema_version':'0.6.0','approved':True,'camera_verified':True,'basis':'synthetic known exact target; deliberately shifted guide baseline, not real photo recovery','source_hairir_sha256':hi.digest(out/'perturbed.hairir.json'),'scalp_sha256':hi.digest(scalp),'target_glb_sha256':hi.digest(master/'strands.glb'),'mask_semantics':'visible_hair_with_same_proxy','origin_m':origin,'extent_m':extent,'size_px':size,'head_height_px':.2/extent*size,'views':views,'approved_regions':['curtain'],'axes':[0,1],'steps_m':[.02,.01,.005],'max_candidates':12,'max_displacement_m':.025,'max_length_relative_change':.15,'min_gain':.001,'per_view_iou_drop_limit':.015,'target_min_iou':.9,'target_max_p95_head_fraction':.035};hi.dump(out/'feedback-contract.json',cfg);r=vf.execute(out/'perturbed.hairir.json',scalp,s,out/'feedback-contract.json',out/'feedback');
    settings=hi.load(game/'card-settings.json');settings['segment_allocation']='adaptive';hi.dump(out/'adaptive-settings.json',settings);c=sc.execute(ip,scalp,master,out/'adaptive',settings);comp=lod_compare(master/'strands.glb',game/'cards',out/'adaptive',scalp,out/'lod-preview',origin,extent,480);select_lods(game/'cards',out/'adaptive',comp,out/'selected-lods')
    selected=r['selected'];tile=220;gap=10;board=Image.new('RGB',(4*tile+5*gap,110+3*(tile+26)),(15,23,35));d=ImageDraw.Draw(board);d.text((gap,12),'Bounded render feedback  |  synthetic recovery',font=font(24),fill=(240,245,249));d.text((gap,44),'Exact GLB renders; edited root-to-tip offsets; not a real hairstyle benchmark',font=font(13),fill=(173,192,213));labels=['Target','Perturbed baseline','Selected candidate','Residual: missing / excess']
    for i,l in enumerate(labels):d.text((gap+i*(tile+gap),81),l,font=font(14),fill=(227,235,243))
    for j,k in enumerate(('front','side','hero')):
        paths=[target/(k+'.webp'),out/'feedback/baseline'/(k+'.webp'),out/'feedback'/selected/(k+'.webp'),out/'feedback'/selected/(k+'-residual.png')]
        for i,p in enumerate(paths):x=gap+i*(tile+gap);y=110+j*(tile+26);board.paste(Image.open(p).convert('RGB').resize((tile,tile),Image.Resampling.LANCZOS),(x,y));d.text((x+4,y+tile+4),k.upper() if i==0 else (f"IoU {r['baseline']['views'][k]['iou']:.3f}" if i==1 else f"IoU {r['selected_metrics']['views'][k]['iou']:.3f}" if i==2 else 'orange / blue'),font=font(13),fill=(180,198,220))
    board.save(out/'feedback-comparison.webp',quality=89)
    q={'skill_version':'0.6.0','scope':'synthetic perturbed-guide recovery and independent same-master LOD allocation; no real-reference or engine certification','mode':'AI Chat hosted CPU Python','environment':{'python':platform.python_version(),'numpy':np.__version__},'feedback':{'candidate_count':r['candidate_count'],'selected':selected,'baseline_score':r['baseline']['score'],'selected_score':r['selected_metrics']['score'],'baseline_min_iou':r['baseline']['min_iou'],'selected_min_iou':r['selected_metrics']['min_iou'],'target_mask_gate':r['target_mask_gate'],'human_visual_approval':'REQUIRED'},'adaptive_card_lods':c['lods'],'lod_visual':comp,'native_DCC':'NOT_TESTED','independent_AI_Agent':'NOT_TESTED','reference_match':'NOT_TESTED','engine_performance':'NOT_TESTED','production_ready':False,'elapsed_seconds':round(time.perf_counter()-t,3)};hi.dump(out/'qa_evidence.json',q);return q

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output');a=p.parse_args();q=run(a.output);print(json.dumps(q['feedback'],indent=2));print(json.dumps(q['lod_visual'],indent=2))
