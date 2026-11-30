---
name: aaa-fantasy-character-studio
description: Build, repair and validate original stylized or semi-realistic Xianxia/Donghua humanoid BODY meshes with editable bald head, face, scalp, skin, UV, PBR, rig, animation and GLB. Use for เซียนกระบี่, เทพเซียน, ถังซาน-inspired direction, ปั้นตัวละคร 3D, body-only, head-only, hair-ready, A-pose and authorized meshes. Includes CPU anatomical prototypes, bounded visual feedback, protected-head reduction, measured UV, sampled maps, deformation QA, and explicit HairIR assembly, scalp revision and strand-atlas integration diagnostics. Free-only, cloud-first; no mandatory paid platform, API, credits or local generation. Default bald body without outfit; delegate hair to Asian Fantasy Hair Groom using HairIR 0.3.0. Require actual geometry and measured QA, not a concept or mannequin labeled AAA. Exclude hair-only, image-only, tactical and low-poly tasks.
---

# AAA Fantasy Character Studio v3.4.2 — Alpha

## Operating contract
- Read [free-only.md](references/free-only.md), [agent-native.md](references/agent-native.md) and [body-hair.md](references/body-hair.md) first. Recover existing project, accepted snapshots and earliest failed gate on short follow-ups. Do not re-ask known requirements. Record assumptions and only ask for indispensable missing information.
- Default `hair-ready`: original stylized or semi-realistic adult Xianxia/Donghua bald body + head and rig, no scalp hair, clothing, armor, accessories or VFX. Preserve complete skull, ears, neck, hands and feet; optional separate eyebrows/eyelashes/eyes/teeth. `body-only` permits unrigged body with head when requested; use hair-ready by default for future hair. `head-only` limits geometry to head; `body-with-outfit` adds requested separate garments/accessories, never hair. `full-character` requests orchestrate the separate Asian Fantasy Hair Groom skill if actually available; otherwise return bald body and handoff, not a fabricated groom. `assemble-character` / `hair-swap` require actual separate assets and renewed validation; do not mutate body master. Read [character-assembly.md](references/character-assembly.md) for the restricted v3.3 native shared-skeleton assembly, explicit groom manifest and sampled collision gate. These are workflow scopes, not an assertion of automated production capabilities.
- FREE_ONLY is mandatory for all modes: no purchased credits, subscriptions required by the skill, paid add-ons, trials, paid APIs or cloud GPU. Existing provider access is not proof of a free entitlement. Default STRICT_AGENT_CLOUD, verified native hosted runtime; optional free CLOUD_DCC only after explicit opt-in and capability/license check. No local generation unless explicitly authorized, no external 3D SaaS or learned-weight downloads by default. Use standard-library CPU compiler, author real geometry; if hosted free quota or tools unavailable, BLOCKED or PLAN_ONLY with honest limits. Never degrade QA or promise zero total platform cost. Run preflight. See [free-only.md](references/free-only.md).
- Work in meters; MeshIR v1 is right-handed Y-up, +Z forward. HairIR head-local is right-handed +X lateral, +Y posterior, +Z up; specify anatomical left explicitly. Blender Z-up, forward -Y; map explicitly. Default relaxed A-pose, arms about 35 degrees from torso, feet planted, open hands. Do not infer hidden anatomy from one image. Preserve original assets and copyrights; use original genre-inspired forms, not ripped or exact proprietary character assets.
- Use project root refs/, source/, candidates/, evidence/, textures/, export/, renders/, scalp/. Preserve accepted masters, stable part IDs, semantic roles and source hashes. Select CINEMATIC, DESKTOP_HERO, WEB_HERO or WEB_NPC to define measurable budget; do not equate budget with quality. Read [style.md](references/style.md), [production.md](references/production.md), [rig-engine.md](references/rig-engine.md) and [review.md](references/review.md) as needed. No primitive diagnostic may serve as an approved anatomical base.
- Work HEAD -> TORSO -> ARMS_HANDS -> LEGS_FEET; compare fixed camera clay views at each stage. Require actual geometry and independent visual/technical evidence; repair earliest failed gate and descendants, preserve unaffected part hashes. No screenshot/concept substitute or invented reviewer. Keep 12 legacy G0-G11 gates; explicitly scope unused outfit/animation/bake tests using review contract rather than marking them PASS without evidence.

