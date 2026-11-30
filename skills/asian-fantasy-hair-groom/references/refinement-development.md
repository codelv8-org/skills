# v0.7 development milestone 2 — appearance-driven bounded refinement

Experimental, unreleased. The public release remains 0.6.0 Alpha; the HairIR schema stays 0.3.0 and the mask-only optimizer is retained unchanged. Read [fidelity-development.md](fidelity-development.md) for metric limitations.

## Contract and execution

Extend a valid v0.6 visual-feedback contract with `appearance_schema: "0.7-dev2"`, `matched_appearance: true`, `appearance_basis` (reviewed same-camera, same-light, material, exposure and render settings provenance), `strand_settings_sha256`, and `appearance_weight` in [0.1, 0.8]. Each view must have `rgb: {path, sha256}` (lossless matched-size PNG), `roi_reviewed: true`, and `rois: {crown: {path, sha256}, hairline: {path, sha256}}` (reviewed binary PNG image regions). ROI IoU measures visible hair coverage in those reviewed regions, not anatomical scalp coverage. File paths remain within the contract folder; hashes and sizes are checked. All retained camera/mask limits apply. Do not equate provenance flags with an automatic real-reference calibration result.

Optional `root_proposals` contains at most eight explicitly approved v0.5 root-repair contracts, each containing exactly one move (not clone) on the verified scalp, within the approved face map and region. Never infer an unobserved part, crown whorl or hairline automatically from missing pixels. Root candidates are externally reviewed, not automatically generated. Use the same strand settings and guide count; one accepted root move per guide per search. Tie roots and pinned endpoints are immutable. Run:

    python scripts/refine_appearance.py HAIRIR SCALP SETTINGS CONTRACT NEW_OUTPUT_DIR

The search evaluates root proposals then bounded region/axis guide offsets from the incumbent. For every trial regenerate actual tubular strands, reimport exact GLB, render lossless PNGs for every calibrated view, measure original IoU/contour objective and multi-scale axial intensity agreement. The combined diagnostic objective is (1-w)*v0.6_mask_score + w*mean_axial_agreement. Require all views and scales comparable (the v0.7-dev1 sample and coverage thresholds are unchanged). Keep original baseline plus incumbent per-view IoU, contour, ROI, axial agreement and coverage regression guards. Retain minimum gain, geometry and root-error limits, guide identity/hierarchy, cumulative displacement and length/direction bounds. Retain evidence for failed trials; if baseline is incomparable, stop with baseline-metrics.json rather than change the cameras or thresholds silently. Keep human visual review, full collision and actual engine validation separate. Objective scores are not physical hair accuracy percentages.

## Reproduction and version comparison

From the skill root:
    python -m unittest discover -s tests -v
    python scripts/refine_fixture.py NEW_OUTPUT_DIR
    python scripts/refine_compare.py NEW_OUTPUT_DIR

Use the existing synthetic 14-guide curtain scalp; enlarged diagnostic fibers, 48 per guide, 129,024 triangles per candidate, fixed renderer and settings. The target is known and an inverse root move is authored in advance. Side, back and rear-oblique views at 720px; ROI bands are synthetic proxies, not anatomy. Initial front-oblique view had zero usable reference samples at sigma=4 and blocked optimization. The retained rear-curtain scenario is explicitly narrower, with three comparable views. Keep full real-reference gate REVIEW_REQUIRED.

v0.7-dev2 local: combined score 0.8557163696 -> 0.9998285356, worst-view IoU 0.6749460354 -> 0.9996739205; two accepted, four rollback, one reviewed 3.752 mm root move (tip shift 0) and one guide offset. Local matched v0.6 score 0.9991120459, worst IoU 0.9978207152, axial agreement 0.9997751749 vs dev2 0.9997814125; same candidate cap six, v0.6 only four available guide proposals. Small gain beyond mask-only baseline, partly attributable to extra root operator; not a causal appearance-only ablation. The renderer is CPU diagnostic, not a native hair shader or target game engine.

Local 184/184 tests passed (158 retained, 12 dev1, 14 dev2); fixed a platform-sensitive exact-zero root error assertion to <=1e-12 metres without changing production binding checks. CI reproduces the fixture, comparison, regression and packages the exact source; independent Agent benchmark remains NOT_TESTED. See [example](../examples/appearance-refinement/README.md).

## Remaining gates

Automatic anatomical crown/hairline proposal generation, real-reference camera/appearance approval, native Blender/GroomLab, collision, engine alpha/normal/mip/overdraw/FPS/VRAM, independent AI Agent mode benchmark, updated Archify source anchors, catalog metadata, overview and release package/publish remain required. Do not promote the public version until evidence is verified.
