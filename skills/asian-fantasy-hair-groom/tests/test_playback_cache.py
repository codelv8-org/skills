import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import playback_cache as pc


class PlaybackCacheTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.p = Path(self.tmp.name); self.source = self.p/'source.npz'; self.target = self.p/'indexed.zip'
        dense = np.random.default_rng(12).normal(size=(12,4,3,3)).astype('<f4'); dense[0,0,0,0] = -0.0
        self.a = dict(dense_m=dense, guides_m=dense[:,:2].copy(), head_matrices=np.zeros((12,3,4),'<f8'), radius_m=np.ones((4,3),'<f4'), fps=np.array(24,'<i4'))
        np.savez_compressed(self.source, **self.a); self.sha = pc.digest(self.source)
    def encode(self): pc.write_index(self.source, self.target, self.sha)
    def test_exact_all_frames_signed_zero(self):
        self.encode(); a, rows = pc.audit(self.source,self.target,self.sha)
        self.assertEqual(len(rows),12); self.assertTrue(np.signbit(a['dense_m'][0,0,0,0]))
        with pc.IndexedCache(self.target,self.sha) as c:
            self.assertTrue(np.signbit(c.frame(0)['dense_m'][0,0,0])); self.assertEqual(int(c.static()['fps']),24)
    def test_wrong_source_hash(self):
        with self.assertRaisesRegex(ValueError,'SHA-256'): pc.write_index(self.source,self.target,'0'*64)
        self.assertFalse(self.target.exists())
    def test_wrong_manifest_source_hash(self):
        self.encode()
        with self.assertRaisesRegex(ValueError,'manifest'): pc.IndexedCache(self.target,'0'*64)
    def test_overwrite_blocked(self):
        self.encode(); first = pc.digest(self.target)
        with self.assertRaises(FileExistsError): self.encode()
        self.assertEqual(first,pc.digest(self.target))
    def test_out_of_range(self):
        self.encode()
        with pc.IndexedCache(self.target,self.sha) as c:
            for i in [-1,12,True,1.2]:
                with self.assertRaisesRegex(ValueError,'out of range'): c.frame(i)
    def test_bad_shape_and_oversize(self):
        shapes = {k:v.shape for k,v in self.a.items()}; shapes['guides_m']=(12,5,3,3)
        with self.assertRaises(ValueError): pc.shape_contract(shapes)
        shapes = {k:v.shape for k,v in self.a.items()}; shapes['dense_m']=(12,2**80,3,3); shapes['radius_m']=(2**80,3)
        with self.assertRaisesRegex(ValueError,'large'): pc.shape_contract(shapes)
    def test_corrupt_entry_hash(self):
        self.encode(); bad=self.p/'bad.zip'
        with zipfile.ZipFile(self.target) as z, zipfile.ZipFile(bad,'w') as out:
            for info in z.infolist():
                raw=z.read(info.filename)
                if info.filename=='frames/0000/dense_m.bin': raw=bytes([raw[0]^1])+raw[1:]
                out.writestr(info,raw)
        with pc.IndexedCache(bad,self.sha) as c:
            with self.assertRaisesRegex(ValueError,'SHA-256'): c.frame(0)
    def test_unexpected_npz_key(self):
        np.savez_compressed(self.source,**self.a,unexpected=np.zeros(1))
        with self.assertRaisesRegex(ValueError,'unexpected'): pc.load_source(self.source,pc.digest(self.source))
    def test_nonfinite_rejected(self):
        self.a['dense_m'][0,0,0,0]=np.nan; np.savez_compressed(self.source,**self.a)
        with self.assertRaisesRegex(ValueError,'nonfinite'): pc.load_source(self.source,pc.digest(self.source))
    def test_deterministic_output(self):
        self.encode(); second=self.p/'second.zip'; pc.write_index(self.source,second,self.sha)
        self.assertEqual(pc.digest(self.target),pc.digest(second))
