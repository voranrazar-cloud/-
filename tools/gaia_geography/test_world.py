import unittest, math, hashlib
from pathlib import Path
import numpy as np
from world import World,LocalPatch,LocalAnomaly,FloatingBody,Atmosphere

class TestWorld(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.w=World()
    def test_source(self): self.assertEqual(hashlib.sha256((self.w.root/'source.webp').read_bytes()).hexdigest(),self.w.manifest['source_sha256'])
    def test_all_land(self): self.assertTrue(np.all(self.w.field('land_lithotype_trial')[self.w.field('surface_class')==1]>0))
    def test_all_water(self): self.assertTrue(np.all(self.w.field('marine_lithotype_trial')[self.w.field('surface_class')!=1]>0))
    def test_archipelago(self):
        m=self.w.field('surface_class')==2
        self.assertTrue(np.all(self.w.field('land_lithotype_trial')[m]>0)); self.assertTrue(np.all(self.w.field('marine_lithotype_trial')[m]>0))
    def test_seal(self):
        s=self.w.field('seal_class'); g=self.w.field('gravity_g'); self.assertEqual(int((s==3).sum()),5); self.assertTrue(np.all(g[s==3]==100)); self.assertTrue(np.all(g[s==2]==10)); y,x=np.argwhere(s==3)[0]; self.assertEqual(self.w.cell(int(x),int(y))['gravity_vector_g'],[0,0,-100]); y,x=np.argwhere(s==1)[0]; self.assertIsNone(self.w.cell(int(x),int(y))['gravity_vector_g'])
    def test_g_zero(self): self.assertAlmostEqual(Atmosphere().sample(100,0)['ideal_pressure_pa'],100000); self.assertIsNone(Atmosphere().sample(100,0)['scale_height_km'])
    def test_basin(self):
        p=LocalPatch((0,0),0,3,1,anomalies=(LocalAnomaly('pit',(0,0,0),(34,34,20),surface_delta_km=-12),),confirmed_dry=True)
        self.assertEqual(p.surface(0,0),-12); self.assertEqual(p.surface(34,0),0); self.assertEqual(p.sample(0,0,-11.99)['medium'],'gas'); self.assertEqual(p.sample(0,0,-12.01)['medium'],'solid'); self.assertGreater(p.sample(0,0,-11.99)['atmosphere']['ideal_pressure_pa'],1e6)
        self.assertLess(p.downhill_acceleration(17,0)[0],0)
    def test_unresolved_water(self): self.assertEqual(LocalPatch((0,0),0,1,1).sample(0,0,1)['medium'],'gas_or_unresolved_liquid')
    def test_floating(self):
        p=LocalPatch((0,0),0,1,1,floating_bodies=(FloatingBody('isle',(0,0,10),(8,8,2),3),)); self.assertEqual(p.sample(0,0,10)['floating_body'],'isle'); self.assertEqual(p.sample(0,0,5)['medium'],'gas_or_unresolved_liquid')
    def test_vector_time_boundary(self):
        a=LocalAnomaly('a',(0,0,10),(5,5,5),(0,0,2),start_year=10,end_year=20); p=LocalPatch((0,0),0,1,1,anomalies=(a,)); self.assertEqual(p.gravity(0,0,10,9),(0,0,-1)); self.assertEqual(p.gravity(0,0,10,10),(0,0,1)); self.assertEqual(p.gravity(5,0,10,10),(0,0,-1)); self.assertEqual(p.gravity(0,0,10,20),(0,0,-1))
    def test_integral(self):
        p=LocalPatch((0,0),0,3,1); self.assertAlmostEqual(p.local_pressure(0,0,-10,0)['log_pressure_pa'],Atmosphere().log_pressure(-10,3)); a=LocalAnomaly('a',(0,0,5),(5,5,5),(0,0,2)); p.anomalies=(a,); self.assertLess(p.local_pressure(0,0,10,0)['log_pressure_pa'],Atmosphere().log_pressure(10,0)); self.assertGreater(p.local_pressure(0,0,10,0)['log_pressure_pa'],Atmosphere().log_pressure(10,3))
    def test_repeat(self):
        p=LocalPatch((0,0),0,1,1); self.assertEqual(p.sample(1,2,-3),p.sample(1,2,-3))
    def test_bounds(self):
        with self.assertRaises(IndexError): self.w.cell(-1,0)
    def test_no_generated_images(self): self.assertEqual([p.name for p in self.w.root.rglob('*') if p.suffix.lower() in ('.png','.jpg','.webp','.jpeg')],['source.webp'])
if __name__=='__main__': unittest.main(verbosity=2)
