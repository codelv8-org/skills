"""Optional isolated CC0-template ocular diagnostic; never promote a body master.
Retain topology, sculpt lids within a fixed ROI, fit a closed opaque globe with
corneal-shaped relief and a procedural iris/pupil texture. No true eye optics.
"""
import argparse, copy, hashlib, io, json, time
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy.spatial.transform import Rotation
from vtkmodules.vtkFiltersCore import vtkImplicitPolyDataDistance
from face_roi import metrics, CAMERA, VIEWS
from reference_head import require, sha, dump, locator, smooth, distortion, write_cage, boundary, SOURCE_SHA, LICENSE_SHA, BLOB, UPSTREAM
from reference_wireframe import depth_part
from native_mesh import compile_ir
from textured_assembly import parse_glb, acc, png_bytes
from render_masked import unit
from numba import njit

GAP_MIN_MM=.10
GAP_MAX_MM=.80
VIS_MIN=.90
VIS_MAX=1.12
POSES=(('neutral',0,0),('yaw_left',0,-12),('yaw_right',0,12),('pitch_down',-8,0),('pitch_up',8,0))
CONFIGS=(('oversized',1.05,1.05,.001,.0005),('too_shallow',.65,.60,-.002,0.),('near_contact',1.,.86,0.,.00045),('fit_a',.98,.82,.0003,.00045),('fit_b',.97,.85,-.0003,.00045),('deep_gap',.97,.80,-.0004,.00045))
EYE_NAMES=('helper-l-eye','helper-r-eye')


def read_parts(path):
    _,g,data=parse_glb(path);require(not g.get('skins') and not g.get('animations') and len(g['nodes'])==3,'static isolated head required')
    parts=[]
    for node in g['nodes']:
        require(set(node)<= {'name','mesh'},'unsupported node transforms');ps=g['meshes'][node['mesh']]['primitives'];require(len(ps)==1,'one primitive required');p=ps[0];a=p['attributes'];require(p.get('mode',4)==4,'triangle mesh required')
        v=acc(g,data,a['POSITION'],'VEC3',(5126,)).astype(np.float32);t=acc(g,data,p['indices'],'SCALAR',(5123,5125)).reshape(-1,3).astype(np.int64);n=acc(g,data,a['NORMAL'],'VEC3',(5126,)).astype(float);uv=acc(g,data,a['TEXCOORD_0'],'VEC2',(5126,)).astype(float);mat=g['materials'][p['material']];pr=mat['pbrMetallicRoughness'];require(mat.get('alphaMode','OPAQUE')=='OPAQUE' and np.isfinite(uv).all() and np.max(np.abs(np.linalg.norm(n,axis=1)-1))<1e-5,'unsupported material/normals')
        tex=None;texhash=None
        if 'baseColorTexture' in pr:
            raw=png_bytes(g,data,pr['baseColorTexture']['index']);require(len(raw)<=4*1024*1024,'texture budget');texhash=hashlib.sha256(raw).hexdigest();im=Image.open(io.BytesIO(raw));require(im.size==(1024,512),'eye texture dimensions');tex=np.asarray(im.convert('RGB'))/255.
        parts.append({'name':node['name'],'v':v,'t':t,'n':n,'uv':uv,'texture':tex,'texture_sha256':texhash,'factor':np.asarray(pr.get('baseColorFactor',[1,1,1,1])[:3],float)})
    require(tuple(p['name'] for p in parts)==('skin',)+EYE_NAMES,'unexpected part identities');return parts


