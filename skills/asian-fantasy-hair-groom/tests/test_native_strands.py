import copy, json, pathlib, sys, tempfile, unittest
import numpy as np
import jsonschema
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
import hair_ir as hi
import native_strands as ns
import guide_reconstruction as gr
import vision_reference as vr
from strand_fixture import settings
from backend_router import discover_local, route

CAM1={'id':'a','camera':{'kind':'orthographic_affine_px','status':'calibrated','basis':'synthetic','matrix':[[1000,0,0,100],[0,0,-1000,150]]}}
CAM2={'id':'b','camera':{'kind':'orthographic_affine_px','status':'calibrated','basis':'synthetic','matrix':[[0,1000,0,100],[0,0,-1000,150]]}}
POINTS=np.array([[0.,0.,0.],[.01,.01,.03],[.02,.02,.06],[.03,.04,.08]])

def obs(p=POINTS,views=(CAM1,CAM2)):
    return [{'view_id':v['id'],'points_px':vr.project_points(p,v['camera']).tolist(),'reviewed':True,'root_to_tip':True,'basis':'known synthetic sample indexes'} for v in views]

class Fitting(unittest.TestCase):
    def setUp(self):self.views={'a':copy.deepcopy(CAM1),'b':copy.deepcopy(CAM2)};self.masks={k:np.ones((250,250),bool) for k in self.views};self.o=obs()
    def test_multi_exact(self):p,s,e,c=gr.fit_samples(self.o,self.views,self.masks);np.testing.assert_allclose(p,POINTS,atol=1e-12);self.assertEqual(s,'observed_projection');self.assertLess(e,1e-10)
    def test_single_blocks_unknown(self):self.assertRaises(ValueError,gr.fit_samples,self.o[:1],self.views,self.masks)
    def test_single_inferred_prior(self):p,s,e,c=gr.fit_samples(self.o[:1],self.views,self.masks,{'kind':'authored_normal_coordinate_m','approved':True,'basis':'fixture known prior','values_m':POINTS[:,1].tolist()});np.testing.assert_allclose(p,POINTS,atol=1e-12);self.assertEqual(s,'inferred')
    def test_single_prior_needs_approval(self):self.assertRaises(ValueError,gr.fit_samples,self.o[:1],self.views,self.masks,{'kind':'authored_normal_coordinate_m','approved':False,'basis':'unknown','values_m':POINTS[:,1].tolist()})
    def test_correspondence_index_mismatch(self):self.o[1]['points_px'].pop();self.assertRaises(ValueError,gr.fit_samples,self.o,self.views,self.masks)
    def test_duplicate_view(self):self.o[1]['view_id']='a';self.assertRaises(ValueError,gr.fit_samples,self.o,self.views,self.masks)
    def test_unreviewed(self):self.o[0]['reviewed']=False;self.assertRaises(ValueError,gr.fit_samples,self.o,self.views,self.masks)
    def test_unsigned(self):self.o[0]['root_to_tip']=False;self.assertRaises(ValueError,gr.fit_samples,self.o,self.views,self.masks)
    def test_uncalibrated(self):self.views['a']['camera']=None;self.assertRaises(ValueError,gr.fit_samples,self.o,self.views,self.masks)
    def test_parallel_cameras(self):self.views['b']['camera']=copy.deepcopy(self.views['a']['camera']);self.assertRaises(ValueError,gr.fit_samples,self.o,self.views,self.masks)
    def test_inconsistent_views(self):self.o[1]['points_px'][2][1]+=20;self.assertRaises(ValueError,gr.fit_samples,self.o,self.views,self.masks)
    def test_outside_mask(self):self.masks['a'][150,100]=False;self.assertRaises(ValueError,gr.fit_samples,self.o,self.views,self.masks)
    def test_mask_hole_between_points(self):m=np.ones((100,100),bool);m[40:60,40:60]=False;self.assertFalse(gr.inside(m,[[10,10],[90,90]]))
    def test_multi_rejects_prior(self):self.assertRaises(ValueError,gr.fit_samples,self.o,self.views,self.masks,{'kind':'authored_normal_coordinate_m','approved':True,'basis':'x','values_m':[0]*4})
    def test_bad_camera(self):self.views['a']['camera']['matrix'][0][0]=2000;self.assertRaises(ValueError,gr.fit_samples,self.o,self.views,self.masks)
    def test_trace_valid_then_stops(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);mask=np.zeros((50,50),np.uint8);mask[5:45,15:35]=255;Image.fromarray(mask).save(p/'mask.png');valid=mask>0;valid[30:]=False;np.savez_compressed(p/'o.npz',angle_rad=np.full(mask.shape,np.pi/2),valid=valid);v={'id':'a','crop_size_px':[50,50],'mask_file':'mask.png','mask_sha256':hi.digest(p/'mask.png'),'orientation':{'file':'o.npz','sha256':hi.digest(p/'o.npz')}};r=gr.trace_axial(v,p,[25,10],[0,1],1,60);self.assertGreater(len(r['points_px']),10);self.assertEqual(r['stop_reason'],'low_coverage');self.assertTrue(all(a[1]<b[1] for a,b in zip(r['points_px'],r['points_px'][1:])))
    def test_manifest_evidence_hash_reject(self):
        p=ROOT/'examples/native-strands';m=hi.load(p/'fit-multi.json');m['analysis_sha256']='0'*64;self.assertRaises(ValueError,gr.build,m,p)
    def test_actual_public_fit_schema(self):
        p=ROOT/'examples/native-strands';m=hi.load(p/'fit-multi.json');jsonschema.Draft202012Validator(hi.load(ROOT/'templates/guide-fit.schema.json')).validate(m);ir,r=gr.build(m,p);self.assertEqual(r['status'],'PASS_FIT_ONLY');self.assertEqual(len(ir['guides']),14)

