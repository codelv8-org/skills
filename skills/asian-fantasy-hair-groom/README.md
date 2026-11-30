# Asian Fantasy Hair Groom v0.6.0 — Alpha

> Current development: 0.9.0-alpha.4, unreleased. Dev4: [lossless indexed cache](references/playback-cache-development.md), scoped CPU performance benchmark. Dev3: [region-safe material and visual refinement](references/visual-refinement-development.md); material trial ROLLBACK. Dev2 [offline dynamics and native playback](references/dynamics-development.md) remains scoped. Public release HOLD; [backlog closure and evidence](references/backlog-closure.md) still applies. Historical pending flags below are superseded by the current ledger only within their measured scopes. Public 0.6.0 stays Alpha.

Multi-backend, Blender-native-first grooming skill for Xianxia/Wuxia/fantasy long hair, editable strand masters and game hair cards. Includes reviewed-mask vision analysis for single images and blueprints, canonical HairIR with loss-aware legacy card adapter, fail-closed backend router, opt-in MCP inventory, Blender/GroomLab recipes, research-based production and addon selection guidance, deterministic guide-to-ribbon compiler, static addon inspector, untested Blender handoff, schemas, fixture and test evidence. Adds reviewed-stroke fitting, CPU strand geometry, reviewed root patches, projected swatch atlas, crossed card LODs and guide-proxy PBD motion. No learned segmentation/depth, full automatic reconstruction, native Hair Curves graph, full physical atlas bake, dense dynamics, production rigging or game-ready certification.

## Install and run
- Chat: import the single-skill ZIP where Skills upload is supported; use the prompt below. Capability checks determine actual available output. Without Blender, native .blend creation is blocked; hosted Python can run the diagnostic.
- Agent: extract `asian-fantasy-hair-groom/` to the agent skill folder (Codex `~/.codex/skills/`, Claude Code `~/.claude/skills/`, Antigravity `~/.gemini/config/skills/` or workspace equivalent). Check the agent's current skill install docs. Repository universal installer supports named directories once published; once the candidate PR is merged and deployed; check repository status.
- Python 3.11+ stdlib for card core and extension inspector. Optional fixture deps: NumPy, Pillow, Matplotlib, trimesh. Use a disposable environment; install only from trusted package index when permitted. Tested Python 3.13.5 in hosted chat, not independently tested in agents. Blender 4.5/5.x targeted by design, probe required. No proprietary plugin bundled or required.

```sh
python -m unittest discover -s tests -v
python scripts/card_core.py templates/example-guides.json output
python scripts/fixture.py output-fixture
blender --background --factory-startup --python scripts/blender_probe.py
blender --background --factory-startup --python scripts/blender_import.py -- output-fixture/guides.json output-fixture/card_mesh.json handoff.blend
```

## Vision analysis and HairIR (retained)

Use a preinstalled/approved isolated environment for the optional vision stack; install `scripts/requirements-vision.txt` only with permission. Full tests use NumPy, OpenCV, Pillow, Matplotlib, trimesh and jsonschema. The portable HairIR validator remains stdlib-only. The existing 35 router/core tests can be run separately without the new vision dependencies.

```sh
python scripts/vision_reference.py examples/vision-hairir/inputs/single.json output-single
python scripts/vision_reference.py examples/vision-hairir/inputs/multiview.json output-multi
python scripts/hair_ir.py from-analysis output-single/reference-analysis.json analysis.hairir.json
python scripts/hair_ir.py from-legacy examples/diagnostic/guides.json groom.hairir.json --confirm-head-local-frame --analysis output-multi/reference-analysis.json
python scripts/hair_ir.py validate groom.hairir.json
python scripts/hair_ir.py to-cards groom.hairir.json guides-for-cards.json --report handoff-report.json
python scripts/card_core.py guides-for-cards.json output-cards
python scripts/vision_fixture.py new-vision-fixture
```

Both image modes require a reviewed binary mask or explicitly reviewed polygon. Unknown rear/depth remains unknown. Measured axial orientation is modulo pi; automatic signed direction and dense depth are NOT implemented. Sparse 3D point fitting only for manually matched calibrated orthographic views. Keep the reference files alongside the hashed report and use `references/vision-reference.md` and `references/hairir.md`. Analysis-only (zero guides) cannot export cards. Native cross-backend graph/attachment parity is NOT TESTED. See `examples/vision-hairir/vision-evidence.webp`, `qa_evidence.json`, `hairir.json`, `version-comparison.webp` and `test-log.txt` for actual synthetic results. No user reference images are packaged.

