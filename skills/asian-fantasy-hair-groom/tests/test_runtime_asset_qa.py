import json,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
import runtime_asset_qa as qa
CARDS=ROOT/'examples/visual-feedback/selected-lods'

class RuntimeAssets(unittest.TestCase):
    def test_exact_lods(self):
        r=[qa.inspect(CARDS/(x+'.glb')) for x in ['LOD0','LOD1','LOD2']]
        self.assertEqual([x['triangles'] for x in r],[840,392,168]);self.assertTrue(all(x['gate']=='PASS_STATIC_ONLY' for x in r))
    def test_texture_budget(self):
        r=qa.inspect(CARDS/'LOD0.glb');self.assertEqual(r['rgba8_full_mip_estimate_bytes'],4194300);self.assertEqual(len(r['mips']),10);self.assertEqual(r['vram'],'NOT_MEASURED')
    def test_alpha_and_normals(self):
        r=qa.inspect(CARDS/'LOD2.glb');self.assertEqual(r['alpha_cutoff'],.35);self.assertTrue(r['double_sided']);self.assertFalse(r['has_authored_tangents']);self.assertEqual(r['mips'][-1]['coverage'],0);self.assertGreater(r['normal_length_p05'],.98);self.assertLess(r['normal_length_p95'],1.02)
    def test_truncated_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bad.glb';p.write_bytes((CARDS/'LOD0.glb').read_bytes()[:-4]);self.assertRaises(ValueError,qa.inspect,p)
    def test_output_report(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'report.json';qa.run(CARDS,p);self.assertEqual(json.loads(p.read_text())['runtime_status'],'NOT_TESTED')

if __name__=='__main__':unittest.main()
