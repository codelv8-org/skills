# v0.7-dev6 regional half-up evidence (unreleased)

Actual scoped benchmark at [source commit 96263fb](https://github.com/codelv8-org/skills/commit/96263fb5272698a2ab488335c2affbf11af20cec). See [measured QA JSON](qa-evidence.json). Public version remains 0.6.0 Alpha.

![Actual native Cycles candidate hero render, resized to 256px](native-candidate-thumb.webp)

- [Regional/native CI](https://github.com/codelv8-org/skills/actions/runs/46375232403) and [complete actual BLEND, GLB, HairIR, four-camera matched renders and QA artifact](https://github.com/codelv8-org/skills/actions/runs/46375232403/artifacts/15356750497).
- [Regression/package CI](https://github.com/codelv8-org/skills/actions/runs/46375232311) and [exact skill archive](https://github.com/codelv8-org/skills/actions/runs/46375232311/artifacts/15356177066): 217/217 local and CI tests; validated 303-file package content identical to CI archive. Full binary artifacts retained 14 days; reproduce from pinned source and workflows. A small actual native hero thumbnail is permanently retained here; full binary showcase still pending.
- Equal 768 curves / 27648 points / 221184 triangles: authored ellipsoid, five scalp regions, new same-fixture control/candidate comparison. Crown occupied scalp area .6478 -> .9088, all regions improve, median root spacing 3.9104 -> 6.7586 mm. Zero convex scalp interior segment crossings in both. Local and CI geometry metrics including GLB SHA256 match exactly. Not a dev5 version comparison or real-reference likeness.
- 424 explicit per-fiber tie anchors, three sampled kinematic poses [3,4,3] mm final displacement; max junction residual 4.423e-18 m, max length change 1.854%, no convex centerline crossings at sampled poses. HairIR 1192 records represent 768 continuous curves, not extra strands. Separate concave L-prism four-segment coupon [3,0,2,1]; not general nonconvex repair or time-swept clearance.
- Native Blender 4.5.3 LTS CPU Cycles materialized both 768-curve variants, saved/reopened with ~7.45 nm maximum coordinate error, retained tie-knot attributes, and rendered four matched views each. Rest attachment metadata is not native dynamic rig proof. Visual gate REVIEW_REQUIRED: sparse diagnostic fibers, scalp gaps, simple authored hairline, separated tail/loose layers, pale shader appearance. No real-reference, GroomLab, independent AI Agent or physical GPU claims.

Keep PR #13 draft. No private reference data used.
