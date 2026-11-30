"""Isolated layered-eye experiment on verified ocular Fit A; preserve exact exterior.
No anatomical lens/retina, tearline, blink rig, full-socket/continuous collision,
physical optical simulation or master replacement. Requires optional CPU stack.
"""
import argparse, copy, hashlib, io, json, time
from pathlib import Path
from collections import Counter
import numpy as np
from PIL import Image, ImageDraw
from vtkmodules.vtkFiltersCore import vtkImplicitPolyDataDistance
from face_roi import metrics
from reference_head import require, sha, dump, locator, boundary, write_cage
from ocular_refine import (verify_baseline, read_cage, read_parts, eye_frame, globe,
    sculpt_lids, CONFIGS, anchor_samples, pose_rows, skin_depth,
    exposure, render, raster_part)
from native_mesh import compile_ir, GLB
from textured_assembly import parse_glb, acc, png_bytes
from reference_wireframe import depth_part
from render_masked import unit

CAP_ANGLE=.48
THICKNESS=.0004  # authored axial shell thickness, not a clinical target
SHRINK=.98
R_IRIS=.00535
R_PUPIL=.00225
DEPTH_TRIALS=(("deep_plane",.01025),("mid_plane",.0108),("balanced_plane",.0112),("close_plane",.0116),("intersecting_plane",.0128))
TARGET_INTERFACE_GAP_MM=.60
EXT={'KHR_materials_transmission':{'transmissionFactor':1.},
     'KHR_materials_ior':{'ior':1.376},
     'KHR_materials_volume':{'thicknessFactor':THICKNESS}}
NAMES=('sclera','iris','pupil','cornea')


def cycle(faces):
    edges=boundary(faces.tolist()); require(len(edges)==32,'unexpected limbus edge count')
    nxt=dict(edges); require(len(nxt)==len(edges) and set(nxt)==set(nxt.values()),'ambiguous limbus')
    start=min(nxt); order=[start]
    while nxt[order[-1]]!=start:
        require(nxt[order[-1]] not in order,'split limbus'); order.append(nxt[order[-1]])
    require(len(order)==32,'disconnected limbus');return np.asarray(order,np.int64)


def compact(v,t,uv=None):
    ids,inv=np.unique(np.asarray(t).ravel(),return_inverse=True)
    w=np.asarray(v,np.float32)[ids];u=np.full((len(w),2),.5,np.float32) if uv is None else np.asarray(uv,np.float32)[ids]
    return {'v':w,'t':inv.reshape(-1,3),'uv':u,'ids':ids}


def annulus(a,b):
    require(len(a)==len(b) and len(a)>=3,'invalid ring pair')
    return np.asarray([[a[i],a[(i+1)%len(a)],b[(i+1)%len(a)]] for i in range(len(a))]+[[a[i],b[(i+1)%len(a)],b[i]] for i in range(len(a))],np.int64)


def weld(parts):
    """Exact float32 position welding; no tolerance that hides mismatched seams."""
    v=[];t=[];n=0
    for p in parts:
        v.append(p['v']);t.append(p['t']+n);n+=len(p['v'])
    w,inv=np.unique(np.concatenate(v).astype(np.float32),axis=0,return_inverse=True)
    return w,inv[np.concatenate(t)]


def face_signature(v,t):
    # Compare oriented triangles modulo rotation, independent of vertex indexing.
    def key(row):
        r=[tuple(float(x) for x in p) for p in row];return min(tuple(r[i:]+r[:i]) for i in range(3))
    return Counter(key(row) for row in np.asarray(v,np.float32)[t])


def same_exterior(parts,baseline):
    w,t=weld(parts);q=metrics(w,t);require(q['status']=='PASS','exterior topology failed')
    require(face_signature(w,t)==face_signature(baseline['v'],baseline['t']),'exterior changed')
    # Reindex positions read from actual split primitives; match baseline triangle
    # order only after exact oriented triangle identity has been established.
    by_position={tuple(p):i for i,p in enumerate(w)}
    ids=np.asarray([by_position[tuple(p)] for p in baseline['v']],np.int64)
    require(len(ids)==len(w)==len(set(ids)),'exterior vertex correspondence')
    actual=w[ids];return q,{'v':actual,'t':baseline['t'].copy()}


