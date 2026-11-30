import unittest
import numpy as np
from face_roi import Field,model,metrics,globe

class FaceROITest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prior=model(False);cls.refined=model(True)
    def test_prior_closed(self):
        self.assertEqual(metrics(*self.prior)['status'],'PASS')
    def test_refined_closed(self):
        self.assertEqual(metrics(*self.refined)['status'],'PASS')
    def test_eye_components(self):
        for side in [-1,1]:self.assertEqual(metrics(*globe(side))['status'],'PASS')
    def test_no_unintended_identity(self):
        self.assertNotEqual(len(self.prior[1]),len(self.refined[1]))
    def test_open_surface_rejected(self):
        v,t=globe(1);self.assertEqual(metrics(v,t[:-1])['status'],'FAIL')
    def test_flipped_face_rejected(self):
        v,t=globe(1);t[0]=t[0,::-1];self.assertEqual(metrics(v,t)['status'],'FAIL')
    def test_duplicate_face_rejected(self):
        v,t=globe(1);self.assertEqual(metrics(v,np.concatenate([t,t[:1]]))['status'],'FAIL')
    def test_invalid_index_rejected(self):
        v,t=globe(1);t[0,0]=-1
        with self.assertRaises(ValueError):metrics(v,t)
    def test_nonfinite_rejected(self):
        v,t=globe(1);v[0,0]=np.nan
        with self.assertRaises(ValueError):metrics(v,t)
    def test_invalid_grid_rejected(self):
        with self.assertRaises(ValueError):Field(.001)

if __name__=='__main__':unittest.main()