## G0 - Intake and evidence
- Inspect actual reference views, crop front/side/back/face, resolve pose, scale, perspective and contradictions. Label observed, inferred and accepted interpretation; generated turnarounds are not calibrated observations. Use [assets/project.json](assets/project.json) to record mode, rights, target, reference evidence, free runtime, capabilities, budgets and approved scope.

## G1 - Shape and blockout
- Lock head-to-body proportion, shoulder/pelvis widths, arm span, limb length, character silhouette and visual hierarchy. Use distinct Donghua stylized and semi-realistic targets; neutral gray clay with locked front/back/side/three-quarter camera and scale. Diagnose in actual geometry. Blockout is not final anatomy; do not certify fidelity from uncalibrated references.

## G2 - Body and head
- Author continuous anatomical surfaces or use a reviewed, authorized, anatomically credible base. Fit explicit landmarks and surface patches, keep coherent cranial volume, jaw, eyes/eyelids, nose, lips, ears, neck and clavicle. Preserve joint flow, shoulder, elbow, wrist, hands/fingers, hips, knees, ankles and feet. Do not model body as a final assembly of disconnected primitives. Use clay closeups and wireframe; compare actual reference silhouette and landmarks; correct shape before adding skin or texture. Separate face features where rig/export requires; preserve complete scalp below future hair. For head-only, scope other body parts out explicitly.

- For the optional continuous implicit body prototype, read [anatomical-body.md](references/anatomical-body.md). Verify free hosted CPU, NumPy/SciPy/scikit-image and explicit bounded parameters; run `scripts/anatomical_body.py SPEC NEW_CANDIDATE_DIR`. Validate one connected closed oriented surface, Euler=2, micro-edge repair limits and exact GLB, then inspect actual clay and face crops. This is not production topology or automatic image reconstruction. Use `scripts/body_feedback.py` only with approved hash-pinned calibrated masks and bounded trials, preserve failures and roll back on per-view regression. Synthetic masks certify only their ROI, not likeness. No silent primitive fallback.

## G3 - Optional separate outfit
- Default skip geometry creation for outfits, armor and ornaments. For explicit body-with-outfit scope, preserve complete body master and separate clothing layers; author fit, seam/thickness, cloth folds and clearance under pose battery. Do not delete body surfaces or hide intersections with texture. Keep scoped evidence separate.

## G4 - Scalp ownership and hair handoff
- Never generate scalp hair, Hair Curves, strand/card textures or hair simulations in this skill. Build or preserve real scalp within the head mesh; extract reviewed face IDs from exact MeshIR, preserve source vertex mapping, UV and semantic regions. No synthetic cap replacement for reference likeness; no automatic hairline inference. Read [body-hair.md](references/body-hair.md). Use `scripts/hair_ready.py export SOURCE SELECTION NEW_SCALP_DIR` and `verify` to freeze a hash-pinned `scalp.json` plus `body-hair-handoff.json` compatible with HairIR 0.3.0. Only explicit triangle/convex-quad head mesh, translation-only bind skeleton, rigid head weights, connected scalp and reviewed unique attachment UV are implemented in this alpha. Blended scalp, disconnected seam islands or unsupported coordinate systems are BLOCKED, not silently welded.
- Give Asian Fantasy Hair Groom the exact scalp bytes, face-region mapping, attachment UV, body/head transforms, head joint, anatomical side convention, body export and any reviewed collider mesh. Hair Groom alone owns HairIR guides/roots, masks/flow, strand/cards/atlas, ties and motion. Use its installed version and actual `hair_ir.py verify-bindings` (0.5 mm provisional root tolerance). Store native deformation and collision tests separately. On head/scalp edit, invalidate previous hair binding and rebind explicitly; preserve immutable source. Do not claim production hair integration on diagnostic root probes alone. v3.3 accepts existing companion HairIR only with exact scalp SHA/revision/character ID and an explicit frozen binding manifest; reject stale inputs before assembly. Full reviewed hairline remains a separate required review.

