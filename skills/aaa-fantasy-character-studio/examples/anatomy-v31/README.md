# v3.1 continuous body prototype — measured evidence

**Release: Alpha; output: PROTOTYPE, independent anatomical review required.**
Original symmetric adult Xianxia/Donghua A-pose study with no supplied real reference. CPU generation on ChatGPT-hosted development runtime, Python 3.13.5 and preinstalled NumPy 2.3.5, SciPy 1.17.0, scikit-image 0.26.0. No external paid API or additional tool charge; actual provider free entitlement unverified. No local user generation. No scalp hair.

![Actual v3.0 vs v3.1 renders](version-comparison.png)

The v3.0 synthetic fixture had 6 separate closed mesh modules and 5,040 triangles. The v3.1 continuous prototype has 1 connected surface, 132,850 triangles and 66,427 vertices. Same fixed orthographic camera and clay renderer, related synthetic body brief, not a matched real-reference visual-fidelity test. Higher triangle count is not higher certified quality or runtime readiness.

![Actual initial, selected and adverse candidate renders](refinement-comparison.png)

The initial, selected and adverse v3.1 candidates use the same geometry method, camera and grid. Explicit synthetic front waist and side chest contours were authored after first visual review; not independent real reference evidence. Mean ROI IoU 0.900131 -> 0.975797; front contour error 1.3109 -> 0.2926 px, side 1.2012 -> 0.3155 px. Adverse candidate rejected for both view regressions; selected exact GLB SHA-256 `c3e1447647b77c89b460734d61075388a9bece4f0353b2d27726278bedd7891a`. Face relief was an unscored authored adjustment, not measured face fidelity.

QA: 74/74 tests, 0 skips. Closed consistently oriented edges, zero duplicate/degenerate faces, Euler 2; no general self-intersection or vertex-link proof. Conservative crown from actual continuous skin: 2,127 triangles, 1,117 vertices, zero attachment UV overlap, exact GLB rest-surface check PASS, 13/13 companion root probes PASS and intentional 1 mm offset rejected. Actual companion validator and schema Git blob hashes in `qa.json` match the HairIR 0.3.0 contract used by Hair Groom v0.6.0. No actual groom, pose deformation or collisions tested. Crown is not full anatomical hairline. See [QA](qa.json), [selection report](selection-report.json), [version metrics](version-comparison.json), [test log](tests.txt), [exact export check](export-surface-check.json) and [companion root check](companion-root-check.json).

Reproduce exact candidate exports and mask data with the [anatomy reference](../../references/anatomical-body.md), three example specs under assets/ and scripts. The full MeshIR/GLB archive is distributed separately in the Chat deliverable; this repository example stores actual renders, metrics and reproducible inputs/scripts. Independent AI Agent, matched real-reference comparison, complete facial/hand/foot anatomy, production retopology, general UV/PBR, humanoid rig/animation, hair swap, native DCC, engine performance: NOT_TESTED or REVIEW_REQUIRED. Do not label AAA/game-ready or Stable.
