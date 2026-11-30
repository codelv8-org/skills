"""v3.4 authored scalp expansion on exact existing bald body, not automatic segmentation.
Harmonic disk attachment UV, explicit revision invalidation; immutable master.
"""
import argparse, copy, json, shutil
from pathlib import Path
from collections import defaultdict
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from hair_ready import need, sha, dump, load, build, export, verify
from verify_export import compare

# Author a symmetric front-to-nape boundary in the known 1.833 m synthetic body.
# Angles measured from anterior (+Z), NOT inferred from a person/reference.
ANGLES=np.array([0., .45, .85, 1.15, 1.45, 1.75, 2.05, 2.45, 2.8, np.pi])
HEIGHTS=np.array([1.766,1.758,1.746,1.737,1.732,1.730,1.714,1.686,1.669,1.665])

def disk_boundary(v,t):
    edges=defaultdict(list)
    for tri in t:
        for a,b in zip(tri,np.roll(tri,-1)):
            a,b=int(a),int(b);edges[tuple(sorted((a,b)))].append((a,b))
    need(all(1<=len(x)<=2 for x in edges.values()),'non-manifold disk')
    need(all(len(x)==1 or x[0]==x[1][::-1] for x in edges.values()),'disk winding mismatch')
    bd=[a[0] for a in edges.values() if len(a)==1]; nxt=dict(bd);need(len(nxt)==len(bd) and len(set(nxt.values()))==len(bd) and set(nxt)==set(nxt.values()),'irregular disk boundary')
    need(len(v)-len(edges)+len(t)==1,'scalp must be topological disk')
    start=min(nxt);cycle=[start];n=nxt[start]
    while n!=start:
        need(n not in cycle and len(cycle)<len(nxt),'invalid boundary loop');cycle.append(n);n=nxt[n]
    need(len(cycle)==len(nxt),'multiple disk boundaries')
    return np.array(cycle,int),np.array(list(edges),int)

def harmonic_uv(v,t):
    boundary,edges=disk_boundary(v,t); lengths=np.linalg.norm(v[boundary]-v[np.roll(boundary,-1)],axis=1);need(np.all(lengths>1e-8),'degenerate boundary'); arc=np.r_[0.,np.cumsum(lengths[:-1])]/sum(lengths)*2*np.pi
    uv=np.zeros((len(v),2));uv[boundary]=.5+.46*np.column_stack((np.cos(arc),np.sin(arc)))
    a,b=edges.T;row=np.r_[a,b];col=np.r_[b,a];adj=coo_matrix((np.ones(len(row)),(row,col)),shape=(len(v),len(v))).tocsr();degree=np.asarray(adj.sum(axis=1)).ravel();need(np.all(degree>0),'isolated scalp vertex');from scipy.sparse import diags
    L=diags(degree)-adj;inner=np.setdiff1d(np.arange(len(v)),boundary);uv[inner]=spsolve(L[inner][:,inner],-L[inner][:,boundary]@uv[boundary]);need(np.isfinite(uv).all(),'harmonic solve failed');q=uv[t];a=q[:,1]-q[:,0];b=q[:,2]-q[:,0];area=a[:,0]*b[:,1]-a[:,1]*b[:,0];need(np.all(area>1e-12) or np.all(area< -1e-12),'flipped or degenerate harmonic UV');return uv,boundary,float(sum(lengths))

def select(ir,old,source_sha):
    part=next(p for p in ir['parts'] if p['id']==old['head_part']);v=np.array(part['positions'],float);t=np.array(part['faces'],int);height=float(v[:,1].max());need(1.70<=height<=2.0,'authored design family only');s=height/1.833
    angle=np.arctan2(abs(v[:,0]),v[:,2]+.008*s);cut=np.interp(angle,ANGLES,HEIGHTS)*s
    mask=np.all(v[t,1]>=cut[t],axis=1);ids=np.flatnonzero(mask);need(set(old['scalp_faces'])<=set(ids),'old crown not preserved');need(len(ids)>len(old['scalp_faces']) and len(ids)<=12000,'expanded face budget')
    verts,idx=np.unique(t[ids].ravel(),return_inverse=True);local=idx.reshape(-1,3);uv,boundary,perim=harmonic_uv(v[verts],local)
    p=v[t[ids]].mean(axis=1);ang=np.arctan2(abs(p[:,0]),p[:,2]+.008*s);regions=[]
    for (x,y,z),a in zip(p,ang):
        regions.append('crown' if y>1.806*s else 'superior' if y>1.783*s else 'frontal' if a<.87 else ('temporal_left' if x>0 else 'temporal_right') if a<1.95 else 'nape' if y<1.695*s else 'occipital')
    new=copy.deepcopy(old);new.update({'source_sha256':source_sha,'scalp_revision':old['scalp_revision']+1,'scalp_faces':ids.tolist(),'face_regions':{str(int(i)):r for i,r in zip(ids,regions)},'attachment_uv_by_source_vertex':{str(int(i)):q.tolist() for i,q in zip(verts,uv)},'basis':'Authored angular boundary on exact synthetic bald body; front/temple/occipital/nape disk candidate. No observed hairline or production anatomy claim. Harmonic disk UV, explicit revision increment.'})
    _,h=build(ir,new,source_sha);areas=np.linalg.norm(np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]]),axis=1)/2
    report={'status':'DIAGNOSTIC_PASS','old_revision':old['scalp_revision'],'new_revision':new['scalp_revision'],'old_triangles':len(old['scalp_faces']),'new_triangles':len(ids),'old_area_m2':float(areas[old['scalp_faces']].sum()),'new_area_m2':float(areas[ids].sum()),'old_faces_preserved':True,'boundary_vertices':len(boundary),'boundary_perimeter_m':perim,'region_face_counts':{r:regions.count(r) for r in sorted(set(regions))},'attachment_uv_overlap_pairs':0,'scalp_sha256':h['scalp']['sha256'],'scope':'Authored synthetic coverage expansion, not independently reviewed anatomical hairline.'}
    return new,report

def run(master,out):
    need(not out.exists() and not out.resolve().is_relative_to(master.resolve()),'output must be new and outside master');src=master/'body.meshir.json';sp=master/'scalp-selection.json';h=verify(src,sp,master/'scalp');old=load(sp);new,q=select(load(src),old,sha(src.read_bytes()));need(q['scalp_sha256']!=h['scalp']['sha256'],'changed scalp must change hash');q['old_scalp_sha256']=h['scalp']['sha256'];out.mkdir(parents=True)
    for name in ('body.meshir.json','body.glb'):shutil.copyfile(master/name,out/name)
    spec=load(master/'spec.json');spec['scalp_revision']=new['scalp_revision'];(out/'spec.json').write_bytes(dump(spec));(out/'scalp-selection.json').write_bytes(dump(new));export(out/'body.meshir.json',out/'scalp-selection.json',out/'scalp');verify(out/'body.meshir.json',out/'scalp-selection.json',out/'scalp');q['export_surface']=compare(out/'body.meshir.json',out/'scalp-selection.json',out/'scalp',out/'body.glb');need(q['export_surface']['status']=='PASS','exact scalp surface export failed');need(sha((out/'body.glb').read_bytes())==sha((master/'body.glb').read_bytes()),'body changed');(out/'scalp-refinement.json').write_bytes(dump(q));return q

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('master',type=Path);p.add_argument('out',type=Path);a=p.parse_args();print(json.dumps(run(a.master,a.out),indent=2))