## Reviewed stroke fitting and native strand master (v0.4.0)

Use [native strand reference](references/native-strands.md) and the two new schemas. Optional native stack requires NumPy/trimesh; `scripts/requirements-native.txt` also includes the existing vision and Numba preview stack. Install only in approved disposable environment. Reuse exact scalp and HairIR 0.3.0, with reviewed signed strokes, confirmed indexed samples, calibrated orthographic views or explicit single-view normal-coordinate prior. Uncalibrated images remain authored/analysis-only. Native Python is not a DCC or production groom. Outputs `strands.npz`, binding manifest, settings, exact reimported GLB and geometry QA. Separate game cards path stays unchanged.

```sh
python scripts/guide_reconstruction.py fit examples/native-strands/fit-multi.json output-fit
python scripts/native_strands.py output-fit/fitted.hairir.json examples/native-strands/inputs/scalp.json examples/native-strands/strand-settings.json output-strands
python scripts/strand_preview.py output-strands/strands.glb examples/native-strands/inputs/scalp.json output-preview --origin 0 .025 .09 --extent .43
python scripts/strand_fixture.py new-native-fixture
python scripts/backend_router.py --location hosted --require strand_geometry strand_glb_export
```

**Measured synthetic fixture:** 14 fitted guides -> 280 fibers, 27,440 vertices, 53,760 triangles. Same-guide v0.3 card representation 840 vertices/1,064 triangles. Exact GLB reimport and verified generated rest roots; analytic reprojection is not real-image accuracy. See `examples/native-strands/`. 110/110 tests passed; Blender/GroomLab, independent Agent, real likeness, learned segmentation/depth, atlas, dynamics and engine performance not verified. Offline tube master may be much heavier than card mesh. No proprietary dependencies or model weights bundled.

## Strand-to-game diagnostics (v0.5.0)

Optional `scripts/requirements-game.txt` extends the approved hosted native stack with SciPy. See [game LOD contract](references/game-lod.md). Reuse the exact verified v0.4 master; do not claim physical PBR baking. Cross projection creates two perpendicular swatches/cards per guide (duplicate projected instances, unique fibers unchanged). Source-derived alpha and local cross-section normals, authored silver color/roughness, zero-alpha padding, per-tile offline mip coverage candidates. GLB exact material image and UV reimport. Guide proxy pins roots and ties; sampled ellipsoid collision only. Reviewed root edits require exact mask and approved targets.

```sh
python scripts/game_fixture.py new-game-fixture
python scripts/backend_router.py --location hosted --require projected_strand_atlas strand_card_lods guide_proxy_dynamics reviewed_root_patch
python -m unittest discover -s tests -v
```

Measured public synthetic fixture: 14 guides / 280 fibers / 53,760 master triangles to 28 crossed cards with LOD0/1/2 = 840/392/168 triangles; 512x512 atlas; all exact GLB/material reimports pass. Side mask IoU 0.037 (parallel trial) to 0.818 (crossed LOD0); not a real reference score. Guide proxy: 61 frames, zero pin error, max relative segment error 0.759%; reviewed root occupancy 14/15 to 15/15, no automatic crown repair. 139/139 tests passed (110 retained + 29 new). Public inputs synthetic only. Native DCC, independent Agent, dense dynamics, AO, target-engine mips, performance and visual reference fidelity NOT TESTED/NOT BAKED. See `examples/game-lod/` for actual models, image evidence, reports and test log.

## Visual feedback and adaptive LOD (v0.6.0)

See [visual-feedback contract](references/visual-feedback.md). Bounded reviewed calibrated multiview masks, region-local smooth guide offset proposals, exact regenerated GLB render/score, strict rollback, fixed roots/ties. Single or uncalibrated reference remains blocked for optimizer. Adaptive swept-edge allocation preserves global sample/triangle budget; select using matched-view offline mask comparison. Human visual approval still required. 158/158 tests PASS; narrow search rolls back; wider synthetic search improves objective 0.389 -> 0.550, still REVIEW_REQUIRED. Equal-budget synthetic LOD selection uniform/uniform/adaptive; seven v0.5 uniform assets SHA-identical. No actual-reference match, engine or independent Agent certification.

