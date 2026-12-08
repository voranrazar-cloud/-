import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
from anomaly_generation import AnomalyGenerator, evidence
from basin import Column, PressureCoupling
from bramfatura import Bramfatura
from generation import Tile
from world import World


class TestAnomalyGeneration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w=World(); cls.g=cls.w.anomaly_generator()
        cls.basin=cls.g._cached(cls.g.scales[1],7583,1316)
        cls.crystal=cls.g._cached(cls.g.scales[0],44371,14772)
        cls.gravity=cls.g._cached(cls.g.scales[0],20045,32082)
        assert cls.basin.rule.id=='deep_basin' and cls.crystal.rule.id=='air_crystal' and cls.gravity.rule.id=='gravity_distortion'

    def test_seed_and_order(self):
        pts=[(*f.center,0) for f in (self.basin,self.crystal,self.gravity)]
        other=self.w.anomaly_generator()
        self.assertEqual([self.g.at(*p) for p in pts],[other.at(*p) for p in reversed(pts)][::-1])
        self.assertNotEqual(other.revision,self.w.anomaly_generator(seed=25).revision)

    def test_neighbor_and_child(self):
        x,y=map(int,self.basin.center[:2]); z=self.basin.center[2]
        a=self.g.tile(Tile(0,x,y),z,0,4)['vertices']; b=self.g.tile(Tile(0,x+1,y),z,0,4)['vertices']
        self.assertEqual([row[-1] for row in a],[row[0] for row in b])
        c=self.g.tile(Tile(1,2*x,2*y),z,0,2)['vertices']; self.assertEqual(c,[row[:3] for row in a[:3]])

    def test_bounded_and_unique(self):
        for f in (self.basin,self.crystal,self.gravity):
            r=self.g.at(*f.center,0)['anomaly_generation']; ids=[a['id'] for a in r['features']]
            self.assertEqual(len(ids),len(set(ids))); self.assertIn(f.id,ids)
            self.assertEqual(r['candidates_checked'],9*len(self.g.scales))
        self.assertLessEqual(self.g._cached.cache_info().currsize,4096)

    def test_neighborhood_complete(self):
        for f in (self.basin,self.crystal,self.gravity):
            x,y,z=f.center; expected=set()
            for scale in self.g.scales:
                i,j=math.floor(x/scale.xy),math.floor(y/scale.xy)
                for dx in range(-3,4):
                    for dy in range(-3,4):
                        c=self.g._cached(scale,i+dx,j+dy)
                        if c and (c.horizontal_weight(x,y) if c.rule.effect=='relief' else c.weight(x,y,z))>0: expected.add(c.id)
            self.assertEqual(expected,{a['id'] for a in self.g.at(x,y,z,0)['anomaly_generation']['features']})

    def test_requires_individual_link(self):
        rule=self.crystal.rule; weak=rule.minimum*.75
        m=lambda i,v:{'id':str(i),'source_id':'crystal','channels':{'crystallization':v}}
        self.assertEqual(evidence(rule,{'manifestations':[m(1,weak),m(2,weak)]}),[])
        self.assertEqual(evidence(rule,{'manifestations':[m(1,weak),m(2,rule.minimum)]}),[('2','crystal',rule.minimum)])
        self.assertEqual(evidence(rule,{'manifestations':[m(2,rule.minimum)]},('1',)),[])

    def test_no_planar_no_features(self):
        raw=json.loads(Path('data/bramfatura_trial_v23.json').read_text())
        for s in raw['scales']: s['occupancy']=0
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'profile.json';p.write_text(json.dumps(raw)); g=self.w.anomaly_generator(bramfatura=Bramfatura(path=p))
            self.assertEqual(g.at(*self.basin.center,0)['anomaly_generation']['features'],[])

    def test_high_gravity_basin_and_unknown_water(self):
        r=self.g.at(*self.basin.center,0); a=r['anomaly_generation']; self.assertGreater(r['fields']['gravity_g'],3)
        self.assertLessEqual(a['relief_delta_km'],-10); self.assertLess(a['scenario_surface_with_anomalies_km'],0);self.assertEqual(a['water_state'],'unknown')
        self.assertEqual(r['fields'],self.g.source.sample(*self.basin.center[:2])['fields'])

    def test_persistent_geometry_vs_current_field(self):
        p=self.basin.center; q=self.gravity.center
        self.assertEqual(self.g.at(*p,-1)['anomaly_generation']['relief_delta_km'],0.)
        before=self.g.at(*p,0); normal=self.g.bramfatura.at
        def no_links(x,y,z,year): return {**normal(x,y,z,year),'manifestations':[],'channels_trial_dimensionless':{}}
        with patch.object(self.g.bramfatura,'at',side_effect=no_links):
            after=self.g.at(*p,100); grav=self.g.at(*q,100)
            self.assertEqual(before['anomaly_generation']['relief_delta_km'],after['anomaly_generation']['relief_delta_km'])
            self.assertFalse(next(f for f in after['anomaly_generation']['features'] if f['id']==self.basin.id)['current_link_active'])
            self.assertEqual(grav['gravity_vector_g'],grav['anomaly_generation']['scenario_gravity_vector_g'])

    def test_vector_and_compact_support(self):
        r=self.g.at(*self.gravity.center,0); self.assertNotEqual(r['gravity_vector_g'],r['anomaly_generation']['scenario_gravity_vector_g'])
        x,y,z=self.gravity.center; rx=self.gravity.radii[0]
        self.assertNotIn(self.gravity.id,{a['id'] for a in self.g.at(x+rx*1.00001,y,z,0)['anomaly_generation']['features']})
        a=self.g.at(x+rx*(1-1e-6),y,z,0)['anomaly_generation']['scenario_gravity_vector_g']; b=self.g.at(x+rx*(1+1e-6),y,z,0)['anomaly_generation']['scenario_gravity_vector_g']
        for v,w in zip(a,b): self.assertAlmostEqual(v,w,places=4)

    def test_seal_not_modified(self):
        for k in (1,2,3):
            y,x=map(int,np.argwhere(self.w.field('seal_class')==k)[0]); r=self.g.at(x+.5,y+.5,0,0);a=r['anomaly_generation']
            self.assertEqual(a['relief_delta_km'],0);self.assertEqual(a['scenario_gravity_vector_g'],r['gravity_vector_g'])
            self.assertEqual(a['scenario_surface_with_anomalies_km'],r['scenario_surface_km'])

    def test_air_crystal_conditions_not_mass(self):
        r=self.g.at(*self.crystal.center,0); self.assertEqual(self.g.material_assessment(r)['material_candidates'][0]['status'],'requirements_unresolved')
        c=Column(20,3,1); k=PressureCoupling('air_crystal','crystallization',1e6,.5)
        def assess(m): return self.g.material_assessment(r,medium='gas',atmosphere={'temperature_k':c.temperature_k,'fluid_reference':{'pressure_pa':c.state(m)['bottom_pressure_pa']}},pressure_coupling=k)
        self.assertEqual(assess(0)['material_candidates'][0]['status'],'requirements_not_met')
        a=assess(1e6); self.assertEqual(a['material_candidates'][0]['status'],'candidate_requirements_met'); self.assertEqual(a['mass_created_kg'],0.)
        self.assertLess(a['pressure_threshold_overrides_pa']['air_crystal'],1e7)

    def test_duplicate_link_not_multiplied(self):
        r=self.g.at(*self.crystal.center,0); before=self.g.material_assessment(r)
        f=dict(r['anomaly_generation']['features'][0]); f['id']+=':test_overlap'; r['anomaly_generation']['features'].append(f)
        self.assertEqual(before,self.g.material_assessment(r))

    def test_invalid_queries_and_profiles(self):
        for args in ((-1,0,0,0),(0,0,math.nan,0),(0,0,0,math.inf)):
            with self.assertRaises(ValueError): self.g.at(*args)
        with self.assertRaises(ValueError): self.g.tile(Tile(0,0,0),0,0,3)
        raw=json.loads(Path('data/anomaly_rules_v24.json').read_text()); raw['rules'][0]['channels']=['not_a_channel']
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'rules.json'; p.write_text(json.dumps(raw))
            with self.assertRaises(ValueError): self.w.anomaly_generator(path=p)
