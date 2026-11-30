"""v3.2 bounded CPU diagnostic regression tests; no production claims."""
import unittest,tempfile,copy
from pathlib import Path
from native_mesh import mesh_part,compile_ir
from body_fixture import make_fixture
try:
    import numpy as np
    import vtk
    import PIL
    from surface_atlas import exact_uv_overlap,normal_data,make_charts,pack_charts,split_atlas,uv_metrics,repair_pack
    from surface_bake import tangent_basis,high_samples,ao_rays
    from body_rig import landmark_rig,skin_weights,clips,read_exact,evaluate,pose_metrics
    DEPS=True
except ImportError: DEPS=False

@unittest.skipUnless(DEPS,'optional v3.2 CPU dependencies missing')
class SurfaceTests(unittest.TestCase):
    def setUp(self):
        self.v=np.array([[0.,0,0],[1.,0,0],[0.,1,0],[0.,0,1.]])
        self.t=np.array([[0,2,1],[0,1,3],[0,3,2],[1,2,3]])
    def test_shared_edge_not_overlap(self):self.assertFalse(exact_uv_overlap([[0,0],[1,0],[0,1]],[[1,0],[1,1],[0,1]]))
    def test_shared_vertex_not_overlap(self):self.assertFalse(exact_uv_overlap([[0,0],[1,0],[0,1]],[[1,0],[2,0],[2,1]]))
    def test_positive_overlap(self):self.assertTrue(exact_uv_overlap([[0,0],[1,0],[0,1]],[[.1,.1],[.5,.1],[.1,.5]]))
    def test_identical_overlap(self):self.assertTrue(exact_uv_overlap([[0,0],[1,0],[0,1]],[[0,0],[1,0],[0,1]]))
    def test_disjoint_overlap(self):self.assertFalse(exact_uv_overlap([[0,0],[1,0],[0,1]],[[2,2],[3,2],[2,3]]))
    def test_tiny_overlap(self):self.assertTrue(exact_uv_overlap([[0,0],[1,0],[0,1]],[[.999999,0],[2,0],[1,1]]))
    def test_normals(self):
        _,n,a=normal_data(self.v,self.t);self.assertTrue(np.allclose(np.linalg.norm(n,axis=1),1));self.assertTrue(np.all(a>0))
    def test_degenerate_rejected(self):
        with self.assertRaises(ValueError):normal_data(self.v,np.array([[0,0,1]]))
    def test_charts_cover(self):
        c,_=make_charts(self.v,self.t,[0],{0:[0,0],1:[1,0],2:[0,1]},patch_m=2);self.assertEqual(sorted(f for a in c for f in a['faces']),list(range(4)))
    def test_atlas_exact_and_mapping(self):
        c,_=make_charts(self.v,self.t,[0],{0:[0,0],1:[1,0],2:[0,1]},patch_m=2);p,f,uv,m,ci,g,r,q,h=repair_pack(self.v,self.t,c,[0,1,2],1024,4);self.assertEqual(q['overlap_pairs'],0);self.assertTrue(np.array_equal(m[f],self.t));self.assertEqual(m[:3].tolist(),[0,1,2]);self.assertTrue(g)
    def test_atlas_invalid_bounds(self):
        c,_=make_charts(self.v,self.t,[0],{0:[0,0],1:[1,0],2:[0,1]},patch_m=2)
        with self.assertRaises(ValueError):pack_charts(c,128,4)
    def test_tangent_orthogonal(self):
        v=self.v[:3];t=np.array([[0,1,2]]);uv=v[:,:2];n=np.tile([0,0,1.],(3,1));a=tangent_basis(v,t,uv,n);self.assertTrue(np.allclose(a,np.tile([1,0,0,1.],(3,1))))
    def test_tangent_fold_rejected(self):
        with self.assertRaises(ValueError):tangent_basis(self.v[:3],np.array([[0,1,2]]),self.v[:3,:2][:,::-1],np.tile([0,0,1.],(3,1)))
    def test_exact_high_transfer(self):
        n,r=high_samples(self.v,self.t,self.v[[1,2]]);self.assertEqual(r['max_correspondence_error_m'],0);self.assertEqual(len(n),2)
    def test_high_transfer_moved_rejected(self):
        with self.assertRaises(ValueError):high_samples(self.v,self.t,self.v[[1,2]]+.1)
    def test_ao_rays_geometry(self):
        _,n,_=normal_data(self.v,self.t);a,r=ao_rays(self.v,self.t,self.v,n,radius=.03,rays=4);self.assertEqual(r['rays'],16);self.assertTrue(np.all((a>=0)&(a<=1)))
    def test_rig_head_pivot(self):
        s={'parameters':{'height_m':1.833,'shoulder_scale':1.,'hip_scale':1.}};j,w,seg=landmark_rig(s,[0,1.617397645596072,0]);self.assertEqual(len(j),20);self.assertTrue(np.array_equal(w['head'],[0,1.617397645596072,0]));self.assertEqual(len(set(x['id'] for x in j)),20)
    def test_authored_clip_endpoints(self):
        self.assertEqual(len(clips()),4)
        for c in clips():
            for t in c['tracks']:self.assertEqual(t['values'][0],t['values'][-1]);self.assertAlmostEqual(np.linalg.norm(t['values'][1]),1)
    def test_pose_area_ratio(self):
        r=pose_metrics(self.v,self.v*2,self.t);self.assertTrue(np.allclose(r['area_ratio_p01_p50_p99'],4));self.assertEqual(r['collapsed_faces'],0)
    def test_pose_collapsed_detected(self):self.assertEqual(pose_metrics(self.v,np.zeros_like(self.v),self.t)['collapsed_faces'],4)

