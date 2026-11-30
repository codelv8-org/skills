# Actual CC0 anatomical-template head diagnostic (unreleased)

Input: licensed MakeHuman hm08 base mesh, pinned commit and license in [reference contract](../../references/anatomical-template.md), and the exact prior local selected landmark ROI GLB (`3d5d9c0116e97cdeedf46d34d44ec23082628026111ff280a5fe20ccfa52b8c4`). Acquisition CI run 46423896445 / artifact 15380710120. Actual Chat-hosted CPU output, not independent Agent. Default remains original body authoring; this is an optional authorized-template experiment.

![Actual locked-camera smooth-normal comparison](comparison.jpg)

![Selected actual quad overlay](wireframe.jpg)

| Trial | Total triangles incl. eyes | Anterior ROI RMS (mm) | P95 (mm) | Status |
|---|---:|---:|---:|---|
| Prior landmark GLB | 156180 | 12.523524 | 22.996017 | Baseline |
| Aligned CC0 L2 | 142448 | N/A | N/A | Reference |
| Excessive L1 deformation | 38972 (before export) | 5.680393 | 13.241122 | Rejected |
| Stylized L2 | 142448 | 0.960419 | 2.479823 | Eligible |
| Stylized L1 | 38972 | 0.944051 | 2.428167 | Selected diagnostic |

Actual extracted cage: 4324 vertices, 4301 polygons (4292 quads), 46-vertex closed planar neck cut. Selected skin: 17248 vertices, 17246 quads / 34492 triangles, plus two independent 1122-vertex / 2240-triangle eye helper derivatives. 10422 protected skin vertices and both eye geometries exact. Same-style L1 vs L2 sampled P95 0.127679 mm (gate 0.8 mm). 24000 samples per comparison, 12000 in each direction; not independent likeness. Maximum movement 4.380350 mm; adverse 35.042793 mm rejected. Exact GLB SHA-256 `5a1aa008f3584e3cbde37adeaa7756bf93627df084344be7d06e3f1c2e227651`. All 3 exact re-read parts pass closed-manifold topology. 21 targeted tests; complete body regression suite 239/239 PASS locally (Python 3.13.5). Source and previous GLB unchanged. Actual generation, surface measurement, compile and renders 26.862 seconds in local hosted CPU runtime. No additional paid external API, platform entitlement unverified.

See `report.json`, `tests.txt`, `UPSTREAM-LICENSE.md`. Reference is a public authored mesh, not real-person scan; metric measures proximity to the aligned template used to construct the candidate. Surface/eye clearance, mouth interior, iris/cornea, character-specific Donghua visual acceptance, production deformation, UV/PBR, independent AI Agent and target-device testing remain open. No scalp change or replacement of the old master. Version remains 3.4.2 Alpha. CI on prior replay recovery commit 58b0331 passed all four workflows, including exact v3.4.2 browser/coverage; new reference branch CI must reproduce separately. No new release or promotion.
