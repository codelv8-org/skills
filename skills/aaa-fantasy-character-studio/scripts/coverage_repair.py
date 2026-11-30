"""Bounded, authored synthetic scalp-coverage maintenance; no reference likeness.
Use the exact v3.4.1 body and companion. Preserve long guides and rebind short base
layer only to the existing scalp revision. Compare fixed cameras and reject regressions.
"""
import argparse, copy, json, shutil
from pathlib import Path
import numpy as np
from PIL import Image
from hair_ready import load,dump,sha,need
from assemble_character import read_master,binding_record,file_hashes,run_companion,git_blob
from assembly_fixture import smooth
from strand_assembly_fixture import unit,spherical
from surface_atlas import vtk_mesh
from render_masked import parts_from_glb,unit as render_unit
from visual_gap_qa import VIEWS,CENTER,SCALE,SIZE
from fast_masked import raster_fast
from textured_assembly import run, parse_glb, acc, pin_strands, verify_source


def masks(master):
    body=parts_from_glb(master/'body.glb');need(len(body)==1,'single body');p=body[0];sf=np.asarray(load(master/'scalp-selection.json')['scalp_faces'],int);sel=np.zeros(len(p['t']),bool);sel[sf]=True;need(len(sf)==sel.sum(),'invalid scalp faces');parts=[{**p,'t':p['t'][~sel]},{**p,'t':p['t'][sel],'label':3}]
    return {k:raster_fast(parts,v,CENTER,SCALE,SIZE)[1]==3 for k,v in VIEWS.items()}


def measure(glb,roi,out=None):
    if out is not None:out.mkdir(parents=True,exist_ok=False)
    parts=parts_from_glb(glb);result={};labels={}
    for k,v in VIEWS.items():
        im,lab=raster_fast(parts,v,CENTER,SCALE,SIZE);m=roi[k];n=int(m.sum());need(n>0,'empty scalp ROI');covered=int((m&(lab==2)).sum());result[k]={'roi_pixels':n,'covered_pixels':covered,'coverage':covered/n};labels[k]=lab
        if out is not None:
            Image.fromarray(im).save(out/(k+'.png'));Image.fromarray(lab).save(out/(k+'-labels.png'));Image.fromarray(m.astype('uint8')*255).save(out/(k+'-scalp-mask.png'))
    report={'glb_sha256':sha(glb.read_bytes()),'views':result,'mean_coverage':float(np.mean([r['coverage'] for r in result.values()])),'scope':'Fixed camera alpha MASK diagnostic, no likeness or PBR claim'}
    if out is not None:(out/'coverage.json').write_bytes(dump(report))
    return report,labels


def select_roots(points,normals,origin,roi,labels,excluded,count):
    """Bias bounded farthest-point sampling toward visible uncovered scalp.
    Centroid projection is a heuristic, not exact per-pixel visibility correspondence.
    """
    n=len(points);need(points.shape==normals.shape==(n,3) and 0<count<=n-len(excluded),'invalid root sampling');p=points[:,[0,2,1]].copy();p[:,2]*=-1;p+=origin
    normals_world=normals[:,[0,2,1]].copy();normals_world[:,2]*=-1;weight=np.ones(n)*.18
    for k,camera in VIEWS.items():
        c=render_unit(np.asarray(camera,float));right=render_unit(np.cross([0,1.,0],c));up=np.cross(c,right);project=(p-np.asarray(CENTER))@np.column_stack((right,-up,c));pix=np.floor(project[:,:2]*SCALE+SIZE*.5).astype(int);valid=np.all((pix>=0)&(pix<SIZE),axis=1);ix=np.flatnonzero(valid);x,y=pix[ix].T;missing=roi[k][y,x]&(labels[k][y,x]!=2);visibility=np.maximum(0,normals_world[ix]@c)
        weight[ix]+=visibility*missing*(4.5 if k=='front' else 1.8 if k=='three_quarter' else 1.2)
    allowed=np.ones(n,bool);allowed[list(excluded)]=False;d=np.full(n,.10)
    # Preserve long-root spacing as a weak term, not as a hard exclusion distance.
    if excluded:
        for j in excluded:d=np.minimum(d,np.linalg.norm(points-points[j],axis=1)*1.6)
    selected=[]
    for _ in range(count):
        i=int(np.argmax(np.where(allowed,d*np.sqrt(weight),-1.)));need(allowed[i],'no valid root');selected.append(i);allowed[i]=False;d=np.minimum(d,np.linalg.norm(points-points[i],axis=1))
    return selected


