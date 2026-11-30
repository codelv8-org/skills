import copy
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image
import jsonschema

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import vision_reference as vr
import hair_ir as hi
import card_core as cc


def cam(axis='front'):
    return {'kind':'orthographic_affine_px','status':'calibrated','basis':'analytic test','matrix':[[100,0,0,64] if axis=='front' else [0,100,0,64],[0,0,-100,64]]}


def legacy():
    return {'units':'m','seed':1,'triangle_budget':100,'custom_meta':{'kept':True},'guides':[{'id':'a','region':'crown','points':[[0,0,0],[0,0,-.1],[.02,.01,-.2]],'widths_m':[.01,.02,.002],'width_axis':[1,0,0],'uv_rect':[0,0,1,1],'cross_segments':2,'bow':.15,'root_uv':[.2,.3],'custom_key':'retained'}]}


def migrate(d=None):return hi.from_legacy(legacy() if d is None else d,confirm_frame=True)


class OrientationTests(unittest.TestCase):
    def test_horizontal_vertical_diagonal(self):
        y,x=np.mgrid[:128,:128];m=np.ones((128,128),bool)
        for theta in (0,np.pi/2,np.pi/4,3*np.pi/4):
            phase=(-math.sin(theta)*x+math.cos(theta)*y)*2*np.pi/9
            gray=(127+105*np.cos(phase)).astype(np.uint8);rgb=np.repeat(gray[:,:,None],3,axis=2)
            a,c,valid=vr.axial_orientation(rgb,m);delta=np.abs((a[valid]-theta+np.pi/2)%np.pi-np.pi/2)
            self.assertGreater(valid.sum(),10000);self.assertLess(float(np.median(delta)),.035)
    def test_flat_texture_rejected(self):
        im=np.full((64,64,3),120,np.uint8);_,_,v=vr.axial_orientation(im,np.ones((64,64),bool));self.assertFalse(v.any())
    def test_tiny_mask_rejected_as_orientation(self):
        im=np.zeros((64,64,3),np.uint8);m=np.zeros((64,64),bool);m[:,30:33]=True;im[m]=255;_,_,v=vr.axial_orientation(im,m);self.assertFalse(v.any())
    def test_bad_shapes(self):
        with self.assertRaises(ValueError):vr.axial_orientation(np.zeros((12,12,3),np.uint8),np.zeros((11,11),bool))
    def test_polygon_exclusion(self):
        m=vr.rasterize_polygons((64,64),[[[5,5],[58,5],[58,58],[5,58]]],[[[20,20],[30,20],[30,30],[20,30]]]);self.assertTrue(m[8,8]);self.assertFalse(m[25,25]);self.assertFalse(m[0,0])
    def test_polygon_bounds(self):
        with self.assertRaises(ValueError):vr.rasterize_polygons((64,64),[[[0,0],[64,5],[2,8]]])


class CameraTests(unittest.TestCase):
    def test_sparse_landmark_exact(self):
        p=[.03,.02,-.1];obs=[(c,vr.project_points([p],c)[0].tolist()) for c in [cam(),cam('side')]];fit=vr.lift_correspondence(obs);np.testing.assert_allclose(fit['point_m'],p,atol=1e-12)
    def test_parallel_camera_rejected(self):
        with self.assertRaises(ValueError):vr.lift_correspondence([(cam(),[60,60]),(cam(),[60,60])])
    def test_inconsistent_landmark_rejected(self):
        with self.assertRaises(ValueError):vr.lift_correspondence([(cam(),[60,60]),(cam('side'),[60,80])])
    def test_unknown_camera_projection_rejected(self):
        with self.assertRaises(ValueError):vr.project_points([[0,0,0]],None)
    def test_skew_camera_rejected(self):
        c=cam();c['matrix'][0][2]=20
        with self.assertRaises(ValueError):vr.camera_validate(c)
    def test_mask_identity_and_shift(self):
        a=np.zeros((64,64),bool);a[10:50,10:50]=True;b=np.roll(a,5,axis=1);self.assertEqual(vr.compare_masks(a,a,head_height_px=50,camera_verified=True)['iou'],1);self.assertAlmostEqual(vr.compare_masks(a,b,head_height_px=50,camera_verified=True)['iou'],35/45)
    def test_unmatched_camera_refused(self):
        a=np.ones((20,20),bool)
        with self.assertRaises(ValueError):vr.compare_masks(a,a,head_height_px=20)


class ReferenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name);self.im=np.tile(np.arange(80,dtype=np.uint8),(80,1));Image.fromarray(self.im).convert('RGB').save(self.p/'image.png');m=np.zeros((80,80),np.uint8);m[8:72,8:72]=255;Image.fromarray(m).save(self.p/'mask.png');self.v={'id':'front','label':'front','image':'image.png','mask':'mask.png','mask_method':'human_reviewed','camera':None,'landmarks':[{'id':'hidden','status':'unknown','xy_px':None,'basis':'occluded'}]};self.m={'schema_version':'0.3.0','mode':'single','views':[self.v],'unobserved':['back and depth']}
    def tearDown(self):self.tmp.cleanup()
    def go(self):vr.save_json(self.p/'manifest.json',self.m);return vr.analyze(self.p/'manifest.json',self.p/'out')
    def test_single_no_hallucinated_depth(self):
        r=self.go();self.assertEqual(r['g1_status'],'PARTIAL');self.assertEqual(r['views'][0]['depth']['status'],'unknown');self.assertEqual(r['views'][0]['orientation']['signed_root_to_tip'],'NOT_INFERRED');self.assertEqual(r['calibrated_view_count'],0)
    def test_unknown_point_must_have_no_coords(self):
        self.v['landmarks'][0]['xy_px']=[10,10]
        with self.assertRaises(ValueError):self.go()
    def test_mask_path_traversal(self):
        self.v['mask']='../no.png'
        with self.assertRaises(ValueError):self.go()
    def test_nonbinary_mask(self):
        Image.fromarray(np.full((80,80),128,np.uint8)).save(self.p/'mask.png')
        with self.assertRaises(ValueError):self.go()
    def test_wrong_crop_size(self):
        self.v['crop_px']=[0,0,40,40]
        with self.assertRaises(ValueError):self.go()
    def test_multiview_duplicate_rejected(self):
        v=copy.deepcopy(self.v);v['id']='left';v['label']='left';self.m['views'].append(v);self.m['mode']='multiview'
        with self.assertRaises(ValueError):self.go()
    def test_mode_count_mismatch(self):
        self.m['mode']='multiview'
        with self.assertRaises(ValueError):self.go()
    def test_unreviewed_mask_refused(self):
        self.v['mask_method']='raw_model'
        with self.assertRaises(ValueError):self.go()
    def test_relative_depth_stays_relative(self):
        np.save(self.p/'depth.npy',np.ones((80,80),np.float32));self.v['depth']={'kind':'relative_estimate','file':'depth.npy','basis':'test prior'};r=self.go();self.assertEqual(r['views'][0]['depth']['kind'],'relative_estimate')
    def test_metric_depth_requires_camera(self):
        np.save(self.p/'depth.npy',np.ones((80,80),np.float32));self.v['depth']={'kind':'metric_measured','file':'depth.npy','units':'m','basis':'test'}
        with self.assertRaises(ValueError):self.go()
    def test_existing_output_refused(self):
        self.go()
        with self.assertRaises(ValueError):self.go()
    def test_schema(self):
        s=hi.load(ROOT/'templates/vision-reference.schema.json');jsonschema.Draft202012Validator.check_schema(s);jsonschema.Draft202012Validator(s).validate(self.m)
    def test_analysis_only_not_geometry(self):
        self.go();ir=hi.from_legacy({'units':'m','guides':[]},self.p/'out'/'reference-analysis.json');self.assertEqual(hi.validate_ir(ir)['view_count'],1)
        with self.assertRaises(ValueError):hi.to_cards(ir)


