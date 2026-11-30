"""Compare two exact exported GLBs with identical geometry, materials and motion.
Strictly reject per-clip distortion regression or changed test scenarios.
"""
import argparse,json
from pathlib import Path
import numpy as np
from hair_ready import need,load,dump,sha
from body_rig import read_exact,evaluate,pose_metrics


def compare(a,b):
    ar=load(a/'qa.json');br=load(b/'qa.json');ad=read_exact(a/'body.glb');bd=read_exact(b/'body.glb');need(ar['scalp_sha256']==br['scalp_sha256'],'scalp changed')
    for k in ('vertices','triangles','uv','normal','tangent','translations','inverse_bind'):need(np.array_equal(ad[k],bd[k]),'candidate changed '+k)
    need(ad['names']==bd['names'] and ad['parents']==bd['parents'],'skeleton changed');need(ad['tracks'].keys()==bd['tracks'].keys(),'clip set changed')
    for clip in ad['tracks']:
        need(ad['tracks'][clip].keys()==bd['tracks'][clip].keys(),'clip joints changed')
        for j,(times,values) in ad['tracks'][clip].items():need(np.array_equal(times,bd['tracks'][clip][j][0]) and np.array_equal(values,bd['tracks'][clip][j][1]),'pose angles/times changed')
    for file in ('basecolor.png','normal.png','orm.png'):need(sha((a/'textures'/file).read_bytes())==sha((b/'textures'/file).read_bytes()),'texture changed')
    per={};sums=[0,0];eligible=True
    for name in ad['tracks']:
        results=[]
        for d in (ad,bd):
            values=[pose_metrics(d['vertices'],evaluate(d,name,t)[0],d['triangles']) for t in (0,.25,.5,.75,1)];results.append({'worst_extreme_faces':max(x['extreme_area_faces'] for x in values),'worst_collapsed_faces':max(x['collapsed_faces'] for x in values),'max_area_ratio':max(x['max_area_ratio'] for x in values),'min_area_ratio':min(x['min_area_ratio'] for x in values)})
        for i,r in enumerate(results):sums[i]+=r['worst_extreme_faces']
        ok=results[1]['worst_extreme_faces']<=results[0]['worst_extreme_faces'] and results[1]['worst_collapsed_faces']==0;eligible&=ok;per[name]={'baseline':results[0],'candidate':results[1],'nonregression':ok}
    eligible&=sums[1]<sums[0];return {'decision':'ACCEPT_DIAGNOSTIC_TRIAL' if eligible else 'RETAIN_BASELINE','baseline_glb_sha256':ad['sha256'],'candidate_glb_sha256':bd['sha256'],'scalp_sha256':ar['scalp_sha256'],'sum_worst_extreme_faces':sums,'per_clip':per,'same_rest_geometry_uv_tangent_material_maps_and_motion':True,'limitations':'Area-ratio metric only; no collision or production pose acceptance. Extreme faces remain review-required.'}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('baseline',type=Path);p.add_argument('candidate',type=Path);p.add_argument('report',type=Path);a=p.parse_args();need(not a.report.exists(),'report exists');r=compare(a.baseline,a.candidate);a.report.write_bytes(dump(r));print(json.dumps(r,indent=2));raise SystemExit(0 if r['decision']=='ACCEPT_DIAGNOSTIC_TRIAL' else 1)