def short_layer(master,ir,roi,labels,lift=.014,arc=.90):
    from vtkmodules.vtkCommonDataModel import vtkStaticCellLocator,vtkGenericCell
    from vtkmodules.vtkCommonCore import reference
    _,h,b,scalp=read_master(master);need(h['scalp_revision']==3 and ir['scalp']==h['scalp'],'expected revision 3 baseline');need(.010<=lift<=.024 and .55<=arc<=1.25,'repair bounds');v=np.asarray(scalp['vertices_m']);f=np.asarray(scalp['triangles']);points=v[f].mean(1);n=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]);n/=np.linalg.norm(n,axis=1)[:,None];center=np.array([0.,.008,.134]);body=b['vertices']-np.asarray(h['head_origin_body_m']);body=body[:,[0,2,1]];body[:,1]*=-1;mesh=vtk_mesh(body,b['triangles']);loc=vtkStaticCellLocator();loc.SetDataSet(mesh);loc.BuildLocator();cell=vtkGenericCell()
    def shell(d,clearance):
        d=unit(d);t=reference(0.);sub=reference(0);cid=reference(0);p=[0.,0.,0.];pc=[0.,0.,0.];need(loc.IntersectWithLine(tuple(center),tuple(center+d*.35),1e-8,t,p,pc,sub,cid,cell),'head ray missed');return np.asarray(p)+d*clearance
    long=[copy.deepcopy(g) for g in ir['guides'] if g['id'].startswith('wrap-')];short=[g for g in ir['guides'] if g['id'].startswith('base-')];need(len(long)==len(short)==112 and len(long)+len(short)==len(ir['guides']),'fixture inventory');used={g['root_binding']['triangle'] for g in long};roots=select_roots(points,n,np.asarray(h['head_origin_body_m']),roi,labels,used,len(short));out=copy.deepcopy(ir);out['guides']=long
    for j,(old,i) in enumerate(zip(short,roots)):
        r=points[i];normal=n[i];d=unit(r-center);side=1 if r[0]>=0 else -1
        # Sweep towards crown/posterior, diverging slightly instead of converging to a tie.
        flow=np.array([side*(.20+.11*np.sin(j*2.399)),.70,.62 if d[1]<.15 else .10]);flow=flow-d*(flow@d)
        if np.linalg.norm(flow)<.1:flow=np.cross(d,[1.,0.,0.])
        flow=unit(flow);length=arc*(.88+.22*(.5+.5*np.sin(j*2.399)));target=np.cos(length)*d+np.sin(length)*flow
        k=[r,r+normal*.006+d*.002]
        for u in np.linspace(.07,1,12):
            ds=spherical(d,target,float(u));q=shell(ds,lift*(.82+.18*np.sin(np.pi*u*.7)))
            if np.linalg.norm(q-k[-1])>.001:k.append(q)
        p=smooth(k,32);p[0]=r;axis=unit(np.cross(d,flow));u=np.linspace(0,1,len(p));width=.009+.052*np.sin(np.pi*u)**.55;width[-1]=.006
        g=copy.deepcopy(old);g.update(region=h['triangle_regions'][i],points_m=p.tolist(),root_binding={'kind':'scalp_barycentric','triangle':int(i),'barycentric':[1/3]*3,'basis':'new exact authored root on revision 3; uncovered centroid heuristic'},evidence={'status':'authored','basis':'synthetic uncovered-ROI guided short scalp sweep, not observed hairline','view_ids':[]});g['card_profile'].update(widths_m=width.tolist(),width_axis=axis.tolist());out['guides'].append(g)
    need(set(g['region'] for g in out['guides'])==set(g['region'] for g in ir['guides']),'lost semantic region');return out


