# Changelog

## 3.1.0 — 2026-11-30 — Alpha (candidate)

### Added
- Optional free CPU continuous implicit body prototype: bounded anatomical parameters, 14M voxel budget, marching cubes, short-edge repair, closed oriented edge and Euler gates, actual GLB bind geometry, crown extraction.
- Approved, hash-pinned fixed-camera ROI visual feedback, per-view rejection and selection report, synthetic target generator and three trial specs.
- 28 regression tests; 74/74 PASS, no skips in tested hosted environment.
- Actual v3.0/v3.1 technical render comparison and v3.1 initial/refined/adverse evidence. Selected mesh: 132,850 triangles, 66,427 vertices, 1 connected component, 0 boundary/nonmanifold/duplicate/degenerate faces, 2,127 crown triangles, 13/13 actual companion root probes; 1 mm negative root rejected. Synthetic mean ROI IoU 0.900131 -> 0.975797; adverse candidate rejected.

### Changed
- G2 can route to a bounded continuous prototype before anatomy review. Existing standard-library compiler, MeshIR v1 and HairIR 0.3.0 remain unchanged.

### Fixed
- Near-degenerate marching-cubes triangles handled by bounded micro-edge contraction; reject Euler/edge regressions. Reject unapproved parameter deltas, changed identity/grid, stale scalp revisions and per-view metric regressions.

### Removed / breaking changes
- None for v3.0 compiler or handoff contract. New anatomy spec and optional dependency pins are separate.

### Known limitations
- Selected prototype is an original symmetric authored study, not reconstruction of a real reference or certified production anatomy. Eye recesses, fingers and foot envelopes are coarse; no independent anatomical approval, eyelid/eyeball rig, individual toes, full hairline, general UV/retopology, bake/PBR, deformation, real hair assembly/collision, engine performance, independent Agent, or verified provider free entitlement. Prior/current camera comparison uses a related synthetic A-pose brief, not a matched real image reference. New overview illustration and live CI/Archify rendering pending.

## 3.0.0 — 2026-11-30 — Alpha (candidate)

### Added
- Mandatory free-only and cloud-first runtime/entitlement policy.
- Body-only, hair-ready and head-only scopes; separate optional outfit scope.
- Native body-to-scalp adapter for HairIR 0.3.0, exact source/selection hashes, semantic roles, head frame and attachment UV validation.
- Actual GLB bind-surface verification and synthetic body/scalp benchmark with 12 root probes and a negative 1 mm test using the companion validator.
- 20 new tests, 46 total passing in the hosted development environment.

### Changed
- Body owns the complete bald head, skin and scalp. Asian Fantasy Hair Groom owns all scalp hair, guides, cards, textures and hair dynamics.
- Model choice is capability-based; no model name is assumed to guarantee tools or free entitlements.
- Production gates retained, with scoped exclusions explicitly recorded.

### Fixed
- Explicit axis conversion and anatomical-side convention; reject altered source/selection/scalp, unsupported topology, inconsistent triangle winding, invalid rigid head weights and attachment UV overlap.

### Removed / breaking changes
- Hair construction no longer belongs to the default character pipeline. Default output excludes clothing, armor and accessories; opt in to separate outfit assets.
- Native MeshIR v1 and HairIR 0.3.0 unchanged. Do not reuse legacy scalp binding without verifying exact geometry and rebinding after edits.

### Tests and known limitations
46/46 local hosted Python unit tests pass. Native CPU fixture is not an anatomical or visual production benchmark. Independent agent, matched v2/v3 real character comparison, complete companion groom, native animation/rig, collisions, PBR, full engine import, free-tier quota and target device performance are not tested. New concept overview and production-level release evidence are pending.

## 2.0.0 — previous release (historical)
Agent-native cloud MeshIR compiler, native GLB export, CPU clay renderer, exact-candidate gate tooling; published diagnostic compiler fixture (18 triangles, 19 vertices). Prior tests retained, not a matched body-quality baseline.

## 1.0.0 — initial release (historical)
Fantasy character workflow with independent quality gates and G1 diagnostic prototype. See repository history for original records and evidence.
