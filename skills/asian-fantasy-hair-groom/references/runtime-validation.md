# v0.7 development milestone 3 — runtime gates (unreleased)

Run only on verified hosted resources or explicitly approved local execution. No mandatory bpy, browser, paid service or DCC dependency for the CPU route. Keep the public version 0.6.0 Alpha until release review. Source files are synthetic, not a reference-match or independent AI Agent benchmark.

## Static asset QA

From skill root:
    python scripts/runtime_asset_qa.py examples/visual-feedback/selected-lods OUTPUT_JSON

Checks the retained selected LOD0/1/2 GLBs (840/392/168 triangles) using exact binary chunks, supported contiguous indexed attributes, nondegenerate triangles, finite UVs and unit vertex normals, embedded PNG, alpha MASK/cutoff/doubleSided, three map dimensions and decoded normal lengths. Narrow hair fixture auditor, not a general Khronos glTF validator. Does not validate all glTF semantics. Computes whole-atlas BOX mip alpha coverage and uncompressed RGBA8 full mip allocation estimate (not measured VRAM, texture compression, engine mip sampling or per-tile coverage). No authored tangents in retained cards; browser tests use engine derivative tangent frames. Retained alpha coverage 26.61% at 512², 28.23% at 256², 48.44% at 8² and zero at 1²; review required. All three LODs use three 512² maps; 4,194,300 bytes per independent set, excluding geometry/overhead and sharing. Five new tests pass locally, full local suite 189/189.

## Blender native gate

Use Blender 4.5.3 Python module (Python 3.11) in an isolated hosted runner:
    python scripts/blender_native_qa.py HAIRIR_JSON SCALP_JSON LOD0_GLB NEW_OUTPUT_DIR

Use exact verified scalp and all scalp-barycentric guides only, no tie roots in this adapter. Create a real Curves datablock, poly control points, non-overlapping per-face attachment UV islands and surface_uv_coordinate attribute, rest_position and Deform Curves on Surface node. Test evaluated rest positions and shape-key translation of the scalp, then save/reopen native .blend and remeasure rest positions. Separately import/export/reimport the existing card mesh; do not represent this as exporting native hair curves. The roundtrip tests triangle count and UV presence only; material parity and native curve-to-card conversion remain separate. No dense interpolation, deforming anatomical pose, rig, Cycles hair shader, render, tie graph, DCC bake or GroomLab proof. A probe is not a pass. Cite Blender API 4.5 Curves and Deform Curves on Surface documentation.

## Browser engine gate

Use an isolated npm prefix with three@0.180.0 and playwright@1.55.0, and a verified Chrome binary (CHROME_BIN if not /usr/bin/google-chrome). No CDN dependencies in the diagnostic. From skill root:
    node scripts/engine/run.cjs DEPENDENCY_PREFIX examples/visual-feedback/selected-lods NEW_OUTPUT_DIR

Actual GLTFLoader, WebGL2, MeshStandardMaterial. Validate imported geometry/material, four matched angles, alpha test on/off and normal-map on/off differences, actual mip sampling versus base linear filter at 512/256/128/64/32 pixel frame sizes, draw counts and synchronous render+finish duration. Additive alpha-surviving fragment layer proxy with depth disabled (8-bit saturation recorded), not shader invocation or hardware overdraw counter. Software SwiftShader timing is not mobile or physical GPU FPS. VRAM remains NOT_MEASURED; static RGBA8 estimate is separate. PNGs come from actual scene; no head/scalp visible in this card-only diagnostic. No real reference likeness certification.

## Status / workflow

Local environment has no bpy/Blender/GroomLab and Chromium WebGL2 context creation failed, network unavailable for external dependency installation. Static/compile/syntax tests performed locally; native/browser execution initially NOT_TESTED. Separate read-only GitHub Actions jobs install pinned dependencies and retain reports on failure. Inspect actual job outputs and exact asset hashes before promoting any scoped gate. Retain failed evidence. Browser and DCC tests are automated runner tests, not an independent AI Agent execution. Native grooming, real-reference calibration, anatomy/collision, physical GPU FPS/VRAM, catalog/Archify/overview release update remain pending.

Official references:
- https://docs.blender.org/api/4.5/bpy.types.Curves.html
- https://docs.blender.org/manual/en/4.5/modeling/geometry_nodes/curve/operations/deform_curves_on_surface.html
- https://pypi.org/project/bpy/4.5.3/
- https://threejs.org/docs/#api/en/renderers/WebGLRenderer
