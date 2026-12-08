import json
from dataclasses import replace
from pathlib import Path
from basin import Column, PressureCoupling, BasinState, step
from material_exchange import Transformation
from world import World,LocalPatch,Atmosphere

def setup():
    w=World(); path=w.root/'data/basin_trial_v20.json'; d=json.loads(path.read_text(encoding='utf8'))
    c=Column(**d['column']); p=LocalPatch((0,0),-c.depth_km,c.gravity_g,1,confirmed_dry=True,atmosphere=Atmosphere(temperature_k=c.temperature_k),planar=w.planar_catalog().load_placements(path))
    return c,p,Transformation(**d['transformation']),PressureCoupling(**d['coupling'])

def run():
    c,p,r,coupling=setup(); ref=c.reference(); s=BasinState(100000)
    ordinary=step(c,p,0,0,0,s,r,50000,1e8)
    strong=step(c,p,0,0,0,s,r,50000,1e8,coupling)
    replenished=step(c,p,0,0,0,BasinState(**strong['state']),r,50000,1e8,coupling,incoming_gas_kg=50000)
    full=step(c,p,0,0,0,BasinState(ref['mass_kg']),r,1000,2e6,coupling)
    return {'status':'synthetic_local_example_not_canon','area_m2':c.area_m2,'depth_km':c.depth_km,'gravity_g':c.gravity_g,'outside_reference':ref,'limited_stock_fixed_threshold':ordinary,'limited_stock_planar_threshold':strong,'explicit_replenishment':replenished,'full_reference_stock':full}
if __name__=='__main__': print(json.dumps(run(),ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False))
