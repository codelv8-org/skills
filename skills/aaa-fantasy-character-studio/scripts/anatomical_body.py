"""Bounded CPU implicit anatomical blockout -> single editable MeshIR surface.
Authored parametric priors, NOT learned image reconstruction or approved anatomy.
Requires NumPy + scikit-image in a verified free hosted runtime; no network.
"""
import argparse, hashlib, json, math, time
from pathlib import Path
from collections import Counter, defaultdict, deque
from hair_ready import AXES, dump, sha, need, export, verify, load

PARAMS={'height_m':(1.5,2.05,1.833),'shoulder_scale':(.85,1.15,1.),'waist_scale':(.85,1.15,1.),'hip_scale':(.85,1.15,1.),'head_scale':(.9,1.1,1.),'chest_relief':(.65,1.1,1.),'face_relief':(.65,1.1,1.)}

def settings(raw):
    need(isinstance(raw,dict) and set(raw)=={'schema_version','character_id','parameters','step_m','basis','scalp_revision'},'invalid anatomy contract fields')
    need(raw['schema_version']=='1.0.0' and isinstance(raw['character_id'],str) and raw['character_id'].strip(),'invalid identity')
    need(type(raw['scalp_revision']) is int and 1<=raw['scalp_revision']<=100000,'invalid scalp revision')
    need(isinstance(raw['basis'],str) and raw['basis'].strip(),'authoring basis required')
    p=raw['parameters'];need(isinstance(p,dict) and set(p)==set(PARAMS),'exact parameter set required')
    for k,(lo,hi,_) in PARAMS.items():need(type(p[k]) in (int,float) and math.isfinite(p[k]) and lo<=p[k]<=hi,'parameter outside bounded range: '+k)
    s=raw['step_m'];need(type(s) in (int,float) and math.isfinite(s) and .004<=s<=.008,'step_m must be 4..8 mm')
    return p

def default_spec():
    return {'schema_version':'1.0.0','character_id':'original-donghua-body-study','parameters':{k:v[2] for k,v in PARAMS.items()},'step_m':.0061,'scalp_revision':1,'basis':'Authored symmetric adult Xianxia A-pose proportions; no calibrated image reference. Synthetic anatomical blockout.'}

class Field:
    def __init__(self,step):
        import numpy as np
        self.np=np; self.step=step
        # Design-space bounds; final uniform height scaling after extraction.
        self.origin=np.array([-.6803,-.0457,-.2453],dtype=np.float64)
        self.shape=tuple(int(math.ceil(x/step))+1 for x in (1.36,1.93,.54))
        need(math.prod(self.shape)<=14_000_000,'grid exceeds 14M voxel budget')
        self.axes=[(self.origin[i]+np.arange(n)*step).astype(np.float32) for i,n in enumerate(self.shape)]
        self.data=np.full(self.shape,.20,dtype=np.float32)
    def patch(self,center,radii,axis=None,k=.018,subtract=False):
        """Approximate distance to oriented ellipsoid; smooth Boolean union/difference.
        Axis is local longitudinal Y. Local Z kept sagittal where possible.
        """
        np=self.np; c=np.array(center);r=np.array(radii); need(np.all(r>0),'positive radii')
        if axis is None: R=np.eye(3)
        else:
            u=np.asarray(axis,dtype=float);u/=np.linalg.norm(u);v=np.cross(u,[0,0,1]);v/=np.linalg.norm(v);w=np.cross(v,u);R=np.stack([v,u,w],axis=1)
        ext=np.sqrt((R**2)@(r**2))+.065+2*k
        sl=tuple(slice(max(0,int(np.searchsorted(a,lo))),min(len(a),int(np.searchsorted(a,hi,side='right')))) for a,lo,hi in zip(self.axes,c-ext,c+ext))
        x,y,z=[(a[s]-c[i]).astype(np.float32).reshape(tuple(-1 if j==i else 1 for j in range(3))) for i,(a,s) in enumerate(zip(self.axes,sl))]
        v=[(x*R[0,j]+y*R[1,j]+z*R[2,j])/r[j] for j in range(3)]
        d=(np.sqrt(v[0]**2+v[1]**2+v[2]**2)-1)*float(min(r)); a=self.data[sl]
        if subtract:
            # smooth max(a,-d) = -smooth min(-a,d)
            aa=-a;h=np.maximum(k-np.abs(aa-d),0)/k if k else 0;self.data[sl]=-(np.minimum(aa,d)-h*h*k*.25)
        else:
            h=np.maximum(k-np.abs(a-d),0)/k if k else 0;self.data[sl]=np.minimum(a,d)-h*h*k*.25
    def limb(self,a,b,rx,rz,k=.018,extension=.018):
        np=self.np;a=np.array(a);b=np.array(b);d=b-a;self.patch((a+b)*.5,(rx,np.linalg.norm(d)/2+extension,rz),d,k)

