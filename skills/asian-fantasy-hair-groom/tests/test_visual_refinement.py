import sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import visual_refinement as vr
import hair_ir as hi
import regional_groom as rg

class VisualRefinement(unittest.TestCase):
    def test_exact_cap(self):
        s=hi.load(rg.SCALP);v=np.array(s['vertices_m']);f=np.array(s['triangles']);a=rg.labels((v[f].mean(1)-rg.CENTER)/rg.AXES)>=0;w,r=vr.cap_field(v,f,a);self.assertTrue((w[f[~a]]==0).all());self.assertGreater((w>0).sum(),0);self.assertEqual(w.max(),1);self.assertEqual(r['excluded_vertex_max'],0.)
    def test_invalid_cap(self):
        s=hi.load(rg.SCALP);v=np.array(s['vertices_m']);f=np.array(s['triangles']);
        with self.assertRaises(ValueError):vr.cap_field(v,f,np.ones(len(f),bool))
    def pair(self):
        a=np.full((48,48,3),80,np.uint8);b=a.copy();m=np.zeros_like(a);m[:16]=[255,255,0];m[16:32]=[0,255,0];m[32:]=[0,0,255];a[:16]=160;b[:16]=100;a[32:40]=40;b[32:40]=40;a[40:]=110;b[40:]=110;return a,b,m
    def test_improvement(self):
        a,b,m=self.pair();r=vr.measure(a,b,m);self.assertTrue(vr.gate([r]));self.assertAlmostEqual(r['cap_mean_drop'],60)
    def test_face_leak_rejected(self):
        a,b,m=self.pair();b[16:32]=50;self.assertFalse(vr.gate([vr.measure(a,b,m)]))
    def test_highlights_rejected(self):
        a,b,m=self.pair();b[40:]=200;self.assertFalse(vr.gate([vr.measure(a,b,m)]))
    def test_fit_only(self):
        a,b,m=self.pair();r=vr.measure(a,b,m);t={k:{v:r for v in vr.FIT} for k in vr.TRIALS};self.assertEqual(vr.choose(t),'soft-cap');t['soft-cap']['side-motion']=r
        with self.assertRaises(ValueError):vr.choose(t)
if __name__=='__main__':unittest.main()
