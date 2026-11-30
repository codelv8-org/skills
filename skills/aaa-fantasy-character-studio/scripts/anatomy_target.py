"""Reproduce the explicitly authored, synthetic ROI benchmark (not image evidence)."""
import argparse
from pathlib import Path
from body_feedback import CAMERA
from hair_ready import dump,sha

def make(out):
    import numpy as np
    from skimage.draw import polygon
    out.mkdir(parents=True,exist_ok=False);views=[]
    for name,roi,left,right in [
      ('front',[210,184,302,232],[(218,184),(221,192),(223,200),(224,208),(224,216),(223,224),(221,232)],[(293,184),(290,192),(288,200),(287,208),(287,216),(288,224),(290,232)]),
      ('side',[210,132,300,176],[(240,132),(237,138),(234,145),(234,152),(234,160),(234,168),(234,176)],[(276,132),(279,138),(281,145),(282,152),(283,160),(282,168),(280,176)])]:
        pts=np.array(left+right[::-1]);rr,cc=polygon(pts[:,1],pts[:,0],shape=(512,512));m=np.zeros((512,512),dtype=np.uint8);m[rr,cc]=1;p=out/(name+'.npy');np.save(p,m);views.append({'view':name,'mask':p.name,'sha256':sha(p.read_bytes()),'roi_xyxy':roi,'evidence':'authored_target','basis':'Explicit manually drawn contour in fixed camera: '+('waist breadth' if name=='front' else 'anterior chest relief')+'; synthetic and not independent reference likeness.'})
    m={'schema_version':'1.0.0','approved':True,'basis':'Synthetic contour target drawn for scoped visual repair after first candidate review; no real reference image, no hidden depth inference. Face relief is an authored unscored edit.','camera':CAMERA,'views':views,'allowed_parameter_delta':{'waist_scale':.15,'chest_relief':.30,'face_relief':.30},'min_mean_iou_gain':.005,'max_per_view_iou_drop':.0,'max_contour_increase_px':.0};(out/'manifest.json').write_bytes(dump(m));return out/'manifest.json'
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('out',type=Path);a=p.parse_args();print(make(a.out))
