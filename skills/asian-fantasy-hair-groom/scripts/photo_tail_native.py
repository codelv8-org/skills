"""Native editable tail-only curves from exact NPZ, not scalp or live tie reconstruction."""
import argparse, json, traceback
from pathlib import Path
import numpy as np
import hair_ir as hi
import photo_tail_fit as pt


def main(source,annotation,out):
    import bpy
    from mathutils import Vector
    source=Path(source);out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False);c=hi.load(annotation);pt.validate(c);report={'status':'FAIL','scope':'tail-only native rest; no scalp binding, native tie rig or calibrated camera','blender':bpy.app.version_string,'npz_sha256':hi.digest(source/'curves.npz'),'glb_sha256':hi.digest(source/'tail.glb')}
    try:
        data=np.load(source/'curves.npz',allow_pickle=False);p=data['points_m'];r=data['radius_m'];n,k,_=p.shape;pt.require(n==pt.N and k==pt.K and p.shape==(n,k,3) and r.shape==(n,k) and np.isfinite(p).all() and np.all(r>0),'invalid arrays');bpy.ops.wm.read_factory_settings(use_empty=True);scene=bpy.context.scene;curves=bpy.data.hair_curves.new('PhotoTail');curves.add_curves([k]*n);curves.set_types(type='POLY',indices=list(range(n)));curves.attributes['position'].data.foreach_set('vector',p.astype(np.float32).ravel());curves.attributes.new('radius','FLOAT','POINT').data.foreach_set('value',r.astype(np.float32).ravel());obj=bpy.data.objects.new('PhotoTail',curves);scene.collection.objects.link(obj);obj['source_npz_sha256']=report['npz_sha256'];obj['depth_status']='INFERRED_PRIOR_NOT_OBSERVED';obj['scalp_attachment']='NOT_AVAILABLE'
        mat=bpy.data.materials.new('Dark hair diagnostic');mat.use_nodes=True;nodes=mat.node_tree.nodes;nodes.clear();bs=nodes.new('ShaderNodeBsdfHairPrincipled');bs.parametrization='COLOR';bs.inputs['Color'].default_value=(.035,.018,.010,1);mat.node_tree.links.new(bs.outputs[0],nodes.new('ShaderNodeOutputMaterial').inputs['Surface']);curves.materials.append(mat)
        scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=16;scene.cycles.use_denoising=True;scene.render.resolution_x=640;scene.render.resolution_y=640;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG';scene.render.film_transparent=True;scene.world=bpy.data.worlds.new('Studio');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.25,.25,.25,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.5
        scale=c['assumed_m_per_px'];center=Vector(((265-320)*scale,c['assumed_posterior_m'],(264-560)*scale));cam=bpy.data.objects.new('Camera',bpy.data.cameras.new('Camera'));scene.collection.objects.link(cam);scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=640*scale
        for name,pos,power in [('Key',(.25,.4,.45),30),('Rim',(-.3,-.25,.25),30)]:
            light_data=bpy.data.lights.new(name,'AREA');light_data.energy=power;light_data.shape='DISK';light_data.size=.30;light=bpy.data.objects.new(name,light_data);scene.collection.objects.link(light);light.location=center+Vector(pos);light.rotation_euler=(center-light.location).to_track_quat('-Z','Y').to_euler()
        def camera(a,b):
            a,b=np.radians([a,b]);cam=bpy.data.objects['Camera'];cam.location=center+Vector((np.sin(a)*np.cos(b),-np.cos(a)*np.cos(b),np.sin(b)))*.9;cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
        camera(180,0);path=out/'tail.blend';bpy.ops.wm.save_as_mainfile(filepath=str(path));bpy.ops.wm.open_mainfile(filepath=str(path));curves=bpy.data.objects['PhotoTail'].data;pt.require(len(curves.curves)==n,'curve count mismatch');q=np.empty(p.size,np.float32);curves.attributes['position'].data.foreach_get('vector',q);err=float(np.max(np.abs(q.reshape(p.shape)-p)));pt.require(err<1e-6,'native positions changed');scene=bpy.context.scene;renders={}
        for name,a,b in [('rear',180,0),('inferred-oblique',140,10)]:
            camera(a,b);scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True);img=bpy.data.images.load(str(out/(name+'.png')));alpha=np.array(img.pixels[:]).reshape(-1,4)[:,3];pt.require(np.count_nonzero(alpha>.05)>100,'empty render');renders[name]={'sha256':hi.digest(out/(name+'.png')),'visible_pixels':int(np.count_nonzero(alpha>.05))}
        report.update(status='PASS_SCOPED_NATIVE_REST',curves=n,points=n*k,reopen_max_coordinate_error_m=err,blend_sha256=hi.digest(path),renders=renders,visual_gate='REVIEW_REQUIRED',native_tie='NOT_TESTED')
    except Exception as e:
        report.update(error=str(e),traceback=traceback.format_exc());raise
    finally:hi.dump(out/'native-report.json',report)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source');p.add_argument('annotation');p.add_argument('out');a=p.parse_args();main(a.source,a.annotation,a.out)
