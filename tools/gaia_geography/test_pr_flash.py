import unittest
from pr_mixture import PRComponent, PengRobinsonMixture
from pr_flash import flash

class FlashTests(unittest.TestCase):
    def setUp(self):
        self.model=PengRobinsonMixture((PRComponent("m",190.564,4599200.,.01142),
            PRComponent("e",305.322,4872200.,.0995),PRComponent("n",126.192,3395800.,.0372)),
            {("m","e"):-.0059,("m","n"):.0289,("e","n"):.0533})
        self.feed={"m":.965,"e":.018,"n":.017}
    def test_published_ternary_reference(self):
        r=flash(self.model,110.,1e5,self.feed)
        self.assertEqual(r["status"],"two_phase_screened")
        self.assertAlmostEqual(r["vapor_fraction"],.0890,delta=.003)
        for i,v in zip(("m","e","n"),(.8688,.000025765,.13115)):
            self.assertAlmostEqual(r["vapor_composition"][i],v,delta=.002)
        for i,v in zip(("m","e","n"),(.9744,.01975,.00584)):
            self.assertAlmostEqual(r["liquid_composition"][i],v,delta=.002)
        self.assertLess(r["max_log_fugacity_residual"],1e-9)
        self.assertLess(r["delta_gibbs_rt"],0)
        for i,n in self.feed.items():
            self.assertAlmostEqual(r["liquid_moles"][i]+r["vapor_moles"][i],n,delta=n*1e-9)
    def test_scale_invariance(self):
        a=flash(self.model,110.,1e5,self.feed)
        b=flash(self.model,110.,1e5,{i:v*1e100 for i,v in self.feed.items()})
        self.assertTrue(a["phase_equilibrium_solved"] and b["phase_equilibrium_solved"])
        self.assertAlmostEqual(a["vapor_fraction"],b["vapor_fraction"],places=9)
    def test_hot_homogeneous(self):
        r=flash(self.model,350.,1e5,self.feed)
        self.assertEqual(r["status"],"homogeneous_screened_candidate")
        self.assertFalse(r["global_stability_proven"])
    def test_zero_species(self):
        r=flash(self.model,350.,1e5,{"m":.8,"e":0.,"n":.2})
        self.assertEqual(r["homogeneous_moles"]["e"],0.)
    def test_trace_underflow(self):
        r=flash(self.model,110.,1e5,{"m":1e308,"e":1e-320,"n":0.})
        self.assertEqual(r["status"],"outside_numeric_scope")
    def test_empty(self):
        self.assertEqual(flash(self.model,110.,1e5,dict.fromkeys(self.feed,0.))["status"],"empty_inventory")
    def test_pure_no_arbitrary_fraction(self):
        r=flash(self.model,190.564,4599200.,{"m":1.,"e":0.,"n":0.})
        self.assertIsNone(r["vapor_fraction"])
    def test_iteration_limit(self):
        r=flash(self.model,110.,1e5,self.feed,max_iterations=1)
        self.assertFalse(r["phase_equilibrium_solved"])
    def test_invalid(self):
        with self.assertRaises(ValueError): flash(self.model,110.,1e5,{"m":1.})
