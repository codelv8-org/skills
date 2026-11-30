import sys, unittest
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from fidelity import calibrate, compare, accept

class FidelityTests(unittest.TestCase):
    def setUp(self):
        yy, xx = np.mgrid[:192,:192]
        self.m = (xx>16)&(xx<176)&(yy>16)&(yy<176)
        self.r = {'crown': yy<92, 'hairline': xx<72}
        self.a = np.repeat((128+90*np.sin(xx*.5))[...,None], 3, 2)
        self.b = np.repeat((128+90*np.sin(yy*.5))[...,None], 3, 2)
    def comp(self,b,m=None,matched=True):
        return compare(self.a,b,self.m,self.m if m is None else m,self.r,matched_appearance=matched)
    def test_same_silhouette_wrong_flow(self):
        q, p = self.comp(self.a), self.comp(self.b)
        self.assertEqual(p['iou'], 1.)
        self.assertGreater(q['axial_agreement'],.99)
        self.assertLess(p['axial_agreement'],.01)
    def test_no_texture_evidence(self):
        self.assertEqual(self.comp(np.ones_like(self.a)*100)['appearance_status'],'REVIEW_REQUIRED_LOW_EVIDENCE')
    def test_unmatched_lighting(self):
        self.assertEqual(self.comp(self.a,matched=False)['appearance_status'],'NOT_COMPARABLE')
    def test_region_gap(self):
        m=self.m.copy();m[20:60,20:60]=False
        self.assertLess(self.comp(self.a,m)['region_iou']['crown'],.9)
    def test_accept_and_rollback(self):
        a,b=self.comp(self.a),self.comp(self.b)
        self.assertTrue(accept({'front':b,'side':b},{'front':b,'side':b},{'front':a,'side':a})[0])
        self.assertFalse(accept({'front':b,'side':a},{'front':b,'side':a},{'front':a,'side':b})[0])
    def test_low_evidence_rejected(self):
        a,b=self.comp(self.a),self.comp(self.b,matched=False)
        self.assertFalse(accept({'front':a,'side':a},{'front':a,'side':a},{'front':a,'side':b})[0])
    def test_bad_mask(self):
        with self.assertRaises(ValueError): self.comp(self.a,np.ones_like(self.m))
    def camera_data(self):
        x=np.array([[-.07,-.04,0],[.08,-.04,0],[-.07,.06,0],[.06,.05,.02],[-.06,-.05,.12],[.06,-.04,.13],[-.04,.08,.09],[.03,.07,.16]])
        a,p=np.deg2rad([32.,11.]);v=np.array([np.sin(a)*np.cos(p),-np.cos(a)*np.cos(p),np.sin(p)])
        r=np.cross([0,0,1.],v);r/=np.linalg.norm(r);u=np.cross(v,r)
        y=(x-np.array([.015,.02,.08]))@np.stack([r,-u]).T*600+160
        return x,y
    def test_camera_holdout(self):
        x,y=self.camera_data();q=calibrate(x,y,list(range(6)),320)
        self.assertEqual(q['status'],'PASS_CALIBRATION_ONLY');self.assertLess(q['holdout_max_px'],1e-8)
        c=q['camera'];self.assertAlmostEqual(c['angle_deg'],32);self.assertAlmostEqual(c['pitch_deg'],11)
        np.testing.assert_allclose(c['extent_m'],320/600)
        a,p=np.deg2rad([c['angle_deg'],c['pitch_deg']]);v=np.array([np.sin(a)*np.cos(p),-np.cos(a)*np.cos(p),np.sin(p)])
        r=np.cross([0,0,1.],v);r/=np.linalg.norm(r);u=np.cross(v,r)
        np.testing.assert_allclose((x-c['origin_m'])@np.stack([r,-u]).T*320/c['extent_m']+160,y,atol=1e-8)
    def test_camera_holdout_failure(self):
        x,y=self.camera_data();y[-1]+=12
        self.assertIsNone(calibrate(x,y,list(range(6)),320)['camera'])
    def test_duplicate_landmarks(self):
        x,y=self.camera_data();x[-1]=x[-2];y[-1]=y[-2]
        with self.assertRaises(ValueError): calibrate(x,y,list(range(6)),320)
    def test_missing_scale_rejected(self):
        a,b=self.comp(self.a),self.comp(self.b);a['scales'].pop()
        with self.assertRaises(ValueError): accept({'front':b,'side':b},{'front':b,'side':b},{'front':a,'side':a})
    def test_rank_deficient(self):
        x,y=self.camera_data();x[:,2]=0
        with self.assertRaises(ValueError): calibrate(x,y,list(range(6)),320)

if __name__=='__main__': unittest.main()