def verify_baseline(glb,source,report):
    require(report.stat().st_size<256*1024 and source.stat().st_size<16*1024*1024,'baseline input budget')
    r=json.loads(report.read_text());require(r.get('status')=='TEMPLATE_DIAGNOSTIC_PASS' and r.get('selected')=='stylized_l1' and r.get('production_visual')=='REVIEW_REQUIRED' and r.get('evidence_class')=='LICENSED_ANATOMICAL_TEMPLATE','wrong baseline evidence');q=r['trials']['stylized_l1'];require(q['eligible'] and q['glb_sha256']==sha(glb) and q['source_sha256']==sha(source),'baseline hash mismatch');require(r['source']['license']=='CC0-1.0' and r['source']['git_blob_sha1']==BLOB and r['source']['sha256']==SOURCE_SHA and r['source']['license_sha256']==LICENSE_SHA and r['source']['commit']==UPSTREAM,'unapproved template provenance')
    ir=json.loads(source.read_text());parts=read_parts(glb);require(ir['version']==1 and ir['axes']=='Y_UP_Z_FORWARD_METERS' and not ir['joints'] and len(ir['parts'])==3,'unsupported source')
    for p,m in zip(parts,ir['parts']):
        require(p['name']==m['id'] and np.array_equal(p['v'],np.asarray(m['positions'],np.float32)) and np.array_equal(p['t'],np.asarray(m['faces'],np.int64)) and np.array_equal(p['uv'].astype(np.float32),np.asarray(m['uv'],np.float32)),'source/GLB parity');require(metrics(p['v'],p['t'])['status']=='PASS' and p['texture'] is None,'baseline topology/material')
    require(len(parts[0]['v'])==17248 and len(parts[0]['t'])==34492 and all(len(p['v'])==1122 and len(p['t'])==2240 for p in parts[1:]),'not the L1 fixture');return ir,parts,r


def read_cage(path,v,t):
    require(path.stat().st_size<4*1024*1024,'quad cage budget');verts=[];faces=[]
    for line in path.read_text().splitlines():
        a=line.split()
        if not a or a[0].startswith('#'):continue
        if a[0]=='v':
            require(len(a)==4,'invalid cage position');verts.append([float(x) for x in a[1:]])
        elif a[0]=='f':
            require(len(a)==5,'quad cage required');faces.append([int(x)-1 for x in a[1:]])
        else:raise ValueError('unsupported cage record')
    require(np.array_equal(np.asarray(verts,np.float32),v),'quad cage vertex parity')
    q=np.asarray(faces,np.int64);require(q.shape==(len(t)//2,4) and q.min()>=0 and q.max()<len(v),'quad cage count/index');require(not boundary(faces),'quad cage must be closed')
    for face,pair in zip(faces,t.reshape(-1,2,3)):
        require(set(face)==set(pair.reshape(-1)) and len(set(pair[0]).intersection(pair[1]))==2,'quad/triangle correspondence')
    return faces


def eye_frame(eye):
    v=eye['v'].astype(float);c=(v.min(0)+v.max(0))/2;r=np.ptp(v,axis=0)/2;require(np.all((r>=.012)&(r<=.019)) and .025<abs(c[0])<.045,'unexpected eye scale/center');d=(v-c)/r;norm=np.linalg.norm(d,axis=1);require(np.max(np.abs(norm-1))<.025,'unexpected helper envelope');u=d/norm[:,None];return c,r,u,np.arccos(np.clip(u[:,2],-1,1))


def sculpt_lids(v,centers,amplitude=1.):
    base=v.astype(float);delta=np.zeros_like(base)
    for c in centers:
        a,b,d=(base-c).T;s=smooth((.021-np.abs(a))/.006)*smooth((.018-np.abs(b))/.008)*smooth((d-.005)/.006)*smooth((.027-d)/.006);delta[:,1]+=s*(np.sign(c[0])*.0009*np.clip(a/.014,-1,1)+.00025*np.tanh(b/.003))
    return (base+amplitude*delta).astype(np.float32),np.any(delta!=0,axis=1)


def skin_gate(base,new,t,movable):
    q=distortion(base,new,t,movable);q['pass']=bool(q['pass'] and q['max_move_mm']<=1.5 and q['area_ratio_min']>=.70 and q['area_ratio_max']<=1.35 and q['normal_dot_min']>=.95 and metrics(new,t)['status']=='PASS');return q


def globe(eye,config):
    _,xy,z,offset,bulge=config;c,r,u,theta=eye_frame(eye);pivot=c+np.array([0.,0.,offset]);v=pivot+u*r*np.array([xy,xy,z]);v[:,2]+=bulge*np.maximum(0,1-(theta/.48)**2)**2;uv=np.column_stack((theta/np.pi,(np.arctan2(u[:,1],u[:,0])+np.pi)/(2*np.pi)));return v.astype(np.float32),uv.astype(np.float32),pivot


def in_roi(v,c):
    p=v-c;return (np.abs(p[:,0])<.019)&(np.abs(p[:,1])<.016)&(p[:,2]>.005)&(p[:,2]<.028)


def anchor_samples(v,t,c):
    # Same vertex IDs, unique edge midpoints and face centroids across all trials.
    ids=np.flatnonzero(in_roi(v,c));tri=t[in_roi(v[t].mean(1),c)];edges=np.unique(np.sort(np.concatenate((tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]])),axis=1),axis=0);edges=edges[in_roi(v[edges].mean(1),c)];require(2000<len(ids)+len(tri)+len(edges)<25000,'orbital sampling budget');return ids,edges,tri


