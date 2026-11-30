"""Pinned CC0 MakeHuman hm08 anatomical template route; isolated head experiment.
No download in the compiler; no upstream application code, trained weights or
paid service. Not reconstruction of a person from photographs, nor approval of
Donghua visual fidelity. Keep body/scalp/rig/groom masters separate.
"""
import argparse
import hashlib
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from face_roi import metrics, signed_volume, CAMERA, VIEWS
from hair_ready import AXES
from native_mesh import compile_ir
from render_clay import read_native, render, png

UPSTREAM='a8bc2d54ff0ac92e78ff71431b1023eda42bf482'
BLOB='d26635e9326e3cca30778fd7b9c00062b03cce09'
SOURCE_SHA='8e761e6624b8f54536409135d1636da63b32486a90d4897f84e121d144f6fb4c'
SOURCE_URL='https://raw.githubusercontent.com/makehumancommunity/makehuman/'+UPSTREAM+'/makehuman/data/3dobjs/base.obj'
LICENSE_URL='https://github.com/makehumancommunity/makehuman/blob/'+UPSTREAM+'/LICENSE.ASSETS.md'
LICENSE_SHA='f6089cba01cb570a24712b41ab8a586ccd3cc5ef53dc266ca50b95c288956d2c'
CUT=5.91
SCALE=.11
OFFSET=np.array([0,1.833-8.4913*SCALE,-.059])
SAMPLE_COUNT=12000
MAX_MOVE=.008
MAX_P95_MM=5.
MAX_REDUCTION_P95_MM=.8


def require(ok,msg):
    if not ok: raise ValueError(msg)


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path,value):path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')


def read_reference(path,license_path):
    require(path.is_file() and path.stat().st_size<4*1024*1024,'reference byte budget')
    raw=path.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==SOURCE_SHA and hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()==BLOB,'unapproved reference bytes')
    require(license_path.is_file() and license_path.stat().st_size<65536,'license required')
    require(sha(license_path)==LICENSE_SHA,'license bytes changed')
    lic=license_path.read_text(encoding='utf8');require('Creative Commons CC0 1.0 Universal' in lic and b'explicitly released as CC0' in raw,'CC0 provenance missing')
    v=[];groups=defaultdict(list);g=None
    for line in raw.decode('utf8').splitlines():
        a=line.split()
        if not a:continue
        if a[0]=='v':
            require(len(a)==4,'invalid OBJ vertex');v.append([float(x) for x in a[1:]])
        elif a[0]=='g':g=' '.join(a[1:])
        elif a[0]=='f' and g in ('body','helper-l-eye','helper-r-eye'):
            f=[int(x.split('/')[0])-1 for x in a[1:]]
            require(len(f)==4 and len(set(f))==4 and all(0<=x<len(v) for x in f),'invalid reference face');groups[g].append(f)
    v=np.array(v,float);require(v.shape==(19158,3) and np.isfinite(v).all(),'reference topology changed')
    require(len(groups['body'])==13378 and all(len(groups[k])==70 for k in ('helper-l-eye','helper-r-eye')),'reference groups changed')
    require(set(i for f in groups['body'] for i in f)==set(range(13380)),'helper contamination')
    return v,groups


def boundary(faces):
    uses=defaultdict(list)
    for face in faces:
        require(len(face)>=3 and len(set(face))==len(face),'invalid polygon')
        for a,b in zip(face,face[1:]+face[:1]):uses[tuple(sorted((a,b)))].append((a,b))
    require(all(len(v)<=2 for v in uses.values()),'nonmanifold polygon edges')
    require(all(len(v)==1 or v[0]==v[1][::-1] for v in uses.values()),'inconsistent polygon winding')
    return [v[0] for v in uses.values() if len(v)==1]


def cap_boundary(v,faces):
    edges=boundary(faces);require(len(edges)>=3,'neck boundary missing')
    # Reverse the directed boundary so every cap edge opposes the skin edge.
    nxt={b:a for a,b in edges};require(len(nxt)==len(edges) and set(nxt)==set(nxt.values()),'ambiguous cap')
    loop=[min(nxt)]
    while nxt[loop[-1]]!=loop[0]:
        require(nxt[loop[-1]] not in loop,'invalid cap cycle');loop.append(nxt[loop[-1]])
    require(len(loop)==len(edges),'multiple boundary loops; refuse cap')
    require(np.ptp(v[loop,1])<1e-9,'nonplanar cut')
    result=faces+[loop];require(not boundary(result),'cap closure failed')
    return result,loop


