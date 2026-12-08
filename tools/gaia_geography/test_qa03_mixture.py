import math
import unittest
from thermodynamics import R
from mixture_reference import Amount, Component, EnergyReservoir, IdealMixture

class MixtureReferenceAcceptance(unittest.TestCase):
    def setUp(self):
        self.light=Component('light',.002,20.)
        self.heavy=Component('heavy',.04,30.)
        self.m=IdealMixture((Amount(self.light,2.),Amount(self.heavy,3.)))
    def test_partial_pressure_mass(self):
        s=self.m.state(300.,2.)
        self.assertAlmostEqual(s['pressure_pa'],5*R*300/2)
        self.assertAlmostEqual(s['partial_pressures_pa']['light'],R*300)
        self.assertAlmostEqual(s['density_kg_m3'],(.004+.12)/2)
        self.assertFalse(s['phase_equilibrium_solved'])
    def test_empty_inventory(self):
        s=IdealMixture(()).state(300.,1.)
        self.assertEqual(s['pressure_pa'],0.); self.assertEqual(s['density_kg_m3'],0.)
    def test_validation(self):
        with self.assertRaises(ValueError): IdealMixture((Amount(self.light,1.),Amount(self.light,2.)))
        with self.assertRaises(ValueError): Amount(self.heavy,-1.)
        with self.assertRaises(ValueError): self.m.state(0.,1.)
        with self.assertRaises(ValueError): self.m.diffusive_column(300.,{'light':100.},0.)
    def test_zero_gravity_identity(self):
        r=self.m.diffusive_column(300.,{'light':400.,'heavy':600.},0.)
        self.assertEqual(r['partial_pressures_pa'],{'light':400.,'heavy':600.})
        self.assertFalse(r['inventory_solved'])
    def test_gravity_separation_and_reversal(self):
        ref={'light':100.,'heavy':100.}
        for work in (10000.,-10000.):
            r=self.m.diffusive_column(300.,ref,work)['partial_pressures_pa']
            self.assertAlmostEqual(r['heavy']/r['light'],math.exp(.038*work/(R*300)))
            back=self.m.diffusive_column(300.,r,-work)['partial_pressures_pa']
            for k in ref: self.assertAlmostEqual(back[k],ref[k])
    def test_extreme_scope_no_fake_zero(self):
        for work in (1e100,-1e100):
            r=self.m.diffusive_column(300.,{'light':100.,'heavy':100.},work)
            self.assertEqual(r['status'],'outside_numeric_scope'); self.assertIsNone(r['pressure_pa'])
        r=self.m.diffusive_column(300.,{'light':0.,'heavy':100.},0.)
        self.assertEqual(r['partial_pressures_pa']['light'],0.)
    def test_explicit_heat_capacity(self):
        self.assertEqual(self.m.energy_change(300.,310.),1300.)
        self.assertEqual(self.m.energy_change(310.,300.),-1300.)
        q=IdealMixture((Amount(Component('unknown',.02),1.),))
        self.assertIsNone(q.energy_change(300.,310.)); self.assertEqual(q.energy_change(300.,300.),0.)
    def test_energy_type_separation(self):
        p=EnergyReservoir('physical','J',10.)
        e=EnergyReservoir('ether','explicit_trial_unit',2.)
        with self.assertRaises(ValueError): p.transfer_to(e,1.)
        a,b=p.transfer_to(EnergyReservoir('physical','J',2.),3.)
        self.assertEqual((a.amount,b.amount),(7.,5.)); self.assertEqual(p.amount,10.)
    def test_energy_precision(self):
        with self.assertRaises(ArithmeticError): EnergyReservoir('physical','J',1e20).transfer_to(EnergyReservoir('physical','J',0.),1.)
