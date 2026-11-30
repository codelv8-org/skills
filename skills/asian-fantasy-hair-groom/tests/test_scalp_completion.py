import copy, sys, tempfile, unittest
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
import scalp_completion as sc
import regional_groom as rg
import hair_ir as hi

class ScalpCompletion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        mesh=hi.load(rg.SCALP);cls.v=np.array(mesh['vertices_m']);cls.f=np.array(mesh['triangles']);cls.prior,cls.meta,cls.ids,cls.counts,cls.truth,cls.train,cls.audit,cls.c,cls.reg,cls.missing=sc.benchmark_inputs(cls.v,cls.f);cls.approved=dict(zip(rg.REGIONS,cls.ids))
    def registration(self,r=None):
        r=r or self.reg;return sc.register(r['source_m'],r['target_m'],r['holdout_source_m'],r['holdout_target_m'])
    def test_metric_registration(self):
        T,r=self.registration();self.assertAlmostEqual(r['scale'],1.07,places=3);self.assertGreater(r['det_rotation'],.999);self.assertLess(r['holdout_rms_m'],.0005)
    def test_reflection_rejected(self):
        r=copy.deepcopy(self.reg);r['source_m']=(-np.array(r['source_m'])).tolist();r['holdout_source_m']=(-np.array(r['holdout_source_m'])).tolist()
        with self.assertRaises(ValueError):self.registration(r)
    def test_coplanar_rejected(self):
        r=copy.deepcopy(self.reg);a=np.array(r['source_m']);a[:,2]=0;r['source_m']=a.tolist()
        with self.assertRaises(ValueError):self.registration(r)
    def test_holdout_residual_rejected(self):
        r=copy.deepcopy(self.reg);r['holdout_target_m']=(np.array(r['holdout_target_m'])+.01).tolist()
        with self.assertRaises(ValueError):self.registration(r)
    def test_overlap_rejected(self):
        r=copy.deepcopy(self.reg);r['holdout_source_m']=r['source_m'][:4];r['holdout_target_m']=r['target_m'][:4]
        with self.assertRaises(ValueError):self.registration(r)
    def test_root_binding(self):
        i=self.train[0];m=self.meta[i];p=self.prior[i,0];q,k,b,e=sc.bind_root(p,self.v,self.f,self.approved[m['region']],p);self.assertLess(e,1e-9);np.testing.assert_allclose(q,b@self.v[self.f[k]],atol=1e-12);self.assertIn(k,self.approved[m['region']])
    def test_root_reject_far_and_wrong_region(self):
        i=self.train[0];p=self.prior[i,0]
        with self.assertRaises(ValueError):sc.bind_root(p+.03,self.v,self.f,self.approved[self.meta[i]['region']],p)
        with self.assertRaises(ValueError):sc.bind_root(p,self.v,self.f,self.approved['nape'],p)
    def test_short_and_long_gaps(self):
        d=np.zeros((36,3));d[:,0]=np.arange(36)*.001;valid=np.ones(36,bool);valid[5:8]=False;valid[14:19]=False;out,ok,st=sc.short_gap(d,valid);self.assertTrue(ok[5:8].all());self.assertTrue((st[5:8]=='inferred_short_gap').all());self.assertFalse(ok[14:19].any());self.assertFalse(out[14:19].any())
    def test_stale_scalp_contract(self):
        r=copy.deepcopy(self.reg);r['scalp_sha256']='0'*64
        with self.assertRaises(ValueError):sc.solve_registered(self.prior,self.meta,rg.SCALP,self.approved,self.c,r)
    def test_registration_target_not_scalp(self):
        r=copy.deepcopy(self.reg);r['target_m'][0][0]+=.005
        with self.assertRaises(ValueError):sc.solve_registered(self.prior,self.meta,rg.SCALP,self.approved,self.c,r)
    def test_missing_root_rejected(self):
        i=self.train[:1];obs=self.truth[i].copy();obs[0,0]=np.nan
        with self.assertRaises(ValueError):sc.complete(self.prior,self.meta,obs,i,self.v,self.f,self.approved)
    def test_prior_binding_rejected(self):
        m=copy.deepcopy(self.meta);m[0]['barycentric']=[1,0,0];i=self.train[:1]
        with self.assertRaises(ValueError):sc.complete(self.prior,m,self.truth[i],i,self.v,self.f,self.approved)
    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'fixture';r=sc.run(out);self.assertEqual(r['decision'],'ACCEPT_SCOPED_COMPLETION');self.assertEqual(r['retained_snaps'],64);self.assertEqual(r['unknown_knots'],342);self.assertEqual(r['variants']['completed']['crossing_segments'],0);self.assertEqual(r['variants']['prior']['triangles'],r['variants']['completed']['triangles']);self.assertTrue(r['region_audit']['nape']['candidate_unchanged']);self.assertEqual(r['real_multiview'],'NOT_TESTED');ir=hi.load(out/'completed/hairir.json');self.assertEqual(hi.verify_bindings(ir,rg.SCALP)['status'],'PASS');self.assertEqual(ir['schema_version'],'0.3.0');self.assertFalse(any(g['evidence']['status']=='observed_projection' for g in ir['guides']))
if __name__=='__main__':unittest.main()
