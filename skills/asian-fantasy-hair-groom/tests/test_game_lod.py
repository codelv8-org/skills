import copy, json, pathlib, sys, tempfile, unittest
import numpy as np
from PIL import Image
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
import hair_ir as hi
import strand_cards as sc
import guide_physics as gp
import root_repair as rr
from backend_router import route, discover_local

OLD=ROOT/'examples/native-strands';NEW=ROOT/'examples/game-lod';IP=OLD/'fitted.hairir.json';SCALP=OLD/'inputs/scalp.json';MASTER=OLD/'v04'

class Cards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.ir,cls.p,cls.r,cls.meta,cls.err=sc.load_master(MASTER,IP,SCALP)
    def test_exact_source(self):
        # The root is reconstructed with floating-point barycentric arithmetic.
        # A byte-identical source can differ by a few ulps across BLAS builds.
        self.assertEqual(len(self.p),280)
        self.assertTrue(np.isfinite(self.err))
        self.assertGreaterEqual(self.err,0.0)
        self.assertLessEqual(self.err,1e-12)

    def test_displaced_source_root_rejected(self):
        import shutil
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'master';shutil.copytree(MASTER,p)
            with np.load(p/'strands.npz',allow_pickle=False) as original:
                arrays={k:original[k].copy() for k in original.files}
            arrays['points_m'][0,0,0]+=.001
            np.savez_compressed(p/'strands.npz',**arrays)
            with self.assertRaisesRegex(ValueError,'strand root mismatch'):
                sc.load_master(p,IP,SCALP)
    def test_split_membership(self):self.assertEqual(sum(len(v) for k,v in sc.clusters(self.meta,2)),280)
    def test_cross_projection(self):
        a=sc.clusters(self.meta,2,'cross_project');self.assertEqual(len(a),28);self.assertEqual(sum(len(v) for k,v in a),560);self.assertEqual(len({i for k,v in a for i in v}),280)
    def test_invalid_projection(self):self.assertRaises(ValueError,sc.clusters,self.meta,1,'cross_project')
    def test_orientation(self):
        p,r=self.p[:20],self.r[:20];a=sc.fit_cluster(p,r);b=sc.fit_cluster(p,r,quarter_turn=True);np.testing.assert_allclose(np.sum(a[1]*b[1],axis=1),0,atol=1e-10)
    def test_real_bake(self):
        fit=sc.fit_cluster(self.p[:20],self.r[:20]);a,n,q=sc.bake_swatch(fit,40,96,2);self.assertEqual(a.shape,(96,40,4));self.assertGreater(a[:,:,3].max(),0);self.assertEqual(a[:,:,3].min(),0);self.assertGreater(np.std(n[:,:,0]),0);self.assertEqual(q['fiber_count'],20)
    def test_mip(self):
        a=np.zeros((64,32),np.uint8);a[:,::2]=255;r=sc.mip_metrics(a);self.assertAlmostEqual(r[0]['raw_coverage'],.5);self.assertGreater(len(r),2);self.assertTrue(all(0<=x['scaled_coverage']<=1 for x in r))
    def test_exact_card_geometry(self):
        fit=sc.fit_cluster(self.p[:20],self.r[:20]);v,u,f=sc.card_mesh(fit,[.1,.2,.3,.4],12);self.assertEqual((len(v),len(f)),(24,22));np.testing.assert_allclose(v[:2].mean(axis=0),self.p[:20,0].mean(axis=0),atol=1e-12);self.assertTrue(np.all((u>=0)&(u<=1)))
    def test_budget_rejected_before_write(self):
        s=hi.load(NEW/'card-settings.json');s['lods'][0]['triangle_budget']=1
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'out';self.assertRaises(ValueError,sc.execute,IP,SCALP,MASTER,p,s);self.assertFalse(p.exists())
    def test_actual_lods(self):
        q=hi.load(NEW/'cards/card-lod-report.json');self.assertEqual([x['triangles'] for x in q['lods']],[840,392,168]);self.assertTrue(all(x['glb_reimport']=='PASS' and x['embedded_normal_mr_exact'] and x['source_fibers_covered']==280 for x in q['lods']));self.assertTrue(all(x['projected_fiber_instances']==560 for x in q['lods']))
    def test_atlas_gutters(self):
        m=hi.load(NEW/'cards/atlas-manifest.json');im=np.asarray(Image.open(NEW/'cards/alpha.png'));seen=np.zeros_like(im,bool);pad=m['padding_px'];self.assertEqual(m['size_px'],[im.shape[1],im.shape[0]])
        for x in m['swatches']:
            l,t,w,h=x['rect_px'];self.assertFalse(seen[t-pad:t+h+pad,l-pad:l+w+pad].any());seen[t-pad:t+h+pad,l-pad:l+w+pad]=True;self.assertFalse(im[t-pad:t,l-pad:l+w+pad].any());self.assertFalse(im[t+h:t+h+pad,l-pad:l+w+pad].any());self.assertFalse(im[t:t+h,l-pad:l].any());self.assertFalse(im[t:t+h,l+w:l+w+pad].any())
    def test_master_hash_mismatch(self):
        import shutil
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);shutil.copytree(MASTER,p/'master');r=hi.load(p/'master/strand-report.json');r['glb_sha256']='0'*64;hi.dump(p/'master/strand-report.json',r);self.assertRaises(ValueError,sc.load_master,p/'master',IP,SCALP)
    def test_source_binding_mismatch(self):
        import shutil
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);shutil.copytree(MASTER,p/'master');m=hi.load(p/'master/strand-bindings.json');m[0]['root_binding']['triangle']=(m[0]['root_binding']['triangle']+1)%len(hi.load(SCALP)['triangles']);hi.dump(p/'master/strand-bindings.json',m);self.assertRaises(ValueError,sc.load_master,p/'master',IP,SCALP)
    def test_material_reimport(self):
        import trimesh
        for lod in ['LOD0','LOD1','LOD2']:
            m=trimesh.load(NEW/'cards'/f'{lod}.glb',force='mesh',process=False);self.assertEqual(m.visual.material.alphaMode,'MASK');self.assertTrue(m.visual.material.doubleSided);np.testing.assert_array_equal(np.asarray(m.visual.material.baseColorTexture.convert('RGBA')),np.asarray(Image.open(NEW/'cards/basecolor-alpha.png')))
    def test_projection_repair_evidence(self):
        q=hi.load(NEW/'preview/mask-comparison.json');self.assertGreater(q['views']['LOD0']['side']['mask_iou'],.7);self.assertEqual(q['status'],'REVIEW_REQUIRED')

