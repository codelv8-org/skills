"""Close the existing silver-highlight defect on an exact native rest asset.
Art-directed studio objective only: not a physical material or reference match.
"""
import argparse, json, shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
import hair_ir as hi

BASE_SHA='ce2aaf3291c45b91e897fc07f35e8eb9f8c140b79113978e5a447eb56738f2b6'
FIT=('rear','hero')
AUDIT=('front','side')
VIEWS={'front':(0,0),'side':(90,0),'rear':(180,0),'hero':(145,18)}
# Bound the predeclared search; suppressing Huang reflection is an artistic control.
TRIALS={
    'chiang-melanin':('CHIANG','MELANIN',{'Melanin':.95,'Melanin Redness':.05,'Roughness':.45,'Radial Roughness':.45,'IOR':1.55,'Coat':0.}),
    'huang-melanin':('HUANG','MELANIN',{'Melanin':.95,'Melanin Redness':.05,'Roughness':.45,'IOR':1.55,'Aspect Ratio':.9,'Reflection':1.,'Transmission':1.,'Secondary Reflection':1.}),
    'huang-soft-reflection':('HUANG','COLOR',{'Color':(.003,.0015,.0008,1.),'Roughness':.48,'IOR':1.55,'Aspect Ratio':.9,'Reflection':.35,'Transmission':1.,'Secondary Reflection':1.}),
    'huang-low-reflection':('HUANG','COLOR',{'Color':(.006,.003,.0015,1.),'Roughness':.52,'IOR':1.55,'Aspect Ratio':.9,'Reflection':.15,'Transmission':1.,'Secondary Reflection':1.}),
}


def require(ok,msg):
    if not ok: raise ValueError(msg)


def rgba(path):
    with Image.open(path) as im:return np.array(im.convert('RGBA'))


def measure(base,new):
    require(base.shape==new.shape and base.ndim==3 and base.shape[-1]==4 and base.dtype==new.dtype==np.uint8,'invalid paired RGBA')
    a=base[...,3]>=240;b=new[...,3]>=240;common=a&b;u=(a|b).sum();require(common.sum()>=256 and u>0,'insufficient opaque hair support');w=np.array([.2126,.7152,.0722]);x=base[common,:3]@w;y=new[common,:3]@w
    def quant(z):return dict(zip(('p10','p50','p90','p99'),np.percentile(z,[10,50,90,99]).tolist()))
    return {'pixels':int(common.sum()),'opaque_iou':float(common.sum()/u),'retained':float(common.sum()/a.sum()),'baseline':quant(x),'candidate':quant(y)}


def guard(row):
    a,b=row['baseline'],row['candidate'];return bool(row['opaque_iou']>=.985 and row['retained']>=.985 and b['p90']<=a['p90']-5 and b['p50']<=a['p50'] and b['p50']>=12 and b['p90']-b['p10']>=10)


def select(rows):
    require(set(rows)==set(TRIALS),'fixed trial list required');best=None;score=5.
    for name in TRIALS:
        v=rows[name];require(set(v)==set(FIT),'training-only score required');gain=float(np.mean([r['baseline']['p90']-r['candidate']['p90'] for r in v.values()]))
        if all(guard(r) for r in v.values()) and gain>score:best,score=name,gain
    return best


