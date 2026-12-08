import unittest, math
import numpy as np
from thermodynamics import AIR, G0, solve_column, pressure, volume
from world import World, LocalPatch, LocalAnomaly, Atmosphere
from anomalies import EnvironmentAnomaly, evaluate_environment
from trial_generation import FAMILIES, basin_scenario

class TestV16(unittest.TestCase):
    def test_reference(self):
        for t in (223.15,423.15):
            v=volume(AIR,t,1e5); self.assertAlmostEqual(pressure(AIR,t,v)/1e5,1,places=9)
            self.assertAlmostEqual(solve_column(AIR,t,1e5,0)['pressure_pa']/1e5,1,places=9)
    def test_ideal_limit(self):
        a=Atmosphere(reference_pressure_pa=100); s=a.sample(-1,1); self.assertAlmostEqual(s['fluid_reference']['pressure_pa']/s['ideal_pressure_pa'],1,places=4)
    def test_hydrostatic_derivative(self):
        for work in (0,1e5,1e6):
            a=solve_column(AIR,223.15,1e5,work); b=solve_column(AIR,223.15,1e5,work+1); c=solve_column(AIR,223.15,1e5,work-1)
            self.assertAlmostEqual((b['pressure_pa']-c['pressure_pa'])/(2*a['density_kg_m3']),1,places=5)
    def test_extreme(self):
        for t in (223.15,423.15):
            s=Atmosphere(temperature_k=t).sample(-20,10); f=s['fluid_reference']; self.assertTrue(1e8<f['pressure_pa']<2e9); self.assertTrue(500<f['density_kg_m3']<1400); self.assertLess(f['pressure_pa'],s['ideal_pressure_pa']); self.assertFalse(f['solid_phase_solved']); self.assertEqual(f['status'],'high_pressure_extrapolation')
    def test_scope(self):
        self.assertIsNone(solve_column(AIR,223.15,1e5,100*G0*20000)['pressure_pa']); self.assertEqual(solve_column(AIR,100,1e5,0)['status'],'outside_single_fluid_scope')
        self.assertEqual(Atmosphere(molar_mass_kg=.044).sample(-1,1)['fluid_reference']['status'],'unknown_fluid_eos')
    def test_reverse(self):
        p=LocalPatch((0,0),-20,1,1,anomalies=(LocalAnomaly('reverse',(0,0,0),(2,2,20),(0,0,2)),)); self.assertLess(p.local_pressure(0,0,-1,0)['fluid_reference']['pressure_pa'],1e5)
    def test_anomalous_material(self):
        a=EnvironmentAnomaly('crystal',(0,0,-19),(1,1,1),(('crystallization',1.),),('air_crystal',),start_year=5,end_year=10)
        p=LocalPatch((0,0),-20,10,1,confirmed_dry=True,atmosphere=Atmosphere(temperature_k=223.15),environment_anomalies=(a,)); self.assertEqual(p.sample(0,0,-19,5)['environment']['material_candidates'][0]['status'],'candidate_requirements_met'); self.assertFalse(p.sample(0,0,-19,5)['environment']['material_candidates'][0]['matter_created']); self.assertEqual(p.sample(0,0,-19,10)['environment']['active'],[]); self.assertEqual(p.sample(1,0,-19,5)['environment']['active'],[])
        p.atmosphere=Atmosphere(temperature_k=423.15); self.assertEqual(p.sample(0,0,-19,5)['environment']['material_candidates'][0]['status'],'requirements_not_met')
    def test_overlap(self):
        a=EnvironmentAnomaly('a',(0,0,0),(2,2,2),(('ether_binding',.6),)); b=EnvironmentAnomaly('b',(0,0,0),(2,2,2),(('ether_binding',.7),('life_support',1.))); e=evaluate_environment((a,b),0,0,0,0,'solid',None); self.assertAlmostEqual(e['channels_trial_dimensionless']['ether_binding'],1.3); self.assertEqual(len(e['active']),2)
    def test_generation(self):
        w=World(); y,x=map(int,np.argwhere((w.field('surface_class')==1)&(w.field('seal_class')==0))[10000]); a=w.trial_patch(x,y,count=64); b=w.trial_patch(x,y,count=64); self.assertEqual(a,b); self.assertEqual(len(a.anomalies)+len(a.floating_bodies)+len(a.environment_anomalies),64); self.assertGreater(len(a.environment_anomalies),0); self.assertGreater(len(a.anomalies),0); self.assertGreater(len(a.floating_bodies),0); self.assertNotEqual(a,w.trial_patch(x,y,count=64,seed=1)); self.assertEqual(len(FAMILIES),13)
        y,x=map(int,np.argwhere(w.field('seal_class')==3)[0]); self.assertRaises(ValueError,w.trial_patch,x,y)
    def test_coupled_basin(self):
        for temp,material in ((-50,'air_crystal'),(150,'hot_fluid_precipitate')):
            p=basin_scenario(temperature_c=temp); self.assertEqual(p.surface(0,0),-20); self.assertEqual(p.surface(34,0),0)
            q=p.sample(0,0,-19); matched=[m['id'] for m in q['environment']['material_candidates'] if m['status']=='candidate_requirements_met']; self.assertEqual(matched,[material]); self.assertEqual(q['medium'],'gas')
            solid=p.sample(0,0,-21); self.assertEqual(solid['medium'],'solid'); self.assertEqual(len([m for m in solid['environment']['material_candidates'] if m['status']=='candidate_requirements_met']),2)
    def test_all_gravity_levels(self):
        for g in (0,.01,1,3,10,100):
            p=LocalPatch((0,0),0,g,1,confirmed_dry=True); a=p.sample(0,0,.001)['atmosphere']['fluid_reference']; self.assertIsNotNone(a['pressure_pa'])
if __name__=='__main__': unittest.main()