class HairIRTests(unittest.TestCase):
    def test_exact_legacy_roundtrip(self):
        d=legacy();ir=migrate(d);self.assertEqual(hi.to_cards(ir),d);self.assertEqual(cc.compile_mesh(hi.to_cards(ir)),cc.compile_mesh(d));self.assertEqual(hi.handoff_report(ir)['status'],'PARTIAL')
    def test_missing_frame_confirmation(self):
        with self.assertRaises(ValueError):hi.from_legacy(legacy())
    def test_unknown_version(self):
        ir=migrate();ir['schema_version']='9'
        with self.assertRaises(ValueError):hi.validate_ir(ir)
    def test_duplicate_guide_id(self):
        ir=migrate();ir['guides'].append(copy.deepcopy(ir['guides'][0]))
        with self.assertRaises(ValueError):hi.validate_ir(ir)
    def test_legacy_extension_conflict(self):
        ir=migrate();ir['guides'][0]['legacy_extensions']['points']=[]
        with self.assertRaises(ValueError):hi.validate_ir(ir)
    def test_clump_cycle(self):
        ir=migrate();ir['guides'][0]['clump_parent']='a'
        with self.assertRaises(ValueError):hi.validate_ir(ir)
    def test_missing_clump_parent(self):
        ir=migrate();ir['guides'][0]['clump_parent']='ghost'
        with self.assertRaises(ValueError):hi.validate_ir(ir)
    def test_duplicate_points(self):
        ir=migrate();ir['guides'][0]['points_m'][1]=ir['guides'][0]['points_m'][0]
        with self.assertRaises(ValueError):hi.validate_ir(ir)
    def test_unverified_binding_cannot_claim_triangle(self):
        ir=migrate();ir['guides'][0]['root_binding']['triangle']=0
        with self.assertRaises(ValueError):hi.validate_ir(ir)
    def test_invalid_barycentric(self):
        ir=migrate();ir['scalp']={'sha256':'a'*64,'triangle_count':1,'format':'triangulated_head_local_json','source':'test'};ir['guides'][0]['root_binding']={'kind':'scalp_barycentric','triangle':0,'barycentric':[.5,.5,.5],'basis':'test'}
        with self.assertRaises(ValueError):hi.validate_ir(ir)
    def test_root_distances_and_hash(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'scalp.json';hi.dump(p,{'coordinate_system':hi.FRAME,'vertices_m':[[0,0,0],[.1,0,0],[0,.1,0]],'triangles':[[0,1,2]]});ir=migrate();ir['scalp']={'sha256':hi.digest(p),'triangle_count':1,'format':'triangulated_head_local_json','source':'test triangle'};g=ir['guides'][0];g['root_binding']={'kind':'scalp_barycentric','triangle':0,'barycentric':[1,0,0],'basis':'exact fixture'};self.assertEqual(hi.verify_bindings(ir,p)['status'],'PASS');g['points_m'][0]=[0,0,.003];self.assertEqual(hi.verify_bindings(ir,p)['status'],'FAIL');ir['scalp']['sha256']='0'*64
            with self.assertRaises(ValueError):hi.verify_bindings(ir,p)
    def test_tie_requires_parent_end(self):
        ir=migrate();g=ir['guides'][0];tail=copy.deepcopy(g);tail['id']='tail';tail['clump_parent']='a';tail['points_m']=[[.02,.01,-.2],[.03,.02,-.25],[.04,.03,-.3]];tail['root_binding']={'kind':'tie','anchor_id':'tie1','basis':'known fixture'};ir['anchors']=[{'id':'tie1','kind':'tie','position_m':[.02,.01,-.2],'basis':'test'}];ir['guides'].append(tail);self.assertEqual(hi.validate_ir(ir)['guide_count'],2);g['points_m'][-1]=[.03,.01,-.2]
        with self.assertRaises(ValueError):hi.validate_ir(ir)
    def test_native_status_not_falsified(self):
        ir=migrate();ir['native_backend_status']='PASS'
        with self.assertRaises(ValueError):hi.validate_ir(ir)
    def test_guide_schema(self):
        s=hi.load(ROOT/'templates/hairir.schema.json');jsonschema.Draft202012Validator.check_schema(s);jsonschema.Draft202012Validator(s).validate(migrate())
    def test_nonfinite_extension(self):
        ir=migrate();ir['guides'][0]['legacy_extensions']['foo']=float('nan')
        with self.assertRaises(ValueError):hi.validate_ir(ir)
    def test_unrecognized_root_field(self):
        ir=migrate();ir['unknown']='lost'
        with self.assertRaises(ValueError):hi.validate_ir(ir)

if __name__=='__main__':unittest.main()
