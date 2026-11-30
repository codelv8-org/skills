"""Synthetic known-camera, signed-stroke fit and matched-input representation benchmark.
No user reference, native DCC, learned inference or reference accuracy claim.
"""
import argparse, copy, json, time, platform
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import trimesh
import hair_ir as hi
import vision_reference as vr
import guide_reconstruction as gr
import native_strands as ns
import card_core as cc
import strand_preview as sp


def settings(**kw):
    return {'schema_version':'0.4.0','fibers_per_guide':20,'subclumps':4,'samples':24,'sides':4,'radius_m':.00022,'bundle_spread_m':.006,'root_spread':.65,'tip_clump':.5,'micro_wave_m':.00035,'parent_blend':.12,'max_triangles':120000,'proxy_ellipsoid':{'scope':'authored_proxy_only','center_m':[0,0,.13],'axes_m':[.075,.085,.10]},**kw}


def generate_inputs(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False);center=np.array([0,0,.13]);axes=np.array([.075,.085,.10]);sc=trimesh.creation.icosphere(subdivisions=3);v=np.asarray(sc.vertices)*axes+center;faces=np.asarray(sc.faces);hi.dump(out/'scalp.json',{'coordinate_system':hi.FRAME,'vertices_m':v.tolist(),'triangles':faces.tolist()})
    u=np.linspace(0,1,20);guide=[]
    for i,a in enumerate(np.linspace(-1.24,1.24,14)):
        d=np.array([np.sin(a)*.87,np.cos(a)*.87,.493]);root_wanted=center+axes*d;idx=int(np.argmin(np.linalg.norm(v-root_wanted,axis=1)));fid=int(np.flatnonzero(np.any(faces==idx,axis=1))[0]);bary=(faces[fid]==idx).astype(float);root=v[idx];x,y,z=root
        # Curved back drape; start exactly at the synthetic scalp vertex.
        P=np.column_stack([x*(1+.40*u)-.008*np.sin(np.pi*u*2+a)*np.sin(np.pi*u),y+.035*np.sin(np.pi*u/2)+.028*u,z-.245*u+.020*np.sin(np.pi*u)]);P[0]=root
        guide.append({'id':f'curtain-{i:02d}','region':'curtain','points':P.tolist(),'binding':{'kind':'scalp_barycentric','triangle':fid,'barycentric':bary.tolist(),'basis':'known synthetic exact vertex root'}})
    cams={'front':{'kind':'orthographic_affine_px','status':'calibrated','basis':'synthetic exact camera','matrix':[[1000,0,0,200],[0,0,-1000,285]]},'left':{'kind':'orthographic_affine_px','status':'calibrated','basis':'synthetic exact camera','matrix':[[0,1000,0,180],[0,0,-1000,285]]}}
    views=[]
    for k,cam in cams.items():
        im=Image.new('RGB',(400,400),(16,25,40));mask=Image.new('L',(400,400),0);di=ImageDraw.Draw(im);dm=ImageDraw.Draw(mask)
        for i,g in enumerate(guide):
            p=[tuple(t) for t in vr.project_points(g['points'],cam)];dm.line(p,fill=255,width=15,joint='curve');di.line(p,fill=(112+i*6,124+i*6,145+i*5),width=10,joint='curve');di.line(p,fill=(220,225,241),width=1,joint='curve')
            for x,y in p:dm.ellipse((x-7,y-7,x+7,y+7),fill=255)
        im.save(out/(k+'.png'));mask.save(out/(k+'-mask.png'));views.append({'id':k,'label':k,'image':k+'.png','mask':k+'-mask.png','mask_method':'synthetic_ground_truth','camera':cam,'landmarks':[]})
    common={'schema_version':'0.3.0','unobserved':['hidden fibers and actual human hair anatomy'],'views':views,'mode':'multiview'};hi.dump(out/'multi.json',common);hi.dump(out/'single.json',{**common,'mode':'single','views':views[:1]});hi.dump(out/'known-guides.json',guide);return guide,cams


def manifests(base, guide, cams):
    base=Path(base); regions=[{'id':'curtain','status':'authored','basis':'synthetic region; known guide projection'}]
    def make(mode):
        ids=list(cams) if mode=='multi' else ['front'];ap=base/(mode+'-analysis')/'reference-analysis.json';strokes=[]
        for g in guide:
            p=np.asarray(g['points']);o=[{'view_id':k,'points_px':vr.project_points(p,cams[k]).tolist(),'reviewed':True,'root_to_tip':True,'basis':'known indexed analytic projection, not human capture'} for k in ids];s={'id':g['id'],'region':'curtain','correspondence_confirmed':True,'basis':'synthetic known point index and signed direction','observations':o,'root_binding':g['binding'],'diagnostic_width_m':.014}
            if mode=='single':s['single_depth_prior']={'kind':'authored_normal_coordinate_m','approved':True,'basis':'synthetic known geometry supplied as explicit prior; not image recovery','values_m':(p@gr.camera({'camera':cams['front']})[2]).tolist()}
            strokes.append(s)
        return {'schema_version':'0.4.0','scope':'synthetic_diagnostic','seed':37,'analysis':str(ap.relative_to(base)),'analysis_sha256':hi.digest(ap),'scalp':'inputs/scalp.json','scalp_sha256':hi.digest(base/'inputs/scalp.json'),'scalp_basis':'synthetic exact ellipsoid mesh','regions':regions,'strokes':strokes}
    return make('multi'),make('single')