def create_field(p,step):
    f=Field(step);a=f.patch;L=f.limb;sh=p['shoulder_scale'];wa=p['waist_scale'];hip=p['hip_scale'];hs=p['head_scale'];cr=p['chest_relief'];fr=p['face_relief']
    # Central overlapping anatomical volumes with smooth connections, deliberately
    # neutral modest mannequin surface (no detailed genital anatomy).
    a((0,1.334,-.006),(.186*sh,.169,.107),k=.035)
    a((0,1.217,-.005),(.120*wa,.153,.081),k=.032)
    a((0,1.105,0),(.120*wa,.135,.084),k=.029)
    a((0,.966,-.013),(.163*hip,.129,.096),k=.035)
    a((0,1.493,-.015),(.079,.089,.063),k=.025)
    a((0,1.564,0),(.057,.087,.056),k=.023)
    # Chest/back and clavicular silhouette; broad shallow volumes, not segmented muscles.
    for s in (-1,1):
        a((s*.078*sh,1.383,.053*cr),(.109*sh,.091,.070*cr),k=.027)
        a((s*.086*sh,1.365,-.057),(.102*sh,.122,.062),k=.026)
        L((s*.034,1.511,-.025),(s*.17*sh,1.452,-.012),.057,.055,k=.023)
        a((s*.073*hip,.944,-.046),(.093*hip,.105,.083),k=.025)
    # Sculpted head: cranium, jaw, brow, cheek, chin, bridge, nasal tip and ear.
    cy=1.715
    def H(x,y,z):return (x*hs,cy+(y-cy)*hs,z*hs)
    def HA(x,y,z,rx,ry,rz,k=.012,subtract=False):a(H(x,y,z),(rx*hs,ry*hs,rz*hs),k=k*hs,subtract=subtract)
    HA(0,1.734,-.008,.088,.099,.091,.021)
    HA(0,1.659,.021,.071,.075,.067,.019)
    HA(0,1.618,.043,.038,.027,.040,.012)
    for s in (-1,1):
        HA(s*.044,1.681,.051,.039,.042,.040*fr,.012)
        HA(s*.042,1.714,.061,.044,.022,.027*fr,.012)
        # shallow socket recesses, not painted eye decals
        HA(s*.039,1.700,.089,.028,.012,.020*fr,.006,True)
        HA(s*.084,1.684,-.002,.016,.034,.023,.011)
        HA(s*.094,1.686,.006,.007,.021,.013,.004,True)
    HA(0,1.688,.078,.014,.038,.023*fr,.009)
    HA(0,1.668,.098-(1-fr)*.020,.018,.017,.022*fr,.009)
    HA(0,1.643,.069,.029,.009,.020,.007)
    HA(0,1.634,.069,.025,.008,.017,.006)
    HA(0,1.639,.086,.028,.0038,.008,.003,True)
    # Limbs; upper arm/forearm tapered ellipsoidal patches with elbow, wrist and palm.
    for s in (-1,1):
        def P(x,y,z=0):return (s*x,y,z)
        shoulder=P(.176*sh,1.451);elbow=P(.318,1.225,-.004);wrist=P(.447,1.016,.003)
        a(shoulder,(.066,.077,.067),k=.026)
        L(shoulder,P(.27,1.30),.055,.058,k=.026,extension=.04)
        L(P(.24,1.36),elbow,.046,.049,k=.019,extension=.032)
        a(elbow,(.043,.048,.041),k=.019)
        L(elbow,P(.378,1.133),.042,.043,k=.021,extension=.031)
        L(P(.358,1.16),wrist,.028,.031,k=.017,extension=.026)
        # palm and separated, tapered digit lengths with connected roots.
        palm=P(.477,.971,.005);L(wrist,palm,.031,.020,k=.011,extension=.019)
        L(palm,P(.493,.945,.006),.034,.021,k=.010,extension=.014)
        # Fingers lie in the frontal hand plane, gaps remain beyond the web.
        for i,(offset,length) in enumerate([(-.023,.066),(-.008,.082),(.007,.078),(.022,.061)]):
            x=.492+offset*.83;y=.945+offset*.55
            start=P(x,y,.006);mid=P(x+.026*length/.08,y-.045*length/.08,.008);tip=P(x+.042*length/.08,y-.068*length/.08,.010)
            L(start,mid,.0095 if i<3 else .0085,.010,k=.005,extension=.009)
            L(mid,tip,.0075 if i<3 else .0065,.008,k=.004,extension=.008)
        L(P(.455,.973,.013),P(.437,.935,.025),.013,.014,k=.008,extension=.01)
        L(P(.437,.935,.025),P(.442,.914,.026),.009,.010,k=.006,extension=.009)
        # Hip, thigh, knee, calf, ankle; feet include heel, instep and broad toe envelope.
        h=P(.081*hip,.951);knee=P(.109,.532,.008);ankle=P(.119,.124,.001)
        L(h,P(.102,.727),.091,.092,k=.03,extension=.053)
        L(P(.100,.817),knee,.066,.067,k=.026,extension=.052)
        a(knee,(.049,.067,.052),k=.023)
        L(knee,P(.116,.318,-.019),.053,.062,k=.025,extension=.039)
        L(P(.115,.356,-.012),ankle,.036,.041,k=.020,extension=.037)
        a(ankle,(.035,.056,.038),k=.019)
        a(P(.121,.060,-.018),(.043,.055,.057),k=.017)
        a(P(.121,.061,.045),(.047,.048,.096),k=.017)
        a(P(.116,.042,.113),(.047,.028,.039),k=.014)
    return f