def layers(eye,pivot,thickness=THICKNESS,iris_z=.0112):
    v,t=eye['v'],eye['t']; theta=eye['uv'][:,0]*np.pi; cap=t[theta[t].mean(1)<CAP_ANGLE];post=t[theta[t].mean(1)>=CAP_ANGLE]
    require(len(cap)==416 and len(post)==1824,'not the Fit A limbus topology');rim=cycle(cap);r=v[rim].astype(float)-pivot
    angles=np.arctan2(r[:,1],r[:,0]);steps=np.mod(np.roll(angles,-1)-angles,2*np.pi);require(np.all((steps>.10)&(steps<.30)) and abs(steps.sum()-2*np.pi)<1e-6,'limbus orientation/order')
    require(np.all((np.linalg.norm(r[:,:2],axis=1)>.0067)&(np.linalg.norm(r[:,:2],axis=1)<.0071)),'limbus scale')
    require(.0002<=thickness<=.0008,'shell thickness outside trial range')
    # Separate closed shell: preserve all exterior cap triangles, reverse inner cap,
    # connect corresponding limbus rings. Radial shrink avoids coincident backing wall.
    outer=compact(v,cap);nv=len(outer['v']);inner=outer['v'].astype(float)-pivot;inner[:,:2]*=SHRINK;inner[:,2]-=thickness;inner=(inner+pivot).astype(np.float32)
    rimloc=np.searchsorted(outer['ids'],rim);wall=annulus(rimloc[::-1],rimloc[::-1]+nv)
    cv=np.concatenate((outer['v'],inner));ct=np.concatenate((outer['t'],outer['t'][:,::-1]+nv,wall));cornea={'v':cv,'t':ct,'uv':np.full((len(cv),2),.5,np.float32)}
    require(metrics(cv,ct)['status']=='PASS','cornea shell topology')
    # Recessed opaque backing. First ring slopes just inside the old envelope but
    # outside the inward-sloping shell wall; all later rings lie behind its inner rim.
    n=len(v);N=len(rim);a=np.arange(N);ring1=r.copy();ring1[:,:2]*=.995;ring1[:,2]-=.00095
    def ring(radius,z):return np.column_stack((radius*np.cos(angles),radius*np.sin(angles),np.full(N,z)))
    ring2=ring(.00625,(float(ring1[:,2].mean())+iris_z)/2);ring3=ring(R_IRIS,iris_z);ring4=ring(.0040,iris_z-.00012);ring5=ring(R_PUPIL,iris_z-.00020)
    backing_v=np.concatenate((v,np.vstack((ring1,ring2,ring3,ring4,ring5,np.array([[0.,0.,iris_z-.00027]])))+pivot)).astype(np.float32)
    ids=[n+j*N+a for j in range(5)];center=n+5*N
    scl_t=np.concatenate((post,annulus(rim,ids[0]),annulus(ids[0],ids[1]),annulus(ids[1],ids[2])))
    iris_t=np.concatenate((annulus(ids[2],ids[3]),annulus(ids[3],ids[4])))
    pupil_t=np.asarray([[ids[4][i],ids[4][(i+1)%N],center] for i in range(N)],np.int64)
    uv=np.clip(.5+(backing_v[:,:2]-pivot[:2])/(2*R_IRIS),0.,1.);uv[:,1]=1-uv[:,1]
    sclera=compact(backing_v,scl_t);iris=compact(backing_v,iris_t,uv);pupil=compact(backing_v,pupil_t)
    require(metrics(*weld([sclera,iris,pupil]))['status']=='PASS','opaque backing topology')
    # Exterior reconstructed from the actual output's first posterior and cap triangles.
    return [sclera,iris,pupil,cornea],{'post_faces':len(post),'cap_faces':len(cap),'cap_vertices':nv,'limbus_vertices':N,'pivot':pivot.tolist(),'axial_thickness_m':thickness,'iris_plane_z_from_pivot_m':iris_z}


