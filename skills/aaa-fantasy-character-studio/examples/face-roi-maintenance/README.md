# Actual head ROI maintenance experiment — NOT ACCEPTED

Base: 40f56208e1e6372e174033762970cce9be471daa (v3.4.2 Alpha).
This experiment is not a version upgrade and does not replace the body or groom.

| Test | Prior ROI | Refined ROI |
| --- | ---: | ---: |
| Skin vertices | 77,368 | 77,132 |
| Skin triangles | 154,732 | 154,260 |
| Separate globe meshes | 0 | 2 (960 triangles each) |
| Boundary / nonmanifold edges | 0 / 0 | 0 / 0 |
| Degenerate faces | 0 | 0 |
| Euler characteristic (skin) | 2 | 2 |
| Exact native GLB re-read topology | PASS | PASS |
| Production visual acceptance | REVIEW_REQUIRED | REVIEW_REQUIRED |

10/10 additional targeted unit tests passed in Chat-hosted CPU execution.
Final full trial took 17.341 seconds (including generation, GLB export,
exact re-read and four-view renders for both candidates).
The prior ROI reconstructs prior authored formulas; it is not the exact
v3.4.2 full-body GLB. No real calibrated reference was available.

Rejected experiments:
- Initial uncollapsed prior: 20 degenerate faces.
- Orbital lid bridge trial: skin Euler characteristic -2.
- Subsequent protruding eye trial: topology passed, visual review rejected.
- Final refinement: topology passes, but synthetic face remains visibly
  stylized/unnatural; not approved for integration.

Actual local GLB SHA-256:
- Prior: 17313c96bd79e20bd3e623ca3bc23242514727264ff059ee7321aa6d298c4524
- Refined: fe56feb441ed3e91952a3fe289df1fc8a737021a544c71710f2f3bc9db0e383f

Local execution used the installed earlier native_mesh.py and render_clay.py;
their Git blob IDs differ from the base repo versions. Accordingly, local
metrics are experimental and separate from exact-source CI reproduction:
- local compiler 22ac625a26a407d37d9fe5e89c43b1521357ef63
- local renderer fa3f40a132328c58c0e7d2e7ce5b473af569daf5
- base compiler b5e46011039a81b9f299609bce48d412c0aa7474
- base renderer 1f7cc462e74aa56f142b6cf1c947300b0e3691c6

The experiment generator and test files have been synchronized to the branch.
The new CI workflow produces the complete exact checked-out skill archive,
actual GLBs/renders and validation reports. Do not claim CI passed until
the run is checked. Independent Agent, real-reference accuracy, material,
rigging, continuous collision and device performance remain NOT_TESTED.
No additional paid external API calls; provider entitlement unverified.

See ../../references/face-roi-maintenance.md for execution and next gates.