def crop_head(v,faces,cut=CUT):
    # Clip only visible body polygons; preserve source vertex/edge provenance.
    out=[];origin=[];ids={};polys=[];face_ids=[]
    def add(key,p,src):
        if key not in ids:ids[key]=len(out);out.append(p);origin.append(src)
        return ids[key]
    def vertex(i):return add(('v',i),v[i],{'vertex':i})
    def crossing(a,b):
        lo,hi=sorted((a,b));den=v[hi,1]-v[lo,1];require(abs(den)>1e-12,'invalid cut edge')
        t=float((cut-v[lo,1])/den);require(0<t<1,'cut passes exactly through source vertex')
        p=v[lo]+t*(v[hi]-v[lo]);p[1]=cut
        return add(('e',lo,hi),p,{'edge':[lo,hi],'t':t})
    require(not np.any(v[:,1]==cut),'cut coincides with source vertex')
    for index,face in enumerate(faces):
        if max(v[i,1] for i in face)<cut:continue
        f=[]
        for a,b in zip(face,face[1:]+face[:1]):
            ia,ib=v[a,1]>cut,v[b,1]>cut
            if ia:f.append(vertex(a))
            if ia!=ib:f.append(crossing(a,b))
        require(len(f)>=3 and len(set(f))==len(f),'clipped face invalid');polys.append(f);face_ids.append(index)
    require(0<len(polys)<6000,'head crop budget')
    p=np.asarray(out);polys,loop=cap_boundary(p,polys);face_ids.append(None)
    return p,polys,{'vertices':origin,'source_body_faces':face_ids,'neck_cap':loop}


def extract_group(v,faces):
    ids=sorted({i for f in faces for i in f});m={k:i for i,k in enumerate(ids)}
    return v[ids],[[m[i] for i in f] for f in faces],ids


def subdivide(v,faces):
    """One closed-manifold Catmull-Clark step; deterministic quad output."""
    require(not boundary(faces),'subdivision requires closed manifold')
    require(sum(map(len,faces))<=300000,'subdivision budget')
    centers=np.array([v[f].mean(0) for f in faces]);ef=defaultdict(list);vf=defaultdict(list)
    for j,f in enumerate(faces):
        for a,b in zip(f,f[1:]+f[:1]):ef[tuple(sorted((a,b)))].append(j);vf[a].append(j)
    ve=defaultdict(list);edge_keys=sorted(ef);eids={k:len(v)+i for i,k in enumerate(edge_keys)};ep=[]
    for a,b in edge_keys:
        pair=ef[a,b];require(len(pair)==2,'edge valence');ep.append((v[a]+v[b]+centers[pair[0]]+centers[pair[1]])/4);ve[a].append(b);ve[b].append(a)
    new=[]
    for i,p in enumerate(v):
        n=len(ve[i]);require(n==len(vf[i]) and n>=3,'vertex valence')
        F=centers[vf[i]].mean(0);R=(v[ve[i]].mean(0)+p)/2;new.append((F+2*R+(n-3)*p)/n)
    off=len(v)+len(ep);q=[]
    for j,f in enumerate(faces):
        for k,a in enumerate(f):
            b=f[(k+1)%len(f)];c=f[k-1];q.append([a,eids[tuple(sorted((a,b)))],off+j,eids[tuple(sorted((c,a)))]] )
    return np.concatenate((np.asarray(new),np.asarray(ep),centers)),q


def triangles(v,quads):
    require(all(len(f)==4 for f in quads),'quad surface required')
    f=np.asarray(quads,np.int64);a=v[f];d02=np.sum((a[:,0]-a[:,2])**2,axis=1);d13=np.sum((a[:,1]-a[:,3])**2,axis=1)
    t=np.empty((len(f)*2,3),np.int64);m=d02<=d13
    t[0::2]=np.where(m[:,None],f[:,[0,1,2]],f[:,[0,1,3]]);t[1::2]=np.where(m[:,None],f[:,[0,2,3]],f[:,[1,2,3]])
    if signed_volume(v,t)<0:t=t[:,[0,2,1]]
    return t


def aligned(v):return v*SCALE+OFFSET


def smooth(x):
    q=np.clip(x,0,1);return q*q*(3-2*q)


