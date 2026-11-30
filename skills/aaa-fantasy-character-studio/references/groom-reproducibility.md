# Synthetic v3.4 numerical replay recovery (unreleased)

Use only for the original dense diagnostic fixture and the exact body/scalp and settings pinned in `scripts/groom_repro.py`. Do not apply to arbitrary HairIR or production groom. The historical repair spec remains unchanged and the generic `groom_repair.py` still rejects stale hashes. Byte-identical sources use the historical spec. A numerical variant is a distinct source, never relabeled as identical.

1. Reproduce the dense fixture and compile the actual LOD0 with the pinned companion. Preserve the rejected GLB, its full 13-pose QA, original HairIR and settings.
2. Check body/scalp hashes, original recipe hash, exact settings, binding and companion hashes. Compute the canonical numerical fingerprint: quantize only non-root guide positions, card widths and width axes into 1e-12 component bins. All other values (including root positions and barycentric bindings), ordering and metadata must match the historical canonical fingerprint. Reject unknown differences or bin-boundary drift; do not loosen the gate.
3. Re-read exact GLB and verify its body, card geometry, textures, source membership and skin. Remeasure rest collision; require the known wrap-004 pattern (one sample deeper than 1 mm per pose in the original QA, depth between 1 and 4 mm, 13 poses). Author a NEW hash-bound repair spec for the variant only after these checks, retaining the historical spec and source. This is candidate-only; never approve from fingerprint or rest evidence alone.
4. Run the original repair and recompile. Require all 13 pose samples to pass the existing 1 mm threshold and 1 um root gate, compare the exact selected GLB and all card/texture hashes with the historical selected result, then rerun the existing maintenance, coverage, and browser/engine gates. If any gate fails, retain the reject and stop.

From the skill directory, with actual generated inputs and verified free hosted dependencies:

```sh
python scripts/groom_repro.py BODY DENSE REJECTED_ASSEMBLY assets/visual-v34-repair.example.json NEW_EVIDENCE NEW_GROOM --hair-skill COMPANION
python scripts/textured_assembly.py BODY NEW_GROOM NEW_ASSEMBLY --hair-skill COMPANION --lod LOD0 --compile
python scripts/maintenance_lods.py BODY NEW_GROOM NEW_MAINTENANCE --hair-skill COMPANION
python -m unittest discover -s scripts -p 'test_*.py' -v
```

See [actual replay evidence](../examples/groom-replay/README.md). Do not claim complete v3.4.2 replay from the earlier stage alone. No production anatomy, continuous collision, independent AI Agent, or target-device certification. Provider free entitlement remains unverified.
