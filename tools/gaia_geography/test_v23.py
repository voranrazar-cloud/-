import json
import math
from pathlib import Path
import tempfile
import unittest
import numpy as np
from bramfatura import Bramfatura, Scale
from generation import Tile
from world import World


class TestBramfatura(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world=World(); cls.b=Bramfatura(cls.world.planar_catalog()); cls.g=cls.world.generation_source()
        cls.points=[(i+.375,j+.625,0.,0.) for j in range(10,1000,49) for i in range(10,2000,53)]
        cls.active=next(p for p in cls.points if cls.b.at(*p)['manifestations'])

    def test_seed_and_order(self):
        a=[self.b.at(*p) for p in self.points[:25]]
        b=Bramfatura(); reverse=[b.at(*p) for p in reversed(self.points[:25])]
        self.assertEqual(a,reverse[::-1]); self.assertNotEqual(self.b.at(*self.active),Bramfatura(seed=2).at(*self.active))

    def test_bounded_work(self):
        for p in self.points[:50]: self.assertEqual(self.b.at(*p)['candidates_checked'],27*len(self.b.scales))
        self.assertLessEqual(self.b._cached.cache_info().currsize,4096)

    def test_no_direct_heaven_or_inheritance(self):
        for p in self.points:
            r=self.b.at(*p); self.assertFalse(r['direct_heaven_active']); self.assertEqual(r['direct_heaven_scheduling'],'not_evaluated')
            for m in r['manifestations']:
                self.assertNotEqual(self.b.catalog.by_id[m['source_id']].kind,'heaven')
                self.assertEqual(m['affiliations'],self.b.catalog.by_id[m['source_id']].affiliations)

    def test_shared_activation_and_exact_sum(self):
        found=False
        for p in self.points[:150]:
            result=self.b.at(*p); totals={}
            for m in result['manifestations']:
                e=m['exchange']; self.assertAlmostEqual(e['intensity'],e['strength']*e['proximity']*e['permeability']*m['weight'])
                self.assertFalse(e['flux_solved']); expected={}
                for mode in e['active_modes']:
                    for key,v in mode['channels'].items(): expected[key]=expected.get(key,0.)+v
                self.assertEqual(set(expected),set(m['channels']))
                for k,v in expected.items(): self.assertAlmostEqual(v,m['channels'][k])
                for k,v in m['channels'].items(): totals[k]=totals.get(k,0.)+v
            self.assertEqual(totals,result['channels_trial_dimensionless'])
            found|=len(result['manifestations'])>1
        self.assertTrue(found)

    def test_neighbor_and_nested_tiles(self):
        x,y=map(int,self.active[:2]); a=self.g.volume_tile(Tile(0,x,y),0.,0.,self.b,4)['vertices']; b=self.g.volume_tile(Tile(0,x+1,y),0.,0.,self.b,4)['vertices']
        self.assertEqual([r[-1] for r in a],[r[0] for r in b])
        c=self.g.volume_tile(Tile(1,2*x,2*y),0.,0.,self.b,2)['vertices']; self.assertEqual(c,[r[:3] for r in a[:3]])

    def test_continuity_at_lattice_edges(self):
        for scale in self.b.scales:
            x=math.floor(self.active[0]/scale.xy)*scale.xy+scale.xy; y=self.active[1]; z=0.
            a=self.b.at(x-1e-8,y,z,0.)['channels_trial_dimensionless']; b=self.b.at(x+1e-8,y,z,0.)['channels_trial_dimensionless']
            for key in a.keys()|b.keys(): self.assertAlmostEqual(a.get(key,0.),b.get(key,0.),places=5)

    def test_candidate_center_and_boundary(self):
        scale=self.b.scales[0]; c=next(c for i in range(20) if (c:=self.b._cached(scale,i,0,0)) is not None)
        year=c.interval[0] if c.interval else c.period.origin_year if c.period else 0.
        self.assertEqual(c.weight(*c.center,year),1.)
        point=(c.center[0]+c.radii[0]*1.00001,*c.center[1:]); self.assertEqual(c.weight(*point,year),0.)
        self.assertTrue(any(m['id']==c.id for m in self.b.at(*c.center,year)['manifestations']))

    def test_vertical_and_time(self):
        p=self.active; self.assertNotEqual(self.b.at(*p)['manifestations'],self.b.at(p[0],p[1],p[2]+500,p[3])['manifestations'])
        scale=self.b.scales[0]; candidates=[c for i in range(64) for j in range(5) if (c:=self.b._cached(scale,i,j,0)) is not None]
        for temporal in ('period','interval'):
            c=next(c for c in candidates if getattr(c,temporal) is not None)
            if c.period: start=c.period.origin_year; end=start+(c.period.active_years+c.period.period_years)/2
            else: start,end=c.interval
            self.assertIn(c.id,[m['id'] for m in self.b.at(*c.center,start)['manifestations']]); self.assertNotIn(c.id,[m['id'] for m in self.b.at(*c.center,end)['manifestations']])

    def test_base_preserved_even_seal(self):
        for mask in (self.world.field('seal_class')==3,self.world.field('gravity_g')>=3,self.world.field('surface_class')==2,self.world.field('surface_class')==0):
            y,x=map(int,np.argwhere(mask)[0]); p=(x+.5,y+.5); a=self.g.sample(*p); b=self.g.sample_volume(*p,0.,0.,self.b)
            self.assertEqual(a['fields'],b['fields']); self.assertEqual(a['gravity_vector_g'],b['gravity_vector_g']); self.assertEqual(a['scenario_surface_km'],b['scenario_surface_km']); self.assertIn('bramfatura',b)

    def test_config_validation_and_disable(self):
        raw=json.loads(Path('data/bramfatura_trial_v23.json').read_text())
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'profile.json'; orig=raw['profiles']['fire']; raw['profiles']['empyrean']=orig; p.write_text(json.dumps(raw))
            with self.assertRaises(ValueError): Bramfatura(path=p)
            del raw['profiles']['empyrean']; raw['profiles']['fire']['modes'][0]['channels']=[['unknown',1]]; p.write_text(json.dumps(raw))
            with self.assertRaises(ValueError): Bramfatura(path=p)
            raw=json.loads(Path('data/bramfatura_trial_v23.json').read_text()); raw['scales']=[{**s,'occupancy':0} for s in raw['scales']]; p.write_text(json.dumps(raw))
            self.assertEqual(Bramfatura(path=p).at(*self.active)['manifestations'],[])

    def test_bounds(self):
        for p in ((-1,0,0,0),(2048.1,0,0,0),(0,1065.1,0,0),(0,0,math.nan,0),(0,0,0,math.inf)):
            with self.assertRaises(ValueError): self.b.at(*p)
        self.b.at(2048,1065,0,0)
        with self.assertRaises(ValueError): self.g.sample_volume(0,0,0,0,Bramfatura(shape_yx=(1,1)))

    def test_not_placement_or_flux(self):
        r=self.b.at(*self.active); self.assertEqual(r['status'],'procedural_prior_not_canon'); self.assertIsNone(r['projection']); self.assertFalse(r['physical_flux_solved'])
        self.assertEqual(self.g.sample(*self.active[:2])['planar_placement'],'not_generated')
