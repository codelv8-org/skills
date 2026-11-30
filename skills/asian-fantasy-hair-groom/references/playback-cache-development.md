# v0.9-dev4: lossless indexed animation cache (unreleased)

Public v0.6.0 Alpha remains unchanged. First scoped performance step; no change to HairIR 0.3.0, native BLEND, runtime GLB, material, geometry, motion, sampled contact or visual approval. Preserve the original selected Dev2 NPZ. Candidate is a separate optional CPU reader sidecar, not Blender GN playback or game streaming.

## Reproduce

Retrieve exact `selected/dynamics.npz` from [Dev2 CI artifact](https://github.com/codelv8-org/skills/actions/runs/46411531522/artifacts/15374626648) or the SHA/CRC-verified retained archive in the existing archive branch. Use hosted Python 3.11+ with NumPy and Pillow. Verify the retained SHA and use a fresh output directory:

```sh
python scripts/playback_cache.py selected/dynamics.npz NEW_OUTPUT --expected-sha dce5628438047ae7941db9cbd83d8cc6ab620cef46e8f898fd8b9dfb9c031429
python -m unittest discover -s tests -p test_playback_cache.py -v
```

Validate exact array shape/dtype, bounded sizes, finite values, positive radii, guide prefix and trusted source SHA. Encode each frame's dense/guide positions and head matrix separately using reversible byte shuffle and DEFLATE; radius and fps stored once. Index includes shapes, dtype, source SHA and per-entry size/hash. Reject malformed size, duplicate/unknown entries, wrong source hash, corrupt frame, out-of-range index and overwrite. Use only trusted hash-pinned files; entry checks are integrity checks, not digital signatures. Require externally verified candidate SHA before distributing. Read `IndexedCache.frame(zero_based_index)` and `IndexedCache.static()` inside a context manager. All dynamic/static array bits must equal the original. Preserve rejected candidates and original; do not substitute into an existing playback engine without separate tests.

## Measured scope

25 frames, 6144 curves, 36 points/curve, 768 guides. 68,218,064 -> 56,020,543 bytes (17.88% smaller), logical dynamic array bytes 74,652,000 -> 2,986,080 per requested frame (96% lower payload, not RSS). Hosted Python 3.13.5 / NumPy 2.3.5, isolated repeat, warm OS page cache; 12 deterministic random requests, 3 samples each. Median whole NPZ arrays reloaded per request 3.62225 s vs indexed 0.11023 s; already-loaded NPZ index 0.00000762 s; load-once sequential 0.30057 s vs indexed sequential 0.22776 s. Encode 2.36788 s. Predeclared scoped gates: exact array bits, archive size <=105%, random-reload median ratio <=0.5, frame payload <=10%. All pass in this hosted benchmark. Candidate SHA-256 0a275a51d89a7d1dabb60e5e581fe32a24ad436a69a87bc4b94e2dfcb5da5584. All 25 frames and static arrays bit-exact; actual orthographic centerline raster at frames 1/13/25 pixel-identical. Diagnostic render only, no native beauty or improved geometry claim. Timings environment-specific; preloaded NPZ remains faster for RAM-resident random indexing. Native playback integration, peak RSS/VRAM, physical GPU/mobile, real reference, self-contact, live physics, GroomLab and independent Agent remain unverified. Ten new tests; local 292/292 across completed module groups (initial run timed out during vision module; last three modules rerun completely). Public release HOLD.
