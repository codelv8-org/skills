"""Head-only synthetic face repair experiment, not a full-body/scalp replacement.
Reconstruct the v3.1 authored head priors on a bounded high-resolution ROI;
compare an orbital, nasal and jaw refinement at identical cameras/grid.
No external assets, learned weights, or network. No reference likeness claim.
"""
import argparse, hashlib, json, time
from pathlib import Path
import numpy as np
from skimage.measure import marching_cubes
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from native_mesh import compile_ir
from render_clay import read_native, render, png

ORIGIN=np.array([-.122,1.49,-.122]); EXTENT=np.array([.244,.365,.264]); STEP=.0018
CAMERA={'center_m':[0,1.715,0.01],'pixels_per_meter':1500,'resolution':400}
VIEWS={'front':(0,0,1),'three_quarter':(1,.05,1),'side':(1,0,0),'back':(0,0,-1)}

class Field:
    def __init__(self,step=STEP):
        self.step=step; self.shape=tuple(np.ceil(EXTENT/step).astype(int)+1)
        if not .0015<=step<=.003 or np.prod(self.shape)>12_000_000: raise ValueError('ROI grid budget')
        self.axes=[(ORIGIN[i]+np.arange(n)*step).astype(np.float32) for i,n in enumerate(self.shape)]
        self.data=np.full(self.shape,.2,np.float32)
    def patch(self,c,r,k=.012,subtract=False):
        c=np.array(c); r=np.array(r); ext=r+.035+2*k
        sl=tuple(slice(max(0,np.searchsorted(a,lo)),min(len(a),np.searchsorted(a,hi,side='right'))) for a,lo,hi in zip(self.axes,c-ext,c+ext))
        q=[((a[s]-c[i])/r[i]).reshape(tuple(-1 if j==i else 1 for j in range(3))) for i,(a,s) in enumerate(zip(self.axes,sl))]
        d=(np.sqrt(sum(x*x for x in q))-1)*min(r); a=self.data[sl]; a=-a if subtract else a
        h=np.maximum(k-np.abs(a-d),0)/k if k else 0
        v=np.minimum(a,d)-h*h*k*.25; self.data[sl]=-v if subtract else v

def model(refined=False,step=STEP):
    f=Field(step); a=f.patch; fr=.77
    # Same selected v3.1 head priors (design space, not exact full-body geometry).
    # A common closed neck stump is added for this isolated ROI experiment.
    a((0,1.564,0),(.057,.066,.056),.019)
    a((0,1.734,-.008),(.088,.099,.091),.021)
    a((0,1.659,.021),(.071 if not refined else .067,.075,.067),.019)
    a((0,1.618,.043),(.038 if not refined else .033,.027,.040),.012)
    for s in (-1,1):
        a((s*.044,1.681,.051),(.039,.042,.034*fr if refined else .040*fr),.012)
        a((s*.042,1.714,.061),(.044,.022,.019*fr if refined else .027*fr),.012)
        a((s*.039,1.700,.089),(.028,.012,.020*fr),.006,True) if not refined else None
        a((s*.084,1.684,-.002),(.016,.034,.023),.011)
        a((s*.094,1.686,.006),(.007,.021,.013),.004,True)
    a((0,1.688,.078),(.010 if refined else .014,.038,.020*fr if refined else .023*fr),.009)
    a((0,1.668,.098-(1-fr)*.020),(.012,.012,.016*fr),.007) if refined else a((0,1.668,.098-(1-fr)*.020),(.018,.017,.022*fr),.009)
    a((0,1.643,.069),(.029,.009,.020),.007)
    a((0,1.634,.069),(.025,.008,.017),.006)
    a((0,1.639,.086),(.028,.0038,.008),.003,True) if not refined else None
    if refined:
        for s in (-1,1):
            # Anterior orbital aperture and brow/cheek transition; no eyelid rig.
            a((s*.040,1.701,.085),(.014,.0067,.020),.002,True)
            a((s*.0105,1.663,.089),(.008,.0065,.008),.005)
        a((0,1.689,.078),(.010,.027,.013),.008)
        a((0,1.670,.092),(.010,.010,.012),.007)
        a((0,1.645,.077),(.021,.006,.013),.004)
        a((0,1.635,.078),(.019,.006,.012),.003)
        a((0,1.640,.088),(.022,.002,.005),.0015,True)
    if any(np.min(np.take(f.data,i,axis=j))<=0 for j in range(3) for i in (0,-1)): raise ValueError('ROI boundary clipped')
    v,t,_,_=marching_cubes(f.data,0,spacing=(step,)*3,allow_degenerate=False)
    v=(v.astype(float)+ORIGIN).astype(np.float32);t=t.astype(np.int64)
    if signed_volume(v,t)<0:t=t[:,[0,2,1]]
    return collapse_micro_edges(v,t)

