"""Small deterministic unit tests. Full companion and pose benchmark is separate."""
import copy,json,tempfile,unittest
from pathlib import Path
from native_mesh import compile_ir
from hair_ready import dump,sha
try:
    import numpy as np
    import vtk
    from body_rig import read_exact,clips
    from assemble_character import (git_blob,pinned_companion,read_hair_contract,binding_record,binding_check,card_layout,append_glb,decode_appended,pose_collision,file_hashes,deform,ROOT_TOL)
    from assembly_fixture import smooth,choose_roots
    DEPS=True
except ImportError:DEPS=False

@unittest.skipUnless(DEPS,'optional v3.3 CPU dependencies missing')
class AssemblyTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.h={'character_id':'unit','scalp_revision':2,'head_joint':'head','scalp':{'sha256':'a'*64,'triangle_count':1,'source':'scalp.json','format':'triangulated_head_local_json'},'head_local_to_body_row_major':np.eye(4).tolist(),'source_vertex_indices':[0,1,2]};self.g={'id':'unit','region':'crown','points_m':[[1/3,1/3,0],[1/3,1/3,-.1]],'root_binding':{'kind':'scalp_barycentric','triangle':0,'barycentric':[1/3]*3},'card_profile':{'cross_segments':2,'bow':0}};self.ir={'schema_version':'0.3.0','scalp':self.h['scalp'],'guides':[self.g]};self.path=self.root/'test.json';self.bind=self.root/'test.binding.json';self.scalp={'triangles':[[0,2,1]]}
    def tearDown(self):self.tmp.cleanup()
    def store(self):self.path.write_bytes(dump(self.ir));return self.path
    def stamp(self):self.store();self.bind.write_bytes(dump(binding_record(self.h,self.path)))
    def mesh(self):
        v=[]
        for p in self.g['points_m']:
            v.extend([[p[0]-.003,p[1],p[2]],p,[p[0]+.003,p[1],p[2]]])
        return {'vertices':v,'triangles':[[0,1,4],[0,4,3],[1,2,5],[1,5,4]],'uv':[[0,0],[.5,0],[1,0],[0,1],[.5,1],[1,1]],'groups':[{'id':'unit','region':'crown','triangle_start':0,'triangle_count':4}]}
    def body(self):
        ir={'version':1,'axes':'Y_UP_Z_FORWARD_METERS','materials':[{'id':'body'}],'joints':[{'id':'root','translation':[0,0,0]},{'id':'head','parent':'root','translation':[0,0,0]}],'parts':[{'id':'body','kind':'mesh','material':'body','positions':[[0,0,0],[1,0,0],[0,1,0],[0,0,1]],'faces':[[0,2,1],[0,1,3],[0,3,2],[1,2,3]],'uv':[[0,0],[1,0],[0,1],[1,1]],'weights':[{'head':1}]*4}],'animations':[clips()[0]]};p=self.root/'body.glb';p.write_bytes(compile_ir(ir,self.root)[0]);return read_exact(p)
    def test_git_blob(self):self.assertEqual(git_blob(b''),'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391')
    def test_unpinned_companion(self):
        (self.root/'scripts').mkdir();(self.root/'scripts/hair_ir.py').write_text('modified')
        with self.assertRaises(ValueError):pinned_companion(self.root)
    def test_valid_contract(self):self.assertEqual(read_hair_contract(self.store(),self.h),self.ir)
    def test_stale_scalp(self):
        self.ir['scalp']=dict(self.h['scalp'],sha256='b'*64)
        with self.assertRaises(ValueError):read_hair_contract(self.store(),self.h)
    def test_stale_schema(self):
        self.ir['schema_version']='0.4.0'
        with self.assertRaises(ValueError):read_hair_contract(self.store(),self.h)
    def test_odd_cross(self):
        self.g['card_profile']['cross_segments']=3
        with self.assertRaises(ValueError):read_hair_contract(self.store(),self.h)
    def test_bow_blocked(self):
        self.g['card_profile']['bow']=.15
        with self.assertRaises(ValueError):read_hair_contract(self.store(),self.h)
    def test_unverified_root_blocked(self):
        self.g['root_binding']['kind']='unverified'
        with self.assertRaises(ValueError):read_hair_contract(self.store(),self.h)
    def test_out_of_bound_points(self):
        self.g['points_m'][1][2]=-3
        with self.assertRaises(ValueError):read_hair_contract(self.store(),self.h)
    def test_guide_budget(self):
        self.ir['guides']=[self.g]*257
        with self.assertRaises(ValueError):read_hair_contract(self.store(),self.h)
    def test_binding_valid(self):self.stamp();binding_check(self.h,self.path,self.bind)
    def test_binding_revision(self):
        self.stamp();self.h['scalp_revision']+=1
        with self.assertRaises(ValueError):binding_check(self.h,self.path,self.bind)
    def test_binding_character(self):
        self.stamp();self.h['character_id']='other'
        with self.assertRaises(ValueError):binding_check(self.h,self.path,self.bind)
    def test_binding_hair_hash(self):
        self.stamp();self.path.write_bytes(self.path.read_bytes()+b' ')
        with self.assertRaises(ValueError):binding_check(self.h,self.path,self.bind)
    def test_binding_missing(self):
        self.store()
        with self.assertRaises(ValueError):binding_check(self.h,self.path,self.bind)
    def test_card_layout(self):
        v,t,uv,r,e=card_layout(self.ir,self.mesh());self.assertEqual((r['unit'],e['unit']),(1,4));self.assertEqual(len(t),4)
    def test_wrong_group(self):
        m=self.mesh();m['groups'][0]['id']='other'
        with self.assertRaises(ValueError):card_layout(self.ir,m)
    def test_wrong_center(self):
        m=self.mesh();m['vertices'][1]=[0,0,0]
        with self.assertRaises(ValueError):card_layout(self.ir,m)
    def test_wrong_index(self):
        m=self.mesh();m['triangles'][0][0]=6
        with self.assertRaises(ValueError):card_layout(self.ir,m)
    def test_exact_append_deterministic(self):
        b=self.body();raw,v,t=append_glb(b,self.h,self.mesh(),self.ir);self.assertEqual(raw,append_glb(b,self.h,self.mesh(),self.ir)[0]);x,f=decode_appended(raw,b,v,t);self.assertTrue(np.allclose(x,v,atol=ROOT_TOL));self.assertTrue(np.array_equal(f,t))
    def test_body_prefix_tamper(self):
        b=self.body();raw,v,t=append_glb(b,self.h,self.mesh(),self.ir);r=bytearray(raw);n=int.from_bytes(r[12:16],'little');r[28+n]^=1
        with self.assertRaises(ValueError):decode_appended(bytes(r),b,v,t)
    def test_outward_collision_pass(self):
        b=self.body();m=self.mesh();raw,v,t=append_glb(b,self.h,m,self.ir);x,f=decode_appended(raw,b,v,t);r=pose_collision(b,self.h,self.scalp,self.ir,m,x,f);self.assertEqual(r['status'],'PASS_SAMPLED');self.assertLess(r['max_root_error_m'],ROOT_TOL)
    def test_inward_collision_fails(self):
        self.g['points_m'][1][2]=.1;b=self.body();m=self.mesh();raw,v,t=append_glb(b,self.h,m,self.ir);x,f=decode_appended(raw,b,v,t);r=pose_collision(b,self.h,self.scalp,self.ir,m,x,f);self.assertEqual(r['status'],'FAIL_SAMPLED');self.assertGreater(r['penetrating_samples'],0)
    def test_file_hash_change(self):
        p=self.root/'one';p.write_bytes(b'a');a=file_hashes(self.root);p.write_bytes(b'b');self.assertNotEqual(file_hashes(self.root),a)
    def test_symlink_rejected(self):
        p=self.root/'one';p.write_bytes(b'a');(self.root/'symlink').symlink_to(p)
        with self.assertRaises(ValueError):file_hashes(self.root)
    def test_smooth_endpoints(self):
        q=smooth([[0,0,0],[0,0,1],[1,0,1]],7);self.assertTrue(np.array_equal(q[0],[0,0,0]));self.assertTrue(np.array_equal(q[-1],[1,0,1]))
    def test_farthest_sampling_unique(self):
        v=np.array([[0.,0,0],[1,0,0],[0,1,0],[0,0,1]]);t=np.array([[0,2,1],[0,1,3],[0,3,2],[1,2,3]]);self.assertEqual(len(set(choose_roots(v,t,4))),4)
