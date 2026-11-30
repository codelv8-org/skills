"""Bounded actual Cycles material trials on a fixed tail; photo appearance, not recovered BRDF."""
import argparse, json, shutil
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import binary_erosion
import hair_ir as hi
import photo_flow as pf
import photo_tail_native as native


def rgba(path):
    with Image.open(path) as im:return np.asarray(im.convert('RGBA'))


def quantiles(photo,render,roi):
    n=int(roi.sum());ok=roi&(render[...,3]>=240);count=int(ok.sum());pf.require(n>=256 and count>=256,'insufficient color support');a=np.quantile(photo[ok], [.1,.5,.9],axis=0);b=np.quantile(render[...,:3][ok],[.1,.5,.9],axis=0);return {'pixels':count,'coverage':count/n,'reference_quantiles':a.tolist(),'render_quantiles':b.tolist(),'rgb_quantile_mae':float(np.abs(a-b).mean())}


def compare(photo,base,new,roi):
    a=base[...,3]>12;b=new[...,3]>12;common=roi&(base[...,3]>=240)&(new[...,3]>=240);pf.require(common.sum()>=256,'insufficient common support');return {'baseline':quantiles(photo,base,common),'candidate':quantiles(photo,new,common),'retained':float(common.sum()/max(1,(roi&(base[...,3]>=240)).sum())),'mask_iou':float((a&b).sum()/(a|b).sum())}


def gain(row):return row['baseline']['rgb_quantile_mae']-row['candidate']['rgb_quantile_mae']


def guard(row):return row['retained']>=.98 and row['mask_iou']>=.995


# Fixed trial list, no holdout-driven parameter search. RGB values are shader inputs, not measured pigment.
TRIALS=[('dark',(.003,.0015,.0008),.30,.30),('deeper',(.0003,.00015,.00008),.30,.30),('dark-rough',(.003,.0015,.0008),.65,.55),('deeper-rough',(.0003,.00015,.00008),.65,.55)]


def run(photo,annotation,source,out):
    import bpy
    from mathutils import Vector
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False);source=Path(source);rgb=pf.load_photo(photo);c=hi.load(annotation);train,hold,fit,trace=pf.split(c);train_roi=binary_erosion(fit,iterations=12)&train;hold_roi=binary_erosion(trace,iterations=12)&hold
    native.main(source,annotation,out/'baseline');base_path=out/'baseline/tail.blend';base=rgba(out/'baseline/rear.png');bpy.ops.wm.open_mainfile(filepath=str(base_path));scene=bpy.context.scene;obj=bpy.data.objects['PhotoTail'];bs=next(n for n in obj.data.materials[0].node_tree.nodes if n.bl_idname=='ShaderNodeBsdfHairPrincipled');pf.require(all(s in bs.inputs for s in ('Color','Roughness','Radial Roughness')),'expected Chiang shader sockets absent');n=len(obj.data.curves);points=np.empty(len(obj.data.attributes['position'].data)*3,np.float32);obj.data.attributes['position'].data.foreach_get('vector',points);radii=np.empty(len(obj.data.attributes['radius'].data),np.float32);obj.data.attributes['radius'].data.foreach_get('value',radii);params={'color':list(bs.inputs['Color'].default_value)[:3],'roughness':float(bs.inputs['Roughness'].default_value),'radial_roughness':float(bs.inputs['Radial Roughness'].default_value)};trials=[];best=None;bestgain=3.
    for name,color,rough,radial in TRIALS:
        folder=out/name;folder.mkdir();bs.inputs['Color'].default_value=(*color,1);bs.inputs['Roughness'].default_value=rough;bs.inputs['Radial Roughness'].default_value=radial;scene.render.filepath=str(folder/'rear.png');bpy.ops.render.render(write_still=True);row=compare(rgb,base,rgba(folder/'rear.png'),train_roi);trial={'name':name,'color':list(color),'roughness':rough,'radial_roughness':radial,'train':row,'train_gain':gain(row),'training_gate':guard(row),'render_sha256':hi.digest(folder/'rear.png')};trials.append(trial)
        if guard(row) and gain(row)>bestgain:bestgain=gain(row);best=trial
    audit=compare(rgb,base,rgba(out/best['name']/'rear.png') if best else base,hold_roi);accept=bool(best and guard(audit) and gain(audit)>=3.);folder=out/'selected';folder.mkdir();chosen=best['name'] if accept else 'baseline';final=best if accept else params;bs.inputs['Color'].default_value=(*final['color'],1);bs.inputs['Roughness'].default_value=final['roughness'];bs.inputs['Radial Roughness'].default_value=final['radial_roughness'];shutil.copy2(out/chosen/'rear.png',folder/'rear.png');scene.render.filepath=str(folder/'rear.png');path=folder/'tail.blend';bpy.ops.wm.save_as_mainfile(filepath=str(path));bpy.ops.wm.open_mainfile(filepath=str(path));obj=bpy.data.objects['PhotoTail'];q=np.empty_like(points);obj.data.attributes['position'].data.foreach_get('vector',q);r=np.empty_like(radii);obj.data.attributes['radius'].data.foreach_get('value',r);pf.require(len(obj.data.curves)==n and np.array_equal(q,points) and np.array_equal(r,radii),'material selection changed geometry');scene=bpy.context.scene;cam=bpy.data.objects['Camera'];s=c['assumed_m_per_px'];center=Vector(((265-320)*s,c['assumed_posterior_m'],(264-560)*s));a,b=np.radians([140,10]);cam.location=center+Vector((np.sin(a)*np.cos(b),-np.cos(a)*np.cos(b),np.sin(b)))*.9;cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(folder/'inferred-oblique.png');bpy.ops.render.render(write_still=True)
    report={'scope':'same assumed camera and fixed studio lights, display RGB quantiles against uncalibrated photo; not physical melanin/roughness recovery','blender':bpy.app.version_string,'source_npz_sha256':hi.digest(source/'curves.npz'),'source_glb_sha256':hi.digest(source/'tail.glb'),'photo_crop_sha256':hi.digest(photo),'baseline_parameters':params,'trials':trials,'training_choice':best['name'] if best else 'baseline','holdout_audit':audit,'holdout_gain':gain(audit),'selected':chosen,'selected_parameters':{k:final[k] for k in ('color','roughness','radial_roughness')},'decision':'ACCEPT_SCOPED_APPEARANCE' if accept else 'ROLLBACK','geometry_exact_after_reopen':True,'curves':n,'points':len(points)//3,'blend_sha256':hi.digest(path),'rear_render_sha256':hi.digest(folder/'rear.png'),'oblique_render_sha256':hi.digest(folder/'inferred-oblique.png'),'visual_gate':'REVIEW_REQUIRED','physical_material':'NOT_IDENTIFIABLE_FROM_ONE_UNCALIBRATED_PHOTO'};hi.dump(out/'material-report.json',report);return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('photo_crop');p.add_argument('annotation');p.add_argument('source');p.add_argument('out');a=p.parse_args();print(json.dumps(run(a.photo_crop,a.annotation,a.source,a.out),indent=2))