def prepare(master,source,out,roi,labels,variant):
    need(not out.exists() and not out.resolve().is_relative_to(source.resolve()) and not out.resolve().is_relative_to(master.resolve()),'new external candidate required');out.mkdir(parents=True)
    ir=load(source/'groom.hairir.json');s=load(source/'strand-settings.json');c=load(source/'card-settings.json');need(len(ir['guides'])==224 and s['fibers_per_guide']==32,'expected v3.4.1 fixture');c['segment_allocation']='uniform';c['lods'][2]['samples']=10
    s.update(radius_m=.0008,bundle_spread_m=.011,tip_clump=.15)
    if variant=='sweep':ir=short_layer(master,ir,roi,labels);s['bundle_spread_m']=.014
    else:need(variant=='radius','unknown candidate')
    p=out/'groom.hairir.json';p.write_bytes(dump(ir));(out/'groom-binding.json').write_bytes(dump(binding_record(load(master/'scalp/body-hair-handoff.json'),p)));(out/'strand-settings.json').write_bytes(dump(s));(out/'card-settings.json').write_bytes(dump(c));(out/'fixture-spec.json').write_bytes(dump({'scope':'synthetic v3.4.1 maintenance','variant':variant,'source_hairir_sha256':sha((source/'groom.hairir.json').read_bytes())}));return out


def rest_collisions(master, g, glb):
    """Trace over-threshold rest samples to source guide membership. Exact GLB only."""
    from vtkmodules.vtkFiltersCore import vtkImplicitPolyDataDistance
    _,h,b,scalp=read_master(master);card,ft,fb,root,rows,groups,sr,ar=verify_source(g,master,h,scalp,'LOD0');_,doc,data=parse_glb(glb);prim=doc['meshes'][-1]['primitives'][0];v=acc(doc,data,prim['attributes']['POSITION'],'VEC3',(5126,)).astype(float);t=acc(doc,data,prim['indices'],'SCALAR',(5125,)).reshape(-1,3).astype(int);need(np.array_equal(t,card['triangles']) and np.max(np.linalg.norm(v-card['vertices']-np.asarray(h['head_origin_body_m']),axis=1))<=1e-6,'candidate/guide geometry mismatch');edges=np.unique(np.sort(np.concatenate((t[:,[0,1]],t[:,[1,2]],t[:,[2,0]])),axis=1),axis=0);_,first,inv=np.unique(b['vertices'],axis=0,return_index=True,return_inverse=True);dist=vtkImplicitPolyDataDistance();mesh=vtk_mesh(b['vertices'][first],inv[b['triangles']]);dist.SetInput(mesh);samples=np.concatenate((v,v[t].mean(1),v[edges].mean(1)));ds=np.array([dist.EvaluateFunction(x) for x in samples]);need(np.isfinite(ds).all(),'invalid signed distances');bad=np.flatnonzero(ds<-.001);bindings=load(g/'atlas/LOD0-bindings.json');starts=np.array([x['first_vertex'] for x in bindings]);out={}
    for i in bad:
        a=i if i<len(v) else t[i-len(v),0] if i<len(v)+len(t) else edges[i-len(v)-len(t),0];j=int(np.searchsorted(starts,a,side='right')-1);need(j>=0,'missing source guide');key=bindings[j]['guide_id'];out[key]=max(out.get(key,0.),float(-ds[i]))
    return {'glb_sha256':sha(glb.read_bytes()),'hairir_sha256':sha((g/'groom.hairir.json').read_bytes()),'samples':len(samples),'penetrating_samples':len(bad),'max_penetration_m':max(0.,float(-ds.min())),'depth_by_guide_m':out}


def lift_bad_guides(ir,collisions,clearance=.0025):
    """Preserve exact roots; bounded outward repair of failed synthetic short guides."""
    need(.001<=clearance<=.004,'clearance bounds');out=copy.deepcopy(ir);center=np.array([0.,.008,.134]);known={g['id'] for g in out['guides']};need(set(collisions)<=known and all(k.startswith('base-') or k.startswith('back-fill-') for k in collisions),'repair scope exceeds short layer');changes=[]
    for g in out['guides']:
        if g['id'] not in collisions:continue
        depth=float(collisions[g['id']]);need(np.isfinite(depth) and .001<depth<=.012,'penetration outside bounded repair');p=np.asarray(g['points_m']);u=np.linspace(0,1,len(p));shift=min(.014,depth+clearance);d=p-center;d/=np.linalg.norm(d,axis=1)[:,None];ramp=np.sin(np.pi/2*np.minimum(u/.12,1));q=p+d*(shift*ramp)[:,None];q[0]=p[0];g['points_m']=q.tolist();changes.append({'guide_id':g['id'],'penetration_m':depth,'max_displacement_m':float(np.max(np.linalg.norm(q-p,axis=1))),'root_exact':bool(np.array_equal(q[0],p[0]))})
    return out,changes


