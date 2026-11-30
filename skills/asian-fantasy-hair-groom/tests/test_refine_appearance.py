import copy, sys, tempfile, unittest
from pathlib import Path
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
import hair_ir as hi
import refine_appearance as ra
import root_repair as rr
import visual_feedback as vf

SRC=ROOT/'examples/native-strands';SCALP=SRC/'inputs/scalp.json';IP=SRC/'fitted.hairir.json'


def metric(score=.7, iou=.7, contour=.02, orientation=.8, coverage=.9, roi=.8):
    views={k:{'iou':iou,'symmetric_boundary_p95_head_fraction':contour} for k in ('side','back')}
    app={k:{'appearance_status':'COMPARABLE_DIAGNOSTIC','region_iou':{'crown':roi,'hairline':roi},'scales':[{'axial_agreement':orientation,'coverage':coverage} for _ in range(3)]} for k in views}
    return {'score':score,'mask':{'score':iou,'views':views},'appearance':app}

class Refinement(unittest.TestCase):
    def setUp(self):
        self.ir=hi.load(IP);self.cfg={'max_displacement_m':.015,'max_length_relative_change':.2,'min_gain':.001,'per_view_iou_drop_limit':.01}
    def test_gain(self):
        b=metric();self.assertTrue(ra.metrics_ok(b,b,metric(score=.75,iou=.75),self.cfg)[0])
    def test_no_gain(self):
        b=metric();self.assertFalse(ra.metrics_ok(b,b,b,self.cfg)[0])
    def test_worst_view_rollback(self):
        b=metric();n=metric(score=.9,iou=.8);n['mask']['views']['side']['iou']=.65
        self.assertFalse(ra.metrics_ok(b,b,n,self.cfg)[0])
    def test_contour_rollback(self):
        b=metric();n=metric(score=.9,iou=.8,contour=.03)
        self.assertFalse(ra.metrics_ok(b,b,n,self.cfg)[0])
    def test_regional_rollback(self):
        b=metric();n=metric(score=.9,iou=.8);n['appearance']['back']['region_iou']['crown']=.7
        self.assertFalse(ra.metrics_ok(b,b,n,self.cfg)[0])
    def test_low_evidence(self):
        b=metric();n=metric(score=None);n['appearance']['side']['appearance_status']='REVIEW_REQUIRED_LOW_EVIDENCE'
        self.assertFalse(ra.metrics_ok(b,b,n,self.cfg)[0])
    def test_scale_regression(self):
        b=metric();n=metric(score=.9);n['appearance']['side']['scales'][2]['coverage']=.7
        self.assertFalse(ra.metrics_ok(b,b,n,self.cfg)[0])
    def test_cumulative_regression(self):
        b=metric();inc=metric(score=.8,iou=.695);n=metric(score=.9,iou=.685)
        self.assertFalse(ra.metrics_ok(b,inc,n,self.cfg)[0])
    def test_guide_pins(self):
        p=vf.deform(self.ir,self.ir,'curtain',0,.003,.015,.2);ra.invariant(self.ir,p,self.cfg,set());self.assertEqual(hi.verify_bindings(p,SCALP)['status'],'PASS')
    def test_unauthorized_root(self):
        patch=hi.load(ROOT/'examples/game-lod/reviewed-root-patch.json');patch['operations'][0]['op']='move';p,_=rr.apply(self.ir,SCALP,patch)
        with self.assertRaises(ValueError): ra.invariant(self.ir,p,self.cfg,set())
    def test_reviewed_root(self):
        patch=hi.load(ROOT/'examples/game-lod/reviewed-root-patch.json');op=patch['operations'][0];g=self.ir['guides'][0];op.update(op='move',triangle=g['root_binding']['triangle'],barycentric=[.15,.15,.7],max_shift_m=.01);p,r=rr.apply(self.ir,SCALP,patch)
        ra.invariant(self.ir,p,self.cfg,{g['id']});self.assertEqual(r['changes'][0]['tip_shift_m'],0);self.assertEqual(hi.verify_bindings(p,SCALP)['status'],'PASS')
    def test_displacement_bound(self):
        p=vf.deform(self.ir,self.ir,'curtain',0,.025,.03,.2)
        with self.assertRaises(ValueError): ra.invariant(self.ir,p,self.cfg,set())
    def test_image_hash_and_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);p=base/'roi.png';Image.fromarray(np.ones((128,128),np.uint8)*255).save(p)
            self.assertTrue(ra.read_image(base,{'path':p.name,'sha256':hi.digest(p)},128,True).all())
            with self.assertRaises(ValueError): ra.read_image(base,{'path':p.name,'sha256':'0'*64},128,True)
            with self.assertRaises(ValueError): ra.read_image(base,{'path':'../roi.png','sha256':hi.digest(p)},128,True)
    def test_image_nonbinary(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);p=base/'roi.png';Image.fromarray(np.ones((128,128),np.uint8)*128).save(p)
            with self.assertRaises(ValueError): ra.read_image(base,{'path':p.name,'sha256':hi.digest(p)},128,True)

if __name__=='__main__':unittest.main()
