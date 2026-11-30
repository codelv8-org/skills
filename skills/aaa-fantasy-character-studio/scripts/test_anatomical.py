"""v3.1 CPU geometry/visual feedback regressions; no production anatomy certification."""
import copy, json, math, tempfile, unittest
from pathlib import Path
from anatomical_body import default_spec,settings,generate,surface_metrics,collapse_micro_edges
from body_feedback import choose, mask_metrics, targets, CAMERA
from hair_ready import build, dump, sha
try:
    import numpy as np
    import scipy
    import skimage
    DEPS=True
except ImportError:
    DEPS=False

class ContractTests(unittest.TestCase):
    def test_default_contract(self): self.assertEqual(settings(default_spec())['height_m'],1.833)
    def test_bad_bounds(self):
        a=default_spec();a['parameters']['head_scale']=1.4
        with self.assertRaises(ValueError):settings(a)
    def test_nonfinite(self):
        a=default_spec();a['parameters']['waist_scale']=float('nan')
        with self.assertRaises(ValueError):settings(a)
    def test_bool_numeric_rejected(self):
        a=default_spec();a['parameters']['head_scale']=True
        with self.assertRaises(ValueError):settings(a)
    def test_invalid_revision(self):
        a=default_spec();a['scalp_revision']=0
        with self.assertRaises(ValueError):settings(a)
    def test_missing_parameter(self):
        a=default_spec();del a['parameters']['face_relief']
        with self.assertRaises(ValueError):settings(a)
    def test_invalid_step(self):
        a=default_spec();a['step_m']=.001
        with self.assertRaises(ValueError):settings(a)
    def test_unknown_field(self):
        a=default_spec();a['unreviewed']=True
        with self.assertRaises(ValueError):settings(a)

@unittest.skipUnless(DEPS,'optional CPU anatomy dependencies absent')
class AnatomyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.ir,cls.sel,cls.stats=generate(default_spec())
    def test_continuous(self):
        self.assertEqual(len(self.ir['parts']),1);self.assertEqual(self.stats['connected_components'],1);self.assertEqual(self.stats['euler_characteristic'],2)
    def test_topology(self):
        for k in ('boundary_edges','nonmanifold_edges','winding_imbalanced_edges','duplicate_faces','degenerate_faces','unused_vertices'):self.assertEqual(self.stats[k],0)
    def test_height(self):self.assertAlmostEqual(self.stats['height_m'],1.833,places=7)
    def test_micro_repair_bound(self):self.assertLessEqual(self.stats['micro_edge_repair']['max_displacement_m'],2e-5)
    def test_scalp_handoff(self):
        raw,h=build(self.ir,self.sel,sha(dump(self.ir)));self.assertEqual(h['scalp']['sha256'],sha(raw));self.assertEqual(h['qa']['attachment_uv_overlap_pairs'],0);self.assertEqual(h['qa']['rigid_head_weights'],'PASS')
    def test_no_hair(self):self.assertEqual(self.sel['part_roles'],{'continuous_body':'body'})
    def test_duplicate_face_rejected(self):
        a=self.ir['parts'][0];m=surface_metrics(a['positions'],a['faces']+[a['faces'][0]]);self.assertEqual(m['status'],'FAIL');self.assertGreater(m['duplicate_faces'],0)
    def test_open_face_rejected(self):
        a=self.ir['parts'][0];m=surface_metrics(a['positions'],a['faces'][1:]);self.assertEqual(m['status'],'FAIL');self.assertGreater(m['boundary_edges'],0)
    def test_exact_deterministic_source(self):
        a,b,_=generate(default_spec());self.assertEqual(sha(dump(a)),sha(dump(self.ir)));self.assertEqual(sha(dump(b)),sha(dump(self.sel)))
    def test_grid_budget(self):
        from anatomical_body import Field
        with self.assertRaises(ValueError):Field(.004)