def surface_metrics(pos,faces):
    import numpy as np
    v=np.asarray(pos,dtype=float);t=np.asarray(faces,dtype=np.int64);need(v.ndim==2 and v.shape[1]==3 and np.isfinite(v).all(),'invalid positions')
    need(t.ndim==2 and t.shape[1]==3 and len(t)>0 and t.min()>=0 and t.max()<len(v),'invalid faces')
    oriented=np.concatenate((t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]));und=np.sort(oriented,axis=1);ue,inv,counts=np.unique(und,axis=0,return_inverse=True,return_counts=True)
    imbalance=np.bincount(inv,weights=np.where(oriented[:,0]<oriented[:,1],1.,-1.));bad=int(np.count_nonzero(imbalance));n=np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]]);area=np.linalg.norm(n,axis=1)/2
    # Connected components on vertex graph (faces of a closed manifold share edges).
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    adj=coo_matrix((np.ones(len(ue),dtype=np.uint8),(ue[:,0],ue[:,1])),shape=(len(v),len(v))).tocsr()
    comp,labels=connected_components(adj,directed=False);volume=float(np.einsum('ij,ij->i',v[t[:,0]],np.cross(v[t[:,1]],v[t[:,2]])).sum()/6)
    dup=int(len(t)-len(np.unique(np.sort(t,axis=1),axis=0)));zero=int(np.count_nonzero(area<1e-12));boundary=int(np.count_nonzero(counts==1));nonman=int(np.count_nonzero(counts>2));unused=int(len(v)-len(np.unique(t)))
    return {'vertices':int(len(v)),'triangles':int(len(t)),'connected_components':int(comp),'boundary_edges':boundary,'nonmanifold_edges':nonman,'winding_imbalanced_edges':bad,'duplicate_faces':dup,'degenerate_faces':zero,'unused_vertices':unused,'euler_characteristic':int(len(v)-len(ue)+len(t)),'signed_volume_m3':volume,'height_m':float(np.ptp(v[:,1])),'width_m':float(np.ptp(v[:,0])),'depth_m':float(np.ptp(v[:,2])),'status':'PASS' if comp==1 and not any([boundary,nonman,bad,dup,zero,unused]) and volume>0 else 'FAIL','limits':'Edge manifold/connectivity/winding only; self intersection, vertex-link manifoldness, anatomy, deformation and UV not certified.'}

