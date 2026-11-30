"""v0.7 development: matched appearance diagnostics, not a naturalness or likeness score."""
import numpy as np
from scipy.ndimage import gaussian_filter, binary_erosion


def require(ok, message):
    if not ok:
        raise ValueError(message)


def calibrate(xyz, pixels, fit_indices, size, tolerance_px=2.):
    """Fit a scaled orthographic camera; independently evaluate held-out reviewed points.
    Coordinates are head-local metres, pixels x right/y down. No perspective or hidden depth fit.
    Return a renderer-compatible camera only when holdout, fit, and roll constraints pass.
    """
    x, y = np.asarray(xyz, float), np.asarray(pixels, float)
    require(x.ndim == 2 and x.shape[1] == 3 and y.shape == (len(x), 2), 'landmark shape')
    require(np.isfinite(x).all() and np.isfinite(y).all(), 'nonfinite landmarks')
    require(type(size) is int and 128 <= size <= 4096 and 0 < tolerance_px <= 10, 'camera limits')
    require(np.all((y >= 0) & (y < size)), 'landmark outside image')
    ids = list(fit_indices)
    require(all(type(i) is int and 0 <= i < len(x) for i in ids) and len(set(ids)) == len(ids), 'invalid fit indices')
    hold = sorted(set(range(len(x))) - set(ids))
    require(len(np.unique(x, axis=0)) == len(x) and len(np.unique(y, axis=0)) == len(y), 'duplicate landmark correspondence')
    require(len(ids) >= 6 and len(hold) >= 2, 'six fit and two independent holdout points required')
    xc, yc = x[ids].mean(0), y[ids].mean(0)
    a = x[ids] - xc
    singular = np.linalg.svd(a, compute_uv=False)
    require(singular[-1] > 1e-6 and singular[-1]/singular[0] > .02, 'rank-deficient/near-planar fit')
    m = np.linalg.lstsq(a, y[ids] - yc, rcond=None)[0].T
    u, s, vt = np.linalg.svd(m, full_matrices=False)
    require(s[-1] > 1e-8, 'degenerate camera')
    scale = float(s.mean())
    axes = u @ vt
    right, up = axes[0], -axes[1]
    view = np.cross(right, up)
    pitch = float(np.degrees(np.arcsin(np.clip(view[2], -1, 1))))
    angle = float(np.degrees(np.arctan2(view[0], -view[1])))
    expected = np.cross([0., 0., 1.], view)
    require(np.linalg.norm(expected) > .17, 'near-pole camera unsupported')
    expected /= np.linalg.norm(expected)
    roll = float(np.degrees(np.arccos(np.clip(expected @ right, -1, 1))))
    # Re-evaluate the exact roll-free renderer camera, not the unconstrained affine fit.
    right, up = expected, np.cross(view, expected)
    axes = np.stack([right, -up]); offset = yc - scale * (axes @ xc)
    pred = scale * (x @ axes.T) + offset
    errors = np.linalg.norm(pred-y, axis=1)
    origin = xc + axes.T @ ((offset + scale*(axes @ xc) - size/2)/-scale)
    # image centre = scale*(x-origin)@axes.T + size/2
    fit_max, hold_max = float(errors[ids].max()), float(errors[hold].max())
    aspect_error = float(abs(s[0]-s[1])/scale)
    passed = fit_max <= tolerance_px and hold_max <= tolerance_px and roll <= 1. and abs(pitch) <= 80. and aspect_error <= .02 and .02 <= size/scale <= 5.
    return {'status': 'PASS_CALIBRATION_ONLY' if passed else 'REVIEW_REQUIRED',
            'fit_max_px': fit_max, 'holdout_max_px': hold_max, 'holdout_indices': hold,
            'per_point_error_px': errors.tolist(), 'roll_error_deg': roll, 'scale_anisotropy': aspect_error,
            'camera': {'angle_deg': angle, 'pitch_deg': pitch, 'origin_m': origin.tolist(), 'extent_m': size/scale, 'size_px': size} if passed else None,
            'human_review_required': True}


def field(rgb, mask, sigma):
    """Axial structure tensor on the mask interior; intensity gradients are not physical strands."""
    g = np.asarray(rgb, float)
    require(g.ndim == 3 and g.shape[2] == 3 and g.shape[:2] == mask.shape, 'RGB/mask shape')
    require(np.isfinite(g).all() and g.min() >= 0 and g.max() <= 255, 'RGB range')
    g = (g @ np.array([.2126, .7152, .0722]))/255.
    gy, gx = np.gradient(gaussian_filter(g, sigma=.7))
    xx, yy, xy = [gaussian_filter(z, sigma) for z in (gx*gx, gy*gy, gx*gy)]
    energy = xx+yy
    anisotropy = np.hypot(xx-yy, 2*xy)
    coherence = anisotropy/np.maximum(energy, 1e-12)
    # Double-angle tangent, invariant to root-to-tip sign.
    q = np.stack([yy-xx, -2*xy], axis=-1)/np.maximum(anisotropy[..., None], 1e-12)
    valid = binary_erosion(mask, iterations=int(np.ceil(3*sigma+3))) & (energy > 1e-5) & (coherence > .35)
    return q, valid, g


