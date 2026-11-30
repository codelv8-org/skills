"""Maintenance regression: bounded weight edits and adaptive card layout."""
import unittest
import numpy as np
from repair_elbow_weights import repair_rows
from textured_assembly import card_sample_count

class Maintenance(unittest.TestCase):
    def setUp(self):
        self.v=[[.32,1.24,0],[-.32,1.24,0],[0,1.833,0],[0,1.225,0]]
        self.rows=[{'upperarm_L':.5,'forearm_L':.3,'spine':.2},{'upperarm_R':.5,'forearm_R':.3,'spine':.2},{'head':1.},{'spine':1.}]
    def test_local_weight_edit(self):
        q=repair_rows(self.v,self.rows);self.assertNotEqual(q[0],self.rows[0]);self.assertEqual(q[2:],self.rows[2:]);self.assertEqual(q[0]['spine'],.2);self.assertAlmostEqual(sum(q[0].values()),1)
    def test_no_new_influences(self):
        for a,b in zip(self.rows,repair_rows(self.v,self.rows)):self.assertEqual(set(a),set(b))
    def test_symmetric(self):
        q=repair_rows(self.v,self.rows);self.assertAlmostEqual(q[0]['upperarm_L'],q[1]['upperarm_R']);self.assertAlmostEqual(q[0]['forearm_L'],q[1]['forearm_R'])
    def test_repair_limit(self):
        with self.assertRaises(ValueError):repair_rows(self.v,self.rows,1.1)
    def test_zero_edit(self):
        q=repair_rows(self.v,self.rows,0.);self.assertEqual(q,self.rows)
    def test_uniform_count(self):self.assertEqual(card_sample_count({'triangle_count':22},{'samples':12,'cross_segments':1},'uniform'),12)
    def test_adaptive_count(self):self.assertEqual(card_sample_count({'triangle_count':6,'longitudinal_knots':[0,.1,.3,1]},{'samples':12,'cross_segments':1},'adaptive'),4)
    def test_adaptive_invalid_knots(self):
        for k in ([0,.5,.5,1],[0,.7,.3,1],[0,.5,.9],[0,float('nan'),1],[-.1,.5,1]):
            with self.assertRaises(ValueError):card_sample_count({'triangle_count':2*(len(k)-1),'longitudinal_knots':k},{'samples':12,'cross_segments':1},'adaptive')
    def test_adaptive_wrong_triangle_count(self):
        with self.assertRaises(ValueError):card_sample_count({'triangle_count':22,'longitudinal_knots':[0,.3,1]},{'samples':12,'cross_segments':1},'adaptive')
    def test_uniform_with_knots_rejected(self):
        with self.assertRaises(ValueError):card_sample_count({'triangle_count':4,'longitudinal_knots':[0,.3,1]},{'samples':3,'cross_segments':1},'uniform')
