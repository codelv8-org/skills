"""Region-limited scalp appearance and native material trials; never alter hair geometry."""
import argparse,json,time,heapq
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
import hair_ir as hi
import regional_groom as rg

BASE='373808a316610c8d1b80546774e0b96af79a2913e4c813fabe5e206cbcd86ee2'
SCALP='dce6eb734011a60de61839163e671412318594fb5035b5621a4a0e9770ae49ef'
CACHE='dce5628438047ae7941db9cbd83d8cc6ab620cef46e8f898fd8b9dfb9c031429'
FIT={'front':(1,0,0,False),'hero':(1,145,18,False)}
AUDIT={'side-motion':(7,90,0,True),'front-motion':(19,0,0,True)}
TRIALS={'soft-cap':(.55,'baseline'),'deep-cap':(.85,'baseline'),'strand-variation':(.85,'variation'),'melanin-control':(.85,'melanin'),'ior125-variation':(.85,'ior125'),'stylized-shadow-lift':(.85,'lift')}


def require(ok,msg):
    if not ok:raise ValueError(msg)


def cap_field(v,f,approved,fade=.012):
    """Zero at vertices incident to any disallowed face; smoothstep metric edge distance."""
    v=np.asarray(v,float);f=np.asarray(f);approved=np.asarray(approved)
    require(v.ndim==2 and v.shape[1]==3 and np.isfinite(v).all() and f.ndim==2 and f.shape[1]==3 and f.dtype.kind in 'iu' and len(f)>0 and f.min()>=0 and f.max()<len(v) and approved.shape==(len(f),) and approved.dtype==bool and approved.any() and (~approved).any() and .002<=fade<=.04,'invalid cap contract')
    outside=np.zeros(len(v),bool);outside[f[~approved].ravel()]=True
    graph=[{} for _ in v]
    for a,b,c in f:
        for i,j in ((a,b),(b,c),(c,a)):
            w=float(np.linalg.norm(v[i]-v[j]));require(w>1e-9,'degenerate edge');graph[i][j]=w;graph[j][i]=w
    d=np.full(len(v),np.inf);d[outside]=0;h=[(0.,int(i)) for i in np.flatnonzero(outside)];heapq.heapify(h)
    while h:
        x,i=heapq.heappop(h)
        if x>d[i]:continue
        for j,w in graph[i].items():
            y=x+w
            if y<d[j]:d[j]=y;heapq.heappush(h,(y,j))
    require(np.isfinite(d).all(),'disconnected cap');t=np.clip(d/fade,0,1);weights=(t*t*(3-2*t)).astype(np.float32);require(np.all(weights[f[~approved]]==0) and weights.max()>0,'mask leaks or empty')
    return weights,{'approved_faces':int(approved.sum()),'excluded_faces':int((~approved).sum()),'weighted_vertices':int((weights>0).sum()),'fully_weighted_vertices':int((weights==1).sum()),'excluded_vertex_max':float(weights[f[~approved]].max()),'fade_m':fade}


def measure(base,candidate,mask):
    require(base.shape==candidate.shape==mask.shape and base.ndim==3 and base.shape[-1]==3 and base.dtype==candidate.dtype==mask.dtype==np.uint8,'paired RGB contract')
    red,green,blue=np.moveaxis(mask,-1,0);scalp=(green>=245)&(blue<=8);cap=scalp&(red>=16);face=scalp&(red<=1);hair=(blue>=245)&(red<=8)&(green<=8);require(hair.sum()>=256,'insufficient hair mask');l=np.array([.2126,.7152,.0722]);a=base@l;b=candidate@l
    def stats(x):return np.percentile(x,[10,50,90]).tolist()
    return {'cap_pixels':int(cap.sum()),'zero_weight_scalp_pixels':int(face.sum()),'hair_pixels':int(hair.sum()),'cap_mean_drop':float(np.mean((a-b)[cap])) if cap.sum()>=32 else None,'zero_weight_mean_abs_delta':float(np.mean(abs(a-b)[face])) if face.sum()>=32 else None,'zero_weight_p95_abs_delta':float(np.percentile(abs(a-b)[face],95)) if face.sum()>=32 else None,'hair_baseline':stats(a[hair]),'hair_candidate':stats(b[hair])}


