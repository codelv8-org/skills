# v3.4.1 actual maintenance evidence

Baseline: exact v3.4 expanded body and selected 224-guide / 7,168-fiber groom. Chat-hosted CPU, no paid external API or local user compute. HairIR 0.3.0 unchanged. Original body, hair and rejected candidates retained. See [maintenance workflow](../../references/maintenance.md).

- [Elbow comparison](elbow-comparison.jpg) and [exact report](weight-repair-report.json): 1,505 weight rows modified; same rest geometry, UV, texture, skin and clips; 3→0 extreme faces in 20 pose samples. Scalp unchanged.
- [LOD2 comparison](lod2-comparison.jpg): uniform 10 (117 samples >1 mm) and uniform 12 (39) rejected; adaptive 12 (4,928 triangles, 0) selected. LOD0/1 retained uniform. Exact LOD reports and [summary](maintenance-summary.json). 39 selected sampled poses; not continuous collision or visual quality certification.
- [Body tests](body-tests.txt) and [companion tests](hair-tests.txt): 153 and 159 respectively. Companion exact-zero assertion corrected at 1e-12 m with 1 mm displaced-root rejection; compiler/validator unchanged.
- [Proxy baseline](motion-initial.json) and [refined proxy](motion-refined.json): max stretch 31.18%→3.48% with the same 12% limit and 0.5-second duration, 224 pinned roots and nonzero motion. No anatomical collider, dense strands or engine motion.
- [Dependency metadata](dependency-inventory.json) is an installed dependency inventory, not a legal audit or verified free-tier entitlement.

Release stays Alpha PARTIAL. No independent reference-driven anatomy, artist topology/UV, dense bake, facial/finger rig, natural hairline, fully passed visual coverage, continuous/hair-hair collision, dense motion, independent Agent or target device certification. No v3.5 implementation. Prior visual evidence remains in `../visual-v34`.
