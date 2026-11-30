"""Blender 4.5+ synthetic native Hair Curves attachment, deformation and save/reopen gate.
Separate GLB card import/export smoke; no production grooming or shader certification.
Run via bpy Python or blender --background --factory-startup --python ... -- args.
"""
import argparse, json, math, sys, traceback
from pathlib import Path
import numpy as np
import hair_ir as hi


def require(ok, message):
    if not ok:
        raise ValueError(message)


def main(hairir, scalp_path, cards, out):
    import bpy
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False)
    report={'status':'FAIL','scope':'synthetic native Hair Curves + separate card roundtrip; no production shader or collision approval','blender':bpy.app.version_string,'hairir_sha256':hi.digest(hairir),'scalp_sha256':hi.digest(scalp_path),'card_source_sha256':hi.digest(cards),'stages':{},'real_reference':'NOT_TESTED','groomlab':'NOT_TESTED'}
    try:
        ir=hi.load(hairir);require(hi.verify_bindings(ir,scalp_path)['status']=='PASS','verified source bindings required')
        guides=ir['guides'];require(guides and all(g['root_binding']['kind']=='scalp_barycentric' for g in guides),'this gate supports all-scalp-bound guides only; tie adapter not implemented')
        sc=hi.load(scalp_path);v=np.asarray(sc['vertices_m']);f=np.asarray(sc['triangles']);sizes=[len(g['points_m']) for g in guides];points=np.concatenate([np.asarray(g['points_m']) for g in guides]);starts=np.r_[0,np.cumsum(sizes)[:-1]]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        mesh=bpy.data.meshes.new('VerifiedScalp');mesh.from_pydata(v.tolist(),[],f.tolist());mesh.update();obj=bpy.data.objects.new('VerifiedScalp',mesh);bpy.context.scene.collection.objects.link(obj)
        # Non-overlapping per-face UV islands; exact known barycentric root locations.
        uv=mesh.uv_layers.new(name='BindingUV');grid=math.ceil(math.sqrt(len(f)));uvs=[]
        for poly in mesh.polygons:
            col,row=poly.index%grid,poly.index//grid;tri=(np.array([[.12,.12],[.88,.12],[.12,.88]])+[col,row])/grid;uvs.append(tri)
            for i,li in enumerate(poly.loop_indices):uv.data[li].uv=tri[i]
        rest=mesh.attributes.new('rest_position','FLOAT_VECTOR','POINT');rest.data.foreach_set('vector',v.astype(np.float32).ravel())
        c=bpy.data.hair_curves.new('EditableHairIR');c.add_curves(sizes);c.set_types(type='POLY',indices=list(range(len(guides))))
        c.attributes['position'].data.foreach_set('vector',points.astype(np.float32).ravel());c.surface=obj;c.surface_uv_map=uv.name
        bind=c.attributes.new('surface_uv_coordinate','FLOAT2','CURVE');rootuv=np.array([np.asarray(g['root_binding']['barycentric'])@uvs[g['root_binding']['triangle']] for g in guides]);bind.data.foreach_set('vector',rootuv.astype(np.float32).ravel())
        hair=bpy.data.objects.new('EditableHairIR',c);bpy.context.scene.collection.objects.link(hair);hair['guide_ids_json']=json.dumps([g['id'] for g in guides]);hair['source_hairir_sha256']=report['hairir_sha256'];hair['root_binding_note']='Exact reviewed synthetic per-face UV; all-scalp roots only';
        scene=bpy.context.scene;scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=1.
        tree=bpy.data.node_groups.new('Surface deformation QA','GeometryNodeTree');tree.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry');tree.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry');i=tree.nodes.new('NodeGroupInput');n=tree.nodes.new('GeometryNodeDeformCurvesOnSurface');o=tree.nodes.new('NodeGroupOutput');tree.links.new(i.outputs['Geometry'],n.inputs[0]);tree.links.new(n.outputs[0],o.inputs['Geometry']);mod=hair.modifiers.new('Deform on verified scalp','NODES');mod.node_group=tree
        obj.shape_key_add(name='Basis');key=obj.shape_key_add(name='QA surface translation');shift=np.array([.004,-.003,.006]);key.data.foreach_set('co',(v+shift).astype(np.float32).ravel());key.value=0.
        def evaluated():
            bpy.context.view_layer.update();h=bpy.data.objects['EditableHairIR'];ev=h.evaluated_get(bpy.context.evaluated_depsgraph_get());q=np.empty(len(points)*3,np.float32);ev.data.attributes['position'].data.foreach_get('vector',q);return q.reshape(-1,3).astype(float)
        base=evaluated();err=float(np.max(np.linalg.norm(base-points,axis=1)));require(err<2e-5,'rest evaluated points mismatch');report['stages']['native_curves']={'status':'PASS','guides':len(guides),'points':len(points),'rest_max_error_m':err,'uv_islands':len(f)}
        key.value=1.;moved=evaluated();root_error=float(np.max(np.linalg.norm(moved[starts]-points[starts]-shift,axis=1)));all_error=float(np.max(np.linalg.norm(moved-points-shift,axis=1)));require(root_error<2e-5 and all_error<5e-5,'evaluated deformation failed');report['stages']['surface_deformation']={'status':'PASS_TRANSLATION_ONLY','shift_m':shift.tolist(),'max_root_error_m':root_error,'max_point_error_m':all_error};key.value=0.;bpy.context.view_layer.update()
        path=out/'native-hair.blend';bpy.ops.wm.save_as_mainfile(filepath=str(path));bpy.ops.wm.open_mainfile(filepath=str(path));h=bpy.data.objects['EditableHairIR'];require(h.type=='CURVES' and len(h.data.curves)==len(guides) and h.data.surface.name=='VerifiedScalp' and h.data.surface_uv_map=='BindingUV' and h.data.attributes['surface_uv_coordinate'].domain=='CURVE','native reopen contract failed');reopen=evaluated();err=float(np.max(np.linalg.norm(reopen-points,axis=1)));require(err<2e-5,'reopen points mismatch');report['stages']['save_reopen']={'status':'PASS','max_point_error_m':err,'blend_sha256':hi.digest(path)}
        # Export a separate card mesh, NOT evaluated Hair Curves. Compare material after reimport.
        bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(Path(cards).resolve()));meshes=[x for x in bpy.context.scene.objects if x.type=='MESH'];require(len(meshes)==1,'one imported card mesh expected');card=meshes[0];card.data.calc_loop_triangles();tris=len(card.data.loop_triangles)
        bpy.ops.object.select_all(action='DESELECT');card.select_set(True);bpy.context.view_layer.objects.active=card;path=out/'cards-roundtrip.glb';bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',use_selection=True,export_materials='EXPORT');bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(path));meshes=[x for x in bpy.context.scene.objects if x.type=='MESH'];require(len(meshes)==1,'one reimported mesh expected');meshes[0].data.calc_loop_triangles();require(len(meshes[0].data.loop_triangles)==tris and len(meshes[0].data.uv_layers)>0,'roundtrip geometry/UV mismatch');report['stages']['card_roundtrip']={'status':'PASS_GEOMETRY_ONLY','triangles':tris,'glb_sha256':hi.digest(path),'material_semantics':'REVIEW_REQUIRED'}
        report['status']='PASS_SCOPED_NATIVE_ONLY'
    except Exception as exc:
        report['error']=str(exc);report['traceback']=traceback.format_exc();raise
    finally:
        (out/'native-report.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':
    argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:];p=argparse.ArgumentParser(description=__doc__);p.add_argument('hairir');p.add_argument('scalp');p.add_argument('cards');p.add_argument('out');a=p.parse_args(argv);main(a.hairir,a.scalp,a.cards,a.out)