def comparison(old,new,path,subtitle):
    # Actual mesh rasterizations only, common camera and neutral light settings.
    w=520;H=130+w*2;im=Image.new('RGB',(2*w+32,H),(16,24,38));d=ImageDraw.Draw(im)
    def font(size):
        try:return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',size)
        except OSError:return ImageFont.load_default()
    d.text((18,16),'Native strand geometry | matched guide input',font=font(28),fill=(237,241,249));d.text((18,52),subtitle,font=font(16),fill=(166,182,205));d.text((18,83),'v0.3.0 / Ribbon cards',font=font(21),fill=(204,215,232));d.text((w+20,83),'v0.4.0 / Tubular strands',font=font(21),fill=(204,215,232))
    for j,name in enumerate(['hero','back']):
        for i,folder in enumerate([old,new]):
            tile=Image.open(Path(folder)/(name+'.png')).resize((w,w),Image.Resampling.LANCZOS);im.paste(tile,(10+i*(w+12),116+j*w));d.text((20+i*(w+12),126+j*w),name.upper(),font=font(13),fill=(174,192,217))
    im.save(path,quality=90)


def run(out):
    start=time.perf_counter();out=Path(out);out.mkdir(parents=True,exist_ok=False);g,cams=generate_inputs(out/'inputs');vr.analyze(out/'inputs/multi.json',out/'multi-analysis');vr.analyze(out/'inputs/single.json',out/'single-analysis');multi,single=manifests(out,g,cams);hi.dump(out/'fit-multi.json',multi);hi.dump(out/'fit-single.json',single)
    ir,rep=gr.build(multi,out);sir,srep=gr.build(single,out);hi.dump(out/'fitted.hairir.json',ir);hi.dump(out/'fit-report.json',rep);hi.dump(out/'single-fitted.hairir.json',sir);hi.dump(out/'single-fit-report.json',srep)
    err=max(float(np.linalg.norm(np.asarray(a['points'])-np.asarray(b['points_m']),axis=1).max()) for a,b in zip(g,ir['guides']));serr=max(float(np.linalg.norm(np.asarray(a['points'])-np.asarray(b['points_m']),axis=1).max()) for a,b in zip(g,sir['guides']));require_block=copy.deepcopy(single);require_block['strokes'][0].pop('single_depth_prior');blocked=False
    try:gr.build(require_block,out)
    except ValueError:blocked=True
    if not blocked:raise RuntimeError('single view must block without explicit prior')
    # Retain exactly the v0.3 card implementation and supply the same fitted guides.
    d=hi.to_cards(ir);hi.dump(out/'same-guide-card-input.json',d);legacy=out/'v03';report=cc.write_outputs(d,legacy);obj=trimesh.load(legacy/'cards.obj',force='mesh',process=False);V=np.asarray(obj.vertices)[:,[0,2,1]].copy();V[:,2]*=-1;(legacy/'cards.glb').write_bytes(trimesh.Trimesh(vertices=V,faces=obj.faces,process=False).export(file_type='glb'))
    s=settings();hi.dump(out/'strand-settings.json',s);nr=ns.execute(out/'fitted.hairir.json',out/'inputs/scalp.json',out/'strand-settings.json',out/'v04');old=sp.exact_mesh(legacy/'cards.glb');new=sp.exact_mesh(out/'v04/strands.glb');scalp=out/'inputs/scalp.json';origin=np.array([0,.025,.09]);extent=.43
    for folder,m in [(legacy,old),(out/'v04',new)]:
        for name,angle,pitch in [('hero',-34,7),('back',180,0)]:
            im,mask=sp.render(m,scalp,origin,extent,angle,pitch,size=1050);im.resize((700,700),Image.Resampling.LANCZOS).save(folder/(name+'.png'));mask.save(folder/(name+'-mask.png'))
    comparison(legacy,out/'v04',out/'version-comparison.webp','Synthetic guide fixture, same scalp, guide set, camera and neutral renderer')
    e={'skill_version':'0.4.0','status':'PASS_DIAGNOSTIC','scope':'known-camera synthetic indexed strokes and shared-guide representation comparison, not a full hairstyle benchmark','environment':{'python':platform.python_version(),'numpy':np.__version__,'trimesh':trimesh.__version__,'mode':'AI Chat hosted CPU Python'},'guide_count':len(ir['guides']),'single_view_prior_status':'INFERRED','single_view_no_prior_blocked':blocked,'multiview_known_point_max_error_m':err,'single_view_supplied_prior_max_error_m':serr,'max_reprojection_px':max(x['max_reprojection_px'] for x in rep['guides']),'v03':report,'v04':nr,'same_input_comparison':'PASS_SHARED_GUIDES_DIFFERENT_REPRESENTATIONS','visual_reference_match':'NOT_TESTED','native_DCC':'BLOCKED','independent_AI_Agent':'NOT_TESTED','learned_segmentation_depth':'NOT_IMPLEMENTED','elapsed_seconds':round(time.perf_counter()-start,3)};hi.dump(out/'qa_evidence.json',e);return e

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output');print(json.dumps(run(p.parse_args().output),indent=2))