def add_posterior(master,ir,roi,labels,count=3):
    """At most three new short posterior guides within original LOD budgets."""
    from vtkmodules.vtkCommonDataModel import vtkStaticCellLocator,vtkGenericCell
    from vtkmodules.vtkCommonCore import reference
    need(type(count)==int and 0<=count<=3 and len(ir['guides'])==224,'posterior guide budget');_,h,b,scalp=read_master(master);v=np.asarray(scalp['vertices_m']);f=np.asarray(scalp['triangles']);points=v[f].mean(1);n=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]);n/=np.linalg.norm(n,axis=1)[:,None];center=np.array([0.,.008,.134]);body=b['vertices']-np.asarray(h['head_origin_body_m']);body=body[:,[0,2,1]];body[:,1]*=-1;loc=vtkStaticCellLocator();mesh=vtk_mesh(body,b['triangles']);loc.SetDataSet(mesh);loc.BuildLocator();cell=vtkGenericCell()
    def shell(d):
        d=unit(d);t=reference(0.);sub=reference(0);cid=reference(0);p=[0.,0.,0.];pc=[0.,0.,0.];need(loc.IntersectWithLine(tuple(center),tuple(center+d*.35),1e-8,t,p,pc,sub,cid,cell),'posterior head ray missed');return np.asarray(p)+d*.020
    # Back view screen x points toward negative head-local x; screen y toward negative z.
    world=points[:,[0,2,1]].copy();world[:,2]*=-1;world+=np.asarray(h['head_origin_body_m']);cam=render_unit(np.asarray(VIEWS['back'],float));right=render_unit(np.cross([0,1.,0],cam));up=np.cross(cam,right);project=(world-np.asarray(CENTER))@np.column_stack((right,-up,cam));pix=np.floor(project[:,:2]*SCALE+SIZE*.5).astype(int);valid=np.all((pix>=0)&(pix<SIZE),axis=1);ix=np.flatnonzero(valid);x,y=pix[ix].T;missing=np.zeros(len(points),bool);missing[ix]=roi['back'][y,x]&(labels['back'][y,x]!=2);eligible=missing&(n[:,1]>.25);used={g['root_binding']['triangle'] for g in ir['guides']};eligible[list(used)]=False;need(eligible.sum()>=count,'insufficient uncovered posterior faces');dist=np.full(len(points),.10)
    for i in used:dist=np.minimum(dist,np.linalg.norm(points-points[i],axis=1))
    out=copy.deepcopy(ir);base=next(g for g in ir['guides'] if g['id'].startswith('base-'))
    for j in range(count):
        i=int(np.argmax(np.where(eligible,dist,-1.)));eligible[i]=False;dist=np.minimum(dist,np.linalg.norm(points-points[i],axis=1));r=points[i];d=unit(r-center);flow=np.array([.22 if r[0]>=0 else -.22,.35,.85]);flow=unit(flow-d*(flow@d));target=np.cos(.65)*d+np.sin(.65)*flow;k=[r,r+n[i]*.010+d*.002]
        for u in np.linspace(.10,1,12):
            q=shell(spherical(d,target,float(u)))
            if np.linalg.norm(q-k[-1])>.001:k.append(q)
        p=smooth(k,32);p[0]=r;u=np.linspace(0,1,len(p));width=.009+.052*np.sin(np.pi*u)**.55;width[-1]=.006;g=copy.deepcopy(base);g.update(id=f'back-fill-{j:02d}',region=h['triangle_regions'][i],points_m=p.tolist(),root_binding={'kind':'scalp_barycentric','triangle':i,'barycentric':[1/3]*3,'basis':'uncovered posterior centroid, revision 3 exact'},evidence={'status':'authored','basis':'synthetic posterior coverage repair, not observed reference','view_ids':[]});g['card_profile'].update(widths_m=width.tolist(),width_axis=unit(np.cross(d,flow)).tolist());out['guides'].append(g)
    return out