def collapse_micro_edges(v,t):
    edges=np.unique(np.sort(np.concatenate([t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]]),axis=1),axis=0)
    tiny=edges[np.linalg.norm(v[edges[:,0]]-v[edges[:,1]],axis=1)<.00001]
    parent=np.arange(len(v),dtype=np.int64)
    def root(i):
        while parent[i]!=i:i=parent[i]
        return i
    for i,j in tiny:
        i,j=root(i),root(j);parent[max(i,j)]=min(i,j)
    remap=np.array([root(i) for i in range(len(v))]); delta=np.linalg.norm(v-v[remap],axis=1).max()
    if delta>.00002:raise ValueError("micro edge repair displacement exceeds 20um")
    tt=remap[t]; tt=tt[(tt[:,0]!=tt[:,1])&(tt[:,1]!=tt[:,2])&(tt[:,0]!=tt[:,2])]
    used=np.unique(tt); idx=np.full(len(v),-1);idx[used]=np.arange(len(used));return v[used],idx[tt]

def signed_volume(v,t):
    v=v.astype(float);return float(np.einsum('ij,ij->i',v[t[:,0]],np.cross(v[t[:,1]],v[t[:,2]])).sum()/6)

def metrics(v,t):
    v=np.asarray(v); t=np.asarray(t)
    if v.ndim!=2 or v.shape[1]!=3 or not len(v) or not np.isfinite(v).all() or t.ndim!=2 or t.shape[1]!=3 or not len(t) or t.dtype.kind not in 'iu' or t.min()<0 or t.max()>=len(v):raise ValueError('invalid geometry')
    e=np.concatenate([t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]]); u,inv,c=np.unique(np.sort(e,axis=1),axis=0,return_inverse=True,return_counts=True)
    imb=np.bincount(inv,weights=np.where(e[:,0]<e[:,1],1,-1)); adj=coo_matrix((np.ones(len(u)),(u[:,0],u[:,1])),shape=(len(v),len(v)))
    components=connected_components(adj,directed=False,return_labels=False);area=np.linalg.norm(np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]]),axis=1)/2
    q={'vertices':len(v),'triangles':len(t),'components':int(components),'boundary_edges':int(np.sum(c==1)),'nonmanifold_edges':int(np.sum(c>2)),'winding_errors':int(np.count_nonzero(imb)),'degenerate_faces':int(np.sum(area<1e-12)),'duplicate_faces':int(len(t)-len(np.unique(np.sort(t,axis=1),axis=0))),'unused_vertices':int(len(v)-len(np.unique(t))),'euler':int(len(v)-len(u)+len(t)),'volume_m3':signed_volume(v,t)}
    q['status']='PASS' if components==1 and q['euler']==2 and q['volume_m3']>0 and not any(q[k] for k in ['boundary_edges','nonmanifold_edges','winding_errors','degenerate_faces','duplicate_faces','unused_vertices']) else 'FAIL'
    return q

def globe(s):
    # Closed latitude-longitude globe; no duplicated pole or seam vertices.
    c=np.array([s*.040,1.701,.067]); r=.014; n=32; m=16
    v=[c+[0,r,0]]
    for j in range(1,m):
        th=np.pi*j/m
        for i in range(n):
            ph=2*np.pi*i/n;v.append(c+r*np.array([np.sin(th)*np.cos(ph),np.cos(th),np.sin(th)*np.sin(ph)]))
    v.append(c+[0,-r,0]);t=[]
    for i in range(n):t.append([0,1+i,1+(i+1)%n])
    for j in range(m-2):
        for i in range(n):
            a=1+j*n+i;b=1+j*n+(i+1)%n;c0=a+n;d=b+n;t.extend([[a,c0,b],[b,c0,d]])
    for i in range(n):t.append([len(v)-1,1+(m-2)*n+(i+1)%n,1+(m-2)*n+i])
    v=np.array(v,np.float32);t=np.array(t,np.int64)
    if signed_volume(v,t)<0:t=t[:,[0,2,1]]
    return v,t

