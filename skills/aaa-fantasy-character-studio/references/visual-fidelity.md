# v3.4 visual-fidelity integration diagnostic

## Scope and capability
Default remains bald hair-ready body. This optional synthetic benchmark is not an automatic image-to-3D or production hair generator. Require reviewed anatomy/hairline for real work; do not use the authored angular boundary on arbitrary heads. Keep prior masters immutable. Use verified free hosted CPU only, Python 3.13.5 and `scripts/requirements-visual.txt`; no paid service or local compute by default. The companion owns all strands/cards/textures. Use actual pinned Asian Fantasy Hair Groom 0.6.0 modules; `pin_strands` checks Git blob hashes. HairIR 0.3.0 and MeshIR v1 unchanged. Runtime entitlement and transitive dependency license audit remain unverified. See [free-only.md](free-only.md) and [character-assembly.md](character-assembly.md).

## Reproduce from exact v3.1 high master and v3.3 baseline
Use fresh paths. `HIGH` = accepted v3.1 body directory, `OLD_RUNTIME` = accepted v3.2 body, `OLD_FLOWING` = v3.3 flowing character GLB. `HAIR` = actual companion directory. Preserve all failed outputs. Review source hashes and companion version before execution.

```sh
python scripts/scalp_refinement.py "$HIGH" expanded-high
python scripts/surface_pipeline.py expanded-high expanded-runtime --hair-skill "$HAIR"
python scripts/strand_assembly_fixture.py expanded-runtime groom-first
python scripts/textured_assembly.py expanded-runtime groom-first assembly-first --hair-skill "$HAIR" --lod LOD0 --compile
python scripts/strand_assembly_fixture.py expanded-runtime groom-refined --lift .017 --tail-clearance .218 --root-lift .015 --root-spread .15
python scripts/textured_assembly.py expanded-runtime groom-refined assembly-refined --hair-skill "$HAIR" --lod LOD0 --compile
python scripts/strand_assembly_fixture.py expanded-runtime groom-dense --count 112 --base-count 112 --fibers 32 --lift .017 --tail-clearance .218 --root-lift .015 --root-spread .12 --bundle-spread .009 --radius .00045
python scripts/textured_assembly.py expanded-runtime groom-dense assembly-dense --hair-skill "$HAIR" --lod LOD0 --compile
python scripts/groom_repair.py expanded-runtime groom-dense assets/visual-v34-repair.example.json groom-fixed
python scripts/textured_assembly.py expanded-runtime groom-fixed assembly-fixed --hair-skill "$HAIR" --lod LOD0 --compile
python scripts/render_masked.py "$OLD_FLOWING" render-v33
python scripts/render_masked.py assembly-first/character.glb render-first
python scripts/render_masked.py assembly-refined/character.glb render-refined
python scripts/render_masked.py assembly-dense/character.glb render-dense
python scripts/render_masked.py assembly-fixed/character.glb render-fixed
python scripts/visual_gap_qa.py expanded-runtime visual-qa --previous "$OLD_RUNTIME" --renders render-v33 render-first render-refined render-dense render-fixed
```

The bounded repair example is pinned to the actual rejected dense HairIR hash, not a general repair. On a mismatch stop, inspect exact collision/geometry and author a newly reviewed repair spec; never blindly replace the hash. The compiler records a failed sampled candidate instead of deleting it; verify its `qa.json` explicitly. `--roots-only` omits collision and may not pass the collision gate. `LOD1` is the CLI default; use `--lod LOD0` for this benchmark. Only LOD0 was assembled and pose-tested here.

## Gates and interpretation
- Exact original scalp face subset, oriented topological disk, harmonic UV (actual legacy overlap validator), revision increment and stale groom rejection. Expanded scalp is a synthetic authoring candidate, not an independently reviewed anatomical boundary. Preserve bald body welded geometry and posed positions; re-export with new scalp mapping. Old scalp/HairIR remain available and valid only for their own revision.
- Actual companion strands and projected atlas, verified barycentric roots, card membership, source GLB attributes, embedded PNG bytes, alpha MASK and tangent orthogonality. See [glTF 2.0 specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html). No claim of dense DCC bake, engine tangent parity or physical material. Card compiler output retains its own schema/version labels. Author diagnostic hair tint separately from original projected swatch bytes.
- Preserve old body BIN/descriptor prefix in combined GLB, rigid head weights and exact shared skin. Verify fiber and card-center attachment on 13 fixed body poses, <=1 micrometre. Use signed distance on all card vertices, centroids and unique edge midpoints (including transparent portions); no sample deeper than 1 mm. Preserve rejects and recompile from actual corrected guide source. No continuous collision, hair-hair/self collision or secondary-motion certificate.
- Compare same-camera 512px views at fixed scale and center, projected visible expanded scalp ROI on same welded body. `render_masked.py` uses actual embedded alpha with bilinear lookup, no mip/normal/PBR shading. Coverage is not likeness; report every view, no averaging away a regression. A diagnostic selection can improve coverage and pass sampled collision but remain visually rejected. For this synthetic dense style, a provisional 90% per-view coverage target is a QA review flag, not a universal anatomical threshold.
- Independent real-reference anatomy/face/hands/feet, artist topology/UV, dense material, arm-flex defects, hair dynamics and target engine remain required. Do not declare production or Stable. Preserve both exact candidates and QA evidence. Next close gaps with independent approved anatomy/hairline and real reference rather than endlessly increasing card count.
