import sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
import mixed_texture_lod as m
class MixedTexture(unittest.TestCase):
    def test_exact_alpha_and_budget(self):
        with tempfile.TemporaryDirectory() as d:
            q=m.mixed(ROOT/'examples/visual-feedback/selected-lods/LOD2.glb',Path(d)/'mixed.glb',128);self.assertTrue(q['basecolor_png_exact']);self.assertTrue(q['geometry_exact']);self.assertEqual(q['texture_sizes'],[512,128,1]);self.assertEqual(q['candidate_bytes'],1485484)
    def test_memory_levels(self):
        self.assertEqual(m.full_mip_bytes(1),4);self.assertEqual(m.full_mip_bytes(512),1398100)
if __name__=='__main__':unittest.main()
