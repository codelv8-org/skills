# v0.8-dev3: calibrated multi-view guide reconstruction (unreleased)

## Scope and required evidence

The synthetic coupon uses 64 of the Dev1 photo-derived prior curves and 24 ordered knots per curve as known 3D ground truth. It is NOT a set of real multi-view photographs, not evidence of actual strand visibility and not automatic correspondence or dense reconstruction. Dev1/Dev2 selected assets remain unchanged. Keep public 0.6.0 Alpha and visual REVIEW_REQUIRED. Do not use generated alternate views as calibrated observations.

The narrow metric pinhole solver accepts a 640x640 undistorted crop per view, 3–12 training cameras, 1–256 explicitly corresponding guide IDs with 2–96 knots, and 8–256 noncoplanar metric calibration landmarks with 4–256 disjoint calibration holdout landmarks per view. Coordinates refer to the same head-local metric frame and reviewed image crop. Use `[null,null]` for missing observation pairs. Do not mark an unknown/occluded observation as visible. A real input requires reviewed identity and ordered knot correspondence, reviewed calibration measurements, consent/license and verified image bytes; the solver validates digest syntax for HUMAN_REVIEWED_IDS but the caller must verify actual bytes and review. No lens distortion estimation; undistort/crop/scale observations consistently upstream. No automatic matching, head/scalp registration or root binding.

## Procedure

1. Build a `0.8-multiview-guides-1` JSON training contract (use the fixture's `training-contract.json` as the exact example). Required: `units: m`, `image_size: [640,640]`, `distortion_status: NONE_OR_PREUNDISTORTED`, `correspondence_status: SYNTHETIC_KNOWN_IDS` or `HUMAN_REVIEWED_IDS`, `guide_ids`, `knots`, `training_views`. Each view needs a unique `id`, `role: FIT`, nonempty `basis`, `fit_world_m`, `fit_uv_px`, `calibration_holdout_world_m`, `calibration_holdout_uv_px`, `guide_uv_px` (guide x knot x 2), and for human-reviewed input `image_sha256`. Store guide audit views and ground truth separately, never pass them to the solver.
2. Fit normalized DLT pinhole matrices from training calibration landmarks; validate rank, singular-value gap, intrinsics, cheirality and both calibration fit/holdout max residual <=2 px. Calibration holdout is a camera quality gate, not guide fitting data. Reject degenerate or inconsistent cameras rather than supply guessed depth.
3. At each knot, enumerate pairwise linear triangulation hypotheses, require >=3 inlier views within 1.5 px and positive depth, and at least one acute ray intersection angle >=5 degrees. Refine once on consensus with nonlinear reprojection least squares. Keep per-knot inlier, rejected and missing view indices, residual and parallax. If unsupported, return null coordinates and UNKNOWN, never fill them with observed geometry or claim HairIR binding. Inspect possible ambiguous IDs and disconnected segments before use.
4. Only after reconstruction, audit on a separately stored calibrated camera with guide observations excluded from solve. Preserve metric ground truth and all report evidence. A synthetically generated correspondence can be valid for arithmetic validation even where a real hair fiber would be occluded: do not claim a visible match.

## Reproduce

From skill root, with existing game requirements:

    OPENBLAS_NUM_THREADS=1 python scripts/multiview_guides.py NEW_FIXTURE
    OPENBLAS_NUM_THREADS=1 python scripts/multiview_guides.py NEW_SOLVE --contract NEW_FIXTURE/training-contract.json
    python -m unittest discover -s tests -v

Optional hosted native route with pinned Blender 4.5.3 Python module:

    python scripts/multiview_native.py NEW_FIXTURE NEW_NATIVE

The benchmark creates 4 fit cameras and a 5th guide-audit camera, 24 fit/8 held-out metric landmarks per camera, seeded Gaussian annotation noise (0.12 px calibration, 0.25 px guide), 307 missing observations and 205 deliberately wrong observations on disjoint knots. The baseline intersects rear-view rays with the prior y=0.12m plane; candidate uses robust multi-view triangulation. Same 64 curves, 1536 points and 12,288 triangles. Exact reimported GLB perspective diagnostic uses three known true matched cameras (not recovered cameras); inspect comparison.webp, masks and report. Native route materializes the three variants from exact NPZ, checks save/reopen coordinates and radii and actual Blender camera projection against known synthetic matrices, renders 3 matched views per variant. Native report is required before claiming PASS.

Local measured 3D RMSE 8.6713 -> 0.3133 mm; depth RMSE 8.6158 -> 0.1744 mm; independent guide-view reprojection RMS 4.8367 -> 0.4389 px; held-out-view mask IoU 0.3908 -> 0.7867. All 1536 knots reconstructed, 205/205 injected outliers rejected, 0 clean knots rejected in this controlled fixture. 244/244 local tests passed (11 added), native hosted result must be verified. No real photo multi-view, automatic matching, calibrated lighting, scalp binding, physics or full hairstyle approval.

References: OpenCV camera calibration and stereo triangulation (https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html); Neural Haircut (https://openaccess.thecvf.com/content/ICCV2023/html/Sklyarova_Neural_Haircut_Prior-Guided_Strand-Based_Hair_Reconstruction_ICCV_2023_paper.html). Independent implementation, no third-party code/models/data copied. Previous CC0 photo provenance retained in Dev1/2.
