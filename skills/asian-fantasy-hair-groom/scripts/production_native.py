"""Materialize the exact selected density sidecar as native rest-state Blender Hair Curves."""
import argparse, json, time
from pathlib import Path
import numpy as np
import hair_ir as hi
import production_density as pd


def run(fixture,scalp,out):
    import bpy
    from mathutils import Vector
    fixture=Path(fixture);out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False);report=hi.load(fixture/'report.json');pd.require(report['render_layer_selected'] and report['master_unchanged'] and report['scalp_sha256']==hi.digest(scalp),'selected exact density evidence required');pd.require(set(report['sidecar_sha256'])=={'dense-curves.npz','dense-bindings.json','baseline-curves.npz','baseline-bindings.json','master.hairir.json','runtime.glb'} and all(hi.digest(fixture/name)==sha for name,sha in report['sidecar_sha256'].items()),'sidecar hash mismatch');pd.require(hi.verify_bindings(hi.load(fixture/'master.hairir.json'),scalp)['status']=='PASS','master binding mismatch');sc=hi.load(scalp);v=np.array(sc['vertices_m']);f=np.array(sc['triangles']);result={'scope':'offline native rest, synthetic scalp, no dynamic tie or physical clearance','blender':bpy.app.version_string,'variants':{},'visual_gate':'REVIEW_REQUIRED'}
    for name,kind,dark in [('baseline-legacy','baseline',False),('baseline-dark','baseline',True),('dense-dark','dense',True)]:
        start=time.perf_counter();folder=out/name;folder.mkdir();source=fixture/(kind+'-curves.npz');meta=hi.load(fixture/(kind+'-bindings.json'));data=np.load(source,allow_pickle=False);p=data['points_m'];r=data['radius_m'];n,k,_=p.shape;pd.require(n==len(meta) and 768<=n<=pd.MAX_CURVES and k==36 and r.shape==(n,k) and np.isfinite(p).all() and np.all(np.isfinite(r)&(r>0)),'invalid density sidecar');expected=np.array([np.asarray(m['barycentric'])@v[f[m['triangle']]] for m in meta]);pd.require(np.max(abs(p[:,0]-expected))<1e-8,'root mismatch');bpy.ops.wm.read_factory_settings(use_empty=True);scene=bpy.context.scene;mesh=bpy.data.meshes.new('VerifiedScalp');mesh.from_pydata(v.tolist(),[],f.tolist());mesh.update();obj=bpy.data.objects.new('VerifiedScalp',mesh);scene.collection.objects.link(obj);uv=mesh.uv_layers.new(name='BindingUV');grid=int(np.ceil(np.sqrt(len(f))));uvs=[]
        for poly in mesh.polygons:
            t=(np.array([[.12,.12],[.88,.12],[.12,.88]])+[poly.index%grid,poly.index//grid])/grid;uvs.append(t)
            for i,li in enumerate(poly.loop_indices):uv.data[li].uv=t[i]
            poly.use_smooth=True
        mesh.attributes.new('rest_position','FLOAT_VECTOR','POINT').data.foreach_set('vector',v.astype(np.float32).ravel());c=bpy.data.hair_curves.new('HalfUpRenderLayer');c.add_curves([k]*n);c.set_types(type='POLY',indices=list(range(n)));c.surface=obj;c.surface_uv_map=uv.name;c.attributes['position'].data.foreach_set('vector',p.astype(np.float32).ravel());c.attributes.new('radius','FLOAT','POINT').data.foreach_set('value',r.astype(np.float32).ravel());rootuv=np.array([np.asarray(m['barycentric'])@uvs[m['triangle']] for m in meta],np.float32);c.attributes.new('surface_uv_coordinate','FLOAT2','CURVE').data.foreach_set('vector',rootuv.ravel());ties=np.array([m['tie_index'] if m['tie_index'] is not None else -1 for m in meta],np.int32);parents=np.array([m.get('parents',[i])[0] for i,m in enumerate(meta)],np.int32);c.attributes.new('tie_knot_index','INT','CURVE').data.foreach_set('value',ties);c.attributes.new('source_guide_index','INT','CURVE').data.foreach_set('value',parents);hair=bpy.data.objects.new('HalfUpRenderLayer',c);scene.collection.objects.link(hair);hair['source_npz_sha256']=hi.digest(source);hair['master_hairir_sha256']=hi.digest(fixture/'master.hairir.json');hair['scope']='inferred render children; rest attachment only'
        mat=bpy.data.materials.new('Matched Hair BSDF');mat.use_nodes=True;nodes=mat.node_tree.nodes;nodes.clear();bs=nodes.new('ShaderNodeBsdfHairPrincipled');bs.parametrization='COLOR';bs.inputs['Color'].default_value=(.0003,.00015,.00008,1) if dark else (.055,.028,.016,1)
        if dark:bs.inputs['Roughness'].default_value=.42;bs.inputs['Radial Roughness'].default_value=.4;bs.inputs['Random Roughness'].default_value=.08
        params={key:list(bs.inputs[key].default_value) if key=='Color' else float(bs.inputs[key].default_value) for key in ('Color','Roughness','Radial Roughness','Random Roughness')};mat.node_tree.links.new(bs.outputs[0],nodes.new('ShaderNodeOutputMaterial').inputs['Surface']);c.materials.append(mat);clay=bpy.data.materials.new('Diagnostic scalp clay');clay.use_nodes=True;clay.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.28,.31,.36,1);mesh.materials.append(clay)
        scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=16;scene.cycles.use_denoising=True;scene.render.resolution_x=640;scene.render.resolution_y=640;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG';scene.world=bpy.data.worlds.new('Studio');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.16,.19,.24,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.45;center=Vector((0,.025,.04));cam=bpy.data.objects.new('Camera',bpy.data.cameras.new('Camera'));scene.collection.objects.link(cam);scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=.45
        for key,pos,power in [('Key',(.25,-.4,.45),28),('Rim',(-.35,.33,.26),35),('Fill',(.30,.20,.15),14)]:
            ld=bpy.data.lights.new(key,'AREA');ld.energy=power;ld.shape='DISK';ld.size=.30;light=bpy.data.objects.new(key,ld);scene.collection.objects.link(light);light.location=center+Vector(pos);light.rotation_euler=(center-light.location).to_track_quat('-Z','Y').to_euler()
        def camera(a,b):
            a,b=np.radians([a,b]);cam=bpy.data.objects['Camera'];cam.location=center+Vector((np.sin(a)*np.cos(b),-np.cos(a)*np.cos(b),np.sin(b)))*.7;cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
        camera(145,18);path=folder/'half-up.blend';bpy.ops.wm.save_as_mainfile(filepath=str(path));bpy.ops.wm.open_mainfile(filepath=str(path));c=bpy.data.objects['HalfUpRenderLayer'].data;pd.require(len(c.curves)==n and c.surface.name=='VerifiedScalp' and c.surface_uv_map=='BindingUV','native attachment lost')
        for attr,prop,want in [('position','vector',p.astype(np.float32)),('radius','value',r.astype(np.float32)),('surface_uv_coordinate','vector',rootuv),('tie_knot_index','value',ties),('source_guide_index','value',parents)]:
            q=np.empty(want.size,want.dtype);c.attributes[attr].data.foreach_get(prop,q);pd.require(np.array_equal(q,want.ravel()),'reopen attribute mismatch: '+attr)
        scene=bpy.context.scene;renders={}
        for key,a,b in pd.VIEWS:
            camera(a,b);scene.render.filepath=str(folder/(key+'.png'));bpy.ops.render.render(write_still=True);renders[key]=hi.digest(folder/(key+'.png'))
        result['variants'][name]={'curves':n,'points':n*k,'ties':int((ties>=0).sum()),'parameters':params,'exact_float32_reopen':True,'npz_sha256':hi.digest(source),'blend_sha256':hi.digest(path),'blend_bytes':path.stat().st_size,'renders':renders,'elapsed_seconds':round(time.perf_counter()-start,3)}
    result['status']='PASS_SCOPED_NATIVE_REST';hi.dump(out/'native-report.json',result);return result

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('fixture');a.add_argument('scalp');a.add_argument('out');q=a.parse_args();print(json.dumps(run(q.fixture,q.scalp,q.out),indent=2))
