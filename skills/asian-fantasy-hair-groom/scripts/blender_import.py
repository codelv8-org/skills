"""Untested Blender adapter. Imports guide data and card mesh into clean scene.
Does not attach roots, create scalp, bake materials or certify exports.
"""
import sys, json, pathlib
import bpy
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
if len(args)!=3: raise SystemExit('Expected GUIDE_JSON CARD_MESH_JSON OUTPUT_BLEND')
guide_path,mesh_path,out=map(pathlib.Path,args)
if out.exists() or out.suffix!='.blend': raise SystemExit('Require new .blend path')
d=json.loads(guide_path.read_text()); m=json.loads(mesh_path.read_text()); guides=d['guides']
if d['units']!='m': raise ValueError('expected meters')
# Use legacy editable POLY splines as a portable visual handoff; explicitly not Hair Curves.
# Native Hair Curves attribute construction depends on build and scalp/UV, and must be separately verified.
for g in guides:
    curve=bpy.data.curves.new('Guide_'+g['id'],'CURVE'); curve.dimensions='3D'
    sp=curve.splines.new('POLY'); sp.points.add(len(g['points'])-1)
    for point,co in zip(sp.points,g['points']): point.co=(*co,1.0)
    obj=bpy.data.objects.new(curve.name,curve); bpy.context.scene.collection.objects.link(obj); obj['region']=g['region']; obj['handoff']='EDITABLE_SPLINE_NOT_ATTACHED'
mesh=bpy.data.meshes.new('CardMesh'); mesh.from_pydata(m['vertices'],[],m['triangles']); mesh.update()
uv=mesh.uv_layers.new(name='HairUV')
for poly in mesh.polygons:
    for li in poly.loop_indices: uv.data[li].uv=m['uv'][mesh.loops[li].vertex_index]
obj=bpy.data.objects.new('HairCards',mesh); bpy.context.scene.collection.objects.link(obj)
bpy.context.scene.unit_settings.system='METRIC'; bpy.context.scene.unit_settings.scale_length=1
bpy.ops.wm.save_as_mainfile(filepath=str(out.resolve()))
print(json.dumps({'status':'HANDOFF_ONLY','blender':bpy.app.version_string,'guide_count':len(guides),'card_faces':len(mesh.polygons),'output':str(out),'not_tested':['native attachment','atlas','render','export']}))
