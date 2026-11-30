import copy, json, tempfile, unittest
from pathlib import Path
from body_fixture import make_fixture, binding_probe
from hair_ready import build, dump, sha, export, verify, FRAME, overlap
from native_mesh import compile_ir
from verify_export import compare

class HandoffTests(unittest.TestCase):
    def setUp(self): self.ir,self.sel=make_fixture(12);self.digest=sha(dump(self.ir))
    def build(self): return build(self.ir,self.sel,self.digest)
    def rehash(self): self.digest=sha(dump(self.ir));self.sel['source_sha256']=self.digest
    def test_deterministic(self): self.assertEqual(self.build(),self.build())
    def test_frame_and_exact_surface(self):
        raw,h=self.build();s=json.loads(raw);self.assertEqual(s['coordinate_system'],FRAME);self.assertEqual(h['scalp']['sha256'],sha(raw));self.assertEqual(h['scalp']['triangle_count'],len(s['triangles']));self.assertEqual(h['qa']['attachment_uv_overlap_pairs'],0)
        for i,p in enumerate(s['vertices_m']):
            source=self.ir['parts'][0]['positions'][h['source_vertex_indices'][i]];self.assertAlmostEqual(p[0],source[0]);self.assertAlmostEqual(p[1],-source[2]);self.assertAlmostEqual(p[2]+1.62,source[1])
    def test_hash_mismatch(self): self.sel['source_sha256']='0'*64;self.assertRaises(ValueError,self.build)
    def test_axes(self): self.ir['axes']='Z_UP';self.rehash();self.assertRaises(ValueError,self.build)
    def test_hair_rejected(self): self.sel['part_roles']['head']='hair';self.assertRaises(ValueError,self.build)
    def test_unreviewed(self): self.sel['reviewed']=False;self.assertRaises(ValueError,self.build)
    def test_duplicate_face(self): self.sel['scalp_faces']+=[0];self.assertRaises(ValueError,self.build)
    def test_face_out_of_range(self): self.sel['scalp_faces'][0]=999999;self.assertRaises(ValueError,self.build)
    def test_nonrigid_weight(self): self.ir['parts'][0]['weights'][0]={'root':.1,'head':.9};self.rehash();self.assertRaises(ValueError,self.build)
    def test_missing_head_joint(self): self.sel['head_joint']='missing';self.assertRaises(ValueError,self.build)
    def test_uv_missing(self): self.sel['attachment_uv_by_source_vertex'].pop('0');self.assertRaises(ValueError,self.build)
    def test_uv_degenerate(self): self.sel['attachment_uv_by_source_vertex']['1']=self.sel['attachment_uv_by_source_vertex']['0'];self.assertRaises(ValueError,self.build)
    def test_uv_overlap_predicate(self): self.assertTrue(overlap([(0,0),(1,0),(0,1)],[(.1,.1),(.9,.1),(.1,.9)]));self.assertFalse(overlap([(0,0),(1,0),(0,1)],[(1,0),(1,1),(0,1)]))
    def test_flipped_face(self): self.ir['parts'][0]['faces'][0].reverse();self.rehash();self.assertRaises(ValueError,self.build)
    def test_export_and_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);source=root/'body.json';source.write_bytes(dump(self.ir));sel=root/'selection.json';sel.write_bytes(dump(self.sel));out=root/'scalp';export(source,sel,out);verify(source,sel,out);before=source.read_bytes();self.assertRaises(FileExistsError,export,source,sel,out);self.assertEqual(source.read_bytes(),before);p=out/'scalp.json';p.write_bytes(p.read_bytes()+b' ');self.assertRaises(ValueError,verify,source,sel,out)
    def test_probe_binds(self):
        raw,h=self.build();scalp=json.loads(raw);probe=binding_probe(scalp,h);self.assertTrue(probe['guides']);self.assertEqual(probe['scalp'],h['scalp'])
        for g in probe['guides']:
            f=scalp['triangles'][g['root_binding']['triangle']];p=[sum(scalp['vertices_m'][v][j]/3 for v in f) for j in range(3)];self.assertTrue(all(abs(a-b)<1e-10 for a,b in zip(p,g['points_m'][0])))
    def test_left_axis_required(self): self.sel.pop('anatomical_left_axis');self.assertRaises(ValueError,self.build)
    def test_outfit_requires_explicit_mode(self): self.sel['part_roles']['torso']='garment';self.assertRaises(ValueError,self.build);self.sel['mode']='body-with-outfit';self.build()
    def test_rotated_bind_blocked(self): self.ir['joints'][1]['rotation']=[0,0,0,1];self.rehash();self.assertRaises(ValueError,self.build)
    def test_glb_exact_surface(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);source=root/'body.json';source.write_bytes(dump(self.ir));sel=root/'selection.json';sel.write_bytes(dump(self.sel));out=root/'scalp';export(source,sel,out);p=root/'body.glb';p.write_bytes(compile_ir(self.ir,root)[0]);r=compare(source,sel,out,p);self.assertEqual(r['status'],'PASS');self.assertLess(r['max_surface_error_m'],1e-6)
            changed=copy.deepcopy(self.ir);changed['parts'][0]['positions'][0][1]+=.001;p.write_bytes(compile_ir(changed,root)[0]);self.assertRaises(ValueError,compare,source,sel,out,p)
if __name__=='__main__':unittest.main()