def prepare_fixed(master,source,candidate,out,roi,labels,companion,fill=3):
    """Repair from exact rejected output; new source/hash, no compiler or body changes."""
    need(not out.exists() and not out.resolve().is_relative_to(master.resolve()) and not out.resolve().is_relative_to(source.resolve()),'new external output required');pin_strands(companion);oldg=candidate/'groom';glb=candidate/'lod0/character.glb';diagnostic=rest_collisions(master,oldg,glb);ir=load(oldg/'groom.hairir.json');need(len(ir['guides'])==224 and diagnostic['penetrating_samples']>0,'expected rejected sweep');fixed,changes=lift_bad_guides(ir,diagnostic['depth_by_guide_m']);fixed=add_posterior(master,fixed,roi,labels,fill);out.mkdir(parents=True);p=out/'groom.hairir.json';p.write_bytes(dump(fixed));(out/'groom-binding.json').write_bytes(dump(binding_record(load(master/'scalp/body-hair-handoff.json'),p)));s=load(oldg/'strand-settings.json');c=load(oldg/'card-settings.json');c['segment_allocation']='uniform';c['lods'][2]['samples']=12;need(all(len(fixed['guides'])*l['split']*2*(l['samples']-1)*l['cross_segments']<=l['triangle_budget'] for l in c['lods']),'LOD budget exceeded');(out/'strand-settings.json').write_bytes(dump(s));(out/'card-settings.json').write_bytes(dump(c));(out/'fixture-spec.json').write_bytes(dump({'scope':'synthetic posterior/short guide repair','source':diagnostic,'changes':changes,'added_guides':fill}));return out


def central_back_repair(master,source,candidate,out,roi,labels,companion):
    """Move only the three newly authored posterior fills to the central visible gap."""
    from vtkmodules.vtkCommonDataModel import vtkStaticCellLocator,vtkGenericCell
    from vtkmodules.vtkCommonCore import reference
    need(not out.exists() and not out.resolve().is_relative_to(master.resolve()) and not out.resolve().is_relative_to(source.resolve()),'new external candidate required');pin_strands(companion);old=candidate/'groom';ir=load(old/'groom.hairir.json');_,h,b,scalp=read_master(master);need(ir['scalp']==h['scalp'] and len(ir['guides'])==227,'wrong posterior source');card,*_=verify_source(old,master,h,scalp,'LOD0');_,doc,raw=parse_glb(candidate/'lod0/character.glb');prim=doc['meshes'][-1]['primitives'][0];pos=acc(doc,raw,prim['attributes']['POSITION'],'VEC3',(5126,)).astype(float);need(pos.shape==card['vertices'].shape and np.max(np.linalg.norm(pos-card['vertices']-np.asarray(h['head_origin_body_m']),axis=1))<=1e-6,'stale central repair source');v=np.asarray(scalp['vertices_m']);f=np.asarray(scalp['triangles']);points=v[f].mean(1);n=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]);n/=np.linalg.norm(n,axis=1)[:,None];center=np.array([0.,.008,.134]);body=b['vertices']-np.asarray(h['head_origin_body_m']);body=body[:,[0,2,1]];body[:,1]*=-1;loc=vtkStaticCellLocator();mesh=vtk_mesh(body,b['triangles']);loc.SetDataSet(mesh);loc.BuildLocator();cell=vtkGenericCell()
    def shell(d):
        d=unit(d);t=reference(0.);sub=reference(0);cid=reference(0);p=[0.,0.,0.];pc=[0.,0.,0.];need(loc.IntersectWithLine(tuple(center),tuple(center+d*.35),1e-8,t,p,pc,sub,cid,cell),'central posterior head ray missed');return np.asarray(p)+d*.023
    world=points[:,[0,2,1]].copy();world[:,2]*=-1;world+=np.asarray(h['head_origin_body_m']);cam=render_unit(np.asarray(VIEWS['back'],float));right=render_unit(np.cross([0,1.,0],cam));up=np.cross(cam,right);project=(world-np.asarray(CENTER))@np.column_stack((right,-up,cam));pix=np.floor(project[:,:2]*SCALE+SIZE*.5).astype(int);valid=np.all((pix>=0)&(pix<SIZE),axis=1);ix=np.flatnonzero(valid);x,y=pix[ix].T;missing=np.zeros(len(points),bool);missing[ix]=roi['back'][y,x]&(labels['back'][y,x]!=2);eligible=missing&(n[:,1]>.25)&(points[:,1]>.035);kept=[copy.deepcopy(g) for g in ir['guides'] if not g['id'].startswith('back-fill-')];replaced=[g for g in ir['guides'] if g['id'].startswith('back-fill-')];need(len(kept)==224 and len(replaced)==3,'fill inventory');used={g['root_binding']['triangle'] for g in kept};eligible[list(used)]=False;need(eligible.sum()>=3,'no central gap roots');new=copy.deepcopy(ir);new['guides']=kept;changes=[]
    # Fixed authored targets within the measured synthetic central posterior gap.
    for j,(oldg,target_px) in enumerate(zip(replaced,[(250,144),(260,152),(255,190)])):
        i=int(np.argmin(np.where(eligible,np.linalg.norm(pix-np.array(target_px),axis=1),np.inf)));need(eligible[i] and np.linalg.norm(pix[i]-np.array(target_px))<=25,'central target lacks observed uncovered scalp');eligible[i]=False;r=points[i];d=unit(r-center);target=unit(np.array([(-.05, .05,0)[j],.98,-.20 if j<2 else -.42]));tangent=unit(target-d*(target@d));k=[r,r+n[i]*.010+d*.002]
        for u in np.linspace(.08,1,14):
            q=shell(spherical(d,target,float(u)))
            if np.linalg.norm(q-k[-1])>.001:k.append(q)
        p=smooth(k,32);p[0]=r;u=np.linspace(0,1,len(p));width=.009+.052*np.sin(np.pi*u)**.55;width[-1]=.006;g=copy.deepcopy(oldg);g.update(region=h['triangle_regions'][i],points_m=p.tolist(),root_binding={'kind':'scalp_barycentric','triangle':i,'barycentric':[1/3]*3,'basis':'measured uncovered synthetic posterior ROI centroid'},evidence={'status':'authored','basis':'central posterior fill repair, not observed hairstyle','view_ids':[]});g['card_profile'].update(widths_m=width.tolist(),width_axis=unit(np.cross(d,tangent)).tolist());new['guides'].append(g);changes.append({'guide':g['id'],'target_pixel':list(target_px),'projected_root':pix[i].tolist(),'old_triangle':oldg['root_binding']['triangle'],'new_triangle':i})
    out.mkdir(parents=True);p=out/'groom.hairir.json';p.write_bytes(dump(new));(out/'groom-binding.json').write_bytes(dump(binding_record(h,p)));shutil.copy2(old/'strand-settings.json',out/'strand-settings.json');shutil.copy2(old/'card-settings.json',out/'card-settings.json');(out/'fixture-spec.json').write_bytes(dump({'scope':'bounded synthetic central posterior correction','source_hairir_sha256':sha((old/'groom.hairir.json').read_bytes()),'changes':changes}));return out