def gate(rows):
    cap=[r['cap_mean_drop'] for r in rows if r['cap_mean_drop'] is not None];face=[r for r in rows if r['zero_weight_mean_abs_delta'] is not None];ok=bool(cap and face and min(cap)>=5 and np.mean(cap)>=10 and all(r['zero_weight_mean_abs_delta']<=3 and r['zero_weight_p95_abs_delta']<=8 for r in face))
    for r in rows:
        a,b=r['hair_baseline'],r['hair_candidate'];ok=ok and b[0]>=max(5,.5*a[0]) and b[1]>=.65*a[1] and b[2]<=a[2]+12 and b[2]-b[0]>=.6*(a[2]-a[0])
    return bool(ok)


def choose(trials):
    require(set(trials)==set(TRIALS),'fixed candidate list');best=None;score=-1
    for name in TRIALS:
        rows=trials[name];require(set(rows)==set(FIT),'fit only');v=list(rows.values());s=[r['cap_mean_drop'] for r in v if r['cap_mean_drop'] is not None]
        if gate(v) and np.mean(s)>score:best=name;score=float(np.mean(s))
    return best


def run(source,scalp,cache,out):
    import bpy
    from mathutils import Vector
    start=time.perf_counter();source=Path(source).resolve();out=Path(out).resolve();require(hi.digest(source)==BASE and hi.digest(scalp)==SCALP and hi.digest(cache)==CACHE,'exact retained source required');out.mkdir(parents=True,exist_ok=False);sc=hi.load(scalp);v=np.array(sc['vertices_m']);f=np.array(sc['triangles']);approved=rg.labels((v[f].mean(1)-rg.CENTER)/rg.AXES)>=0;weights,field=cap_field(v,f,approved);np.savez_compressed(out/'cap-field.npz',weight=weights,approved_faces=approved);data=np.load(cache,allow_pickle=False);frames=data['dense_m'];poses=data['head_matrices'];r32=data['radius_m'];require(frames.shape==(25,6144,36,3),'invalid cache')
    def load():
        bpy.ops.wm.open_mainfile(filepath=str(source),use_scripts=False);s=bpy.context.scene;h=bpy.data.objects['HalfUpRenderLayer'];skin=bpy.data.objects['VerifiedScalp'];require(len(h.data.curves)==6144 and h.data.surface==skin and len(skin.data.vertices)==len(v),'native source mismatch');return s,h,skin
    def read(c,k,prop,dim,dtype):
        a=c.attributes[k].data;w=np.empty(len(a)*dim,dtype);a.foreach_get(prop,w);return w
    s,h,skin=load();attrs={k:(prop,dim,dtype,read(h.data,k,prop,dim,dtype)) for k,prop,dim,dtype in [('radius','value',1,np.float32),('surface_uv_coordinate','vector',2,np.float32),('tie_knot_index','value',1,np.int32),('source_guide_index','value',1,np.int32)]};vv=np.empty(v.size,np.float32);skin.data.vertices.foreach_get('co',vv);require(np.array_equal(vv,v.astype(np.float32).ravel()) and np.array_equal(np.array([p.vertices[:] for p in skin.data.polygons]),f),'scalp topology mismatch')
    def field_attr(skin):
        a=skin.data.attributes.new('approved_root_pigment','FLOAT','POINT');a.data.foreach_set('value',weights)
    def configure(h,skin,name):
        if name=='baseline':return
        strength,mode=TRIALS[name];field_attr(skin);mt=skin.data.materials[0].copy();skin.data.materials[0]=mt;n=mt.node_tree.nodes;l=mt.node_tree.links;bs=next(x for x in n if x.bl_idname=='ShaderNodeBsdfPrincipled');col=tuple(bs.inputs['Base Color'].default_value);a=n.new('ShaderNodeAttribute');a.attribute_name='approved_root_pigment';mult=n.new('ShaderNodeMath');mult.operation='MULTIPLY';mult.inputs[1].default_value=strength;mix=n.new('ShaderNodeMixRGB');mix.blend_type='MIX';mix.inputs[1].default_value=col;mix.inputs[2].default_value=(.012,.009,.007,1);l.new(a.outputs['Fac'],mult.inputs[0]);l.new(mult.outputs[0],mix.inputs[0]);l.new(mix.outputs[0],bs.inputs['Base Color']);mt.name='Feathered approved scalp pigment'
        bs=next(x for x in h.data.materials[0].node_tree.nodes if x.bl_idname=='ShaderNodeBsdfHairPrincipled');tree=h.data.materials[0].node_tree
        if mode in ('variation','ior125','lift'):
            # Direct color does not expose Random Color in this pinned runtime.
            # Drive explicit per-curve variance and longitudinal color using actual Hair Info sockets.
            info=tree.nodes.new('ShaderNodeHairInfo');ramp=tree.nodes.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].color=(.00024,.00012,.000064,1);ramp.color_ramp.elements[1].color=(.0006,.00032,.00016,1);tree.links.new(info.outputs['Intercept'],ramp.inputs['Fac']);factor=tree.nodes.new('ShaderNodeMath');factor.operation='MULTIPLY_ADD';factor.inputs[1].default_value=.20;factor.inputs[2].default_value=.90;tree.links.new(info.outputs['Random'],factor.inputs[0]);tint=tree.nodes.new('ShaderNodeMixRGB');tint.blend_type='MULTIPLY';tint.inputs[0].default_value=1.;tree.links.new(ramp.outputs['Color'],tint.inputs[1]);tree.links.new(factor.outputs[0],tint.inputs[2]);tree.links.new(tint.outputs[0],bs.inputs['Color']);rough=tree.nodes.new('ShaderNodeMath');rough.operation='MULTIPLY_ADD';rough.inputs[1].default_value=.10;rough.inputs[2].default_value=.37;tree.links.new(info.outputs['Random'],rough.inputs[0]);tree.links.new(rough.outputs[0],bs.inputs['Roughness'])
            if mode=='ior125':bs.inputs['IOR'].default_value=1.25
            if mode=='lift':
                # Explicitly nonphysical artistic shadow-floor control, not a measured BRDF.
                em=tree.nodes.new('ShaderNodeEmission');em.inputs['Color'].default_value=(.018,.012,.008,1);em.inputs['Strength'].default_value=.12;add=tree.nodes.new('ShaderNodeAddShader');o=next(x for x in tree.nodes if x.bl_idname=='ShaderNodeOutputMaterial');tree.links.new(bs.outputs[0],add.inputs[0]);tree.links.new(em.outputs[0],add.inputs[1]);tree.links.new(add.outputs[0],o.inputs['Surface'])
        elif mode=='melanin':
            bs.model='CHIANG';bs.parametrization='MELANIN';bs.inputs['Melanin'].default_value=.95;bs.inputs['Melanin Redness'].default_value=.05;bs.inputs['IOR'].default_value=1.55;bs.inputs['Roughness'].default_value=.45;bs.inputs['Radial Roughness'].default_value=.45
            for key,value in [('Random Color',.08),('Random Roughness',.12)]:
                if key in bs.inputs:bs.inputs[key].default_value=value
    def setup(s,key,mask):
        frame,a,b,alt=key;s.frame_set(frame);a,b=np.radians([a,b]);cam=s.camera;center=Vector((0,.025,.04));cam.location=center+Vector((np.sin(a)*np.cos(b),-np.cos(a)*np.cos(b),np.sin(b)))*.7;cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();s.render.resolution_x=512;s.render.resolution_y=512;s.render.resolution_percentage=100;s.render.image_settings.color_mode='RGB';s.render.image_settings.file_format='PNG';s.cycles.samples=16;s.cycles.use_denoising=not mask
        if alt:
            for name,mult in [('Key',.55),('Rim',1.45),('Fill',1.4)]:bpy.data.objects[name].data.energy*=mult
    def mask_material(h,skin,s):
        field_attr(skin)
        for obj,is_hair in [(h,True),(skin,False)]:
            mat=bpy.data.materials.new('QA mask');mat.use_nodes=True;n=mat.node_tree.nodes;n.clear();l=mat.node_tree.links;e=n.new('ShaderNodeEmission');o=n.new('ShaderNodeOutputMaterial');l.new(e.outputs[0],o.inputs['Surface']);e.inputs['Color'].default_value=(0,0,1,1)
            if not is_hair:
                a=n.new('ShaderNodeAttribute');a.attribute_name='approved_root_pigment';c=n.new('ShaderNodeCombineColor');c.mode='RGB';c.inputs[1].default_value=1;l.new(a.outputs['Fac'],c.inputs[0]);l.new(c.outputs[0],e.inputs['Color'])
            obj.data.materials.clear();obj.data.materials.append(mat)
        s.world.node_tree.nodes.get('Background').inputs[0].default_value=(0,0,0,1);s.view_settings.view_transform='Standard';s.view_settings.look='None';s.view_settings.exposure=0;s.view_settings.gamma=1;s.render.film_transparent=False
    def render(name,views,mask=False):
        folder=out/name;folder.mkdir(exist_ok=True)
        for label,key in views.items():
            s,h,skin=load();setup(s,key,mask)
            if mask:mask_material(h,skin,s)
            else:configure(h,skin,name)
            s.render.filepath=str(folder/(label+'.png'));bpy.ops.render.render(write_still=True)
        return folder
    def rgb(path):
        with Image.open(path) as im:return np.array(im.convert('RGB'))
    masks=render('mask',{**FIT,**AUDIT},True);baseline=render('baseline',{**FIT,**AUDIT});trials={}
    def evaluate(folder,views):return {k:measure(rgb(baseline/(k+'.png')),rgb(folder/(k+'.png')),rgb(masks/(k+'.png'))) for k in views}
    for name in TRIALS:trials[name]=evaluate(render(name,FIT),FIT)
    chosen=choose(trials);audit=evaluate(render(chosen,AUDIT),AUDIT) if chosen else {};passed=bool(chosen and gate(list(audit.values())));selected=chosen if passed else 'baseline';final=out/'selected';final.mkdir();s,h,skin=load();configure(h,skin,selected);s.frame_set(1);path=final/'animated-half-up.blend';bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True);bpy.ops.wm.open_mainfile(filepath=str(path),use_scripts=False);s=bpy.context.scene;h=bpy.data.objects['HalfUpRenderLayer'];skin=bpy.data.objects['VerifiedScalp'];err=0.;worlderr=0.
    if passed:require(np.array_equal(read(skin.data,'approved_root_pigment','value',1,np.float32),weights),'field readback changed')
    for i in range(25):
        s.frame_set(i+1);dep=bpy.context.evaluated_depsgraph_get();he=h.evaluated_get(dep);c=he.data;a=read(c,'position','vector',3,np.float32).reshape(6144,36,3);err=max(err,float(np.max(np.linalg.norm(a.astype(float)-frames[i],axis=-1))));require(c.surface.name==skin.name and len(c.curves)==6144 and all(np.array_equal(read(c,k,prop,dim,dtype),w) for k,(prop,dim,dtype,w) in attrs.items()),'native geometry/attributes changed');mat=np.array(he.matrix_world);worlderr=max(worlderr,float(np.max(abs(mat[:3]-poses[i]))))
    require(err<1e-6 and worlderr<1e-6,'playback geometry changed');sheet=Image.new('RGB',(4*260+24,2*284+48),(16,23,35));draw=ImageDraw.Draw(sheet);draw.text((8,8),'Actual native render | identical geometry and poses | scalp appearance only',fill='white');draw.text((8,25),'Top baseline / bottom selected; audit uses alternate light rig and motion',fill=(180,195,210))
    for i,name in enumerate(('baseline',selected)):
        for j,k in enumerate({**FIT,**AUDIT}):
            x=8+j*264;y=45+i*284;sheet.paste(Image.open(out/name/(k+'.png')).convert('RGB').resize((252,252),Image.Resampling.LANCZOS),(x,y));draw.text((x,y+255),name+' / '+k,fill='white')
    sheet.save(out/'comparison.webp',quality=92);report={'scope':'art-directed feathered scalp pigment and hair material; unchanged geometry, coverage and collision; not measured physical shader, scalp reconstruction or likeness','decision':'ACCEPT_SCOPED_APPEARANCE' if passed else 'ROLLBACK','visual_gate':'REVIEW_REQUIRED','source_sha256':BASE,'scalp_sha256':SCALP,'cache_sha256':CACHE,'field':field,'field_sha256':hi.digest(out/'cap-field.npz'),'trials':trials,'parameters':TRIALS,'training_choice':chosen or 'baseline','holdout':audit,'selected':selected,'frames_verified':25,'curves':6144,'points':221184,'max_local_error_m':err,'max_matrix_error':worlderr,'attributes_exact':True,'blend_sha256':hi.digest(path),'blend_bytes':path.stat().st_size,'comparison_sha256':hi.digest(out/'comparison.webp'),'blender':bpy.app.version_string,'elapsed_s':round(time.perf_counter()-start,3)};hi.dump(out/'report.json',report);return report

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('source');a.add_argument('scalp');a.add_argument('cache');a.add_argument('out');q=a.parse_args();print(json.dumps(run(q.source,q.scalp,q.cache,q.out),indent=2))
