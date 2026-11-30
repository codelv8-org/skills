"""Authored landmark skeleton, graph-smoothed skin weights, exact native GLB LBS QA.
No auto anatomical correspondence, IK, facial/finger rig, or collision certification.
"""
import json,struct
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.sparse import coo_matrix
from hair_ready import need,sha


def landmark_rig(spec,head_origin):
    p=spec['parameters'];h=p['height_m']/1.833;sh=p['shoulder_scale'];hip=p['hip_scale'];joints=[];world={};segments={}
    def add(name,parent,xyz,end=None,scaled=True):
        pos=np.asarray(xyz,float)*(h if scaled else 1);off=pos-world[parent] if parent else pos
        joints.append({'id':name,'parent':parent,'translation':off.tolist()});world[name]=pos
        if end is not None:segments[name]=(pos,np.asarray(end,float)*h)
    add('root',None,(0,0,0));add('pelvis','root',(0,.98,-.01),(0,1.12,-.01));add('spine','pelvis',(0,1.12,-.01),(0,1.30,-.01));add('chest','spine',(0,1.30,-.01),(0,1.50,-.01));add('neck','chest',(0,1.50,-.005),(0,1.61,0));add('head','neck',head_origin,scaled=False);segments['head']=(world['head'],np.array([0,1.82*h,0]))
    for sign,label in ((1,'L'),(-1,'R')):
        def q(x,y,z=0):return (sign*x,y,z)
        add('clavicle_'+label,'chest',q(.055,1.46),q(.176*sh,1.451))
        add('upperarm_'+label,'clavicle_'+label,q(.176*sh,1.451),q(.318,1.225,-.004))
        add('forearm_'+label,'upperarm_'+label,q(.318,1.225,-.004),q(.447,1.016,.003))
        add('hand_'+label,'forearm_'+label,q(.447,1.016,.003),q(.527,.895,.009))
        add('thigh_'+label,'pelvis',q(.081*hip,.951),q(.109,.532,.008))
        add('shin_'+label,'thigh_'+label,q(.109,.532,.008),q(.119,.124,.001))
        add('foot_'+label,'shin_'+label,q(.119,.124,.001),q(.116,.045,.14))
    return joints,world,segments


def skin_weights(v,t,joints,segments,head_origin,scalp_indices):
    names=[j['id'] for j in joints];n=len(v);dist=np.full((n,len(names)),1e3);h=max(v[:,1])/1.833;x=v[:,0]/h;y=v[:,1]/h
    for name,(a,b) in segments.items():
        delta=b-a;k=np.clip((v-a)@delta/(delta@delta),0,1);d=np.linalg.norm(v-(a+k[:,None]*delta),axis=1)
        # Anatomical side and branch separation: forbid opposite limb weights,
        # and forbid arm/leg cross-talk even when fingers approach thighs.
        if name.endswith(('_L','_R')):
            sign=1 if name.endswith('_L') else -1
            allow=x*sign>=-.015
            if name.startswith(('clavicle','upperarm','forearm','hand')):allow&=(y>=.81)&(y<=1.59)&(np.abs(x)>=.08)
            else:allow&=(y<=1.10)&(np.abs(x)<.245)
            d=np.where(allow,d,1e3)
        else:d=np.where((np.abs(x)<=.245)|(y>1.55),d,1e3)
        dist[:,names.index(name)]=d
    need(np.all(dist.min(axis=1)<100),'landmark regions leave unassigned vertex')
    # distance to segment soft assignment with compact support; graph smoothing
    # is performed on the welded topology before UV seams are duplicated.
    nearest=dist.min(axis=1);w=np.exp(-((dist-nearest[:,None])/(.027*h))**2);w[dist>100]=0;w/=w.sum(axis=1,keepdims=True)
    edges=np.unique(np.sort(np.concatenate((t[:,[0,1]],t[:,[1,2]],t[:,[2,0]])),axis=1),axis=0);r=np.concatenate((edges[:,0],edges[:,1]));c=np.concatenate((edges[:,1],edges[:,0]));a=coo_matrix((np.ones(len(r)),(r,c)),shape=(n,n)).tocsr();degree=np.asarray(a.sum(axis=1)).ravel();need(np.all(degree>0),'unreferenced weight vertex')
    rigid=(v[:,1]>=head_origin[1]+.028*h);rigid[np.asarray(scalp_indices,dtype=int)]=True;head=names.index('head');w[rigid]=0;w[rigid,head]=1
    for _ in range(10):
        w=.52*w+.48*(a@w)/degree[:,None];w[dist>100]=0;w[rigid]=0;w[rigid,head]=1;w/=w.sum(axis=1,keepdims=True)
    rank=np.argsort(-w,axis=1,kind='stable')[:,:4];values=np.take_along_axis(w,rank,axis=1);values[values<1e-6]=0;values/=values.sum(axis=1,keepdims=True)
    need(np.isfinite(values).all() and np.allclose(values.sum(axis=1),1,atol=1e-10),'invalid weights')
    result=[{names[int(k)]:float(a) for k,a in zip(ii,ww) if a>0} for ii,ww in zip(rank,values)]
    need(all(result[i]=={'head':1.} for i in scalp_indices),'scalp weights not rigid')
    return result,{'vertices':n,'joints':len(names),'max_influences':max(map(len,result)),'max_weight_sum_error':float(np.max(np.abs(values.sum(axis=1)-1))),'rigid_head_vertices':int(rigid.sum()),'scalp_rigid_vertices':len(scalp_indices),'method':'authored landmarks + region-limited segment weights + welded graph smoothing; no individual finger/facial bones'}


