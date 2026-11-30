# Roadmap

## Previous — 3.1.0 Alpha
- Bounded CPU continuous anatomical prototype, closed edge topology, micro-edge repair, 74 tests, exact GLB and HairIR crown verification. Actual synthetic ROI feedback accepts revised candidate and rejects adverse candidate. Prior v3.0 baseline preserved.
- Remaining G2 gaps: independently reviewed stylized face, distinct eye structures, fingers/toes, credible landmark-driven fit to authorized calibrated references, full reviewed hairline/nape. No production release from prototype.

## Previous — 3.2.0 Alpha: Surface & Deformation diagnostic
- Protected-head triangle reduction, float32 overlap repair, sampled normal/AO and procedural skin maps, explicit 20-joint skeleton, continuous weights and exact GLB pose checks. Previous master and scalp bytes preserved.
- Still REVIEW_REQUIRED: independently reviewed head/eye/hand/foot anatomy, artist quad loops and UV packing, subpixel islands, dense bake, facial/finger rig, residual extreme arm-flex triangles, collision and native/engine acceptance. Do not interpret technical prototype as completed production gates.

## Previous — 3.3.0 Alpha: Cross-skill Character Assembly diagnostic
- Exact companion HairIR 0.3.0 validation and card compilation; frozen character/scalp revision/hash/groom manifest, immutable 27-file runtime, native shared-skin assembly of two distinct card assets, A-B-A byte-identical restoration and stale rejection.
- 125/125 unit tests, 13 fixed pose samples per style; all selected sample penetrations <=1 mm, exact animated roots/ties <=1 um. Baseline and adverse collision candidates rejected. Actual matched version, repair, swap and pose renders retained.
- PARTIAL: existing conservative crown only, no full anatomical hairline. Stiff planar ribbons/poor side coverage, no native strands, alpha atlas or hair dynamics, no continuous collision. Body anatomy and remaining v3.2 deformation remain review-required. No production gate waiver.

## Previous — 3.4.1 Alpha maintenance (PARTIAL): Visual fidelity and production gap closure (PARTIAL)
- Authored expanded synthetic scalp disk, seven regions, revision 3; exact legacy attachment verification and immutable welded geometry/pose parity. Actual companion fibers, projected MASK atlas and three hair LODs; exact LOD0 assembly, source/texture checks, sampled collision repair and fixed-camera coverage comparison.
- Technical diagnostic candidate selected, production visual gate remains REVIEW_REQUIRED. Front/side hair coverage improves but back regresses; insufficient front coverage and stylized card appearance. No approved anatomical hairline or real-reference likeness.

## Current — 3.4.2 Alpha maintenance (PARTIAL)
- Prior v3.4.1 all three GitHub CI suites passed, including Khronos validator and Three.js software WebGL on exact v3.4.1 GLBs.
- Synthetic coverage gate closed: 70.72% to 93.78%, all 4 views >=90%, no view regression. Actual guide repair, 227 guides, 7,264 fibers, 681 swatches, three LODs, 39 sampled poses and zero >1 mm across 3,659,240 samples. 165 body tests PASS; new 227-guide proxy passes, no anatomical collider. Exact v3.4.2 Khronos/Three.js software WebGL CI PASS at 40f56208 (run 46412471083).
- Natural hair/face anatomy and remaining production gates OPEN; no next milestone.

## Unreleased experiment — head ROI (no roadmap advance)
- Isolated 1.8 mm head ROI with separate closed eyeball meshes; 10 targeted tests passed in Chat-hosted CPU execution. Both final diagnostic meshes pass exact native re-read topology; visual anatomy remains REVIEW_REQUIRED.
- See [experiment](examples/face-roi-maintenance/README.md) and [reference intake and gates](references/face-roi-maintenance.md). The installed runtime used older compiler/renderer modules; exact branch CI must reproduce independently. Do not replace the accepted full-body master or scalp revision 3.
- No production approval, new version or milestone advancement. The approved real-reference anatomy and natural groom remain the next blocking gates.

## Unreleased landmark-driven refinement (no roadmap advance)
- PR #15 isolated Head ROI CI PASS, run 46416222981; actual exact CI source and GLB reused. 16 synthetic landmarks, 22/22 targeted tests, bounded interpolation and local sliver repair, 59,107 exact protected vertices, eye geometry unchanged. [Actual evidence](examples/landmark-roi/README.md).
- Reviewed orthographic intake contract added and tested structurally on synthetic images; actual authorized reference and production anatomy still REVIEW_REQUIRED. Do not use the diagnostic as master. Next close reference calibration/visible correspondence, orbital/cheek anatomy, clearance and independent visual review before rebind and full-body/hair gates.

## Maintenance closure / no roadmap advance
- PASS sampled diagnostics: 153 body tests, 159 companion tests (floating-point CI assertion repaired without changing the root validator), exact elbow repair 3 to 0 extreme faces, LOD0/LOD1/adaptive LOD2 assembly at 39 poses and zero samples deeper than 1 mm. Proxy-only guide simulation passes after step-size refinement; no anatomical collider.
- OPEN: real-reference anatomy and anatomical hairline, natural groom and reference-based visual acceptance, artist quad/UV, dense PBR, face/finger rig, continuous and hair-hair collision, dense hair dynamics, independent AI Agent, target-device performance, verified free entitlement and legal review. Do not declare closed solely from synthetic diagnostic passes. Keep the next milestone frozen pending closure or an explicitly approved scope change.
- See [maintenance evidence](examples/maintenance-v341/README.md).

