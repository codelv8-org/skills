"""Materialize matched synthetic guide coupons as editable native curves; CPU Cycles QA."""
import argparse
from pathlib import Path
import numpy as np
import hair_ir as hi
import multiview_guides as mv


def run(fixture,out):
    import bpy
    from mathutils import Matrix, Vector
    from bpy_extras.object_utils import world_to_camera_view
    fixture=Path(fixture);out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False);truth=np.load(fixture/'truth-and-corruption.npz',allow_pickle=False);P=truth['true_cameras'];R0=np.array([[900.,0,320],[0,900.,320],[0,0,1.]])
    report={'scope':'synthetic known-camera native rest materialization; detached guide coupon only','blender':bpy.app.version_string,'variants':{},'camera_source_sha256':hi.digest(fixture/'truth-and-corruption.npz'),'visual_gate':'REVIEW_REQUIRED'}
    for name in ('truth','single-view','multiview'):
        src=fixture/name;folder=out/name;folder.mkdir();data=np.load(src/'curves.npz',allow_pickle=False);p=data['points_m'];r=data['radius_m'];mv.require(p.shape==(64,24,3) and r.shape==(64,24) and np.isfinite(p).all() and np.all(np.isfinite(r)&(r>0)),'invalid guide coupon');bpy.ops.wm.read_factory_settings(use_empty=True);scene=bpy.context.scene
        curves=bpy.data.hair_curves.new('GuideCoupon');curves.add_curves([24]*64);curves.set_types(type='POLY',indices=list(range(64)));curves.attributes['position'].data.foreach_set('vector',p.astype(np.float32).ravel());curves.attributes.new('radius','FLOAT','POINT').data.foreach_set('value',r.astype(np.float32).ravel());obj=bpy.data.objects.new('GuideCoupon',curves);scene.collection.objects.link(obj);obj['source_npz_sha256']=hi.digest(src/'curves.npz');obj['scope']='SYNTHETIC_DETACHED_GUIDES'
        mat=bpy.data.materials.new('Matched diagnostic hair');mat.use_nodes=True;nodes=mat.node_tree.nodes;nodes.clear();bs=nodes.new('ShaderNodeBsdfHairPrincipled');bs.parametrization='COLOR';bs.inputs['Color'].default_value=(.035,.018,.01,1);mat.node_tree.links.new(bs.outputs[0],nodes.new('ShaderNodeOutputMaterial').inputs['Surface']);curves.materials.append(mat)
        scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=12;scene.cycles.use_denoising=True;scene.render.resolution_x=640;scene.render.resolution_y=640;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG';scene.render.film_transparent=True;scene.world=bpy.data.worlds.new('Studio');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.4,.4,.4,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.7
        cam=bpy.data.objects.new('Camera',bpy.data.cameras.new('Camera'));scene.collection.objects.link(cam);scene.camera=cam;cam.data.type='PERSP';cam.data.sensor_fit='HORIZONTAL';cam.data.sensor_width=36;cam.data.lens=900*36/640;cam.data.clip_start=.01
        def set_cam(i):
            cam=bpy.data.objects['Camera'];A=np.linalg.solve(R0,P[i]);R=A[:,:3];cam.location=Vector(mv.camera_center(P[i]));M=np.column_stack([R[0],-R[1],-R[2]]);cam.rotation_euler=Matrix(M.tolist()).to_euler();bpy.context.view_layer.update();sample=p.reshape(-1,3)[::33];expected=mv.project(P[i],sample)[0];ndc=np.array([tuple(world_to_camera_view(bpy.context.scene,cam,Vector(x))) for x in sample]);uv=np.c_[ndc[:,0]*640,(1-ndc[:,1])*640];err=float(np.max(np.linalg.norm(uv-expected,axis=1)));mv.require(err<.01,'native camera projection mismatch');return err
        set_cam(0);path=folder/'guides.blend';bpy.ops.wm.save_as_mainfile(filepath=str(path));bpy.ops.wm.open_mainfile(filepath=str(path));curves=bpy.data.objects['GuideCoupon'].data;mv.require(len(curves.curves)==64,'native curve count mismatch');q=np.empty(p.size,np.float32);rad=np.empty(r.size,np.float32);curves.attributes['position'].data.foreach_get('vector',q);curves.attributes['radius'].data.foreach_get('value',rad);mv.require(np.array_equal(q,p.astype(np.float32).ravel()) and np.array_equal(rad,r.astype(np.float32).ravel()),'native position or radius changed');scene=bpy.context.scene;rep={'curves':64,'points':1536,'reopen_max_coordinate_error_m':float(np.max(abs(q.reshape(p.shape)-p))),'reopen_max_radius_error_m':float(np.max(abs(rad.reshape(r.shape)-r))),'blend_sha256':hi.digest(path),'npz_sha256':hi.digest(src/'curves.npz'),'glb_sha256':hi.digest(src/'guides.glb'),'renders':{}}
        for label,i in [('rear',0),('side',3),('audit',4)]:
            error=set_cam(i);png=folder/(label+'.png');scene.render.filepath=str(png);bpy.ops.render.render(write_still=True);img=bpy.data.images.load(str(png));alpha=np.array(img.pixels[:]).reshape(-1,4)[:,3];visible=int(np.count_nonzero(alpha>.05));mv.require(visible>20,'empty native render');rep['renders'][label]={'sha256':hi.digest(png),'visible_pixels':visible,'camera_max_error_px':error}
        report['variants'][name]=rep
    report['status']='PASS_SCOPED_NATIVE_REST';hi.dump(out/'native-report.json',report);return report

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('fixture');a.add_argument('output');q=a.parse_args();run(q.fixture,q.output)
