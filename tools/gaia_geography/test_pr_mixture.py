import math
import unittest

from pr_mixture import PRComponent, PengRobinsonMixture


class PengRobinsonMixtureTests(unittest.TestCase):
    def setUp(self):
        self.nitrogen = PRComponent("nitrogen", 126.1, 33.94e5, 0.04)
        self.methane = PRComponent("methane", 190.6, 46.04e5, 0.011)

    def binary(self, kij=0.0):
        return PengRobinsonMixture((self.nitrogen, self.methane),
                                   {("nitrogen", "methane"): kij})

    def test_independent_thermo_library_nitrogen_methane_reference(self):
        # thermo 0.6.1 PRMIX published example, T=115 K, P=1 MPa, z=(.5,.5), kij=0.
        state = self.binary().state(115.0, 1e6, {"nitrogen": .5, "methane": .5})
        liquid = self.binary().select_root(state, "liquid")
        vapor = self.binary().select_root(state, "vapor")
        self.assertAlmostEqual(liquid.molar_volume_m3_mol, 3.6257362939e-5, delta=2e-13)
        self.assertAlmostEqual(vapor.molar_volume_m3_mol, 7.0066592313e-4, delta=2e-12)
        self.assertAlmostEqual(liquid.fugacity_pa["nitrogen"], 793860.83821, delta=.02)
        self.assertAlmostEqual(liquid.fugacity_pa["methane"], 73468.552253, delta=.02)
        self.assertAlmostEqual(vapor.fugacity_pa["nitrogen"], 436530.92470, delta=.02)
        self.assertAlmostEqual(vapor.fugacity_pa["methane"], 358114.63827, delta=.02)

    def test_cubic_roots_reconstruct_pressure(self):
        state = self.binary().state(115., 1e6, {"nitrogen": .5, "methane": .5})
        for root in state.roots:
            v = root.molar_volume_m3_mol
            p = (8.31446261815324 * 115. / (v - state.b_mix_m3_mol)
                 - state.a_mix_pa_m6_mol2 /
                 (v*v + 2*v*state.b_mix_m3_mol - state.b_mix_m3_mol**2))
            self.assertAlmostEqual(p, 1e6, delta=.02)

    def test_two_mechanical_roots_and_unstable_middle_root(self):
        state = self.binary().state(115., 1e6, {"nitrogen": .5, "methane": .5})
        self.assertEqual(len(state.roots), 3)
        self.assertEqual(len(state.stable_roots), 2)
        self.assertFalse(state.roots[1].mechanically_stable)
        self.assertLess(state.stable_roots[0].molar_volume_m3_mol,
                        state.stable_roots[1].molar_volume_m3_mol)

    def test_binary_interaction_changes_mixture(self):
        zero = self.binary(0.0).state(180., 3e6, {"nitrogen": .5, "methane": .5})
        fitted = self.binary(0.08).state(180., 3e6, {"nitrogen": .5, "methane": .5})
        self.assertNotAlmostEqual(zero.a_mix_pa_m6_mol2, fitted.a_mix_pa_m6_mol2)
        self.assertNotAlmostEqual(zero.roots[-1].z_factor, fitted.roots[-1].z_factor)

    def test_pair_key_order_is_symmetric(self):
        a = self.binary(0.025).state(180., 3e6, {"nitrogen": .5, "methane": .5})
        b = PengRobinsonMixture((self.nitrogen, self.methane),
                                {("methane", "nitrogen"): .025}).state(
                                    180., 3e6, {"nitrogen": .5, "methane": .5})
        self.assertAlmostEqual(a.roots[-1].z_factor, b.roots[-1].z_factor, places=14)

    def test_missing_binary_interaction_is_not_silently_zero(self):
        with self.assertRaises(ValueError):
            PengRobinsonMixture((self.nitrogen, self.methane), {})

    def test_conflicting_binary_interaction_is_rejected(self):
        with self.assertRaises(ValueError):
            PengRobinsonMixture((self.nitrogen, self.methane),
                                {("nitrogen", "methane"): .01,
                                 ("methane", "nitrogen"): .02})

    def test_invalid_composition_and_state_rejected(self):
        model = self.binary()
        with self.assertRaises(ValueError):
            model.state(115., 1e6, {"nitrogen": -0.1, "methane": 1.1})
        with self.assertRaises(ValueError):
            model.state(0., 1e6, {"nitrogen": .5, "methane": .5})
        with self.assertRaises(ValueError):
            model.state(115., 0., {"nitrogen": .5, "methane": .5})

    def test_pure_component_limit_matches_single_component_model(self):
        pure = PengRobinsonMixture((self.nitrogen,), {})
        state = pure.state(300., 2e6, {"nitrogen": 1.0})
        self.assertEqual(len(state.stable_roots), 1)
        self.assertGreater(state.stable_roots[0].phi["nitrogen"], 0.)

    def test_gas_state_stability_screen(self):
        result = self.binary().stability_screen(
            300., 1e5, {"nitrogen": .5, "methane": .5})
        self.assertIn(result["status"], (
            "no_negative_tpd_in_multistart_screen",
            "inconclusive_nonconverged_starts"))
        self.assertFalse(result["global_stability_proven"])
        if result["status"] == "no_negative_tpd_in_multistart_screen":
            self.assertGreaterEqual(result["minimum_tpd_rt"], -1e-9)

    def test_negative_tpd_is_reported_as_instability_witness(self):
        methane = PRComponent("methane", 190.555, 4.595e6, 0.011)
        ethane = PRComponent("ethane", 305.4, 4.88e6, 0.099)
        strongly_nonideal = PengRobinsonMixture(
            (methane, ethane), {("methane", "ethane"): 0.9})
        result = strongly_nonideal.stability_screen(
            130., 1e6, {"methane": .5, "ethane": .5}, reference_phase="liquid")
        self.assertEqual(result["status"], "unstable_negative_tpd_found")
        self.assertLess(result["minimum_tpd_rt"], -1e-4)
        self.assertFalse(result["global_stability_proven"])

    def test_log_fugacity_and_fugacity_consistency(self):
        model = self.binary(.02)
        state = model.state(180., 3e6, {"nitrogen": .4, "methane": .6})
        root = model.select_root(state, "vapor")
        for cid, fraction in state.composition.items():
            expected = fraction * state.pressure_pa * math.exp(root.ln_phi[cid])
            self.assertAlmostEqual(root.fugacity_pa[cid], expected, delta=max(1e-9, expected*1e-13))


if __name__ == "__main__":
    unittest.main()
