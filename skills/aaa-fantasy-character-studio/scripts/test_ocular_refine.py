"""Regression tests for bounded ocular diagnostic, including fail-closed input gates."""
import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PIL import Image
import ocular_refine as o
from test_reference_head import cube
from reference_head import triangles, subdivide, write_cage


def eye():
    v,f=cube();v,f=subdivide(v,f);v,f=subdivide(v,f);v=v/np.linalg.norm(v,axis=1)[:,None]*np.array([.0145,.0145,.016])+np.array([.034,1.7,.078]);v=v.astype(np.float32);return {'name':'helper-l-eye','v':v,'t':triangles(v,f)}


class OcularTests(unittest.TestCase):
    def test_gate_positive(self):self.assertTrue(o.qualify({'inside_samples':0,'min_mm':.3,'visible_ratio':1.02}))
    def test_gate_overlap(self):self.assertFalse(o.qualify({'inside_samples':1,'min_mm':.3,'visible_ratio':1.02}))
    def test_gate_too_close(self):self.assertFalse(o.qualify({'inside_samples':0,'min_mm':.05,'visible_ratio':1.02}))
    def test_gate_too_far(self):self.assertFalse(o.qualify({'inside_samples':0,'min_mm':.9,'visible_ratio':1.02}))
    def test_gate_hidden_eye(self):self.assertFalse(o.qualify({'inside_samples':0,'min_mm':.3,'visible_ratio':.89}))
    def test_gate_overexposure(self):self.assertFalse(o.qualify({'inside_samples':0,'min_mm':.3,'visible_ratio':1.13}))
    def test_eye_frame(self):
        c,r,u,theta=o.eye_frame(eye());np.testing.assert_allclose(c,[.034,1.7,.078],atol=1e-7);np.testing.assert_allclose(np.linalg.norm(u,axis=1),1);self.assertTrue(np.all((theta>=0)&(theta<=np.pi)))
    def test_wrong_eye_scale(self):
        e=eye();e['v']*=.5
        with self.assertRaisesRegex(ValueError,'scale'):o.eye_frame(e)
    def test_globe_topology_uv(self):
        e=eye();v,uv,p=o.globe(e,o.CONFIGS[3]);self.assertEqual(v.shape,e['v'].shape);self.assertEqual(o.metrics(v,e['t'])['status'],'PASS');self.assertTrue(np.all((uv>=0)&(uv<=1)));self.assertAlmostEqual(p[2],.0783,places=6)
    def test_corneal_relief(self):
        e=eye();a=o.globe(e,('fit',.98,.82,.0003,.00045))[0];b=o.globe(e,('fit',.98,.82,.0003,0.))[0];delta=a-b;np.testing.assert_array_equal(delta[:,:2],np.zeros_like(delta[:,:2]));self.assertAlmostEqual(float(delta[:,2].max()),.00045,places=7)
    def test_lid_protected(self):
        c=np.array([.034,1.7,.078]);v=np.array([[.044,1.704,.091],[.034,1.81,.08],[.034,1.7,-.08]],np.float32);p,m=o.sculpt_lids(v,[c]);self.assertEqual(m.tolist(),[True,False,False]);np.testing.assert_array_equal(p[~m],v[~m]);self.assertGreater(float(p[0,1]-v[0,1]),0)
    def test_protected_vertex_violation(self):
        e=eye();v=e['v'];p=v.copy();p[0,0]+=.001;self.assertFalse(o.skin_gate(v,p,e['t'],np.zeros(len(v),bool))['pass'])
    def test_large_move(self):
        e=eye();v=e['v'];self.assertFalse(o.skin_gate(v,v+.01,e['t'],np.ones(len(v),bool))['pass'])
    def test_signed_distance(self):
        e=eye();c=o.eye_frame(e)[0];q=o.signed_clearance(np.array([c,c+[0,0,.020]]),e['v'],e['t']);self.assertEqual(q['inside_samples'],1);self.assertLess(q['min_mm'],-10)
    def test_open_eye_rejected(self):
        e=eye()
        with self.assertRaisesRegex(ValueError,'closed'):o.signed_clearance(e['v'][:1],e['v'],e['t'][:-1])
    def test_iris_texture(self):
        with tempfile.TemporaryDirectory() as d:
            a,b=[Path(d)/(x+'.png') for x in ('a','b')];o.iris_texture(a);o.iris_texture(b);self.assertEqual(o.sha(a),o.sha(b));im=np.asarray(Image.open(a));self.assertEqual(im.shape,(512,1024,3));self.assertLess(im[256,0].mean(),im[256,80].mean());self.assertGreater(im[256,400].mean(),im[256,80].mean())
    def test_quad_cage_roundtrip(self):
        v,f=cube();v=v.astype(np.float32);t=triangles(v,f)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'q.obj';write_cage(p,v,f);self.assertEqual(o.read_cage(p,v,t),f)
    def test_stale_cage_rejected(self):
        v,f=cube();v=v.astype(np.float32);t=triangles(v,f)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'q.obj';write_cage(p,v+.01,f)
            with self.assertRaisesRegex(ValueError,'vertex parity'):o.read_cage(p,v,t)
    def test_cage_wrong_triangle_order(self):
        v,f=cube();v=v.astype(np.float32);t=triangles(v,f)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'q.obj';write_cage(p,v,f)
            with self.assertRaisesRegex(ValueError,'correspondence'):o.read_cage(p,v,np.roll(t,2,axis=0))
    def test_wrong_baseline_scope(self):
        with tempfile.TemporaryDirectory() as d:
            g,s,r=[Path(d)/n for n in ('g','s','r')];g.write_bytes(b'g');s.write_bytes(b's');r.write_text('{}')
            with self.assertRaisesRegex(ValueError,'baseline evidence'):o.verify_baseline(g,s,r)
    def test_wrong_baseline_hash(self):
        with tempfile.TemporaryDirectory() as d:
            g,s,r=[Path(d)/n for n in ('g','s','r')];g.write_bytes(b'g');s.write_bytes(b's');r.write_text(json.dumps({'status':'TEMPLATE_DIAGNOSTIC_PASS','selected':'stylized_l1','production_visual':'REVIEW_REQUIRED','evidence_class':'LICENSED_ANATOMICAL_TEMPLATE','trials':{'stylized_l1':{'eligible':True,'glb_sha256':'bad','source_sha256':o.sha(s)}}}))
            with self.assertRaisesRegex(ValueError,'hash mismatch'):o.verify_baseline(g,s,r)
    def test_sample_correspondence(self):
        v=np.array([[0.,0.,0.],[1.,0.,0.],[0.,1.,0.]],np.float32);anchor=(np.array([0,1]),np.array([[0,1]]),np.array([[0,1,2]]));a=o.eval_samples(v,anchor);b=o.eval_samples(v+[0,0,1],anchor);self.assertEqual(len(a),4);np.testing.assert_allclose(b-a,np.tile([0,0,1],(4,1)))

if __name__=='__main__':unittest.main()