class CompilerExtensions(unittest.TestCase):
    def test_seam_group_smooth(self):
        a={'kind':'mesh','positions':[[0,0,0],[1,0,0],[0,1,0],[0,0,0],[0,0,1],[1,0,0]],'faces':[[0,1,2],[3,4,5]],'uv':[[0,0],[1,0],[0,1],[0,0],[1,0],[0,1]],'smooth_seam_groups':[[0,3],[1,5]]};p=mesh_part(a);self.assertEqual(p['normals'][0],p['normals'][3]);self.assertEqual(p['normals'][1],p['normals'][5])
    def test_seam_group_mismatch(self):
        a={'kind':'mesh','positions':[[0,0,0],[1,0,0],[0,1,0]],'faces':[[0,1,2]],'uv':[[0,0],[1,0],[0,1]],'smooth_seam_groups':[[0,1]]}
        with self.assertRaises(ValueError):mesh_part(a)
    def test_bad_tangents_rejected(self):
        ir,_=make_fixture(8);ir['parts'][0]['tangents']=[[0,0,0,1]]*len(ir['parts'][0]['positions'])
        with tempfile.TemporaryDirectory() as d,self.assertRaises(ValueError):compile_ir(ir,Path(d))
    @unittest.skipUnless(DEPS,'optional v3.2 CPU dependencies missing')
    def test_exact_animated_native_glb(self):
        ir={'version':1,'axes':'Y_UP_Z_FORWARD_METERS','materials':[{'id':'mat'}],'joints':[{'id':'root','translation':[0,0,0]},{'id':'head','parent':'root','translation':[0,1,0]}],'parts':[{'id':'body','kind':'mesh','material':'mat','positions':[[0,1,0],[1,1,0],[0,2,0]],'faces':[[0,1,2]],'uv':[[0,0],[1,0],[0,1]],'weights':[{'head':1}]*3,'tangents':[[1,0,0,1]]*3}],'animations':[clips()[0]]}
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.glb';p.write_bytes(compile_ir(ir,Path(d))[0]);a=read_exact(p);b,_,_=evaluate(a);self.assertTrue(np.allclose(b,a['vertices']));q,_,_=evaluate(a,'head_turn',.5);self.assertTrue(np.allclose(q[0],[0,1,0]));self.assertGreater(np.linalg.norm(q[1]-b[1]),.5);self.assertEqual(a['tangent'].shape,(3,4))
