import sys, unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import dynamics_bake as db

class DynamicsBake(unittest.TestCase):
    def test_pins(self):
        pin=db.pins([{'tie_index':2},{'tie_index':None}],5);self.assertEqual(pin.sum(),3);self.assertTrue(pin[0,2]);self.assertFalse(pin[1,2])
    def test_invalid_tie(self):
        with self.assertRaises(ValueError):db.pins([{'tie_index':4}],5)
    def test_pose_is_rigid(self):
        for t in (0,.25,.5,.75,1):
            R,T=db.pose(t);np.testing.assert_allclose(R.T@R,np.eye(3),atol=1e-12);self.assertAlmostEqual(np.linalg.det(R),1.)
        np.testing.assert_allclose(db.pose(0)[0],np.eye(3),atol=1e-12)
    def test_collision_audit_catches_capsule(self):
        p=np.array([[[.075,0,.13],[.0751,0,.13],[.0752,0,.13]]]);r=np.full((1,3),.0005);pin=db.pins([{'tie_index':None}],3);n=np.array([[1.,0,0]]);qa=db.audit(p,r,pin,p,n,db.length(p));self.assertEqual(qa['free_radius_contacts'],1)
    def test_pinned_solver_repair(self):
        p=np.array([[[.075,0,.13],[.078,0,.13],[.082,0,.13],[.085,0,.13],[.089,0,.13]]]);q=p.copy();q[0,1]=[.074,0,.13];r=np.full((1,5),.0001);pin=db.pins([{'tie_index':3}],5);n=np.array([[1.,0,0]]);db.solve(q,r,pin,p,n,db.length(p),db.length(p,2),64,True);qa=db.audit(q,r,pin,p,n,db.length(p));self.assertEqual(qa['free_radius_contacts'],0);self.assertEqual(qa['root_inward_segments'],0);self.assertEqual(qa['pin_error_m'],0.)
    def test_root_contact_exemption(self):
        p=np.array([[[.075,0,.13],[.080,0,.13],[.085,0,.13]]]);r=np.full((1,3),.0005);pin=db.pins([{'tie_index':None}],3);qa=db.audit(p,r,pin,p,np.array([[1.,0,0]]),db.length(p));self.assertEqual(qa['free_radius_contacts'],0)
if __name__=='__main__':unittest.main()