def warp(v,amplitude=1):
    # Original art-direction adjustment, not an observed target. Protect neck,
    # ears, posterior cranium and the exact eye neighbourhood. Units meters.
    x,y,z=v.T;dx=np.abs(x);d=np.zeros_like(v)
    support=smooth((y-1.598)/.025)*smooth((1.778-y)/.024)*smooth((z-.026)/.028)*smooth((.09-dx)/.018)
    # Lower face/jaw taper and subtle chin elongation. Avoid moving lips.
    jaw=np.exp(-((y-1.627)/.035)**2-((dx-.055)/.033)**2)
    d[:,0]-=.075*x*jaw
    chin=np.exp(-((y-1.615)/.024)**2-(x/.034)**2-((z-.078)/.04)**2)
    d[:,1]-=.0035*chin
    # A slightly softened nose tip and a small cheek-plane adjustment.
    nose=np.exp(-((y-1.667)/.018)**2-(x/.018)**2-((z-.112)/.025)**2)
    d[:,2]-=.0025*nose
    cheek=np.exp(-((y-1.668)/.026)**2-((dx-.052)/.025)**2-((z-.08)/.036)**2)
    d[:,2]+=.0025*cheek;d[:,1]+=.0015*cheek
    # Preserve eyelid / eye geometry in a sphere around each original eye.
    for side in (-1,1):
        eye=aligned(np.array([side*.30775,7.28415,1.24535]));r=np.linalg.norm(v-eye,axis=1);support*=smooth((r-.024)/.015)
    return (v+amplitude*d*support[:,None]).astype(np.float32),support


def distortion(base,new,t,support):
    a=base[t].astype(float);b=new[t].astype(float);n=np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0]);m=np.cross(b[:,1]-b[:,0],b[:,2]-b[:,0]);n0=np.linalg.norm(n,axis=1);n1=np.linalg.norm(m,axis=1);rat=n1/n0;dots=(n*m).sum(1)/np.maximum(n0*n1,1e-30);move=np.linalg.norm(new-base,axis=1);locked=support==0
    q={'max_move_mm':float(move.max()*1000),'p95_move_mm':float(np.percentile(move,95)*1000),'protected_vertices':int(locked.sum()),'protected_exact':bool(np.array_equal(base[locked],new[locked])),'area_ratio_min':float(rat.min()),'area_ratio_max':float(rat.max()),'normal_dot_min':float(dots.min())}
    q['pass']=bool(move.max()<=MAX_MOVE and q['protected_exact'] and rat.min()>=.5 and rat.max()<=2 and dots.min()>=.5)
    return q


def part(name,v,t,material):
    # Planar diagnostic UV only; do not approve artist or texture UV.
    uv=np.clip(np.column_stack([.5+v[:,0]/.25,(v[:,1]-1.49)/.38]),0,1)
    return {'id':name,'kind':'mesh','material':material,'positions':v.tolist(),'faces':t.tolist(),'uv':uv.tolist()}


def write_cage(path,v,faces):
    with path.open('w') as f:
        f.write('# CC0 MakeHuman hm08 derivative; metres Y up Z forward; cap is diagnostic\n')
        for p in v:f.write('v '+' '.join(f'{x:.9g}' for x in p)+'\n')
        for face in faces:f.write('f '+' '.join(str(i+1) for i in face)+'\n')


def export(d,skin,eyes):
    d.mkdir(parents=True);parts=[('skin',*skin,'clay')]+[(name,*geo,'eye') for name,geo in eyes];ir={'version':1,'axes':AXES,'purpose':'CC0 anatomical template diagnostic; no production approval','materials':[{'id':'clay','base_color':[.62,.64,.68,1],'roughness':.8},{'id':'eye','base_color':[.78,.79,.8,1],'roughness':.3}],'joints':[],'parts':[part(n,v,t,m) for n,v,t,m in parts]}
    src=d/'head.meshir.json';src.write_text(json.dumps(ir,separators=(',',':'),allow_nan=False)+'\n');raw,_=compile_ir(ir,d);glb=d/'head.glb';glb.write_bytes(raw);exact=read_native(glb);checks=[]
    require(len(exact)==len(parts),'roundtrip part count')
    for (_,v,t,_),(p,f) in zip(parts,exact):
        require(np.array_equal(v,np.array(p,np.float32)) and np.array_equal(t,np.array(f,np.int64)),'exact GLB changed geometry')
        q=metrics(np.array(p,np.float32),np.array(f,np.int64));require(q['status']=='PASS',f'exact topology failed: {q}');checks.append(q)
    return {'glb_sha256':sha(glb),'source_sha256':sha(src),'topology':checks,'triangles':sum(q['triangles'] for q in checks),'vertices':sum(q['vertices'] for q in checks)},exact


