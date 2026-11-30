import sys,unittest
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
import material_repair as mr

class MaterialRepair(unittest.TestCase):
    def pair(self):
        a=np.full((32,32,4),255,np.uint8);b=a.copy();a[:16,:,:3]=50;a[16:,:,:3]=180;b[:16,:,:3]=25;b[16:,:,:3]=80;return a,b
    def test_improvement(self):
        a,b=self.pair();r=mr.measure(a,b);self.assertTrue(mr.guard(r));self.assertEqual(r['opaque_iou'],1)
    def test_mask_regression(self):
        a,b=self.pair();b[:4,:,3]=0;self.assertFalse(mr.guard(mr.measure(a,b)))
    def test_black_crush_rejected(self):
        a,b=self.pair();b[...,:3]=0;self.assertFalse(mr.guard(mr.measure(a,b)))
    def test_holdout_excluded(self):
        a,b=self.pair();r=mr.measure(a,b);t={k:{v:r for v in mr.FIT} for k in mr.TRIALS};self.assertEqual(mr.select(t),next(iter(mr.TRIALS)));t[next(iter(t))]['side']=r
        with self.assertRaises(ValueError):mr.select(t)
    def test_no_gain(self):
        a,b=self.pair();r=mr.measure(a,a);self.assertIsNone(mr.select({k:{v:r for v in mr.FIT} for k in mr.TRIALS}))
    def test_insufficient_support(self):
        a,b=self.pair();b[...,3]=0
        with self.assertRaises(ValueError):mr.measure(a,b)
if __name__=='__main__':unittest.main()
