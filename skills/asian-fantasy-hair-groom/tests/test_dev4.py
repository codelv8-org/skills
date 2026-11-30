import json,sys,tempfile,unittest
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
import texture_lod as t
import dense_native as d
import hair_ir as hi

class Dev4(unittest.TestCase):
    def test_coverage(self):
        a=np.linspace(0,1,100).reshape(10,10);q,s,c=t.scaled_alpha(a,.35,.35);self.assertLessEqual(abs(c-.35),.01);self.assertTrue(.5<=s<=2)
    def test_impossible_mip(self):
        q,s,c=t.scaled_alpha(np.zeros((1,1)),.27,.35);self.assertEqual(c,0)
    def test_exact_rewrite(self):
        p=ROOT/'examples/visual-feedback/selected-lods/LOD2.glb';rects=[x['rect_px'] for x in hi.load(ROOT/'examples/game-lod/cards/atlas-manifest.json')['swatches']]
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'LOD2.glb';r=t.rewrite(p,dest,128,rects);self.assertEqual(r['candidate_bytes'],262140);self.assertTrue(r['geometry_exact']);self.assertLess(r['mean_tile_scaled_error'],r['mean_tile_raw_error']);self.assertEqual(dest.with_suffix('.rgba').stat().st_size,sum(x['bytes'] for x in r['mips']))
    def test_density_and_bindings(self):
        ir=hi.load(ROOT/'examples/native-strands/fitted.hairir.json');sc=hi.load(ROOT/'examples/native-strands/inputs/scalp.json');r=d.interpolate(ir,sc);r2=d.interpolate(ir,sc);self.assertEqual(len(r),448);v=np.array(sc['vertices_m']);f=np.array(sc['triangles']);self.assertTrue(all(np.array_equal(a[0],b[0]) for a,b in zip(r,r2)));self.assertTrue(all(np.linalg.norm(x[0][0]-x[2]@v[f[x[1]]])<1e-12 for x in r));self.assertTrue(all(x[2].min()>=0 and abs(x[2].sum()-1)<1e-10 for x in r))
    def test_density_cap(self):
        ir=hi.load(ROOT/'examples/native-strands/fitted.hairir.json');sc=hi.load(ROOT/'examples/native-strands/inputs/scalp.json');self.assertRaises(ValueError,d.interpolate,ir,sc,65)
if __name__=='__main__':unittest.main()
