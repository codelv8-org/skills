# v0.8-dev1 single-view photo-tail benchmark (unreleased)

This is the first real-photo-derived visible-tail shape diagnostic, not calibrated multi-view reconstruction or a full hairstyle. Keep public release 0.6.0 Alpha and existing v0.7 development baselines. Real-reference visual approval, general scalp mapping and independent execution modes remain pending.

## Source and annotation contract

The example uses the rear-view public photo [Indian woman in ponytail.jpg](https://commons.wikimedia.org/wiki/File:Indian_woman_in_ponytail.jpg) by Sonisha2112, [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/), original 768 x 1024 pixels. The 750 x 1000 annotation coordinate frame is a proportional display resize; crop [0,240,640,880]. The assistant inspected the displayed photo and traced the visible ponytail below the tie with ten fit sections and seven distinct held-out sections. These are approximate and NOT human reviewed. The photo itself is not bundled. Optional hosted retrieval records a SHA-256 and dimensions, not a prior-pinned content hash. If unavailable, the benchmark runs on the documented draft trace only, never labels the photo bytes verified. Retain attribution even under CC0. Do not redistribute private inputs. The optional photo crop removes EXIF through conversion and is identified as a crop, not a reconstructed image.

`examples/photo-tail/annotation.json` includes source/license, dimensions, trace basis, review status, camera status, fit/holdout [row,left,right] triples, crop and explicit unobserved priors. This narrow adapter requires the documented annotation framing and assumptions. Do not use human-reviewed status unless actually reviewed. No camera calibration, absolute size or hidden depth is measured. Keep an assumed rear orthographic projection, 0.75 mm/px and 0.45 elliptical depth ratio explicitly as priors, not biometric measurements. No automatic segmentation or image-to-scalp registration.

## Geometry and gate

Run from the skill root:
    OPENBLAS_NUM_THREADS=1 python scripts/photo_tail_fit.py examples/photo-tail/annotation.json NEW_OUT
    # Optional --photo LOCAL_CC0_ORIGINAL.jpg after provenance verification.

Use shape-preserving cubic interpolation (PCHIP) of center and width over fit rows. Control uses only endpoint observations and generic width taper. Fitted uses all ten fit rows, never held-out rows. Both generate the same 768 deterministic elliptical disk fibers, 40 samples per curve, 4-sided tubes, equal 245,760 triangles, staggered tip lengths and fixed diagnostic radii. Export exact GLB with reimport guard; render at the same assumed rear camera and an explicitly inferred oblique view. Trace mask includes all draft rows and is a fitted-data comparison, not independent test data. Seven held-out edge measurements test within-photo interpolation only, not held-out images. Candidate gate: IoU improvement >=.05 and holdout mean edge error <=70% of control; preserve prior on failure. Local metrics: IoU .6710817 -> .9827607; held-out mean edge error 17.2857 -> 1.2857 px, max 26.5 -> 2.5 px. Visual gate stays REVIEW_REQUIRED. Realistic flow, texture, color, individual strands and side/back shape not established.

## Native optional route

    python scripts/photo_tail_native.py OUT/control examples/photo-tail/annotation.json NEW_NATIVE_CONTROL
    python scripts/photo_tail_native.py OUT/fitted examples/photo-tail/annotation.json NEW_NATIVE_FITTED

Use verified Blender 4.5.3 bpy with retained dependencies. Materialize editable native hair curves from exact NPZ, save/reopen and coordinate error, render CPU Cycles Principled Hair BSDF under the same assumed camera. The tail is detached: no scalp-bound HairIR, upstream guides, live tie, skinning, dynamics or collision. No invented scalp bindings. Require actual native reports and PNGs before claiming scoped native PASS.

225/225 local regression tests PASS (8 new). Hosted CI outcome requires verification. Remaining release gates: calibrated multi-view real-reference contract with reviewed masks/landmarks, complete half-up scalp fit and crown/hairline, native tie rig, real visual/material approval, GroomLab, hardware performance, independent AI Chat/AI Agent and permanent catalog release. All actual geometry and binary artifact evidence should be traceable to exact source commit.