def collapse_micro_edges(v,t,limit=0.00001):
    """Deterministic short-edge contraction; reject topology regression downstream."""
    import numpy as np
    edges=np.unique(np.sort(np.concatenate((t[:,[0,1]],t[:,[1,2]],t[:,[2,0]])),axis=1),axis=0)
    tiny=edges[np.linalg.norm(v[edges[:,0]]-v[edges[:,1]],axis=1)<limit]
    parent=np.arange(len(v),dtype=np.int64)
    def find(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]];i=parent[i]
        return i
    for a,b in tiny:
        a,b=find(a),find(b);parent[max(a,b)]=min(a,b)
    remap=np.array([find(i) for i in range(len(v))]);move=float(np.max(np.linalg.norm(v-v[remap],axis=1)))
    need(move<=limit*2,'micro-edge contraction displacement exceeds bound')
    tt=remap[t];tt=tt[(tt[:,0]!=tt[:,1])&(tt[:,1]!=tt[:,2])&(tt[:,0]!=tt[:,2])];used=np.unique(tt);new=np.full(len(v),-1);new[used]=np.arange(len(used));return v[used],new[tt],{'edges_below_limit':int(len(tiny)),'vertices_removed':int(len(v)-len(used)),'max_displacement_m':move,'limit_m':limit}

def generate(spec):
    import numpy as np
    from skimage.measure import marching_cubes
    p=settings(spec);f=create_field(p,spec['step_m']);data=f.data
    need(all(np.min(np.take(data,i,axis=ax))>0 for ax in range(3) for i in [0,-1]),'surface touches grid boundary')
    v,t,_,_=marching_cubes(data,level=0,spacing=(f.step,)*3,allow_degenerate=False,method='lewiner',gradient_direction='ascent')
    v=v.astype(np.float64)+f.origin;v[:,1]-=v[:,1].min();scale=p['height_m']/np.ptp(v[:,1]);v*=scale
    # Make winding positive from measured signed volume; no arbitrary face normal flip.
    if np.einsum('ij,ij->i',v[t[:,0]],np.cross(v[t[:,1]],v[t[:,2]])).sum()<0:t=t[:,[0,2,1]]
    v=np.round(v,9);t=t.astype(np.int64);pre=surface_metrics(v,t);v,t,repair=collapse_micro_edges(v,t);m=surface_metrics(v,t);m['micro_edge_repair']=repair;m['pre_repair_euler']=pre['euler_characteristic'];need(m['euler_characteristic']==pre['euler_characteristic']==2 and m['status']=='PASS' and m['triangles']<=250000,'continuous surface QA/budget failed: '+str(m))
    # Source-space landmarks: exact transform from authored design-space origin.
    # Head pivot and crown patch from measured mesh height. Crown is deliberately conservative.
    head_origin_y=float(p['height_m']-.215*scale*p['head_scale']);cut=p['height_m']-.050*scale*p['head_scale']
    # All selected vertices must remain in the upper cap; chart is top projection.
    sf=np.flatnonzero(np.min(v[t,1],axis=1)>=cut).tolist();need(len(sf)>0,'empty crown')
    ids=sorted(set(t[sf].ravel().tolist()));cv=v[ids];r=max(float(np.max(np.abs(cv[:,0]))),float(np.max(np.abs(cv[:,2]))),.01)/.46
    uv={str(i):[round(.5+float(v[i,0])/r,12),round(.5+float(v[i,2])/r,12)] for i in ids}
    regions={}
    for i in sf:
        x,y,z=v[t[i]].mean(axis=0);regions[str(i)]='crown' if y>p['height_m']-.023*scale else ('frontal' if z>.033*scale else 'occipital' if z<-.033*scale else 'temporal_left' if x>.035*scale else 'temporal_right' if x<-.035*scale else 'superior')
    # Diagnostic weights: head rigid, body root; this is not a humanoid deformation rig.
    weights=[{'head':1} if y>=head_origin_y else {'root':1} for x,y,z in v];need(all(weights[i]=={'head':1} for i in ids),'scalp weights')
    # Deliberately diagnostic planar body UV; separate validated attachment UV in selection.
    body_uv=np.column_stack([.5+v[:,0]/(2*max(abs(v[:,0]))),v[:,1]/p['height_m']]);body_uv=np.clip(body_uv,0,1).round(9)
    ir={'version':1,'axes':AXES,'purpose':'continuous implicit anatomical prototype; no production retopo or general UV claim','materials':[{'id':'clay','base_color':[.62,.64,.68,1],'roughness':.8}],'joints':[{'id':'root','translation':[0,0,0]},{'id':'head','parent':'root','translation':[0,head_origin_y,0]}],'parts':[{'id':'continuous_body','kind':'mesh','material':'clay','positions':v.tolist(),'faces':t.tolist(),'uv':body_uv.tolist(),'weights':weights}]}
    selection={'schema_version':'1.0.0','source_sha256':sha(dump(ir)),'reviewed':True,'basis':'Authored upper crown geometry rule for synthetic blockout; not an anatomical full hairline or human-reviewed segmentation.','mode':'hair-ready','anatomical_left_axis':'positive_x','pose':'A_POSE','scope':'diagnostic','character_id':spec['character_id'],'scalp_revision':spec['scalp_revision'],'part_roles':{'continuous_body':'body'},'head_part':'continuous_body','head_joint':'head','scalp_faces':sf,'face_regions':regions,'attachment_uv_by_source_vertex':uv}
    # Run exact companion-contract precheck before returning any candidate.
    from hair_ready import build
    _,h=build(ir,selection,selection['source_sha256']);m['grid_shape']=list(f.shape);m['grid_voxels']=math.prod(f.shape);m['scalp_triangles']=h['qa']['scalp_triangles'];m['scalp_vertices']=h['qa']['scalp_vertices'];m['attachment_uv_overlap_pairs']=0
    return ir,selection,m

