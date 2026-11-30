"""Reviewed strand master -> local swept swatches and budgeted textured ribbon LODs.
Actual fiber projection (not a DCC/PBR lighting bake). Coordinates: meters, head Z up.
"""
import argparse, math, time, json
from pathlib import Path
from collections import defaultdict
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
import hair_ir as hi
import native_strands as ns


def require(ok,msg):
    if not ok: raise ValueError(msg)


def load_master(folder, irpath, scalp_path):
    folder=Path(folder); ir=hi.load(irpath); hi.validate_ir(ir); require(hi.verify_bindings(ir,scalp_path)['status']=='PASS','verified HairIR roots required')
    report=hi.load(folder/'strand-report.json'); require(report['source_hairir_sha256']==hi.digest(irpath) and report['scalp_sha256']==hi.digest(scalp_path),'source hash mismatch'); require(report.get('glb_sha256')==hi.digest(folder/'strands.glb'),'source GLB hash mismatch')
    with np.load(folder/'strands.npz',allow_pickle=False) as data:
        p=np.asarray(data['points_m'],float); r=np.asarray(data['radius_m'],float)
    meta=hi.load(folder/'strand-bindings.json'); require(p.ndim==3 and p.shape[2]==3 and 2<=p.shape[1]<=128 and 0<len(p)<=40000 and r.shape==p.shape[:2] and len(meta)==len(p),'bad master shape');require(np.isfinite(p).all() and np.isfinite(r).all() and np.all(r>0) and np.all(np.linalg.norm(np.diff(p,axis=1),axis=2)>1e-9),'bad strand samples')
    require(len({m['id'] for m in meta})==len(meta),'duplicate strand IDs')
    guides={g['id']:g for g in ir['guides']}; require({m['guide_id'] for m in meta}==set(guides) and report.get('strand_count')==len(p),'master guide/strand inventory mismatch'); anchors={a['id']:a['position_m'] for a in ir['anchors']};sc=hi.load(scalp_path);v=np.asarray(sc['vertices_m']);f=np.asarray(sc['triangles']); roots=[]
    for i,m in enumerate(meta):
        require(m['guide_id'] in guides and m['region']==guides[m['guide_id']]['region'],'bad source region/guide'); b=m['root_binding']; g=guides[m['guide_id']]['root_binding'];require(b['kind']==g['kind'],'root kind changed')
        if b['kind']=='scalp_barycentric':
            bc=np.asarray(b['barycentric'],float); tr=b['triangle'];require(type(tr)==int and 0<=tr<len(f) and tr==g['triangle'] and bc.shape==(3,) and np.min(bc)>=-1e-8 and abs(bc.sum()-1)<1e-6,'invalid strand root binding');q=bc@v[f[tr]]
        elif b['kind']=='tie':
            require(b['anchor_id']==g['anchor_id'] and b['anchor_id'] in anchors,'bad tie');q=np.asarray(anchors[b['anchor_id']])
        else:raise ValueError('unverified strand root')
        roots.append(float(np.linalg.norm(p[i,0]-q)))
    require(max(roots)<1e-5,'strand root mismatch'); return ir,p,r,meta,max(roots)


def clusters(meta,split,mode='split_subclumps'):
    require(type(split)==int and 1<=split<=4,'invalid cluster split'); require(mode in ('split_subclumps','cross_project') and (mode!='cross_project' or split==2),'invalid projection mode/split'); d=defaultdict(list)
    for i,m in enumerate(meta):
        require(type(m['subclump'])==int and m['subclump']>=0,'bad subclump')
        for k in (range(split) if mode=='cross_project' else [m['subclump']%split]):d[(m['region'],m['guide_id'],k)].append(i)
    return sorted(d.items())


def frame_for(c,axis=None):
    t,w,b=ns.frames(c)
    if axis is not None:
        a=np.asarray(axis,float);a-=t[0]*np.dot(a,t[0]);
        if np.linalg.norm(a)>1e-8:
            a=ns.unit(a);cos=np.dot(a,w[0]);sin=np.dot(a,b[0]);w,b=w*cos+b*sin,-w*sin+b*cos
    return t,w,b