## Next — 3.5 (FROZEN): Reference-driven anatomy, scalp and motion acceptance
- Independently review actual reference-driven body/face/eyes/ears/hands/feet and anatomical hairline; repair earliest failed anatomy gate before surface/rig. Keep source master and all old scalp revisions, explicitly rebind on accepted change.
- Artist/deformation-aware quad loops, UV, dense bake and skin lookdev; resolve three residual arm-flex faces and test facial/finger motion. Companion owns improved clump structure and strand/card materials; improve front coverage without hiding regressions. Evaluate true secondary motion and continuous body/hair and hair-hair clearance using a verified free backend. Keep blocked gates honest.
- Use actual matched real-reference renders and independent review; test target-engine alpha/mips, animation, LOD and performance if available. Do not promote on synthetic coverage alone.

## 4.0: Production candidate
- Matched actual AI Chat vs independent AI Agent on same input/camera and real reference; compare actual engine load, LOD, frame time and resource use. Preserve matched previous/current evidence. No Stable without all production gates.

## Beta gate
Full-body topology, UV, material maps, realistic deforming rig and animation, verified actual hair assembly and swapping, collider and engine tests, cost/entitlement evidence. Measured performance and reproducibility; no automatic paid fallback.

## Stable gate
Independent matched Chat vs Agent benchmarks, actual previous/current comparison on same reference, license/cost manifest, complete catalog/Archify/ZIP, verified production acceptance. Native DCC/FBX only if supported. No AAA claims without appropriate measured and visual evidence.

## Long-term
Modular adult body, face, scalp and costume assets; interchangeable hair via versioned handoff; repair loops for morphology, topology, UV, skinning and LOD. Remain platform-agnostic and require actual execution.

## Unreleased replay recovery - no roadmap advance
- Actual failed-CI variant recovered to the byte-identical historical v3.4 selected GLB. 218/218 local tests; 39 selected maintenance LOD poses and 3,610,880 samples PASS. See [evidence](examples/groom-replay/README.md).
- Keep v3.5/v4.0 frozen: full downstream v3.4.2 CI, real-reference face/body anatomy, natural hairline/groom, production topology/UV/PBR, facial/finger rig, continuous/dense motion, independent Agent and target-device acceptance remain required.

## Unreleased anatomical-template experiment - no roadmap advance
- Full prior replay recovery closed in CI: 58b0331 four suites PASS; exact v3.4.2 coverage and software browser QA reproduced.
- Optional authorized CC0 geometry-template route [actual evidence](examples/anatomical-template/README.md) creates a more anatomically structured head candidate, retains quad control cage and maps, 239/239 local tests. Exact template distance and same-style reduction gates pass; visual anatomy remains REVIEW_REQUIRED. New exact branch CI pending at authoring.
- Next: independently approved character-specific front/profile/three-quarter reference, assess explicit correspondences and contours, eyelid/globe and lip/teeth clearance, body neck integration; preserve prior body/scalp/HairIR and rebind only after accepted anatomy. Natural hair, UV/PBR, facial/finger rig, dense dynamics, independent Agent, device and entitlement gates remain open. v3.5/v4.0 FROZEN.

## Unreleased ocular refinement - no roadmap promotion
- Exact previous licensed anatomical-reference CI passed (46426207349; baseline L1 and Khronos zero errors). Optional [ocular diagnostic](examples/ocular-refinement/README.md) now passes local bounded skin deformation, retained quad topology, exact GLB round-trip, sampled anterior clearance and frontal exposure gates. 261/261 local tests; independent ocular CI pending.
- Next: approved character-specific reference and held-out visual evidence, anatomical iris/cornea and lid margin/tearline, oral cavity/lips/teeth and blink/gaze rig with full-socket and continuous QA; then neck/body integration and explicit scalp/HairIR rebind. Artist UV/PBR, independent Agent, device and entitlement gates remain open. v3.5/v4.0 frozen.

## Unreleased layered ocular diagnostic - no promotion
- Exact prior ocular CI passed (46429641208, artifact 15382553631); four prior GLBs Khronos zero errors. [Actual layered experiment](examples/ocular-layers/README.md) preserves outer envelope and skin/quad connectivity; separate cornea shell, iris and pupil backing; 289 local tests and 80,130 prior eye pose samples identical. Layered export/engine CI pending at authoring; no physical optics or character-specific visual acceptance.
- Next: verify exact layered GLB transmission loader and visual evidence; review tearline/lid margin and actual oral cavity/lips/teeth, then blink/gaze/jaw rig and full-socket/dense motion. Keep separate body/scalp/HairIR, require accepted neck integration and rebind; artist UV/PBR, independent Agent and device QA remain open. v3.5/v4.0 frozen.

## Unreleased anchored eyelid margin - no promotion
- Prior layered full CI 5/5 PASS at `b5b2700`; exact Three.js transmission smoke and Khronos passed. [Actual margin experiment](examples/eyelid-margin/README.md): four separate skin-anchored open strips, 313 local tests, exact prior attributes and 10020/50100 sampled gates. New exact margin CI pending at authoring.
- Next: actual anatomical lid edge, canthi and meniscus/contact require independent reviewed anatomy; the surface-overlay diagnostic does not close the true fluid/closure gate. Oral cavity/lips/teeth/gums/tongue diagnostic remains next scoped geometry task, then character-specific refinement, gaze/blink/jaw rig and continuous collision. Preserve accepted body/scalp/HairIR and require approved neck integration/rebind. v3.5/v4.0 remain FROZEN, independent Agent and device/production gates open.
