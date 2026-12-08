import unittest
from dataclasses import replace
from world import World
from resources import Profile, Deposit, load_profiles, family_materials, geology_context, form, retention, reverse, form_from_gas
from hydrometeor import Geometry, Stock
from basin import PressureCoupling
from anomalies import MATERIALS

class TestResources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gen=World().anomaly_generator(); cls.profiles=load_profiles()
        cls.rock=cls.gen._cached(cls.gen.scales[1],2929,424)
        cls.crystal=cls.gen._cached(cls.gen.scales[0],44371,14772)
        cls.ctx=geology_context(cls.gen,*cls.rock.center,0)
        cls.profile=cls.profiles['reinforced_lattice']; cls.gas=cls.profiles['air_crystal']
        cls.kw=dict(deposit_id='trial-1',origin=cls.rock.id,location='origin',year=0)
    def make(self,p=None,feed=100,requested=80,energy=100000):
        return form(p or self.profile,feed,requested,energy,self.ctx['assessment'],**self.kw)
    def gas_form(self,stock,geometry=None,year=0):
        x,y,z=self.crystal.center; g=geometry or Geometry(z,z+20,1,(0.,0.,-3.),288.15)
        return form_from_gas(self.gen,(x,y,z),year,g,stock,self.gas,1e9,1e12,deposit_id='gas-1',origin=self.crystal.id,location='explicit-column',coupling=PressureCoupling('air_crystal','crystallization',1e6,.5))
    def test_profiles_cover_existing_materials(self):
        self.assertEqual(set(self.profiles),set(MATERIALS)); self.assertEqual({m for ms in family_materials().values() for m in ms},set(MATERIALS)); self.assertTrue(all(p.stability=='unknown' for p in self.profiles.values()))
    def test_rock_context_not_deposit(self):
        self.assertEqual(self.ctx['selected_solid_host'],11);self.assertIsNone(self.ctx['available_mass_kg']);self.assertIsNone(self.ctx['ore_grade']);self.assertEqual(self.ctx,geology_context(self.gen,*self.rock.center,0))
    def test_unknown_feed(self):
        r=self.make(feed=None);self.assertIsNone(r['deposit']);self.assertIsNone(r['feed_remaining_kg'])
    def test_formation_finite_energy(self):
        r=self.make();self.assertEqual(r['converted_kg'],50);self.assertEqual(r['feed_remaining_kg'],50);self.assertEqual(r['mass_balance_kg'],0);self.assertEqual(r['deposit'].origin,self.rock.id);self.assertEqual(r['energy_remaining_j'],0)
    def test_formation_finite_mass(self):
        r=self.make(feed=20);self.assertEqual(r['converted_kg'],20);self.assertEqual(r['feed_remaining_kg'],0)
    def test_no_candidate_no_formation(self):
        r=form(self.profile,100,100,1e6,{'material_candidates':[]},**self.kw);self.assertEqual(r['converted_kg'],0);self.assertIsNone(r['deposit'])
    def test_unknown_stability_no_loss(self):
        d=self.make()['deposit'];r=reverse(self.profile,d,{'structural_reinforcement':0},100,1e6);self.assertEqual(r['status'],'unknown');self.assertEqual(r['deposit'],d)
    def test_persistent_moved(self):
        p=replace(self.profile,stability='persistent');d=self.make(p)['deposit'];m=d.move('other');self.assertEqual(m.id,d.id);self.assertEqual(m.origin,d.origin);self.assertEqual(m.mass_kg,d.mass_kg);self.assertEqual(reverse(p,m,{},100,1e6)['released_kg'],0)
    def test_conditional_reversal(self):
        p=replace(self.profile,stability='conditional',retention_channel='structural_reinforcement',retention_minimum=.4,reverse_energy_j_per_kg=1000);d=self.make(p)['deposit'];self.assertEqual(retention(p,d,{}),'unknown');self.assertEqual(retention(p,d,{'structural_reinforcement':.5}),'retained_by_trial_rule');r=reverse(p,d.move('other'),{'structural_reinforcement':0},100,12000);self.assertEqual(r['released_kg'],12);self.assertEqual(r['deposit'].mass_kg,38);self.assertEqual(r['mass_balance_kg'],0);self.assertEqual(r['released_material'],'host_rock')
    def test_gas_pressure_limited(self):
        r=self.gas_form(Stock(1e6,0));self.assertGreater(r['converted_kg'],0);self.assertAlmostEqual(r['after']['gas_interface_pressure_pa'],r['pressure_threshold_pa'],places=4);self.assertAlmostEqual(r['stock'].gas_kg+r['deposit'].mass_kg,1e6);self.assertEqual(r['stock'].water_kg,0)
    def test_water_not_gas_pressure(self):
        x,y,z=self.crystal.center;g=Geometry(z-10,z+10,1,(0.,0.,-3.),288.15);r=self.gas_form(Stock(1,1e7),g);self.assertEqual(r['converted_kg'],0);self.assertGreater(r['before']['floor_pressure_pa'],1e7)
    def test_unknown_or_absent_gas(self):
        for stock in (Stock(None,0),Stock(0,0),Stock(1e6,None)):
            r=self.gas_form(stock);self.assertEqual(r['stock'],stock);self.assertIsNone(r['deposit'])
    def test_invalid_profiles(self):
        with self.assertRaises(ValueError): replace(self.profile,stability='conditional')
        with self.assertRaises(ValueError): self.make(feed=-1)
    def test_no_material_before_formation(self):
        r=self.gas_form(Stock(1e6,0),year=-1);self.assertEqual(r['converted_kg'],0)

if __name__=='__main__': unittest.main()