def fit_cluster(p,r,axis=None,quarter_turn=False):
    c=p.mean(axis=0);t,w,b=frame_for(c,axis);
    if quarter_turn:w,b=b,-w
    d=p-c[None];x=np.einsum('fni,ni->fn',d,w);z=np.einsum('fni,ni->fn',d,b)
    # Fit exact projected envelope, retaining a little margin for coverage filtering.
    width=np.maximum(.00015,2.12*np.max(np.abs(x)+r,axis=0)); u=np.r_[0,np.cumsum(np.linalg.norm(np.diff(c,axis=0),axis=1))];u/=u[-1]
    return c,w,b,width,u,x,z,r


def bake_swatch(fit,tw,th,ss=2):
    c,w,b,width,u,x,z,r=fit; H=th*ss;W=tw*ss
    # Image bottom = root (GLTF V=0), top=tip. Sample swept cross sections.
    v=1-(np.arange(H)+.5)/H; xx=(np.arange(W)+.5)/W-.5
    wd=np.interp(v,u,width);X=xx[None,:]*wd[:,None];depth=np.full((H,W),-np.inf); normals=np.zeros((H,W,3));base=np.zeros((H,W,3)); hit=np.zeros((H,W),bool)
    for i in range(len(x)):
        xi=np.interp(v,u,x[i]);zi=-np.interp(v,u,z[i]);ri=np.interp(v,u,r[i]);q=(X-xi[:,None])/ri[:,None]; inside=np.abs(q)<=1; nz=np.sqrt(np.maximum(0,1-q*q)); surface=zi[:,None]+ri[:,None]*nz
        take=inside & (surface>depth);depth[take]=surface[take];hit|=inside
        # Local swept-cylinder front normal. No physical light/AO is claimed.
        normals[:,:,0][take]=np.clip(q[take],-1,1);normals[:,:,2][take]=nz[take]
        rgb=np.array([182.,188.,207.])*(.92+.12*((i*37)%11)/10)
        for j in range(3):base[:,:,j][take]=rgb[j]
    cover=hit.reshape(th,ss,tw,ss).mean((1,3)); denom=np.maximum(cover,1e-8)
    rgb=base.reshape(th,ss,tw,ss,3).mean((1,3))/denom[:,:,None]; n=normals.reshape(th,ss,tw,ss,3).mean((1,3));ln=np.linalg.norm(n,axis=2,keepdims=True);n=n/np.maximum(ln,1e-8);n[cover==0]=[0,0,1];
    # Dilation fills RGB and normals into transparent pixels; alpha remains unchanged.
    if np.any(cover>0):
        indices=distance_transform_edt(cover==0,return_distances=False,return_indices=True);rgb=rgb[tuple(indices)];n=n[tuple(indices)]
    else:raise ValueError('empty strand swatch; increase resolution')
    rgba=np.dstack([np.clip(rgb,0,255),cover*255+.5]).astype(np.uint8);normal=np.round(np.clip(n*.5+.5,0,1)*255).astype(np.uint8)
    return rgba,normal,{'fiber_count':len(x),'mean_coverage':float(cover.mean()),'mask_coverage_0_35':float((cover>=.35).mean()),'width_m_min':float(width.min()),'width_m_max':float(width.max()),'depth_span_m_max':float(np.ptp(z,axis=0).max())}