class Strands(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.p=pathlib.Path(self.t.name);self.scalp=self.p/'scalp.json';hi.dump(self.scalp,{'coordinate_system':hi.FRAME,'vertices_m':[[0,0,0],[.02,0,0],[0,.02,0]],'triangles':[[0,1,2]]});self.ir=hi.from_legacy({'units':'m','seed':3,'guides':[{'id':'a','region':'one','points':POINTS.tolist(),'widths_m':[.01,.01,.008,.003],'uv_rect':[0,0,1,1]}]},confirm_frame=True);self.ir['scalp']={'sha256':hi.digest(self.scalp),'triangle_count':1,'source':'synthetic fixture','format':'triangulated_head_local_json'};self.ir['guides'][0]['root_binding']={'kind':'scalp_barycentric','triangle':0,'barycentric':[1,0,0],'basis':'fixture'};self.s=settings(fibers_per_guide=6,subclumps=2,samples=10,sides=4,max_triangles=1000);self.s.pop('proxy_ellipsoid')
    def tearDown(self):self.t.cleanup()
    def go(self):return ns.expand(self.ir,self.scalp,self.s)
    def test_deterministic(self):a,r,m,q=self.go();b,s,n,_=self.go();np.testing.assert_array_equal(a,b);np.testing.assert_array_equal(r,s);self.assertEqual(m,n)
    def test_counts(self):a,r,m,q=self.go();self.assertEqual(a.shape,(6,10,3));self.assertEqual(q['planned_triangles'],480);self.assertEqual({x['subclump'] for x in m},{0,1})
    def test_barycentric_roots(self):a,r,m,q=self.go();v=np.asarray(hi.load(self.scalp)['vertices_m']);self.assertTrue(np.allclose(a[:,0],np.asarray([x['root_binding']['barycentric'] for x in m])@v));self.assertGreater(np.ptp(a[:,0,0]),0)
    def test_taper(self):a,r,m,q=self.go();self.assertTrue(np.all(r[:,0]>r[:,-1]));self.assertTrue(np.all(r>0))
    def test_budget(self):self.s['max_triangles']=10;self.assertRaises(ValueError,self.go)
    def test_unverified_root(self):self.ir['guides'][0]['root_binding']={'kind':'unverified','basis':'missing'};self.assertRaises(ValueError,self.go)
    def test_analysis_only(self):self.ir['guides']=[];self.assertRaises(ValueError,self.go)
    def test_region_face_reject(self):self.s['allowed_triangles_by_region']={'one':[]};self.assertRaises(ValueError,self.go)
    def test_hash_mismatch(self):self.ir['scalp']['sha256']='0'*64;self.assertRaises(ValueError,self.go)
    def test_settings_bad(self):self.s['subclumps']=12;self.assertRaises(ValueError,self.go)
    def test_tie_anchor(self):
        g=copy.deepcopy(self.ir['guides'][0]);g['id']='tail';g['clump_parent']='a';g['points_m']=(POINTS+POINTS[-1]).tolist();g['root_binding']={'kind':'tie','basis':'fixture','anchor_id':'anchor'};self.ir['anchors']=[{'id':'anchor','kind':'tie','position_m':POINTS[-1].tolist(),'basis':'fixture'}];self.ir['guides'].append(g);self.s['max_triangles']=2000;a,r,m,q=self.go();np.testing.assert_allclose(a[:6,-1],np.repeat(POINTS[-1][None],6,axis=0));np.testing.assert_allclose(a[6:,0],np.repeat(POINTS[-1][None],6,axis=0));self.assertEqual(q['tie_root_count'],6)
    def test_mesh_manifold_and_counts(self):
        import trimesh
        a,r,m,q=self.go();v,f=ns.tube_mesh(a,r,4);self.assertEqual(len(f),480);self.assertEqual(len(v),6*42);self.assertTrue(trimesh.Trimesh(vertices=v,faces=f,process=False).is_watertight)
    def test_reimport(self):
        ip=self.p/'ir.json';sp=self.p/'settings.json';hi.dump(ip,self.ir);hi.dump(sp,self.s);q=ns.execute(ip,self.scalp,sp,self.p/'out');self.assertEqual(q['glb_reimport'],'PASS');self.assertLess(q['glb_max_position_error_m'],1e-6);self.assertEqual(q['triangles'],480)
    def test_schema(self):jsonschema.Draft202012Validator(hi.load(ROOT/'templates/strand-settings.schema.json')).validate(self.s)
    def test_native_route(self):m=discover_local('hosted');self.assertEqual(route(m,['strand_geometry','strand_glb_export'])['selected'],'native_python');self.assertEqual(route(m,['native_groom'])['status'],'BLOCKED')
if __name__=='__main__':unittest.main()
