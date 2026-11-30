import sys, pathlib, unittest, copy, tempfile, json, zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
from card_core import compile_mesh, write_outputs
from inspect_addon import inspect
D=json.loads((ROOT/'templates/example-guides.json').read_text())
class Cards(unittest.TestCase):
    def test_counts(self):
        m=compile_mesh(D); self.assertEqual(len(m['vertices']),12);self.assertEqual(len(m['triangles']),12)
    def test_deterministic(self):self.assertEqual(compile_mesh(D),compile_mesh(D))
    def test_uv(self):self.assertTrue(all(.05<=u<=.45 and .05<=v<=.95 for u,v in compile_mesh(D)['uv']))
    def test_budget_failure(self):
        d=copy.deepcopy(D);d['triangle_budget']=1
        with tempfile.TemporaryDirectory() as p:self.assertEqual(write_outputs(d,p)['status'],'FAIL')
    def test_duplicate_point(self):
        d=copy.deepcopy(D);d['guides'][0]['points'][1]=d['guides'][0]['points'][0]
        with self.assertRaises(ValueError):compile_mesh(d)
    def test_bad_uv(self):
        d=copy.deepcopy(D);d['guides'][0]['uv_rect']=[.5,0,.4,1]
        with self.assertRaises(ValueError):compile_mesh(d)
    def test_width_zero(self):
        d=copy.deepcopy(D);d['guides'][0]['widths_m'][0]=0
        with self.assertRaises(ValueError):compile_mesh(d)
    def test_duplicate_id(self):
        d=copy.deepcopy(D);d['guides']*=2
        with self.assertRaises(ValueError):compile_mesh(d)
    def test_bad_unit(self):
        d=copy.deepcopy(D);d['units']='cm'
        with self.assertRaises(ValueError):compile_mesh(d)
    def test_frame_reversal(self):
        d=copy.deepcopy(D);g=d['guides'][0];g['points'][2]=g['points'][0]
        with self.assertRaises(ValueError):compile_mesh(d)
class Addon(unittest.TestCase):
    def test_manifest(self):
        with tempfile.TemporaryDirectory() as p:
            f=pathlib.Path(p)/'x.zip'
            with zipfile.ZipFile(f,'w') as z:z.writestr('blender_manifest.toml','id="synthetic"\nversion="1.0.0"\nblender_version_min="5.0.0"')
            self.assertTrue(inspect(f,blender='5.2.5')['version_range_match']);self.assertFalse(inspect(f,blender='4.5.0')['version_range_match'])
            with self.assertRaises(ValueError):inspect(f,expected='bad')
    def test_traversal(self):
        with tempfile.TemporaryDirectory() as p:
            f=pathlib.Path(p)/'x.zip'
            with zipfile.ZipFile(f,'w') as z:z.writestr('../escape.py','')
            with self.assertRaises(ValueError):inspect(f)
    def test_legacy(self):
        with tempfile.TemporaryDirectory() as p:
            f=pathlib.Path(p)/'x.zip'
            with zipfile.ZipFile(f,'w') as z:z.writestr('addon/__init__.py','')
            self.assertIsNone(inspect(f)['manifest'])
if __name__=='__main__':unittest.main()
