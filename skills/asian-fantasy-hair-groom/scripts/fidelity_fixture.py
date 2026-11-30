"""Actual GLB coupon: fixed outline, raised ridges, different internal flow. NOT a hairstyle."""
import argparse, hashlib, json, platform, time
from pathlib import Path
import numpy as np
import trimesh
from PIL import Image, ImageDraw
from fidelity import compare, accept, calibrate


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def coupon(angle_deg, path):
    # Face-centred metre-space panel and real raised ridges, clipped before panel edge.
    a = np.deg2rad(angle_deg)
    d = np.array([np.cos(a), np.sin(a)])
    n = np.array([-d[1], d[0]])
    vertices = [[-.085,-.085,0],[.085,-.085,0],[.085,.085,0],[-.085,.085,0]]
    faces = [[0,1,2],[0,2,3]]
    colors = [[75,75,75,255]]*4
    for offset in np.arange(-.09,.091,.008):
        t = np.linspace(-.12,.12,241)
        xy = t[:,None]*d+offset*n
        valid = (np.abs(xy)<.073).all(axis=1)
        if valid.sum()<2: continue
        start,end=xy[valid][[0,-1]]
        k=len(vertices)
        for pt in (start,end):
            for w,z,col in ((-.002, .0001,95),(0,.0012,230),(.002,.0001,115)):
                vertices.append([*(pt+w*n),z]);colors.append([col,col,col,255])
        faces.extend([[k,k+3,k+4],[k,k+4,k+1],[k+1,k+4,k+5],[k+1,k+5,k+2]])
    mesh=trimesh.Trimesh(vertices=vertices,faces=faces,vertex_colors=colors,process=False)
    mesh.export(path)
    return len(mesh.faces)


def render(path, tilt_deg, size=320):
    # Exact reimported triangles, orthographic, depth-tested flat material diagnostic.
    m=trimesh.load(path,force='mesh',process=False)
    v=np.asarray(m.vertices);f=np.asarray(m.faces);c=np.asarray(m.visual.vertex_colors)[:,:3]
    a=np.deg2rad(tilt_deg);p=v@np.array([[1,0,0],[0,np.cos(a),-np.sin(a)],[0,np.sin(a),np.cos(a)]])
    p[:,:2]*=size/.23;p[:,0]+=size/2;p[:,1]=size/2-p[:,1]
    rgb=np.full((size,size,3),24,np.uint8);depth=np.full((size,size),-np.inf);mask=np.zeros((size,size),bool)
    for ix in f:
        q=p[ix];x0=max(0,int(np.floor(q[:,0].min())));x1=min(size,int(np.ceil(q[:,0].max()))+1)
        y0=max(0,int(np.floor(q[:,1].min())));y1=min(size,int(np.ceil(q[:,1].max()))+1)
        yy,xx=np.mgrid[y0:y1,x0:x1];xy=np.stack([xx+.5,yy+.5],-1)-q[0,:2]
        matrix=(q[1:,:2]-q[0,:2]).T
        if abs(np.linalg.det(matrix))<1e-10:continue
        bc=xy@np.linalg.inv(matrix).T;w=np.concatenate([1-bc.sum(-1,keepdims=True),bc],-1)
        z=w@q[:,2];d=depth[y0:y1,x0:x1];hit=(w>=-1e-8).all(-1)&(z>d)
        d[hit]=z[hit];rgb[y0:y1,x0:x1][hit]=np.clip(w[hit]@c[ix],0,255).astype(np.uint8);mask[y0:y1,x0:x1][hit]=True
    return rgb,mask,len(f)


def execute(out):
    start=time.perf_counter();out=Path(out);out.mkdir(parents=True,exist_ok=False)
    paths={k:out/(k+'.glb') for k in ('target','baseline','refined')}
    # Independent authored test scenarios; no claim that refinement solver generated this change.
    for k,a in [('target',90),('baseline',0),('refined',90)]:coupon(a,paths[k])
    result={'target':{},'baseline':{},'refined':{}};tiles=[]
    for name,tilt in [('front',0),('oblique',25)]:
        renders={k:render(p,tilt) for k,p in paths.items()};a,ma,_=renders['target'];yy,xx=np.mgrid[:320,:320]
        # Named coupon ROIs exercise the regional guard; not anatomical labels.
        rois={'upper_patch':yy<160,'edge_patch':xx<120}
        for k,(b,mb,n) in renders.items():
            result[k][name]=compare(a,b,ma,mb,rois,matched_appearance=True)
            Image.fromarray(b).save(out/(name+'-'+k+'.png'));tiles.append((name,k,b))
            assert n>0
    decision,reason=accept(result['baseline'],result['baseline'],result['refined'])
    reverse=accept(result['refined'],result['refined'],result['baseline'])[0]
    report={'scope':'actual exact-reimport GLB coupon, not a hairstyle or matched v0.6/v0.7 benchmark',
      'runtime':{'python':platform.python_version(),'numpy':np.__version__,'trimesh':trimesh.__version__},
      'assets':{k:{'sha256':digest(p),'triangles':len(trimesh.load(p,force='mesh',process=False).faces)} for k,p in paths.items()},
      'views':result,'diagnostic_accept':decision,'reason':reason,'reverse_accept':reverse,'native_DCC':'NOT_TESTED','engine_runtime':'NOT_TESTED','real_reference':'NOT_TESTED','independent_agent':'NOT_TESTED','elapsed_seconds':round(time.perf_counter()-start,3)}
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    sheet=Image.new('RGB',(3*320,2*350),(16,20,28));draw=ImageDraw.Draw(sheet)
    for i,(name,k,b) in enumerate(tiles):
        x=i%3*320;y=i//3*350;sheet.paste(Image.fromarray(b),(x,y+30));draw.text((x+12,y+8),name+' / '+k,fill='white')
    sheet.save(out/'comparison.png')
    assert decision and not reverse
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output');a=p.parse_args();print(json.dumps(execute(a.output),indent=2))
