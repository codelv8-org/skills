# v0.9-dev1 render density and clump cohesion (unreleased)

## Contract and limitations

Use the exact v0.8-dev4 synthetic ellipsoid Half-up fixture (768 curves, 36 knots per curve, 424 original tie slots). Validate unchanged HairIR 0.3.0 scalp hash, matching NPZ and per-fiber bindings, approved region and exact GLB vertex/index reimport. The dense sidecar is an inferred render layer, not a replacement HairIR, a denser game asset, automatic real-photo reconstruction or an arbitrary scalp adapter. Real scalp and hairline, fiber-radius clearance, self-collision, native dynamic ties and independent Agent remain untested. Keep the master HairIR and runtime GLB byte-identical.

## Reproduce

From the skill root with the retained game requirements:

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 python scripts/scalp_completion.py NEW_SOURCE
    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 python scripts/production_density.py NEW_SOURCE/completed examples/native-strands/inputs/scalp.json NEW_DENSITY --count 6144
    python -m unittest discover -s tests -p test_production_density.py -v

The density script accepts the completed fixture directory and exact scalp JSON. Default 6144 render curves, hard cap 8192; at least five children if expanding. Preserve every original guide coordinate, root and tie point. Allocate additional roots across the five approved regions using triangle area and authored weights (1.30/1.15/1.10/.95/1.0). Systematic area strata and barycentric samples, same-region three nearest guides and a dominant nearest guide weight. Blend the paths, transport root mismatch with bounded early fade, add small correlated tail waves and sparse tail flyaway perturbations. Children have inferred provenance and a three-guide weight map. The Nape remains prior-driven, not observed. Preserve tie class and blended child rest slot; no live tie rig. Radius taper and seeded variation use diagnostic effective radii, not measured physical fibers. Strict convex centerline check, bounded 8 mm interior repair preserving root/tip and tie, reject failed children. This does not prove volume clearance or eliminate fiber overlap.

Measure visible approved scalp cap pixels using the scalp-only depth buffer and hair tube z-buffer. Compare same dark diagnostic shading, cameras, image size and cap but different curve count AND radius; use actual four-sided tubes in chunks rather than export a million-triangle dense runtime GLB. Accept only >=97% requested curves, mean visible cap coverage gain >=.10, each view drop <=.02, and <=.08 dense visible pixels outside a 14px dilation of baseline visible hair mask. Keep failed diagnostic and select the existing source instead on failure. These are scoped render-density gates, not photorealism or a physical silhouette fit. Count, memory bytes, provenance, SHA256 of sidecars and camera comparison retained.

## Optional native QA

    python scripts/production_native.py NEW_DENSITY examples/native-strands/inputs/scalp.json NEW_NATIVE

Require verified Blender 4.5.3 LTS (bpy) and actual output reports. Materialize editable native rest Hair Curves, exact surface UV, radius, primary source guide and tie knot attributes. Check sidecar hashes and exact float32 attributes after save/reopen. Three matched studio variants: legacy material on 768 original guides; darker direct-color shader on the same guides; same darker shader on dense layer. This separates appearance and density changes, but does not estimate physical material under known light. The darker shader uses Dev2-inspired direct color with authored roughness and roughness variance; no photo fit claimed. Render 4 views each using CPU Cycles. No native GN interpolation or live constraints tested. Record actual render evidence before claiming native PASS. No GLB hair shader parity, hardware FPS or VRAM assertion.

References: Blender 4.5 LTS Interpolate Hair Curves (https://docs.blender.org/manual/en/4.5/modeling/geometry_nodes/hair/generation/interpolate_hair_curves.html), Clump Hair Curves (https://docs.blender.org/manual/en/4.5/modeling/geometry_nodes/hair/guides/clump_hair_curves.html) and Principled Hair BSDF (https://docs.blender.org/manual/en/4.5/render/shader_nodes/shader/hair_principled.html). Independent Python implementation inspired by these concepts, not use of those GN nodes.

Local actual fixture: 6144 curves, 221184 points, 5376 children, 12 repairs, zero rejection, zero convex centerline crossings, 112 tagged flyaway children. Cap coverage front .4040->.7670, side .6144->.8693, rear .8215->.9707, hero .6655->.9064. Mean gain .2520. 768 master guides and exact GLB preserved. Visual gate REVIEW_REQUIRED: visible sparse front edge and regular separated layers, synthetic head; material and native execution require verified hosted results. Public release unchanged.
