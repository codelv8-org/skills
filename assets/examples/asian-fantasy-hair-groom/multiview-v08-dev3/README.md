# v0.8-dev3 metric multi-view benchmark (unreleased)

Actual execution at [source commit 338b5a0](https://github.com/codelv8-org/skills/commit/338b5a0c20d756a18f9e80fbbf2ba31db5844d5f). [Measured QA evidence](qa-evidence.json).

![Actual native reconstructed side view](native-side-thumb.webp)

- Synthetic known Dev1 photo-derived prior, not real calibrated capture. 64 ordered guides, 1,536 knots, 12,288 triangles in each variant. Four fit cameras and one withheld guide-audit camera. Seeded noise, missing and corrupted observations; known correspondence IDs, no automatic matching or measured visibility.
- [Multi-view CI](https://github.com/codelv8-org/skills/actions/runs/46386911550) PASS. 3D RMSE 8.6713 -> 0.3133 mm; depth RMSE 8.6158 -> 0.1744 mm; withheld guide reprojection RMS 4.8367 -> 0.4389 px. All 205 injected outliers rejected, 307 missing observations and no unknown knots in this fixture. Held-out mask IoU .3908 -> .7867 under identical known true cameras. Local/CI radii and masks equal; max coordinate delta 1.624e-10 m, two GLB binary hashes differ. Baseline is the same-fixture single-view plane, not an actual previous-version production output.
- Blender 4.5.3 LTS CPU Cycles: native 64 curves for each of three variants, nine actual matched renders, max native camera reprojection difference .000114 px; native save/reopen positions/radii equal to float32 inputs. Detached synthetic guides, no scalp/tie/dynamics or visual approval.
- [Actual GLBs, BLENDs, masks, render PNGs, calibration and per-knot reports](https://github.com/codelv8-org/skills/actions/runs/46386911550/artifacts/15361616238); [regression and exact skill archive](https://github.com/codelv8-org/skills/actions/runs/46386911300/artifacts/15360792696). 244/244 tests, eight workflow runs PASS. Validated 316-file skill package exactly matches CI source content. Artifact retention 14 days; compact thumbnail and QA evidence retained here, full permanent binaries pending.
- Keep PR #13 draft, public 0.6.0 Alpha. Real reviewed multiview, full scalp integration, realistic visual quality, independent AI Agent, GroomLab, hardware, final catalog/Archify/overview remain pending.
