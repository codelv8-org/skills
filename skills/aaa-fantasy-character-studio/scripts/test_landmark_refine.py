import copy, json, tempfile, unittest
from pathlib import Path
import numpy as np
from PIL import Image
from landmark_refine import CAMERA,VIEWS,project,triangulate,validate,sha,solve_warp,shape_gate,mask,sliver_repair

class LandmarkTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.d=Path(self.tmp.name)
        self.src=self.d/'source.json';self.src.write_text('source');self.glb=self.d/'base.glb';self.glb.write_bytes(b'base')
        self.v=np.array([[0,1.65,.09],[.025,1.64,.08],[-.025,1.64,.08],[0,1.62,.08],[0,1.80,0]],np.float32)
        self.cams={k:{'direction':list(d),**CAMERA} for k,d in VIEWS.items()}
        self.target=self.v[:4].astype(float)+[0,0,-.002]
        self.m={'schema_version':'1.0.0','evidence_class':'SYNTHETIC_DESIGN','basis':'Test fixture, authored synthetic points, not observations.','source_sha256':sha(self.src),'baseline_glb_sha256':sha(self.glb),'cameras':self.cams,'landmarks':[]}
        for i,p in enumerate(self.target):
            self.m['landmarks'].append({'id':str(i),'vertex':i,'source_m':self.v[i].tolist(),'observations':[{'view':k,'role':'holdout' if k=='three_quarter' else 'fit','px':project(p,self.cams[k]).tolist()} for k in ('front','side','three_quarter')]})
    def valid(self,m=None,rd=None):return validate(self.m if m is None else m,self.v,self.src,self.glb,rd)
    def reviewed(self):
        m=copy.deepcopy(self.m);m['evidence_class']='REVIEWED_ORTHOGRAPHIC';m['reference_views']={}
        for k in VIEWS:
            p=self.d/(k+'.png');Image.new('RGB',(400,400)).save(p)
            m['reference_views'][k]={'filename':p.name,'sha256':sha(p),'provenance':'Synthetic intake test only','rights':'Original synthetic test fixture','calibration_review':'Synthetic contract test only'}
        for l in m['landmarks']:
            for o in l['observations']:o['visibility']='observed'
        return m
    def test_triangulate_exact(self):
        ids,p,qa=self.valid();np.testing.assert_allclose(p,self.target,atol=1e-8);self.assertEqual(len(qa),4)
    def test_warp_control_and_lock(self):
        ids,p,_=self.valid();new=solve_warp(self.v,ids,p);np.testing.assert_allclose(new[ids],p,atol=1e-7);np.testing.assert_array_equal(new[mask(self.v)==0],self.v[mask(self.v)==0])
    def test_stale_source(self):
        self.src.write_text('changed');self.assertRaises(ValueError,self.valid)
    def test_stale_glb(self):
        self.glb.write_bytes(b'changed');self.assertRaises(ValueError,self.valid)
    def test_stale_vertex(self):
        self.m['landmarks'][0]['source_m'][2]+=.01;self.assertRaises(ValueError,self.valid)
    def test_duplicate_vertex(self):
        self.m['landmarks'][1]['vertex']=0;self.assertRaises(ValueError,self.valid)
    def test_camera_change(self):
        self.m['cameras']['front']['pixels_per_meter']+=1;self.assertRaises(ValueError,self.valid)
    def test_missing_holdout(self):
        self.m['landmarks'][0]['observations'].pop();self.assertRaises(ValueError,self.valid)
    def test_inconsistent_holdout(self):
        self.m['landmarks'][0]['observations'][2]['px'][0]+=8;self.assertRaises(ValueError,self.valid)
    def test_duplicate_view(self):
        self.m['landmarks'][0]['observations'][1]['view']='front';self.assertRaises(ValueError,self.valid)
    def test_nonfinite_pixel(self):
        self.m['landmarks'][0]['observations'][0]['px'][0]=float('nan');self.assertRaises(ValueError,self.valid)
    def test_outside_pixel(self):
        self.m['landmarks'][0]['observations'][0]['px'][0]=-1;self.assertRaises(ValueError,self.valid)
    def test_ill_conditioned_camera(self):
        obs=self.m['landmarks'][0]['observations'];cams=copy.deepcopy(self.cams);cams['side']=cams['front'];self.assertRaises(ValueError,triangulate,obs,cams)
    def test_review_contract(self):
        self.assertEqual(len(self.valid(self.reviewed(),self.d)[0]),4)
    def test_review_requires_dir(self):
        self.assertRaises(ValueError,self.valid,self.reviewed())
    def test_review_hash(self):
        m=self.reviewed();Image.new('RGB',(400,400),(1,2,3)).save(self.d/'front.png');self.assertRaises(ValueError,self.valid,m,self.d)
    def test_review_visibility(self):
        m=self.reviewed();m['landmarks'][0]['observations'][0]['visibility']='hidden';self.assertRaises(ValueError,self.valid,m,self.d)
    def test_review_path_escape(self):
        m=self.reviewed();m['reference_views']['front']['filename']='../front.png';self.assertRaises(ValueError,self.valid,m,self.d)
    def test_review_wrong_size(self):
        m=self.reviewed();p=self.d/'front.png';Image.new('RGB',(200,200)).save(p);m['reference_views']['front']['sha256']=sha(p);self.assertRaises(ValueError,self.valid,m,self.d)
    def test_shape_gate_rejects_flip(self):
        v=np.array([[0,1.65,.09],[.01,1.65,.09],[0,1.66,.09]],np.float32);t=np.array([[0,1,2]]);new=v.copy();new[[1,2]]=new[[2,1]];self.assertFalse(shape_gate(v,t,new)['pass'])
    def test_shape_gate_rejects_locked_motion(self):
        v=np.array([[0,1.8,.09],[.01,1.8,.09],[0,1.81,.09]],np.float32);t=np.array([[0,1,2]]);new=v.copy();new[:,2]+=.001;self.assertFalse(shape_gate(v,t,new)['pass'])
    def test_repair_rejects_large_face(self):
        v=np.array([[0,1.65,.09],[.01,1.65,.09],[0,1.66,.09]],np.float32);t=np.array([[0,1,2]]);new=v.copy();new[[1,2]]=new[[2,1]];_,r=sliver_repair(v,t,new);self.assertFalse(r['pass'])

if __name__=='__main__':unittest.main()
