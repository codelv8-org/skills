"""Run v0.5.0 on the retained public synthetic v0.4 strand fixture.
Exact-file CPU preview: neutral shading + nearest alpha mask, NOT target-engine PBR.
"""
import argparse, json, platform, time, shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import hair_ir as hi
import strand_cards as sc
import guide_physics as gp
import root_repair as rr
import strand_preview as sp

ROOT=Path(__file__).resolve().parents[1]

def font(size):
    try:return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',size)
    except OSError:return ImageFont.load_default()

def comparison(master_glb,cards,scalp,out,origin,extent,size=640):
    out=Path(out);out.mkdir(parents=True,exist_ok=False);cards=Path(cards); names=['v04 strands','LOD0','LOD1','LOD2'];files=[Path(master_glb)]+[cards/(n+'.glb') for n in names[1:]];views=[('front',0,0),('side',90,0),('back',180,0),('hero',-34,7)];masks={};renders={}
    for label,file in zip(names,files):
        m=sp.exact_mesh(file);masks[label]={};renders[label]={}
        for key,angle,pitch in views:
            im,ma=sp.render(m,scalp,np.asarray(origin),extent,angle,pitch,size=size);masks[label][key]=np.asarray(ma)>0;renders[label][key]=im;im.save(out/(label.replace(' ','-')+'-'+key+'.webp'),quality=86)
    stats={}
    for label in names[1:]:
        stats[label]={}
        for k,_,_ in views:
            a=masks[names[0]][k];b=masks[label][k];u=(a|b).sum();stats[label][k]={'mask_iou':float((a&b).sum()/max(1,u)),'area_ratio':float(b.sum()/max(1,a.sum())),'strand_pixels':int(a.sum()),'card_pixels':int(b.sum())}
    # Distinct dimensions, same view projection within each row.
    tile=300;gap=12;left=18;top=114;w=4*tile+3*gap+2*left;h=top+4*(tile+30)+18;board=Image.new('RGB',(w,h),(15,23,35));d=ImageDraw.Draw(board)
    d.text((left,14),'Strand master to card LODs',font=font(30),fill=(240,244,249));d.text((left,52),'Actual GLB rasterizations | matched camera, proxy and lighting | alpha mask only',font=font(17),fill=(167,187,210))
    report=hi.load(cards/'card-lod-report.json');lbl=['v0.4 · strands']+[f"{q['id']} · {q['triangles']:,} tris" for q in report['lods']]
    for i,s in enumerate(lbl):d.text((left+i*(tile+gap),85),s,font=font(19),fill=(215,229,247))
    for j,(k,_,_) in enumerate(views):
        y=top+j*(tile+30)
        for i,label in enumerate(names):
            x=left+i*(tile+gap);board.paste(renders[label][k].resize((tile,tile),Image.Resampling.LANCZOS),(x,y));text=k.upper() if i==0 else f"{k.upper()}  IoU {stats[label][k]['mask_iou']:.3f}";d.text((x+8,y+tile+5),text,font=font(13),fill=(174,191,211))
    board.save(out/'version-lod-comparison.webp',quality=90);hi.dump(out/'mask-comparison.json',{'scope':'visible hair pixel mask against v0.4 strand mesh, not input reference, no PBR or target-engine validation','origin_m':list(origin),'extent_m':extent,'size_px':size,'threshold':'90/255 (approximately 0.35)','views':stats,'status':'REVIEW_REQUIRED'});return stats

