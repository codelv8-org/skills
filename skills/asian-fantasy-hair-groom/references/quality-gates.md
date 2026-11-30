# Evidence and repair gates

Use PASS only when required evidence exists for exact candidate. Otherwise FAIL (tested failure), PARTIAL (incomplete), NOT_TESTED or BLOCKED. A render alone is not evidence of export/runtime. Provisional targets are not industry standards.

| Gate | Evidence / criteria | Repair |
|---|---|---|
| G0 runtime | Backend exact build, approved compute location, installed tool hashes, per-capability smoke evidence, license, budgets | Verified GroomLab/CLI fallback, explicitly labeled diagnostic or plan |
| G1 reference/scalp | reviewed masks/crops, explicit unknowns, axial orientation coverage; calibrated front/side/back/both 3/4 masks; hairline/part/tie landmarks, scalp non-overlap UV; intended scalp coverage; all roots anchored | reauthor scalp, region field and primary guides |
| G2 groom | region-conditioned guides, no visible face/ear/neck penetrations or floating roots, coherent volume, tapered fibers, controlled asymmetry, shadow/highlight test | adjust section/weight/paths; shader only after geometry |
| G2 motion (if required) | rest vs head turn/wind, roots/tie stay pinned, no severe clipping/explosion, guide length ratios/settling measured | lower proxy count, tune substeps/colliders/pin/damping or bones |
| G3 cards/atlas | actual evaluated tris, UV bounds and intended sharing, normals/tangents, density/overdraw, swatch gutters, alpha at near/far, LOD | refit cards, texture/dilation/coverage mips, shader/cutoff |
| G4 delivery | editable master saved/reopened; exact export reimported, textures/alpha/rig/scale measured; target device/viewer frame-time capture | repair export/material/LOD, rerun affected gates |

Provisional reference target for calibrated camera: silhouette contour 2–4% head height, tie point 2%, part/hairline 1–2%, back length 3%. Use same masks and normalized head height; quantify mean and max; inspect visually at intended camera. Exclude unobservable zones and record uncertainty. Root tolerance relative to head scale, e.g. <=0.5 mm for an approximately 24cm adult head as diagnostic start, verify actual body/mesh units. Collision inspection must distinguish intended root embed and tie contacts from unwanted penetrations. Measure scalp gaps via intended region surface/ray test. Never certify on root distance alone.

Typical failures: helmet hair -> break uniform lift/clump widths; spaghetti -> shape coherent secondary clumps; flat sheets -> curved ribbon and variation in roll; dark halo -> RGB dilation, alpha mip coverage; plastic -> tangent and roughness/strand shader; wrong part -> region filtering; disconnected tail -> tie anchor; scalp gaps -> dense base/root coverage; shrinking LOD -> protect silhouette cards; clipping -> collider/path correction; shading flip -> reimport and verify normal convention. Reproduce seed and hash results. Keep gate results and renders under versioned output, not overwritten by repairs.


## 0.3 vision and HairIR sub-gates
- V0 input integrity: distinct source/crop, binary reviewed mask, explicit observation basis, file hashes. Manual polygons are approximate; exclude unsupported fine wisps and occluded areas. G1 remains PARTIAL from a 2D analysis alone.
- V1 orientation: unsigned modulo-pi field, valid-mask and coherence; <20% coverage = LOW_COVERAGE (provisional), reject flat or boundary-contaminated regions and repair/manual guide author. No automatic depth/sign claim.
- V2 camera: only calibrated orthographic affine and confirmed correspondences; reject rank/conditioning/reprojection errors. Mask IoU/contour only with actual matched camera. Do not report a reference match on synthetic self-comparison.
- IR: schema + semantic validation, exact frame, unique IDs, no cycles, positive widths, finite values, verified root distance when bound to actual hashed scalp, tie continuity. Separate measured/unknown fields. Source master preserved; loss-aware adapter report. Zero guides block card compilation. Native graph and backend parity require actual tested conversion, not schema PASS.

## v0.4 extra checks
G1 stroke fit: verified mask hash, signed reviewed indexed samples, calibrated camera rank/condition, exact scalp root and residual; single-view prior explicitly inferred. G2 strand geometry: nonempty HairIR, exact scalp hash, same-triangle sibling binding, region and tie pins, budget, nondegenerate tubes and exact GLB reimport. Analytic proxy sample correction is not full collision. Visual fidelity still requires matched references; aliasing, gaps and weak crown distribution are FAIL/PARTIAL, not resolved by raw counts. Offline strand master is not a game LOD; preserve card path and run G3/G4 separately.

## v0.5 extra checks
- Reviewed root occupancy is not visual scalp coverage; require exact approved region/scalp, bounded barycentric edits, preserved tips/ties, re-groom and inspect. Mark UNKNOWN if no mask.
- Projected swatch atlas: source centerlines/radii and bindings verified, unique fiber IDs vs projected duplicates, padded rectangles, zero-alpha gutters, exact embedded RGBA/normal/MR and UV reimport, strict descending LOD budgets. Approximate local normals, authored roughness, AO NOT_BAKED. Offline per-tile mip candidate scaling does not certify runtime mip chains. Compare actual matched-view strand vs LOD masks and angularity; REVIEW_REQUIRED when degraded.
- Guide proxy: pin drift, maximum relative segment stretch and unpinned sampled ellipsoid projection; no claim of rod/dense/anatomical/swept/self collision. PASS_PROXY_ONLY is not full G2 motion.

## v0.6 visual feedback and rollback

Require approved matched calibrated masks (at least two independent lateral views), immutable source/scalp and mask hashes, bounded region edits, exact regenerated export reimport, all-view IoU/contour and root/tie checks. Reject clipped or unreviewed masks, score gains with excessive per-view regression, root/tie changes and bounds violations. Report absolute 2D target gate separately; human visual approval and anatomical collision remain pending. For same-master uniform/adaptive LOD compare exact exported files, equal triangle counts, identical atlas, camera, scale and alpha convention; choose adaptive only when per-view guard passes. Preserve rejected trials and selected SHA. Chord error reduction is not reference fidelity or engine performance.
