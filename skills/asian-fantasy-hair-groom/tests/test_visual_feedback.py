import copy,pathlib,sys,tempfile,unittest, numpy as np
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
import hair_ir as hi, strand_cards as sc, adaptive_lod as al, visual_feedback as vf
from backend_router import route,discover_local
OLD=ROOT/'examples/native-strands';NEW=ROOT/'examples/visual-feedback';SCALP=OLD/'inputs/scalp.json';IP=NEW/'perturbed.hairir.json'
class Feedback(unittest.TestCase):
 def setUp(self):self.cfg=hi.load(NEW/'feedback-contract.json');self.ir=hi.load(IP)
 def test_verified_contract(self):m,v=vf.validate_contract(self.cfg,NEW,IP,SCALP);self.assertEqual(len(m),4)
 def test_unreviewed(self):self.cfg['approved']=False;self.assertRaises(ValueError,vf.validate_contract,self.cfg,NEW,IP,SCALP)
 def test_uncalibrated(self):self.cfg['camera_verified']=False;self.assertRaises(ValueError,vf.validate_contract,self.cfg,NEW,IP,SCALP)
 def test_bad_mask_hash(self):self.cfg['views'][0]['mask_sha256']='0'*64;self.assertRaises(ValueError,vf.validate_contract,self.cfg,NEW,IP,SCALP)
 def test_single_view(self):self.cfg['views']=self.cfg['views'][:1];self.assertRaises(ValueError,vf.validate_contract,self.cfg,NEW,IP,SCALP)
 def test_parallel_views(self):
  for x in self.cfg['views']:x['angle_deg']=0
  self.assertRaises(ValueError,vf.validate_contract,self.cfg,NEW,IP,SCALP)
 def test_bounded_deform_pins(self):
  q=vf.deform(self.ir,self.ir,'curtain',0,-.005,.025,.15);self.assertEqual(hi.verify_bindings(q,SCALP)['status'],'PASS');self.assertEqual([g['points_m'][0] for g in q['guides']],[g['points_m'][0] for g in self.ir['guides']]);self.assertNotEqual(q['guides'][0]['points_m'][-1],self.ir['guides'][0]['points_m'][-1])
 def test_displacement_bound(self):self.assertRaises(ValueError,vf.deform,self.ir,self.ir,'curtain',0,.03,.001,.15)
 def test_identity(self):m,v=vf.validate_contract(self.cfg,NEW,IP,SCALP);q=vf.evaluate(m,m,v,self.cfg['head_height_px']);self.assertEqual(q['min_iou'],1);self.assertEqual(q['score'],1)
 def test_regression_reject(self):
  q={'score':.5,'max_p95_head_fraction':.02,'views':{'front':{'iou':.5},'side':{'iou':.8}}};r=copy.deepcopy(q);r['score']=.6;r['views']['side']['iou']=.5;self.assertFalse(vf.accepts(q,r,self.cfg))
 def test_real_feedback(self):
  q=hi.load(NEW/'feedback-report.json');self.assertGreater(q['selected_metrics']['score'],q['baseline']['score']);self.assertEqual(q['target_mask_gate'],'REVIEW_REQUIRED');self.assertTrue(q['requires_human_visual_approval']);self.assertTrue(any(x.get('decision')=='ROLLBACK' for x in q['proposals']));self.assertEqual(hi.digest(NEW/'selected-master/strands.glb'),next(x['glb_sha256'] for x in q['proposals'] if x['id']==q['selected']))
 def test_narrow_rollback(self):q=hi.load(NEW/'narrow-search-rollback.json');self.assertEqual(q['selected'],'baseline');self.assertEqual(q['selected_metrics'],q['baseline'])
class Adaptive(unittest.TestCase):
 @classmethod
 def setUpClass(cls):ir,p,r,m,e=sc.load_master(OLD/'v04',OLD/'fitted.hairir.json',SCALP);cls.fits=[sc.fit_cluster(p[idx],r[idx],quarter_turn=bool(k[-1])) for k,idx in sc.clusters(m,2,'cross_project')]
 def test_budget(self):k,q=al.allocate(self.fits,8);self.assertEqual(sum(map(len,k)),224);self.assertTrue(all(x[0]==0 and x[-1]==1 and np.all(np.diff(x)>0) for x in k));self.assertLess(q['adaptive_max_error_m'],q['uniform_max_error_m'])
 def test_minimum(self):k,q=al.allocate(self.fits,3);self.assertTrue(all(len(x)==3 for x in k))
 def test_determinism(self):a,_=al.allocate(self.fits,6);b,_=al.allocate(self.fits,6);self.assertTrue(all(np.array_equal(x,y) for x,y in zip(a,b)))
 def test_invalid(self):self.assertRaises(ValueError,al.allocate,[],5);self.assertRaises(ValueError,al.allocate,self.fits,2)
 def test_reimport_same_budget(self):
  q=hi.load(NEW/'adaptive/card-lod-report.json');self.assertEqual([x['triangles'] for x in q['lods']],[840,392,168]);self.assertTrue(all(x['glb_reimport']=='PASS' and x['embedded_rgba_exact'] for x in q['lods']))
 def test_actual_selection(self):
  q=hi.load(NEW/'selected-lods/selection.json')['lods'];self.assertEqual(q['LOD0']['source'],'uniform');self.assertEqual(q['LOD2']['source'],'adaptive');self.assertTrue(all(hi.digest(NEW/'selected-lods'/f'{k}.glb')==v['sha256']==v['source_sha256'] for k,v in q.items()))
 def test_narrow_capabilities(self):m=discover_local('hosted');self.assertEqual(route(m,['adaptive_card_lods','bounded_mask_refinement'])['selected'],'native_python');self.assertEqual(route(m,['native_groom'])['status'],'BLOCKED')
if __name__=='__main__':unittest.main()
