# v0.3.0 actual synthetic evidence / QA showcase

A retained v0.2 guide-to-ribbon diagnostic (14 guides, seed 37) supplies the **same actual geometry** for synthetic front/side projections, binary masks and a known sparse 3D correspondence. `vision_reference.py` processes both a single-view manifest and a two-view manifest. The narrow side projection yields very low valid orientation coverage; it remains LOW_COVERAGE, not repaired by inventing a direction. Masks are synthetic ground truth for this fixture only. No learned segmentation or depth model ran.

- `inputs/`, `single/`, `multiview/`: synthetic original projections, manifests, mask/overlay images, orientation NPZ and hashed reference reports. NPZ arrays load with `allow_pickle=False`.
- `single-analysis-only.hairir.json`: analysis-only contract; card export deliberately blocked.
- `hairir.json`: canonical guide migration with embedded multiview report; all legacy roots remain unverified. The original guides are not claimed to be reconstructed from those images.
- `handoff-report.json`: loss-aware legacy card adapter (not native graph interchange).
- `roundtrip/`: actual untextured OBJ/GLB, mesh JSON, metrics and CPU projection.
- `vision-evidence.webp`, `version-comparison.webp`, `qa_evidence.json`, `test-log.txt`: actual measured diagnostic evidence and previous/current same-input comparison. Mesh SHA and preview pixels match; no visual-quality upgrade or DCC parity claimed.

Execution: AI Chat hosted Python; independent AI Agent NOT_TESTED. Native Blender/GroomLab, complete reference hairstyle, PBR/atlas, simulation, engine runtime and performance parity NOT TESTED/BLOCKED. Reproduce in a fresh output folder with `python scripts/vision_fixture.py NEW_OUTPUT_DIR`. Input is synthetic and contains no user reference images. Skill release remains Alpha.
