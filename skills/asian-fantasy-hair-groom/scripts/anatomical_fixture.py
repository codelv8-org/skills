"""Matched dev4 vs dev5 actual 448-curve geometry and separate kinematic tie coupon."""
import argparse, copy, json, time
from pathlib import Path
import numpy as np
import trimesh
from PIL import Image, ImageDraw
import hair_ir as hi
import anatomical_groom as ag
import dense_native as dn
import native_strands as ns
import strand_preview as sp
from game_fixture import font

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'examples/native-strands'


def reviewed_fixture(ir,scalp):
    sc=hi.load(scalp);v=np.array(sc['vertices_m']);f=np.array(sc['triangles']);c=v[f].mean(axis=1);ids=sorted(set(map(int,np.flatnonzero((c[:,2]>=.16)&(c[:,2]<=.205)&(c[:,1]>=.022))))|{g['root_binding']['triangle'] for g in ir['guides']});flow=np.array([0,.4,-1]);flow/=np.linalg.norm(flow)
    return {'schema':'0.7-dev5','approved':True,'basis':'authored synthetic posterior band from known ellipsoid; not human-reviewed anatomy or image inference','scalp_sha256':hi.digest(scalp),'regions':{'curtain':{'faces':ids,'flow':flow.tolist()}},'max_root_neighbor_m':.04,'max_repair_m':.025}


def make_tie(ir):
    """Synthetic single upstream and downstream paths with an explicitly authored tie."""
    t=copy.deepcopy(ir);g=copy.deepcopy(ir['guides'][6]);p=np.array(g['points_m']);k=8;anchor=p[k].copy();g['points_m']=p[:k+1].tolist();g['card_profile']={};g['id']='tie-upstream';g.pop('clump_parent',None)
    tail=copy.deepcopy(g);tail.update(id='tie-downstream',clump_parent=g['id'],points_m=p[k:].tolist(),root_binding={'kind':'tie','anchor_id':'junction','basis':'authored synthetic junction'});t['guides']=[g,tail];t['anchors']=[{'id':'junction','kind':'tie','position_m':anchor.tolist(),'basis':'authored synthetic tie at guide sample'}];hi.validate_ir(t);return t


def export(rows,out):
    out.mkdir(parents=True,exist_ok=False);p=np.array([r[0] for r in rows]);rad=np.broadcast_to(np.linspace(.00065,.00012,p.shape[1]),p.shape[:2]);v,f=ns.tube_mesh(p,rad,4);g=v[:,[0,2,1]].copy();g[:,2]*=-1;mesh=trimesh.Trimesh(vertices=g,faces=f,process=False);mesh.visual.vertex_colors=np.tile([178,183,201,255],(len(g),1)).astype(np.uint8);glb=out/'strands.glb';glb.write_bytes(mesh.export(file_type='glb',include_normals=True));r=trimesh.load(glb,force='mesh',process=False);err=float(np.max(np.abs(r.vertices-g)));ag.require(np.array_equal(r.faces,f) and err<1e-6,'GLB exact reimport failed');np.savez_compressed(out/'curves.npz',points_m=p,radius_m=rad);hi.dump(out/'bindings.json',[{'triangle':int(x[1]),'barycentric':x[2].tolist(),'nearest_guide_index':x[3],'secondary_guide_index':x[4],'blend_fraction':x[5]} for x in rows]);return {'triangles':len(f),'vertices':len(v),'reimport_max_error_m':err,'glb_sha256':hi.digest(glb)}


def run(out):
    start=time.perf_counter();out=Path(out);out.mkdir(parents=True,exist_ok=False);ip=SRC/'fitted.hairir.json';scalp=SRC/'inputs/scalp.json';ir=hi.load(ip);sc=hi.load(scalp);cfg=reviewed_fixture(ir,scalp);hi.dump(out/'reviewed-contract.json',cfg);v,f,planes=ag.contract(ir,scalp,cfg)
    baseline=dn.interpolate(ir,sc);candidate=ag.distribute(ir,v,f,planes,cfg);b=ag.metrics(baseline,v,f,planes,cfg);c=ag.metrics(candidate,v,f,planes,cfg);b.update(export(baseline,out/'baseline'));c.update(export(candidate,out/'candidate'));ag.require(b['triangles']==c['triangles'],'same geometry budget required')
    accepted=c['occupied_area_fraction']>b['occupied_area_fraction'] and c['root_nn_p05_m']>b['root_nn_p05_m'] and c['root_error_m']<1e-7 and c['interior_crossing_segments']==0 and c['capsule_overlap']['overlap_pairs']<b['capsule_overlap']['overlap_pairs'];decision='ACCEPT_SCOPED_GEOMETRY' if accepted else 'ROLLBACK'
    # Same actual GLB raster camera, scalp, fiber radii, shading, pixel resolution.
    cameras=[('front',0,0),('side',90,0),('rear',180,0),('rear-oblique',145,15)];tile=350;sheet=Image.new('RGB',(4*tile+40,2*(tile+28)+76),(16,23,35));d=ImageDraw.Draw(sheet);d.text((12,10),'Root distribution & clump blending | equal 448-curve budget',font=font(25),fill='white');d.text((12,42),'Exact GLB CPU render | synthetic rear scalp | not a full hairstyle',font=font(15),fill=(179,194,216))
    masks={}
    for i,name in enumerate(['baseline','candidate']):
        mesh=sp.exact_mesh(out/name/'strands.glb');masks[name]={}
        for j,(key,angle,pitch) in enumerate(cameras):
            img,ma=sp.render(mesh,scalp,np.array([0,.025,.09]),.43,angle,pitch,size=720);img.save(out/name/(key+'.png'));ma.save(out/name/(key+'-mask.png'));masks[name][key]=int((np.asarray(ma)>0).sum());x=8+j*(tile+8);y=72+i*(tile+28);sheet.paste(img.resize((tile,tile),Image.Resampling.LANCZOS),(x,y));d.text((x,y+tile+4),f'{name} / {key}',font=font(16),fill='white')
    sheet.save(out/'comparison.webp',quality=91)
    tie=make_tie(ir);new=np.array(tie['anchors'][0]['position_m'])+[.005,.007,.003];moved,t=ag.tie_translate(tie,scalp,{'junction':new.tolist()});hi.dump(out/'tie-rest.hairir.json',tie);hi.dump(out/'tie-moved.hairir.json',moved)
    n,d,_=planes;t['rest_crossing_segments']=sum(int(ag.segment_hits(np.array(g['points_m'])[:-1],np.array(g['points_m'])[1:],n,d).sum()) for g in tie['guides']);t['moved_crossing_segments']=sum(int(ag.segment_hits(np.array(g['points_m'])[:-1],np.array(g['points_m'])[1:],n,d).sum()) for g in moved['guides']);t['unrelated_tip_preserved']=moved['guides'][-1]['points_m'][-1]==tie['guides'][-1]['points_m'][-1]
    report={'source_sha256':hi.digest(ip),'scalp_sha256':hi.digest(scalp),'scope':'synthetic posterior band only; actual equal-budget GLB comparison; no anatomical reference or visual approval','baseline':b,'candidate':c,'decision':decision,'mask_visible_pixels':masks,'tie_coupon':t,'visual_gate':'REVIEW_REQUIRED','native_dense':'NOT_TESTED_IN_THIS_RUNTIME','groomlab':'NOT_TESTED','continuous_time_collision':'NOT_TESTED','independent_agent':'NOT_TESTED','elapsed_seconds':round(time.perf_counter()-start,3)};hi.dump(out/'report.json',report);return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output');a=p.parse_args();print(json.dumps(run(a.output),indent=2))