def samples(p):
    v=p['v'].astype(float);t=p['t'];edges=np.unique(np.sort(np.concatenate((t[:,[0,1]],t[:,[1,2]],t[:,[2,0]])),axis=1),axis=0)
    return np.concatenate((v,v[edges].mean(1),v[t].mean(1)))


def distance(points,p):
    q=vtkImplicitPolyDataDistance();q.SetInput(locator(p['v'],p['t']).GetDataSet());d=np.asarray([q.EvaluateFunction(x) for x in points])*1000
    require(np.isfinite(d).all(),'nonfinite interface distance');return d


def layer_gate(parts,meta,baseline):
    scl,iris,pupil,cor=parts;N=meta['limbus_vertices'];nv=meta['cap_vertices'];nf=meta['cap_faces'];npst=meta['post_faces'];post=compact(scl['v'],scl['t'][:npst]);cap=compact(cor['v'],cor['t'][:nf]);exterior,env=same_exterior([post,cap],baseline)
    # The outer envelope is exactly the previous one. Internal pieces must not
    # extend beyond it (vertices, unique edge midpoints and centroids).
    closed=env;back_v,back_t=weld([scl,iris,pupil]);back={'v':back_v,'t':back_t};backq=metrics(back_v,back_t);shellq=metrics(cor['v'],cor['t']);require(backq['status']==shellq['status']=='PASS','closed layer topology')
    shellpoints=samples(cor);backpoints=samples(back);internal=np.concatenate((backpoints,shellpoints));out=distance(internal,closed)
    # Check entire opaque backing against shell; allow only numeric tolerance at
    # their shared exact limbus, not any deep overlap. Optical interior min gap.
    backd=distance(backpoints,cor);optical=np.concatenate((samples(iris),samples(pupil)));optd=distance(optical,cor)
    thick=(cor['v'][:nv,2].astype(float)-cor['v'][nv:,2].astype(float))*1000
    q={'exterior_exact':True,'exterior_topology':exterior,'opaque_backing_topology':backq,'cornea_topology':shellq,
       'limbus_vertices':N,'axial_thickness_min_mm':float(thick.min()),'axial_thickness_max_mm':float(thick.max()),
       'envelope_samples':len(out),'outside_envelope_over_0p002mm':int((out>.002).sum()),'max_outside_envelope_mm':float(max(0.,out.max())),
       'backing_shell_samples':len(backd),'backing_shell_inside_over_0p002mm':int((backd<-.002).sum()),'backing_shell_min_mm':float(backd.min()),
       'iris_pupil_samples':len(optd),'iris_pupil_shell_min_mm':float(optd.min())}
    q['pass']=qualify_layers(q)
    return q,env


def qualify_layers(q):
    return bool(.39<=q['axial_thickness_min_mm']<=q['axial_thickness_max_mm']<=.41 and q['outside_envelope_over_0p002mm']==0 and q['backing_shell_inside_over_0p002mm']==0 and q['iris_pupil_shell_min_mm']>=.3)


def iris_atlas(path):
    s=512; yy,xx=np.mgrid[:s,:s];x=(xx+.5)/s*2-1;y=1-(yy+.5)/s*2;rad=np.hypot(x,y);phi=np.arctan2(y,x)
    spokes=.5*np.sin(63*phi+12*rad)+.22*np.sin(111*phi-26*rad)+.13*np.sin(37*phi+40*rad)
    ring=np.exp(-((rad-.69)/.23)**2);base=np.array([45,69,83.])+ring[...,None]*[30,38,44]+spokes[...,None]*[18,24,26];rim=np.clip((rad-.86)/.13,0,1);base=base*(1-rim[...,None])+rim[...,None]*[21,31,37];Image.fromarray(np.uint8(np.clip(base+.5,0,255))).save(path)


