"""Materialize selected offline positions as editable native Hair Curves + animated GN driver.
No live Blender physics; every integer frame is verified after reopening.
"""
import argparse, json, time
from pathlib import Path
import numpy as np
import hair_ir as hi
from dynamics_bake import require, load, pins, length, audit, FPS
from PIL import Image, ImageDraw

REST_BLEND_SHA='557d2e71924ac1992175b09bb80ee25caeb732339e4068682bd72d9b85676df4'

def run(fixture,scalp,bake,source,out):
    import bpy
    from mathutils import Matrix, Vector
    started=time.perf_counter();bake=Path(bake);source=Path(source).resolve();out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False)
    report=hi.load(bake/'report.json');require(report['decision']=='PASS_SCOPED_BAKE' and hi.digest(bake/'dynamics.npz')==report['cache_sha256'] and hi.digest(source)==REST_BLEND_SHA,'exact selected bake and material baseline required')
    p,q,r,meta,norm,_,_,prior=load(fixture,scalp);data=np.load(bake/'dynamics.npz',allow_pickle=False);frames=data['dense_m'];poses=data['head_matrices'];r32=data['radius_m'];pin=pins(meta,36);require(frames.shape==(25,6144,36,3) and poses.shape==(25,3,4) and np.array_equal(r32,r.astype(np.float32)) and np.isfinite(frames).all(),'invalid cache')
    bpy.ops.wm.open_mainfile(filepath=str(source),use_scripts=False);scene=bpy.context.scene;hair=bpy.data.objects['HalfUpRenderLayer'];skin=bpy.data.objects['VerifiedScalp'];c=hair.data;require(len(c.curves)==6144 and c.surface==skin,'native baseline mismatch')
    def read(c,name,prop,dim,dtype):
        a=c.attributes[name].data;v=np.empty(len(a)*dim,dtype);a.foreach_get(prop,v);return v
    fixed={key:(prop,dim,dtype,read(c,key,prop,dim,dtype)) for key,prop,dim,dtype in [('radius','value',1,np.float32),('surface_uv_coordinate','vector',2,np.float32),('tie_knot_index','value',1,np.int32),('source_guide_index','value',1,np.int32)]}
    require(np.array_equal(read(c,'position','vector',3,np.float32),q.astype(np.float32).ravel()) and np.array_equal(fixed['radius'][3],r32.ravel()),'native baseline positions/radii mismatch')
    root=bpy.data.objects.new('BakedHeadMotion',None);scene.collection.objects.link(root);root.rotation_mode='QUATERNION';hair.parent=root;skin.parent=root
    # Mesh of loose vertices has no visible faces. Same indexed point count as hair.
    mesh=bpy.data.meshes.new('BakedDensePoints');mesh.vertices.add(frames[0].size//3);mesh.vertices.foreach_set('co',frames[0].ravel());mesh.update();driver=bpy.data.objects.new('BakedDensePointDriver',mesh);scene.collection.objects.link(driver);driver.parent=root;driver.hide_select=True;driver.display_type='WIRE'
    driver.shape_key_add(name='Basis',from_mix=False)
    for i in range(1,len(frames)):
        key=driver.shape_key_add(name=f'Frame_{i+1:02d}',from_mix=False);key.data.foreach_set('co',frames[i].ravel());key.value=0.;key.keyframe_insert('value',frame=i);key.value=1.;key.keyframe_insert('value',frame=i+1);key.value=0.;key.keyframe_insert('value',frame=i+2)
    group=bpy.data.node_groups.new('Read Baked Indexed Hair Points','GeometryNodeTree');group.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry');group.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry');nodes=group.nodes;links=group.links
    inp=nodes.new('NodeGroupInput');inp.location=(-520,180);obj=nodes.new('GeometryNodeObjectInfo');obj.transform_space='RELATIVE';obj.inputs['Object'].default_value=driver;obj.location=(-520,-80);position=nodes.new('GeometryNodeInputPosition');position.location=(-520,-330);idx=nodes.new('GeometryNodeInputIndex');idx.location=(-520,-430);sample=nodes.new('GeometryNodeSampleIndex');sample.data_type='FLOAT_VECTOR';sample.domain='POINT';sample.location=(-200,-70);sp=nodes.new('GeometryNodeSetPosition');sp.location=(70,180);end=nodes.new('NodeGroupOutput');end.location=(330,180);links.new(obj.outputs['Geometry'],sample.inputs['Geometry']);links.new(position.outputs['Position'],sample.inputs['Value']);links.new(idx.outputs['Index'],sample.inputs['Index']);links.new(inp.outputs['Geometry'],sp.inputs['Geometry']);links.new(sample.outputs['Value'],sp.inputs['Position']);links.new(sp.outputs['Geometry'],end.inputs['Geometry']);mod=hair.modifiers.new('Baked XPBD positions (not live physics)','NODES');mod.node_group=group
    for i,pose in enumerate(poses):
        root.location=Vector(pose[:,3]);root.rotation_quaternion=Matrix(pose[:,:3].tolist()).to_quaternion();root.keyframe_insert('location',frame=i+1);root.keyframe_insert('rotation_quaternion',frame=i+1)
    scene.frame_start=1;scene.frame_end=len(frames);scene.render.fps=FPS;scene.render.fps_base=1.;scene.frame_set(1);hair['dynamics_cache_sha256']=report['cache_sha256'];hair['scope']='offline baked indexed curve positions; integer-frame QA only';path=out/'animated-half-up.blend';bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True);bpy.ops.wm.open_mainfile(filepath=str(path),use_scripts=False);scene=bpy.context.scene;hair=bpy.data.objects['HalfUpRenderLayer'];skin=bpy.data.objects['VerifiedScalp'];driver=bpy.data.objects['BakedDensePointDriver'];rows=[]
    for i in range(len(frames)):
        scene.frame_set(i+1);dep=bpy.context.evaluated_depsgraph_get();h=hair.evaluated_get(dep);c=h.data;require(len(c.curves)==6144 and c.surface.name==skin.name,'native curves or scalp lost');a=read(c,'position','vector',3,np.float32).reshape(6144,36,3);error=float(np.max(np.linalg.norm(a.astype(float)-frames[i],axis=-1)));require(error<1e-6,'native cache readback drift');require(all(np.array_equal(read(c,key,prop,dim,dtype),want) for key,(prop,dim,dtype,want) in fixed.items()),'native attribute drift');R=np.array(h.matrix_world)[:3,:3];T=np.array(h.matrix_world)[:3,3];world=a[pin]@R.T+T;expected=q[pin]@poses[i,:,:3].T+poses[i,:,3];err=float(np.max(np.linalg.norm(world-expected,axis=1)));qa=audit(a.astype(float),r,pin,q,norm,length(q));require(err<1e-6 and qa['free_radius_contacts']==0 and qa['root_inward_segments']==0,'native evaluated clearance or pin drift');rows.append({'frame':i+1,'max_local_error_m':error,'max_world_pin_error_m':err,'free_radius_contacts':qa['free_radius_contacts']})
    # Exact saved integer-frame data; matched original studio/camera at rest and two moving poses.
    images=[];scene.cycles.samples=16;scene.render.resolution_x=640;scene.render.resolution_y=640;scene.render.resolution_percentage=100
    for i in (0,6,12,18,24):
        scene.frame_set(i+1);scene.render.filepath=str(out/f'frame-{i+1:02d}.png');bpy.ops.render.render(write_still=True);images.append(out/f'frame-{i+1:02d}.png')
    sheet=Image.new('RGB',(5*260+24,318),(16,23,35));d=ImageDraw.Draw(sheet);d.text((10,9),'Actual Blender Cycles | 6,144 curves | baked head motion + XPBD | fixed studio',fill='white');d.text((10,26),'Same retained material; integer frames only, not live physics or visual approval',fill=(180,195,210))
    for i,pth in enumerate(images):
        x=8+260*i;sheet.paste(Image.open(pth).convert('RGB').resize((250,250),Image.Resampling.LANCZOS),(x,45));d.text((x,298),pth.stem,fill='white')
    sheet.save(out/'comparison.webp',quality=92);result={'scope':'native GN indexed playback of external offline bake; exact integer frame readback, no live solver','status':'PASS_SCOPED_NATIVE_PLAYBACK','blender':bpy.app.version_string,'frames':len(frames),'curves':6144,'points':221184,'driver_shape_keys':len(driver.data.shape_keys.key_blocks),'source_blend_sha256':REST_BLEND_SHA,'cache_sha256':report['cache_sha256'],'blend_sha256':hi.digest(path),'blend_bytes':path.stat().st_size,'max_local_error_m':max(z['max_local_error_m'] for z in rows),'max_world_pin_error_m':max(z['max_world_pin_error_m'] for z in rows),'attributes_exact':True,'frames_audit':rows,'render_sha256':{p.name:hi.digest(p) for p in images},'comparison_sha256':hi.digest(out/'comparison.webp'),'visual_gate':'REVIEW_REQUIRED','elapsed_s':round(time.perf_counter()-started,3)};hi.dump(out/'native-report.json',result);return result

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('fixture');a.add_argument('scalp');a.add_argument('bake');a.add_argument('source');a.add_argument('out');q=a.parse_args();print(json.dumps(run(q.fixture,q.scalp,q.bake,q.source,q.out),indent=2))
