import copy, sys, tempfile, unittest
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
import production_density as pd
import regional_groom as rg
import scalp_completion as sc
import hair_ir as hi

class ProductionDensity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        mesh=hi.load(rg.SCALP);cls.v=np.array(mesh['vertices_m']);cls.f=np.array(mesh['triangles']);cls.p,cls.m,ids,q=rg.build(cls.v,cls.f,True);cls.r=np.broadcast_to(np.linspace(.00055,.00010,36),(768,36)).copy();cls.labels=rg.labels((cls.v[cls.f].mean(1)-rg.CENTER)/rg.AXES);cls.q,cls.s,cls.b,cls.stats=pd.expand(cls.p,cls.r,cls.m,cls.v,cls.f,cls.labels,1024)
    def test_retains_master_and_ties(self):
        np.testing.assert_array_equal(self.q[:768],self.p);self.assertTrue(all(m['method']=='retained_guide' for m in self.b[:768]));self.assertEqual(self.stats['centerline_crossings'],0)
    def test_budget_rejected(self):
        for count in (767,769,8193,1024.0):
            with self.assertRaises(ValueError):pd.expand(self.p,self.r,self.m,self.v,self.f,self.labels,count)
    def test_bound_children(self):
        for m,p in zip(self.b,self.q):
            self.assertGreaterEqual(self.labels[m['triangle']],0);np.testing.assert_allclose(p[0],np.array(m['barycentric'])@self.v[self.f[m['triangle']]],atol=1e-10);self.assertAlmostEqual(sum(m['weights']),1);self.assertTrue(all(self.m[i]['region']==m['region'] and self.m[i]['tie_index']==m['tie_index'] for i in m['parents']))
    def test_deterministic(self):
        q,s,b,r=pd.expand(self.p,self.r,self.m,self.v,self.f,self.labels,1024);np.testing.assert_array_equal(q,self.q);np.testing.assert_array_equal(s,self.s);self.assertEqual(b,self.b)
    def test_radius_and_accounting(self):
        self.assertEqual(self.stats['curves']+self.stats['rejected_children'],1024);self.assertEqual(self.stats['children'],len(self.q)-768);self.assertTrue(np.all(self.s>0));self.assertEqual(self.stats['array_bytes'],self.q.nbytes+self.s.nbytes)
    def test_exact_source_reject_modified(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'src';mesh=hi.load(rg.SCALP);v=np.array(mesh['vertices_m']);f=np.array(mesh['triangles']);p,m,ids,q=rg.build(v,f,True);rg.export(p,m,ids,q,v,f,rg.SCALP,out);a,*_=pd.load_source(out,rg.SCALP);np.testing.assert_array_equal(a,p);data=np.load(out/'curves.npz',allow_pickle=False);r=data['radius_m'];p=p.copy();p[0,1,0]+=.001;np.savez_compressed(out/'curves.npz',points_m=p,radius_m=r)
            with self.assertRaises(ValueError):pd.load_source(out,rg.SCALP)
    def test_visible_cap_is_independent_of_hair(self):
        with tempfile.TemporaryDirectory() as d:
            a=pd.draw_views(self.p,self.r,self.v,self.f,self.labels,Path(d)/'a',320);b=pd.draw_views(self.q,self.s,self.v,self.f,self.labels,Path(d)/'b',320)
            for k in a:self.assertEqual(a[k]['visible_cap_pixels'],b[k]['visible_cap_pixels']);self.assertLessEqual(b[k]['covered_cap_pixels'],b[k]['visible_cap_pixels']);self.assertGreaterEqual(b[k]['coverage'],0)
if __name__=='__main__':unittest.main()