- Optional v3.4 synthetic scalp expansion: read [visual-fidelity.md](references/visual-fidelity.md); use `scalp_refinement.py` only for its known design family, preserve the old crown and welded body, validate harmonic attachment UV and increment revision. Reject stale hair bindings. For real heads require a reviewed exact scalp selection instead.

## G5 - Retopology
- For the optional v3.2 diagnostic only, read [surface-deformation.md](references/surface-deformation.md). Use `scripts/surface_pipeline.py MASTER NEW_CANDIDATE --hair-skill PATH` after reviewing anatomy. Preserve exact head/crown, reduce body triangle count with topology and sampled distance checks, pack/repair float32 UV charts, sample actual high normals and AO rays, export explicit tangents and body weights, then decode actual GLB poses. Keep master immutable. This is not quad retopology, artist-quality unwrap, dense bake or anatomical acceptance.
- Preserve high-poly sculpt and runtime topology. Build coherent quad loops around facial and joint regions, stable seams, material IDs and deterministic low triangulation. Verify actual normal direction, duplicate/degenerate faces, nonmanifold edges, intended boundaries, self-intersection, wireframe and trial bends. Count actual triangles per component and LOD. Native compiler supports explicit meshes and lofts, not automatic quad retopo; optional v3.2 backend performs bounded triangle reduction only. No optimization before silhouette quality.

## G6 - UV
- Unique body/face UV islands and approved overlaps only; padding, texel density and checker distortion measured at target. Attachment UV is a separate stable scalp chart; validate overlap and topology using the adapter. Passing scalp UV does not certify general body UV. For v3.2 use exact packed float32 overlap, padding and density checks; disclose chart fragmentation and subpixel coverage. Re-run scalp handoff if topology/position/attachment mapping changes.

## G7 - Map baking
- Freeze exact low triangles and tangent basis; use actual high/low ray projection with approved cages and named parts. Inspect normal/AO seams, skew and cage misses. If no free verified baking capability, label NOT_TESTED/NOT_RUN and block production claim; never represent procedural material as a measured bake. v3.2 sampled high-vertex normal transfer and finite-ray AO are diagnostic only; no dense cage projection.

## G8 - PBR skin
- Author dielectric skin, region-specific pigmentation, controlled roughness, normal detail and eye materials. Preserve linear data maps vs sRGB base color; no baked studio shadows in albedo. Use neutral side/rim and unlit views; no VFX to hide defects. For optional outfit, verify separate materials. Native compiler embeds supplied maps but is not a renderer or baker.

## G9 - Rigging and deformation
- Build clean humanoid skeleton, stable head bone, normalized weights, explicit bind transforms. Keep rigid head scalp weights for current handoff; if deforming scalp requested, block adapter until supported. Test actual shoulder/elbow/hip/knee/wrist/neck and face motion; stress head turns and shoulder/back intersections after hair assembly. Rig controls, animation clips and colliders only if implemented and verified. Keep user-requested clips separate; do not promise automatic skinning, IK, retarget or simulation from the compiler. v3.2 authored 20-joint body rig and four test clips are limited to the synthetic design family. Compare continuous vs graph weights using exact exported rest geometry, same pose samples and `scripts/compare_deformation.py`; reject regressions and report extreme faces. No collision or facial/finger motion certificate.

## G10 - Runtime export
- Compile editable MeshIR using `scripts/native_mesh.py` or verified free backend. Reimport exact GLB and run `scripts/inspect_glb.py` + Khronos validator where available. For native hair-ready export run `scripts/verify_export.py SOURCE SELECTION SCALP_DIR GLB --report REPORT` to check head mesh topology, actual float32 surface positions and rigid weights; not a general glTF validation or animation test. Export BLEND/FBX only with verified cloud DCC. Measure target engine load, draw calls, texture/skin memory, LOD and p50/p95 frame times on actual target; no game-ready claim if unavailable. Keep body and hair runtime meshes distinct.

