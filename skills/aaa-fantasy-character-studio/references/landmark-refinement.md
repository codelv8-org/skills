# Bounded multi-view landmark refinement (unreleased diagnostic)

Use only on the isolated design-space `head_roi`, `eye_R`, `eye_L` MeshIR
from the head ROI experiment. This is not a general face reconstruction tool.
The body master, scalp revision 3, and HairIR 0.3.0 are immutable. Do not
apply this geometry to a full-body or scalp master until independent anatomy,
intersection/clearance, rebind, deformation and export gates pass.

## Reproduce the synthetic benchmark

Use a verified free hosted runtime, Python and the existing anatomy and Pillow
pins. From the skill directory, run:

```sh
python scripts/face_roi.py NEW_ROI
python scripts/landmark_refine.py fixture NEW_ROI/refined_roi/head.meshir.json NEW_ROI/refined_roi/head.glb NEW_MANIFEST.json
python scripts/landmark_refine.py fit NEW_ROI/refined_roi/head.meshir.json NEW_ROI/refined_roi/head.glb NEW_MANIFEST.json NEW_FIT
python -m unittest discover -s scripts -p 'test_landmark_refine.py' -v
```

The baseline source and GLB must match exactly in part order, positions and
indices; the manifest pins both SHA-256 hashes and each vertex correspondence.
Input is capped to the isolated ROI and texture-free, unrigged geometry.
The fixture authors 16 synthetic design deltas; it does not infer or observe
human landmarks. Camera projection matches the native clay renderer. Two
orthographic views solve a 3D target by rank-checked least squares and a third
checks consistency; the synthetic holdout is derived from the same target and
is not independent accuracy evidence. Do not call it a real-reference fit.

## Reviewed orthographic input contract

Start from the manifest shape in `examples/landmark-roi/manifest.json`. Replace
all synthetic landmarks and basis with actual manually reviewed correspondences.
Use `evidence_class: REVIEWED_ORTHOGRAPHIC` only if there are authorized
calibrated orthographic views at the **exact locked ROI camera** and resolution.
Add `reference_views` keyed by front, side, three_quarter and back; each record
has `filename` (single PNG/JPEG basename in an explicit directory), `sha256`,
`provenance`, `rights`, and `calibration_review`. Record source/licensing and
review evidence, not invented claims. For each landmark, only include actual
visible pixel observations and set `visibility: observed`. Require at least two
nonparallel fit views and one separate held-out view. Exclude hidden/inferred
points; if a landmark cannot meet visibility requirements, do not fit it.
Run `fit` with `--reference-dir PATH`. The implementation verifies file hashes,
formats, size, camera records and observation consistency, not the truth of a
user-supplied review. Ordinary perspective photos and uncalibrated/generated
turnarounds are unsupported. Reviewed intake was exercised only with synthetic
contract-test images, not an actual authorized anatomy reference.

## Bounded refinement and evidence

Use compact Wendland C2 interpolation (38 mm support). Protect posterior,
upper head, neck, and orbital core by the ROI-specific feather mask; preserve
both eye meshes exactly. Keep topology unchanged. Compare excessive/raw/repaired
full/reduced/half candidates. Reject excessive movement (>12 mm), locked-vertex
movement, doubled triangle area ratio outside 0.35..2.5, unit face-normal dot
below 0.2, edge length ratio outside 0.5..1.8, or topology failure. Reject if
fit RMS gain is below 50%, maximum fit/holdout error exceeds 3 px, or the exact
GLB re-read differs. Correct only near-collinear failing faces (source doubled
area <1e-9 m2) with a locally feathered rigid binary-grid translation; at most
three passes, 32 failing faces/pass, and 0.5 mm additional adjustment. Re-evaluate
all thresholds; do not skip small faces or relax gates. Preserve rejected MeshIR
and QA. Select the best eligible diagnostic or retain baseline. Re-render from
actual GLBs on all four fixed cameras. Never infer anatomy quality from fit RMS.

The current selected result has visible cheek/orbital surface defects and is
not approved for integration. No self-intersection, inter-part clearance,
artist topology/UV, dense PBR, facial/finger rig, body/scalp assembly, independent
Agent or target-device validation was performed for this ROI. Keep v3.5/v4.0
frozen and continue anatomy using authorized real references and a revised
anatomical surface before modifying the body master or companion hair.
