# AAA Fantasy Character Studio v3.2.0 Alpha

Free-only, cloud-first Xianxia/Donghua body and scalp authoring with a deterministic MeshIR-to-HairIR attachment adapter. This alpha adds a protected-head reduced runtime mesh, measured technical UV atlas, sampled normal/AO maps, explicit body skinning and actual GLB deformation diagnostics to the prior continuous prototype. It does not implement automatic production-quality reconstruction, quad retopology, dense baking or full grooming. The prior native compiler and evidence gates remain available.

## Install and activate
Install this complete skill directory using the catalog installer for your supported agent, or import `skill.zip` on a compatible skill host. Start at `SKILL.md`. The v3.0 compiler/adapter requires Python 3.10+ standard library; v3.1 continuous surface backend uses optional NumPy/SciPy/scikit-image tested on Python 3.13.5 in a verified hosted runtime; optional Asian Fantasy Hair Groom 0.6.0 for cross-checks. Native DCC use is opt-in, free only, and capability-gated. No paid API or external model-weight download is needed for the diagnostic. Platform free-tier access itself is not certified.

English: “Create a bald adult stylized Xianxia body in A-pose, hair-ready, export editable MeshIR and GLB.” Thai: “สร้างบอดี้ตัวละครเทพเซียนแบบไม่มีผม พร้อม scalp สำหรับ Asian Fantasy Hair Groom.” Direct: `@AAA Fantasy Character Studio`. Activate on body/face reference, turnaround, MeshIR, or authorized body mesh. Do not activate for hair-only, image-only, tactical, or low-poly-only requests.

## Included implementation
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

## Compatibility and limitations
See [v3.2 actual evidence](examples/surface-v32/README.md) for exact current results, measured improvement and remaining defects. Independent Agent execution is NOT_TESTED; the v3.2 route is an Alpha diagnostic only.
ChatGPT hosted CPU: 74/74 tests PASS; selected continuous body 132,850 triangles, 2,127 crown triangles, 13/13 companion root probes; synthetic two-ROI mean IoU 0.9001 -> 0.9758; adverse candidate rejected. This is a topology and scoped feedback prototype, not a likeness benchmark. Independent Codex/Claude Code/Antigravity/Gemini agent runs: NOT_TESTED; portable Python contract compatible by design where hosted execution is available. Blender, FBX, true deformation, full human reference fidelity, full body UV/PBR, physics, collisions, hair swapping, assembly, game performance and free-plan quota availability: NOT_TESTED or BLOCKED. No native scalp hair is authored. Do not use the fixture as an anatomical base or call it AAA/game-ready. The hair-ready adapter supports a reviewed connected scalp and rigid head skinning in native MeshIR v1; unsupported meshes must be repaired or handled by a separately validated backend.
