import io, json, math, threading, unittest
from urllib.request import urlopen
from urllib.error import HTTPError
import numpy as np
from PIL import Image
from atlas import Atlas, LAYERS, colors, server, UNKNOWN, json_bytes

class AtlasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.a=Atlas()
    def test_all_layers(self):
        names={p.stem for p in (self.a.world.root/'data').glob('*.npy')}
        self.assertEqual(names,set(LAYERS)-{'source','planar_count','detail_relief'})
        self.assertEqual(len(self.a.metadata()['layers']),23)
    def test_raw_matches_npy(self):
        r=self.a.inspect(100.5,100.5,0,0)
        for k,v in r['raw_fields'].items():
            value=self.a.world.field(k)[100,100].item()
            self.assertEqual(v,value if math.isfinite(value) else None)
    def test_rendered_shape(self):
        for k in ('gravity_g','surface_class','water_pressure_gpa','drainage_basin_id'):
            self.assertEqual(Image.open(io.BytesIO(self.a.base_png(k))).size,(self.a.w,self.a.h))
        self.assertLessEqual(self.a.base_png.cache_info().currsize,3)
    def test_unknown_not_zero(self):
        a=colors(np.array([[np.nan,0.]]),'linear',0,1)
        self.assertEqual(tuple(a[0,0]),UNKNOWN); self.assertNotEqual(tuple(a[0,1]),UNKNOWN)
    def test_seal(self):
        y,x=np.argwhere(self.a.world.field('seal_class')==3)[0];r=self.a.inspect(float(x)+.5,float(y)+.5,0,0)
        self.assertEqual(r['raw_fields']['gravity_g'],100);self.assertEqual(r['point']['anomaly_generation']['scenario_gravity_vector_g'],[0.,0.,-100.])
        y,x=np.argwhere(self.a.world.field('seal_class')==1)[0];r=self.a.inspect(float(x)+.5,float(y)+.5,0,0)
        self.assertIsNone(r['point']['anomaly_generation']['scenario_gravity_vector_g'])
    def test_unknown_stocks(self):
        r=self.a.inspect(100,100,0,0); self.assertIsNone(r['resource_mass_kg']); self.assertIsNone(r['population']); self.assertIsNone(r['facts']['pressure_pa']['value']); self.assertEqual(len(r['ecology']),9); json_bytes(r)
    def test_sample_repeat_and_bounds(self):
        b=(100,100,101,101)
        for k in ('planar_count','detail_relief'):
            a=self.a.sample_layer(k,b,0,0,8);self.assertEqual(a,self.a.sample_layer(k,b,0,0,8));self.assertEqual(Image.open(io.BytesIO(a)).size,(8,8))
        for b in ((-1,0,1,1),(0,0,0,1),(0,0,1,2000)):
            with self.assertRaises(ValueError): self.a.sample_layer('planar_count',b,0,0,8)
    def test_vertical_matches_point(self):
        rows=self.a.vertical(100,100,-10,10,0,3)['samples']; p=self.a.inspect(100,100,0,0)['point']
        self.assertEqual(rows[1]['planar_count'],len(p['bramfatura']['manifestations'])); self.assertEqual(rows[1]['surface_km'],p['anomaly_generation']['scenario_surface_with_anomalies_km']);self.assertIsNone(rows[1]['pressure_pa'])
    def test_invalid_queries(self):
        for p in ((-1,0,0,0),(0,0,float('nan'),0)):
            with self.assertRaises(ValueError): self.a.inspect(*p)
        with self.assertRaises(ValueError): self.a.vertical(0,0,1,1,0)
        with self.assertRaises(ValueError): self.a.sample_layer('planar_count',(0,0,1,1),0,0,65)
    def test_http(self):
        s=server(self.a);t=threading.Thread(target=s.serve_forever,daemon=True);t.start(); base=f'http://127.0.0.1:{s.server_port}'
        try:
            self.assertEqual(s.server_address[0],'127.0.0.1')
            with urlopen(base+'/') as f:self.assertIn(b'api/point',f.read())
            with urlopen(base+'/api/meta') as f:self.assertEqual(json.load(f)['width'],2048)
            with urlopen(base+'/source.webp') as f:self.assertEqual(f.read(),(self.a.world.root/'source.webp').read_bytes())
            with urlopen(base+'/api/point?x=100&y=100&z=0&year=0') as f:self.assertIsNone(json.load(f)['population'])
            with urlopen(base+'/api/sample?id=planar_count&x=0&y=0&X=1&Y=1&n=8') as f:self.assertEqual(f.headers['Content-Type'],'image/png')
            for path,code in (('/api/point?x=-1',400),('/api/layer?id=bad',400),('/data/manifest.json',404)):
                with self.assertRaises(HTTPError) as e:urlopen(base+path)
                self.assertEqual(e.exception.code,code)
        finally:s.shutdown();s.server_close();t.join()
