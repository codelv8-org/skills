"""Maintenance-only bounded elbow repair of an accepted v3.4 body.
Retains source topology, UV, bind, clips, scalp, texture and <=4 influences.
"""
import argparse, copy, shutil
from pathlib import Path
import numpy as np
from hair_ready import need,load,dump,sha,export,verify
from assemble_character import read_master,file_hashes,pinned_companion,run_companion
from native_mesh import compile_ir
from body_rig import read_exact,evaluate,pose_metrics
from verify_export import compare as verify_export
from compare_deformation import compare
from inspect_glb import inspect
from render_clay import render,png


def repair_rows(positions,rows,amount=1.0):
    need(0<=amount<=1,'repair amount out of bounds')
    v=np.asarray(positions,float);h=float(v[:,1].max()/1.833);need(h>0,'invalid height')
    y=v[:,1]/h;x=np.abs(v[:,0]/h)
    gate=np.clip(1-abs(y-1.225)/.08,0,1)*np.clip((x-.20)/.06,0,1)
    linear=np.clip((1.305-y)/.16,0,1);out=[]
    for i,row in enumerate(rows):
        r=dict(row)
        for side in ('L','R'):
            a,b='upperarm_'+side,'forearm_'+side
            if amount>0 and r.get(a,0)>0 and r.get(b,0)>0 and gate[i]>0:
                total=r[a]+r[b];f=r[b]/total;target=f+(linear[i]-f)*amount*gate[i]
                r[a]=float(total*(1-target));r[b]=float(total*target)
        need(set(r)==set(row) and len(r)<=4 and all(q>0 for q in r.values()) and abs(sum(r.values())-1)<1e-5,'invalid repaired weight row')
        out.append(r)
    return out


def run(master,out,hair_skill):
    need(not out.exists() and not out.resolve().is_relative_to(master.resolve()),'new output outside master required')
    original,h,b,sc=read_master(master);pinned_companion(hair_skill)
    ir=load(master/'body.meshir.json');sel=load(master/'scalp-selection.json');part=ir['parts'][0]
    old_rows=part['weights'];part['weights']=repair_rows(part['positions'],old_rows)
    changed=sum(x!=y for x,y in zip(old_rows,part['weights']));need(changed>0,'no repair')
    need(all(part['weights'][i]==old_rows[i] for i in h['source_vertex_indices']),'scalp weights changed')
    # Never copy stale evidence: reproduce all affected export/pose evidence.
    out.mkdir(parents=True);shutil.copytree(master/'textures',out/'textures')
    for name in ('spec.json','weld-map.npz','binding-probe.hairir.json'):shutil.copy2(master/name,out/name)
    src=out/'body.meshir.json';src.write_bytes(dump(ir));sel['source_sha256']=sha(src.read_bytes());sp=out/'scalp-selection.json';sp.write_bytes(dump(sel));nh=export(src,sp,out/'scalp');need(nh['scalp']==h['scalp'] and nh['attachment_uv']==h['attachment_uv'],'scalp identity changed');verify(src,sp,out/'scalp')
    raw,comp=compile_ir(ir,out);path=out/'body.glb';path.write_bytes(raw);(out/'compiler.json').write_bytes(dump(comp));(out/'inspect.json').write_bytes(dump(inspect(path,True)));surface=verify_export(src,sp,out/'scalp',path);need(surface['status']=='PASS','export gate');(out/'export-surface-check.json').write_bytes(dump(surface))
    d=read_exact(path);q=copy.deepcopy(load(master/'qa.json'));q['skill_version']='3.4.1-alpha';q['runtime_glb_sha256']=sha(raw);q['surface_check']=surface;q['weight_method']='continuous_elbow_repair';q['poses']={};q['bind_error_m']=float(np.max(np.linalg.norm(evaluate(d)[0]-d['vertices'],axis=1)));need(q['bind_error_m']<1e-6,'bind error');head=d['names'].index('head');ids=np.array(nh['source_vertex_indices']);scv=np.asarray(sc['vertices_m']);scv=scv[:,[0,2,1]].copy();scv[:,2]*=-1;pairs=np.array([(g[0],i) for g in part['smooth_seam_groups'] for i in g[1:]],int)
    for clip in d['tracks']:
        q['poses'][clip]=[]
        for time in (0,.25,.5,.75,1):
            p,world,_=evaluate(d,clip,time);m=pose_metrics(d['vertices'],p,d['triangles']);expected=(np.column_stack((scv,np.ones(len(scv))))@world[head].T)[:,:3];m.update(time_s=time,scalp_max_animated_error_m=float(np.max(np.linalg.norm(p[ids]-expected,axis=1))),max_uv_seam_gap_m=float(np.max(np.linalg.norm(p[pairs[:,0]]-p[pairs[:,1]],axis=1))) if len(pairs) else 0.0);need(m['scalp_max_animated_error_m']<1e-6 and m['max_uv_seam_gap_m']<1e-6 and m['collapsed_faces']==0 and m['extreme_area_faces']==0,'pose gate failed');q['poses'][clip].append(m)
    run_companion(hair_skill,'hair_ir.py','verify-bindings',out/'binding-probe.hairir.json',out/'scalp/scalp.json','--output',out/'companion-root-check.json');q['companion']=load(out/'companion-root-check.json');need(q['companion']['status']=='PASS','companion probe failure');q['weight_repair']={'changed_rows':changed,'method':'bounded local upperarm/forearm ratio linearization','baseline_glb_sha256':b['sha256'],'scalp_unchanged':True,'status':'PASS_DIAGNOSTIC'};(out/'qa.json').write_bytes(dump(q))
    report=compare(master,out);need(report['decision']=='ACCEPT_DIAGNOSTIC_TRIAL' and report['sum_worst_extreme_faces']==[3,0],'repair failed exact nonregression gate');report['changed_weight_rows']=changed;report['master_unchanged']=file_hashes(master)==original;need(report['master_unchanged'],'master changed');(out/'weight-repair-report.json').write_bytes(dump(report))
    for name,data in [('baseline-arm',b),('repaired-arm',d)]:
        pp=evaluate(data,'arm_flex',.5)[0];im,_=render([(pp.tolist(),data['triangles'].tolist())],(1,.12,1),(0,1.24,0),440,512);png(out/(name+'.png'),512,512,im)
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('master',type=Path);p.add_argument('out',type=Path);p.add_argument('--hair-skill',required=True,type=Path);a=p.parse_args();print(run(a.master,a.out,a.hair_skill))
