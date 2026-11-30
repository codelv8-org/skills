"""Run in Blender, not system Python. This adapter is not runtime-tested in v0.1."""
import json, sys, platform
try:
    import bpy
except ImportError:
    print(json.dumps({'status':'BLOCKED','reason':'bpy unavailable'})); sys.exit(2)
print(json.dumps({'blender':bpy.app.version_string,'build_hash':str(bpy.app.build_hash),'background':bpy.app.background,'os':platform.platform(),'hair_curves_collection':hasattr(bpy.data,'hair_curves'),'curves_type':hasattr(bpy.types,'Curves'),'curves_add_method':hasattr(getattr(bpy.types,'Curves',object),'add_curves'),'enabled_addons':sorted(bpy.context.preferences.addons.keys()),'status':'PROBE_ONLY','note':'Asset group names, sockets, operator.poll and solver still need scene-specific tests'},indent=2))
