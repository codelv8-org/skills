"""Layered ocular gates: synthetic unit/negative tests; real fixture integration is CLI/CI."""
import copy, json, tempfile, unittest
from pathlib import Path
import numpy as np
from PIL import Image
import ocular_layers as l
from face_roi import globe, metrics
from native_mesh import GLB
from textured_assembly import parse_glb


def fixture_sphere():
    v,t=globe(1);return {'v':v,'t':t}


def limbus():
    n=32;v=np.arange(n);return np.array([[i,(i+1)%n,n] for i in v],np.int64)


def gate():
    return {'axial_thickness_min_mm':.4,'axial_thickness_max_mm':.4,'outside_envelope_over_0p002mm':0,'backing_shell_inside_over_0p002mm':0,'iris_pupil_shell_min_mm':.58}


class LayerGeometryTests(unittest.TestCase):
    def test_limbus_cycle(self):np.testing.assert_array_equal(l.cycle(limbus()),np.arange(32))
    def test_bad_limbus(self):
        with self.assertRaises(ValueError):l.cycle(limbus()[:-1])
    def test_bad_winding(self):
        f=limbus();f[1]=f[1,::-1]
        with self.assertRaises(ValueError):l.cycle(f)
    def test_annulus(self):
        f=l.annulus(np.arange(32),np.arange(32,64));self.assertEqual(f.shape,(64,3));self.assertEqual(len(l.boundary(f.tolist())),64)
    def test_bad_annulus(self):
        with self.assertRaises(ValueError):l.annulus(np.arange(5),np.arange(6))
    def test_compact_roundtrip(self):
        e=fixture_sphere();p=l.compact(e['v'],e['t'][::2]);np.testing.assert_array_equal(p['v'][p['t']],e['v'][e['t'][::2]])
    def test_weld_rebuild(self):
        e=fixture_sphere();parts=[l.compact(e['v'],e['t'][::2]),l.compact(e['v'],e['t'][1::2])];q,w=l.same_exterior(parts,e);self.assertEqual(q['status'],'PASS');np.testing.assert_array_equal(w['v'],e['v']);np.testing.assert_array_equal(w['t'],e['t'])
    def test_rotated_triangle_signature(self):
        e=fixture_sphere();self.assertEqual(l.face_signature(e['v'],e['t']),l.face_signature(e['v'],np.roll(e['t'],1,axis=1)))
    def test_flipped_triangle_signature(self):
        e=fixture_sphere();self.assertNotEqual(l.face_signature(e['v'],e['t']),l.face_signature(e['v'],e['t'][:,::-1]))
    def test_changed_exterior_rejected(self):
        e=fixture_sphere();bad=copy.deepcopy(e);bad['v'][0,0]+=.00001
        with self.assertRaisesRegex(ValueError,'exterior changed'):l.same_exterior([bad],e)
    def test_open_exterior_rejected(self):
        e=fixture_sphere();bad=l.compact(e['v'],e['t'][:-1])
        with self.assertRaisesRegex(ValueError,'exterior topology'):l.same_exterior([bad],e)
    def test_no_tolerant_weld(self):
        p={'v':np.array([[0,0,0],[1,0,0],[0,1,0]],np.float32),'t':np.array([[0,1,2]])};q=copy.deepcopy(p);q['v'][0,0]=1e-7;v,t=l.weld([p,q]);self.assertEqual(len(v),4)
    def test_samples_triangle(self):
        p={'v':np.array([[0,0,0],[1,0,0],[0,1,0]],np.float32),'t':np.array([[0,1,2]])};s=l.samples(p);self.assertEqual(len(s),7);np.testing.assert_allclose(s[-1],[1/3,1/3,0])
    def test_valid_layer_gate(self):self.assertTrue(l.qualify_layers(gate()))
    def test_thickness_gate(self):q=gate();q['axial_thickness_max_mm']=.5;self.assertFalse(l.qualify_layers(q))
    def test_outside_gate(self):q=gate();q['outside_envelope_over_0p002mm']=1;self.assertFalse(l.qualify_layers(q))
    def test_overlap_gate(self):q=gate();q['backing_shell_inside_over_0p002mm']=1;self.assertFalse(l.qualify_layers(q))
    def test_near_iris_gate(self):q=gate();q['iris_pupil_shell_min_mm']=.299;self.assertFalse(l.qualify_layers(q))
    def test_signed_distance(self):
        e=fixture_sphere();c=(e['v'].max(0)+e['v'].min(0))/2;d=l.distance([c,c+np.array([0,0,.025])],e);self.assertLess(d[0],-10);self.assertGreater(d[1],10)
    def test_plane_section(self):
        p={'v':np.array([[0,-1,0],[0,1,0],[1,1,0]],np.float32),'t':np.array([[0,1,2]])};r=l.section_segments(p,0.);self.assertEqual(len(r),1);np.testing.assert_allclose(r[0],[[0,0],[.5,0]])
    def test_plane_miss(self):
        p={'v':np.array([[0,1,0],[0,2,0],[1,1,0]],np.float32),'t':np.array([[0,1,2]])};self.assertEqual(l.section_segments(p,0.),[])
    def test_iris_atlas(self):
        with tempfile.TemporaryDirectory() as d:
            a,b=[Path(d)/(x+'.png') for x in ('a','b')];l.iris_atlas(a);l.iris_atlas(b);self.assertEqual(l.sha(a),l.sha(b));
            with Image.open(a) as im:self.assertEqual(im.size,(512,512));self.assertEqual(im.mode,'RGB')


class ExtensionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.path=Path(cls.temp.name);l.iris_atlas(cls.path/'iris.png');e=fixture_sphere();e['uv']=np.full((len(e['v']),2),.5,np.float32)
        mats=[{'id':k,'base_color':[1,1,1,1],'roughness':.3} for k in ('clay',*l.NAMES)];mats[2]['textures']={'base_color':'iris.png'}
        parts=[l.mesh('skin',e,'clay')]+[l.mesh(side+'-'+k,e,k) for side in ('left','right') for k in l.NAMES];cls.ir={'version':1,'axes':'Y_UP_Z_FORWARD_METERS','materials':mats,'parts':parts,'joints':[]};cls.glb=cls.path/'head.glb';l.build_glb(cls.ir,cls.path,cls.glb)
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def mutate(self,fn):
        _,g,data=parse_glb(self.glb);fn(g);b=GLB();b.d=g;b.bin=bytearray(data);p=self.path/'bad.glb';p.write_bytes(b.bytes());return p
    def verify(self,p):return l.read_layered(p,self.ir,self.path/'iris.png')
    def test_extension_roundtrip(self):self.assertEqual(len(self.verify(self.glb)),9)
    def test_missing_required_extension(self):
        with self.assertRaisesRegex(ValueError,'extension/scope'):self.verify(self.mutate(lambda g:g.pop('extensionsRequired')))
    def test_changed_ior(self):
        with self.assertRaisesRegex(ValueError,'material extensions'):self.verify(self.mutate(lambda g:g['materials'][-1]['extensions']['KHR_materials_ior'].update(ior=1.5)))
    def test_alpha_substitution(self):
        with self.assertRaisesRegex(ValueError,'material mismatch'):self.verify(self.mutate(lambda g:g['materials'][-1].update(alphaMode='BLEND')))
    def test_unexpected_node_transform(self):
        with self.assertRaisesRegex(ValueError,'node identity'):self.verify(self.mutate(lambda g:g['nodes'][1].update(translation=[0,0,1])))
    def test_texture_mismatch(self):
        p=self.path/'wrong.png';Image.new('RGB',(512,512)).save(p)
        with self.assertRaisesRegex(ValueError,'iris texture changed'):l.read_layered(self.glb,self.ir,p)


if __name__=='__main__':unittest.main()
