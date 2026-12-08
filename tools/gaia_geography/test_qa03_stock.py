"""Regression cases for previously silent inventory errors."""
import math
import unittest
from stock_math import transfer, rate_bound, debit_energy
from material_exchange import Transformation, apply
from hydrometeor import Geometry, Stock, Weather, PlanarTransfer, step, transfer_capacity
from resources import Profile, Deposit, reverse
from basin import BasinState
from history import BasinHistory, BasinEvent
from demo_v20 import setup
from test_v25 import link

class StockAcceptance(unittest.TestCase):
    def test_transfer_both_sides(self):
        self.assertEqual(transfer(10.,2.,3.),(7.,5.))
        for a,b in ((1e20,0.),(1.,1e20)):
            with self.assertRaises(ArithmeticError): transfer(a,b,1.)
        with self.assertRaises(ArithmeticError): transfer(1e308,1e308,1e308)
    def test_energy_debit(self):
        self.assertEqual(debit_energy(10.,3.),7.)
        with self.assertRaises(ArithmeticError): debit_energy(1e20,1.)
        rule=Transformation('r','a','b','c',1.)
        env={'material_candidates':[{'id':'c','status':'candidate_requirements_met'}]}
        with self.assertRaises(ArithmeticError): apply(rule,{'a':1.},1.,1e20,env)
    def test_rate_zero_and_extremes(self):
        self.assertEqual(rate_bound(1e308,1e308,0.),0.)
        self.assertTrue(math.isclose(rate_bound(1e308,1e308,1e-308),1e308,rel_tol=1e-15))
        self.assertTrue(math.isclose(rate_bound(1e-308,1e-308,1e308),1e-308,rel_tol=1e-15))
        self.assertTrue(math.isinf(rate_bound(1e308,1e308)))
        p=PlanarTransfer('water-1','gas','into_gaia',1,10,1e308,'mode')
        self.assertEqual(transfer_capacity(p,{'manifestations':[link(channel='gas_source_potential',value=1e308)]},0),0.)
    def test_planar_source_and_sink_precision(self):
        g=Geometry(-20,0,1,(0.,0.,-3.),288.15)
        for direction,channel,local,external in [('into_gaia','gas_source_potential',0.,1e20),('out_of_gaia','gas_sink_potential',1.,1e20)]:
            s=Stock(local,0); p=PlanarTransfer('water-1','gas',direction,1,external,1,'mode')
            with self.assertRaises(ArithmeticError): step(g,s,Weather(duration_s=1),planar={'manifestations':[link(direction=direction,channel=channel)]},transfers=(p,))
            self.assertEqual(s.gas_kg,local)
    def test_weather_precision(self):
        g=Geometry(-20,0,1,(0.,0.,-3.),288.15)
        with self.assertRaises(ArithmeticError): step(g,Stock(0.,0.,atmospheric_water_kg=1e20),Weather(precipitation_mm=1.))
        with self.assertRaises(ArithmeticError): step(g,Stock(0.,1.,atmospheric_water_kg=1e20),Weather(evaporation_mm=1.))
        with self.assertRaises(ArithmeticError): step(g,Stock(1.,g.capacity,ambient_gas_kg=1e20),Weather())
    def test_resource_reversal_precision(self):
        p=Profile('air_crystal','dry_gas',0,'conditional','x',1,0)
        d=Deposit('a','air_crystal','dry_gas',1e20,'o','l',0)
        with self.assertRaises(ArithmeticError): reverse(p,d,{'x':0},1,0)
        self.assertEqual(d.mass_kg,1e20)
    def test_history_incoming_precision(self):
        c,p,r,k=setup(); h=BasinHistory(0,BasinState(1e20),(BasinEvent('e',1,incoming_gas_kg=1),))
        with self.assertRaisesRegex(ArithmeticError,'precision'): h.replay(c,p,0,0,1,r,k)
        self.assertEqual(h.initial.gas_kg,1e20)