def score(base,trial,qa):
    need(set(base['views'])==set(trial['views'])==set(VIEWS),'missing view')
    need(qa['glb_sha256']==trial['glb_sha256'],'stale trial QA hash')
    for report in (base,trial):
        for row in report['views'].values():
            n,h=row['roi_pixels'],row['covered_pixels'];need(type(n)==int and type(h)==int and 0<=h<=n and n>0 and abs(row['coverage']-h/n)<1e-12,'invalid coverage counts')
        need(abs(report['mean_coverage']-np.mean([x['coverage'] for x in report['views'].values()]))<1e-12,'invalid coverage mean')
    need(all(base['views'][k]['roi_pixels']==trial['views'][k]['roi_pixels'] for k in VIEWS),'ROI changed');delta={k:trial['views'][k]['coverage']-base['views'][k]['coverage'] for k in VIEWS};q=qa['qa'];collision=qa.get('status')=='DIAGNOSTIC_PASS' and q['status']=='PASS_SAMPLED' and q['pose_count']==13 and q['penetrating_samples']==0 and q['penetration_threshold_m']==.001 and q['max_root_error_m']<=1e-6 and q['max_penetration_m']<=.001 and q['total_samples']>0;gain=trial['mean_coverage']-base['mean_coverage'];eligible=collision and min(delta.values())>=0 and gain>=.01;visual=all(trial['views'][k]['coverage']>=.90 for k in VIEWS)
    return {'delta_by_view':delta,'mean_gain':gain,'sampled_collision_pass':collision,'eligible_diagnostic':eligible,'provisional_all_view_90pct':visual,'passed_synthetic_coverage_gate':eligible and visual,'production_visual_acceptance':'REVIEW_REQUIRED'}