def eval_samples(v,anchors):
    v=v.astype(float);ids,edges,tri=anchors;return np.concatenate((v[ids],v[edges].mean(1),v[tri].mean(1)))


def signed_clearance(points,v,t):
    require(metrics(v,t)['status']=='PASS','eye surface not closed/outward');loc=locator(v,t);q=vtkImplicitPolyDataDistance();q.SetInput(loc.GetDataSet());d=np.array([q.EvaluateFunction(x) for x in points])*1000;require(np.isfinite(d).all(),'nonfinite signed distance');return {'samples':len(d),'min_mm':float(d.min()),'p05_mm':float(np.percentile(d,5)),'inside_samples':int((d<0).sum()),'deep_over_point3_mm':int((d<-.3).sum())}


def project(v,c):
    p=(v.astype(float)-c)*np.array([1.,-1.,1.]);p[:,:2]=p[:,:2]*6000+128;return p


def skin_depth(v,t,c):
    d=np.full((256,256),-np.inf);depth_part(project(v,c),t,d);return d


def exposure(v,t,c,d):
    e=np.full_like(d,-np.inf);depth_part(project(v,c),t,e);return int((np.isfinite(e)&(e>d)).sum())


def qualify(q):return bool(q['inside_samples']==0 and GAP_MIN_MM<=q['min_mm']<=GAP_MAX_MM and VIS_MIN<=q['visible_ratio']<=VIS_MAX)


def pose_rows(v,t,eyes,frames,anchors,baseline_visible,eye_geos=None):
    rows=[]
    for i,(eye,frame,anchor) in enumerate(zip(eyes,frames,anchors)):
        c=frame[0];points=eval_samples(v,anchor);depth=skin_depth(v,t,c);wv,pivot=(eye['v'],c) if eye_geos is None else eye_geos[i];poses=POSES[:1] if eye_geos is None else POSES
        for name,pitch,yaw in poses:
            p=((wv.astype(float)-pivot)@Rotation.from_euler('xy',[pitch,yaw],degrees=True).as_matrix().T+pivot).astype(np.float32);q=signed_clearance(points,p,eye['t']);q.update({'eye':eye['name'],'pose':name,'pitch_deg':pitch,'yaw_deg':yaw,'visible_pixels':exposure(p,eye['t'],c,depth)});q['visible_ratio']=q['visible_pixels']/baseline_visible[i];q['pass']=qualify(q);rows.append(q)
    return rows


def summarize(rows):
    return {'rows':rows,'samples':sum(q['samples'] for q in rows),'inside_samples':sum(q['inside_samples'] for q in rows),'deep_over_point3_mm':sum(q['deep_over_point3_mm'] for q in rows),'minimum_mm':min(q['min_mm'] for q in rows),'maximum_pose_min_mm':max(q['min_mm'] for q in rows),'eligible':all(q['pass'] for q in rows)}


def iris_texture(path):
    # Radial-angle atlas U=polar angle/pi, V=azimuth; opaque painted iris only.
    th=(np.arange(1024)[None,:]+.5)*np.pi/1024;phi=(np.arange(512)[:,None]+.5)*2*np.pi/512;pupil=.169;iris=.398;limbal=.035
    sclera=np.broadcast_to(np.array([229.,223.,216.]),(512,1024,3)).copy();sclera-=7*np.exp(-((th-.59)/.17)**2)[...,None];pattern=.55*np.sin(47*phi+17*th)+.24*np.sin(79*phi-51*th)+.12*np.sin(113*phi+28*th);ring=np.exp(-((th-.26)/.09)**2);color=np.array([55.,81.,93.])+ring[...,None]*np.array([24.,32.,33.])+pattern[...,None]*np.array([14.,19.,20.]);rim=smooth((th-(iris-limbal))/limbal);color=color*(1-rim[...,None])+rim[...,None]*np.array([23.,33.,37.]);blend=smooth((th-iris)/.018);rgb=color*(1-blend[...,None])+sclera*blend[...,None];p=smooth((th-pupil)/.012);rgb=rgb*p[...,None]+np.array([15.,18.,20.])*(1-p[...,None]);Image.fromarray(np.uint8(np.clip(rgb+.5,0,255)),'RGB').save(path)


