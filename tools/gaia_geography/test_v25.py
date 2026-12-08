import math
import unittest
from hydrometeor import Geometry, Stock, Weather, PlanarTransfer, from_generation, state, step, transfer_capacity, weather_from_prior
from thermodynamics import G0
from world import World


def link(direction='into_gaia',channel='water_source_potential',value=2.,nature='matter_transfer',link_id='water-1'):
    return {'id':link_id,'exchange':{'active_modes':[{'id':'mode','direction':direction,'nature':nature,'channels':{channel:value}}]}}

class TestHydrometeor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g=Geometry(-20,0,1,(0.,0.,-3.),288.15)
        cls.gen=World().anomaly_generator()
    def test_unknown_not_empty(self):
        a=Stock(0,None,1000,1000); r=step(self.g,a,Weather(100,0,1,1))
        self.assertEqual(r['after']['status'],'unknown_inventory'); self.assertEqual(r['stock']['water_kg'],None)
        self.assertEqual(state(self.g,Stock(0,0))['medium'],'empty_trial')
    def test_weight_identity(self):
        a=state(self.g,Stock(100000,1000000)); self.assertAlmostEqual(a['floor_pressure_pa']-a['rim_pressure_pa'],1100000*3*G0,places=6)
        self.assertAlmostEqual(a['water_level_km'],-19);self.assertAlmostEqual(a['gas_height_km'],19)
    def test_water_displaces_gas_height(self):
        a=state(self.g,Stock(100000,0));b=state(self.g,Stock(100000,10000000))
        self.assertGreater(b['rim_pressure_pa'],a['rim_pressure_pa']); self.assertGreater(b['floor_pressure_pa'],a['floor_pressure_pa'])
    def test_rain_evap_conservative_and_limited(self):
        r=step(self.g,Stock(0,100,0,200),Weather(500,500))
        self.assertEqual(r['rain_kg'],200); self.assertEqual(r['evaporation_kg'],300);self.assertEqual(r['stock']['water_kg'],0);self.assertEqual(r['mass_balance_kg'],{'gas':0.,'water':0.})
    def test_spill_and_gas_displacement(self):
        r=step(self.g,Stock(100,self.g.capacity-10,0,30),Weather(30))
        self.assertEqual(r['spill_kg'],20); self.assertEqual(r['stock']['gas_kg'],0);self.assertEqual(r['stock']['ambient_gas_kg'],100);self.assertEqual(r['after']['medium'],'liquid_stock'); self.assertEqual(r['mass_balance_kg'],{'gas':0.,'water':0.})
    def test_inflow_finite_no_overshoot(self):
        r=step(self.g,Stock(100000,0,500000),Weather(gas_conductance_kg_pa_s=1,duration_s=86400))
        self.assertEqual(r['ambient_gas_exchange_kg'],500000);self.assertEqual(r['stock']['ambient_gas_kg'],0)
        target=self.g.column(0).reference()['mass_kg']; r=step(self.g,Stock(0,0,2*target),Weather(gas_conductance_kg_pa_s=1e6,duration_s=86400))
        self.assertAlmostEqual(r['stock']['gas_kg'],target);self.assertAlmostEqual(r['after']['rim_pressure_pa'],1e5,places=4)
    def test_outflow(self):
        target=self.g.column(0).reference()['mass_kg']; r=step(self.g,Stock(target*1.1,0),Weather(gas_conductance_kg_pa_s=1e6,duration_s=86400))
        self.assertAlmostEqual(r['stock']['gas_kg'],target);self.assertLess(r['ambient_gas_exchange_kg'],0)
    def test_gravity_unresolved_not_reclassified(self):
        for vector in (None,(0,0,0),(0,0,1),(1,0,-3)):
            g=Geometry(-1,0,1,vector,288.15); s=Stock(1,2,3,4)
            r=step(g,s,Weather(10));self.assertEqual(r['after']['status'],'unsupported_gravity_geometry');self.assertEqual(r['after']['stock'],r['before']['stock'])
    def test_extreme_g_not_excluded(self):
        g=Geometry(-.01,0,1,(0,0,-100),288.15); r=state(g,Stock(100,50));self.assertEqual(r['status'],'conditional_hydrostatic_trial');self.assertAlmostEqual(r['floor_pressure_pa']-r['rim_pressure_pa'],150*100*G0,places=6)
    def test_planar_mode_gate(self):
        t=PlanarTransfer('water-1','water','into_gaia',100,20,1,'mode')
        for m in ([],[link(direction='out_of_gaia')],[link(nature='environmental_influence')],[link(channel='gas_source_potential')],[link(value=0)],[link(link_id='other')]):
            self.assertEqual(transfer_capacity(t,{'manifestations':m},10),0)
        r=step(self.g,Stock(0,0),Weather(duration_s=100),planar={'manifestations':[link()]},transfers=(t,));self.assertEqual(r['stock']['water_kg'],20);self.assertEqual(r['planar_transfers'][0]['external_after_kg'],0);self.assertAlmostEqual(r['mass_balance_kg']['water'],0,places=10)
    def test_planar_sink_does_not_consume_dry_air(self):
        t=PlanarTransfer('water-1','water','out_of_gaia',100,0,1,'mode')
        r=step(self.g,Stock(100,5),Weather(duration_s=100),planar={'manifestations':[link('out_of_gaia','water_sink_potential')]},transfers=(t,));self.assertEqual(r['stock']['water_kg'],0); self.assertEqual(r['stock']['gas_kg'],100);self.assertEqual(r['planar_transfers'][0]['external_after_kg'],5)
    def test_planar_gas_and_duplicate_pool(self):
        t=PlanarTransfer('water-1','gas','into_gaia',100,50,1,'mode'); p={'manifestations':[link(channel='gas_source_potential')]}
        r=step(self.g,Stock(10,0),Weather(duration_s=10),planar=p,transfers=(t,));self.assertEqual(r['stock']['gas_kg'],30);self.assertEqual(r['mass_balance_kg']['gas'],0)
        with self.assertRaises(ValueError): step(self.g,Stock(10,0),Weather(duration_s=10),planar=p,transfers=(t,t))
    def test_generated_basin(self):
        f=self.gen._cached(self.gen.scales[1],7583,1316);x,y,z=f.center;rim=self.gen.source.sample(x,y)['scenario_surface_km'];g,m=from_generation(self.gen,x,y,0,rim_km=rim,area_m2=1,temperature_k=288.15)
        self.assertAlmostEqual(rim-g.floor_km,13.094861028153037);self.assertGreater(g.vertical_g,3);self.assertIsNone(m['projection']);self.assertIn(f.id,m['anomaly_ids'])
        self.assertEqual(state(g,Stock(None,None))['status'],'unknown_inventory')
        self.assertEqual(state(g,Stock(100000,0))['status'],'conditional_hydrostatic_trial')
    def test_climate_explicit_and_unknown(self):
        m={'legacy_precipitation_v10':1000.,'legacy_precipitation_v11':10.,'legacy_pet_v11':500.}
        a=weather_from_prior(m,'v10',.5,duration_s=100,evaporation_fraction=.5);b=weather_from_prior(m,'v11',.5,duration_s=100)
        self.assertEqual(a.precipitation_mm,500);self.assertEqual(a.evaporation_mm,125);self.assertEqual(b.precipitation_mm,5)
        m['legacy_precipitation_v11']=None;self.assertIsNone(weather_from_prior(m,'v11',1,duration_s=100))
    def test_validations(self):
        with self.assertRaises(ValueError): Stock(-1,0)
        with self.assertRaises(ValueError): Weather(-1)
        with self.assertRaises(ValueError): Geometry(0,-1,1,(0,0,-1),288.15)
        with self.assertRaises(ValueError): PlanarTransfer('a','gas','into_gaia',-1,0,1,'mode')
    def test_actual_generated_water_link(self):
        f=self.gen._cached(self.gen.scales[1],4532,3419); x,y,z=f.center; rim=self.gen.source.sample(x,y)['scenario_surface_km']; g,m=from_generation(self.gen,x,y,0,rim_km=rim,area_m2=1,temperature_k=288.15)
        link_id='proc:a0edbe1f6e05ee64:23062026:macro:35:26:-1'
        t=PlanarTransfer(link_id,'water','into_gaia',500,1000,1,'water_input')
        r=step(g,Stock(100000,0),Weather(duration_s=100),planar=m['planar_at_floor'],transfers=(t,))
        self.assertAlmostEqual(r['stock']['water_kg'],61.43272421177679);self.assertAlmostEqual(r['mass_balance_kg']['water'],0,places=10)
        self.assertEqual(step(g,Stock(100000,0),Weather(duration_s=100),transfers=(t,))['stock']['water_kg'],0)
    def test_material_uses_gas_interface_not_floor(self):
        from hydrometeor import assess_gas_materials
        f=self.gen._cached(self.gen.scales[1],7583,1316);x,y,z=f.center;rim=self.gen.source.sample(x,y)['scenario_surface_km'];g,m=from_generation(self.gen,x,y,0,rim_km=rim,area_m2=1,temperature_k=288.15)
        stock=Stock(100000,1000000);s=state(g,stock);r=assess_gas_materials(self.gen,x,y,0,g,stock)
        self.assertEqual(r['gas_pressure_pa'],s['gas_interface_pressure_pa']);self.assertLess(r['gas_pressure_pa'],s['floor_pressure_pa']);self.assertGreater(r['gas_z_km'],s['water_level_km'])
        self.assertIsNone(assess_gas_materials(self.gen,x,y,0,g,Stock(None,None))['assessment'])
