# v0.7-dev5 reviewed region distribution and tie/collision diagnostic (unreleased)

Keep public 0.6.0 Alpha. The development fixture is synthetic, a closed convex ellipsoid posterior band with 14 retained source guides, not a full head or real-reference crown. Do not promote visual quality from geometric metrics alone.

## Input contract and bounded generation

Use the exact HairIR 0.3.0 and scalp hash, schema "0.7-dev5", explicit approved flag and basis, disjoint per-region triangle IDs, authored unit flow vector per region, max_root_neighbor_m and max_repair_m. Inspect the map against actual scalp and source guide membership. The fixture authors a 118-face posterior band; approval is synthetic fixture provenance, not a human anatomy review. The dense route refuses open/nonconvex meshes, non-verified scalp bindings, ties, mismatched guide samples, mixed clump parents inside a region, and root samples outside the configured neighbor distance. Split reviewed maps by clump before processing. No automatic segmentation, geodesic neighborhood, crown whorl inference, or unobserved-region reconstruction.

Use area-weighted barycentric candidate sampling with deterministic greedy farthest-point selection and inverse-distance blending of up to three same-region guides. Preserve original source root/tip coordinates; project authored flow to face tangent with slight outward bias for generated children. Repair only movable interior knots against supporting planes; reject displacement beyond configured bound (25 mm fixture), length change beyond 15%, degeneracies or unresolved interior intersections. Root/tip constraints apply to repair; the authored child shape itself is new geometry, not a bounded recovery of a real reference.

## Collision and tie scope

Use exact segment clipping against the verified convex scalp hull, excluding a 1e-7 m near-boundary tolerance. This detects segments crossing the interior even when both knots are outside. Do not label the result full anatomical collision, tube clearance, or continuous-time swept collision. Open/nonconvex inputs are rejected rather than silently convexified. For strand overlap, use a KD-tree conservative segment midpoint broad phase with pair cap before allocation, then finite-segment closest distances with constant capsule radius equal to max endpoint radius. Count cross-fiber pairs and nonadjacent same-fiber pairs. This is a conservative contact proxy; diagnostic radii are enlarged. Remaining overlap is not eliminated and no physics simulation is claimed.

The separate tie operator accepts explicit target locations for every declared anchor, checks parent junction consistency, smooth arc-length endpoint displacement, exact shared endpoints, fixed scalp roots, unchanged unrelated tips, length and displacement bounds and rejects convex scalp crossing. It is a kinematic two-guide coupon, not a dense tied groom, attachment to animated bones, multi-frame dynamics or self-collision solver.

## Reproduce

From skill root:
    OPENBLAS_NUM_THREADS=1 python -m unittest discover -s tests -v
    OPENBLAS_NUM_THREADS=1 python scripts/anatomical_fixture.py NEW_OUTPUT_DIR

Run optional verified native Blender 4.5.3 Python module with retained game dependencies:
    python scripts/dense_native.py examples/native-strands/fitted.hairir.json examples/native-strands/inputs/scalp.json NEW_NATIVE_BASELINE
    python scripts/dense_native.py examples/native-strands/fitted.hairir.json examples/native-strands/inputs/scalp.json NEW_NATIVE_CANDIDATE --reviewed-contract OUTPUT/reviewed-contract.json

Native interpolation materializes editable child curves using the Python generator. Geometry Nodes applies surface deformation; no built-in procedural Interpolate Hair Curves claim. Both native renders use the dev4 baseline camera center and matched settings. Nonrigid root attachment is evaluated, but segment collision is measured only at rest. CPU exact-GLB renders use four common orthographic cameras and same radii, 448 curves/8960 points/71680 triangles in both versions.

Local scoped geometry acceptance: occupied faces 14/118 -> 118/118; occupied area 0.114594 -> 1.0; median nearest root spacing 0.235 -> 3.971 mm; interior segment crossings 899 -> 0 (347 -> 0 crossing curves); capsule overlap pairs 162789 -> 8971. Residual overlaps remain. The synthetic tie target offset [0.005,0.007,0.003] m has zero junction error and 1.209% max guide length change, unchanged unrelated tip. 207/207 local regression tests pass. Visual gate REVIEW_REQUIRED. Inspect actual CI for hosted native and regression results; do not claim PASS from instructions.

References: Blender 4.5 Interpolate Hair Curves (https://docs.blender.org/manual/en/4.5/modeling/geometry_nodes/hair/generation/interpolate_hair_curves.html); SciPy spatial ConvexHull and cKDTree query_pairs (https://docs.scipy.org/doc/scipy/reference/spatial.html).
