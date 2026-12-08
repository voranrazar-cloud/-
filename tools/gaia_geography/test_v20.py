import unittest, math
from dataclasses import replace
from basin import Column,BasinState,PressureCoupling,step
from demo_v20 import setup,run
from world import LocalAnomaly

class TestV20(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.c,cls.p,cls.r,cls.k=setup(); cls.demo=run()
    def calc(self,s,request=50000,energy=1e8,**kwargs): return step(self.c,self.p,0,0,0,s,self.r,request,energy,self.k,**kwargs)
    def test_reference_mass_round_trip(self):
        c=self.c; r=c.reference(); s=c.state(r['mass_kg']); self.assertAlmostEqual(s['rim_pressure_pa'],c.outside_pressure_pa,places=5); self.assertAlmostEqual(s['bottom_pressure_pa'],r['pressure_pa'],places=4); self.assertEqual(s['boundary'],'matches_outside_reference')
    def test_mass_pressure_and_area(self):
        c=self.c; a=c.state(1e5); b=c.state(2e5); self.assertGreater(b['bottom_pressure_pa'],a['bottom_pressure_pa']); self.assertAlmostEqual(a['bottom_pressure_pa']-a['rim_pressure_pa'],c.g*1e5/c.area_m2); self.assertAlmostEqual(replace(c,area_m2=2).state(2e5)['bottom_pressure_pa'],a['bottom_pressure_pa'])
    def test_boundary_and_empty(self):
        c=self.c; self.assertEqual(c.state(0)['status'],'empty'); self.assertEqual(c.state(1e5)['boundary'],'outside_inflow_possible'); self.assertEqual(c.state(c.reference()['mass_kg']*1.1)['boundary'],'outflow_or_confinement_required')
    def test_scope_and_invalid(self):
        self.assertIsNone(self.c.state(1e20)['bottom_pressure_pa']); self.assertIsNone(replace(self.c,temperature_k=100).state(1e5)['bottom_pressure_pa']);
        with self.assertRaises(ValueError): self.c.state(-1)
    def test_pressure_relief_bounded(self):
        k=self.k; self.assertEqual(k.threshold({}),1e7); self.assertAlmostEqual(k.threshold({'crystallization':.5}),5.5e6); self.assertEqual(k.threshold({'crystallization':4}),2e6); self.assertGreaterEqual(k.threshold({'crystallization':1e9}),1e6)
    def test_strong_vs_fixed(self):
        a=self.demo['limited_stock_fixed_threshold']; b=self.demo['limited_stock_planar_threshold']; self.assertEqual(a['conversion']['converted_kg'],0); self.assertGreater(b['conversion']['converted_kg'],0); self.assertLess(b['after']['bottom_pressure_pa'],b['before']['bottom_pressure_pa']); self.assertGreaterEqual(b['after']['bottom_pressure_pa']+1e-5,b['effective_pressure_threshold_pa'])
    def test_absent_planar_no_conversion(self):
        d=step(self.c,replace(self.p,planar=None),0,0,0,BasinState(1e6),self.r,1000,2e6,self.k); self.assertEqual(d['conversion']['converted_kg'],0)
    def test_mass_and_energy_conservation(self):
        s=BasinState(1e5,100); d=self.calc(s,10000,2000); self.assertAlmostEqual(d['conversion']['converted_kg'],1); self.assertAlmostEqual(d['state']['gas_kg'],99999); self.assertEqual(d['state']['deposit_kg'],101); self.assertAlmostEqual(d['mass_balance_with_input_kg'],0); self.assertEqual(d['conversion']['energy_budget_used_j'],2000)
    def test_explicit_replenishment(self):
        a=self.demo['limited_stock_planar_threshold']; b=self.demo['explicit_replenishment']; self.assertEqual(b['incoming_gas_kg'],50000); self.assertAlmostEqual(b['state']['gas_kg']+b['state']['deposit_kg'],a['state']['gas_kg']+a['state']['deposit_kg']+50000); self.assertAlmostEqual(b['mass_balance_with_input_kg'],0)
    def test_empty_no_creation(self): self.assertEqual(self.calc(BasinState(0))['conversion']['converted_kg'],0)
    def test_not_compatible_geometry(self):
        for p in (replace(self.p,confirmed_dry=False),replace(self.p,baseline_g=5),replace(self.p,anomalies=(LocalAnomaly('g',(0,0,-10),(2,2,2),(0,0,1)),))):
            with self.assertRaises(ValueError): step(self.c,p,0,0,0,BasinState(1e5),self.r,1,2000,self.k)
    def test_repeatable(self): self.assertEqual(run(),self.demo)
