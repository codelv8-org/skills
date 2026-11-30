"""Deterministic negative cases for neutral front-projected anchored overlays."""
import copy, unittest, tempfile
from pathlib import Path
import numpy as np
import eyelid_margin as m
from ocular_layers import mesh
from native_mesh import GLB, compile_ir
from textured_assembly import parse_glb


def grid():
    x,y=np.meshgrid(np.linspace(-.02,.02,13),np.linspace(-.02,.02,13),indexing='ij');v=np.column_stack((x.ravel(),y.ravel(),np.full(x.size,.01))).astype(np.float32);t=[]
    for i in range(12):
        for j in range(12):
            a=i*13+j;b=a+13;t.extend([[a,b,b+1],[a,b+1,a+1]])
    return {'v':v,'t':np.asarray(t),'n':np.tile([0.,0.,1.],(len(v),1)),'uv':np.zeros((len(v),2))}


def trace():return {'x':np.linspace(-.008,.008,m.NX),'upper':np.full(m.NX,.004),'lower':np.full(m.NX,-.004)}


def gate():return {'topology':{'pass':True},'skin_min_mm':.03,'skin_max_mm':.15,'anchor_error_mm':.0001,'width_mm':.36,'gaze':[{'pose':n,'min_mm':.3,'inside':0} for n,_,_ in m.POSES],'rest_occluded_pixels':0,'visible_pixels':150}

class StripTests(unittest.TestCase):
    def test_normal_anchor(self):
        p,a=m.strip(trace(),grid(),np.zeros(3),'upper',.0001,.00036);np.testing.assert_allclose(p['v'][:,2],.0101,atol=1e-8);np.testing.assert_allclose(a[:,1:].sum(1),1);self.assertTrue(m.open_strip_topology(p)['pass'])
    def test_lower_winding(self):self.assertTrue(m.open_strip_topology(m.strip(trace(),grid(),np.zeros(3),'lower',.0001,.00036)[0])['pass'])
    def test_reversed_rejected(self):p,_=m.strip(trace(),grid(),np.zeros(3),'lower',.0001,.00036);p['t']=p['t'][:,::-1];self.assertFalse(m.open_strip_topology(p)['pass'])
    def test_degenerate_rejected(self):p,_=m.strip(trace(),grid(),np.zeros(3),'upper',.0001,.00036);p['v'][1]=p['v'][0];self.assertFalse(m.open_strip_topology(p)['pass'])
    def test_invalid_index(self):
        p,_=m.strip(trace(),grid(),np.zeros(3),'upper',.0001,.00036);p['t'][0,0]=-1
        with self.assertRaisesRegex(ValueError,'strip dimensions'):m.open_strip_topology(p)
    def test_projection(self):
        p,i,w=m.FrontSampler(grid(),np.zeros(3)).hit(np.array([.0011,-.0021]));np.testing.assert_allclose(p,[.0011,-.0021,.01],atol=1e-8);self.assertAlmostEqual(w.sum(),1);self.assertGreaterEqual(i,0)
    def test_missing_anchor(self):
        with self.assertRaisesRegex(ValueError,'missing front'):m.FrontSampler(grid(),np.zeros(3)).hit(np.array([.04,.04]))
    def test_unbounded_lift(self):
        with self.assertRaisesRegex(ValueError,'configuration'):m.strip(trace(),grid(),np.zeros(3),'upper',.01,.00036)
    def test_invalid_kind(self):
        with self.assertRaisesRegex(ValueError,'configuration'):m.strip(trace(),grid(),np.zeros(3),'side',.0001,.00036)
    def test_absent_aperture(self):
        with self.assertRaisesRegex(ValueError,'aperture'):m.aperture(grid(),grid(),np.zeros(3))
    def test_gate_pass(self):self.assertTrue(m.qualify(gate()))
    def test_gate_skin_penetration(self):q=gate();q['skin_min_mm']=-.01;self.assertFalse(m.qualify(q))
    def test_gate_floating(self):q=gate();q['skin_max_mm']=.21;self.assertFalse(m.qualify(q))
    def test_gate_anchor(self):q=gate();q['anchor_error_mm']=.002;self.assertFalse(m.qualify(q))
    def test_gate_wide(self):q=gate();q['width_mm']=.61;self.assertFalse(m.qualify(q))
    def test_gate_missing_pose(self):q=gate();q['gaze']=q['gaze'][:-1];self.assertFalse(m.qualify(q))
    def test_gate_eye_overlap(self):q=gate();q['gaze'][0]['inside']=1;self.assertFalse(m.qualify(q))
    def test_gate_eye_gap(self):q=gate();q['gaze'][0]['min_mm']=.099;self.assertFalse(m.qualify(q))
    def test_gate_occlusion(self):q=gate();q['rest_occluded_pixels']=1;self.assertFalse(m.qualify(q))
    def test_gate_hidden(self):q=gate();q['visible_pixels']=0;self.assertFalse(m.qualify(q))
    def test_gate_nonfinite(self):q=gate();q['skin_max_mm']=float('nan');self.assertFalse(m.qualify(q))
    def test_visibility(self):
        a={k:[{'eye':e,'part':p,'selected_pixels':100,'pass':True} for e in ('l','r') for p in ('iris','pupil')] for k in ('front','three_quarter')};b=copy.deepcopy(a);b['three_quarter'][0]['selected_pixels']=98;self.assertEqual(len(m.relative_visibility(a,b)),8)
    def test_visibility_regression(self):
        a={k:[{'eye':e,'part':p,'selected_pixels':100,'pass':True} for e in ('l','r') for p in ('iris','pupil')] for k in ('front','three_quarter')};b=copy.deepcopy(a);b['front'][0]['selected_pixels']=99
        with self.assertRaisesRegex(ValueError,'visibility regression'):m.relative_visibility(a,b)
    def test_input_missing(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError,'input budget'):m.read_input(Path(d),Path(d))

if __name__=='__main__':unittest.main()
