# AAA Fantasy Character Studio v3.0.0 Alpha

Free-only, cloud-first Xianxia/Donghua body and scalp authoring with a deterministic MeshIR-to-HairIR attachment adapter. This alpha implements a portable integration kernel and a synthetic body fixture; it does not implement automatic production-quality human anatomy reconstruction, retopology, baking, or full grooming. The prior native compiler and evidence gates remain available.

## Install and activate
Install this complete skill directory using the catalog installer for your supported agent, or import `skill.zip` on a compatible skill host. Start at `SKILL.md`. Requires Python 3.10+ standard library in a verified hosted runtime; optional Asian Fantasy Hair Groom 0.6.0 for cross-checks. Native DCC use is opt-in, free only, and capability-gated. No paid API or external model-weight download is needed for the diagnostic. Platform free-tier access itself is not certified.

English: “Create a bald adult stylized Xianxia body in A-pose, hair-ready, export editable MeshIR and GLB.” Thai: “สร้างบอดี้ตัวละครเทพเซียนแบบไม่มีผม พร้อม scalp สำหรับ Asian Fantasy Hair Groom.” Direct: `@AAA Fantasy Character Studio`. Activate on body/face reference, turnaround, MeshIR, or authorized body mesh. Do not activate for hair-only, image-only, tactical, or low-poly-only requests.

## Included implementation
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

## Compatibility and limitations
ChatGPT hosted CPU: diagnostic and automated tests PASS. Independent Codex/Claude Code/Antigravity/Gemini agent runs: NOT_TESTED; portable Python contract compatible by design where hosted execution is available. Blender, FBX, true deformation, full human reference fidelity, full body UV/PBR, physics, collisions, hair swapping, assembly, game performance and free-plan quota availability: NOT_TESTED or BLOCKED. No native scalp hair is authored. Do not use the fixture as an anatomical base or call it AAA/game-ready. The hair-ready adapter supports a reviewed connected scalp and rigid head skinning in native MeshIR v1; unsupported meshes must be repaired or handled by a separately validated backend.
