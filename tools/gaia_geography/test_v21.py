import unittest
from dataclasses import replace
from basin import BasinState
from demo_v20 import setup
from demo_v21 import run
from history import BasinEvent, BasinHistory

class TestV21(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c,cls.p,cls.r,cls.k=setup(); cls.result=run()['epochs']
    def test_initial_and_inclusive(self):
        self.assertEqual(self.result[0]['state']['deposit_kg'],0)
        self.assertGreater(self.result[1]['state']['deposit_kg'],0)
        self.assertEqual(len(self.result[1]['events']),1)
    def test_replenishment(self):
        self.assertAlmostEqual(self.result[2]['state']['deposit_kg']-self.result[1]['state']['deposit_kg'],50000)
    def test_after_manifestation(self):
        self.assertEqual(self.result[2]['state'],self.result[3]['state'])
        self.assertEqual(self.result[4]['state']['deposit_kg'],self.result[3]['state']['deposit_kg'])
        self.assertEqual(self.result[4]['events'][-1]['converted_kg'],0)
    def test_long_interval(self): self.assertEqual(self.result[4]['state'],self.result[5]['state'])
    def test_balances(self):
        for v in self.result:
            self.assertAlmostEqual(v['mass_balance_kg'],0)
            self.assertAlmostEqual(v['state']['gas_kg']+v['state']['deposit_kg'],100000+v['incoming_gas_kg'])
    def test_repeatable(self): self.assertEqual(run()['epochs'],self.result)
    def test_validation(self):
        with self.assertRaises(ValueError): BasinEvent('a',1,energy_j=-1)
        a=BasinEvent('a',2); b=BasinEvent('b',1)
        with self.assertRaises(ValueError): BasinHistory(0,BasinState(1),(a,b))
        with self.assertRaises(ValueError): BasinHistory(0,BasinState(1),(a,a))
        with self.assertRaises(ValueError): BasinHistory(3,BasinState(1),(a,))
    def test_read_only(self):
        h=BasinHistory(0,BasinState(1e5),(BasinEvent('a',1,requested_kg=10,energy_j=20000),))
        h.replay(self.c,self.p,0,0,1,self.r,self.k)
        self.assertEqual(h.initial.deposit_kg,0)
        self.assertEqual(h.replay(self.c,self.p,0,0,0,self.r,self.k)['state']['deposit_kg'],0)
        with self.assertRaises(ValueError): h.replay(self.c,self.p,0,0,-1,self.r,self.k)
    def test_unresolved_rejected(self):
        h=BasinHistory(0,BasinState(1e5),(BasinEvent('a',1,incoming_gas_kg=1e20),))
        with self.assertRaises(ValueError): h.replay(self.c,self.p,0,0,1,self.r,self.k)
