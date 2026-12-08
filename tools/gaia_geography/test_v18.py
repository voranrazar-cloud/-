import json, tempfile, unittest
from pathlib import Path
from dataclasses import replace
from planar_catalog import Catalog,Placement
from world import World,LocalPatch
from demo_v18 import run

class TestV18(unittest.TestCase):
    def setUp(self):
        self.w=World(); self.c=self.w.planar_catalog()
        self.p=LocalPatch((0,0),0,1,1,confirmed_dry=True,planar=self.c.load_placements(self.w.root/'data/planar_example_v18.json'))
    def env(self,t=1199,x=0): return self.p.sample(x,0,1,t)['environment']
    def test_catalog_not_placement(self):
        self.assertEqual(len(self.c.entries),36)
        self.assertEqual(self.c.compile().at(0,0,1,0)[0],())
        self.assertEqual(self.c.by_id['green'].gaia_connection,'qualitative_regional')
        self.assertEqual(self.c.by_id['infinite_explosion'].gaia_connection,'unknown')
        self.assertIsNone(self.c.by_id['green'].affiliations)
    def test_distinct_phenomena(self):
        q=self.env()['channels_trial_dimensionless']; self.assertEqual(q['shadow_connection_potential'],.8); self.assertNotIn('light_absorption_potential',q)
        self.assertEqual(q['mirror_connection_potential'],.6); self.assertEqual(q['space_distortion_potential'],.4)
    def test_subplane_no_inheritance(self):
        self.assertEqual(self.c.by_id['violet_fire'].parent_plane,'fire'); self.assertNotIn('thermal_exchange',self.env()['channels_trial_dimensionless']); self.assertNotIn('fire',[m['source_id'] for m in self.env()['planar']['manifestations']])
    def test_temporal_and_overlap(self):
        self.assertFalse(self.env()['planar']['direct_heaven_active']); q=self.env(1200); self.assertTrue(q['planar']['direct_heaven_active']); self.assertEqual(q['channels_trial_dimensionless']['dream_connection_potential'],.7); self.assertEqual(len(q['active']),5)
        self.assertFalse(self.env(1200.1)['planar']['direct_heaven_active']); self.assertNotIn('dream_connection_potential',self.env(1200.5)['channels_trial_dimensionless'])
    def test_local_geometry(self):
        q=self.env(x=4)['channels_trial_dimensionless']; self.assertNotIn('dream_connection_potential',q); self.assertLess(q['mirror_connection_potential'],.6); self.assertEqual(self.env(1200,13)['active'],[])
    def test_structures_and_heavens(self):
        self.assertEqual(self.c.by_id['time_ocean'].kind,'other'); self.assertEqual(self.c.by_id['space_depth'].kind,'other'); self.assertEqual(self.c.by_id['time_heaven'].kind,'heaven'); self.assertIsNone(self.c.by_id['electricity'].affiliations)
        self.assertEqual(self.c.by_id['empyrean'].gaia_connection,'background'); self.assertEqual(self.c.by_id['umbra'].gaia_connection,'background')
    def test_descriptor_only_not_physics(self):
        q=self.p.sample(0,0,1,1200); b=replace(self.p,planar=None).sample(0,0,1,1200)
        self.assertEqual(q['gravity_vector_g'],b['gravity_vector_g']); self.assertEqual(q['atmosphere'],b['atmosphere']); self.assertEqual(self.c.describe('mirror')['channel_implementation']['mirror_connection_potential'],'descriptor_only')
    def test_add_from_data(self):
        d=json.loads((self.w.root/'data/planar_catalog_v18.json').read_text()); d['entries'].append({**d['entries'][0],'id':'new_test','name_ru':'Тест','example_channels':['new_channel']}); d['channel_registry']['new_channel']={'implementation':'descriptor_only'}
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/'catalog.json'; path.write_text(json.dumps(d)); c=Catalog(path); system=c.compile((Placement('p','new_test',(0,0,1),(1,1,1),(('new_channel',.5),)),)); q=replace(self.p,planar=system).sample(0,0,1)['environment']; self.assertEqual(q['channels_trial_dimensionless']['new_channel'],.5)
    def test_validation(self):
        p=Placement('p','shadow',(0,0,1),(1,1,1),(('shadow_connection_potential',.5),))
        for bad in [replace(p,source_id='missing'),replace(p,channels=(('missing',.5),)),replace(p,channels=(('shadow_connection_potential',float('nan')),)),replace(p,material_candidates=('unknown',))]:
            with self.assertRaises(ValueError): self.c.compile((bad,))
        with self.assertRaises(ValueError): self.c.compile((p,p))
    def test_repeatable(self): self.assertEqual(run(),run())
if __name__=='__main__': unittest.main()
