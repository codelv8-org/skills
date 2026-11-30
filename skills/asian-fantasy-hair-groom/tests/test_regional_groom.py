import sys, unittest
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
import regional_groom as r
import anatomical_groom as a
import hair_ir as hi

class Regional(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sc=hi.load(r.SCALP);cls.v=np.array(sc['vertices_m']);cls.f=np.array(sc['triangles']);cls.p,cls.meta,cls.ids,cls.q=r.build(cls.v,cls.f,n=128);cls.planes=a.scalp_planes(cls.v,cls.f)
    def test_allocation(self):
        q=r.allocate([1,2,3,4,5],[1,1,1,1,1],128);self.assertEqual(sum(q),128);self.assertTrue((q>0).all())
    def test_regions_and_bindings(self):
        self.assertEqual(len(self.p),128);self.assertEqual(sum(self.q),128);self.assertEqual(len(set(np.concatenate(self.ids))),sum(map(len,self.ids)));self.assertTrue(all(m['triangle'] in self.ids[r.REGIONS.index(m['region'])] for m in self.meta));self.assertEqual(hi.verify_bindings(r.hairir(self.p,self.meta,r.SCALP),r.SCALP)['status'],'PASS')
    def test_collision(self):
        n,d,_=self.planes;self.assertFalse(a.segment_hits(self.p[:,:-1],self.p[:,1:],n,d).any())
    def test_tie_join(self):
        ir=r.hairir(self.p,self.meta,r.SCALP);by={x['id']:x for x in ir['guides']};self.assertEqual(len(ir['anchors']),sum(m['tie_index'] is not None for m in self.meta))
        for i,m in enumerate(self.meta):
            g=by[f'fiber-{i:04d}'];q=g['points_m'] if m['tie_index'] is None else g['points_m']+by[g['id']+'-tail']['points_m'][1:];np.testing.assert_array_equal(q,self.p[i])
    def test_pose(self):
        q,report=r.move_bundle(self.p,self.meta,[.003,.004,.003],self.planes);self.assertEqual(report['crossing_segments'],0);self.assertLess(report['max_junction_error_m'],1e-8);np.testing.assert_array_equal(q[:,[0,-1]],self.p[:,[0,-1]]);idx=[i for i,m in enumerate(self.meta) if m['tie_index'] is None];np.testing.assert_array_equal(q[idx],self.p[idx])
    def test_motion_bound(self):
        with self.assertRaises(ValueError):r.move_bundle(self.p,self.meta,[1,0,0],self.planes)
    def test_wrong_template(self):
        with self.assertRaises(ValueError):r.build(self.v*2,self.f,n=128)
    def test_nonconvex_coupon(self):self.assertEqual(r.coupon()['flags'],[3,0,2,1])
    def test_nonconvex_open(self):
        with self.assertRaises(ValueError):r.nonconvex_audit(self.v,self.f[:-1],[[0,0,0]],[[1,1,1]])
    def test_deterministic(self):
        p,m,_,_=r.build(self.v,self.f,n=128);np.testing.assert_array_equal(p,self.p);self.assertEqual(m,self.meta)

if __name__=='__main__':unittest.main()
