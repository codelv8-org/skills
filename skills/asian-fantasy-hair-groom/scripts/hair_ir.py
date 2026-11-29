"""Versioned head-local HairIR and loss-aware adapter for the v0.2 card compiler.
Stdlib only. Structural validity does not establish native groom/visual fidelity.
"""
import argparse
import copy
import hashlib
import json
import math
import re
from pathlib import Path

VERSION = "0.3.0"
FRAME = {"units":"m","handedness":"right","space":"head_local_rest","axes":{"x":"lateral","y":"posterior","z":"up"}}
CARD_KEYS = {"widths_m", "width_axis", "uv_rect", "cross_segments", "bow", "atlas_family"}
LEGACY_CORE = {"id", "region", "points", "clump_parent"}
HASH = re.compile(r"[a-f0-9]{64}\Z")


def load(path):
    def reject(x): raise ValueError("nonfinite JSON: "+x)
    return json.loads(Path(path).read_text(encoding="utf-8"), parse_constant=reject)


def dump(path,value):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")


def digest(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def check(ok,msg):
    if not ok: raise ValueError(msg)

def text(v): return isinstance(v,str) and bool(v.strip())
def num(v): return type(v) in (int,float) and math.isfinite(v)
def vec(v,n=3): return isinstance(v,list) and len(v)==n and all(num(x) for x in v)
def norm(v): return math.sqrt(sum(x*x for x in v))
def distance(a,b): return norm([x-y for x,y in zip(a,b)])
def bounded(x,a,b): return num(x) and a<=x<=b


def unique(items, name):
    check(isinstance(items,list),name+" must be list")
    result={}
    for x in items:
        check(isinstance(x,dict) and text(x.get("id")),name+" ID required")
        check(x["id"] not in result,"duplicate "+name+" ID: "+x["id"])
        result[x["id"]]=x
    return result


def validate_reference(ref):
    if ref is None: return set()
    check(isinstance(ref,dict) and HASH.fullmatch(str(ref.get("sha256",""))) and text(ref.get("file")),"invalid reference evidence descriptor")
    check(Path(ref["file"]).name==ref["file"],"analysis file descriptor must be basename")
    r=ref.get("report");check(isinstance(r,dict) and r.get("schema_version")==VERSION,"reference report version")
    views=unique(r.get("views"),"view");mode=r.get("mode")
    check(mode in ("single","multiview") and ((mode=="single" and len(views)==1) or (mode=="multiview" and 2<=len(views)<=16)),"reference mode/view count mismatch")
    check(r.get("view_count")==len(views),"reference count mismatch")
    check(isinstance(r.get("unobserved"),list) and r["unobserved"] and all(text(x) for x in r["unobserved"]),"unobserved evidence required")
    check(r.get("g1_status")=="PARTIAL" and r.get("full_hairstyle_match")=="NOT_TESTED","2D analysis must not certify 3D likeness")
    for v in views.values():
        check(HASH.fullmatch(str(v.get("source_sha256",""))) and HASH.fullmatch(str(v.get("mask_sha256",""))),"invalid evidence hash")
        check(v.get("mask_method") in ("human_reviewed","vision_polygon_reviewed","synthetic_ground_truth","model_reviewed"),"mask provenance missing")
        o=v.get("orientation");check(isinstance(o,dict) and o.get("kind")=="axial_mod_pi" and o.get("signed_root_to_tip")=="NOT_INFERRED","invalid direction claim")
        check(bounded(o.get("valid_fraction_of_mask"),0,1),"invalid orientation coverage")
    return set(views)


def validate_ir(ir):
    check(isinstance(ir,dict) and ir.get("schema_version")==VERSION,"unsupported HairIR version")
    check(set(ir)=={"schema_version","coordinate_system","scope","seed","scalp","regions","anchors","guides","reference","legacy_card_metadata","material_intent","physics_intent","native_backend_status"},"unexpected or missing HairIR root field")
    check(ir.get("coordinate_system")==FRAME,"canonical meter head-local frame required")
    check(type(ir.get("seed"))==int and 0<=ir["seed"]<2**32,"invalid deterministic seed")
    check(ir.get("scope") in ("diagnostic","authored_candidate","production_candidate"),"invalid scope")
    view_ids=validate_reference(ir.get("reference"))
    regions=unique(ir.get("regions"),"region"); anchors=unique(ir.get("anchors"),"anchor"); guides=unique(ir.get("guides"),"guide")
    scalp=ir.get("scalp")
    if scalp is not None:
        check(isinstance(scalp,dict) and HASH.fullmatch(str(scalp.get("sha256",""))) and type(scalp.get("triangle_count"))==int and scalp["triangle_count"]>0 and scalp.get("format")=="triangulated_head_local_json" and text(scalp.get("source")),"invalid scalp descriptor")
    for r in regions.values():
        check(r.get("status") in ("observed","inferred","authored","unverified") and text(r.get("basis")),"region provenance missing")
        if "density" in r: check(bounded(r["density"],0,1),"invalid region density")
        if "flow_tangent" in r: check(vec(r["flow_tangent"]) and abs(norm(r["flow_tangent"])-1)<1e-5,"region flow tangent must be unit length")
        if "mask_refs" in r: check(isinstance(r["mask_refs"],list) and all(text(x) for x in r["mask_refs"]),"invalid region masks")
    for a in anchors.values():
        check(a.get("kind")=="tie" and vec(a.get("position_m")) and text(a.get("basis")),"invalid tie anchor")
    for g in guides.values():
        check(set(g)<={"id","region","points_m","root_binding","evidence","card_profile","legacy_extensions","clump_parent"},"unexpected guide field")
        check(g.get("region") in regions,"guide region missing: "+g["id"])
        p=g.get("points_m");check(isinstance(p,list) and len(p)>=2 and all(vec(q) for q in p),"invalid guide points")
        check(all(distance(a,b)>1e-9 for a,b in zip(p,p[1:])),"duplicate guide points")
        parent=g.get("clump_parent");check(parent is None or parent in guides,"missing clump parent")
        ev=g.get("evidence");check(isinstance(ev,dict) and ev.get("status") in ("authored","inferred","observed_projection","imported_unverified") and text(ev.get("basis")),"guide provenance missing")
        evv=ev.get("view_ids");check(isinstance(evv,list) and len(evv)==len(set(evv)) and all(x in view_ids for x in evv),"guide references unknown view")
        if ev["status"]=="observed_projection":check(bool(evv),"observed projection requires a view")
        b=g.get("root_binding");check(isinstance(b,dict) and text(b.get("basis")),"root binding provenance missing")
        kind=b.get("kind")
        if kind=="unverified":
            check(set(b)=={"kind","basis"},"unverified binding must not carry attachment claims")
        elif kind=="scalp_barycentric":
            idx=b.get("triangle"); uv=b.get("barycentric")
            check(scalp is not None and type(idx)==int and 0<=idx<scalp["triangle_count"] and vec(uv) and all(0<=x<=1 for x in uv) and abs(sum(uv)-1)<1e-6,"invalid scalp barycentric binding")
            check(set(b)=={"kind","basis","triangle","barycentric"},"unsupported scalp binding fields")
        elif kind=="tie":
            anchor=anchors.get(b.get("anchor_id"));check(anchor is not None and parent in guides and parent!=g["id"],"tail requires tie anchor and upstream guide")
            check(distance(p[0],anchor["position_m"])<=0.0005,"tail root is not at tie anchor")
            check(distance(guides[parent]["points_m"][-1],anchor["position_m"])<=0.0005,"upstream guide does not end at tie anchor")
            check(set(b)=={"kind","basis","anchor_id"},"unsupported tie binding fields")
        else: raise ValueError("unknown root binding")
        c=g.get("card_profile");check(isinstance(c,dict) and set(c)<=CARD_KEYS,"unknown card profile fields")
        if "atlas_family" in c:check(text(c["atlas_family"]),"invalid atlas family")
        if c:
            check(isinstance(c.get("widths_m"),list) and len(c["widths_m"])==len(p) and all(num(w) and w>0 for w in c["widths_m"]),"invalid card widths")
            uv=c.get("uv_rect");check(vec(uv,4) and 0<=uv[0]<uv[2]<=1 and 0<=uv[1]<uv[3]<=1,"invalid card UV")
            if "width_axis" in c: check(vec(c["width_axis"]) and norm(c["width_axis"])>1e-9,"invalid width axis")
            if "cross_segments" in c: check(type(c["cross_segments"])==int and 1<=c["cross_segments"]<=8,"invalid cross segments")
            if "bow" in c: check(bounded(c["bow"],-1,1),"invalid card bow")
        ext=g.get("legacy_extensions");check(isinstance(ext,dict) and not (set(ext)&(CARD_KEYS|LEGACY_CORE)),"legacy guide extension collides with canonical fields")
    # DFS without recursion to avoid long chains; no dangling/cyclic clump hierarchy.
    done=set()
    for gid in guides:
        seen=set(); cur=gid
        while cur is not None and cur not in done:
            check(cur not in seen,"clump hierarchy cycle");seen.add(cur);cur=guides[cur].get("clump_parent")
        done.update(seen)
    meta=ir.get("legacy_card_metadata");check(isinstance(meta,dict) and meta.get("units")=="m" and "guides" not in meta,"invalid legacy metadata")
    if "seed" in meta: check(meta["seed"]==ir["seed"],"seed mismatch")
    if "coordinate_system" in meta:check(meta["coordinate_system"]==FRAME,"legacy metadata frame mismatch")
    if "triangle_budget" in meta: check(type(meta["triangle_budget"])==int and meta["triangle_budget"]>0,"invalid triangle budget")
    for field in ("material_intent","physics_intent"):
        v=ir.get(field);check(isinstance(v,dict) and v.get("status") in ("not_specified","authored_intent"),"intent must not claim evaluated physics/material")
    check(ir.get("native_backend_status")=="NOT_TESTED","canonical structure is not native-backend certification")
    # Reject NaN/Infinity in preserved extension values as well.
    json.dumps(ir,allow_nan=False)
    return {"status":"PASS","scope":"structural HairIR validation only","guide_count":len(guides),"region_count":len(regions),"view_count":len(view_ids),"unverified_roots":sum(g["root_binding"]["kind"]=="unverified" for g in guides.values()),"native_groom":"NOT_TESTED","reference_fidelity":"NOT_TESTED"}


def from_legacy(data, analysis_path=None, *, confirm_frame=False):
    check(isinstance(data,dict) and data.get("units")=="m" and isinstance(data.get("guides"),list),"legacy input must have meter units and guides")
    check(not data["guides"] or confirm_frame is True or data.get("coordinate_system")==FRAME,"confirm head-local rest frame (+X lateral,+Y posterior,+Z up, meters) before legacy migration")
    meta={k:copy.deepcopy(v) for k,v in data.items() if k!="guides"}; regions={}; guides=[]
    for src in data["guides"]:
        check(isinstance(src,dict) and text(src.get("region")),"legacy guide region required")
        r=src["region"]; regions.setdefault(r,{"id":r,"status":"unverified","basis":"region label carried from legacy guide data"})
        g={"id":src["id"],"region":r,"points_m":copy.deepcopy(src["points"]),"root_binding":{"kind":"unverified","basis":"legacy guide input does not prove native scalp attachment"},"evidence":{"status":"imported_unverified","basis":"legacy card guide; no 2D correspondence asserted","view_ids":[]},"card_profile":{k:copy.deepcopy(v) for k,v in src.items() if k in CARD_KEYS},"legacy_extensions":{k:copy.deepcopy(v) for k,v in src.items() if k not in CARD_KEYS|LEGACY_CORE}}
        if "clump_parent" in src:g["clump_parent"]=src["clump_parent"]
        guides.append(g)
    ref=None
    if analysis_path is not None:
        p=Path(analysis_path);ref={"file":p.name,"sha256":digest(p),"report":load(p)}
    ir={"schema_version":VERSION,"coordinate_system":copy.deepcopy(FRAME),"scope":"diagnostic","seed":meta.get("seed",0),"scalp":None,"regions":list(regions.values()),"anchors":[],"guides":guides,"reference":ref,"legacy_card_metadata":meta,"material_intent":{"status":"not_specified"},"physics_intent":{"status":"not_specified"},"native_backend_status":"NOT_TESTED"}
    validate_ir(ir);return ir


def to_cards(ir):
    validate_ir(ir);check(bool(ir["guides"]),"no authored 3D guides; cannot compile cards from a 2D analysis alone")
    data=copy.deepcopy(ir["legacy_card_metadata"]);data["guides"]=[]
    for g in ir["guides"]:
        check(bool(g["card_profile"]),"guide has no card profile")
        card={"id":g["id"],"region":g["region"],"points":copy.deepcopy(g["points_m"]),**copy.deepcopy(g["card_profile"]),**copy.deepcopy(g["legacy_extensions"])}
        if "clump_parent" in g:card["clump_parent"]=g["clump_parent"]
        data["guides"].append(card)
    return data


def handoff_report(ir):
    return {"status":"PARTIAL","scope":"legacy guide-to-card input only","guide_count":len(ir["guides"]),"carried":["guide ID","region label","root-to-tip point array","card width/UV/profile","legacy extension fields","clump_parent label if supplied"],"not_executed_or_not_represented":["scalp bindings and root verification","reference images/masks/direction/depth","region flow fields and masks","tie constraints","material intent and texture baking","physics intent and simulation","native Blender/GroomLab graph round-trip"],"preserve_hairir_master":True}


def verify_bindings(ir, scalp_path, tolerance_m=0.0005):
    """Independent measured rest-pose triangle binding check; no collision claim."""
    validate_ir(ir);check(ir["scalp"] is not None and digest(scalp_path)==ir["scalp"]["sha256"],"scalp hash mismatch")
    check(num(tolerance_m) and 0<tolerance_m<=0.005,"invalid root tolerance")
    m=load(scalp_path);verts=m.get("vertices_m");faces=m.get("triangles")
    check(m.get("coordinate_system")==FRAME and isinstance(verts,list) and all(vec(v) for v in verts) and isinstance(faces,list) and len(faces)==ir["scalp"]["triangle_count"],"scalp mesh shape mismatch")
    for t in faces:check(isinstance(t,list) and len(t)==3 and len(set(t))==3 and all(type(i)==int and 0<=i<len(verts) for i in t),"invalid scalp triangle")
    distances=[]; unverified=[]
    for g in ir["guides"]:
        b=g["root_binding"]
        if b["kind"]=="unverified":unverified.append(g["id"]);continue
        if b["kind"]=="tie":continue  # validated against its anchor, not scalp
        tri=[verts[i] for i in faces[b["triangle"]]]
        # Reject zero-area triangles before deriving attachment points.
        a=[tri[1][i]-tri[0][i] for i in range(3)];c=[tri[2][i]-tri[0][i] for i in range(3)]
        check(norm([a[1]*c[2]-a[2]*c[1],a[2]*c[0]-a[0]*c[2],a[0]*c[1]-a[1]*c[0]])>1e-12,"degenerate scalp triangle")
        p=[sum(b["barycentric"][j]*tri[j][i] for j in range(3)) for i in range(3)]
        distances.append({"guide_id":g["id"],"distance_m":distance(p,g["points_m"][0])})
    fail=any(x["distance_m"]>tolerance_m for x in distances)
    return {"status":"FAIL" if fail else "PARTIAL" if unverified or not distances else "PASS","scope":"rest-pose scalp barycentric root distances only","tolerance_m":tolerance_m,"distances":distances,"unverified_guides":unverified,"collision":"NOT_TESTED","deformation":"NOT_TESTED"}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="cmd",required=True)
    a=sub.add_parser("from-legacy");a.add_argument("input");a.add_argument("output");a.add_argument("--analysis");a.add_argument("--confirm-head-local-frame",action="store_true")
    a=sub.add_parser("from-analysis");a.add_argument("analysis");a.add_argument("output")
    a=sub.add_parser("validate");a.add_argument("input")
    a=sub.add_parser("to-cards");a.add_argument("input");a.add_argument("output");a.add_argument("--report",required=True)
    a=sub.add_parser("verify-bindings");a.add_argument("input");a.add_argument("scalp");a.add_argument("--output",required=True)
    a=p.parse_args()
    if a.cmd=="from-legacy":
        check(Path(a.output).resolve()!=Path(a.input).resolve(),"do not overwrite source guides");ir=from_legacy(load(a.input),a.analysis,confirm_frame=a.confirm_head_local_frame);dump(a.output,ir);print(json.dumps(validate_ir(ir)))
    elif a.cmd=="from-analysis":
        check(Path(a.output).resolve()!=Path(a.analysis).resolve(),"do not overwrite reference evidence");ir=from_legacy({"units":"m","guides":[]},a.analysis);dump(a.output,ir);print(json.dumps(validate_ir(ir)))
    elif a.cmd=="validate":print(json.dumps(validate_ir(load(a.input))))
    elif a.cmd=="to-cards":
        ir=load(a.input);check(Path(a.output).resolve()!=Path(a.input).resolve() and Path(a.report).resolve()!=Path(a.input).resolve() and Path(a.report).resolve()!=Path(a.output).resolve(),"outputs must not overwrite HairIR or each other");dump(a.output,to_cards(ir));dump(a.report,handoff_report(ir))
    else:
        check(Path(a.output).resolve() not in (Path(a.input).resolve(),Path(a.scalp).resolve()),"do not overwrite source files");r=verify_bindings(load(a.input),a.scalp);dump(a.output,r);print(json.dumps(r));raise SystemExit(1 if r["status"]=="FAIL" else 0)
