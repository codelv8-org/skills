# v0.7-dev6 regional half-up and bounded tie poses (unreleased)

Retain public 0.6.0 Alpha. This authored synthetic half-up is a new full-hair-cap fixture, not a real-reference reconstruction or a direct previous-version comparison. The dev5 posterior-band assets and evidence are retained. No claim of production or photorealistic fidelity.

## Regional generation

Run from the skill root:
    OPENBLAS_NUM_THREADS=1 python scripts/regional_groom.py NEW_OUTPUT
    OPENBLAS_NUM_THREADS=1 python -m unittest discover -s tests -v

Use the exact retained closed ellipsoid (center [0,0,.13], axes [.075,.085,.10] m); reject arbitrary scalp geometry. Region labels are an authored synthetic cap, not learned segmentation or anatomical landmark inference. Partition cap triangle centroids into disjoint hairline, temple, crown, side, nape; leave the remaining faces unseeded. Control uses area-weighted random roots, equal density weight and no swirl. Candidate uses area times regional weight, largest-remainder quotas and bounded farthest point sampling from each area's barycentric candidate pool. Candidate density weights are 1.05, 1, 1.4, .95, .85. The operator does not yet accept a general reviewed region/flow contract or infer real whorls or parts.

Sweep top roots toward rear tie slots using scaled ellipsoid great-circle paths and a smooth crown azimuth modulation. Side/nape paths form loose underlayers. Bézier tails continue at the join tangent; bound repair of interior centerline knots against convex scalp, preserving roots, tips and tie knot. 768 continuous curves, 36 control points per curve, 221184 tube triangles in both cases. Diagnostic thick radius .55 to .10 mm. Export exact reimported GLB, NPZ, binding table, HairIR and four common-camera CPU clay PNGs. Each tied fiber is stored in HairIR as one scalp-bound upstream and a tail guide sharing its own explicit anchor, then exported as a single continuous strand. The native materializer verifies reconstruction of every curve from HairIR before writing.

Local geometry acceptance: occupied area per region control -> candidate hairline .6892 -> .8476, temple .7648 -> .8519, crown .6478 -> .9088, side .7409 -> .8501, nape .7145 -> .8034. Median nearest-root spacing 3.9104 -> 6.7586 mm, p05 .9737 -> 2.0009 mm. Both zero convex scalp centerline interior crossings. These are occupancy and sampling metrics, not visual coverage percentages. Candidate allocates 424 tied strands (control 361). Visual gate remains REVIEW_REQUIRED: sparse diagnostic fibers, scalp gaps, simple authored hairline, separated tail/loose layers.

## Kinematic tie and nonconvex diagnostic

Move all candidate tie slots together through three sampled poses (rest, half, full [3,4,3] mm). Smooth weights pin roots and tips and preserve unrelated loose hair; bound displacement <=15 mm and relative length <=15%. Verify exact shared anchor positions and rest/sampled-pose convex segment collision; write moved HairIR/NPZ. Local max junction residual 4.423e-18 m and max length change 1.8538%; no flagged convex interior segments at these three poses. This is not continuous-time collision, physics or a native rig.

Separate nonconvex rest diagnostic accepts closed outward wound nondegenerate mesh, within 2M segment/triangle pairs, and tests nonparallel interior triangle intersections plus solid-angle midpoint winding. Flags 1=surface crossing, 2=inside midpoint, 3=both. Authored concave L-prism four-segment coupon flags [3,0,2,1]. Exact surface boundary/coplanar/tangent cases, mesh self-intersection, radius clearance, continuous sweep, and general nonconvex grooming/repair are NOT certified. Full hairstyle uses only convex ellipsoid, not the nonconvex diagnostic for repair. Do not claim full collision or strand self-collision elimination.

## Native rest materializer

Optional verified bpy 4.5.3 and exact retained dependencies:
    python scripts/regional_native.py OUTPUT/control examples/native-strands/inputs/scalp.json NEW_NATIVE_CONTROL
    python scripts/regional_native.py OUTPUT/candidate examples/native-strands/inputs/scalp.json NEW_NATIVE_CANDIDATE

Real editable native Curves, per-curve exact surface UV and tie-knot index attribute, source HairIR hash, radius, per-face UV islands and shared material. Save/reopen and verify positions/tie attributes. Render actual four matched CPU Cycles views with Principled Hair BSDF and scalp clay proxy. Native dynamic tie constraint and GN procedural interpolation not implemented here. Native result requires executed evidence; do not infer PASS from harness. Local 217/217 regression tests pass. CI reproduces fixture and native rest renders.

Remaining: real reference full-head landmark/region approval, calibrated part/whorl and hairline reconstruction, cohesive realistic dense shading and reduced overlap, general nonconvex clearance/repair, native tie rig, GroomLab, hardware FPS/VRAM, independent Chat/Agent, permanent Catalog/Archify/overview before release.
