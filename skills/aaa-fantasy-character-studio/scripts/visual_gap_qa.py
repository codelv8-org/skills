"""Matched-camera scalp coverage QA and exact welded-body parity, not anatomy likeness."""
import argparse, json
from pathlib import Path
import numpy as np
from PIL import Image
from hair_ready import need, load, dump, sha
from body_rig import read_exact,evaluate
from render_masked import parts_from_glb,raster

VIEWS={'front':(0,0,1),'three_quarter':(1,.12,1),'side':(1,0,0),'back':(0,0,-1)}
CENTER=(0,1.65,0);SCALE=690;SIZE=512

def parity(previous,current):
    a=read_exact(previous/'body.glb');b=read_exact(current/'body.glb');u,ui,inv=np.unique(a['vertices'],axis=0,return_index=True,return_inverse=True);v,vi,jv=np.unique(b['vertices'],axis=0,return_index=True,return_inverse=True);need(np.array_equal(u,v) and np.array_equal(inv[a['triangles']],jv[b['triangles']]),'welded body changed');need(a['names']==b['names'] and a['parents']==b['parents'] and np.array_equal(a['inverse_bind'],b['inverse_bind']) and np.array_equal(a['translations'],b['translations']) and a['tracks'].keys()==b['tracks'].keys(),'body rig changed');errs=[]
    for clip in a['tracks']:
        need(a['tracks'][clip].keys()==b['tracks'][clip].keys() and all(np.array_equal(x,y) for k in a['tracks'][clip] for x,y in zip(a['tracks'][clip][k],b['tracks'][clip][k])),'animation changed')
        for ts in (0,.25,.5,.75,1):errs.append(float(np.max(np.linalg.norm(evaluate(a,clip,ts)[0][ui]-evaluate(b,clip,ts)[0][vi],axis=1))))
    need(max(errs)<=1e-6,'welded pose changed');return {'status':'PASS','welded_vertices':len(u),'triangles':len(a['triangles']),'welded_rest_exact':True,'pose_samples':len(errs),'max_pose_error_m':max(errs),'old_body_sha256':a['sha256'],'new_body_sha256':b['sha256']}

def scalp_masks(master,out):
    out.mkdir(parents=True,exist_ok=False);body=parts_from_glb(master/'body.glb');need(len(body)==1,'single body required');p=body[0];sf=np.asarray(load(master/'scalp-selection.json')['scalp_faces'],int);mask=np.zeros(len(p['t']),bool);mask[sf]=True;need(len(sf)==int(mask.sum()),'bad scalp selection');a={**p,'t':p['t'][~mask]};b={**p,'t':p['t'][mask],'label':3};stats={}
    for name,view in VIEWS.items():
        im,labels=raster([a,b],view,CENTER,SCALE,SIZE);roi=labels==3;need(roi.sum()>0,'empty scalp ROI');Image.fromarray(np.uint8(roi)*255).save(out/(name+'-scalp-mask.png'));im[roi]=(np.array([56,150,167])*.7+im[roi]*.3).astype('uint8');Image.fromarray(im).save(out/(name+'-scalp.png'));stats[name]=int(roi.sum())
    (out/'mask-report.json').write_bytes(dump({'scalp_sha256':load(master/'scalp/body-hair-handoff.json')['scalp']['sha256'],'view_pixels':stats,'center_m':CENTER,'scale':SCALE,'size':SIZE,'scope':'Exact visible authored scalp triangles in bald body; not human reference mask.'}));return stats

def coverage(masks,renderdir):
    report=load(renderdir/'render-report.json');need(report['center_m']==list(CENTER) and report['pixels_per_meter']==SCALE and report['size']==SIZE,'unmatched render camera');results={}
    for name,view in VIEWS.items():
        need(report['views'][name]['camera']==list(view),'unmatched render view');roi=np.asarray(Image.open(masks/(name+'-scalp-mask.png')))>0;label=np.asarray(Image.open(renderdir/(name+'-labels.png')));need(roi.shape==label.shape==(SIZE,SIZE) and np.all(np.isin(label,[0,1,2])),'bad label map');n=int(roi.sum());need(n>0,'empty ROI');hits=int((roi&(label==2)).sum());results[name]={'roi_pixels':n,'covered_pixels':hits,'coverage':hits/n}
    return {'glb_sha256':report['glb_sha256'],'views':results,'mean_coverage':float(np.mean([x['coverage'] for x in results.values()])),'scope':'Visible authored scalp coverage by hair pixels with actual MASK discard; not a likeness or hair density certificate.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('master',type=Path);p.add_argument('out',type=Path);p.add_argument('--previous',type=Path);p.add_argument('--renders',nargs='*',type=Path);a=p.parse_args();scalp_masks(a.master,a.out);q={'body_parity':parity(a.previous,a.master) if a.previous else None,'coverage':{r.name:coverage(a.out,r) for r in (a.renders or [])}};(a.out/'visual-gap-report.json').write_bytes(dump(q));print(json.dumps(q,indent=2))
if __name__=='__main__':main()