```sh
python scripts/feedback_fixture.py new-feedback-fixture
python scripts/backend_router.py --location hosted --require adaptive_card_lods bounded_mask_refinement
```

## Backend routing

```sh
# Use hosted only if execution location is actually known.
python scripts/backend_router.py --location hosted
python scripts/backend_router.py --location hosted --require guide_cards
python scripts/backend_router.py --location hosted --require native_groom scalp_attachment --allow-diagnostic
# After actual smoke tests, populate runtime.json from backend-manifest.example.json:
python scripts/backend_router.py --manifest runtime.json --require native_groom atlas_bake
```

Exit 2 = blocked; optional diagnostic does not fulfill production request. The MCP inventory helper accepts an explicitly approved installed absolute executable; no automatic installation or tool execution. See [MCP backend adapters](references/mcp-backends.md). Configure the MCP client separately. Use `--policy allow_local` only with approval. HairIR now supports loss-aware legacy card migration and reference-only evidence; native Blender/GroomLab graph round-trip remains untested. The retained fixture is rerun in `examples/diagnostic`; baseline and comparison evidence in `examples/backend-router`.

## Example prompts / triggers
- "วิเคราะห์ทรงผมจากภาพเดี่ยว แยกสิ่งที่เห็นจากสิ่งที่อนุมาน สร้าง reviewed hair mask และ HairIR โดยไม่แต่งข้อมูลด้านหลัง".
- "Analyze a five-view hair blueprint, mark part/tie/perimeter, report camera/occlusion uncertainty and prepare editable HairIR for Blender MCP".
- "สร้างผมเซียนกระบี่สีเงิน มัดครึ่งศีรษะ จาก blueprint นี้ ใช้ Blender Hair Curves แยก scalp regions และสร้าง game hair cards".
- "Repair hairline and crown flow on this existing .blend, preserve guide hierarchy, and test clipping at the ears. Use Hair Tool only if installed and compatible."
- "Build and compare native grooming vs FollicleFX for the same scalp/guide set; no paid dependency unless approved."
- "Generate curved cards with alpha atlas, LOD and verified GLB for Three.js."
- Direct invocation: `asian-fantasy-hair-groom`. Inputs: head/scalp mesh, .blend, guides, cards, hairstyle reference/blueprint, textual design. Negative triggers: image-only concepts, real-life haircut advice, full body without hair-specific task.

## Actual output showcase (diagnostic only)
The v0.3 fixture runs one-view and two-view analysis, exact legacy HairIR round-trip, known sparse landmark fitting and actual card geometry. See `examples/vision-hairir/README.md`. Retained v0.2 evidence follows; identical mesh/pixels do not establish a full hairstyle or improved visual quality.

See `examples/diagnostic/preview.png`, `cards.obj`, `cards.glb`, `guides.json`, `card_mesh.json`, `qa_evidence.json`, `test-log.txt`. 14 authored guides, 798 vertices, 1008 triangles; no degenerate triangles, UV bounds checked. OBJ/GLB reimport through trimesh with same counts. Dashed head outline is a schematic, no head mesh rendered. No textures, no native Blender curves, no true groom/skin, no full hairstyle. No independent agent execution. See [benchmark](references/benchmark.md) for controlled future comparison.

## File map
- `scripts/strand_cards.py`, `guide_physics.py`, `root_repair.py`, `game_fixture.py`, `game_smoke.py`: projected swatches, budgeted LOD, guide proxy, reviewed root repair, reproducible diagnostic and narrow capability smoke tests.
- `SKILL.md`: orchestrator and gates; `agents/openai.yaml`: agent metadata.
- `references/`: research synthesis and linked sources, scalp, physics/cutting, pipeline, addon recipes, cards/export, QA, matched benchmark.
- `scripts/card_core.py`: deterministic ribbon geometry with UV and budget report; `inspect_addon.py`: static archive and manifest inspection.
- `scripts/fixture.py`: synthetic guide generation + real mesh preview and OBJ/GLB reimport; `blender_probe.py`, `blender_import.py`: untested runtime probes/handoff (editable ordinary splines, not native scalp-bound hair curves).
- `scripts/vision_reference.py`, `hair_ir.py`, `vision_fixture.py`: deterministic image evidence, canonical interchange and synthetic regression.
- `scripts/guide_reconstruction.py`, `native_strands.py`, `strand_preview.py`, `strand_fixture.py`: reviewed stroke tracing/fitting, deterministic region-local fiber expansion, exact GLB validation, CPU preview and benchmark.
- `templates/`: vision/HairIR schemas, legacy schema, guide input and atlas/QA examples; `tests/`: regression tests; `examples/diagnostic/`: actual output.
- `catalog/`: candidate metadata/workflow draft, not deployed. Source revision must be bound to an actual repo commit; native Archify rendering pending.