def mesh(name,part,material):
    return {'id':name,'kind':'mesh','material':material,'positions':part['v'].tolist(),'faces':part['t'].tolist(),'uv':part['uv'].tolist()}


def build_glb(ir,folder,path):
    raw,comp=compile_ir(ir,folder);tmp=folder/'opaque-core.glb';tmp.write_bytes(raw);_,g,data=parse_glb(tmp)
    require(not g.get('extensionsUsed') and len(g['materials'])==5,'unexpected compiler materials')
    mat=next(x for x in g['materials'] if x['name']=='cornea');mat['extensions']=copy.deepcopy(EXT);g['extensionsUsed']=list(EXT);g['extensionsRequired']=list(EXT)
    # Keep explicit extension requirement so unsupported engines cannot silently
    # display a white opaque lens. The companion opaque-core GLB is not a fallback.
    builder=GLB();builder.d=g;builder.bin=bytearray(data);path.write_bytes(builder.bytes());tmp.unlink();return comp


def read_layered(path,ir,texture_path):
    _,g,data=parse_glb(path);require(set(g.get('extensionsUsed',[]))==set(g.get('extensionsRequired',[]))==set(EXT) and not g.get('skins') and not g.get('animations'),'layered extension/scope mismatch')
    require(len(g['nodes'])==len(ir['parts'])==9 and len(g['materials'])==5,'layer inventory')
    out=[]
    for node,src in zip(g['nodes'],ir['parts']):
        require(node['name']==src['id'] and set(node)=={'name','mesh'},'node identity/transform');ps=g['meshes'][node['mesh']]['primitives'];require(len(ps)==1,'primitive count');p=ps[0];a=p['attributes'];v=acc(g,data,a['POSITION'],'VEC3',(5126,));t=acc(g,data,p['indices'],'SCALAR',(5125,5123)).reshape(-1,3).astype(np.int64);n=acc(g,data,a['NORMAL'],'VEC3',(5126,));uv=acc(g,data,a['TEXCOORD_0'],'VEC2',(5126,));mat=g['materials'][p['material']];pr=mat['pbrMetallicRoughness']
        require(np.array_equal(v,np.asarray(src['positions'],np.float32)) and np.array_equal(t,np.asarray(src['faces'],np.int64)) and np.array_equal(uv,np.asarray(src['uv'],np.float32)) and np.max(abs(np.linalg.norm(n,axis=1)-1))<1e-5,'exact export geometry/normal/UV mismatch');sm=next(m for m in ir['materials'] if m['id']==src['material']);require(mat['name']==src['material'] and mat['alphaMode']=='OPAQUE' and pr['baseColorFactor']==sm.get('base_color',[1,1,1,1]) and pr['roughnessFactor']==sm.get('roughness',.5) and pr['metallicFactor']==sm.get('metallic',0) and mat['doubleSided'] is False,'material mismatch')
        require(mat.get('extensions',{})==(EXT if src['material']=='cornea' else {}),'unexpected material extensions')
        tex=None
        if 'baseColorTexture' in pr:
            raw=png_bytes(g,data,pr['baseColorTexture']['index']);require(src['material']=='iris' and hashlib.sha256(raw).hexdigest()==sha(texture_path),'iris texture changed');tex=np.asarray(Image.open(io.BytesIO(raw)).convert('RGB'))/255.
        require((tex is not None)==(src['material']=='iris'),'iris atlas missing')
        out.append({'name':node['name'],'v':v,'t':t,'n':n.astype(float),'uv':uv.astype(float),'texture':tex,'factor':np.asarray(pr['baseColorFactor'][:3],float),'material':src['material']})
    return out


