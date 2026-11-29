# Asian Fantasy Hair Groom v0.2.0 — Alpha

Multi-backend, Blender-native-first grooming skill for Xianxia/Wuxia/fantasy long hair, editable strand masters and game hair cards. Includes fail-closed backend router, opt-in MCP inventory, Blender/GroomLab recipes, research-based production and addon selection guidance, deterministic guide-to-ribbon compiler, static addon inspector, untested Blender handoff, schemas, fixture and test evidence. Does NOT implement automatic 2D-to-full-groom reconstruction, automated native Hair Curves attachment, full PBR atlas baking, simulation or production rigging in this version.

## Install and run
- Chat: import the single-skill ZIP where Skills upload is supported; use the prompt below. Capability checks determine actual available output. Without Blender, native .blend creation is blocked; hosted Python can run the diagnostic.
- Agent: extract `asian-fantasy-hair-groom/` to the agent skill folder (Codex `~/.codex/skills/`, Claude Code `~/.claude/skills/`, Antigravity `~/.gemini/config/skills/` or workspace equivalent). Check the agent's current skill install docs. Repository universal installer supports named directories once published; not yet available for this ID on official repo.
- Python 3.11+ stdlib for card core and extension inspector. Optional fixture deps: NumPy, Pillow, Matplotlib, trimesh. Use a disposable environment; install only from trusted package index when permitted. Tested Python 3.13.5 in hosted chat, not independently tested in agents. Blender 4.5/5.x targeted by design, probe required. No proprietary plugin bundled or required.

```sh
python -m unittest discover -s tests -v
python scripts/card_core.py templates/example-guides.json output
python scripts/fixture.py output-fixture
blender --background --factory-startup --python scripts/blender_probe.py
blender --background --factory-startup --python scripts/blender_import.py -- output-fixture/guides.json output-fixture/card_mesh.json handoff.blend
```

## Backend routing (new)

```sh
# Use hosted only if execution location is actually known.
python scripts/backend_router.py --location hosted
python scripts/backend_router.py --location hosted --require guide_cards
python scripts/backend_router.py --location hosted --require native_groom scalp_attachment --allow-diagnostic
# After actual smoke tests, populate runtime.json from backend-manifest.example.json:
python scripts/backend_router.py --manifest runtime.json --require native_groom atlas_bake
```

Exit 2 = blocked; optional diagnostic does not fulfill production request. The MCP inventory helper accepts an explicitly approved installed absolute executable; no automatic installation or tool execution. See [MCP backend adapters](references/mcp-backends.md). Configure the MCP client separately. Use `--policy allow_local` only with approval. No full HairIR translator yet. The retained fixture is rerun in `examples/diagnostic`; baseline and comparison evidence in `examples/backend-router`.

## Example prompts / triggers
- "สร้างผมเซียนกระบี่สีเงิน มัดครึ่งศีรษะ จาก blueprint นี้ ใช้ Blender Hair Curves แยก scalp regions และสร้าง game hair cards".
- "Repair hairline and crown flow on this existing .blend, preserve guide hierarchy, and test clipping at the ears. Use Hair Tool only if installed and compatible."
- "Build and compare native grooming vs FollicleFX for the same scalp/guide set; no paid dependency unless approved."
- "Generate curved cards with alpha atlas, LOD and verified GLB for Three.js."
- Direct invocation: `asian-fantasy-hair-groom`. Inputs: head/scalp mesh, .blend, guides, cards, hairstyle reference/blueprint, textual design. Negative triggers: image-only concepts, real-life haircut advice, full body without hair-specific task.

## Actual output showcase (diagnostic only)
See `examples/diagnostic/preview.png`, `cards.obj`, `cards.glb`, `guides.json`, `card_mesh.json`, `qa_evidence.json`, `test-log.txt`. 14 authored guides, 798 vertices, 1008 triangles; no degenerate triangles, UV bounds checked. OBJ/GLB reimport through trimesh with same counts. Dashed head outline is a schematic, no head mesh rendered. No textures, no native Blender curves, no true groom/skin, no full hairstyle. No independent agent execution. See [benchmark](references/benchmark.md) for controlled future comparison.

## File map
- `SKILL.md`: orchestrator and gates; `agents/openai.yaml`: agent metadata.
- `references/`: research synthesis and linked sources, scalp, physics/cutting, pipeline, addon recipes, cards/export, QA, matched benchmark.
- `scripts/card_core.py`: deterministic ribbon geometry with UV and budget report; `inspect_addon.py`: static archive and manifest inspection.
- `scripts/fixture.py`: synthetic guide generation + real mesh preview and OBJ/GLB reimport; `blender_probe.py`, `blender_import.py`: untested runtime probes/handoff (editable ordinary splines, not native scalp-bound hair curves).
- `templates/`: schema, guide input and atlas/QA examples; `tests/`: regression tests; `examples/diagnostic/`: actual output.
- `catalog/`: candidate metadata/workflow draft, not deployed. Source revision must be bound to an actual repo commit; native Archify rendering pending.

## Compatibility and limits
| Platform | Status |
|---|---|
| Chat hosted Python | Tested diagnostic/compiler and static add-on inspection |
| Chat hosted Blender | Blocked in current runtime |
| GroomLab MCP / CLI | Documented adapter, live runtime not available |
| Blender MCP | Documented adapter, live runtime not available |
| MCP inventory stdio | Tested synthetic server only |
| Codex / Claude Code / Antigravity / Gemini CLI | Compatible by design; independent execution not tested |
| Blender 4.5 LTS / 5.2 LTS / 5.3 | Targeted documentation, native adapter not tested |
| Hair Tool / GBH / FollicleFX / 3D Hair Brush / Hair Net | Optional documentation reviewed; not installed or tested |

MCP inventory has been tested against a synthetic stdio server only; live Blender and GroomLab integration remains NOT TESTED / BLOCKED in hosted chat. No AAA/game-ready certification. Publication and comparison remain pending until real evidence. Use only https://github.com/codelv8-org/skills for official distribution.