@njit(cache=False)
def raster_part(p,t,n,uv,tex,factor,light,label,img,dep,labels):
    s=len(dep);h,w=tex.shape[:2]
    for i,j,k in t:
        a=p[j]-p[i];b=p[k]-p[i];det=a[0]*b[1]-a[1]*b[0]
        if abs(det)<1e-10:continue
        x0=max(0,int(np.floor(min(p[i,0],p[j,0],p[k,0]))));x1=min(s-1,int(np.ceil(max(p[i,0],p[j,0],p[k,0]))));y0=max(0,int(np.floor(min(p[i,1],p[j,1],p[k,1]))));y1=min(s-1,int(np.ceil(max(p[i,1],p[j,1],p[k,1]))))
        for y in range(y0,y1+1):
            for x in range(x0,x1+1):
                dx=x+.5-p[i,0];dy=y+.5-p[i,1];u=(dx*b[1]-dy*b[0])/det;v=(a[0]*dy-a[1]*dx)/det
                if u<0 or v<0 or u+v>1:continue
                z=p[i,2]+u*a[2]+v*b[2]
                if z<=dep[y,x]:continue
                c=1-u-v;nn=c*n[i]+u*n[j]+v*n[k];shade=.35+.62*min(1.,max(0.,np.sum(nn*light)/max(np.sqrt(np.sum(nn*nn)),1e-8)));tc=c*uv[i]+u*uv[j]+v*uv[k];px=min(w-1.,max(0.,tc[0]*w-.5));py=min(h-1.,max(0.,tc[1]*h-.5));xx=int(px);yy=int(py);xx1=min(w-1,xx+1);yy1=min(h-1,yy+1);fx=px-xx;fy=py-yy;color=tex[yy,xx]*(1-fx)*(1-fy)+tex[yy,xx1]*fx*(1-fy)+tex[yy1,xx]*(1-fx)*fy+tex[yy1,xx1]*fx*fy
                for q in range(3):
                    a0=color[q];linear=a0/12.92 if a0<=.04045 else ((a0+.055)/1.055)**2.4;val=linear*factor[q]*shade;srgb=12.92*val if val<=.0031308 else 1.055*val**(1/2.4)-.055;img[y,x,q]=np.uint8(min(255,max(0,srgb*255+.5)))
                dep[y,x]=z;labels[y,x]=label
                if label>=2 and w>1 and tc[0]*np.pi<=.398:labels[y,x]=label+2
                if label>=2 and w>1 and tc[0]*np.pi<=.169:labels[y,x]=label+4


def render(parts,view,center,scale,size):
    cam=unit(np.asarray(view,float));right=unit(np.cross([0.,1.,0.],cam));up=np.cross(cam,right);basis=np.column_stack((right,-up,cam));light=unit(.3*right+.55*up+cam);img=np.full((size,size,3),[238,240,242],np.uint8);depth=np.full((size,size),-np.inf);labels=np.zeros((size,size),np.uint8)
    for i,m in enumerate(parts):
        p=(m['v'].astype(float)-np.asarray(center))@basis;p[:,:2]=p[:,:2]*scale+size/2;raster_part(p,m['t'],m['n'],m['uv'],m['texture'] if m['texture'] is not None else np.ones((1,1,3)),m['factor'],light,i+1,img,depth,labels)
    return img,labels


