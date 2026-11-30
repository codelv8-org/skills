"""Apply a reviewed bounded guide-only displacement; preserve all roots/master/settings.
Recompile the real companion after repair; do not edit exported collision samples.
"""
import argparse,copy
from pathlib import Path
import numpy as np
from hair_ready import need,load,dump,sha
from assemble_character import binding_record, binding_check

def repair(ir,spec):
    need(spec.get('schema_version')=='1.0.0' and isinstance(spec.get('basis'),str) and spec['basis'].strip(),'explicit measured repair basis required');changes=spec['changes'];need(0<len(changes)<=12,'repair change budget');out=copy.deepcopy(ir);by={g['id']:g for g in out['guides']};seen=set();report=[]
    for a in changes:
        gid=a['guide_id'];need(gid in by and gid not in seen,'unknown or duplicate repair guide');seen.add(gid);g=by[gid];need(g['root_binding']['kind']=='scalp_barycentric','tie paths require separate review');p=np.array(g['points_m'],float);delta=np.asarray(a['offset_m'],float);center=float(a['center']);radius=float(a['halfwidth']);need(delta.shape==(3,) and np.isfinite(delta).all() and 0<np.linalg.norm(delta)<=.015 and 0<center-radius<center+radius<1,'bounded interior guide displacement only');u=np.linspace(0,1,len(p));weight=np.maximum(0,1-((u-center)/radius)**2)**2;q=p+weight[:,None]*delta;need(np.array_equal(p[[0,-1]],q[[0,-1]]) and np.all(np.linalg.norm(np.diff(q,axis=0),axis=1)>1e-8),'repair changed root/tip or created zero segment');g['points_m']=q.tolist();report.append({'guide_id':gid,'max_displacement_m':float(np.linalg.norm(q-p,axis=1).max()),'root_unchanged':True,'tip_unchanged':True})
    return out,report

def run(master,source,specpath,out):
    need(not out.exists() and not out.resolve().is_relative_to(master.resolve()),'new output outside master required');h=load(master/'scalp/body-hair-handoff.json');irpath=source/'groom.hairir.json';binding_check(h,irpath,source/'groom-binding.json');spec=load(specpath);need(spec['source_hairir_sha256']==sha(irpath.read_bytes()),'stale repair source');ir,report=repair(load(irpath),spec);out.mkdir(parents=True);p=out/'groom.hairir.json';p.write_bytes(dump(ir));(out/'groom-binding.json').write_bytes(dump(binding_record(h,p)))
    for name in ('strand-settings.json','card-settings.json','fixture-spec.json'):(out/name).write_bytes((source/name).read_bytes())
    (out/'repair-spec.json').write_bytes(specpath.read_bytes());(out/'repair-report.json').write_bytes(dump({'status':'CANDIDATE_ONLY','source_hairir_sha256':spec['source_hairir_sha256'],'candidate_hairir_sha256':sha(p.read_bytes()),'changes':report,'requires_recompile_and_collision_qa':True}));return p

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('master',type=Path);p.add_argument('source',type=Path);p.add_argument('spec',type=Path);p.add_argument('out',type=Path);a=p.parse_args();print(run(a.master,a.source,a.spec,a.out))
