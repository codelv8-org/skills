"""Deterministic v3.4 contract tests; full measured fixture is separate."""
import copy, json, tempfile, unittest
from pathlib import Path
import numpy as np
from PIL import Image
from scalp_refinement import disk_boundary, harmonic_uv
from groom_repair import repair
from textured_assembly import tangents, parse_glb, acc, pin_strands
from visual_gap_qa import coverage, VIEWS, CENTER, SCALE, SIZE
from render_masked import raster
from hair_ready import dump

class VisualTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.v=np.array([[0.,0,0],[1,0,0],[1,1,0],[0,1,0],[.5,.5,0]])
        self.t=np.array([[0,1,4],[1,2,4],[2,3,4],[3,0,4]])
        self.ir={'guides':[{'id':'test','root_binding':{'kind':'scalp_barycentric'},'points_m':[[i/10,0,0] for i in range(11)]}]}
        self.spec={'schema_version':'1.0.0','basis':'measured synthetic collision','changes':[{'guide_id':'test','offset_m':[0,.01,0],'center':.5,'halfwidth':.2}]}
    def tearDown(self):self.tmp.cleanup()
    def test_disk(self):self.assertEqual(len(disk_boundary(self.v,self.t)[0]),4)
    def test_harmonic_center(self):
        uv,b,p=harmonic_uv(self.v,self.t);np.testing.assert_allclose(uv[4],[.5,.5],atol=1e-12);self.assertEqual(p,4.)
    def test_harmonic_uv_bounds(self):
        uv,_,_=harmonic_uv(self.v,self.t);self.assertTrue(np.all((uv>=0)&(uv<=1)))
    def test_bad_winding(self):
        t=self.t.copy();t[0]=t[0,::-1]
        with self.assertRaises(ValueError):disk_boundary(self.v,t)
    def test_nonmanifold(self):
        with self.assertRaises(ValueError):disk_boundary(self.v,np.vstack((self.t,self.t[0])))
    def test_isolated(self):
        with self.assertRaises(ValueError):disk_boundary(np.vstack((self.v,[2,2,2])),self.t)
    def test_repair_immutable(self):
        orig=copy.deepcopy(self.ir);out,r=repair(self.ir,self.spec);self.assertEqual(self.ir,orig);self.assertEqual(out['guides'][0]['points_m'][5],[.5,.01,0.]);self.assertEqual(r[0]['max_displacement_m'],.01)
    def test_repair_endpoints(self):
        out,_=repair(self.ir,self.spec);self.assertEqual(out['guides'][0]['points_m'][::10],self.ir['guides'][0]['points_m'][::10])
    def test_repair_limit(self):
        self.spec['changes'][0]['offset_m']=[0,.02,0]
        with self.assertRaises(ValueError):repair(self.ir,self.spec)
    def test_repair_root_range(self):
        self.spec['changes'][0]['center']=.1
        with self.assertRaises(ValueError):repair(self.ir,self.spec)
    def test_repair_duplicate(self):
        self.spec['changes']*=2
        with self.assertRaises(ValueError):repair(self.ir,self.spec)
    def test_repair_unknown(self):
        self.spec['changes'][0]['guide_id']='stale'
        with self.assertRaises(ValueError):repair(self.ir,self.spec)
    def test_tangent(self):
        v=self.v[:3];n=np.tile([0.,0,1.],(3,1));q=tangents(v,np.array([[0,1,2]]),v[:,:2],n);np.testing.assert_allclose(q,np.tile([1.,0,0,1.],(3,1)),atol=1e-12)
    def test_degenerate_uv(self):
        with self.assertRaises(ValueError):tangents(self.v[:3],np.array([[0,1,2]]),np.zeros((3,2)),np.tile([0.,0,1.],(3,1)))
    def test_bad_glb(self):
        p=self.root/'a.glb';p.write_bytes(b'0'*32)
        with self.assertRaises(ValueError):parse_glb(p)
    def test_accessor_bounds(self):
        d={'accessors':[{'bufferView':0,'componentType':5126,'type':'VEC3','count':2}],'bufferViews':[{'buffer':0,'byteLength':12}]}
        with self.assertRaises(ValueError):acc(d,bytes(24),0,'VEC3',(5126,))
    def test_alpha_discard(self):
        p={'v':np.array([[-.5,-.5,0],[.5,-.5,0],[0,.5,0]]),'t':np.array([[0,1,2]]),'n':np.tile([0.,0,1.],(3,1)),'uv':np.array([[0,0],[1,0],[.5,1]]),'rgba':np.ones((2,2,4)),'cutoff':.35,'factor':[1,1,1,1],'hair':True}
        _,a=raster([p],(0,0,1),(0,0,0),16,32);self.assertGreater((a==2).sum(),0);p['rgba'][:,:,3]=0;_,b=raster([p],(0,0,1),(0,0,0),16,32);self.assertEqual((b==2).sum(),0)
    def test_coverage(self):
        m=self.root/'m';r=self.root/'r';m.mkdir();r.mkdir();report={'center_m':CENTER,'pixels_per_meter':SCALE,'size':SIZE,'glb_sha256':'a'*64,'views':{k:{'camera':v} for k,v in VIEWS.items()}};(r/'render-report.json').write_bytes(dump(report));mask=np.zeros((SIZE,SIZE),np.uint8);mask[:10,:10]=255;label=np.zeros_like(mask);label[:5,:10]=2
        for k in VIEWS:Image.fromarray(mask).save(m/(k+'-scalp-mask.png'));Image.fromarray(label).save(r/(k+'-labels.png'))
        self.assertEqual(coverage(m,r)['mean_coverage'],.5);report['pixels_per_meter']=1;(r/'render-report.json').write_bytes(dump(report))
        with self.assertRaises(ValueError):coverage(m,r)
