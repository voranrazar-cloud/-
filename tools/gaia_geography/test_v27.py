import unittest
from dataclasses import replace
from ecology import (Fact,Requirement,Demand,Budget,Profile,load_profiles,generated_facts,basin_facts,assess,community_budget,finite_reserve_rate,deposit_rate)
from world import World
from hydrometeor import Geometry, Stock, from_generation
from resources import Deposit

class EcologyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g=World().anomaly_generator(); cls.p=load_profiles()
        f=cls.g._cached(cls.g.scales[1],7583,1316); cls.x,cls.y,_=f.center
        cls.geom,_=from_generation(cls.g,cls.x,cls.y,0,rim_km=cls.g.source.sample(cls.x,cls.y)['scenario_surface_km'],area_m2=1,temperature_k=288.15)
        cls.b=(Budget('accessible_gas_rate','kg/s',.02,'test'),Budget('usable_energy_rate','J/s',600,'test'))
    def facts(self,stock,position='floor',geom=None): return basin_facts(self.g,self.x,self.y,0,geom or self.geom,stock,position)
    def test_profiles(self):
        self.assertEqual(len(self.p),9); self.assertTrue(all('water' not in d.resource for d in self.p['mineral_trial'].demands))
    def test_unknown_is_not_zero(self):
        r=Requirement('water',minimum=1); self.assertEqual(r.assess(Fact(None,'test')),'unknown'); self.assertEqual(r.assess(Fact(0,'test')),'not_met')
    def test_dry_profile(self):
        f=self.facts(Stock(100000,0)); a=assess(self.p['dense_atmosphere_trial'],f,self.b)
        self.assertEqual(a['suitability'],'met_in_scenario'); self.assertEqual(a['joint_capacity_upper_bound'],6); self.assertIsNone(a['population']); self.assertEqual(f['water_stock_kg'].value,0)
        self.assertEqual(assess(self.p['terrestrial_trial'],f)['suitability'],'not_met')
    def test_wet_interface_not_floor_pressure(self):
        s=Stock(100000,1000000); floor=self.facts(s); gas=self.facts(s,'gas_interface')
        self.assertGreater(floor['pressure_pa'].value,gas['pressure_pa'].value); self.assertIsNone(floor['gas_density_kg_m3'].value); self.assertIsNotNone(gas['gas_density_kg_m3'].value)
        self.assertEqual(assess(self.p['aquatic_trial'],floor)['suitability'],'unknown')
        self.assertEqual(assess(self.p['dense_atmosphere_trial'],floor)['suitability'],'not_met')
        z=self.geom.floor_km+1; self.assertEqual(gas['planar:life_support'],generated_facts(self.g,self.x,self.y,z,0)['planar:life_support'])
    def test_unknown_stock(self):
        f=self.facts(Stock(None,None)); self.assertIsNone(f['water_stock_kg'].value); self.assertIsNone(f['pressure_pa'].value); self.assertEqual(assess(self.p['dense_atmosphere_trial'],f,self.b)['suitability'],'unknown')
    def test_zero_and_reverse_gravity(self):
        for v in ((0.,0.,0.),(0.,0.,3.),(1.,0.,-3.)):
            f=self.facts(Stock(100000,0),geom=replace(self.geom,gravity_vector_g=v)); self.assertIsNone(f['pressure_pa'].value); self.assertIsNone(f['medium'].value)
    def test_planar_not_actual_energy(self):
        f=self.facts(Stock(100000,0)); self.assertIsNone(f['ether_density'].value); self.assertEqual(assess(self.p['ether_trial'],f)['suitability'],'unknown')
        self.assertIsNone(assess(self.p['dense_atmosphere_trial'],f)['joint_capacity_upper_bound'])
    def test_budget_zero_dominates_unknown(self):
        a=assess(self.p['dense_atmosphere_trial'],self.facts(Stock(None,None)),(Budget('usable_energy_rate','J/s',0,'test'),)); self.assertEqual(a['joint_capacity_upper_bound'],0); self.assertEqual(a['suitability'],'unknown')
    def test_budget_units_and_duplicates(self):
        f=self.facts(Stock(100000,0)); p=self.p['dense_atmosphere_trial']
        with self.assertRaises(ValueError): assess(p,f,(Budget('usable_energy_rate','kg',600,'test'),))
        with self.assertRaises(ValueError): assess(p,f,self.b+self.b)
    def test_shared_budget(self):
        b=self.b+(Budget('accessible_mineral_rate','kg/s',.002,'test'),)
        self.assertEqual(community_budget(self.p,{'dense_atmosphere_trial':6,'mineral_trial':3},b)['status'],'not_met')
        self.assertEqual(community_budget(self.p,{'dense_atmosphere_trial':4,'mineral_trial':3},b)['status'],'budget_met')
        self.assertEqual(community_budget(self.p,{'dense_atmosphere_trial':1},())['status'],'unknown')
    def test_finite_reserve(self):
        self.assertEqual(finite_reserve_rate('feed',100,.5,10,'trial').available,5)
        self.assertIsNone(finite_reserve_rate('feed',None,.5,10,'trial').available)
        with self.assertRaises(ValueError): finite_reserve_rate('feed',100,1.1,10,'trial')
    def test_deposit_location(self):
        d=Deposit('d','air_crystal','air',20,'origin','site',0); self.assertEqual(deposit_rate(d,'site','feed',.5,10).available,1)
        with self.assertRaises(ValueError): deposit_rate(d.move('other'),'site','feed',1,10)
    def test_seal_not_skipped(self):
        import numpy as np
        a=self.g.source.world.field('seal_class'); y,x=np.argwhere(a==3)[0]; f=generated_facts(self.g,float(x)+.5,float(y)+.5,0,0)
        self.assertEqual(f['gravity_g'].value,100); self.assertIsNone(f['temperature_k'].value)
        y,x=np.argwhere(a==1)[0]; f=generated_facts(self.g,float(x)+.5,float(y)+.5,0,0); self.assertIsNone(f['gravity_g'].value)
    def test_missing_phase_and_chemistry(self):
        f=self.facts(Stock(100000,1000000)); self.assertIsNone(f['fluid_phase'].value); self.assertIsNone(f['water_activity'].value); self.assertIsNone(f['oxygen_partial_pressure_pa'].value)
    def test_custom_requirement(self):
        p=Profile('custom','trial',(Requirement('custom_field',minimum=2),),(Demand('custom_rate','custom/s',2),))
        self.assertEqual(assess(p,{'custom_field':Fact(3,'trial')},(Budget('custom_rate','custom/s',8,'trial'),))['joint_capacity_upper_bound'],4)
