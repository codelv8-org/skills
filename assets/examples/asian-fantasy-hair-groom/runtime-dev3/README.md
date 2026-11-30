# v0.7-dev3 runtime validation evidence (unreleased)

Actual execution at [source commit b42c61c](https://github.com/codelv8-org/skills/commit/b42c61c71833476c02c47f563679300eaac5ee40). The complete skill's 189-test regression and both native/browser QA jobs passed. See [measured evidence](qa-evidence.json).

- [Native/engine CI](https://github.com/codelv8-org/skills/actions/runs/46367391253); [native .blend, roundtrip GLB and report artifact](https://github.com/codelv8-org/skills/actions/runs/46367391253/artifacts/15352733478); [actual Three.js LOD PNGs and full browser report artifact](https://github.com/codelv8-org/skills/actions/runs/46367391253/artifacts/15353505065).
- [Regression and exact skill archive](https://github.com/codelv8-org/skills/actions/runs/46367391116/artifacts/15352204981). Artifacts have 14-day retention and may require GitHub sign-in. Reproduce from the pinned source with the two scoped workflows. This directory retains compact measured evidence; full binary artifacts are not permanently committed in this draft.
- Blender 4.5.3 LTS actual native editable 14 guides, 280 points, attached UV, surface translation and save/reopen pass. Card roundtrip preserves vertex locations/triangle counts and all three decoded RGBA maps in this synthetic fixture. Native dense hair render, anatomical pose, tie and collision not certified.
- Three.js r180 WebGL2 SwiftShader actually imports and renders each exact 840/392/168-triangle GLB. Alpha/normal toggle effects and actual mip sample differences verified; one draw each. Fragment layer proxy is not a hardware counter. Software timings are not physical GPU FPS; VRAM not measured. Offline alpha drift needs visual repair.
- No real-reference likeness or independent AI Agent benchmark. Do not infer production quality from scoped PASS. Public release remains v0.6.0 Alpha; v0.7 work stays in draft PR #13 until remaining release gates are reviewed.

Source inputs: `skills/asian-fantasy-hair-groom/examples/native-strands/fitted.hairir.json` and `examples/visual-feedback/selected-lods/*.glb` in the same skill. No private reference used.