def atlas_board(cards,out):
    cards=Path(cards);out=Path(out);a=Image.open(cards/'basecolor-alpha.png').convert('RGBA');n=Image.open(cards/'normal.png').convert('RGB');alpha=Image.open(cards/'alpha.png').convert('L');mw=340;mh=360;im=Image.new('RGB',(3*mw+48,mh+104),(15,23,35));d=ImageDraw.Draw(im);d.text((16,14),'Actual projected strand swatches',font=font(27),fill=(240,244,249));d.text((16,48),'Coverage and local cylinder normals from the source centerlines/radii',font=font(15),fill=(167,187,210))
    for i,(title,src) in enumerate([('Base color + alpha',a),('Opacity coverage',alpha),('Local surface normal',n)]):
        x=16+i*(mw+8);d.text((x,78),title,font=font(17),fill=(217,230,247));src.thumbnail((mw,mh),Image.Resampling.LANCZOS);bg=Image.new('RGB',(mw,mh),(33,43,57));p=((mw-src.width)//2,(mh-src.height)//2);bg.paste(src,p,src if src.mode=='RGBA' else None);im.paste(bg,(x,104))
    im.save(out,quality=88)

def motion_board(motion,report,out):
    with np.load(motion,allow_pickle=False) as f:p=np.asarray(f['points_m']);pins=np.asarray(f['pinned'])
    w,h=330,380;im=Image.new('RGB',(3*w+48,h+95),(15,23,35));d=ImageDraw.Draw(im);d.text((16,14),'Guide-proxy motion | actual solver positions',font=font(25),fill=(240,244,249));d.text((16,50),'Side projection (Y/Z) · root/tie pins in orange · not dense hair simulation',font=font(14),fill=(167,187,210));lo=p[:,:,:,[1,2]].min(axis=(0,1,2));hi_=p[:,:,:,[1,2]].max(axis=(0,1,2));scale=min((w-40)/max(1e-6,hi_[0]-lo[0]),(h-40)/max(1e-6,hi_[1]-lo[1]));
    for i,k in enumerate([0,len(p)//2,len(p)-1]):
        x0=16+i*(w+8);y0=88;d.rounded_rectangle((x0,y0,x0+w,y0+h-10),radius=8,fill=(25,35,50));d.text((x0+12,y0+8),f"t = {k*report['dt_s']:.3f} s",font=font(15),fill=(218,232,248))
        for j,guide in enumerate(p[k]):
            q=(guide[:,[1,2]]-lo)*scale;xy=[(x0+20+float(a),y0+h-22-float(b)) for a,b in q];d.line(xy,fill=(136,175,222),width=1)
            for a,b in np.asarray(xy)[pins[j]]:d.ellipse((a-2,b-2,a+2,b+2),fill=(239,169,93))
    im.save(out,quality=90)

def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False);old=ROOT/'examples/native-strands';ip=old/'fitted.hairir.json';scalp=old/'inputs/scalp.json';master=old/'v04';cs=hi.load(ROOT/'templates/card-lod-settings.example.json');ps=hi.load(ROOT/'templates/guide-physics-settings.example.json');hi.dump(out/'card-settings.json',cs);hi.dump(out/'physics-settings.json',ps);t=time.perf_counter();card=sc.execute(ip,scalp,master,out/'cards',cs);physics=gp.execute(ip,scalp,out/'physics-settings.json',out/'physics');stats=comparison(master/'strands.glb',out/'cards',scalp,out/'preview',[0,.025,.09],.43,640);atlas_board(out/'cards',out/'atlas.webp');motion_board(out/'physics/guide-motion.npz',physics,out/'motion.webp')
    ir=hi.load(ip);mesh=hi.load(scalp);f=np.asarray(mesh['triangles']);v=np.asarray(mesh['vertices_m']);occupied={g['root_binding']['triangle'] for g in ir['guides']};g=ir['guides'][0];tr=g['root_binding']['triangle'];candidates=[i for i,tri in enumerate(f) if i not in occupied and len(set(tri)&set(f[tr]))>=2];target=min(candidates,key=lambda i:np.linalg.norm(v[f[i]].mean(axis=0)-np.asarray(g['points_m'][0])));patch={'schema_version':'0.5.0','approved':True,'basis':'synthetic reviewed adjacent face, controlled diagnostic only','scalp_sha256':hi.digest(scalp),'approved_triangles_by_region':{'curtain':sorted(occupied|{target})},'operations':[{'op':'clone','guide_id':g['id'],'new_id':'root-repair-diagnostic','triangle':target,'barycentric':[1/3,1/3,1/3],'max_shift_m':.04,'blend_fraction':.25}]};hi.dump(out/'reviewed-root-patch.json',patch);patched,r=rr.apply(ir,scalp,patch);hi.dump(out/'patched.hairir.json',patched);hi.dump(out/'root-repair-report.json',r)
    ev={'skill_version':'0.5.0','scope':'same retained synthetic 14-guide/280-fiber fixture; offline diagnostic, not reference or game-ready certification','environment':{'python':platform.python_version(),'numpy':np.__version__,'mode':'AI Chat hosted CPU Python'},'source_master_sha256':hi.digest(master/'strands.glb'),'source_strand_count':280,'source_triangles':53760,'cards':card,'guide_proxy':physics,'mask_comparison':stats,'reviewed_root_patch':{'status':r['status'],'occupied_before':r['before']['regions'][0]['occupied_triangles'],'occupied_after':r['after']['regions'][0]['occupied_triangles'],'target_faces':r['after']['regions'][0]['approved_face_count'],'visual_review':'REQUIRED'},'native_DCC':'BLOCKED','independent_AI_Agent':'NOT_TESTED','reference_match':'NOT_TESTED','engine_performance':'NOT_TESTED','production_ready':False,'elapsed_seconds':round(time.perf_counter()-t,3)};hi.dump(out/'qa_evidence.json',ev);return ev

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output');a=p.parse_args();print(json.dumps(run(a.output),indent=2))
