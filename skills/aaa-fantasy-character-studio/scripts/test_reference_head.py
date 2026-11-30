"""Fail-closed tests for the optional CC0 head-template route."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import reference_head as r
from face_roi import metrics


def cube(offset=(0,0,0)):
    v=np.array([[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],[-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]],float)+offset
    f=[[3,2,1,0],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]]
    return v,f


class ReferenceHeadTests(unittest.TestCase):
    def test_closed_cube(self):
        _,f=cube();self.assertEqual(r.boundary(f),[])
    def test_nonmanifold_rejected(self):
        _,f=cube()
        with self.assertRaisesRegex(ValueError,'nonmanifold'):r.boundary(f+[f[0]])
    def test_winding_rejected(self):
        _,f=cube();f[0]=f[0][::-1]
        with self.assertRaisesRegex(ValueError,'winding'):r.boundary(f)
    def test_crop_neck_cap(self):
        v,f=cube();p,q,m=r.crop_head(v,f,0.0);self.assertEqual(len(m['neck_cap']),4);self.assertEqual(r.boundary(q),[]);self.assertEqual(np.min(p[:,1]),0.)
    def test_crop_provenance(self):
        v,f=cube();p,q,m=r.crop_head(v,f,0.0);self.assertEqual(len(m['vertices']),len(p));self.assertEqual(len(m['source_body_faces']),len(q));self.assertIsNone(m['source_body_faces'][-1]);
        for i,src in enumerate(m['vertices']):
            if 'vertex' in src:np.testing.assert_array_equal(p[i],v[src['vertex']])
            else:
                a,b=src['edge'];np.testing.assert_allclose(p[i],(1-src['t'])*v[a]+src['t']*v[b])
    def test_multiple_boundaries_rejected(self):
        v,f=cube();w,g=cube((3,0,0));g=[[i+len(v) for i in x] for x in g]
        with self.assertRaisesRegex(ValueError,'multiple boundary'):r.crop_head(np.concatenate([v,w]),f+g,0.)
    def test_cut_through_vertex_rejected(self):
        v,f=cube()
        with self.assertRaisesRegex(ValueError,'coincides'):r.crop_head(v,f,1.)
    def test_subdivision_quad_count(self):
        v,f=cube();p,q=r.subdivide(v,f);self.assertEqual(len(p),26);self.assertEqual(len(q),24);self.assertTrue(all(len(x)==4 for x in q));self.assertEqual(r.boundary(q),[])
    def test_subdivision_roundtrip_topology(self):
        v,f=cube();p,q=r.subdivide(v,f);t=r.triangles(p,q);self.assertEqual(metrics(p,t)['status'],'PASS');self.assertEqual(len(t),48)
    def test_open_subdivision_rejected(self):
        v,f=cube()
        with self.assertRaisesRegex(ValueError,'closed manifold'):r.subdivide(v,f[:-1])
    def test_triangulation_nonquad_rejected(self):
        v,f=cube()
        with self.assertRaisesRegex(ValueError,'quad'):r.triangles(v,[f[0][:3]])
    def test_locked_regions(self):
        v=np.array([[0.,1.8,.08],[.04,1.7,-.08],[0.,1.56,.1],[.1,1.67,.08]],np.float32);p,w=r.warp(v.astype(float));self.assertTrue(np.all(w==0));np.testing.assert_array_equal(p,v)
    def test_bounded_deformation(self):
        v=np.array([[.04,1.63,.08],[.05,1.64,.08],[.04,1.64,.09]],np.float32);p,w=r.warp(v.astype(float));q=r.distortion(v,p,np.array([[0,1,2]]),w);self.assertTrue(q['pass']);self.assertGreater(q['max_move_mm'],0)
    def test_protected_change_rejected(self):
        v=np.array([[0.,1.8,.08],[.01,1.8,.08],[0.,1.81,.08]],np.float32);p=v.copy();p[0,2]+=.001;q=r.distortion(v,p,np.array([[0,1,2]]),np.zeros(3));self.assertFalse(q['pass']);self.assertFalse(q['protected_exact'])
    def test_excessive_move_rejected(self):
        v=np.array([[0.,1.63,.08],[.01,1.63,.08],[0.,1.64,.08]],np.float32);p=v+.02;q=r.distortion(v,p,np.array([[0,1,2]]),np.ones(3));self.assertFalse(q['pass'])
    def test_reference_hash_rejects_arbitrary_obj(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'base.obj';p.write_text('v 0 0 0\n')
            with self.assertRaisesRegex(ValueError,'unapproved reference'):r.read_reference(p,p)
    def test_license_hash_rejects_wrong_license(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'base.obj';p.write_text('placeholder');b=p.read_bytes();l=Path(d)/'license';l.write_text('Creative Commons CC0 1.0 Universal')
            with patch.multiple(r,SOURCE_SHA=hashlib.sha256(b).hexdigest(),BLOB=hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()):
                with self.assertRaisesRegex(ValueError,'license bytes changed'):r.read_reference(p,l)
    def test_baseline_manifest_identity(self):
        with tempfile.TemporaryDirectory() as d:
            g=Path(d)/'head.glb';g.write_bytes(b'prior');p=Path(d)/'report.json';r.dump(p,{'status':'DIAGNOSTIC_PASS','evidence_class':'SYNTHETIC_DESIGN','selected':'full','production_visual':'REVIEW_REQUIRED','trials':[{'name':'full','eligible':True,'glb_sha256':r.sha(g)}]});self.assertEqual(r.check_baseline(g,p),'full');g.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'hash mismatch'):r.check_baseline(g,p)
    def test_baseline_wrong_scope(self):
        with tempfile.TemporaryDirectory() as d:
            g=Path(d)/'head.glb';g.write_bytes(b'prior');p=Path(d)/'report.json';r.dump(p,{'status':'PASS'});
            with self.assertRaisesRegex(ValueError,'scope'):r.check_baseline(g,p)
    def test_nearest_triangle_metric(self):
        v=np.array([[0.,0.,0.],[1.,0.,0.],[0.,1.,0.]]);loc=r.locator(v,np.array([[0,1,2]]));points=np.array([[.1,.1,.001],[.2,.2,.003]]);np.testing.assert_allclose(r.distances(points,loc),[1.,3.],atol=1e-8)
    def test_area_sampling_repeatable(self):
        v=np.array([[0.,1.63,.08],[.01,1.63,.08],[0.,1.64,.08]]);t=np.array([[0,1,2]]);a=r.sample(v,t,50);b=r.sample(v,t,50);np.testing.assert_array_equal(a,b);self.assertEqual(a.shape,(50,3))

if __name__=='__main__':unittest.main()
