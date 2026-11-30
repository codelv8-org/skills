# v0.5 synthetic same-input evidence

Use the retained `../native-strands/` exact fitted HairIR, scalp and 280-fiber master. Reproduce from skill root with `python scripts/game_fixture.py NEW_OUTPUT_DIR` and `python -m unittest discover -s tests -v` in approved environment (`scripts/requirements-game.txt`).

- `cards/LOD0.glb`, `LOD1.glb`, `LOD2.glb`: actual 840/392/168 triangles; 28 crossed ribbons each, same 14 guides, 280 unique fibers (560 projected instances); exact image/UV/geometry reimport. `atlas.webp` is actual swatch map visualization. Local cylinder normals approximate; roughness authored; AO not baked.
- `preview/version-lod-comparison.webp`: exact reimported geometry, same camera/proxy/neutral CPU lighting, alpha cutoff ~0.35. `mask-comparison.json` visible hair pixels vs v0.4, not reference. `projection-repair.json`, `parallel-trial.webp` and `orthogonal-split-trial.webp` retain earlier failed/partial trials.
- `physics/guide-motion.npz`: sampled actual guide PBD motion; `motion.webp`: initial/mid/final projection; no dense or engine motion. `reviewed-root-patch.json`, `patched.hairir.json` and report: controlled reviewed adjacent-face clone, occupancy 14 to 15 of 15 approved faces, visual/collision repair unverified. This separate root patch is not used for the matched LOD comparison.
- `qa_evidence.json`, `test-log.txt`: 139/139 tests; alpha mips offline measurement only, no engine runtime. Native Blender/GroomLab and independent AI Agent NOT TESTED; no full image-to-hair or production visual certification. All inputs synthetic; no private user reference.
