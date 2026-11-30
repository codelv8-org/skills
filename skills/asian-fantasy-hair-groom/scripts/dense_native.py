"""Scoped deterministic interpolated native curves, nonrigid attachment and Cycles hair render."""
import argparse,json,math,sys,traceback
from pathlib import Path
import numpy as np
import hair_ir as hi


def require(ok,msg):
    if not ok:raise ValueError(msg)


def interpolate(ir,sc,children=32,seed=41):
    require(type(children)==int and 1<=children<=64,'invalid density')
    guides=ir['guides'];v=np.array(sc['vertices_m']);f=np.array(sc['triangles']);rng=np.random.default_rng(seed)
    require(guides and len(guides)*children<=4096 and all(g['root_binding']['kind']=='scalp_barycentric' for g in guides),'bounded scalp-only input required')
    paths=[np.asarray(g['points_m']) for g in guides];roots=np.array([p[0] for p in paths]);rows=[]
    for i,g in enumerate(guides):
        p=paths[i];rb=g['root_binding'];tri=rb['triangle'];b=np.asarray(rb['barycentric']);others=[j for j,h in enumerate(guides) if j!=i and h['region']==g['region'] and h.get('clump_parent')==g.get('clump_parent') and paths[j].shape==p.shape and np.linalg.norm(roots[j]-roots[i])<.04]
        nearest=min(others,key=lambda j:np.linalg.norm(roots[j]-roots[i])) if others else i
        for k in range(children):
            bc=b.copy() if k==0 else .65*b+.35*rng.dirichlet([2,2,2]);root=bc@v[f[tri]];weight=0. if k==0 or nearest==i else float(rng.uniform(.05,.2));shape=(1-weight)*(p-p[0])+weight*(paths[nearest]-paths[nearest][0]);q=root+shape
            require(np.min(np.linalg.norm(np.diff(q,axis=0),axis=1))>1e-8,'degenerate interpolation');rows.append((q,tri,bc,i,nearest,weight))
    return rows


