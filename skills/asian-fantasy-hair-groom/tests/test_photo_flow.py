import copy,sys,tempfile,unittest
from pathlib import Path
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
import photo_flow as pf
import photo_tail_fit as pt
import photo_material as pm
import hair_ir as hi

class PhotoFlow(unittest.TestCase):
    def setUp(self):self.c=hi.load(ROOT/'examples/photo-tail/annotation.json')
    def test_split_and_guard_band(self):
        a,b,f,h=pf.split(self.c);self.assertFalse((a&b).any());r=np.where(a[:,0])[0];s=np.where(b[:,0])[0];self.assertGreaterEqual(abs(r[:,None]-s).min(),23);self.assertTrue(f.any() and h.any())
    def test_holdout_trace_not_in_training_mask(self):
        c=copy.deepcopy(self.c);c['holdout'][0][1]+=3;a,b,f,h=pf.split(self.c);aa,bb,ff,hh=pf.split(c);np.testing.assert_array_equal(f,ff);self.assertFalse(np.array_equal(h,hh))
    def test_projection(self):
        p=np.array([[[0,.12,0],[.00075,.12,-.00075]]]);np.testing.assert_allclose(pf.screen(p,self.c)[0],[[265,24,.12],[264,25,.12]])
    def test_bounded_warp(self):
        p,r=pt.geometry(self.c,True,64,16);q=pf.propose(p,self.c,np.full(9,100.),1.5,.8);self.assertLessEqual(np.max(abs(q-p)),.004500000000001);np.testing.assert_array_equal(p[:,[0,-1]],q[:,[0,-1]]);np.testing.assert_array_equal(p[...,1:],q[...,1:]);self.assertEqual(p.shape,q.shape)
    def test_zbuffer(self):
        v=np.array([[0.,0.,0],[8,0,0],[0,8,0],[0,0,1],[8,0,1],[0,8,1]]);ids=pf.face_raster(v,np.array([[0,1,2],[3,4,5]],np.int32));self.assertEqual(ids[1,1],1);self.assertEqual(ids[20,20],-1)
    def test_reject_wrong_photo(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'p.png';Image.new('RGB',(640,640)).save(p)
            with self.assertRaises(ValueError):pf.load_photo(p)
    def test_axial_sign_and_coverage(self):
        q=np.zeros((64,64,2));q[...,0]=-1;v=np.ones((64,64),bool);b={'q':q,'valid':v};n={'q':q.copy(),'valid':v.copy()};rows=pf.score([(q,v)]*3,v,b,n);self.assertTrue(pf.guard(rows));self.assertEqual(rows[0]['candidate'],1);n['valid'][:30]=False;self.assertFalse(pf.guard(pf.score([(q,v)]*3,v,b,n)))
    def test_material_common_support(self):
        ref=np.full((32,32,3),30,np.uint8);base=np.full((32,32,4),100,np.uint8);base[...,3]=255;new=base.copy();new[...,:3]=35;roi=np.ones((32,32),bool);r=pm.compare(ref,base,new,roi);self.assertTrue(pm.guard(r));self.assertEqual(pm.gain(r),65);new[:4,:,3]=0;self.assertFalse(pm.guard(pm.compare(ref,base,new,roi)))
if __name__=='__main__':unittest.main()