def compare(reference, candidate, ref_mask, cand_mask, regions, *, matched_appearance=False):
    """Require same verified view/lighting for orientation; region masks are reviewed image ROIs."""
    a, b = np.asarray(ref_mask), np.asarray(cand_mask)
    require(a.ndim == 2 and a.shape == b.shape and min(a.shape) >= 64, 'mask shape')
    require(a.dtype == b.dtype == np.bool_ and a.any() and b.any(), 'nonempty boolean masks required')
    require(not any(m[0].any() or m[-1].any() or m[:,0].any() or m[:,-1].any() for m in (a,b)), 'clipped masks')
    require(isinstance(regions, dict) and regions, 'reviewed region masks required')
    region_iou = {}
    for name, roi in regions.items():
        r = np.asarray(roi)
        require(r.dtype == np.bool_ and r.shape == a.shape and (a & r).sum() >= 16, 'invalid region ROI: '+name)
        region_iou[name] = float((a & b & r).sum()/( (a | b) & r).sum())
    result = {'iou': float((a & b).sum()/(a | b).sum()), 'region_iou': region_iou,
              'appearance_status': 'NOT_COMPARABLE', 'scales': []}
    if matched_appearance is not True:
        return result
    for sigma in (1., 2., 4.):
        qa, va, ga = field(reference, a, sigma)
        qb, vb, gb = field(candidate, b, sigma)
        common = va & vb
        n = int(common.sum()); count = int(va.sum())
        coverage = n/max(count, 1)
        cosine = np.clip((qa[common]*qb[common]).sum(1), -1, 1)
        result['scales'].append({'sigma_px': sigma, 'reference_samples': count, 'matched_samples': n,
             'coverage': coverage, 'axial_agreement': float(((cosine+1)/2).mean()) if n else None})
    if all(s['reference_samples'] >= 64 and s['matched_samples'] >= 64 and s['coverage'] >= .6 for s in result['scales']):
        result['appearance_status'] = 'COMPARABLE_DIAGNOSTIC'
        result['axial_agreement'] = float(np.mean([s['axial_agreement'] for s in result['scales']]))
        result['min_orientation_coverage'] = min(s['coverage'] for s in result['scales'])
    else:
        result['appearance_status'] = 'REVIEW_REQUIRED_LOW_EVIDENCE'
    return result


def accept(baseline, incumbent, candidate, *, min_gain=.005, max_drop=.01):
    """Fail closed. Guard every view, ROI, scale and baseline against cumulative drift."""
    require(0 < min_gain <= .1 and 0 <= max_drop <= .05, 'invalid thresholds')
    require(set(baseline) == set(incumbent) == set(candidate) and len(candidate) >= 2, 'matched multiview results required')
    for views in (baseline, incumbent, candidate):
        if any(v['appearance_status'] != 'COMPARABLE_DIAGNOSTIC' for v in views.values()):
            return False, 'insufficient comparable evidence'
    for views in (baseline, incumbent, candidate):
        for v in views.values():
            require([s['sigma_px'] for s in v['scales']] == [1., 2., 4.], 'invalid scale evidence')
            vals = [v['iou'], v['axial_agreement'], *v['region_iou'].values(), *(s[k] for s in v['scales'] for k in ('coverage', 'axial_agreement'))]
            require(all(np.isfinite(x) and 0 <= x <= 1 for x in vals), 'invalid metric evidence')
    for name, new in candidate.items():
        for old in (baseline[name], incumbent[name]):
            require(set(old['region_iou']) == set(new['region_iou']), 'region set mismatch')
            if new['iou'] < old['iou']-max_drop or any(new['region_iou'][k] < v-max_drop for k,v in old['region_iou'].items()):
                return False, 'silhouette/region regression: '+name
            if any(n['axial_agreement'] < o['axial_agreement']-max_drop or n['coverage'] < o['coverage']-max_drop for o,n in zip(old['scales'],new['scales'])):
                return False, 'orientation/coverage regression: '+name
    score = lambda v: float(np.mean([x['axial_agreement'] for x in v.values()]))
    return (True, 'diagnostic improvement; human review required') if score(candidate) > score(incumbent)+min_gain else (False, 'no minimum appearance gain')
