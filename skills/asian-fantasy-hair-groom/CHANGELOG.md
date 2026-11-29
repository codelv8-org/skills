# Changelog

## 0.3.0 — 2026-11-30 — Alpha

### Added
- Single-view and multiview reviewed-mask intake, coarse polygon include/exclude, observed/inferred/unknown landmarks, source/crop hashes, unsigned structure-tensor orientation with low-coverage reporting and optional provided depth provenance.
- Calibrated orthographic sparse landmark fitting with rank/condition/reprojection checks; matched-mask IoU and normalized symmetric contour metrics.
- Unified HairIR 0.3.0 schema, structural/semantic validator, reference-only and legacy migration, scalp barycentric rest-pose root checks, tie/parent graph and material/physics intent, loss-aware legacy card handoff.
- Actual synthetic image and geometry regression showcase, single and multiview evidence, matched v0.2/v0.3 comparison, 42 additional tests.

### Changed / fixed
- G1 now requires explicit uncertainty and reviewed masks, separate analysis-only vs geometry outputs, and camera evidence before calibrated metrics. Prevent unknown landmarks from carrying coordinates, duplicate crops from claiming independent evidence, and unverified roots from claiming attachment.
- Preserve previous 0.2 compiler/router, original fixtures and frontmatter. No breaking change to legacy guide data; HairIR migration is new and requires confirmed coordinate frame. No features removed.

### QA and known limitations
- 77/77 tests pass (35 retained + 42 new). Exact legacy guide JSON, mesh SHA-256 and preview pixels match v0.2.0; OBJ/GLB geometry reimport passes. Synthetic sparse point and mask metrics measured, not independent likeness metrics.
- No learned segmentation/depth, no full automatic image-to-guide engine, no live Blender/GroomLab native round-trip, PBR baking, dynamics, engine verification or independent Agent benchmark. Narrow synthetic side view has very low orientation coverage; this is explicitly reported. Release remains Alpha.
- Retain earlier concept overview (illustrative only), and publish synthetic actual showcase, not user reference derivatives. Native Archify and Pages verification require successful repository CI.

## 0.2.0 — 2026-11-30 — Alpha (packaged candidate)

### Added
- Capability-based deterministic router, hosted-only default and explicit local opt-in; separate blocked diagnostic route.
- Opt-in stdio MCP inventory with protocol negotiation, pagination, timeout; no tools/call.
- Blender MCP and GroomLab MCP/CLI adapter recipes, manifest template and per-capability evidence rules.
- Retained baseline fixture and same-input geometry regression.

### Changed
- Broadened Blender-first workflow to approved GroomLab fallback without relaxing QA; updated roadmap and staged catalog.
- Refreshed overview using earlier generated concept, clearly labeled (not geometry evidence).

### Tests and limits
- 35 tests passed (13 original, 22 additional). MCP tests use synthetic stdio server; no live Blender/GroomLab server. See examples/backend-router.
- No complete groom, atlas, simulation, cross-backend performance parity or independent Agent benchmark. Native compiler remains cards-only. No breaking changes to 0.1 guide schema; no removed features. GitHub release and native Archify finalize pending.

## 0.1.0 — 2026-11-30 — Alpha (packaged candidate)

### Added
- Research-based scalp region, hair mechanics, haircut and fantasy style reference modules.
- Blender native tools and verified-source optional add-on selection/installation guidance.
- Deterministic authored-guide ribbon compiler, UV metadata and geometry report; static addon archive inspection.
- Blender capability probe and editable legacy spline/card handoff (runtime untested).
- JSON input schema, atlas and QA templates, synthetic fixture and regression tests.
- Candidate catalog metadata, source-linked workflow draft and matched comparison protocol.

### Tests
- 13 stdlib unit tests: PASS; input JSON Schema validated.
- Synthetic AI Chat hosted Python fixture: 14 guides, 798 vertices, 1,008 triangles; OBJ and GLB count reimports PASS; actual CPU mesh preview.
- Blender probe on system Python: BLOCKED (bpy missing); no Blender/Add-on installation performed.

### Known limitations
No full reference hairstyle, actual Blender master, baked PBR atlas, motion, engine runtime or independent Agent test. Overview concept and native Archify finalize not generated. GitHub catalog not published. No prior version (fixture baseline only). No breaking changes, removals or prior fixes.
