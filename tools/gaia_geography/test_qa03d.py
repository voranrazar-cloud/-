import unittest
from phase_equilibrium import PhaseMixture, Volatility, EnergyAccount, audit_energy
from mixture_reference import Amount, Component


class PhaseAcceptance(unittest.TestCase):
    def setUp(self):
        self.a = Component("volatile", .018)
        self.b = Component("less_volatile", .044)

    def mix(self, pa=5e5, pb=2e4, na=1., nb=1., la=10000., lb=20000.):
        return PhaseMixture((Amount(self.a, na), Amount(self.b, nb)),
                            {"volatile": Volatility(pa, la),
                             "less_volatile": Volatility(pb, lb)})

    def test_two_phase_flash_and_component_balance(self):
        r = self.mix().flash(300., 1e5)
        self.assertEqual(r["status"], "two_phase")
        self.assertGreater(r["vapor_fraction"], 0.)
        self.assertLess(r["vapor_fraction"], 1.)
        for cid in ("volatile", "less_volatile"):
            self.assertAlmostEqual(r["vapor_moles"][cid] + r["liquid_moles"][cid], 1., places=12)
        self.assertTrue(r["phase_equilibrium_solved"])
        self.assertGreater(r["vaporization_energy_required_j"], 0.)

    def test_liquid_only(self):
        r = self.mix(pa=1e3, pb=2e3).flash(300., 1e5)
        self.assertEqual(r["status"], "liquid_only")
        self.assertEqual(r["vapor_fraction"], 0.)
        self.assertEqual(sum(r["vapor_moles"].values()), 0.)

    def test_vapor_only(self):
        r = self.mix(pa=5e5, pb=2e5).flash(300., 1e5)
        self.assertEqual(r["status"], "vapor_only")
        self.assertEqual(r["vapor_fraction"], 1.)
        self.assertEqual(sum(r["liquid_moles"].values()), 0.)

    def test_empty_inventory(self):
        r = PhaseMixture((), {}).flash(300., 1e5)
        self.assertEqual(r["status"], "empty_inventory")

    def test_equal_k_is_underdetermined(self):
        r = self.mix(pa=1e5, pb=1e5).flash(300., 1e5)
        self.assertEqual(r["status"], "phase_split_underdetermined")
        self.assertIsNone(r["vapor_fraction"])

    def test_missing_component_model_rejected(self):
        with self.assertRaises(ValueError):
            PhaseMixture((Amount(self.a, 1.),), {})

    def test_missing_latent_heat_stays_unknown(self):
        r = self.mix(la=None).flash(300., 1e5)
        self.assertIsNone(r["vaporization_energy_required_j"])

    def test_numeric_scope_is_explicit(self):
        r = self.mix(pa=1e308, pb=1e-300).flash(300., 1e-300)
        self.assertEqual(r["status"], "outside_numeric_scope")
        self.assertIsNone(r["vapor_moles"])

    def test_component_fraction_underflow_is_not_empty(self):
        r = self.mix(na=1e308, nb=1e-320).flash(300., 1e5)
        self.assertEqual(r["status"], "outside_numeric_scope")
        self.assertIsNone(r["liquid_moles"])

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            self.mix().flash(0., 1e5)
        with self.assertRaises(ValueError):
            Volatility(float("nan"))
        with self.assertRaises(ValueError):
            Volatility(1e5, -1.)


class EnergyAcceptance(unittest.TestCase):
    def test_physical_transfer(self):
        a, b = EnergyAccount("physical", "J", 10.).transfer(EnergyAccount("physical", "J", 2.), 3.)
        self.assertEqual((a.amount, b.amount), (7., 5.))

    def test_metaphysical_transfer_keeps_own_unit(self):
        a, b = EnergyAccount("ether", "ether-unit", 10.).transfer(EnergyAccount("ether", "ether-unit", 2.), 3.)
        self.assertEqual((a.amount, b.amount), (7., 5.))

    def test_cross_nature_rejected(self):
        with self.assertRaises(ValueError):
            EnergyAccount("physical", "J", 10.).transfer(EnergyAccount("ether", "ether-unit", 0.), 1.)

    def test_audit_separate_domains(self):
        before = (EnergyAccount("physical", "J", 10.), EnergyAccount("ether", "ether-unit", 8.))
        after = (EnergyAccount("physical", "J", 8.), EnergyAccount("ether", "ether-unit", 5.))
        r = audit_energy(before, after, {("physical", "J"): 1.},
                         {("physical", "J"): 3., ("ether", "ether-unit"): 3.})
        self.assertTrue(r["balanced"])
        self.assertEqual(len(r["residual_by_nature_and_unit"]), 2)

    def test_audit_rejects_unbalanced_domain(self):
        with self.assertRaises(ArithmeticError):
            audit_energy((EnergyAccount("physical", "J", 10.),),
                         (EnergyAccount("physical", "J", 8.),))

    def test_invalid_external_flow(self):
        with self.assertRaises(ValueError):
            audit_energy((), (), {("ether", "ether-unit"): -1.})

    def test_unrepresentable_small_flow_is_rejected(self):
        with self.assertRaises(ArithmeticError):
            audit_energy((EnergyAccount("physical", "J", 1e20),),
                         (EnergyAccount("physical", "J", 1e20),),
                         {("physical", "J"): 1.})

    def test_small_account_loss_is_not_hidden_by_large_pool(self):
        before = (EnergyAccount("physical", "J", 1e20), EnergyAccount("physical", "J", 1.))
        after = (EnergyAccount("physical", "J", 1e20),)
        with self.assertRaises(ArithmeticError):
            audit_energy(before, after)
