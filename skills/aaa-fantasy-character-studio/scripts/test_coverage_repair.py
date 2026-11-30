import copy, unittest
import numpy as np
from coverage_repair import score, lift_bad_guides, select_roots, VIEWS
from render_masked import raster
from fast_masked import raster_fast

class Coverage(unittest.TestCase):
    def setUp(self):
        self.base={'glb_sha256':'a','views':{k:{'roi_pixels':100,'covered_pixels':70,'coverage':.70} for k in VIEWS},'mean_coverage':.70};self.trial={'glb_sha256':'b','views':{k:{'roi_pixels':100,'covered_pixels':92,'coverage':.92} for k in VIEWS},'mean_coverage':.92};self.qa={'status':'DIAGNOSTIC_PASS','glb_sha256':'b','qa':{'status':'PASS_SAMPLED','pose_count':13,'penetrating_samples':0,'penetration_threshold_m':.001,'max_root_error_m':1e-7,'max_penetration_m':.0009,'total_samples':123}}
    def test_gate_pass(self): self.assertTrue(score(self.base,self.trial,self.qa)['passed_synthetic_coverage_gate']);self.assertEqual(score(self.base,self.trial,self.qa)['production_visual_acceptance'],'REVIEW_REQUIRED')
    def test_hash_reject(self):
        self.qa['glb_sha256']='stale';self.assertRaises(ValueError,score,self.base,self.trial,self.qa)
    def test_regression_reject(self):
        self.trial['views']['back'].update(covered_pixels=69,coverage=.69);self.trial['mean_coverage']=(.92*3+.69)/4;self.assertFalse(score(self.base,self.trial,self.qa)['eligible_diagnostic'])
    def test_all_view_required(self):
        self.trial['views']['back'].update(covered_pixels=89,coverage=.89);self.trial['mean_coverage']=(.92*3+.89)/4;r=score(self.base,self.trial,self.qa);self.assertTrue(r['eligible_diagnostic']);self.assertFalse(r['passed_synthetic_coverage_gate'])
    def test_collision_reject(self):
        self.qa['qa']['penetrating_samples']=1;self.assertFalse(score(self.base,self.trial,self.qa)['eligible_diagnostic'])
    def test_roots_only_reject(self):
        self.qa['qa'].update(status='NOT_TESTED',total_samples=0,penetrating_samples=None);self.qa['status']='REVIEW_REQUIRED';self.assertFalse(score(self.base,self.trial,self.qa)['eligible_diagnostic'])
    def test_count_mismatch(self):
        self.trial['views']['back']['covered_pixels']=93;self.assertRaises(ValueError,score,self.base,self.trial,self.qa)
    def test_roi_mismatch(self):
        self.trial['views']['back'].update(roi_pixels=200,covered_pixels=184);self.assertRaises(ValueError,score,self.base,self.trial,self.qa)
    def test_bounded_lift(self):
        ir={'guides':[{'id':'base-000','points_m':[[0,.008,.23],[0,.02,.24],[0,.04,.24]]},{'id':'wrap-000','points_m':[[1,2,3]]}]};r,changes=lift_bad_guides(ir,{'base-000':.003});self.assertEqual(r['guides'][0]['points_m'][0],ir['guides'][0]['points_m'][0]);self.assertEqual(r['guides'][1],ir['guides'][1]);self.assertLessEqual(changes[0]['max_displacement_m'],.014);self.assertNotEqual(r,ir)
    def test_wrong_guide_reject(self): self.assertRaises(ValueError,lift_bad_guides,{'guides':[{'id':'wrap-000'}]},{'wrap-000':.003})
    def test_out_of_bound_reject(self): self.assertRaises(ValueError,lift_bad_guides,{'guides':[{'id':'base-000','points_m':[[0,.008,.23],[0,.02,.24]]}]},{'base-000':.02})
    def test_raster_mask_parity(self):
        v=np.array([[-.2,-.2,0.],[.2,-.2,0.],[.0,.2,0.]])
        part={'v':v,'t':np.array([[0,1,2]]),'n':np.tile([0.,0.,1.],(3,1)),'uv':None,'rgba':None,'cutoff':None,'factor':[1.,1.,1.,1.],'hair':False}
        hair={**part,'v':v+[0,0,.01],'hair':True,'uv':np.array([[0.,0.],[1.,0.],[.5,1.]]),'rgba':np.array([[[1.,1.,1.,0.],[1.,1.,1.,1.]],[[1.,1.,1.,0.],[1.,1.,1.,1.]]]),'cutoff':.35}
        a=raster([part,hair],(0,0,1),(0,0,0),64,64);b=raster_fast([part,hair],(0,0,1),(0,0,0),64,64);np.testing.assert_array_equal(a[1],b[1]);self.assertGreater(int((b[1]==2).sum()),0)
if __name__=='__main__':unittest.main()
