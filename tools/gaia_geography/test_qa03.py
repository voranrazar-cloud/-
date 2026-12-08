"""GAIA-QA-03: numerical and budget checks, not physical phase validation."""
import math
import unittest
from thermodynamics import AIR, G0, MIN_P, MAX_P, R, volume, pressure, primitive, solve_column
from world import Atmosphere, LocalPatch, LocalAnomaly
from basin import Column
from material_exchange import Transformation, apply

class AtmosphericAcceptance(unittest.TestCase):
    def test_closed_pressure_bounds(self):
        for t in (1.05*AIR.critical_temperature_k,223.15,288.15,2000.):
            for p in (MIN_P,1e-8,1e5,1e8,MAX_P):
                with self.subTest(t=t,p=p):
                    r=solve_column(AIR,t,p,0.)
                    self.assertEqual(r['pressure_pa'],p)
                    self.assertEqual(solve_column(AIR,t,r['pressure_pa'],0.)['pressure_pa'],p)
                    self.assertTrue(math.isclose(pressure(AIR,t,volume(AIR,t,p)),p,rel_tol=1e-10))
                    self.assertEqual(r['status'],'high_pressure_extrapolation' if p>1e8 else 'approximate_fluid_reference')
    def test_hydrostatic_work_matrix(self):
        count=0
        for t in (150.,223.15,288.15,423.15,1000.,2000.):
            for g in (-100.,-10.,-3.,-1.,0.,.01,1.,3.,10.,100.):
                for z in (-100.,-20.,-12.,-1.,0.,1.,20.,100.):
                    work=-g*G0*z*1000
                    f=solve_column(AIR,t,1e5,work); p=f['pressure_pa']
                    if p is None:
                        self.assertIn(f['status'],('above_pressure_scope','below_pressure_scope'))
                    else:
                        self.assertTrue(MIN_P<=p<=MAX_P)
                        self.assertGreater(f['density_kg_m3'],0)
                        self.assertTrue(math.isclose(primitive(AIR,t,volume(AIR,t,p))-primitive(AIR,t,volume(AIR,t,1e5)),work,rel_tol=1e-8,abs_tol=1e-6))
                        self.assertTrue(math.isclose(solve_column(AIR,t,p,-work)['pressure_pa'],1e5,rel_tol=1e-8))
                    self.assertFalse(f['solid_phase_solved']); self.assertFalse(f['global_mass_balance_solved'])
                    count+=1
        print('GAIA_QA03_COLUMN_CASES',count,flush=True)
    def test_reference_derivative(self):
        for t in (150.,223.15,423.15,2000.):
            for p in (100.,1e5,1e7,1e8,1e9):
                center=solve_column(AIR,t,p,0.)
                a=solve_column(AIR,t,p,-1.); b=solve_column(AIR,t,p,1.)
                self.assertTrue(math.isclose((b['pressure_pa']-a['pressure_pa'])/2,center['density_kg_m3'],rel_tol=1e-7))
    def test_scope_and_phase(self):
        for t in (60.,100.,AIR.critical_temperature_k,2001.):
            r=solve_column(AIR,t,1e5,0.)
            self.assertEqual(r['status'],'outside_single_fluid_scope'); self.assertIsNone(r['phase_candidate'])
        self.assertEqual(solve_column(AIR,288.15,MAX_P,1.)['status'],'above_pressure_scope')
        self.assertEqual(solve_column(AIR,288.15,MIN_P,-1.)['status'],'below_pressure_scope')
        self.assertEqual(Atmosphere(molar_mass_kg=.044).sample(-1,1)['fluid_reference']['status'],'unknown_fluid_eos')
    def test_compact_vector_integral(self):
        p=LocalPatch((0,0),-20,1,1,anomalies=(LocalAnomaly('reverse',(0,0,0),(2,2,10),(0,0,2)),),confirmed_dry=True)
        # Integral on [-10,0] of (1-(z/10)^2)^2 is 16/3 km.
        expected=G0*1000*(10-2*16/3)
        r=p.local_pressure(0,0,-10,0)['fluid_reference']
        self.assertAlmostEqual(r['gravitational_work_j_kg'],expected,places=7)
        self.assertLess(r['pressure_pa'],1e5)
    def test_finite_column_stock(self):
        for g in (.01,1.,3.,10.,100.):
            for d in (.001,1.,12.,20.):
                c=Column(d,g,3.,temperature_k=288.15)
                r=c.reference()
                if r['mass_kg'] is None: continue
                q=c.state(r['mass_kg'])
                self.assertTrue(math.isclose(q['rim_pressure_pa'],c.outside_pressure_pa,rel_tol=1e-7))
                self.assertTrue(math.isclose(q['bottom_pressure_pa']-q['rim_pressure_pa'],c.g*r['mass_kg']/c.area_m2,rel_tol=1e-8,abs_tol=1e-7))
        for g in (0.,-1.):
            with self.assertRaises(ValueError): Column(12.,g,1.)
    def test_inventory_precision_and_budget(self):
        rule=Transformation('r','a','b','c',2.)
        env={'material_candidates':[{'id':'c','status':'candidate_requirements_met'}]}
        for inv in ({'a':1.,'b':1e20},{'a':1e20,'b':0.}):
            original=dict(inv)
            with self.assertRaises(ArithmeticError): apply(rule,inv,1.,2.,env)
            self.assertEqual(inv,original)
        r=apply(rule,{'a':10.,'b':0.},100.,6.,env)
        self.assertEqual(r['inventory_kg'],{'a':7.,'b':3.}); self.assertEqual(r['energy_budget_used_j'],6.)
        self.assertFalse(r['energy_conservation_solved'])
        self.assertEqual(apply(rule,{'a':10.},100.,6.,{})['converted_kg'],0.)
