# Optional licensed anatomical-template head route (unreleased)

Use this route only when a licensed template is authorized for the specific project. Default body authoring remains original and provider-agnostic; there is no mandatory download, learned weight, paid API, MakeHuman application, or external service. This benchmark uses only upstream CC0 graphical assets, not MakeHuman application code. Its output is a head-only derivative and does not reconstruct a person from photographs or establish a Donghua likeness.

## Source and rights
- Upstream: `makehumancommunity/makehuman`, commit `a8bc2d54ff0ac92e78ff71431b1023eda42bf482`, `makehuman/data/3dobjs/base.obj` (hm08). Git blob `d26635e9326e3cca30778fd7b9c00062b03cce09`; SHA-256 `8e761e6624b8f54536409135d1636da63b32486a90d4897f84e121d144f6fb4c`.
- The core base mesh is CC0-1.0. The pinned [license](https://github.com/makehumancommunity/makehuman/blob/a8bc2d54ff0ac92e78ff71431b1023eda42bf482/LICENSE.ASSETS.md) SHA-256 is `f6089cba01cb570a24712b41ab8a586ccd3cc5ef53dc266ca50b95c288956d2c`. Retain the source and license record, even though attribution is not required. The code licenses are separate; no upstream code is bundled. Do not generalize this license to other assets.
- The script consumes pre-acquired files only; fail closed on different bytes. A dedicated optional repository CI job acquires the pinned source and license, verifies the Git blob, then tests the isolated candidate. No arbitrary OBJ ingestion or personal data.

## Workflow and evidence
1. Use the exact prior selected landmark diagnostic GLB and its hash-bound report. Preserve every input and previous master. The earlier diagnostic is not an approved anatomical base.
2. Read only the visible body group and the two eye helper shells. Clip the head at source Y=5.91, retain source vertex/edge and face maps, require one closed planar neck boundary, and cap the diagnostic stump. Reject ambiguous or nonmanifold caps. Align uniformly (0.11 m/source unit; crown anchored at 1.833 m) to the existing ROI cameras. This is an authored alignment, not calibrated scan registration.
3. Retain the original extracted cage, perform one and two Catmull-Clark steps, preserve quad maps and triangulate explicitly. Subdivide source eye helper shells separately and do not alter them during stylization. The authored lower-face taper, chin, nasal and cheek adjustments protect the scalp/posterior, neck, ears and eye neighbourhood. No automatic facial-feature recognition, identity claim or artist retopology approval.
4. Test excessive deformation as a negative case. Require each candidate to retain protected vertices exactly, displacement <=8 mm, triangle area ratios in [0.5, 2], normal dot >=0.5, closed connected positive-volume Euler-2 parts, no duplicate/degenerate/nonmanifold/winding defects. Select low-resolution output only if its anterior-face P95 distance to the aligned level-2 reference is <=5 mm and same-style L1/L2 P95 <=0.8 mm; otherwise keep the high-resolution eligible candidate. Use deterministic area-weighted 12,000 points in each direction and nearest actual triangle via VTK. Report RMS/P95/max; this is sampled template proximity, not a global Hausdorff bound, surface correspondence proof, or likeness score.
5. Compile exact GLBs, re-read positions/faces, re-run topology gates; compare eye geometry byte-equivalently. Save actual flat and exact exported vertex-normal clay renders in the four locked views and depth-tested selected quad-edge overlays. Preserve source cage, selected quad cage and exact quad-to-triangle mapping, rejected reports, SHA-256 and QA. UV is planar diagnostic only. Do not infer self-intersection, eye clearance, facial motion, skinning, or material quality from topology.

## Execution
Use pinned optional `scripts/requirements-coverage.txt` in verified free hosted execution (same NumPy/SciPy/scikit-image/VTK/Pillow/Numba stack). Provider free entitlement remains unverified. From skill directory:

```sh
python -m unittest discover -s scripts -p 'test_reference_head.py' -v
python scripts/reference_head.py BASE.obj LICENSE.ASSETS.md PRIOR_SELECTED.glb PRIOR_REPORT.json NEW_DIR
```

Actual evidence: [trial ledger](../examples/anatomical-template/README.md). Never substitute this isolated head for the old body/scalp/HairIR master. Next use authorized character references and independent landmark/contour/visual assessment, validate true eye/lid clearance, then integrate accepted neck/body and revisioned scalp. Rebind companion HairIR only after accepted geometry and rerun all old coverage, pose, LOD and browser gates. Independent AI Agent, PBR, facial rig, artist UV, self-intersection and target-device QA are still open. No roadmap promotion.