def main(ip,sp,out,contract_path=None):
    import bpy
    from mathutils import Vector
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False);report={'status':'FAIL','blender':bpy.app.version_string,'scope':'synthetic scalp-only interpolated native curves; not automatic anatomical grooming','source_sha256':hi.digest(ip),'scalp_sha256':hi.digest(sp),'tie':'NOT_TESTED','collision':'NOT_TESTED','groomlab':'NOT_TESTED'}
    try:
        ir=hi.load(ip);sc=hi.load(sp);require(hi.verify_bindings(ir,sp)['status']=='PASS','verified source required');rows=interpolate(ir,sc);camera_center=np.concatenate([r[0] for r in rows]).mean(axis=0)
        if contract_path is not None:
            import anatomical_groom as ag
            cfg=hi.load(contract_path);v,f,planes=ag.contract(ir,sp,cfg);rows=ag.distribute(ir,v,f,planes,cfg);report.update(contract_sha256=hi.digest(contract_path),method='reviewed area-sampled child roots and three-guide blending',scoped_geometry=ag.metrics(rows,v,f,planes,cfg))
            require(report['scoped_geometry']['interior_crossing_segments']==0,'candidate crosses scalp')
        v=np.array(sc['vertices_m']);f=np.array(sc['triangles']);sizes=[len(r[0]) for r in rows];points=np.concatenate([r[0] for r in rows]);starts=np.r_[0,np.cumsum(sizes)[:-1]]
        bpy.ops.wm.read_factory_settings(use_empty=True);scene=bpy.context.scene;mesh=bpy.data.meshes.new('Scalp');mesh.from_pydata(v.tolist(),[],f.tolist());mesh.update();obj=bpy.data.objects.new('Scalp',mesh);scene.collection.objects.link(obj);uv=mesh.uv_layers.new(name='BindingUV');grid=math.ceil(math.sqrt(len(f)));uvs=[]
        for poly in mesh.polygons:
            t=(np.array([[.12,.12],[.88,.12],[.12,.88]])+[poly.index%grid,poly.index//grid])/grid;uvs.append(t)
            for i,li in enumerate(poly.loop_indices):uv.data[li].uv=t[i]
        mesh.attributes.new('rest_position','FLOAT_VECTOR','POINT').data.foreach_set('vector',v.astype(np.float32).ravel());c=bpy.data.hair_curves.new('DenseNative');c.add_curves(sizes);c.set_types(type='POLY',indices=list(range(len(rows))));c.attributes['position'].data.foreach_set('vector',points.astype(np.float32).ravel());c.surface=obj;c.surface_uv_map=uv.name;rootuv=np.array([r[2]@uvs[r[1]] for r in rows]);c.attributes.new('surface_uv_coordinate','FLOAT2','CURVE').data.foreach_set('vector',rootuv.astype(np.float32).ravel());c.attributes.new('source_guide_index','INT','CURVE').data.foreach_set('value',np.array([r[3] for r in rows],np.int32));c.attributes.new('radius','FLOAT','POINT').data.foreach_set('value',np.concatenate([np.linspace(.00065,.00012,n,dtype=np.float32) for n in sizes]));hair=bpy.data.objects.new('DenseNative',c);scene.collection.objects.link(hair)
        tree=bpy.data.node_groups.new('Surface Deform','GeometryNodeTree');tree.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry');tree.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry');i=tree.nodes.new('NodeGroupInput');n=tree.nodes.new('GeometryNodeDeformCurvesOnSurface');o=tree.nodes.new('NodeGroupOutput');tree.links.new(i.outputs['Geometry'],n.inputs[0]);tree.links.new(n.outputs[0],o.inputs['Geometry']);hair.modifiers.new('Verified surface deform','NODES').node_group=tree
        obj.shape_key_add(name='Basis');key=obj.shape_key_add(name='QA nonrigid twist and stretch');deformed=v.copy();angle=v[:,2]*1.1;deformed[:,0]=1.06*v[:,0]*np.cos(angle)-v[:,1]*np.sin(angle);deformed[:,1]=1.06*v[:,0]*np.sin(angle)+v[:,1]*np.cos(angle);deformed[:,2]=v[:,2]+.06*v[:,0]
        key.data.foreach_set('co',deformed.astype(np.float32).ravel())
        def evaluate():
            bpy.context.view_layer.update();h=bpy.data.objects['DenseNative'].evaluated_get(bpy.context.evaluated_depsgraph_get());require(len(h.data.curves)==len(rows),'curve count changed');q=np.empty(points.size,np.float32);h.data.attributes['position'].data.foreach_get('vector',q);return q.reshape(-1,3).astype(float)
        base=evaluate();rest=float(np.max(np.linalg.norm(base-points,axis=1)));require(rest<2e-5,'rest mismatch');key.value=1.;q=evaluate();expected=np.array([r[2]@deformed[f[r[1]]] for r in rows]);err=float(np.max(np.linalg.norm(q[starts]-expected,axis=1)));require(err<2e-5 and np.isfinite(q).all(),'deformed roots mismatch');length=[]
        for start,n0 in zip(starts,sizes):
            a=np.linalg.norm(np.diff(points[start:start+n0],axis=0),axis=1).sum();b0=np.linalg.norm(np.diff(q[start:start+n0],axis=0),axis=1).sum();length.append(abs(b0/a-1))
        require(max(length)<.15,'excess length distortion');report.update(curves=len(rows),points=len(points),interpolated_children=len(rows)-len(ir['guides']),mixed_neighbor_children=sum(r[5]>0 for r in rows),rest_error_m=rest,nonrigid_root_error_m=err,max_relative_length_change=max(length));key.value=0.;bpy.context.view_layer.update()
        # Actual CPU Cycles hair shader; diagnostic thick radius, not physical fiber scale.
        mat=bpy.data.materials.new('Diagnostic Hair BSDF');mat.use_nodes=True;nodes=mat.node_tree.nodes;nodes.clear();bs=nodes.new('ShaderNodeBsdfHairPrincipled');bs.parametrization='COLOR';bs.inputs['Color'].default_value=(.10,.045,.025,1);mat.node_tree.links.new(bs.outputs[0],nodes.new('ShaderNodeOutputMaterial').inputs['Surface']);c.materials.append(mat);obj.hide_render=True
        scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=12;scene.cycles.use_denoising=True;scene.render.resolution_x=512;scene.render.resolution_y=512;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG';scene.render.film_transparent=True;scene.world=bpy.data.worlds.new('Diagnostic World');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.35,.35,.35,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.55
        cam=bpy.data.objects.new('Camera',bpy.data.cameras.new('Camera'));scene.collection.objects.link(cam);scene.camera=cam;center=Vector(camera_center);cam.location=center+Vector((.4,.65,.16));cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=.43
        for name,pos,power in [('Key',(.35,.4,.4),18),('Rim',(-.3,-.3,.22),24)]:
            data=bpy.data.lights.new(name,'AREA');data.energy=power;data.shape='DISK';data.size=.30;light=bpy.data.objects.new(name,data);scene.collection.objects.link(light);light.location=center+Vector(pos);light.rotation_euler=(center-light.location).to_track_quat('-Z','Y').to_euler()
        path=out/'dense-native.blend';bpy.ops.wm.save_as_mainfile(filepath=str(path));bpy.ops.wm.open_mainfile(filepath=str(path));reopen=evaluate();require(float(np.max(np.linalg.norm(reopen-points,axis=1)))<2e-5,'reopen mismatch');scene=bpy.context.scene;scene.render.filepath=str(out/'hair-render.png');bpy.ops.render.render(write_still=True);img=bpy.data.images.load(str(out/'hair-render.png'));pix=np.array(img.pixels[:]).reshape(-1,4);require(np.count_nonzero(pix[:,3]>.05)>100,'empty hair render');report.update(status='PASS_SCOPED_DENSE_NATIVE',blend_sha256=hi.digest(path),render_sha256=hi.digest(out/'hair-render.png'),render_visible_pixels=int(np.count_nonzero(pix[:,3]>.05)))
    except Exception as e:
        report.update(error=str(e),traceback=traceback.format_exc());raise
    finally:(out/'dense-report.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':
    a=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:];p=argparse.ArgumentParser(description=__doc__);p.add_argument('hairir');p.add_argument('scalp');p.add_argument('out');p.add_argument('--reviewed-contract');q=p.parse_args(a);main(q.hairir,q.scalp,q.out,q.reviewed_contract)
