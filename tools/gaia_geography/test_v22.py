import unittest, math, hashlib
import numpy as np
from world import World
from generation import GenerationSource, Tile, DetailProfile, CONTINUOUS, CATEGORICAL

class TestGeneration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w=World(); cls.s=GenerationSource(cls.w)
        land=(cls.w.field('surface_class')==1)&(cls.w.field('seal_class')==0)
        y,x=np.argwhere(land[:-1,:-1]&land[1:,:-1]&land[:-1,1:]&land[1:,1:])[0]
        cls.x,cls.y=int(x),int(y)
    def test_all_fields(self):
        self.assertEqual(len(set(CONTINUOUS+CATEGORICAL)),20)
        self.assertEqual(set(self.s.sample(self.x+.5,self.y+.5)['fields']),set(CONTINUOUS+CATEGORICAL))
    def test_anchor_values(self):
        for sc in (0,1,2):
            y,x=map(int,np.argwhere(self.w.field('surface_class')==sc)[0]); r=self.s.sample(x+.5,y+.5)
            for k,v in r['fields'].items():
                a=self.w.field(k)[y,x].item(); self.assertEqual(v,a if math.isfinite(a) else None,k)
            self.assertEqual(r['relief_detail_km'],0.)
    def test_neighbours(self):
        a=self.s.tile(Tile(0,self.x,self.y)); b=self.s.tile(Tile(0,self.x+1,self.y)); c=self.s.tile(Tile(0,self.x,self.y+1))
        self.assertEqual([r[-1] for r in a['vertices']],[r[0] for r in b['vertices']]); self.assertEqual(a['vertices'][-1],c['vertices'][0])
    def test_nested_vertices(self):
        t=Tile(0,self.x,self.y); p=self.s.tile(t,4)['vertices']
        for i,c in enumerate(t.children()):
            q=self.s.tile(c,2)['vertices']; dx=2*(i%2); dy=2*(i//2)
            self.assertEqual(q,[r[dx:dx+3] for r in p[dy:dy+3]])
    def test_continuity(self):
        x=self.x+1; y=self.y+.5
        a=self.s.sample(x-1e-8,y); b=self.s.sample(x+1e-8,y)
        for k in CONTINUOUS: self.assertAlmostEqual(a['fields'][k],b['fields'][k],places=4)
        self.assertAlmostEqual(a['scenario_surface_km'],b['scenario_surface_km'],places=5)
    def test_seed(self):
        x,y=self.x+.23,self.y+.72; a=self.s.sample(x,y)
        self.assertEqual(a,GenerationSource(World()).sample(x,y)); b=GenerationSource(self.w,DetailProfile(seed=6)).sample(x,y)
        self.assertEqual(a['fields'],b['fields']); self.assertNotEqual(a['relief_detail_km'],b['relief_detail_km'])
    def test_bound_and_disable(self):
        x,y=self.x+.23,self.y+.72; a=self.s.sample(x,y); b=GenerationSource(self.w,DetailProfile(relief_amplitude_km=0.)).sample(x,y)
        self.assertLessEqual(abs(a['relief_detail_km']),.3); self.assertEqual(b['scenario_surface_km'],b['fields']['substrate_km'])
    def test_seal(self):
        for sc in (1,2,3):
            y,x=map(int,np.argwhere(self.w.field('seal_class')==sc)[0]); a=self.s.sample(x+.01,y+.01)
            self.assertEqual(a['relief_detail_km'],0.); self.assertEqual(a['fields']['gravity_g'],self.w.field('gravity_g')[y,x]); self.assertEqual(a['fields']['substrate_km'],self.w.field('substrate_km')[y,x])
            if sc==1: self.assertIsNone(a['gravity_vector_g'])
    def test_unresolved(self):
        for sc in (0,2):
            y,x=map(int,np.argwhere(self.w.field('surface_class')==sc)[0]); a=self.s.sample(x+.2,y+.3)
            self.assertEqual(a['local_water_state'],'unknown'); self.assertEqual(a['relief_detail_km'],0.); self.assertEqual(a['planar_placement'],'not_generated')
            self.assertFalse(a['climate_validated'])
    def test_bounds(self):
        for x,y in ((-1,0),(2048.1,0),(0,1065.1),(float('nan'),0)):
            with self.assertRaises(ValueError): self.s.sample(x,y)
        self.assertEqual(self.s.sample(2048,1065)['anchor_xy'],[2047,1064])
        with self.assertRaises(ValueError): self.s.tile(Tile(0,2048,0))
    def test_deep_address(self):
        a=Tile(20,self.x*2**20+123,self.y*2**20+123); b=Tile(20,a.x+1,a.y)
        u=self.s.tile(a,2)['vertices']; v=self.s.tile(b,2)['vertices']; self.assertEqual([r[-1] for r in u],[r[0] for r in v])
    def test_world_entry(self):
        self.assertEqual(self.w.generation_source().sample(self.x+.5,self.y+.5), self.s.sample(self.x+.5,self.y+.5))
    def test_provenance(self):
        a=self.s.sample(self.x+.5,self.y+.5); self.assertIsNone(a['projection']); self.assertEqual(a['detail_status'],'opt_in_scenario_not_canon')
