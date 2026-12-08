import unittest
from dataclasses import replace
from anomalies import EnvironmentAnomaly
from planar import Source,Period,Manifestation,PlanarSystem,trial_system
from world import LocalPatch
from material_exchange import Transformation,apply
from demo_v17 import run

class TestV17(unittest.TestCase):
    def setUp(self): self.p=LocalPatch((0,0),0,1,1,confirmed_dry=True,planar=trial_system())
    def env(self,t=5,x=0): return self.p.sample(x,0,1,t)['environment']
    def test_affiliated_without_heaven(self):
        q=self.env(); self.assertFalse(q['planar']['direct_heaven_active']); self.assertEqual(q['channels_trial_dimensionless']['life_support'],1.); self.assertNotIn('light_potential',q['channels_trial_dimensionless'])
    def test_independent_and_other_origin(self):
        q=self.env(0); m={r['source_id']:r for r in q['planar']['manifestations']}; self.assertEqual(m['trial_mineral']['affiliations'],()); self.assertEqual(m['trial_necros']['affiliations'],('trial_other_origin',)); self.assertIn('necros',q['channels_trial_dimensionless']); self.assertIn('life_support',q['channels_trial_dimensionless'])
    def test_rare_direct(self):
        for t,expected in [(1199.99,False),(1200.,True),(1200.099,True),(1200.1,False)]: self.assertEqual(self.env(t)['planar']['direct_heaven_active'],expected)
    def test_periodic(self):
        for t,expected in [(0,True),(1.99,True),(2,False),(10,True),(-1,False)]: self.assertEqual('necros' in self.env(t)['channels_trial_dimensionless'],expected)
    def test_space_unknown_and_boundary(self):
        self.assertEqual(self.env(x=13)['planar']['manifestations'],[]); q=self.env(x=21); self.assertIsNone(q['planar']['manifestations'][0]['affiliations']); self.assertEqual(self.env(x=29)['planar']['manifestations'],[])
        self.assertLess(self.env(x=6)['channels_trial_dimensionless']['life_support'],1.)
    def test_overlap_with_existing(self):
        self.p.environment_anomalies=(EnvironmentAnomaly('local',(0,0,1),(3,3,3),(('life_support',.5),)),); self.assertEqual(self.env()['channels_trial_dimensionless']['life_support'],1.5)
    def test_validation(self):
        with self.assertRaises(ValueError): PlanarSystem((Source('a','plane',('unknown',)),))
        with self.assertRaises(ValueError): Period(1,2)
        with self.assertRaises(ValueError): replace(self.p,environment_anomalies=(self.p.planar.manifestations[0].field,))
    def test_conversion(self):
        q=run(); c=q['conversion']; self.assertEqual(c['converted_kg'],20.); self.assertEqual(c['inventory_kg'],{'atmospheric_material':80.,'air_crystal':20.}); self.assertEqual(c['mass_balance_kg'],0.); self.assertEqual(c['energy_budget_remaining_j'],0.); self.assertEqual(q['original_inventory_unchanged']['atmospheric_material'],100.)
    def test_budget_and_conditions(self):
        r=Transformation('x','a','b','c',10.); stock={'a':3.}; env={'material_candidates':[{'id':'c','status':'candidate_requirements_met'}]}; self.assertEqual(apply(r,stock,9,100,env)['converted_kg'],3.); self.assertEqual(apply(r,stock,9,100,{})['converted_kg'],0.); self.assertEqual(apply(r,stock,9,0,env)['converted_kg'],0.)
        with self.assertRaises(ValueError): apply(r,{'a':-1.},1,1,env)
    def test_registry(self):
        system=trial_system(); self.assertEqual(len(system.manifestations),14); self.assertEqual(len(system.sources),15); self.assertEqual(system,trial_system()); self.assertIn("electromagnetic_potential",self.env(x=166)["channels_trial_dimensionless"])
    def test_no_affiliation_cascade(self):
        s=PlanarSystem((Source('h','heaven'),Source('a','plane',('h',)),Source('b','plane',('a','h'))),(Manifestation(EnvironmentAnomaly('h_evt',(0,0,1),(3,3,3),(('light_potential',1.),)),'h'),)); p=replace(self.p,planar=s); q=p.sample(0,0,1)['environment']; self.assertEqual(len(q['active']),1); self.assertEqual(q['active'][0]['source'],'h')
if __name__=='__main__': unittest.main()