class FeedbackTests(unittest.TestCase):
    def setUp(self):
        self.base={'candidate':'baseline','glb_sha256':'a','scalp_sha256':'b','scalp_revision':1,'spec':default_spec(),'scores':{'front':{'iou':.8,'symmetric_contour_error_px':1.},'side':{'iou':.8,'symmetric_contour_error_px':1.}},'mean_iou':.8};self.m={'allowed_parameter_delta':{'waist_scale':.15},'min_mean_iou_gain':.005,'max_per_view_iou_drop':0,'max_contour_increase_px':0}
    def trial(self):
        t=copy.deepcopy(self.base);t.update(candidate='trial',glb_sha256='c',scalp_sha256='d',scalp_revision=2,mean_iou=.9);t['spec']['parameters']['waist_scale']=1.1;t['spec']['scalp_revision']=2
        t['scores']={v:{'iou':.9,'symmetric_contour_error_px':.5} for v in ('front','side')};return t
    def test_accept(self):self.assertEqual(choose(self.base,[self.trial()],self.m)['decision'],'ACCEPT_TRIAL')
    def test_view_regression_rejected(self):
        t=self.trial();t['scores']['side']['iou']=.7;self.assertEqual(choose(self.base,[t],self.m)['decision'],'ROLLBACK_BASELINE')
    def test_contour_regression_rejected(self):
        t=self.trial();t['scores']['side']['symmetric_contour_error_px']=1.1;self.assertEqual(choose(self.base,[t],self.m)['decision'],'ROLLBACK_BASELINE')
    def test_unapproved_parameter_rejected(self):
        t=self.trial();t['spec']['parameters']['head_scale']=1.01;self.assertEqual(choose(self.base,[t],self.m)['decision'],'ROLLBACK_BASELINE')
    def test_scalp_revision_rejected(self):
        t=self.trial();t['scalp_revision']=1;self.assertEqual(choose(self.base,[t],self.m)['decision'],'ROLLBACK_BASELINE')
    def test_identity_rejected(self):
        t=self.trial();t['spec']['character_id']='another';self.assertEqual(choose(self.base,[t],self.m)['decision'],'ROLLBACK_BASELINE')
    def test_insufficient_gain(self):
        t=self.trial();t['mean_iou']=.801;self.assertEqual(choose(self.base,[t],self.m)['decision'],'ROLLBACK_BASELINE')
    @unittest.skipUnless(DEPS,'optional CPU dependencies absent')
    def test_mask_metrics(self):
        a=np.zeros((32,32),dtype=bool);a[8:24,8:24]=True;b=np.roll(a,1,axis=0);r=mask_metrics(a,a);self.assertEqual(r['iou'],1);self.assertEqual(r['symmetric_contour_error_px'],0);self.assertLess(mask_metrics(a,b)['iou'],1)
    @unittest.skipUnless(DEPS,'optional CPU dependencies absent')
    def test_empty_mask_rejected(self):
        a=np.zeros((32,32),dtype=bool)
        with self.assertRaises(ValueError):mask_metrics(a,a)
    @unittest.skipUnless(DEPS,'optional CPU dependencies absent')
    def test_target_contract_hash_and_camera(self):
        with tempfile.TemporaryDirectory() as tmp:
            r=Path(tmp);a=np.zeros((512,512),dtype=np.uint8);a[100:200,100:200]=1;np.save(r/'target.npy',a);raw=(r/'target.npy').read_bytes();m={'schema_version':'1.0.0','approved':True,'basis':'test','camera':CAMERA,'views':[{'view':v,'mask':'target.npy','sha256':sha(raw),'roi_xyxy':[0,0,512,512],'evidence':'authored_target','basis':'test'} for v in ('front','side')],**self.m};p=r/'m.json';p.write_bytes(dump(m));self.assertEqual(len(targets(p)[1]),2)
            m['views'][0]['sha256']='bad';p.write_bytes(dump(m));self.assertRaises(ValueError,targets,p)
            m['views'][0]['sha256']=sha(raw);m['camera']={**CAMERA,'pixels_per_meter':229};p.write_bytes(dump(m));self.assertRaises(ValueError,targets,p)

if __name__=='__main__':unittest.main()