def sample(v,t,n=SAMPLE_COUNT,seed=7423):
    # Deterministic area-weighted sampling of the shared anterior facial ROI.
    p=v[t].astype(float);centers=p.mean(1);mask=(centers[:,1]>=1.61)&(centers[:,1]<=1.77)&(centers[:,2]>=.038)&(np.abs(centers[:,0])<=.08)
    p=p[mask];area=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)/2;require(len(p)>0 and area.sum()>0,'empty facial ROI')
    rng=np.random.default_rng(seed);chosen=p[rng.choice(len(p),size=n,p=area/area.sum())];a=rng.random(n);b=rng.random(n);flip=a+b>1;a[flip]=1-a[flip];b[flip]=1-b[flip]
    return chosen[:,0]+a[:,None]*(chosen[:,1]-chosen[:,0])+b[:,None]*(chosen[:,2]-chosen[:,0])


def locator(v,t):
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
    pts=vtk.vtkPoints();pts.SetData(numpy_to_vtk(np.asarray(v,np.float64),deep=True));cells=vtk.vtkCellArray();cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0,3*(len(t)+1),3,dtype=np.int64),deep=True),numpy_to_vtkIdTypeArray(np.asarray(t,np.int64).reshape(-1),deep=True));poly=vtk.vtkPolyData();poly.SetPoints(pts);poly.SetPolys(cells);loc=vtk.vtkStaticCellLocator();loc.SetDataSet(poly);loc.BuildLocator();return loc


def distances(points,loc):
    import vtk
    closest=[0.,0.,0.];cell=vtk.reference(0);sub=vtk.reference(0);d2=vtk.reference(0.);values=[]
    for p in points:loc.FindClosestPoint(p,closest,cell,sub,d2);values.append(float(d2))
    return 1000*np.sqrt(np.maximum(0,np.asarray(values)))


def compare(a,b):
    v,t=a;w,u=b;da=distances(sample(v,t),locator(w,u));db=distances(sample(w,u),locator(v,t));d=np.concatenate([da,db]);return {'samples':len(d),'forward_rms_mm':float(np.sqrt(np.mean(da**2))),'reverse_rms_mm':float(np.sqrt(np.mean(db**2))),'rms_mm':float(np.sqrt(np.mean(d*d))),'p95_mm':float(np.percentile(d,95)),'max_mm':float(d.max()),'method':'12,000 deterministic area-weighted samples in each direction; nearest exact triangle via VTK static locator; anterior ROI; not Hausdorff or independent likeness'}


def render_views(d,parts):
    d.mkdir(parents=True,exist_ok=True)
    for name,cam in VIEWS.items():
        rgb,_=render(parts,cam,CAMERA['center_m'],CAMERA['pixels_per_meter'],CAMERA['resolution'],palette=[(1,1,1)] + [(.99,1.,1.03)]*(len(parts)-1));png(d/(name+'.png'),CAMERA['resolution'],CAMERA['resolution'],rgb)


def sheet(out,names,smooth=False):
    from PIL import Image,ImageDraw
    s=CAMERA['resolution'];im=Image.new('RGB',(4*s,56+len(names)*(s+31)),(26,32,43));draw=ImageDraw.Draw(im);draw.text((10,8),'Actual geometry | Previous synthetic ROI vs CC0 reference and template-derived candidate',fill='white');draw.text((10,30),('Exact GLB vertex normals | ' if smooth else 'Flat triangle normals | ')+'Locked cameras, template experiment; not likeness or production approval',fill='white')
    for j,(name,label) in enumerate(names):
        for i,view in enumerate(VIEWS):
            y=56+j*(s+31);im.paste(Image.open(out/name/(view+('-smooth.png' if smooth else '.png'))),(i*s,y));draw.text((i*s+8,y+s+8),label+' / '+view,fill='white')
    im.save(out/('comparison-smooth.jpg' if smooth else 'comparison.jpg'),quality=92)