def render_layers(parts,view,center,scale,size,show_cornea=True):
    # Honest CPU diagnostic: actual exported opaque surfaces + z-tested cornea
    # specular tint overlay. NO refraction, transmission renderer, or PBR claim.
    cam=unit(np.asarray(view,float));right=unit(np.cross([0.,1.,0.],cam));up=np.cross(cam,right);basis=np.column_stack((right,-up,cam));light=unit(.3*right+.55*up+cam);img=np.full((size,size,3),[238,240,242],np.uint8);depth=np.full((size,size),-np.inf);labels=np.zeros((size,size),np.uint8);shell=[]
    for i,m in enumerate(parts):
        p=(m['v'].astype(float)-np.asarray(center))@basis;p[:,:2]=p[:,:2]*scale+size/2
        if m['material']=='cornea':shell.append((p,m));continue
        raster_part(p,m['t'],m['n'],m['uv'],m['texture'] if m['texture'] is not None else np.ones((1,1,3)),m['factor'],light,1,img,depth,labels)
    if show_cornea:
        sd=np.full_like(depth,-np.inf);si=np.zeros_like(img);sl=np.zeros_like(labels)
        for p,m in shell:raster_part(p,m['t'],m['n'],m['uv'],np.ones((1,1,3)),np.ones(3),light,1,si,sd,sl)
        mask=(sd>depth)&np.isfinite(sd);a=.035+.15*(si[mask,0].astype(float)/255.)**10;img[mask]=np.uint8(np.clip(img[mask]*(1-a[:,None])+si[mask]*a[:,None]+.5,0,255))
    return Image.fromarray(img)


def visible_optical_parts(base,exact):
    # Depth-tested diagnostic without refraction: ensure iris annulus and pupil
    # backing stay visible through the authored aperture in both camera views.
    records={}
    for name,view in [('front',(0,0,1)),('three_quarter',(1,.05,1))]:
        center=np.array([0.,1.700,.082]);_,labels=render(base,view,center,4500.,600)
        cam=unit(np.asarray(view,float));right=unit(np.cross([0.,1.,0.],cam));up=np.cross(cam,right);basis=np.column_stack((right,-up,cam));depths=[];names=[]
        for m in exact:
            if m['material']=='cornea':continue
            p=(m['v'].astype(float)-center)@basis;p[:,:2]=p[:,:2]*4500+300;dep=np.full((600,600),-np.inf);depth_part(p,m['t'],dep);depths.append(dep);names.append(m['name'])
        ds=np.asarray(depths);ids=ds.argmax(0);visible=np.isfinite(ds.max(0));rows=[]
        for eye,il,pl in [('helper-l-eye',4,6),('helper-r-eye',5,7)]:
            for part,k in [('iris',il),('pupil',pl)]:
                before=int((labels==k).sum());after=int(((ids==names.index(eye+'-'+part))&visible).sum());require(before>=50,'baseline optical part absent');ratio=after/before
                rows.append({'eye':eye,'part':part,'baseline_pixels':before,'selected_pixels':after,'ratio':ratio,'pass':bool(after>=50 and .70<=ratio<=1.20)})
        require(all(r['pass'] for r in rows),'visible optical part gate failed');records[name]=rows
    return records


def section_segments(part,y):
    result=[]
    for tri in part['v'].astype(float)[part['t']]:
        points=[]
        for a,b in zip(tri,np.roll(tri,-1,axis=0)):
            da=a[1]-y;db=b[1]-y
            if abs(da)<1e-12:points.append(a[[0,2]])
            if da*db<0:points.append((a+(b-a)*(-da/(db-da)))[[0,2]])
        if points:
            unique=np.unique(np.round(points,12),axis=0)
            if len(unique)==2 and np.linalg.norm(unique[0]-unique[1])>1e-10:result.append(unique)
    return result