def run(source,out):
    import bpy
    from mathutils import Vector
    source=Path(source).resolve();out=Path(out).resolve();require(hi.digest(source)==BASE_SHA,'exact prior blend required');out.mkdir(parents=True,exist_ok=False)
    def load():
        bpy.ops.wm.open_mainfile(filepath=str(source),use_scripts=False);scene=bpy.context.scene;hair=bpy.data.objects['HalfUpRenderLayer'];scalp=bpy.data.objects['VerifiedScalp'];require(scene.render.engine=='CYCLES' and len(hair.data.curves)==6144,'prior scene mismatch');return scene,hair,scalp
    def snapshot(hair):
        attrs={}
        for key,prop,n,dtype in [('position','vector',3,np.float32),('radius','value',1,np.float32),('surface_uv_coordinate','vector',2,np.float32),('tie_knot_index','value',1,np.int32),('source_guide_index','value',1,np.int32)]:
            a=hair.data.attributes[key].data;q=np.empty(len(a)*n,dtype);a.foreach_get(prop,q);attrs[key]=q
        return attrs
    scene,hair,scalp=load();original=snapshot(hair);orig_surface=hair.data.surface.name;orig_uv=hair.data.surface_uv_map
    def shader(hair):return next(n for n in hair.data.materials[0].node_tree.nodes if n.bl_idname=='ShaderNodeBsdfHairPrincipled')
    original_model=shader(hair).model
    def configure(hair,name):
        if name=='baseline':return
        model,mode,params=TRIALS[name];bs=shader(hair);bs.model=model;bs.parametrization=mode
        for key,val in params.items():
            require(key in bs.inputs,'missing shader socket: '+key);bs.inputs[key].default_value=val
        for key,val in [('Random Roughness',.08),('Random Color',.03)]:
            if key in bs.inputs:bs.inputs[key].default_value=val
    def render(name,views,diagnostic):
        scene,hair,scalp=load();configure(hair,name);folder=out/name;folder.mkdir(exist_ok=True)
        if diagnostic:
            mat=bpy.data.materials.new('Hair isolation holdout');mat.use_nodes=True;nodes=mat.node_tree.nodes;nodes.clear();mat.node_tree.links.new(nodes.new('ShaderNodeHoldout').outputs[0],nodes.new('ShaderNodeOutputMaterial').inputs['Surface']);scalp.data.materials.clear();scalp.data.materials.append(mat);scene.render.film_transparent=True
        scene.render.image_settings.color_mode='RGBA';center=Vector((0,.025,.04));cam=scene.camera
        for key in views:
            a,b=np.radians(VIEWS[key]);cam.location=center+Vector((np.sin(a)*np.cos(b),-np.cos(a)*np.cos(b),np.sin(b)))*.7;cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(folder/(key+('-isolated' if diagnostic else '')+'.png'));bpy.ops.render.render(write_still=True)
        return folder
    base=render('baseline',FIT+AUDIT,True);rows={}
    for name in TRIALS:
        folder=render(name,FIT,True);rows[name]={k:measure(rgba(base/(k+'-isolated.png')),rgba(folder/(k+'-isolated.png'))) for k in FIT}
    chosen=select(rows);audit={}
    if chosen:
        folder=render(chosen,AUDIT,True);audit={k:measure(rgba(base/(k+'-isolated.png')),rgba(folder/(k+'-isolated.png'))) for k in AUDIT}
    accepted=bool(chosen and all(guard(x) for x in audit.values()));selected=chosen if accepted else 'baseline';render('baseline',VIEWS,False)
    if accepted:render(selected,VIEWS,False)
    final=out/'selected';final.mkdir();scene,hair,scalp=load();configure(hair,selected);path=final/'half-up.blend';bpy.ops.wm.save_as_mainfile(filepath=str(path));bpy.ops.wm.open_mainfile(filepath=str(path),use_scripts=False);h=bpy.data.objects['HalfUpRenderLayer'];got=snapshot(h);require(len(h.data.curves)==6144 and h.data.surface.name==orig_surface and h.data.surface_uv_map==orig_uv and all(np.array_equal(v,got[k]) for k,v in original.items()),'geometry or binding changed')
    sheet=Image.new('RGB',(4*260+32,2*284+50),(16,23,35));draw=ImageDraw.Draw(sheet);draw.text((8,8),'Exact native 6144 curves | same studio and camera | artistic highlight guard',fill='white');draw.text((8,26),'Baseline / selected; not calibrated physical material or likeness',fill=(180,195,210))
    for i,name in enumerate(('baseline',selected)):
        for j,key in enumerate(VIEWS):
            img=out/name/(key+'.png');x=8+j*268;y=48+i*284;sheet.paste(Image.open(img).convert('RGB').resize((260,260),Image.Resampling.LANCZOS),(x,y));draw.text((x,y+262),name+' / '+key,fill='white')
            if i:shutil.copy2(img,final/img.name)
    sheet.save(out/'comparison.webp',quality=92);report={'scope':'fixed-scene art-directed visible hair luminance; no physical BRDF, reference match or human visual approval','source_sha256':BASE_SHA,'blender':bpy.app.version_string,'baseline_model':original_model,'trials':rows,'trial_parameters':TRIALS,'training_choice':chosen or 'baseline','holdout_audit':audit,'selected':selected,'decision':'ACCEPT_SCOPED_HIGHLIGHT_REPAIR' if accepted else 'ROLLBACK','exact_geometry_attributes_after_reopen':True,'curves':6144,'points':221184,'blend_sha256':hi.digest(path),'comparison_sha256':hi.digest(out/'comparison.webp'),'visual_gate':'REVIEW_REQUIRED'};hi.dump(out/'report.json',report);return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source');p.add_argument('out');a=p.parse_args();print(json.dumps(run(a.source,a.out),indent=2))