def check_baseline(baseline,report):
    require(report.is_file() and report.stat().st_size<256*1024,'previous landmark report required')
    r=json.loads(report.read_text());require(r.get('status')=='DIAGNOSTIC_PASS' and r.get('evidence_class')=='SYNTHETIC_DESIGN' and r.get('selected') and r.get('production_visual')=='REVIEW_REQUIRED','wrong prior diagnostic scope')
    q=[x for x in r['trials'] if x['name']==r['selected']];require(len(q)==1 and q[0]['eligible'] and q[0].get('glb_sha256')==sha(baseline),'previous selected GLB hash mismatch')
    return r['selected']


def smooth_views(path,out):
    from PIL import Image
    from render_masked import parts_from_glb
    from fast_masked import raster_fast
    parts=parts_from_glb(path);require(len(parts)==3 and all(not p['hair'] and p['rgba'] is None for p in parts),'static head parts required')
    for i,p in enumerate(parts):
        require(np.isfinite(p['n']).all() and np.max(np.abs(np.linalg.norm(p['n'],axis=1)-1))<1e-5,'invalid exported normals');p['label']=i+1
    for name,cam in VIEWS.items():
        rgb,labels=raster_fast(parts,cam,CAMERA['center_m'],CAMERA['pixels_per_meter'],CAMERA['resolution']);Image.fromarray(rgb).save(out/(name+'-smooth.png'))
    return parts


