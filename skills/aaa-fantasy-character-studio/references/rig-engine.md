# Rig and engine integration

Maintain stable deformation skeleton names, hierarchy and bind/retarget poses. Normalize weights and target influence cap (commonly four; verify). Use actual head joint and source-to-head transform for HairIR; rigid head weights only in current adapter. Keep body rig independent; companion owns hair chains and dynamics. Rigid accessories only in scoped outfit. Face expressions/eye tracking/teeth if scoped. Native MeshIR supports translation-only bind and explicit tracks, not automatic IK or simulation.

Pose battery: neutral, elbows bent, arms raised, shoulder twist, step, deep knee bend, torso twist, wrist grip, head turn/tilt and requested actions. Inspect actual deformation, face and body/hair collision, root motion; record clip length, FPS, sampling and root-motion/loop conventions. No invented clips. Animation requires real verified deformation evidence even if GLB contains tracks.

- Unreal: verified free-compatible tools for skeletal FBX, retarget pose/scale, normal-Y and imported animation; no FBX without verified backend.
- Unity: actual importer, Humanoid/Generic mapping, scale, clips and shader remap; check target pipeline.
- Three.js: GLB Y-up embedded images, supported materials/skinning; inspect exact GLTFLoader/renderer, Khronos Validator; verify body/hair separate mesh assembly, texture/alpha, actual p50/p95 device performance and memory. No assumptions based on polygon count.
- Godot/other engines: verify exact version, axes, scale, skeleton, material, animation and LOD.

Render exact neutral clay front/back/both side/three-quarter and face/attachment closeups, wireframe, UV checker, normal/AO maps, PBR, deformation as implemented. Validate exact export surface with verify_export.py and actual companion root checks separately. Keep actual reimport and target measurements, tools/licenses, source and hashes. Deliver editable MeshIR/code or BLEND only when available, GLB/FBX when supported, source maps, rig/animation, handoff and QA. No production-ready if target checks missing. References: https://github.com/KhronosGroup/glTF-Validator ; https://threejs.org/docs/ ; https://docs.godotengine.org/ .
