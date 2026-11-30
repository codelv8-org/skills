# Actual synthetic rear-curtain refinement — v0.7-dev2 (unreleased)

Run `python scripts/refine_fixture.py NEW_OUTPUT_DIR` then `python scripts/refine_compare.py NEW_OUTPUT_DIR` from the skill root. CI retains exact GLBs, lossless renders, ROI masks, candidate reports, baseline/selected HairIR, comparison.webp, version-comparison.webp and version-comparison.json as workflow artifacts. The complete local measured QA summary below is a compact record; binary previews and assets are reproduced by the scoped CI, not embedded in this source increment.

Scenario: 14 source guides / 672 enlarged diagnostic fibers; 129,024 triangles throughout. Synthetic known target; one root intentionally perturbed, then a small guide offset applied. Side/back/rear-oblique views with reviewed synthetic ROI bands. A front-oblique attempt was blocked by zero valid target orientation samples at sigma=4. This is not a complete hairstyle, physical crown repair or real-reference comparison.

| metric | perturbed | v0.6 mask-only | dev2 selected |
|---|---:|---:|---:|
| combined score | 0.855716 | 0.999112 | 0.999829 |
| worst mask IoU | 0.674946 | 0.997821 | 0.999674 |
| mean axial agreement | 0.977340 | 0.999775 | 0.999781 |
| triangles | 129024 | 129024 | 129024 |

Dev2 accepted trial-02 (explicit root move, 3.751944 mm, tip unchanged) and trial-03 (guide offset). Four trials rolled back: insufficient appearance evidence, mask objective regression twice, orientation/coverage regression. Same input/settings/candidate cap six for version comparison; v0.6 evaluates four, dev2 six, so this is a combined feature comparison rather than an isolated optimizer ablation.

Local runtime: hosted Python 3.13.5, NumPy 2.3.5, trimesh 4.11.1, CPU raster, refinement search 10.235 s. 184/184 tests PASS locally. Exact local baseline GLB SHA256 6b0eb4ffcecb989c33c2d7878c9ef538e4dae936fbf95ab271b1bb8849b021f0; selected 83be4c4ce4a4b937f76e5581608065d7cea50316ad111c9521909b045c31411b. Different floating point/raster dependencies can change byte hashes; reproduce and record actual evidence, do not substitute expected hashes for measured output.

REVIEW_REQUIRED. Native DCC, engine, independent AI Agent, anatomical collision and real-reference fidelity NOT_TESTED. No private reference data. See [development contract](../../references/refinement-development.md).