- For explicit `assemble-character` / `hair-swap`, use `scripts/assemble_character.py` with the actual compatible companion `hair_ir.py` / `card_core.py` (verify Git blob hashes). Read [character-assembly.md](references/character-assembly.md). Append a separate rigid-head hair node sharing the existing skin; verify original GLB binary/descriptor prefix and all master hashes. Reject stale bindings; verify exact exported roots/ties and sample body signed-distance penetration across the four body test clips. Preserve failed candidates, restore A after B by reassembly, and compare exact hashes. This is opaque ribbon integration only; no production groom, full scalp, alpha bake, hair physics or continuous collision claim.

- Explicit v3.4 textured integration: use actual pinned companion strand/card modules through `textured_assembly.py`, never synthesize companion results. Verify texture bytes, source membership, rigid head skin, animated roots and sampled collision on actual exports. Repair a bounded guide-only candidate with `groom_repair.py` and recompile; preserve rejects. Use `render_masked.py` and `visual_gap_qa.py` for matched synthetic scalp coverage, not likeness. See [visual-fidelity.md](references/visual-fidelity.md).

- For v3.4 maintenance, use [maintenance.md](references/maintenance.md): repair residual elbow weights without changing scalp/rest geometry; test all assembled LODs, validate adaptive knots and reject stale candidates. Do not proceed to the next milestone while release-critical gaps remain.

- For v3.4.2 synthetic coverage repair, read [coverage-maintenance.md](references/coverage-maintenance.md); use `coverage_repair.py` with verified optional Numba runtime and actual companion. Preserve the prior body/scalp, repair short guide roots/paths only, compare locked MASK coverage, reject stale or collision-failing candidates, and re-test all LODs. Synthetic coverage PASS does not equal production visual acceptance.

## G11 - Exact-candidate release
- Render actual final body and scalp from fixed front/back/both sides/three-quarter with face and UV/wire closeups; record material, motion and integration only when tested. Preserve editable geometry, selection, handoff, source/export hashes, cost/licensing, tool versions and QA. Use `scripts/gate.py` and independent review for production release, not a synthetic fixture. Keep same prompt/reference/camera and actual render for AI Chat vs AI Agent and previous vs current version comparisons; separate comparison dimensions. Record BLOCKED/PROTOTYPE/REVIEW_REQUIRED/NOT_TESTED honestly. Release Alpha until production anatomy, full scalp, animation, collisions, hair swapping, independent agent and actual target benchmarks pass.

- v3.4 diagnostic success does not close G2/G5/G7/G9/G11: no independent anatomy/hairline review or natural groom acceptance, no artist topology/dense bake/secondary hair motion or target-device benchmark. v3.4.2 synthetic all-view coverage passes; prior v3.4.1 Khronos/software Three.js CI passed, but new exact candidate requires re-validation. Keep Alpha; do not silently downgrade these gates.