def section_image(out,exact,pivot):
    im=Image.new('RGB',(1000,760),(238,240,242));d=ImageDraw.Draw(im);d.rectangle((0,0,1000,65),fill=(24,30,41));d.text((18,12),'Exact GLB cross section | Left eye | plane through pivot Y',fill='white');d.text((18,34),'Actual triangle-plane intersections; anterior is upward; no optical simulation.',fill='white');colors={'sclera':(103,100,93),'iris':(30,108,150),'pupil':(20,25,32),'cornea':(20,152,179)};scale=19000.;origin=np.array([500.,407.]);c=np.asarray(pivot)[[0,2]]
    for p in exact[1:5]:
        for seg in section_segments(p,pivot[1]):
            q=(seg-c)*[scale,-scale]+origin;d.line([tuple(z) for z in q],fill=colors[p['material']],width=3)
    for j,(n,color) in enumerate(colors.items()):x=35+j*225;d.line((x,715,x+30,715),fill=color,width=4);d.text((x+42,708),n,fill=(24,30,41))
    d.line((35,665,35+.005*scale,665),fill=(24,30,41),width=3);d.text((35,645),'5 mm',fill=(24,30,41));im.save(out/'section.png')


def evidence_images(out,base,exact):
    rows=[('baseline',base),('layered',exact)];names=[('front',(0,0,1)),('three_quarter',(1,.05,1))];size=600;sheet=Image.new('RGB',(2*size,55+2*(size+28)),(24,30,41));d=ImageDraw.Draw(sheet);d.text((12,9),'Exact GLB geometry | Opaque proxy vs layered eye',fill='white');d.text((12,29),'CPU diffuse + shell highlight diagnostic; no optical refraction',fill='white')
    for j,(name,parts) in enumerate(rows):
        for i,(label,view) in enumerate(names):
            if j==0:im=Image.fromarray(render(parts,view,(0,1.700,.082),4500.,size)[0])
            else:im=render_layers(parts,view,(0,1.700,.082),4500.,size)
            im.save(out/(name+'-'+label+'.png'));y=55+j*(size+28);sheet.paste(im,(i*size,y));d.text((i*size+12,y+size+7),name+' / '+label,fill='white')
    sheet.save(out/'comparison.jpg',quality=91)
    # Show actual single-eye separated mesh anatomy, exploded only for illustration.
    parts=exact[1:5];center=(np.asarray(parts[0]['v']).mean(0));view=(.85,.35,1);s=450;im=Image.new('RGB',(4*s,60+s+35),(24,30,41));d=ImageDraw.Draw(im);d.text((12,10),'Actual exported parts, individually isolated | identical scale | not assembled clearance',fill='white');d.text((12,30),'Cornea shown opaque here to expose shell geometry; pupil is dark backing, not optical hole.',fill='white')
    for i,p in enumerate(parts):
        q=copy.deepcopy(p);q['material']='display';q['factor']=np.array([.52,.78,.9]) if i==3 else q['factor'];pic=render_layers([q],view,center,11000,s,False);im.paste(pic,(i*s,60));d.text((i*s+12,60+s+8),p['material']+'  |  '+str(len(p['t']))+' tris',fill='white')
    im.save(out/'parts.jpg',quality=91)


