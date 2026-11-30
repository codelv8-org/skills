"""Unit/negative tests for the synthetic-only replay gate (no fixture regeneration)."""
import copy, json, unittest
from pathlib import Path
from unittest.mock import patch
from hair_ready import sha
import groom_repro as g


def example():
    return {'schema_version':'0.3.0','scope':'diagnostic','guides':[{'id':f'guide-{i}','points_m':[[0.1,0.2,0.3],[0.01,0.05,0.02]],'root_binding':{'triangle':i,'barycentric':[1/3]*3},'card_profile':{'width_axis':[0.0,1.0,0.0],'widths_m':[0.001,0.002]}} for i in range(224)]}


def evidence():
    names=['rest']+[f'{n}@{t:.2f}' for n in ('head_turn','arm_flex','leg_step','torso_turn') for t in (.25,.5,.75)]
    q={'glb_sha256':'b'*64,'body_sha256':g.BODY,'scalp_sha256':g.SCALP,'scalp_revision':3,'status':'REVIEW_REQUIRED','selected_lod':'LOD0','alpha_mode':'MASK','alpha_cutoff':.35,'hair_triangles':55552,'body_prefix_exact':True,'qa':{'status':'FAIL_SAMPLED','penetration_threshold_m':.001,'pose_count':13,'total_samples':2556736,'penetrating_samples':13,'max_penetration_m':.0026,'max_root_error_m':1e-7,'poses':[{'pose':n,'samples':196672,'penetrating_samples':1,'max_penetration_m':.0026,'max_root_error_m':1e-7} for n in names]}}
    r={'glb_sha256':'b'*64,'hairir_sha256':'c'*64,'samples':196672,'penetrating_samples':1,'max_penetration_m':.0026,'depth_by_guide_m':{'wrap-004':.0026}}
    return q,r


class ReplayTests(unittest.TestCase):
    def setUp(self):self.ir=example();self.digest=g.fingerprint(self.ir)
    def test_interior_drift(self):
        j=copy.deepcopy(self.ir);j['guides'][0]['points_m'][1][0]+=1e-16;self.assertEqual(g.fingerprint(j),self.digest)
    def test_width_drift(self):
        j=copy.deepcopy(self.ir);j['guides'][0]['card_profile']['widths_m'][0]+=1e-18;self.assertEqual(g.fingerprint(j),self.digest)
    def test_root_exact(self):
        j=copy.deepcopy(self.ir);j['guides'][0]['points_m'][0][0]+=1e-16;self.assertNotEqual(g.fingerprint(j),self.digest)
    def test_semantic_change(self):
        j=copy.deepcopy(self.ir);j['guides'][0]['root_binding']['triangle']=100;self.assertNotEqual(g.fingerprint(j),self.digest)
    def test_meaningful_geometry_change(self):
        j=copy.deepcopy(self.ir);j['guides'][0]['points_m'][1][0]+=.000001;self.assertNotEqual(g.fingerprint(j),self.digest)
    def test_nonfinite(self):
        self.ir['guides'][0]['points_m'][1][0]=float('nan')
        with self.assertRaises(ValueError):g.fingerprint(self.ir)
    def test_bool(self):
        self.ir['guides'][0]['card_profile']['widths_m'][0]=True
        with self.assertRaises(ValueError):g.fingerprint(self.ir)
    def test_nonfixture(self):
        self.ir['scope']='production'
        with self.assertRaises(ValueError):g.fingerprint(self.ir)
    def test_exact_and_variant_classification(self):
        raw=json.dumps(self.ir).encode();recipe=b'old recipe'
        with patch.multiple(g,FINGERPRINT=self.digest,ORIGINAL=sha(raw),RECIPE=sha(recipe)):
            self.assertEqual(g.validate_fixture(raw,self.ir,g.BODY,g.SCALP,g.SETTINGS,recipe),'EXACT_SOURCE')
            self.assertEqual(g.validate_fixture(raw+b' ',self.ir,g.BODY,g.SCALP,g.SETTINGS,recipe),'NUMERIC_REPLAY_VARIANT')
    def test_changed_body(self):
        with self.assertRaisesRegex(ValueError,'body/scalp'):g.validate_fixture(b'',self.ir,'x',g.SCALP,g.SETTINGS,b'')
    def test_changed_settings(self):
        with self.assertRaisesRegex(ValueError,'settings'):g.validate_fixture(b'',self.ir,g.BODY,g.SCALP,{},b'')
    def test_changed_recipe(self):
        with self.assertRaisesRegex(ValueError,'recipe'):g.validate_fixture(b'',self.ir,g.BODY,g.SCALP,g.SETTINGS,b'changed')
    def check(self,q,r):return g.check_evidence(q,r,'b'*64,'c'*64,g.BODY,g.SCALP)
    def test_valid_evidence(self):self.assertEqual(self.check(*evidence()),.0026)
    def test_stale_glb(self):
        q,r=evidence();r['glb_sha256']='d'*64
        with self.assertRaises(ValueError):self.check(q,r)
    def test_stale_guide(self):
        q,r=evidence();r['hairir_sha256']='d'*64
        with self.assertRaises(ValueError):self.check(q,r)
    def test_wrong_guide(self):
        q,r=evidence();r['depth_by_guide_m']={'wrap-005':.0026}
        with self.assertRaises(ValueError):self.check(q,r)
    def test_missing_pose(self):
        q,r=evidence();q['qa']['poses'].pop()
        with self.assertRaises(ValueError):self.check(q,r)
    def test_threshold(self):
        q,r=evidence();q['qa']['penetration_threshold_m']=.002
        with self.assertRaises(ValueError):self.check(q,r)
    def test_false_rest(self):
        q,r=evidence();r['max_penetration_m']=.003
        with self.assertRaises(ValueError):self.check(q,r)
    def test_unexpected_collision(self):
        q,r=evidence();q['qa']['poses'][1]['penetrating_samples']=2
        with self.assertRaises(ValueError):self.check(q,r)
    def test_duplicate_pose(self):
        q,r=evidence();q['qa']['poses'][1]['pose']='rest'
        with self.assertRaises(ValueError):self.check(q,r)

if __name__=='__main__':unittest.main()
