# Actual landmark ROI benchmark — diagnostic only

Source: exact PR #15 CI artifact 15377745417, run 46416222981, head
8434251e8a3cdf33c338898a42c9a17291c655cf, checked-out merge commit
28d9ebb5bf33ce6c092f3cd62c769a9303b93db0. The exact archived skill was used;
no older installed compiler/renderer was substituted. Baseline refined GLB
SHA-256 fe56feb441ed3e91952a3fe289df1fc8a737021a544c71710f2f3bc9db0e383f.
Input: 16 authored synthetic design landmarks in manifest.json. No real
reference, no independent reviewer or independent AI Agent. Chat-hosted CPU,
NumPy 2.3.5, SciPy 1.17.0, scikit-image 0.26.0, Pillow 12.3.0.

- 22/22 targeted tests, including stale hashes, camera degeneracy, holdout,
  visibility, reference path/hash/size, locked motion and geometry rejection.
- 4.064903 px baseline fit RMS -> 0.000047934 px selected; holdout is synthetic
  consistency only. 59,107 exact protected vertices; 77,132 skin vertices and
  154,260 skin triangles, 2 x 960 eye triangles unchanged. No topology change.
- Raw fit rejected: 3 sliver triangles; local repair affects 45 vertices,
  max 0.332371 mm adjustment, all original thresholds pass. Excessive and half
  candidates rejected; reduced eligible but worse fit. Final exact GLB
  SHA-256 3d5d9c0116e97cdeedf46d34d44ec23082628026111ff280a5fe20ccfa52b8c4.
- Selected max displacement 6.325 mm, area ratio 0.551..2.122, min normal dot
  0.849, edge ratio 0.569..1.281. Exact native GLB reread topology PASS.
- Actual render still shows cheek/eye-region defects. Diagnostic selection is
  **not** production acceptance. Full-body and groom master not replaced.

[Comparison render](comparison.jpg) · [Manifest](manifest.json) · [Report](report.json)
· [Tests](tests.txt) · [Reproduction and intake contract](../../references/landmark-refinement.md).

AI Chat: executed and measured. AI Agent: NOT_TESTED; CI not an Agent benchmark.
No additional paid external calls; provider free entitlement unverified.
No release version change, no production or stable claim.
