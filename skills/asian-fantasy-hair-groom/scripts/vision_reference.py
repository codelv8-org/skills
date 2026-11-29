"""Image evidence from reviewed hair masks; no neural weights or network calls.
Coordinates: original source crop (x0,y0,x1,y1), then local pixel centers.
Orientation is axial (modulo pi), never a signed root-to-tip direction.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

MAX_PIXELS = 16_000_000
VISIBILITY = {"observed", "inferred", "unknown"}
VIEWS = {"front", "back", "left", "right", "three_quarter_left", "three_quarter_right", "top", "other"}


def load_json(path):
    def reject(v):
        raise ValueError("nonfinite JSON: " + v)
    return json.loads(Path(path).read_text(encoding="utf-8"), parse_constant=reject)


def save_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def resolve(base, name):
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise ValueError("use relative input paths")
    p = (Path(base) / name).resolve()
    if not p.is_relative_to(Path(base).resolve()) or not p.is_file():
        raise ValueError("input outside workspace or missing")
    return p


def read_image(path, mode="RGB"):
    with Image.open(path) as im:
        if im.width * im.height > MAX_PIXELS:
            raise ValueError("image exceeds pixel cap; crop/downsample explicitly")
        return np.asarray(im.convert(mode))


def binary_mask(path, shape):
    m = read_image(path, "L")
    if m.shape != shape or not np.isin(m, [0, 255]).all() or not m.any():
        raise ValueError("reviewed mask must be nonempty binary PNG, exactly crop-sized")
    return m == 255


def rasterize_polygons(shape, include, exclude=()):
    """Rasterize reviewed polygons, not semantic segmentation. Crop-local pixels."""
    h,w=shape
    if type(h)!=int or type(w)!=int or min(h,w)<9 or h*w>MAX_PIXELS or not isinstance(include,list) or not include:
        raise ValueError("invalid polygon canvas")
    im=Image.new("L",(w,h));draw=ImageDraw.Draw(im)
    for polygons, color in ((include,255),(exclude,0)):
        if not isinstance(polygons,(list,tuple)):
            raise ValueError("invalid polygon list")
        for poly in polygons:
            if not isinstance(poly,list) or len(poly)<3 or not all(isinstance(p,list) and len(p)==2 and all(type(x) in (int,float) and math.isfinite(x) for x in p) and 0<=p[0]<w and 0<=p[1]<h for p in poly):
                raise ValueError("invalid or out-of-bounds polygon")
            draw.polygon([tuple(p) for p in poly],fill=color)
    m=np.asarray(im)==255
    if not m.any():raise ValueError("empty polygon mask")
    return m


def landmarks(items, shape):
    if not isinstance(items, list):
        raise ValueError("landmarks must be a list")
    ids = set()
    for p in items:
        k, status, xy = p.get("id"), p.get("status"), p.get("xy_px")
        if not isinstance(k, str) or not k or k in ids or status not in VISIBILITY or not isinstance(p.get("basis"), str) or not p["basis"].strip():
            raise ValueError("invalid landmark ID/status/basis")
        ids.add(k)
        if status == "unknown":
            if xy is not None:
                raise ValueError("unknown landmarks cannot carry invented coordinates")
        elif (not isinstance(xy, list) or len(xy) != 2 or not all(type(v) in (int, float) and math.isfinite(v) for v in xy) or not 0 <= xy[0] < shape[1] or not 0 <= xy[1] < shape[0]):
            raise ValueError("landmark out of crop")
    return items


def axial_orientation(rgb, mask, sigma=1.7, coherence_min=.35, energy_min=1e-5):
    """Local structure tensor. Reject boundary, flat and low-coherence areas.
    Return tangent angle in [0,pi), coherence and valid mask; confidence is
    a heuristic texture coherence, NOT a calibrated probability or depth.
    """
    if rgb.ndim != 3 or rgb.shape[2] != 3 or rgb.shape[:2] != mask.shape or min(mask.shape) < 9:
        raise ValueError("bad RGB/mask shape")
    if not math.isfinite(sigma) or not .5 <= sigma <= 8 or not 0 <= coherence_min <= 1 or not 0 < energy_min < 1:
        raise ValueError("invalid orientation parameters")
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.
    dx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3, scale=1/8)
    dy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3, scale=1/8)
    blur = lambda a: cv2.GaussianBlur(a, (0, 0), sigmaX=sigma, sigmaY=sigma)
    xx, yy, xy = blur(dx*dx), blur(dy*dy), blur(dx*dy)
    energy = xx + yy
    coherence = np.clip(np.sqrt((xx-yy)**2+4*xy**2) / np.maximum(energy, 1e-12), 0, 1)
    angle = np.mod(.5*np.arctan2(2*xy, xx-yy)+np.pi/2, np.pi).astype(np.float32)
    # Keep tensor neighborhood away from hard segmentation borders.
    r = int(math.ceil(3*sigma))+1
    interior = cv2.erode(mask.astype(np.uint8), np.ones((2*r+1, 2*r+1), np.uint8), borderType=cv2.BORDER_CONSTANT, borderValue=0).astype(bool)
    valid = interior & (coherence >= coherence_min) & (energy >= energy_min)
    return angle, coherence.astype(np.float32), valid


def orientation_preview(angle, coherence, valid):
    # Hue encodes modulo-pi axis; low confidence pixels remain dark.
    hsv = np.zeros((*angle.shape, 3), dtype=np.uint8)
    hsv[..., 0] = np.minimum(179, angle*180/np.pi).astype(np.uint8)
    hsv[..., 1] = 220
    hsv[..., 2] = np.where(valid, 80+175*coherence, 0).astype(np.uint8)
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)


def camera_validate(cam):
    if cam is None:
        return None
    if not isinstance(cam,dict):raise ValueError("camera must be object or null")
    if cam.get("kind") != "orthographic_affine_px" or cam.get("status") != "calibrated" or not str(cam.get("basis", "")).strip():
        raise ValueError("only documented calibrated orthographic affine cameras accepted")
    a = np.asarray(cam.get("matrix"), dtype=np.float64)
    if a.shape != (2, 4) or not np.isfinite(a).all() or np.linalg.matrix_rank(a[:, :3]) != 2:
        raise ValueError("invalid affine camera")
    # Orthographic pixel scaling is isotropic; reject arbitrary skew.
    u, v = a[:, :3]; n1,n2 = np.linalg.norm(u),np.linalg.norm(v)
    if abs(np.dot(u,v)) > 1e-6*n1*n2 or abs(n1-n2) > 1e-6*max(n1,n2):
        raise ValueError("camera axes are not orthogonal equal-scale")
    return a


def project_points(points, camera):
    a = camera_validate(camera)
    if a is None:
        raise ValueError("projection requires calibrated camera")
    p = np.asarray(points, dtype=np.float64)
    if p.ndim != 2 or p.shape[1] != 3 or not np.isfinite(p).all():
        raise ValueError("invalid 3D points")
    return p @ a[:, :3].T + a[:, 3]


def lift_correspondence(observations, max_error_px=2.0, max_condition=100.0):
    """Fit a single 3D point from explicitly matched observed orthographic pixels.
    Reject underconstrained or inconsistent views. Not strand reconstruction.
    """
    if len(observations)<2 or not 0<max_error_px<=10:
        raise ValueError("at least two calibrated observations required")
    matrices=[]; targets=[]
    for camera, xy in observations:
        a=camera_validate(camera)
        if a is None or not isinstance(xy,list) or len(xy)!=2 or not all(type(x) in (int,float) and math.isfinite(x) for x in xy):
            raise ValueError("calibrated observed point required")
        matrices.append(a[:,:3]);targets.append(np.asarray(xy)-a[:,3])
    A=np.vstack(matrices);b=np.concatenate(targets)
    if np.linalg.matrix_rank(A)!=3 or np.linalg.cond(A)>max_condition:
        raise ValueError("poor camera baseline; 3D depth underconstrained")
    p=np.linalg.lstsq(A,b,rcond=None)[0]
    errors=[float(np.linalg.norm(project_points([p],camera)[0]-xy)) for camera,xy in observations]
    if max(errors)>max_error_px:
        raise ValueError("matched landmark reprojection exceeds threshold")
    return {"point_m":p.tolist(),"max_reprojection_error_px":max(errors),"per_view_reprojection_error_px":errors,"condition_number":float(np.linalg.cond(A)),"scope":"calibrated sparse landmark estimate only"}


def compare_masks(ref, candidate, *, head_height_px, camera_verified=False):
    """Compare already matched opaque silhouettes. Not a general 3D quality score."""
    if not camera_verified:
        raise ValueError("matched calibrated camera evidence required")
    if ref.shape != candidate.shape or ref.ndim != 2 or ref.dtype != bool or candidate.dtype != bool or not ref.any() or not candidate.any():
        raise ValueError("matched nonempty binary masks required")
    if not math.isfinite(head_height_px) or not 0 < head_height_px <= ref.shape[0]:
        raise ValueError("valid measured head height required")
    kernel = np.ones((3,3),np.uint8)
    edge = lambda m: m & ~cv2.erode(m.astype(np.uint8),kernel,borderType=cv2.BORDER_CONSTANT,borderValue=0).astype(bool)
    a,b=edge(ref),edge(candidate)
    dist = lambda e: cv2.distanceTransform((~e).astype(np.uint8),cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
    d = np.r_[dist(a)[b], dist(b)[a]] / head_height_px
    i = int(np.count_nonzero(ref&candidate)); u=int(np.count_nonzero(ref|candidate))
    return {"scope":"matched 2D opaque silhouettes only","iou":i/u,"symmetric_boundary_mean_head_fraction":float(d.mean()),"symmetric_boundary_p95_head_fraction":float(np.percentile(d,95)),"symmetric_boundary_max_head_fraction":float(d.max()),"head_height_px":head_height_px}


def analyze(manifest_path, output):
    mp = Path(manifest_path).resolve(); base = mp.parent; m=load_json(mp)
    mode=m.get("mode"); vs=m.get("views")
    if m.get("schema_version") != "0.3.0" or mode not in ("single", "multiview") or not isinstance(vs,list) or not 1<=len(vs)<=16 or (mode=="single" and len(vs)!=1) or (mode=="multiview" and len(vs)<2):
        raise ValueError("single=1 view; multiview=2..16 views; schema 0.3.0")
    unknown=m.get("unobserved")
    if not isinstance(unknown,list) or not all(isinstance(u,str) and u.strip() for u in unknown) or not unknown:
        raise ValueError("record unobserved regions/geometry; do not silently fill hidden details")
    out=Path(output).resolve(); out.mkdir(parents=True,exist_ok=True)
    if out==base or any(out.iterdir()):
        raise ValueError("use a new empty output directory; retain previous evidence")
    ids=set(); fingerprints=set(); records=[]
    for view in vs:
        vid=view.get("id"); label=view.get("label")
        if not isinstance(vid,str) or not vid or len(vid)>60 or not all(c in "abcdefghijklmnopqrstuvwxyz0123456789_-" for c in vid) or vid in ids or label not in VIEWS:
            raise ValueError("invalid/duplicate view ID or label")
        ids.add(vid)
        source=resolve(base,view["image"]); rgb=read_image(source); h,w=rgb.shape[:2]
        crop=view.get("crop_px",[0,0,w,h]);
        if not isinstance(crop,list) or len(crop)!=4 or not all(type(i)==int for i in crop) or not (0<=crop[0]<crop[2]<=w and 0<=crop[1]<crop[3]<=h):
            raise ValueError("invalid crop")
        fingerprint=(sha(source),tuple(crop))
        if fingerprint in fingerprints:
            raise ValueError("duplicate source/crop is not independent evidence")
        fingerprints.add(fingerprint); x0,y0,x1,y1=crop; rgb=rgb[y0:y1,x0:x1]; shape=rgb.shape[:2]
        mask_source=view.get("mask_method")
        if mask_source not in ("human_reviewed", "vision_polygon_reviewed", "synthetic_ground_truth", "model_reviewed"):
            raise ValueError("require reviewed mask provenance; no automatic semantic segmentation claim")
        if "polygons" in view:
            if "mask" in view or mask_source not in ("human_reviewed","vision_polygon_reviewed","synthetic_ground_truth"):
                raise ValueError("reviewed polygons require explicit provenance and no duplicate mask")
            q=view["polygons"];mask=rasterize_polygons(shape,q["include"],q.get("exclude",[]))
        else:
            mask_path=resolve(base,view["mask"]); mask=binary_mask(mask_path,shape)
        lm=landmarks(view.get("landmarks",[]),shape); cam=view.get("camera"); camera_validate(cam)
        ys,xs=np.nonzero(mask)
        angle,coh,valid=axial_orientation(rgb,mask)
        # npz fields remain numeric; never use pickle. Preserve invalidity separately.
        ori_path=out/(vid+"-orientation.npz")
        np.savez_compressed(ori_path, angle_rad=np.where(valid,angle,0).astype(np.float32), coherence=np.where(valid,coh,0).astype(np.float32), valid=valid)
        Image.fromarray(orientation_preview(angle,coh,valid)).save(out/(vid+"-orientation.png"))
        Image.fromarray(rgb).save(out/(vid+"-crop.png"))
        Image.fromarray(mask.astype(np.uint8)*255).save(out/(vid+"-mask.png"))
        overlay=rgb.copy(); edges=mask & ~cv2.erode(mask.astype(np.uint8),np.ones((3,3),np.uint8),borderType=cv2.BORDER_CONSTANT,borderValue=0).astype(bool); overlay[edges]=[78,245,179]
        for p in lm:
            if p["status"]!="unknown":
                xx,yy=map(lambda v:int(round(v)),p["xy_px"]); cv2.circle(overlay,(xx,yy),3,(255,207,70) if p["status"]=="observed" else (247,110,185),-1)
        Image.fromarray(overlay).save(out/(vid+"-overlay.png"))
        depth=view.get("depth")
        depth_record={"status":"unknown","reason":"No measured or approved depth supplied"}
        if depth is not None:
            if depth.get("kind") not in ("relative_estimate", "metric_measured") or not isinstance(depth.get("basis"),str) or not depth["basis"].strip():
                raise ValueError("depth requires kind and provenance")
            dp=resolve(base,depth["file"]); values=np.load(dp,allow_pickle=False,mmap_mode="r") if dp.suffix==".npy" else None
            if not isinstance(values,np.ndarray) or values.shape!=shape or not np.issubdtype(values.dtype,np.number) or np.iscomplexobj(values) or not np.isfinite(values[mask]).all():
                raise ValueError("depth must be crop-sized finite numeric NPY in hair mask")
            if depth["kind"]=="metric_measured" and (depth.get("units")!="m" or cam is None or np.any(values[mask]<=0)):
                raise ValueError("metric depth requires measured meters, calibrated camera and positive depth")
            target=out/(vid+"-depth.npy"); np.save(target,np.where(mask,values,0),allow_pickle=False)
            depth_record={"status":"provided","kind":depth["kind"],"basis":depth["basis"],"units":depth.get("units","relative"),"file":target.name,"sha256":sha(target)}
        records.append({"id":vid,"label":label,"source_sha256":fingerprint[0],"source_size_px":[w,h],"crop_px":crop,"crop_size_px":[shape[1],shape[0]],"mask_method":mask_source,"mask_sha256":sha(out/(vid+"-mask.png")),"mask_file":vid+"-mask.png","hair_pixels":int(mask.sum()),"mask_bbox_px":[int(xs.min()),int(ys.min()),int(xs.max()+1),int(ys.max()+1)],"landmarks":lm,"camera":cam,"orientation":{"kind":"axial_mod_pi","method":"structure_tensor","sigma_px":1.7,"coherence_min":.35,"energy_min":1e-5,"file":ori_path.name,"sha256":sha(ori_path),"valid_pixels":int(valid.sum()),"valid_fraction_of_mask":float(valid.sum()/mask.sum()),"coverage_status":"LOW_COVERAGE" if valid.sum()/mask.sum()<.2 else "MEASURED_2D","mean_coherence_valid":float(coh[valid].mean()) if valid.any() else None,"signed_root_to_tip":"NOT_INFERRED"},"depth":depth_record})
    if mode=="multiview" and len({x["label"] for x in records})<2:
        raise ValueError("multiview requires distinct view labels")
    by_id={v["id"]:v for v in records}; fits=[]; matches=m.get("correspondences",[]); match_ids=set()
    if not isinstance(matches,list) or len(matches)>128:raise ValueError("invalid correspondence list")
    for c in matches:
        cid=c.get("id"); members=c.get("view_ids")
        if not isinstance(cid,str) or not cid or cid in match_ids or c.get("confirmed") is not True or not str(c.get("basis", "")).strip() or not isinstance(members,list) or len(members)<2 or len(set(members))!=len(members) or not all(x in by_id for x in members):
            raise ValueError("explicit confirmed unique correspondences required")
        match_ids.add(cid);obs=[]
        for vid in members:
            v=by_id[vid];p=next((p for p in v["landmarks"] if p["id"]==cid and p["status"]=="observed"),None)
            if p is None or v["camera"] is None:raise ValueError("correspondence requires observed landmarks and calibrated cameras")
            obs.append((v["camera"],p["xy_px"]))
        try:fits.append({"id":cid,"view_ids":members,"basis":c["basis"],"status":"estimated",**lift_correspondence(obs)})
        except ValueError as e:fits.append({"id":cid,"view_ids":members,"basis":c["basis"],"status":"rejected","reason":str(e)})
    report={"schema_version":"0.3.0","mode":mode,"sparse_landmark_estimates":fits,"scope":"reviewed 2D evidence; no automatic 3D reconstruction","view_count":len(records),"views":records,"unobserved":unknown,"calibrated_view_count":sum(x["camera"] is not None for x in records),"hidden_geometry":"UNKNOWN_OR_INFERRED_NOT_CERTIFIED","g1_status":"PARTIAL","full_hairstyle_match":"NOT_TESTED","automatic_segmentation":"NOT_IMPLEMENTED","automatic_depth":"NOT_IMPLEMENTED"}
    save_json(out/"reference-analysis.json",report); return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("manifest");p.add_argument("output");a=p.parse_args();print(json.dumps(analyze(a.manifest,a.output),indent=2,ensure_ascii=False))
