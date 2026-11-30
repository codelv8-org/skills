# Head ROI maintenance experiment (unreleased)

This is an optional diagnostic experiment, not a new release or an accepted
replacement for the v3.4.2 body/scalp. Keep v3.5 and v4.0 frozen. Preserve the
existing full-body master, scalp revision 3, exact HairIR 0.3.0 binding and prior
regression evidence.

## Execute only in an approved free hosted runtime

Use the existing CPU anatomy requirements plus the Pillow pin from
requirements-surface.txt. No external assets, paid APIs, downloaded weights or
user-machine compute are required by this experiment. Provider free entitlement
remains unverified unless documented for the actual run.

From the skill directory:

```sh
python -m unittest discover -s scripts -p 'test_face_roi.py' -v
python scripts/face_roi.py NEW_OUTPUT_DIR
```

The script reconstructs the selected v3.1 authored head priors in design space
with a closed diagnostic neck stump. Both candidates use the same 1.8 mm grid,
four fixed cameras, clay lighting and 400 px output. The refinement changes
orbital apertures, nose, jaw and lip volumes and exports two separate closed
globe meshes. It uses bounded microedge contraction and requires one connected
closed orientable edge-manifold skin component, positive signed volume,
Euler characteristic 2, zero invalid/unused/degenerate/duplicate faces; each
globe passes the same tests separately. Reopen exact GLB coordinates and
indices and repeat these checks. These are not self-intersection or
inter-part clearance proofs. Planar UV is diagnostic only.

Output: editable head.meshir.json and head.glb for both candidates, actual
matched four-view clay renders, comparison.jpg and report.json. Preserve
the rejected trials, exact hashes and tool version evidence. Do not infer
likeness from this controlled synthetic comparison. This is not an exact
v3.4.2 full-body version comparison, nor an AI Agent benchmark.

## Before production anatomy acceptance

- Obtain authorized front, profile and three-quarter references, scale/pose
  metadata, and an approved original design. Document provenance, license,
  camera calibration or uncertainty. A concept is not a calibrated observation.
- Mark visible eye corners/lid contours, nose bridge/tip/alar boundaries,
  lips/chin/jaw, ears and cranial landmarks; record hidden-region uncertainty.
- Fit an actual continuous anatomical master and compare the same reference
  cameras and landmark/contour errors. Inspect exact candidate geometry and
  separate eye/eyelid overlap, cornea/iris and gaze. Independently review
  anatomy, silhouette and naturalness. Reject visual defects even if topology
  passes. Do not use this diagnostic ROI as an anatomical master.
- Only after anatomy acceptance, create artist topology/UV, dense PBR and
  face/finger rig; bind the companion groom to a new exact scalp revision when
  geometry or attachment changes, then rerun coverage, pose/LOD collision,
  animation and engine tests. Never overwrite the prior master or old HairIR.
- Require independent matched AI Agent and target-device tests before
  production promotion. CI is technical reproduction, not an independent Agent.

See ../examples/face-roi-maintenance/README.md for actual diagnostic evidence.
