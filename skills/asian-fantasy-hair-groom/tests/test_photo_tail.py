import copy, sys, tempfile, unittest
from pathlib import Path
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
import hair_ir as hi
import photo_tail_fit as pt

class PhotoTail(unittest.TestCase):
    def setUp(self):self.c=hi.load(ROOT/'examples/photo-tail/annotation.json')
    def test_holdout_disjoint(self):
        c=copy.deepcopy(self.c);c['holdout'][0][0]=c['fit'][1][0]
        with self.assertRaises(ValueError):pt.validate(c)
    def test_holdout_not_used_in_geometry(self):
        c=copy.deepcopy(self.c);c['holdout'][0][1]+=5
        for candidate in (False,True):np.testing.assert_array_equal(pt.geometry(self.c,candidate,64,16)[0],pt.geometry(c,candidate,64,16)[0])
    def test_control_not_using_fit_interior(self):
        c=copy.deepcopy(self.c);c['fit'][3][1]+=5
        np.testing.assert_array_equal(pt.geometry(self.c,False,64,16)[0],pt.geometry(c,False,64,16)[0]);self.assertFalse(np.array_equal(pt.geometry(self.c,True,64,16)[0],pt.geometry(c,True,64,16)[0]))
    def test_bounds(self):
        c=copy.deepcopy(self.c);c['assumed_depth_ratio']=0
        with self.assertRaises(ValueError):pt.validate(c)
        with self.assertRaises(ValueError):pt.geometry(self.c,True,1025)
    def test_geometry_equal_budget(self):
        p,r=pt.geometry(self.c,True);q,s=pt.geometry(self.c,False);self.assertEqual(p.shape,q.shape);self.assertEqual(p.shape,(768,40,3));np.testing.assert_array_equal(r,s);self.assertTrue(np.all(np.diff(p[:,:,2],axis=1)<0));self.assertTrue(np.all(r>0))
    def test_perfect_mask_and_missing_row(self):
        m=pt.trace_mask(self.c);self.assertEqual(pt.evaluate(m,self.c)['mask_iou'],1)
        with self.assertRaises(ValueError):pt.evaluate(Image.new('L',(640,640)),self.c)
    def test_reject_photo_wrong_size(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'wrong.png';Image.new('RGB',(10,10)).save(p)
            with self.assertRaises(ValueError):pt.run(ROOT/'examples/photo-tail/annotation.json',Path(d)/'out',p)
    def test_exact_render_fit_gate(self):
        with tempfile.TemporaryDirectory() as d:
            r=pt.run(ROOT/'examples/photo-tail/annotation.json',Path(d)/'out');self.assertEqual(r['decision'],'ACCEPT_SCOPED_TRACE_FIT');self.assertEqual(r['control']['triangles'],r['fitted']['triangles']);self.assertGreater(r['fitted']['mask_iou'],.95);self.assertLess(r['fitted']['holdout_mean_edge_error_px'],3);self.assertEqual(r['human_annotation_review'],'NOT_TESTED');self.assertEqual(r['source']['sha256'],None)
if __name__=='__main__':unittest.main()
