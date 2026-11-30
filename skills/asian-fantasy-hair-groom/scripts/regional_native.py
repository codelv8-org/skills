"""Native materialized curves from exact regional HairIR/NPZ; fixed camera Cycles diagnostic."""
import argparse, json, traceback
from pathlib import Path
import numpy as np
import hair_ir as hi


def require(ok,msg):
    if not ok:raise ValueError(msg)


def main(source,scalp,out):
    import bpy
    from mathutils import Vector
    source=Path(source);out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False);report={'status':'FAIL','scope':'materialized native hair; no live tie rig or anatomical certification','blender':bpy.app.version_string,'hairir_sha256':hi.digest(source/'hairir.json'),'npz_sha256':hi.digest(source/'curves.npz')}
    try:
        ir=hi.load(source/'hairir.json');require(hi.verify_bindings(ir,scalp)['status']=='PASS','HairIR binding gate');meta=hi.load(source/'bindings.json');sc=hi.load(scalp);v=np.array(sc['vertices_m']);f=np.array(sc['triangles']);data=np.load(source/'curves.npz',allow_pickle=False);p=data['points_m'];r=data['radius_m'];N,K,_=p.shape;require(N==len(meta) and 1<=N<=1024 and 4<=K<=128 and np.isfinite(p).all() and r.shape==(N,K) and np.all(r>0),'invalid curves');by={g['id']:g for g in ir['guides']}
        for i,m in enumerate(meta):
            key=f'fiber-{i:04d}';g=by[key];j=m['tie_index'];joined=g['points_m'] if j is None else g['points_m']+by[key+'-tail']['points_m'][1:];require(np.array_equal(p[i],np.array(joined)) and g['root_binding']['triangle']==m['triangle'] and g['root_binding']['barycentric']==m['barycentric'],'HairIR/NPZ mismatch')
        bpy.ops.wm.read_factory_settings(use_empty=True);scene=bpy.context.scene;mesh=bpy.data.meshes.new('VerifiedScalp');mesh.from_pydata(v.tolist(),[],f.tolist());mesh.update();scalp_obj=bpy.data.objects.new('VerifiedScalp',mesh);scene.collection.objects.link(scalp_obj);uv=mesh.uv_layers.new(name='BindingUV');grid=int(np.ceil(np.sqrt(len(f))));uvs=[]
        for poly in mesh.polygons:
            t=(np.array([[.12,.12],[.88,.12],[.12,.88]])+[poly.index%grid,poly.index//grid])/grid;uvs.append(t)
            for i,li in enumerate(poly.loop_indices):uv.data[li].uv=t[i]
        mesh.attributes.new('rest_position','FLOAT_VECTOR','POINT').data.foreach_set('vector',v.astype(np.float32).ravel());c=bpy.data.hair_curves.new('RegionalHalfUp');c.add_curves([K]*N);c.set_types(type='POLY',indices=list(range(N)));c.attributes['position'].data.foreach_set('vector',p.astype(np.float32).ravel());c.surface=scalp_obj;c.surface_uv_map=uv.name;c.attributes.new('surface_uv_coordinate','FLOAT2','CURVE').data.foreach_set('vector',np.array([np.array(m['barycentric'])@uvs[m['triangle']] for m in meta],np.float32).ravel());c.attributes.new('radius','FLOAT','POINT').data.foreach_set('value',r.astype(np.float32).ravel());c.attributes.new('tie_knot_index','INT','CURVE').data.foreach_set('value',np.array([m['tie_index'] if m['tie_index'] is not None else -1 for m in meta],np.int32));hair=bpy.data.objects.new('RegionalHalfUp',c);scene.collection.objects.link(hair);hair['source_hairir_sha256']=report['hairir_sha256'];hair['region_labels_json']=json.dumps([m['region'] for m in meta]);hair['tie_scope']='authored rest slots; no native dynamic tie constraint'
        # Native editable curves and explicit UV surface attachment. Do not mislabel rest attachment as animated tie support.
        mat=bpy.data.materials.new('Hair BSDF');mat.use_nodes=True;nodes=mat.node_tree.nodes;nodes.clear();bs=nodes.new('ShaderNodeBsdfHairPrincipled');bs.parametrization='COLOR';bs.inputs['Color'].default_value=(.055,.028,.016,1);mat.node_tree.links.new(bs.outputs[0],nodes.new('ShaderNodeOutputMaterial').inputs['Surface']);c.materials.append(mat)
        clay=bpy.data.materials.new('Diagnostic scalp clay');clay.diffuse_color=(.28,.31,.36,1);clay.use_nodes=True;clay.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.28,.31,.36,1);mesh.materials.append(clay)
        for poly in mesh.polygons:poly.use_smooth=True
        scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=16;scene.cycles.use_denoising=True;scene.render.resolution_x=640;scene.render.resolution_y=640;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG';scene.render.film_transparent=False;scene.world=bpy.data.worlds.new('Studio');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.16,.19,.24,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.45;center=Vector((0,.025,.04));cam=bpy.data.objects.new('Camera',bpy.data.cameras.new('Camera'));scene.collection.objects.link(cam);scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=.45
        for name,pos,power in [('Key',(.25,-.4,.45),28),('Rim',(-.35,.33,.26),35),('Fill',(.30,.20,.15),14)]:
            light_data=bpy.data.lights.new(name,'AREA');light_data.energy=power;light_data.shape='DISK';light_data.size=.30;light=bpy.data.objects.new(name,light_data);scene.collection.objects.link(light);light.location=center+Vector(pos);light.rotation_euler=(center-light.location).to_track_quat('-Z','Y').to_euler()
        def camera(angle,pitch):
            a,b=np.radians([angle,pitch]);cam=bpy.data.objects['Camera'];cam.location=center+Vector((np.sin(a)*np.cos(b),-np.cos(a)*np.cos(b),np.sin(b)))*.7;cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
        camera(145,18);path=out/'half-up.blend';bpy.ops.wm.save_as_mainfile(filepath=str(path));bpy.ops.wm.open_mainfile(filepath=str(path));c=bpy.data.objects['RegionalHalfUp'].data;require(len(c.curves)==N and c.surface.name=='VerifiedScalp' and c.surface_uv_map=='BindingUV','native reopen mismatch');q=np.empty(p.size,np.float32);c.attributes['position'].data.foreach_get('vector',q);err=float(np.max(np.abs(q.reshape(p.shape)-p)));require(err<1e-6,'native positions mismatch');ties=np.empty(N,np.int32);c.attributes['tie_knot_index'].data.foreach_get('value',ties);require(np.array_equal(ties,[m['tie_index'] if m['tie_index'] is not None else -1 for m in meta]),'tie attributes lost');scene=bpy.context.scene;renders={}
        for name,a,b in [('front',0,0),('side',90,0),('rear',180,0),('hero',145,18)]:
            camera(a,b);scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True);renders[name]=hi.digest(out/(name+'.png'))
        report.update(status='PASS_SCOPED_NATIVE_REST',curves=N,points=N*K,tied=int((ties>=0).sum()),reopen_max_coordinate_error_m=err,blend_sha256=hi.digest(path),renders=renders,visual_gate='REVIEW_REQUIRED',native_tie_deformation='NOT_TESTED')
    except Exception as e:
        report.update(error=str(e),traceback=traceback.format_exc());raise
    finally:hi.dump(out/'native-report.json',report)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source');p.add_argument('scalp');p.add_argument('out');a=p.parse_args();main(a.source,a.scalp,a.out)
