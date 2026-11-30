# AAA Fantasy Character Studio v3.4.2 Alpha

Free-only, cloud-first Xianxia/Donghua body and scalp authoring with a deterministic MeshIR-to-HairIR attachment adapter. This alpha retains the protected body runtime mesh, sampled PBR and body rig, and adds explicit companion HairIR/card assembly, immutable shared-skeleton GLB append, animated root/tie tests, sampled collision rejection and deterministic hair swapping. Default remains a bald body; only assemble hair on explicit request. It does not implement automatic production-quality reconstruction, quad retopology, dense baking or full grooming. The prior native compiler and evidence gates remain available.

v3.4 adds a revisioned expanded synthetic scalp disk, actual companion strand-derived MASK atlas/LOD integration, bounded guide repair and matched-camera scalp coverage. Default stays bald. Visual quality remains REVIEW_REQUIRED; see [actual evidence](examples/visual-v34/README.md) and [reproduction](references/visual-fidelity.md).

## Maintenance v3.4.2
- [Coverage repair](references/coverage-maintenance.md) and [actual results](examples/coverage-v342/README.md): synthetic all-view scalp coverage 70.72% to 93.78%; 165 tests, three reassembled LODs and 39 sampled poses pass. Prior v3.4.1 CI verified Khronos and software Three.js. Exact v3.4.2 Khronos and Three.js software WebGL CI passed at `40f56208` (run 46412471083); independent Agent and target-device QA remain open. Production visual and other open gates remain frozen.

## Maintenance v3.4.1
- See [closure evidence](examples/maintenance-v341/README.md) and [maintenance workflow](references/maintenance.md). Residual elbow area distortion and adaptive LOD2 sampled collision repaired; all three LODs assembled and sampled. Full production visual acceptance, independent Agent and target-device QA remain open. Roadmap advancement frozen.

## Unreleased experiment — head ROI
- [Diagnostic workflow](references/face-roi-maintenance.md) and [actual trial ledger](examples/face-roi-maintenance/README.md). Optional isolated synthetic head study; 10 local targeted tests and exact native GLB re-read topology pass. Visual acceptance remains REVIEW_REQUIRED; exact branch CI pending. Never replace the accepted body/scalp with this experiment.

## Unreleased landmark refinement
- [Workflow](references/landmark-refinement.md) and [actual benchmark](examples/landmark-roi/README.md): exact CI baseline, 16 synthetic anchors, 22 targeted tests, unchanged protected vertices and eyes. Reviewed orthographic intake contract exists; no real-reference or production anatomy approval.

## Install and activate
Install this complete skill directory using the catalog installer for your supported agent, or import `skill.zip` on a compatible skill host. Start at `SKILL.md`. The v3.0 compiler/adapter requires Python 3.10+ standard library; v3.1 continuous surface backend uses optional NumPy/SciPy/scikit-image tested on Python 3.13.5 in a verified hosted runtime; optional Asian Fantasy Hair Groom 0.6.0 for cross-checks. Native DCC use is opt-in, free only, and capability-gated. No paid API or external model-weight download is needed for the diagnostic. Platform free-tier access itself is not certified.

English: “Create a bald adult stylized Xianxia body in A-pose, hair-ready, export editable MeshIR and GLB.” Thai: “สร้างบอดี้ตัวละครเทพเซียนแบบไม่มีผม พร้อม scalp สำหรับ Asian Fantasy Hair Groom.” Direct: `@AAA Fantasy Character Studio`. Activate on body/face reference, turnaround, MeshIR, or authorized body mesh. Do not activate for hair-only, image-only, tactical, or low-poly-only requests.

## Included implementation
- `scripts/scalp_refinement.py`, `strand_assembly_fixture.py`, `textured_assembly.py`, `groom_repair.py`, `render_masked.py`, `visual_gap_qa.py`, `test_visual_v34.py`: optional revisioned scalp, actual companion texture/card integration, sampled collision/repair and alpha-aware diagnostic coverage. `scripts/requirements-visual.txt`; [visual fidelity](references/visual-fidelity.md).
- `scripts/assemble_character.py`, `assembly_fixture.py`, `assembly_benchmark.py`, `test_assembly.py`, `templates/groom-binding.schema.json`: real pinned companion card compiler, explicit immutable groom binding, native append, pose/collision diagnostics and A-B-A swap; [assembly reference](references/character-assembly.md).
- `scripts/surface_pipeline.py`, `surface_atlas.py`, `surface_bake.py`, `body_rig.py`, `compare_deformation.py`: protected-head triangle reduction, exact float32 UV QA, sampled maps, explicit skinning and same-pose candidate comparison. Optional CPU dependencies in `scripts/requirements-surface.txt`; [surface/deformation reference](references/surface-deformation.md).
- `scripts/anatomical_body.py`: bounded smooth implicit surface, one connected closed oriented mesh, short-edge repair and exact GLB/crown checks; prototype only.
- `scripts/body_feedback.py`: approved hashed NPY ROI masks, fixed-camera exact render scoring, bounded parameter edits, per-view rejection and immutable selection report.
- `scripts/anatomy_target.py` and three example specs: reproducible authored synthetic visual feedback benchmark.
- `scripts/test_anatomical.py`: 28 new regression cases (74 total). `templates/anatomy-spec.schema.json`, `references/anatomical-body.md`, optional `scripts/requirements-anatomy.txt`.
- `scripts/hair_ready.py`: validate reviewed scalp selection, explicit head identity, rigid head weights, stable source topology, unique attachment UV and coordinate conversion. Generate immutable canonical scalp and handoff.
- `scripts/verify_export.py`: compare actual native GLB bind-pose scalp topology, positions, and weights against the source handoff.
- `scripts/body_fixture.py`: reproducible analytic synthetic body, editable MeshIR, GLB, real clay views, diagnostic root probes, optional companion verification.
- `scripts/test_hair_ready.py`: 20 new regression tests. Existing 26 compiler/gate tests retained.
- `templates/scalp-selection.schema.json`, `assets/project.json`: authoring contracts.
- `references/body-hair.md`, `references/free-only.md`: integration and operating policy. Other references describe scoped production workflow and known limitations.