def lower_lods(master,groom,out,companion):
    """Keep LOD0/1 uniform, use actual adaptive companion for LOD2 only."""
    need(not out.exists() and not out.resolve().is_relative_to(master.resolve()) and not out.resolve().is_relative_to(groom.resolve()),'new output required');out.mkdir(parents=True);before=file_hashes(groom);q1=run(master,groom,companion,out/'lod1','LOD1');adaptive=out/'adaptive-groom';adaptive.mkdir();
    for name in ('groom.hairir.json','groom-binding.json','strand-settings.json','fixture-spec.json'):shutil.copy2(groom/name,adaptive/name)
    shutil.copytree(groom/'strands',adaptive/'strands');settings=load(groom/'card-settings.json');settings['segment_allocation']='adaptive';settings['lods'][2]['samples']=12;(adaptive/'card-settings.json').write_bytes(dump(settings));need(git_blob((companion/'scripts/adaptive_lod.py').read_bytes())=='bcff5bc5365fd8a138425daea1dd6cba0fa96661','untested allocator');run_companion(companion,'strand_cards.py',adaptive/'groom.hairir.json',master/'scalp/scalp.json',adaptive/'strands',adaptive/'card-settings.json',adaptive/'atlas');q2=run(master,adaptive,companion,out/'lod2','LOD2');need(file_hashes(groom)==before,'groom changed');report={'lod1':{'status':q1['status'],'qa':q1['qa'],'glb_sha256':q1['glb_sha256'],'hair_triangles':q1['hair_triangles']},'lod2':{'status':q2['status'],'qa':q2['qa'],'glb_sha256':q2['glb_sha256'],'hair_triangles':q2['hair_triangles']},'status':'PASS_SAMPLED' if q1['status']==q2['status']=='DIAGNOSTIC_PASS' else 'REVIEW_REQUIRED'};(out/'lower-lod-qa.json').write_bytes(dump(report));return report


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('master',type=Path);p.add_argument('source',type=Path);p.add_argument('baseline',type=Path);p.add_argument('out',type=Path);p.add_argument('--hair-skill',type=Path,required=True);p.add_argument('--variant',choices=('radius','sweep','fixed','central'),required=True);p.add_argument('--fixed-radius',type=float,default=.0008);p.add_argument('--rejected',type=Path);p.add_argument('--roots-only',action='store_true');p.add_argument('--validate-lods',action='store_true');a=p.parse_args();need(not a.out.exists() and not a.out.resolve().is_relative_to(a.master.resolve()) and not a.out.resolve().is_relative_to(a.source.resolve()),'new external output required');need(not (a.roots_only and a.validate_lods),'full collision required for LOD validation');a.out.mkdir(parents=True);old_body=file_hashes(a.master);old_hair=file_hashes(a.source);roi=masks(a.master);base,labels=measure(a.baseline,roi,a.out/'baseline');
    if a.variant=='fixed':
        need(a.rejected is not None,'rejected sweep required');_,trial_labels=measure(a.rejected/'lod0/character.glb',roi);g=prepare_fixed(a.master,a.source,a.rejected,a.out/'groom',roi,trial_labels,a.hair_skill)
    elif a.variant=='central':
        need(a.rejected is not None,'posterior source candidate required');_,trial_labels=measure(a.rejected/'lod0/character.glb',roi);g=central_back_repair(a.master,a.source,a.rejected,a.out/'groom',roi,trial_labels,a.hair_skill)
    else:g=prepare(a.master,a.source,a.out/'groom',roi,labels,a.variant)
    if a.variant=='fixed':
        need(.0008<=a.fixed_radius<=.0009,'fixed radius bounds');s=load(g/'strand-settings.json');s['radius_m']=a.fixed_radius;(g/'strand-settings.json').write_bytes(dump(s))
    q=run(a.master,g,a.hair_skill,a.out/'lod0','LOD0',True,not a.roots_only);trial,_=measure(a.out/'lod0/character.glb',roi,a.out/'render');r={'variant':a.variant,'baseline':base,'trial':trial,'score':score(base,trial,q),'master_unchanged':file_hashes(a.master)==old_body and file_hashes(a.source)==old_hair};need(r['master_unchanged'],'master changed');
    if a.validate_lods:
        need(r['score']['passed_synthetic_coverage_gate'],'LOD0 coverage/collision gate not passed');r['lower_lods']=lower_lods(a.master,g,a.out/'lower-lods',a.hair_skill)
    (a.out/'coverage-selection.json').write_bytes(dump(r));print(json.dumps(r,indent=2))
if __name__=='__main__':main()