def write_views(out,parts):
    out.mkdir(parents=True,exist_ok=True);reports={}
    for name,view in VIEWS.items():
        rgb,_=render(parts,view,CAMERA['center_m'],CAMERA['pixels_per_meter'],CAMERA['resolution']);Image.fromarray(rgb).save(out/(name+'.png'))
    for name,view in [('eye_front',(0,0,1)),('eye_three_quarter',(1,.05,1))]:
        rgb,labels=render(parts,view,(0,1.700,.082),4500.,600);Image.fromarray(rgb).save(out/(name+'.png'));reports[name]={str(k):int((labels==k).sum()) for k in range(1,8)}
    return reports


def make_sheet(out,selected):
    for views,s,filename in [(list(VIEWS),400,'comparison.jpg'),(['eye_front','eye_three_quarter'],600,'eye-comparison.jpg')]:
        im=Image.new('RGB',(len(views)*s,56+2*(s+29)),(24,30,41));d=ImageDraw.Draw(im);d.text((12,10),'Actual exact GLB | Matched cameras and light | Template vs ocular diagnostic',fill='white');d.text((12,30),'Bounded lid sculpt and opaque iris / corneal-shaped proxy; not optical or visual approval',fill='white')
        for j,(name,label) in enumerate([('baseline','Baseline'),(selected,'Selected')]):
            for i,view in enumerate(views):
                y=56+j*(s+29);im.paste(Image.open(out/name/(view+'.png')),(i*s,y));d.text((i*s+12,y+s+6),label+' / '+view,fill='white')
        im.save(out/filename,quality=90)