## Reproduce
From skill root:

```sh
python -m unittest discover -s scripts -p 'test_*.py'
python scripts/body_fixture.py NEW_OUTPUT_DIR --hair-skill /path/to/asian-fantasy-hair-groom --runtime YOUR_VERIFIED_RUNTIME
```

Omit `--hair-skill` to run without the companion; cross-skill root verification will be NOT_TESTED. Use the actual companion version, not guessed schema. See [benchmark evidence](examples/hair-ready/README.md).

Reproduce the v3.1 three-candidate benchmark and view the [actual geometry comparison](examples/anatomy-v31/README.md); use [anatomical-body.md](references/anatomical-body.md) for commands and mask contract.

## Reproduce v3.3 assembly
See [assembly reference](references/character-assembly.md) for `--prepare-binding`, explicit hair assembly, actual companion pins and benchmark commands. The default body-only/hair-ready workflow never generates scalp hair. For an actual project supply the reviewed hair authored with Asian Fantasy Hair Groom. The bundled synthetic guide fixture is for regression only.

## Compatibility and limitations
[Actual v3.3 assembly evidence](examples/assembly-v33/README.md) — 125/125 tests, two distinct actual companion ribbon assets, immutable 27-file body runtime, exact A-B-A restoration, stale revision/hash blocked, 13 fixed pose samples per style and zero sample penetration >1 mm. Actual renders are gray body/brown diagnostic cards. Earlier [v3.2 surface evidence](examples/surface-v32/README.md), [v3.1 anatomy evidence](examples/anatomy-v31/README.md) and [v3.0 handoff evidence](examples/hair-ready/README.md) retained.

Hosted CPU diagnostic only: independent anatomical acceptance, full scalp/hairline, artist-quality UV/quad topology, dense map bake, remaining arm deformation, native DCC, realistic hair coverage/material, hair dynamics, continuous collision and target engine/device QA remain REVIEW_REQUIRED/NOT_TESTED. Independent Codex/Claude Code/Antigravity/Gemini Agent runs NOT_TESTED, compatible by design where verified hosted tools exist. Existing provider free-tier entitlement UNVERIFIED. No AAA or game-ready claims. The optional assembly route accepts only the exact native v3.2 body layout and tested companion modules; unsupported assets BLOCKED rather than silently converted.

## Unreleased synthetic groom replay recovery
See [workflow](references/groom-reproducibility.md) and [actual evidence](examples/groom-replay/README.md). Recovered the exact historical selected v3.4 GLB from the failed numeric replay; 218/218 local tests, all three selected maintenance LODs pass sampled collision. Full downstream v3.4.2 CI remains required. No anatomy acceptance or new release.

## Unreleased licensed head-template route
[Optional CC0 anatomical-template workflow](references/anatomical-template.md) and [actual evidence](examples/anatomical-template/README.md): 239/239 local tests, exact-source geometry, 17,246 selected skin quads and 38,972 total triangles including eyes. Same-style L1/L2 P95 0.128 mm, template proximity RMS 0.944 mm; not likeness or aesthetic certification. Prior replay recovery CI 4/4 PASS at `58b0331`, including full v3.4.2 coverage and Khronos/Three.js. New optional benchmark requires exact branch CI. No replacement of body/scalp/HairIR, no production acceptance or release advancement.

## Unreleased ocular refinement
[Actual ocular evidence](examples/ocular-refinement/README.md) and [workflow](references/ocular-refinement.md): exact licensed L1 baseline, bounded lid tilt, closed opaque corneal-shaped eye envelope with procedural iris/pupil, unchanged quad connectivity. 261/261 local tests; 80,130 anterior skin samples over ten eye/pose cases, zero inside, minimum gaps 0.305-0.401 mm. New isolated exact-candidate CI required; not physical optics or production anatomy.

## Unreleased layered ocular diagnostic
[Actual results](examples/ocular-layers/README.md) and [workflow](references/ocular-layers.md): exact prior Fit A CI passed. Separate sclera, iris annulus, pupil backing and closed cornea, 40,636 triangles, exact outer envelope and prior 80,130 sampled clearance rows; 289 local tests PASS. Required glTF optical material extensions authored; new engine CI pending, CPU images not physical optics. Preserve body/scalp/HairIR and keep visual REVIEW_REQUIRED.

## Unreleased anchored eyelid-margin diagnostic
[Actual results](examples/eyelid-margin/README.md) and [workflow](references/eyelid-margin.md): prior layered engine CI PASS. Four skin-normal/barycentric anchored open strips, exact original GLB data preserved, 43708 total triangles; 313 local tests, 10020 skin and 50100 margin/eye-pose samples, zero inside selected gates. New engine CI pending; separate proxy, no actual tear meniscus, closure or anatomy acceptance. Preserve master and keep visual REVIEW_REQUIRED.