## Commands
```sh
python scripts/preflight.py --runtime PLATFORM_CLOUD --model "actual reported model"
python scripts/native_mesh.py SOURCE.json BODY.glb --report COMPILER.json
python scripts/hair_ready.py export SOURCE.json SELECTION.json NEW_SCALP_DIR
python scripts/hair_ready.py verify SOURCE.json SELECTION.json SCALP_DIR
python scripts/verify_export.py SOURCE.json SELECTION.json SCALP_DIR BODY.glb --report SURFACE.json
python scripts/render_clay.py BODY.glb NEW_RENDER_DIR --size 384
python scripts/body_fixture.py NEW_DIAGNOSTIC_DIR --hair-skill PATH_TO_HAIR_SKILL
python scripts/anatomical_body.py assets/anatomical-body.example.json NEW_BODY_DIR
python scripts/anatomy_target.py NEW_SYNTHETIC_TARGET_DIR
python scripts/body_feedback.py MANIFEST BASELINE NEW_REPORT CANDIDATE [CANDIDATE ...]
python scripts/surface_pipeline.py MASTER NEW_CANDIDATE --hair-skill PATH_TO_HAIR_SKILL
python scripts/compare_deformation.py GRAPH_BASELINE CONTINUOUS_CANDIDATE NEW_REPORT.json
python scripts/assemble_character.py MASTER GROOM.hairir.json NEW_BINDING.json --hair-skill PATH --prepare-binding
python scripts/assemble_character.py MASTER GROOM.hairir.json NEW_CHARACTER --hair-skill PATH --binding NEW_BINDING.json
python scripts/assembly_benchmark.py MASTER NEW_BENCHMARK --hair-skill PATH
python scripts/scalp_refinement.py HIGH_MASTER NEW_EXPANDED_HIGH
python scripts/textured_assembly.py RUNTIME GROOM_DIR NEW_CHARACTER --hair-skill PATH --lod LOD0 --compile
python scripts/render_masked.py CHARACTER.glb NEW_RENDER_DIR
python scripts/visual_gap_qa.py RUNTIME NEW_QA_DIR --previous OLD_RUNTIME --renders OLD_RENDER NEW_RENDER
python -m unittest discover -s scripts -p 'test_*.py'
```
Use Python 3.10+ standard library for the v3.0 compiler/adapter; continuous prototype requires optional tested CPU dependencies (see anatomy reference). Optional companion validator requires actual Asian Fantasy Hair Groom installation. Use `body_fixture.py` only for synthetic diagnostics; never as a production body or exact likeness. For scoped production tasks author actual project geometry, not the fixture. See [README.md](README.md), [CHANGELOG.md](CHANGELOG.md), [ROADMAP.md](ROADMAP.md). Respond in Thai when requested.

## Unreleased head ROI maintenance experiment
For explicit backlog/head-anatomy diagnostic requests, consult [face ROI maintenance](references/face-roi-maintenance.md). Use the bounded optional CPU diagnostic only as an isolated candidate; preserve existing body/scalp/HairIR, reject visual defects even when topology passes, and require authorized reference-driven anatomy before integration. This experiment is not an accepted production capability or a release.

For the unreleased exact-source head ROI landmark experiment, read [landmark-refinement.md](references/landmark-refinement.md). Fit only bound isolated ROI geometry to explicit calibrated orthographic observations; use synthetic evidence only for diagnostics, preserve protected vertices/eyes, reject local distortion and retain prior master until independently reviewed anatomy passes.

## Unreleased synthetic groom replay maintenance
For the exact v3.4 dense synthetic CI benchmark only, use [groom reproducibility](references/groom-reproducibility.md) when source bytes drift. Keep the historical recipe and generic strict hash validation; require canonical numerical fingerprint, exact assembly evidence, new hash-bound candidate and full recompile/pose/LOD validation. Reject any unrelated source; no production or roadmap promotion.

## Unreleased licensed anatomical-template experiment
For explicitly authorized template-based head diagnostics, consult [anatomical template](references/anatomical-template.md). Use the pinned CC0 mesh data only, preserve source/quad maps and exact prior GLB, reject excessive deformation, choose resolution by measured reference and same-style surface gates, re-read exact geometry and render actual flat/smooth/quad evidence. This is optional, not default external-asset use or likeness reconstruction. Do not replace the old body/scalp/groom without independent character-reference and integration acceptance.

## Unreleased ocular refinement experiment
For optional template-based eye refinement, consult [ocular refinement](references/ocular-refinement.md). Require exact selected licensed L1 GLB/MeshIR/quad-cage provenance. Preserve protected skin and all topology, fit bounded opaque eye envelopes and procedural iris, reject sampled overlap or excessive gap/visibility changes, then re-read exact GLB and retest all gaze samples. Keep `REVIEW_REQUIRED`: no physical optics, oral structures, blink/gaze rig, whole-socket clearance or master replacement.

## Unreleased layered ocular experiment
For the exact verified Fit A candidate only, read [ocular layers](references/ocular-layers.md). Preserve the skin/quad and exterior envelope byte-for-byte by triangle identity, separate sclera, iris, pupil backing and closed cornea shell; require sampled internal clearance, exact export reread and unchanged prior sampled eye poses. Export required glTF transmission/IOR/volume extensions via the specialized script; block unsupported viewers. CPU pictures are non-refractive diagnostics. No optics/anatomy approval, oral/tearline/blink rig or master promotion.