def clips():
    # Discrete test motions with repeatable endpoint; not mocap or gameplay cycles.
    poses={'head_turn':{'head':(0,40,0)},'arm_flex':{'upperarm_L':(0,0,22),'forearm_L':(-65,0,0),'upperarm_R':(0,0,-15),'forearm_R':(-45,0,0)},'leg_step':{'thigh_L':(-25,0,0),'shin_L':(40,0,0),'foot_L':(-10,0,0),'thigh_R':(10,0,0),'shin_R':(12,0,0)},'torso_turn':{'spine':(0,12,0),'chest':(0,12,0),'head':(0,-20,0)}}
    return [{'name':name,'tracks':[{'joint':j,'path':'rotation','times':[0,.5,1],'values':[[0,0,0,1],Rotation.from_euler('xyz',e,degrees=True).as_quat().tolist(),[0,0,0,1]]} for j,e in pose.items()]} for name,pose in poses.items()]


def read_exact(path):
    raw=path.read_bytes();need(len(raw)<=128*1024*1024,'GLB size bound');magic,ver,total=struct.unpack_from('<4sII',raw);need((magic,ver,total)==(b'glTF',2,len(raw)),'GLB header invalid');n,tag=struct.unpack_from('<I4s',raw,12);need(tag==b'JSON','JSON chunk missing');d=json.loads(raw[20:20+n]);nb,tag=struct.unpack_from('<I4s',raw,20+n);data=raw[28+n:];need(tag==b'BIN\x00' and nb==len(data),'BIN invalid')
    need(d['asset']['generator'].startswith('AAA Fantasy Character Studio native kernel'),'native kernel GLB only')
    def acc(i):
        a=d['accessors'][i];b=d['bufferViews'][a['bufferView']];need(b['buffer']==0 and 'byteStride' not in b and 'sparse' not in a,'unsupported accessor');dt={5126:'<f4',5125:'<u4',5123:'<u2'}[a['componentType']];k={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']];off=b.get('byteOffset',0)+a.get('byteOffset',0);size=a['count']*k*np.dtype(dt).itemsize;need(0<=off<=len(data)-size and off+size<=b.get('byteOffset',0)+b['byteLength'],'accessor out of range');return np.frombuffer(data,dtype=dt,count=a['count']*k,offset=off).reshape(-1,k).copy()
    nodes=[(i,n) for i,n in enumerate(d['nodes']) if 'mesh' in n];need(len(nodes)==1,'single body runtime expected');_,node=nodes[0];p=d['meshes'][node['mesh']]['primitives'][0];a=p['attributes'];skin=d['skins'][node['skin']];joints=skin['joints'];names=[d['nodes'][i]['name'] for i in joints];parents={child:i for i,n in enumerate(d['nodes']) for child in n.get('children',[])};parent=[joints.index(parents[i]) if i in parents else -1 for i in joints];need(all(p<i for i,p in enumerate(parent)),'joint order unsupported');translations=np.array([d['nodes'][i].get('translation',[0,0,0]) for i in joints],float);inv=acc(skin['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1).astype(float)
    v=acc(a['POSITION']).astype(float);t=acc(p['indices']).reshape(-1,3).astype(int);w=acc(a['WEIGHTS_0']).astype(float);ji=acc(a['JOINTS_0']).astype(int);need(np.all((ji>=0)&(ji<len(names))) and np.all(w>=0) and np.max(np.abs(w.sum(axis=1)-1))<1e-6,'invalid exact exported weights');need(t.min()>=0 and t.max()<len(v),'bad exact indices')
    tracks={}
    for clip in d.get('animations',[]):
        a={}
        for ch in clip['channels']:
            s=clip['samplers'][ch['sampler']];target=ch['target'];need(target['path']=='rotation' and s['interpolation']=='LINEAR','only rotation test clips supported');a[joints.index(target['node'])]=(acc(s['input']).ravel(),acc(s['output']))
        tracks[clip['name']]=a
    return {'vertices':v,'triangles':t,'uv':acc(p['attributes']['TEXCOORD_0']).astype(float),'normal':acc(p['attributes']['NORMAL']).astype(float),'tangent':acc(p['attributes']['TANGENT']).astype(float) if 'TANGENT' in p['attributes'] else None,'weights':w,'joint_indices':ji,'names':names,'parents':parent,'translations':translations,'inverse_bind':inv,'tracks':tracks,'sha256':sha(raw),'document':d,'data':data}


def evaluate(decoded,clip=None,time=0):
    from scipy.spatial.transform import Slerp
    rot=np.repeat(np.eye(3)[None,:,:],len(decoded['names']),axis=0)
    if clip is not None:
        for i,(times,quats) in decoded['tracks'][clip].items():rot[i]=Slerp(times,Rotation.from_quat(quats))(np.clip(time,times[0],times[-1])).as_matrix()
    world=[]
    for i,(r,t,p) in enumerate(zip(rot,decoded['translations'],decoded['parents'])):
        m=np.eye(4);m[:3,:3]=r;m[:3,3]=t;world.append(world[p]@m if p>=0 else m)
    world=np.asarray(world);trans=world@decoded['inverse_bind'];v=decoded['vertices'];hv=np.column_stack((v,np.ones(len(v))));ji=decoded['joint_indices'];w=decoded['weights'];p=np.zeros_like(v)
    for k in range(4):p+=np.einsum('nij,nj->ni',trans[ji[:,k]],hv)[:,:3]*w[:,k,None]
    return p,world,trans


def pose_metrics(rest,posed,t):
    a=np.linalg.norm(np.cross(rest[t[:,1]]-rest[t[:,0]],rest[t[:,2]]-rest[t[:,0]]),axis=1);b=np.linalg.norm(np.cross(posed[t[:,1]]-posed[t[:,0]],posed[t[:,2]]-posed[t[:,0]]),axis=1);need(np.all(a>1e-12),'invalid rest triangle');ratio=b/a;edges=np.unique(np.sort(np.concatenate((t[:,[0,1]],t[:,[1,2]],t[:,[2,0]])),axis=1),axis=0);r=np.linalg.norm(posed[edges[:,0]]-posed[edges[:,1]],axis=1)/np.linalg.norm(rest[edges[:,0]]-rest[edges[:,1]],axis=1)
    return {'area_ratio_p01_p50_p99':np.percentile(ratio,[1,50,99]).tolist(),'edge_ratio_p01_p50_p99':np.percentile(r,[1,50,99]).tolist(),'min_area_ratio':float(ratio.min()),'max_area_ratio':float(ratio.max()),'collapsed_faces':int(np.count_nonzero(b<1e-12)),'extreme_area_faces':int(np.count_nonzero((ratio<.25)|(ratio>4))), 'max_displacement_m':float(np.linalg.norm(posed-rest,axis=1).max())}


def continuous_weights(v,t,joints,segments,head_origin,scalp_indices):
    """Continuous landmark-zone blend. No hard nearest-segment switches.
    Intended only for the bundled symmetric A-pose design family.
    """
    names=[j['id'] for j in joints];h=max(v[:,1])/1.833;x,y,z=(v/h).T;ax=np.abs(x);w=np.zeros((len(v),len(names)))
    def ramp(q,a,b):
        t=np.clip((q-a)/(b-a),0,1);return t*t*(3-2*t)
    def set_(name,value):w[:,names.index(name)]+=value
    # Independent monotone transitions; non-overlapping adjacent blend intervals.
    a=ramp(y,1.035,1.185);b=ramp(y,1.225,1.375);c=ramp(y,1.44,1.53);d=ramp(y,head_origin[1]/h-.055,head_origin[1]/h+.025)
    arm_boundary=np.interp(y,[.8,1.05,1.23,1.38,1.49,1.58],[.27,.265,.225,.165,.145,.17]);arm=ramp(ax,arm_boundary-.04,arm_boundary+.055)*ramp(y,.79,.84)*(1-ramp(y,1.51,1.59));leg=(1-ramp(y,.885,1.025))*(1-ramp(ax,.205,.26));leg*=1-arm;torso=1-arm-leg
    set_('pelvis',torso*(1-a));set_('spine',torso*a*(1-b));set_('chest',torso*b*(1-c));set_('neck',torso*c*(1-d));set_('head',torso*d)
    # For arms, use x-based shoulder transition and y-based elbow/wrist transitions.
    cl=ramp(ax,.125,.235);el=1-ramp(y,1.145,1.305);wr=1-ramp(y,.965,1.067)
    # Left/right leg weights fade only near central pelvic junction.
    side=ramp(x,-.035,.035);kn=1-ramp(y,.455,.61);ank=1-ramp(y,.085,.167)
    for label,s in (('L',side),('R',1-side)):
        aarm=arm*s;ll=leg*s
        set_('clavicle_'+label,aarm*(1-cl));set_('upperarm_'+label,aarm*cl*(1-el));set_('forearm_'+label,aarm*el*(1-wr));set_('hand_'+label,aarm*wr)
        set_('thigh_'+label,ll*(1-kn));set_('shin_'+label,ll*kn*(1-ank));set_('foot_'+label,ll*ank)
    need(np.all(w.sum(axis=1)>0),'unassigned zone');w/=w.sum(axis=1,keepdims=True)
    # Head patch is strictly inside the analytic rigid zone; never force an
    # isolated discontinuity at crown vertices.
    hi=names.index('head');need(np.all(w[np.asarray(scalp_indices),hi]>1-1e-12),'scalp outside continuous rigid head zone')
    w[w<1e-9]=0;rank=np.argsort(-w,axis=1,kind='stable')[:,:4];vals=np.take_along_axis(w,rank,axis=1);discard=1-vals.sum(axis=1);need(np.max(discard)<.025,'more than four significant influences');vals/=vals.sum(axis=1,keepdims=True);result=[{names[int(k)]:float(a) for k,a in zip(ii,ww) if a>0} for ii,ww in zip(rank,vals)]
    need(all(result[i]=={'head':1.} for i in scalp_indices),'scalp weights not rigid')
    return result,{'vertices':len(v),'joints':len(names),'max_influences':max(map(len,result)),'max_weight_sum_error':float(np.max(np.abs(vals.sum(axis=1)-1))),'max_discarded_weight':float(np.max(discard)),'rigid_head_vertices':int(np.count_nonzero(w[:,hi]>1-1e-12)),'scalp_rigid_vertices':len(scalp_indices),'method':'continuous smoothstep landmark zones, bounded four-influence blend; no individual finger/facial bones'}
