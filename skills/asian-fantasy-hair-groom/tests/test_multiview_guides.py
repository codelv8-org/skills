import copy, sys, tempfile, unittest
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
import multiview_guides as mv
import hair_ir as hi

class MultiView(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.c,cls.audit,cls.truth,cls.r,cls.P,cls.flags,cls.chosen=mv.fixture()
    def test_camera_exact(self):
        v=self.c['training_views'][0];X=np.array(v['fit_world_m']);H=np.array(v['calibration_holdout_world_m']);P,r=mv.calibrate(X,mv.project(self.P[0],X)[0],H,mv.project(self.P[0],H)[0]);np.testing.assert_allclose(P,self.P[0],atol=1e-8);self.assertLess(r['heldout_rms_px'],1e-8)
    def test_calibration_rejects_coplanar(self):
        v=self.c['training_views'][0];X=np.array(v['fit_world_m']);X[:,2]=0
        with self.assertRaises(ValueError):mv.calibrate(X,v['fit_uv_px'],v['calibration_holdout_world_m'],v['calibration_holdout_uv_px'])
    def test_calibration_holdout_failure(self):
        v=self.c['training_views'][0];u=np.array(v['calibration_holdout_uv_px'])+8
        with self.assertRaises(ValueError):mv.calibrate(v['fit_world_m'],v['fit_uv_px'],v['calibration_holdout_world_m'],u)
    def test_calibration_overlap(self):
        v=self.c['training_views'][0]
        with self.assertRaises(ValueError):mv.calibrate(v['fit_world_m'],v['fit_uv_px'],v['fit_world_m'][:4],v['fit_uv_px'][:4])
    def test_outlier_rejected(self):
        p=self.truth[3,9];u=np.array([mv.project(P,p)[0] for P in self.P[:4]]);u[2]+=[18,-15];q,r=mv.triangulate(self.P[:4],u);np.testing.assert_allclose(q,p,atol=1e-8);self.assertEqual(r['rejected'],[2]);self.assertEqual(r['inliers'],[0,1,3])
    def test_missing_and_insufficient(self):
        p=self.truth[3,9];u=np.array([mv.project(P,p)[0] for P in self.P[:4]]);u[1]=np.nan;q,r=mv.triangulate(self.P[:4],u);np.testing.assert_allclose(q,p,atol=1e-8);self.assertEqual(r['missing'],[1]);u[2]=np.nan
        with self.assertRaises(ValueError):mv.triangulate(self.P[:4],u)
    def test_low_parallax_rejected(self):
        c=np.array([-.02,.12,-.225]);P=np.array([mv.camera(a,0,c) for a in (180,180.2,180.4)]);p=self.truth[1,1];u=np.array([mv.project(x,p)[0] for x in P]);self.assertLess(mv.parallax(P,p),5)
        with self.assertRaises(ValueError):mv.triangulate(P,u)
    def test_audit_not_accepted_by_solver(self):
        c=copy.deepcopy(self.c);c['holdout_views']=self.audit
        with self.assertRaises(ValueError):mv.reconstruct(c)
        c=copy.deepcopy(self.c);c['training_views'][0]['role']='AUDIT'
        with self.assertRaises(ValueError):mv.reconstruct(c)
    def test_partial_unknown_knots(self):
        c=copy.deepcopy(self.c);c['guide_ids']=c['guide_ids'][:1];c['knots']=2
        for i,v in enumerate(c['training_views']):
            v['guide_uv_px']=np.array(v['guide_uv_px'],object)[:1,:2].tolist()
            if i>0:v['guide_uv_px'][0][0]=[None,None]
        q,P,r=mv.reconstruct(c);self.assertEqual(r['unknown_knots'],1);self.assertTrue(np.isnan(q[0,0]).all());self.assertTrue(np.isfinite(q[0,1]).all())
    def test_invalid_partial_pixel_pair(self):
        c=copy.deepcopy(self.c);c['training_views'][0]['guide_uv_px'][0][0]=[None,30]
        with self.assertRaises(ValueError):mv.reconstruct(c)
    def test_end_to_end_matched_geometry(self):
        with tempfile.TemporaryDirectory() as d:
            r=mv.run(Path(d)/'out');self.assertEqual(r['decision'],'ACCEPT_SCOPED_MULTIVIEW');self.assertEqual(r['unknown_knots'],0);self.assertEqual(r['outlier_recall'],1);self.assertEqual(r['clean_rejected_knots'],0);self.assertEqual(r['single_view']['triangles'],r['multiview']['triangles']);self.assertLess(r['multiview']['rmse_mm'],1);self.assertLess(r['multiview']['audit_reprojection_rms_px'],1.5);self.assertEqual(r['real_multiview'],'NOT_TESTED')
if __name__=='__main__':unittest.main()