def mip_metrics(alpha,cutoff=.35):
    a=np.asarray(alpha,np.uint8);base=float(np.mean(a>=cutoff*255));rows=[];im=Image.fromarray(a)
    while min(im.size)>=4:
        if rows:im=im.resize((max(1,im.width//2),max(1,im.height//2)),Image.Resampling.BOX)
        vals=np.asarray(im)/255;raw=float(np.mean(vals>=cutoff));# Offline per-tile scalar alpha test, not runtime mip injection.
        scales=np.linspace(.5,4,71);best=min(scales,key=lambda s:(abs(float(np.mean(np.minimum(1,vals*s)>=cutoff))-base),abs(s-1)))
        rows.append({'size':list(im.size),'raw_coverage':raw,'best_scale':float(best),'scaled_coverage':float(np.mean(np.minimum(1,vals*best)>=cutoff))});
        if min(im.size)<8:break
    return rows


def card_mesh(fit,rect,samples,cross=1,knots=None):
    c,w,b,width,u,*_=fit; s=np.linspace(0,1,samples) if knots is None else np.asarray(knots,float);require(s.ndim==1 and 2<=len(s)<=64 and s[0]==0 and s[-1]==1 and np.all(np.diff(s)>0),'invalid longitudinal knots');samples=len(s);center=np.column_stack([np.interp(s,u,c[:,i]) for i in range(3)]); axis=np.column_stack([np.interp(s,u,w[:,i]) for i in range(3)]);axis=ns.unit(axis);wd=np.interp(s,u,width);q=np.linspace(-.5,.5,cross+1); V=(center[:,None,:]+axis[:,None,:]*wd[:,None,None]*q[None,:,None]).reshape(-1,3)
    U=np.array([[rect[0]+(rect[2]-rect[0])*j/cross,rect[1]+(rect[3]-rect[1])*a] for a in s for j in range(cross+1)])
    F=[]
    for i in range(samples-1):
        for j in range(cross):
            k=i*(cross+1)+j;F.extend([(k,k+1,k+cross+2),(k,k+cross+2,k+cross+1)])
    return V,U,np.asarray(F,dtype=np.int64)


def export_mesh(meshparts,rgba,normal,mr,path,cutoff):
    import trimesh, struct
    V=[];UV=[];F=[];off=0
    for v,u,f in meshparts:V.append(v);UV.append(u);F.append(f+off);off+=len(v)
    V=np.concatenate(V);UV=np.concatenate(UV);F=np.concatenate(F);area=np.linalg.norm(np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]),axis=1);require(np.all(area>1e-15) and np.all((UV>=0)&(UV<=1)),'degenerate mesh or UV out of bounds')
    G=V[:,[0,2,1]].copy();G[:,2]*=-1;mesh=trimesh.Trimesh(vertices=G,faces=F,process=False)
    mat=trimesh.visual.material.PBRMaterial(name='strand_projected_mask',baseColorTexture=Image.fromarray(rgba),normalTexture=Image.fromarray(normal),metallicRoughnessTexture=Image.fromarray(mr),metallicFactor=1.,roughnessFactor=1.,alphaMode='MASK',alphaCutoff=cutoff,doubleSided=True)
    mesh.visual=trimesh.visual.texture.TextureVisuals(uv=UV,material=mat);Path(path).write_bytes(mesh.export(file_type='glb',include_normals=True));raw=Path(path).read_bytes();ln=struct.unpack_from('<I',raw,12)[0];doc=json.loads(raw[20:20+ln]);m=doc['materials'][0];require(m.get('alphaMode')=='MASK' and m.get('doubleSided') is True and 'baseColorTexture'in m.get('pbrMetallicRoughness',{}) and 'normalTexture' in m,'GLB material missing')
    re=trimesh.load(path,force='mesh',process=False);require(len(re.vertices)==len(G) and np.array_equal(re.faces,F) and np.max(np.abs(re.vertices-G))<1e-6,'reimport geometry mismatch');require(re.visual.kind=='texture' and np.max(np.abs(re.visual.uv-UV))<1e-6,'reimport UV mismatch');require(np.array_equal(np.asarray(re.visual.material.normalTexture.convert('RGB')),normal) and np.array_equal(np.asarray(re.visual.material.metallicRoughnessTexture.convert('RGB')),mr),'reimport normal/roughness mismatch');img=np.asarray(re.visual.material.baseColorTexture.convert('RGBA'));require(np.array_equal(img,rgba),'reimport alpha/color mismatch');return {'vertices':len(V),'triangles':len(F),'degenerate_triangles':0,'uv_bounds':'PASS','glb_reimport':'PASS','embedded_rgba_exact':True,'normal_map_embedded':True,'embedded_normal_mr_exact':True,'alpha_mode':m['alphaMode'],'alpha_cutoff':m.get('alphaCutoff'),'glb_sha256':hi.digest(path),'bytes':len(raw)}


def execute(irpath,scalp_path,master,output,settings):
    start=time.perf_counter();ir,p,r,meta,root_error=load_master(master,irpath,scalp_path);out=Path(output);require(not out.exists(),'output must not exist');require(settings.get('schema_version')=='0.5.0','bad settings version'); tw,th,pad,atlas_w,ss=[settings[k] for k in ('tile_width','tile_height','padding','atlas_width','supersample')];cutoff=settings['alpha_cutoff'];require(all(type(v)==int for v in (tw,th,pad,atlas_w,ss)) and 16<=tw<=128 and 32<=th<=256 and 2<=pad<=12 and atlas_w in (256,512,1024,2048,4096) and ss in (1,2,4) and .05<=cutoff<=.9,'invalid atlas settings'); mode=settings.get('projection_mode','split_subclumps');allocation=settings.get('segment_allocation','uniform');require(allocation in ('uniform','adaptive'),'invalid segment allocation');lods=settings['lods'];require(len(lods)==3 and [x['id'] for x in lods]==['LOD0','LOD1','LOD2'],'require three ordered LODs')
    csets={};keys=[];tri_counts=[]
    for lod in lods:
        split=lod['split'];n=lod['samples'];cross=lod['cross_segments'];budget=lod['triangle_budget'];require(type(n)==int and 3<=n<=64 and type(cross)==int and 1<=cross<=3 and type(budget)==int and budget>0,'invalid LOD settings'); groups=clusters(meta,split,mode);planned=len(groups)*2*(n-1)*cross;require(planned<=budget,'LOD triangle budget exceeded: '+lod['id']);tri_counts.append(planned);csets[split]=groups
    require(tri_counts[0]>tri_counts[1]>tri_counts[2],'LOD triangle counts must strictly decrease')
    for split,groups in sorted(csets.items()):keys.extend((split,*k) for k,_ in groups)
    sw=tw+2*pad;sh=th+2*pad;cols=atlas_w//sw;require(cols>0,'atlas width too small');rows=math.ceil(len(keys)/cols);ah=2**math.ceil(math.log2(rows*sh));require(ah<=4096,'atlas capacity exceeded; lower tile size or split explicitly');require(atlas_w*ah<=16_777_216,'atlas budget exceeded')
    out.mkdir(parents=True);rgba=np.zeros((ah,atlas_w,4),np.uint8);normal=np.zeros((ah,atlas_w,3),np.uint8);normal[:]=[128,128,255];mr=np.zeros((ah,atlas_w,3),np.uint8);mr[:]=[255,166,0];# R unused, G roughness authored constant, B metallic zero.
    groups={g['id']:g for g in ir['guides']}; entries={};items=[]
    for index,(split,*key_) in enumerate(keys):
        key=tuple(key_); idx=dict(csets[split])[key];g=groups[key[1]];fit=fit_cluster(p[idx],r[idx],g.get('card_profile',{}).get('width_axis'),quarter_turn=bool(key[-1]%2));color,norm,rep=bake_swatch(fit,tw,th,ss); x=(index%cols)*sw;y=(index//cols)*sh
        # Pad transparent RGB / normal by replicating edge, never replicate opacity.
        rgbpad=np.pad(color[:,:,:3],((pad,pad),(pad,pad),(0,0)),mode='edge');rgba[y:y+sh,x:x+sw,:3]=rgbpad;rgba[y+pad:y+pad+th,x+pad:x+pad+tw,3]=color[:,:,3];normal[y:y+sh,x:x+sw]=np.pad(norm,((pad,pad),(pad,pad),(0,0)),mode='edge')
        rect=[(x+pad+.5)/atlas_w,1-(y+pad+th-.5)/ah,(x+pad+tw-.5)/atlas_w,1-(y+pad+.5)/ah];items.append({'key':[split,*key],'rect_px':[x+pad,y+pad,tw,th],'uv_rect':rect,'fiber_ids':[meta[i]['id'] for i in idx],'orientation_quarter_turn':bool(key[-1]%2),'projection':rep,'mips':mip_metrics(color[:,:,3],cutoff)});entries[(split,*key)]=(fit,rect)
    Image.fromarray(rgba).save(out/'basecolor-alpha.png');Image.fromarray(rgba[:,:,3]).save(out/'alpha.png');Image.fromarray(normal).save(out/'normal.png');Image.fromarray(mr).save(out/'metallic-roughness.png');hi.dump(out/'atlas-manifest.json',{'schema_version':'0.5.0','scope':'swept cross-section front-surface projection of actual master centerlines and radii; not ray-traced DCC or AO bake','size_px':[atlas_w,ah],'padding_px':pad,'projection_mode':mode,'color_space':{'basecolor-alpha':'sRGB RGB, linear alpha','normal':'linear, +Y, local card frame approximation','metallic-roughness':'linear, authored G roughness 166/255, B metallic 0'},'alpha_cutoff':cutoff,'mips':'per-tile offline coverage measurement and candidate scaling only; not injected into GLB; cross-tile minification and engine QA untested','source_hashes':{k:hi.digest(Path(master)/k) for k in ('strands.npz','strand-bindings.json')},'swatches':items})
    reports=[]
    for lod in lods:
        split=lod['split'];parts=[];membership=[];rooterrs=[];alloc_report=None;knots=[None]*len(csets[split])
        if allocation=='adaptive':
            from adaptive_lod import allocate
            knots,alloc_report=allocate([entries[(split,*key)][0] for key,_ in csets[split]],lod['samples'])
        for (key,idx),ks in zip(csets[split],knots):
            fit,rect=entries[(split,*key)];v,u,f=card_mesh(fit,rect,lod['samples'],lod['cross_segments'],ks);parts.append((v,u,f));center=v[:lod['cross_segments']+1].mean(axis=0);rooterrs.append(float(np.linalg.norm(center-p[idx,0].mean(axis=0))));membership.append({'region':key[0],'guide_id':key[1],'subcluster':key[2],'source_fiber_count':len(idx),'first_vertex':sum(len(t[0]) for t in parts[:-1]),'first_triangle':sum(len(t[2]) for t in parts[:-1]),'triangle_count':len(f),**({'longitudinal_knots':ks.tolist()} if ks is not None else {})})
        q=export_mesh(parts,rgba,normal,mr,out/(lod['id']+'.glb'),cutoff);q.update({'id':lod['id'],'cards':len(parts),'triangle_budget':lod['triangle_budget'],'guides_preserved':len(set(x['guide_id'] for x in membership)),'regions_preserved':len(set(x['region'] for x in membership)),'source_fibers_covered':len({i for _,idx in csets[split] for i in idx}),'projected_fiber_instances':sum(x['source_fiber_count'] for x in membership),'max_card_center_root_error_m':max(rooterrs)});
        require(q['triangles']==len(csets[split])*2*(lod['samples']-1)*lod['cross_segments'] and q['triangles']<=lod['triangle_budget'],'allocation budget mismatch')
        if alloc_report is not None:q['adaptive_allocation']=alloc_report
        hi.dump(out/(lod['id']+'-bindings.json'),membership);reports.append(q)
    e={'skill_version':'0.5.0','status':'PASS_GEOMETRY_ATLAS_DIAGNOSTIC','scope':'strand-derived card fitting and projected swatches only','source_fibers':len(p),'projection_mode':mode,'guide_count':len(groups),'max_source_root_error_m':root_error,'atlas_size_px':[atlas_w,ah],'swatches':len(items),'offline_mip_max_raw_drift':max(abs(row['raw_coverage']-x['mips'][0]['raw_coverage']) for x in items for row in x['mips']),'offline_mip_max_scaled_drift':max(abs(row['scaled_coverage']-x['mips'][0]['raw_coverage']) for x in items for row in x['mips']),'mean_swatch_coverage':float(np.mean([x['projection']['mean_coverage'] for x in items])),'min_swatch_coverage':min(x['projection']['mean_coverage'] for x in items),'lods':reports,'source_npz_sha256':hi.digest(Path(master)/'strands.npz'),'normal_scope':'approximate swept front cylinder cross section; no tangent-space DCC bake or target shader QA','roughness':'authored constant, not baked','AO':'NOT_BAKED','runtime_mipmaps':'NOT_TESTED','engine_performance':'NOT_TESTED','visual_reference_match':'NOT_TESTED','elapsed_seconds':round(time.perf_counter()-start,3)};
    if allocation=='adaptive':e.update(skill_version='0.6.0',segment_allocation=allocation)
    hi.dump(out/'card-lod-report.json',e);return e

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('hairir');a.add_argument('scalp');a.add_argument('master');a.add_argument('settings');a.add_argument('output');x=a.parse_args();print(json.dumps(execute(x.hairir,x.scalp,x.master,x.output,hi.load(x.settings)),indent=2))
