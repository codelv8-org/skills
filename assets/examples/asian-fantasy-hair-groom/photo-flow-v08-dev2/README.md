# v0.8-dev2 photo-flow and native appearance evidence (unreleased)

Actual execution at [source commit 55d03e2](https://github.com/codelv8-org/skills/commit/55d03e2d50fed374e8aefb1e6d72e41a482801e4). [Measured QA evidence](qa-evidence.json).

![Actual selected native rear render](native-selected-thumb.webp)

- Reference: [Indian woman in ponytail.jpg](https://commons.wikimedia.org/wiki/File:Indian_woman_in_ponytail.jpg), Sonisha2112, CC0 1.0. Pinned original and resized/cropped image SHA-256; draft trace not human reviewed. Single assumed view/depth/scale, no calibrated lighting.
- [Flow and native appearance CI](https://github.com/codelv8-org/skills/actions/runs/46383575452) PASS. Four exact-GLB flow candidates (including clump-wave trial) improve train agreement by at most .000348, below .0005 minimum; all rollback. Selected Dev1 GLB byte-identical, IoU .982760718, 768 curves / 30,720 points / 245,760 triangles. All local/CI masks and radii equal; max candidate coordinate delta 6.94e-18 m. No flow improvement accepted.
- Native Blender 4.5.3 LTS CPU Cycles fixed-scene material trials, training RGB quantile error 64.11 -> 27.39; held-out same-photo error 64.56 -> 25.22 on 7010 pixels, alpha mask IoU 1, exact native coordinates/radii after save/reopen. Selected darker direct-color shader, unchanged roughness .30. Actual appearance is still overly regular with bright highlights; visual REVIEW_REQUIRED. These are display RGB quantiles, not physical material properties.
- [Actual assets, rejected trials, reports and renders](https://github.com/codelv8-org/skills/actions/runs/46383575452/artifacts/15359008594), retained 14 days. [Regression and exact skill archive](https://github.com/codelv8-org/skills/actions/runs/46383575379/artifacts/15358654735) 233/233 PASS, validated 312-file skill content identical to CI source. All seven workflow runs passed. Thumbnail and compact evidence retained here; full permanent binaries pending.
- Keep PR #13 draft/public 0.6.0 Alpha. No independent Agent, real-reference full hairstyle, calibrated multiview, live tie, physical clearance, GroomLab or hardware benchmark approval.
