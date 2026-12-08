import json, math, tempfile, unittest
from dataclasses import replace
from pathlib import Path
from planar_exchange import ExchangeMode,ExchangeProfile
from planar_catalog import Placement
from planar import Period
from world import World,LocalPatch,Atmosphere
from demo_v19 import run

class TestV19(unittest.TestCase):
    def setUp(self):
        self.w=World(); self.c=self.w.planar_catalog()
        self.mode=ExchangeMode('flow','matter_transfer','into_gaia',.25,.5,(('water_source_potential',.8),))
        self.profile=ExchangeProfile(1,1,1,(self.mode,))
        self.p=Placement('water','water',(0,0,1),(10,10,3),(),exchange=self.profile)
    def patch(self,*placements): return LocalPatch((0,0),0,1,1,confirmed_dry=True,planar=self.c.compile(placements))
    def test_intensity_changes_nature(self):
        data=run()['samples']; self.assertEqual([m['id'] for m in data[0]['connections'][1]['active_modes']],['reflection'])
        self.assertEqual([m['id'] for m in data[4]['connections'][1]['active_modes']],['reflection','distortion','passage'])
        self.assertEqual([m['id'] for m in data[4]['connections'][0]['active_modes']],['influence','water_input','water_return'])
        self.assertEqual(data[-1]['connections'],[])
    def test_monotonic_smooth_activation(self):
        a=[self.mode.activation(i/1000) for i in range(1001)]; self.assertEqual(a[250],0); self.assertEqual(a[500],1); self.assertAlmostEqual(a[375],.5);self.assertEqual(a,sorted(a))
    def test_weight_applied_once(self):
        x=10*math.sqrt(1-math.sqrt(.375)); env=self.patch(self.p).sample(x,0,1)['environment']; r=env['planar']['manifestations'][0]
        self.assertAlmostEqual(r['exchange']['intensity'],.375); self.assertAlmostEqual(env['channels_trial_dimensionless']['water_source_potential'],.8*.375*.5); self.assertAlmostEqual(r['channels']['water_source_potential'],.8*.375*.5)
    def test_proximity_permeability(self):
        q=replace(self.p,exchange=replace(self.profile,strength=2,proximity=.5,permeability=.4)); r=self.patch(q).sample(0,0,1)['environment']['planar']['manifestations'][0]; self.assertAlmostEqual(r['exchange']['intensity'],.4)
        q=replace(q,exchange=replace(q.exchange,permeability=0)); self.assertEqual(self.patch(q).sample(0,0,1)['environment']['active'],[])
    def test_independent_links(self):
        q=replace(self.p,exchange=replace(self.profile,strength=.2)); e=self.patch(q,replace(q,id='second')).sample(0,0,1)['environment']; self.assertEqual(len(e['active']),2); self.assertNotIn('water_source_potential',e['channels_trial_dimensionless'])
    def test_overlapping_active_channels_sum(self):
        e=self.patch(self.p,replace(self.p,id='second')).sample(0,0,1)['environment']; self.assertAlmostEqual(e['channels_trial_dimensionless']['water_source_potential'],1.6)
    def test_period_and_end(self):
        p=replace(self.p,period=Period(2,.5),start_year=0,end_year=3); patch=self.patch(p)
        for t,active in [(0,True),(.5,False),(2,True),(3,False)]: self.assertEqual(bool(patch.sample(0,0,1,t)['environment']['active']),active)
    def test_no_physics_fabrication(self):
        patch=self.patch(self.p); a=patch.sample(0,0,1); b=replace(patch,planar=None).sample(0,0,1)
        self.assertEqual(a['atmosphere'],b['atmosphere']);self.assertEqual(a['gravity_vector_g'],b['gravity_vector_g']);self.assertFalse(a['environment']['mass_transfer_solved']);self.assertFalse(a['environment']['planar']['manifestations'][0]['exchange']['flux_solved'])
    def test_material_gate(self):
        mode=ExchangeMode('crystal','material_change','into_gaia',.5,.75,(('crystallization',1),)); p=replace(self.p,source_id='crystal',center_km=(0,0,-12),material_candidates=('air_crystal',),exchange=ExchangeProfile(1,1,1,(mode,)))
        patch=LocalPatch((0,0),-13,5,1,confirmed_dry=True,planar=self.c.compile((p,)),atmosphere=Atmosphere())
        self.assertEqual(replace(patch,baseline_g=3).sample(0,0,-12)['environment']['material_candidates'][0]['status'],'requirements_not_met')
        self.assertEqual(patch.sample(0,0,-12)['environment']['material_candidates'][0]['status'],'candidate_requirements_met')
        self.assertEqual(patch.sample(7,0,-12)['environment']['material_candidates'][0]['status'],'requirements_not_met')
        self.assertFalse(patch.sample(0,0,-12)['environment']['material_candidates'][0]['matter_created'])
    def test_unknown_channel_and_invalid_profile(self):
        with self.assertRaises(ValueError): self.c.compile((replace(self.p,exchange=replace(self.profile,modes=(replace(self.mode,channels=(('unknown',1),)),))),))
        for args in [(float('nan'),1,1),(1,1.1,1),(1,1,-1),(-1,1,1)]:
            with self.assertRaises(ValueError): ExchangeProfile(*args)
        with self.assertRaises(ValueError): replace(self.mode,full_at=.25)
        with self.assertRaises(ValueError): replace(self.mode,direction='wrong')
        with self.assertRaises(ValueError): replace(self.profile,modes=(self.mode,self.mode))
    def test_direction_preserved_and_custom_mode(self):
        m=ExchangeMode('new','custom_exchange','out_of_gaia',0,.1); p=replace(self.p,exchange=replace(self.profile,modes=(m,))); r=self.patch(p).sample(0,0,1)['environment']['planar']['manifestations'][0]['exchange']['active_modes'][0]; self.assertEqual((r['nature'],r['direction']),('custom_exchange','out_of_gaia'))
    def test_legacy_base_and_profile_base(self):
        p=replace(self.p,channels=(('water_source_potential',.8),),exchange=None); self.assertAlmostEqual(self.patch(p).sample(0,0,1)['environment']['channels_trial_dimensionless']['water_source_potential'],.8)
        p=replace(p,exchange=ExchangeProfile(.5,1,1)); self.assertAlmostEqual(self.patch(p).sample(0,0,1)['environment']['channels_trial_dimensionless']['water_source_potential'],.4)
    def test_determinism(self): self.assertEqual(run(),run())