def run(template,ocular,out):
    start=time.perf_counter();require(not out.exists(),'new output directory required');files=[template/'stylized_l1/head.glb',template/'stylized_l1/head.meshir.json',template/'report.json',template/'selected-quad-cage.obj',ocular/'report.json',ocular/'fit_a/head.glb',ocular/'fit_a/head.meshir.json',ocular/'selected-quad-cage.obj',ocular/'fit_a/iris.png'];require(all(p.is_file() and not p.is_symlink() and 0<p.stat().st_size<=16*1024*1024 for p in files),'input file or byte budget');hashes={str(i):sha(p) for i,p in enumerate(files)}
    _,old,prior=verify_baseline(*files[:3]);r=json.loads(files[4].read_text());require(r['status']=='OCULAR_DIAGNOSTIC_PASS' and r['selected']=='fit_a' and r['production_visual']=='REVIEW_REQUIRED' and r['source_provenance']==prior['source'] and r['baseline_unchanged'] and r['exact_total_samples']==80130,'unsupported ocular evidence')
    for k,i in [('baseline_glb_sha256',0),('baseline_meshir_sha256',1),('baseline_report_sha256',2),('baseline_cage_sha256',3),('selected_glb_sha256',5),('selected_meshir_sha256',6),('selected_quad_cage_sha256',7),('selected_texture_sha256',8)]:require(r[k]==hashes[str(i)],'stale ocular '+k)
    base=read_parts(files[5]);src=json.loads(files[6].read_text());require(len(src['parts'])==3,'source part count');v,t=base[0]['v'],base[0]['t'];quads=read_cage(files[7],v,t);oldq=read_cage(files[3],old[0]['v'],old[0]['t']);require(quads==oldq and np.array_equal(t,old[0]['t']),'skin connectivity changed')
    for p,m in zip(base,src['parts']):require(p['name']==m['id'] and np.array_equal(p['v'],np.asarray(m['positions'],np.float32)) and np.array_equal(p['t'],np.asarray(m['faces'],np.int64)) and np.array_equal(p['uv'].astype(np.float32),np.asarray(m['uv'],np.float32)) and metrics(p['v'],p['t'])['status']=='PASS','ocular GLB source parity')
    frames=[eye_frame(e) for e in old[1:]];centers=[f[0] for f in frames];new,_=sculpt_lids(old[0]['v'],centers);require(np.array_equal(new,v),'ocular skin replay mismatch');config=next(c for c in CONFIGS if c[0]=='fit_a');pivots=[]
    for e,p in zip(old[1:],base[1:]):
        w,uv,pivot=globe(e,config);require(np.array_equal(w,p['v']) and np.array_equal(uv,p['uv'].astype(np.float32)) and p['texture_sha256']==hashes['8'],'ocular exact globe replay mismatch');pivots.append(pivot)
    out.mkdir(parents=True);folder=out/'selected';folder.mkdir();iris_atlas(folder/'iris-planar.png')
    ir=copy.deepcopy(src);ir['purpose']='Unreleased layered ocular diagnostic on exact Fit A. Cornea transmission/IOR/volume export in ocular_layers.py; not optical or anatomy acceptance.';ir['materials']=[copy.deepcopy(src['materials'][0]),{'id':'sclera','base_color':[.79,.74,.69,1],'roughness':.32},{'id':'iris','base_color':[1,1,1,1],'textures':{'base_color':'iris-planar.png'},'roughness':.42},{'id':'pupil','base_color':[.006,.008,.010,1],'roughness':.45},{'id':'cornea','base_color':[1,1,1,1],'roughness':.045}];ir['parts']=ir['parts'][:1]
    candidates={};trials={}
    for label,z in DEPTH_TRIALS:
        sets=[];gates=[];ms=[]
        for eye,pivot in zip(base[1:],pivots):
            parts,meta=layers(eye,pivot,iris_z=z);q,_=layer_gate(parts,meta,eye);sets.append(parts);gates.append(q);ms.append(meta)
        trials[label]={'iris_plane_z_m':z,'eligible':all(q['pass'] for q in gates),'gates':gates};candidates[label]=(sets,gates,ms)
        print(label,trials[label]['eligible'],[q['iris_pupil_shell_min_mm'] for q in gates],flush=True)
    require(not trials['close_plane']['eligible'] and not trials['intersecting_plane']['eligible'],'adverse backing accepted')
    eligible=[k for k,x in trials.items() if x['eligible']];require(bool(eligible),'no eligible layer geometry');selected=min(eligible,key=lambda k:sum(abs(q['iris_pupil_shell_min_mm']-TARGET_INTERFACE_GAP_MM) for q in trials[k]['gates']))
    sets,authored,metas=candidates[selected]
    for eye,parts in zip(base[1:],sets):
        for name,part in zip(NAMES,parts):ir['parts'].append(mesh(eye['name']+'-'+name,part,name))
    source=folder/'head.meshir.json';source.write_text(json.dumps(ir,separators=(',',':'),allow_nan=False)+'\n');dest=folder/'head.glb';comp=build_glb(ir,folder,dest);exact=read_layered(dest,ir,folder/'iris-planar.png');require(np.array_equal(exact[0]['v'],v) and np.array_equal(exact[0]['t'],t) and np.array_equal(exact[0]['n'],base[0]['n']) and np.array_equal(exact[0]['uv'],base[0]['uv']),'skin attributes changed')
    checks=[];envelopes=[]
    for i,eye in enumerate(base[1:]):
        q,env=layer_gate(exact[1+4*i:5+4*i],metas[i],eye);require(q['pass'] and q==authored[i],'exact layer gate changed');checks.append(q);envelopes.append(env)
    anchors=[anchor_samples(old[0]['v'],old[0]['t'],c) for c in centers];basvis=[exposure(e['v'],e['t'],c,skin_depth(old[0]['v'],old[0]['t'],c)) for e,c in zip(old[1:],centers)]
    rows=pose_rows(v,t,old[1:],frames,anchors,basvis,[(e['v'],p) for e,p in zip(envelopes,pivots)]);require(len(rows)==10 and all(x['pass'] for x in rows) and rows==r['exact_pose_rows'],'exterior clearance not reproduced exactly');write_cage(out/'selected-quad-cage.obj',v,quads);require(read_cage(out/'selected-quad-cage.obj',v,t)==quads,'quad cage roundtrip');vis=visible_optical_parts(base,exact);evidence_images(out,base,exact);section_image(out,exact,pivots[0])
    require(hashes=={str(i):sha(p) for i,p in enumerate(files)},'input changed')
    q={'status':'LAYERED_OCULAR_DIAGNOSTIC_PASS','production_visual':'REVIEW_REQUIRED','baseline_unchanged':True,'input_sha256':dict(zip([str(p.relative_to(template)) if p.is_relative_to(template) else 'ocular/'+str(p.relative_to(ocular)) for p in files],hashes.values())), 'source_provenance':prior['source'],'baseline_glb_sha256':hashes['5'],'selected_glb_sha256':sha(dest),'selected_meshir_sha256':sha(source),'selected_iris_texture_sha256':sha(folder/'iris-planar.png'),'selected_cage_sha256':sha(out/'selected-quad-cage.obj'),'selected_triangles':comp['triangles'],'selected_vertices':comp['vertices'],'part_counts':comp['parts'],'skin_attributes_exact':True,'skin_quads':len(quads),'layer_meta':metas,'exact_layer_gates':checks,'selected':selected,'depth_trials':trials,'interface_target_gap_mm':TARGET_INTERFACE_GAP_MM,'exact_pose_rows':rows,'exact_total_samples':sum(x['samples'] for x in rows),'exact_min_gap_mm':min(x['min_mm'] for x in rows),'exact_pose_rows_equal_baseline':True,'optical_visibility_diagnostic':vis,'material_extensions':EXT,'seconds':round(time.perf_counter()-start,3),'limits':['CPU render is diffuse + approximate shell highlight, not physically-based optical validation. KHR transmission, IOR and volume required; renderer compatibility still needs test.','Pupil is black backing geometry, not a functional aperture; no lens, retina, tearline or actual eyelid margin reconstruction.','Sampled exterior/anterior and internal shell gates, not continuous/full-socket clearance or exact triangle intersection proof.','No approved character reference, eye rig, oral structures, neck/body/scalp/HairIR changes, device or independent Agent acceptance.']};dump(out/'report.json',q);return q


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('template','ocular','out'):p.add_argument(n,type=Path)
    a=p.parse_args();q=run(a.template,a.ocular,a.out);print(json.dumps({k:q[k] for k in ('status','selected_triangles','exact_total_samples','exact_min_gap_mm','selected','seconds')},indent=2))

if __name__=='__main__':main()
