import copy,sys,unittest
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
import anatomical_groom as a
import anatomical_fixture as fx
import dense_native as dn
import hair_ir as hi

class Anatomical(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sp=fx.SRC/'inputs/scalp.json';cls.ir=hi.load(fx.SRC/'fitted.hairir.json');cls.cfg=fx.reviewed_fixture(cls.ir,cls.sp);cls.v,cls.f,cls.pl=a.contract(cls.ir,cls.sp,cls.cfg);cls.baseline=dn.interpolate(cls.ir,hi.load(cls.sp));cls.candidate=a.distribute(cls.ir,cls.v,cls.f,cls.pl,cls.cfg)
    def test_between_knots_collision(self):
        n=np.r_[np.eye(3),-np.eye(3)];d=np.full(6,-1.);p=np.array([[-2.,0,0],[-2,2,0],[-1,0,0],[1,0,0]]);q=np.array([[2.,0,0],[2,2,0],[-2,0,0],[2,0,0]]);np.testing.assert_array_equal(a.segment_hits(p,q,n,d),[True,False,False,False])
    def test_segment_distances(self):
        p=np.array([[0.,0,0],[0,0,0],[0,0,0]]);q=np.array([[1.,0,0],[1,0,0],[0,0,0]]);r=np.array([[.5,-1,0],[0,2,0],[2,0,0]]);s=np.array([[.5,1,0],[1,2,0],[3,0,0]]);np.testing.assert_allclose(a.segment_distance(p,q,r,s),[0,2,2],atol=1e-10)
    def test_open_scalp_refused(self):
        with self.assertRaises(ValueError):a.scalp_planes(self.v,self.f[:-1])
    def test_wrong_hash(self):
        cfg=copy.deepcopy(self.cfg);cfg['scalp_sha256']='0'*64
        with self.assertRaises(ValueError):a.contract(self.ir,self.sp,cfg)
    def test_root_map_refused(self):
        cfg=copy.deepcopy(self.cfg);cfg['regions']['curtain']['faces']=[self.cfg['regions']['curtain']['faces'][0]]
        with self.assertRaises(ValueError):a.contract(self.ir,self.sp,cfg)
    def test_density_and_repair(self):
        b=a.metrics(self.baseline,self.v,self.f,self.pl,self.cfg);c=a.metrics(self.candidate,self.v,self.f,self.pl,self.cfg);self.assertEqual(c['curves'],b['curves']);self.assertEqual(c['occupied_faces'],118);self.assertEqual(c['interior_crossing_segments'],0);self.assertLess(c['capsule_overlap']['overlap_pairs'],b['capsule_overlap']['overlap_pairs']);self.assertLess(c['root_error_m'],1e-7)
    def test_source_roots_and_tips(self):
        for g,r in zip(self.ir['guides'],self.candidate[:14]):np.testing.assert_array_equal(r[0][[0,-1]],np.array(g['points_m'])[[0,-1]])
    def test_deterministic(self):
        other=a.distribute(self.ir,self.v,self.f,self.pl,self.cfg);self.assertTrue(all(np.array_equal(x[0],y[0]) for x,y in zip(self.candidate,other)))
    def test_tie_motion(self):
        t=fx.make_tie(self.ir);target=np.array(t['anchors'][0]['position_m'])+[.005,.007,.003];r,rep=a.tie_translate(t,self.sp,{'junction':target.tolist()});self.assertEqual(rep['max_junction_error_m'],0);self.assertEqual(t['guides'][0]['points_m'][0],r['guides'][0]['points_m'][0]);self.assertEqual(t['guides'][1]['points_m'][-1],r['guides'][1]['points_m'][-1])
    def test_tie_reject_large(self):
        t=fx.make_tie(self.ir)
        with self.assertRaises(ValueError):a.tie_translate(t,self.sp,{'junction':[10,10,10]})
    def test_tie_reject_missing(self):
        with self.assertRaises(ValueError):a.tie_translate(fx.make_tie(self.ir),self.sp,{})
if __name__=='__main__':unittest.main()
