# v0.8-dev2: image-based visible flow and appearance (unreleased)

Keep the existing Dev1 CC0 photo, exact crop and trace. Source attribution: [Indian woman in ponytail.jpg](https://commons.wikimedia.org/wiki/File:Indian_woman_in_ponytail.jpg), Sonisha2112, [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). Pin both original and crop SHA-256, fail closed on a changed input. The fixture is detached single-view tail-only, approximate draft annotation, assumed scale, projection and depth. It does not establish hair identity, true 3D orientation, calibrated lighting or pigment properties.

## Flow and geometry

Run from skill root:
    OPENBLAS_NUM_THREADS=1 python scripts/photo_flow.py EXACT_CROP.png examples/photo-tail/annotation.json NEW_OUT

Extract unsigned axial structure tensor at sigma 1/2/4 px from photo mask interior, with energy/coherence thresholds inherited from fidelity.py. Reserve +/-6 px around each of the seven held-out section rows. Training pixels are >28 px from those section rows, providing a guard beyond the largest filter support. Use fit-only mask in training, complete draft trace for final audit. The split is within one image, not independent validation; do not claim recovered strands.

Re-export/reimport each equal-budget tube GLB and depth-rasterize frontmost face ID at the assumed rear view. Associate visible noncap triangle to its original curve/segment and compare projected axial tangent to image tensor. Use common valid samples, >=64 per scale, >=.60 reference coverage, >=.95 baseline support retained. Train a 9-coefficient regularized polynomial lateral warp on near-vertical sigma2 evidence; preserve y/z, first/last knot and radius, taper at envelope, clamp lateral displacement to 6 px (4.5 mm assumed). Three warp strengths and one small correlated two-scale clump wave. The wave does not create new flyaway strands or solve contacts. Compare exact GLB masks. Select once on training evidence: mean agreement gain >.0005; per-scale regression <=.003; fit-only training IoU drop <=.01. Audit only that choice (or baseline if no candidate); require held-out mean gain >=.0005, per-scale guard, full trace IoU drop <=.01 and held-out edge MAE rise <=1 px. Roll back on failure. Do not tune on audit. Record every trial including failures. The report includes descriptive full-mask metrics for all trials; selection uses training metrics only.

Local verified outcome: 12,835 near-vertical training samples at sigma2. Four valid candidate exports; gains .000275615/.000348036/.000302009/.000231438, all below minimum. Preserve baseline exact GLB SHA 733206be5408109cfff5d3b6a9c6f4dcbdcfb379148849097aca36e094fcba29 and .982760718 IoU. No geometry or appearance improvement inferred from rollback. The held-out orientation audit for baseline measures baseline only; no rejected trial is certified. Physical clearance and hidden views untested.

## Material trial (verified native runtime only)

    python scripts/photo_material.py EXACT_CROP.png examples/photo-tail/annotation.json OUT/selected NEW_MATERIAL

Use Blender 4.5.3 LTS CPU Cycles, fixed native camera, lights, render settings, geometry/radius and direct-color Principled Hair BSDF (see https://docs.blender.org/manual/en/4.5/render/shader_nodes/shader/hair_principled.html). Compare mean absolute difference of 10th/50th/90th display-RGB quantiles per channel on common interior ROI (12 px erosion and alpha >=240). Four authored darker color/roughness proposals; choose only by training improvement >3 display levels, require >=.995 alpha mask IoU and >=.98 support. Audit once on held-out bands, accept only >=3 levels improvement and same guards. Retain all PNGs, reports, save/reopen selected BLEND, require exact positions/radii. GLB is geometry diagnostic, not exported native BSDF. Color/roughness parameters are scene-dependent appearance trials and NOT measured physical material, no matched illumination. Render oblique only as inferred view. No visual approval from numeric quantiles.

233/233 local tests pass (8 added). Native CI result must be checked before reporting. Flyaways, cross-view flow, complete scalp reconstruction, hairline, material under known lighting, dense physical collision, live tie, GroomLab, hardware metrics, independent Agent and permanent catalog release remain pending.