def run(glb,source,report,cage,out):
    start=time.perf_counter();require(not out.exists(),'new output required');hashes=[sha(x) for x in (glb,source,report,cage)];ir,parts,prior=verify_baseline(glb,source,report);v,t=parts[0]['v'],parts[0]['t'];quads=read_cage(cage,v,t);eyes=parts[1:];frames=[eye_frame(e) for e in eyes];centers=[f[0] for f in frames];anchors=[anchor_samples(v,t,c) for c in centers];basvis=[exposure(e['v'],e['t'],c,skin_depth(v,t,c)) for e,c in zip(eyes,centers)];require(all(x>3000 for x in basvis),'baseline eye exposure absent')
    baseline=summarize(pose_rows(v,t,eyes,frames,anchors,basvis));new,movable=sculpt_lids(v,centers);skin=skin_gate(v,new,t,movable);bad,_=sculpt_lids(v,centers,8);adverse=skin_gate(v,bad,t,movable);require(skin['pass'] and not adverse['pass'],'skin gate regression');out.mkdir(parents=True);trials={}
    for config in CONFIGS:
        geos=[globe(e,config) for e in eyes];q=summarize(pose_rows(new,t,eyes,frames,anchors,basvis,[(w,p) for w,_,p in geos]));q['config']={'lateral_scale':config[1],'depth_scale':config[2],'z_offset_m':config[3],'corneal_relief_m':config[4]};trials[config[0]]=q;print(config[0],q['minimum_mm'],q['maximum_pose_min_mm'],q['eligible'],flush=True)
    require(not trials['oversized']['eligible'] and not trials['too_shallow']['eligible'] and not trials['deep_gap']['eligible'],'adverse globe accepted');eligible=[c for c in CONFIGS if trials[c[0]]['eligible']];require(bool(eligible),'no sampled fit');selected=min(eligible,key=lambda c:sum(abs(r['min_mm']-.35) for r in trials[c[0]]['rows']));folder=out/selected[0];folder.mkdir();iris_texture(folder/'iris.png');candidate=copy.deepcopy(ir);candidate['purpose']='Isolated ocular diagnostic: opaque iris/pupil and corneal-shaped relief';candidate['parts'][0]['positions']=new.tolist();candidate['materials'][1]={'id':'eye','base_color':[1,1,1,1],'metallic':0,'roughness':.26,'textures':{'base_color':'iris.png'}};pivots=[]
    for e,m in zip(eyes,candidate['parts'][1:]):
        w,uv,pivot=globe(e,selected);m['positions']=w.tolist();m['uv']=uv.tolist();pivots.append(pivot)
    src=folder/'head.meshir.json';src.write_text(json.dumps(candidate,separators=(',',':'),allow_nan=False)+'\n');raw,comp=compile_ir(candidate,folder);dest=folder/'head.glb';dest.write_bytes(raw);exact=read_parts(dest);checks=[]
    for p,m,old in zip(exact,candidate['parts'],parts):
        require(np.array_equal(p['v'],np.asarray(m['positions'],np.float32)) and np.array_equal(p['t'],old['t']) and np.array_equal(p['uv'].astype(np.float32),np.asarray(m['uv'],np.float32)),'exact GLB changed geometry/UV');q=metrics(p['v'],p['t']);require(q['status']=='PASS','exact topology failure');checks.append(q)
    require(np.array_equal(exact[0]['v'][~movable],v[~movable]) and all(e['texture_sha256']==sha(folder/'iris.png') for e in exact[1:]),'protected positions or texture changed');exact_rows=pose_rows(exact[0]['v'],t,eyes,frames,anchors,basvis,[(e['v'],p) for e,p in zip(exact[1:],pivots)]);require(exact_rows==trials[selected[0]]['rows'] and all(q['pass'] for q in exact_rows),'exact sampled fit failed')
    write_cage(out/'selected-quad-cage.obj',exact[0]['v'],quads);require(read_cage(out/'selected-quad-cage.obj',exact[0]['v'],t)==quads,'selected cage roundtrip');bp=write_views(out/'baseline',parts);npix=write_views(folder,exact);require(all(npix['eye_front'][str(k)]>50 for k in (4,5,6,7)),'iris or pupil occluded in frontal crop');make_sheet(out,selected[0]);require(hashes==[sha(x) for x in (glb,source,report,cage)],'baseline changed')
    q={'status':'OCULAR_DIAGNOSTIC_PASS','production_visual':'REVIEW_REQUIRED','evidence_class':'AUTHORED_STYLE_ON_LICENSED_TEMPLATE','baseline_glb_sha256':hashes[0],'baseline_meshir_sha256':hashes[1],'baseline_report_sha256':hashes[2],'baseline_cage_sha256':hashes[3],'selected_quad_cage_sha256':sha(out/'selected-quad-cage.obj'),'selected_skin_quads':len(quads),'baseline_unchanged':True,'source_provenance':prior['source'],'skin_deformation':skin,'adverse_skin':adverse,'sample_method':'Fixed baseline vertices, unique edge midpoints and face centroids in anterior orbital box per eye; signed distance to exact closed eye triangles. Not continuous or whole socket.','thresholds':{'sampled_min_gap_mm':[GAP_MIN_MM,GAP_MAX_MM],'frontal_visible_ratio':[VIS_MIN,VIS_MAX],'max_skin_displacement_mm':1.5},'baseline_neutral':baseline,'trials':trials,'selected':selected[0],'selected_glb_sha256':sha(dest),'selected_meshir_sha256':sha(src),'selected_texture_sha256':sha(folder/'iris.png'),'selected_triangles':comp['triangles'],'exact_topology':checks,'exact_pose_rows':exact_rows,'exact_total_samples':sum(x['samples'] for x in exact_rows),'exact_min_gap_mm':min(x['min_mm'] for x in exact_rows),'exact_max_pose_min_gap_mm':max(x['min_mm'] for x in exact_rows),'render':{'camera':CAMERA,'views':VIEWS,'closeup_center_m':[0,1.700,.082],'closeup_resolution':600,'closeup_pixels_per_meter':4500,'baseline_pixels':bp,'candidate_pixels':npix,'method':'Exact GLB triangles, smooth normals, material factor, bilinear embedded RGB; diffuse diagnostic, not PBR.'},'seconds':round(time.perf_counter()-start,3),'limits':['Authored modest tilt, not calibrated likeness or style approval.','Opaque corneal-shaped envelope with painted pupil/iris; no physical iris plane, transmission, tearline, blink or eye rig.','Sampled CPU rotation of actual float32 vertices, not animation; anterior skin only, no full-socket or continuous collision certification.','No oral structure, artist UV, full body/scalp/HairIR update, independent Agent, target-device or free entitlement certification.']};dump(out/'report.json',q);return q


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('glb','source','report','cage','out'):p.add_argument(name,type=Path)
    a=p.parse_args();q=run(a.glb,a.source,a.report,a.cage,a.out);print(json.dumps({k:q[k] for k in ('status','selected','selected_triangles','exact_total_samples','exact_min_gap_mm','exact_max_pose_min_gap_mm','seconds')},indent=2))

if __name__=='__main__':main()