def run(obj,license_path,baseline,baseline_report,out):
    start=time.perf_counter();require(not out.exists(),'new output required');require(baseline.is_file(),'prior GLB required');before=sha(baseline);prior_selection=check_baseline(baseline,baseline_report);prior_report_sha=sha(baseline_report);prior=read_native(baseline);require(len(prior)==3,'expected previous landmark head/eyes');v,g=read_reference(obj,license_path);cage,faces,prov=crop_head(v,g['body']);out.mkdir(parents=True);write_cage(out/'reference-control-cage.obj',aligned(cage),faces);dump(out/'source-vertex-map.json',prov)
    eyes=[]
    for name in ('helper-l-eye','helper-r-eye'):
        e,f,_=extract_group(v,g[name]);e,f=subdivide(e,f);e,f=subdivide(e,f);e=aligned(e).astype(np.float32);eyes.append((name,(e,triangles(e,f))))
    c1,f1=subdivide(cage,faces);c2,f2=subdivide(c1,f1);r1=aligned(c1).astype(np.float32);r2=aligned(c2).astype(np.float32);t1=triangles(r1,f1);t2=triangles(r2,f2)
    reference=(r2,t2);refq,refparts=export(out/'reference',reference,eyes);render_views(out/'reference',refparts)
    prev=(np.array(prior[0][0],np.float32),np.array(prior[0][1],np.int64));prior_distance=compare(prev,reference);render_views(out/'previous',prior)
    results={};eligible=[];surfaces={}
    for name,ref,t,amp in [('adverse',r1,t1,8.),('stylized_l1',r1,t1,1.),('stylized_l2',r2,t2,1.)]:
        new,mask=warp(ref.astype(float),amp);q=distortion(ref,new,t,mask);top=metrics(new,t);dist=compare((new,t),reference);valid=q['pass'] and top['status']=='PASS' and dist['p95_mm']<=MAX_P95_MM
        r={'amplitude':amp,'subdivision_level':2 if name=='stylized_l2' else 1,'deformation':q,'skin_topology':top,'reference_distance':dist,'eligible':bool(valid)};results[name]=r
        if valid:
            ex,parts=export(out/name,(new,t),eyes);r.update(ex);require(all(np.array_equal(a[0],b[0]) and np.array_equal(a[1],b[1]) for a,b in zip(parts[1:],refparts[1:])),'eye geometry changed');r['eyes_exact']=True;eligible.append((r['triangles'],name,parts));surfaces[name]=(new,t)
        else:
            (out/name).mkdir();dump(out/name/'reject.json',r)
    require(not results['adverse']['eligible'],'adverse candidate unexpectedly accepted');require('stylized_l2' in surfaces,'no eligible high-resolution template trial')
    reduction=None
    if 'stylized_l1' in surfaces:
        reduction=compare(surfaces['stylized_l1'],surfaces['stylized_l2']);reduction['threshold_p95_mm']=MAX_REDUCTION_P95_MM;reduction['pass']=reduction['p95_mm']<=MAX_REDUCTION_P95_MM
    eligible=[x for x in eligible if x[1]=='stylized_l2' or (reduction and reduction['pass'])]
    selected=min(eligible,key=lambda x:x[0]);render_views(out/selected[1],selected[2]);names=[('previous','Prior landmark ROI'),('reference','CC0 aligned template'),(selected[1],'Selected diagnostic')];sheet(out,names)
    selected_v,selected_t=surfaces[selected[1]];selected_quads=f1 if selected[1]=='stylized_l1' else f2
    write_cage(out/'selected-quad-cage.obj',selected_v,selected_quads);dump(out/'selected-quad-triangle-map.json',{'scope':'two triangles per quad in exact GLB order; skin only','quad_count':len(selected_quads),'triangle_count':len(selected_t),'quad_to_triangle_rule':'quad i -> [2*i, 2*i+1]','exact_triangles':selected_t.tolist()})
    smooth_views(baseline,out/'previous');smooth_views(out/'reference/head.glb',out/'reference');parts=smooth_views(out/selected[1]/'head.glb',out/selected[1]);sheet(out,names,True)
    from reference_wireframe import render_wireframe
    for name in ('front','three_quarter'):
        render_wireframe(parts,np.asarray(selected_quads,np.int64),VIEWS[name],CAMERA,out/selected[1]/(name+'-quad-wire.png'))
    require(sha(baseline)==before and sha(baseline_report)==prior_report_sha and sha(obj)==SOURCE_SHA and sha(license_path)==LICENSE_SHA,'input changed')
    # Original reference cage and selected subdivided quad cage both retained.
    chosen=results[selected[1]]
    report={'status':'TEMPLATE_DIAGNOSTIC_PASS','production_visual':'REVIEW_REQUIRED','real_reference_photo_fidelity':'NOT_TESTED','evidence_class':'LICENSED_ANATOMICAL_TEMPLATE','source':{'repository':'makehumancommunity/makehuman','commit':UPSTREAM,'git_blob_sha1':BLOB,'sha256':SOURCE_SHA,'url':SOURCE_URL,'license':'CC0-1.0','license_url':LICENSE_URL,'license_sha256':sha(license_path)},'camera':CAMERA,'views':VIEWS,'alignment':{'scale_m_per_source_unit':SCALE,'translation_m':OFFSET.tolist(),'cut_source_y':CUT,'assumption':'authored uniform fit to previous ROI crown/scale; no calibrated real person'},'cage':{'vertices':len(cage),'polygons':len(faces),'original_body_polygons':len(faces)-1,'quad_polygons':sum(len(f)==4 for f in faces),'cap_vertices':len(prov['neck_cap']),'boundary_edges':len(boundary(faces))},'previous_glb_sha256':before,'previous_landmark_report_sha256':prior_report_sha,'previous_landmark_selection':prior_selection,'previous_triangles':sum(len(t) for _,t in prior),'previous_reference_distance':prior_distance,'reference':refq,'trials':results,'selected':selected[1],'same_style_l1_to_l2_reduction':reduction,'selected_quad_count':len(selected_quads),'selected_triangles':chosen['triangles'],'selected_reference_distance':chosen['reference_distance'],'seconds':round(time.perf_counter()-start,3),'rendering':{'flat':'existing native clay','smooth':'exact exported GLB NORMAL attributes via pinned Numba raster','quad_wire':'selected exact skin quad edges with triangle depth test, at locked camera, 2x resolution'},'input_unchanged':True,'limits':['Public CC0 authored anatomical mesh, not a scan or target likeness. Head-only derivative, not automatic photogrammetry.','Eye geometry derives from subdivided eye helpers, not production cornea/iris or eyelid clearance verification.','Cap and planar UV diagnostic; no scalp binding, full body, rig, PBR, general self-intersection, independent Agent or target-device evidence.','Nearest-surface metric is template proximity, not aesthetic acceptance. Previous and current geometry have different topology.'],'provider_entitlement':'UNVERIFIED','additional_paid_api_calls':0}
    dump(out/'report.json',report);return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('obj','license','baseline','baseline_report','out'):p.add_argument(name,type=Path)
    a=p.parse_args();print(json.dumps(run(a.obj,a.license,a.baseline,a.baseline_report,a.out),indent=2))

if __name__=='__main__':main()