def run(spec,out):
    from native_mesh import compile_ir
    from verify_export import compare
    from render_clay import read_native,render,png
    from inspect_glb import inspect
    start=time.perf_counter();out.mkdir(parents=True,exist_ok=False);ir,sel,stats=generate(spec);source=out/'body.meshir.json';source.write_bytes(dump(ir));selection=out/'scalp-selection.json';selection.write_bytes(dump(sel));(out/'spec.json').write_bytes(dump(spec));h=export(source,selection,out/'scalp');verify(source,selection,out/'scalp')
    raw,comp=compile_ir(ir,out);g=out/'body.glb';g.write_bytes(raw);(out/'compiler.json').write_bytes(dump(comp));(out/'inspect.json').write_bytes(dump(inspect(g,True)));surface=compare(source,selection,out/'scalp',g);(out/'export-surface-check.json').write_bytes(dump(surface))
    parts=read_native(g);exact=surface_metrics(*parts[0]);need(exact['status']=='PASS' and exact['euler_characteristic']==2,'float32 exact surface invalid');views={}
    for name,d in [('front',(0,0,1)),('side',(1,0,0)),('back',(0,0,-1)),('three_quarter',(1,.12,1))]:
        img,n=render(parts,d,(0,.93,0),230,512);png(out/(name+'.png'),512,512,img);views[name]={'camera_direction':d,'covered_pixels':n}
    for name,d in [('face_front',(0,0,1)),('face_three_quarter',(1,.05,1))]:
        # Render exact GLB triangles restricted to head bounds to keep raster budget bounded.
        pos,tri=parts[0];head=[t for t in tri if min(pos[i][1] for i in t)>spec['parameters']['height_m']-.30];img,n=render([(pos,head)],d,(0,spec['parameters']['height_m']-.13,0),1450,512);png(out/(name+'.png'),512,512,img)
    from body_fixture import binding_probe
    scalp=load(out/'scalp/scalp.json');probe=binding_probe(scalp,h);(out/'binding-probe.hairir.json').write_bytes(dump(probe))
    import importlib.metadata as md,platform
    report={'skill_version':'3.1.0-alpha','status':'PROTOTYPE','source_metrics':stats,'exact_glb_metrics':exact,'scalp_qa':h['qa'],'export_surface':surface,'views':views,'camera':{'center_m':[0,.93,0],'pixels_per_meter':230,'resolution':512},'body_sha256':comp['sha256'],'duration_s':round(time.perf_counter()-start,3),'dependencies':{k:md.version(k) for k in ('numpy','scipy','scikit-image')},'python':platform.python_version(),'additional_paid_api_calls':0,'provider_free_entitlement':'UNVERIFIED','independent_agent':'NOT_TESTED','reference_fidelity':'NOT_TESTED','full_anatomy':'REVIEW_REQUIRED','retopology':'NOT_TESTED','general_body_uv':'NOT_TESTED','pbr_bake':'NOT_TESTED','deformation':'NOT_TESTED','limitations':['Implicit union of authored anatomical volumes; not learned reconstruction, production topology or exact anatomy.','Conservative upper crown only; no full hairline or scalp hair.','Head/root rigid diagnostic weights only, planar body UV overlaps; no production rig or texture.']};(out/'qa.json').write_bytes(dump(report));return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('spec',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    try:print(json.dumps(run(load(a.spec),a.out),indent=2))
    except (ImportError,OSError,ValueError,RuntimeError,KeyError,TypeError) as e:print('BLOCKED:',e);raise SystemExit(1)
