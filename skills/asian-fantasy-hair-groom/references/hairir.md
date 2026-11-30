# Unified HairIR 0.3.0

HairIR is the canonical, versioned design and interchange contract, **not** a native Blender/GroomLab file or an automatic reconstruction model. Use `templates/hairir.schema.json` plus `scripts/hair_ir.py validate`; JSON Schema handles structure and the Python validator adds cross-field, hierarchy, numerical and provenance checks. Keep source HairIR immutable during conversion; save versioned derived candidates. No external DCC is required for validation/migration. The actual implemented adapter is the loss-aware legacy card contract; Blender/GroomLab native graph import/export and attachment round-trip remain NOT TESTED.

## Coordinate, identity and evidence
- Canonical head-local rest frame, meters, right-handed, +X lateral, +Y posterior, +Z up. Do not infer anatomical left/right from +X alone; record the head reference. For legacy inputs confirm coordinate frame and transform explicitly before migration. A schema change or handedness mismatch must fail, not silently transform.
- `seed` deterministic integer. `scope` diagnostic, authored_candidate, or production_candidate; none implies release PASS. `scalp` null or a SHA-256-pinned triangulated head-local JSON mesh descriptor (triangle count, source). Use an actual mesh, not placeholder sphere, for reference likeness. Store the mesh separately. `regions` named IDs with provenance, optional normalized flow tangent, density and mask references. Review vectors against scalp normals separately. Avoid interpolating across part boundaries.
- `anchors` named tie positions in meters, source basis. `guides` stable unique IDs, region, root-to-tip `points_m`, evidence status (`authored`, `inferred`, `observed_projection`, `imported_unverified`), view IDs, optional `clump_parent`, card profile and preserved legacy extensions. No cyclic or dangling parent graph. `observed_projection` claims visible 2D correspondence only, not true 3D depth. Root binding `unverified`, `scalp_barycentric` (triangle and 3 weights), or `tie` (anchor ID and upstream parent). Tied tail starts at the anchor; parent endpoint must be within provisional 0.5mm. Legacy root_uv is preserved as an unverified extension, not attachment proof.
- `reference` null or hash/filename/embedded analysis report. Keep referenced images/masks/NPZ/NPY in analysis directory, verify SHA before reuse; the JSON does not embed all binary evidence. A pure image intake may have zero guides, no scalp and unknown depth. Material and physics intent (`not_specified`, `authored_intent`) never means baked or simulated. The `native_backend_status` is NOT_TESTED in this release; store real DCC evidence externally instead of changing this field to PASS.
- `legacy_card_metadata` preserves previous root-level keys and seed; `card_profile` stores widths, orientation, UV rectangle, cross segments, bow and atlas family where supplied. Unknown legacy fields round-trip under `legacy_extensions`, but cannot overwrite canonical keys. Nonfinite numbers, duplicate IDs/points, invalid UVs, unverified bindings with bogus triangle indices, missing parents and root errors are rejected.

## CLI workflow
From the skill root:

```sh
# Only after verifying legacy input uses the canonical axes and meters:
python scripts/hair_ir.py from-legacy examples/diagnostic/guides.json groom.hairir.json --confirm-head-local-frame
python scripts/hair_ir.py validate groom.hairir.json
python scripts/hair_ir.py to-cards groom.hairir.json guides-for-cards.json --report handoff-report.json
python scripts/card_core.py guides-for-cards.json cards-output
# Analysis-only intake:
python scripts/hair_ir.py from-analysis output-multi/reference-analysis.json reference.hairir.json
# Explicit measured binding check against exact scalp mesh:
python scripts/hair_ir.py verify-bindings groom.hairir.json scalp.json --output root-check.json
```

For `verify-bindings`, scalp JSON contains canonical `coordinate_system`, `vertices_m` (meter XYZ array) and `triangles` (0-based triples). Hash exact bytes and put descriptor in HairIR. It checks rest-pose barycentric distance against root position at the bound triangle (default 0.5mm); reject hash mismatch, invalid/degenerate triangle. Unverified roots -> PARTIAL; actual out-of-tolerance root -> FAIL. Tie checks compare anchor/upstream endpoint. This is not a deformation/collision or surface-UV test. Use actual native scalp/engine verification afterward.

## Loss-aware backend handoff
The legacy card adapter reconstructs the original JSON data without changing existing card fields. Retain `handoff-report.json`: the compiler does not evaluate scalp attachment, reference fields, region masks/flow, tie constraints, material intent, simulation or native graph. Do not confuse exact card payload/mesh equality with exact native graph parity. Card generation from zero guides is blocked. Convert guides to Blender/GroomLab only using the runtime-discovered recipe and actual local-space conversion; compare input/output guide IDs, counts, shape, roots, region/parent association, anchors, materials and unsupported fields. Native graphs, procedural stack, interpolation, attachments, depth and physics cannot be assumed to survive. Preserve source and report any loss; reroute only after verification, otherwise BLOCKED/PARTIAL.

## Evidence required for later cross-backend release
Use a matched scalp and guide set plus real image views; compare native save/reopen, coordinates, anchor/root errors, normalized silhouette, clump topology, atlas and motion. Use the actual geometry and rendered preview from each exact candidate. The public v0.3 synthetic diagnostic validates 2D evidence and v0.2 legacy guide round-trip only. Independent Agent and native-backend round-trips are NOT TESTED; v0.4 adds reviewed indexed stroke fitting and native CPU strand geometry without changing HairIR schema. See [native-strands.md](native-strands.md). Full automatic image reconstruction and native DCC graph parity are not established.
