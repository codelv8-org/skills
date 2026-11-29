# Evidence and repair gates

Use PASS only when required evidence exists for exact candidate. Otherwise FAIL (tested failure), PARTIAL (incomplete), NOT_TESTED or BLOCKED. A render alone is not evidence of export/runtime. Provisional targets are not industry standards.

| Gate | Evidence / criteria | Repair |
|---|---|---|
| G0 runtime | Backend exact build, approved compute location, installed tool hashes, per-capability smoke evidence, license, budgets | Verified GroomLab/CLI fallback, explicitly labeled diagnostic or plan |
| G1 reference/scalp | calibrated front/side/back/both 3/4 masks; hairline/part/tie landmarks, scalp non-overlap UV; intended scalp coverage; all roots anchored | reauthor scalp, region field and primary guides |
| G2 groom | region-conditioned guides, no visible face/ear/neck penetrations or floating roots, coherent volume, tapered fibers, controlled asymmetry, shadow/highlight test | adjust section/weight/paths; shader only after geometry |
| G2 motion (if required) | rest vs head turn/wind, roots/tie stay pinned, no severe clipping/explosion, guide length ratios/settling measured | lower proxy count, tune substeps/colliders/pin/damping or bones |
| G3 cards/atlas | actual evaluated tris, UV bounds and intended sharing, normals/tangents, density/overdraw, swatch gutters, alpha at near/far, LOD | refit cards, texture/dilation/coverage mips, shader/cutoff |
| G4 delivery | editable master saved/reopened; exact export reimported, textures/alpha/rig/scale measured; target device/viewer frame-time capture | repair export/material/LOD, rerun affected gates |

Provisional reference target for calibrated camera: silhouette contour 2–4% head height, tie point 2%, part/hairline 1–2%, back length 3%. Use same masks and normalized head height; quantify mean and max; inspect visually at intended camera. Exclude unobservable zones and record uncertainty. Root tolerance relative to head scale, e.g. <=0.5 mm for an approximately 24cm adult head as diagnostic start, verify actual body/mesh units. Collision inspection must distinguish intended root embed and tie contacts from unwanted penetrations. Measure scalp gaps via intended region surface/ray test. Never certify on root distance alone.

Typical failures: helmet hair -> break uniform lift/clump widths; spaghetti -> shape coherent secondary clumps; flat sheets -> curved ribbon and variation in roll; dark halo -> RGB dilation, alpha mip coverage; plastic -> tangent and roughness/strand shader; wrong part -> region filtering; disconnected tail -> tie anchor; scalp gaps -> dense base/root coverage; shrinking LOD -> protect silhouette cards; clipping -> collider/path correction; shading flip -> reimport and verify normal convention. Reproduce seed and hash results. Keep gate results and renders under versioned output, not overwritten by repairs.