## Compatibility and limits
| Platform | Status |
|---|---|
| Chat hosted Python | Tested vision evidence, HairIR migration, diagnostic/compiler and static add-on inspection |
| Chat hosted Blender | Blocked in current runtime |
| GroomLab MCP / CLI | Documented adapter, live runtime not available |
| Blender MCP | Documented adapter, live runtime not available |
| MCP inventory stdio | Tested synthetic server only |
| Codex / Claude Code / Antigravity / Gemini CLI | Compatible by design; independent execution not tested |
| Blender 4.5 LTS / 5.2 LTS / 5.3 | Targeted documentation, native adapter not tested |
| Hair Tool / GBH / FollicleFX / 3D Hair Brush / Hair Net | Optional documentation reviewed; not installed or tested |

MCP inventory has been tested against a synthetic stdio server only; live Blender and GroomLab integration remains NOT TESTED / BLOCKED in hosted chat. No AAA/game-ready certification. Native integration and independent execution-mode comparison remain pending; catalog PR uses synthetic fixture only. Use only https://github.com/codelv8-org/skills for official distribution.

## Unreleased v0.7 development

See [refinement contract](references/refinement-development.md) and [synthetic rear-curtain example](examples/appearance-refinement/README.md). The integrated optimizer uses exact regenerated GLB with mask/contour and appearance/ROI guards. The public catalog version remains 0.6.0 Alpha. Native DCC, engine and independent Agent tests remain pending.

### Dev3 runtime gates (unreleased)

See [runtime validation](references/runtime-validation.md). Static asset checks and optional hosted Blender/Three.js diagnostics do not replace real-reference, anatomical or hardware production QA.

### Dev4 dense and texture QA (unreleased)

See [dev4 optimization](references/dev4-optimization.md). Candidate reduction does not replace original assets until engine guards pass. Native Python child interpolation and nonrigid/Cycles tests are scoped synthetic diagnostics.

### Dev5 region distribution (unreleased)

See [anatomical development](references/anatomical-development.md). Scoped closed-convex scalp diagnostics and separate kinematic tie coupon only; use approved region maps and review actual rendered geometry. Not full anatomical or production approval.

### Dev6 regional half-up (unreleased)

See [regional development](references/regional-development.md). A new authored synthetic cap with five regions, half-up tie slots and separate loose underlayer. Exact template only, not automatic real-reference reconstruction. Reproduce control/candidate and native rest materialization; do not confuse sampled tie poses or concave coupon with full dynamic collision.

### v0.8-dev1 photo-tail benchmark (unreleased)

See [photo-tail development](references/photo-tail-development.md). First public-photo draft trace, exact geometry and held-out section diagnostic. Does not reconstruct hidden depth, full hairstyle or calibrated head; public version unchanged.

### v0.8-dev2 photo-flow and appearance (unreleased)

See [photo-flow development](references/photo-flow-development.md). Exact pinned photo crop, guarded within-photo orientation field and bounded actual geometry/material trials; preserve baseline when a gate fails. Single view and uncalibrated lighting; no real material or visual approval.

### v0.8-dev3 calibrated multi-view (unreleased)

See [multiview development](references/multiview-development.md). Metric pinhole calibration, robust corresponding-knot triangulation, withheld guide-camera audit and exact GLB comparison on a synthetic known prior. Optional native materialization is diagnostic only. Real multi-view matching and full scalp integration pending.

### v0.8-dev4 scalp completion (unreleased)

See [scalp completion development](references/scalp-completion-development.md). Proper metric registration, bounded barycentric root binding and same-region guide residual completion with per-knot method provenance and a synthetic withheld-guide benchmark. The real body/scalp handoff and visual approval remain unverified.

### v0.9-dev1 render density (unreleased)

See [production density development](references/production-density-development.md). Inferred offline render layer on exact synthetic Dev4 half-up, matched visible-cap diagnostic, optional native materialization, immutable guide master and runtime GLB. Native/real visual approval remains separate.
