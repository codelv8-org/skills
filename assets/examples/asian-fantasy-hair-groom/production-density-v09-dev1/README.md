# v0.9-dev1 actual density and native comparison (unreleased)

Actual execution at [source commit c28c982](https://github.com/codelv8-org/skills/commit/c28c982c945273e179f0e95b2139711953e6f932). [Measured evidence](qa-evidence.json).

![Actual matched native before/after hero renders](native-comparison-thumb.webp)

- Exact v0.8-dev4 synthetic Half-up prior; 768 original guides retained, 6144 render curves, 5376 inferred children, 221184 points, 3146 rest tie slots, 112 tagged tail flyaways. Twelve bounded repairs, no rejected children and zero strict convex centerline crossings. No physical radius clearance, self-contact or native dynamics proof.
- Actual matched CPU tube coverage: front 40.40% -> 76.70%, side 61.44% -> 86.93%, rear 82.15% -> 97.07%, hero 66.55% -> 90.64%. Mean gain 25.20 percentage points. Different strand counts and radii, not equal-budget quality comparison. Master HairIR and runtime 221184-triangle GLB remain byte-identical. Six local/hosted sidecar hashes and all rendered masks match.
- [Density and native CI](https://github.com/codelv8-org/skills/actions/runs/46395701809) PASS: Blender 4.5.3 LTS, three matched variants (legacy shader, dark shader on unchanged guides, dense dark), 12 CPU Cycles renders and exact float32 save/reopen of positions, radii, surface UV, tie and parent attributes. Dark appearance still gray/silver with excessive specular highlights; front hairline and separated clumps remain. Visual REVIEW_REQUIRED. Native BSDF does not imply runtime GLB parity.
- [Actual assets and reports](https://github.com/codelv8-org/skills/actions/runs/46395701809/artifacts/15368020486), [regression and source ZIP](https://github.com/codelv8-org/skills/actions/runs/46395701477/artifacts/15365971053). 264/264 tests, ten workflows PASS. Validated 323-file skill content equals CI snapshot. Retention 14 days; compact actual comparison and measured evidence permanent.
- Keep PR #13 draft/public v0.6.0 Alpha. Real-reference, actual body/scalp, native live dynamics, physical clearance, GroomLab, hardware, independent Agent and full catalog release gates remain pending.