class Dynamics(unittest.TestCase):
    def setUp(self):self.ir=hi.load(IP);self.s=hi.load(NEW/'physics-settings.json');self.s.update(steps=5,iterations=80)
    def test_pins(self):
        p,pins,r=gp.simulate(self.ir,SCALP,self.s);self.assertEqual(p.shape,(6,14,16,3));np.testing.assert_allclose(p[:,pins],np.broadcast_to(p[0,pins],p[:,pins].shape),atol=0);self.assertEqual(r['max_pin_error_m'],0)
    def test_motion_nonzero(self):
        p,pins,r=gp.simulate(self.ir,SCALP,self.s);self.assertGreater(r['max_displacement_m'],0);self.assertLessEqual(r['max_segment_relative_error'],r['segment_error_limit']);self.assertEqual(r['dense_strands'],'NOT_SIMULATED')
    def test_invalid_budget(self):self.s['steps']=999;self.assertRaises(ValueError,gp.simulate,self.ir,SCALP,self.s)
    def test_invalid_proxy(self):self.s['proxy_ellipsoid']['scope']='anatomical';self.assertRaises(ValueError,gp.simulate,self.ir,SCALP,self.s)
    def test_unknown_target(self):self.assertEqual(gp.root_distribution(self.ir,SCALP)['regions'][0]['target_coverage'],'UNKNOWN_NO_APPROVED_REGION_MASK')
    def test_patch_explicit(self):
        d=hi.load(NEW/'reviewed-root-patch.json');p,r=rr.apply(self.ir,SCALP,d);self.assertEqual(len(p['guides']),15);self.assertEqual(len(self.ir['guides']),14);self.assertEqual(r['before']['regions'][0]['occupied_triangles'],14);self.assertEqual(r['after']['regions'][0]['occupied_triangles'],15);self.assertEqual(r['changes'][0]['tip_shift_m'],0);self.assertEqual(r['visual_review'],'REQUIRED')
    def test_patch_no_approval(self):
        d=hi.load(NEW/'reviewed-root-patch.json');d['approved']=False;self.assertRaises(ValueError,rr.apply,self.ir,SCALP,d)
    def test_patch_bad_mask(self):
        d=hi.load(NEW/'reviewed-root-patch.json');d['approved_triangles_by_region']['curtain'].remove(d['operations'][0]['triangle']);self.assertRaises(ValueError,rr.apply,self.ir,SCALP,d)
    def test_patch_bad_hash(self):
        d=hi.load(NEW/'reviewed-root-patch.json');d['scalp_sha256']='0'*64;self.assertRaises(ValueError,rr.apply,self.ir,SCALP,d)
    def test_patch_shift_limit(self):
        d=hi.load(NEW/'reviewed-root-patch.json');d['operations'][0]['max_shift_m']=.00001;self.assertRaises(ValueError,rr.apply,self.ir,SCALP,d)
    def test_tie_pin(self):
        # Use original explicit tie fixture from the v0.4 strand tests, preserving endpoints.
        import test_native_strands as t
        from native_strands import resample
        z=t.Strands();z.setUp()
        try:
            g=copy.deepcopy(z.ir['guides'][0]);g['id']='tail';g['clump_parent']='a';g['points_m']=(t.POINTS+t.POINTS[-1]).tolist();g['root_binding']={'kind':'tie','basis':'fixture','anchor_id':'anchor'};z.ir['anchors']=[{'id':'anchor','kind':'tie','position_m':t.POINTS[-1].tolist(),'basis':'fixture'}];z.ir['guides'].append(g)
            settings=copy.deepcopy(self.s);settings.pop('proxy_ellipsoid');settings['steps']=3
            p,pins,r=gp.simulate(z.ir,z.scalp,settings);self.assertTrue(pins[0,-1] and pins[1,0]);np.testing.assert_array_equal(p[:,0,-1],p[:,1,0]);self.assertEqual(r['max_pin_error_m'],0)
        finally:z.tearDown()
    def test_patch_move(self):
        d=hi.load(NEW/'reviewed-root-patch.json');d['operations'][0]['op']='move';p,r=rr.apply(self.ir,SCALP,d);self.assertEqual(len(p['guides']),14);self.assertEqual(r['changes'][0]['tip_shift_m'],0)

class Capability(unittest.TestCase):
    def test_actual_game_smokes(self):
        m=discover_local('hosted');self.assertEqual(route(m,['projected_strand_atlas','strand_card_lods','guide_proxy_dynamics','reviewed_root_patch'])['selected'],'native_python')
    def test_no_dcc_upgrade(self):
        m={'schema_version':'0.2','backends':[{'id':'native_python','location':'hosted','available':True,'approved':True,'version':'test','capabilities':{x:{'status':'PASS','evidence':'fixture'} for x in ['native_groom','atlas_bake','dynamics','strand_card_lods']}}]};self.assertEqual(route(m,['native_groom','atlas_bake','dynamics'])['status'],'BLOCKED')

if __name__=='__main__':unittest.main()