def part(name,v,t,material):
    uv=np.clip(np.column_stack([.5+v[:,0]/.244,(v[:,1]-1.49)/.365]),0,1)
    return {'id':name,'kind':'mesh','material':material,'positions':v.tolist(),'faces':t.tolist(),'uv':uv.tolist()}

def run(out,step=STEP):
    start=time.perf_counter();out.mkdir(parents=True,exist_ok=False);results={}
    for name,refined in [('prior_roi',False),('refined_roi',True)]:
        d=out/name;d.mkdir();v,t=model(refined,step);q=metrics(v,t)
        if q['status']!='PASS':raise ValueError(f'{name}: {q}')
        parts=[part('head_roi',v,t,'clay')]; eye_metrics=[]
        if refined:
            for s in (-1,1):
                ev,et=globe(s);eq=metrics(ev,et)
                if eq['status']!='PASS':raise ValueError(f'eye: {eq}')
                eye_metrics.append(eq);parts.append(part('eye_L' if s>0 else 'eye_R',ev,et,'eye'))
        ir={'version':1,'axes':{'handedness':'right','up':'Y','forward':'+Z','units':'meters'},'purpose':'synthetic isolated head ROI; no full-body or anatomical acceptance','materials':[{'id':'clay','base_color':[.62,.64,.68,1],'roughness':.8},{'id':'eye','base_color':[.78,.79,.8,1],'roughness':.3}],'joints':[],'parts':parts}
        # Use the skill's exact canonical axes contract.
        from hair_ready import AXES
        ir['axes']=AXES
        source=d/'head.meshir.json';source.write_text(json.dumps(ir,separators=(',',':'))+'\n');raw,_=compile_ir(ir,d);g=d/'head.glb';g.write_bytes(raw)
        exact=read_native(g);exact_q=[metrics(np.array(p,np.float32),np.array(f,np.int64)) for p,f in exact]
        if any(x['status']!='PASS' for x in exact_q):raise ValueError(f'exact GLB topology: {exact_q}')
        for view,cam in VIEWS.items():
            img,_=render(exact,cam,CAMERA['center_m'],CAMERA['pixels_per_meter'],CAMERA['resolution']);png(d/(view+'.png'),CAMERA['resolution'],CAMERA['resolution'],img)
        results[name]={'skin':q,'eyes':eye_metrics,'exact_glb':exact_q,'sha256':hashlib.sha256(raw).hexdigest(),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest()}
    report={'status':'TOPOLOGY_DIAGNOSTIC_PASS','visual_acceptance':'REVIEW_REQUIRED','reference_fidelity':'NOT_TESTED','anatomy':'REVIEW_REQUIRED','production':'BLOCKED','scope':'Same-grid reconstruction of selected v3.1 head prior vs authored refinement; not exact prior GLB nor full-body version comparison. No scalp/hair/rig/UV or intersection approval.','camera':CAMERA,'views':VIEWS,'grid_step_m':step,'candidates':results,'seconds':round(time.perf_counter()-start,3),'compiler_sha256':hashlib.sha256(Path(compile_ir.__code__.co_filename).read_bytes()).hexdigest(),'renderer_sha256':hashlib.sha256(Path(render.__code__.co_filename).read_bytes()).hexdigest(),'additional_paid_api_calls':0,'free_entitlement':'UNVERIFIED','independent_agent':'NOT_TESTED'}
    from PIL import Image,ImageDraw
    size=CAMERA['resolution'];sheet=Image.new('RGB',(size*4,(size+32)*2+54),(26,32,42));draw=ImageDraw.Draw(sheet)
    draw.text((12,8),'Actual GLB clay | synthetic head ROI, not exact full-body version comparison',fill='white')
    draw.text((12,28),'Locked grid and cameras | no reference / anatomy acceptance',fill=(185,199,214))
    for j,name in enumerate(results):
        for i,view in enumerate(VIEWS):
            y=54+j*(size+32);sheet.paste(Image.open(out/name/(view+'.png')).convert('RGB'),(i*size,y));draw.text((i*size+8,y+size+8),name+' / '+view,fill='white')
    sheet.save(out/'comparison.jpg',quality=92)
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('out',type=Path);p.add_argument('--step',type=float,default=STEP);a=p.parse_args();print(json.dumps(run(a.out,a.step),indent=2))
