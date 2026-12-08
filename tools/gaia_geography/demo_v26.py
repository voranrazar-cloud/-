"""Explicit trials at reproducible planar sites; no confirmed deposits."""
from dataclasses import asdict,replace,is_dataclass
from pathlib import Path
import json
from world import World
from resources import load_profiles, geology_context, form, retention, reverse, form_from_gas
from hydrometeor import Geometry,Stock
from basin import PressureCoupling

def run():
    g=World().anomaly_generator(); profiles=load_profiles()
    f=g._cached(g.scales[1],2929,424); context=geology_context(g,*f.center,0)
    p=profiles['reinforced_lattice']; args=dict(deposit_id='trial-solid-1',origin=f.id,location='formation_site',year=0)
    formed=form(p,100,80,100000,context['assessment'],**args); moved=formed['deposit'].move('outside_influence_trial')
    persistent=replace(p,stability='persistent'); conditional=replace(p,stability='conditional',retention_channel='structural_reinforcement',retention_minimum=.4,reverse_energy_j_per_kg=1000)
    c=g._cached(g.scales[0],44371,14772); x,y,z=c.center
    geometry=Geometry(z,z+20,1,(0.,0.,-3.),288.15)
    gas=form_from_gas(g,c.center,0,geometry,Stock(1e6,0),profiles['air_crystal'],1e9,1e12,deposit_id='trial-gas-1',origin=c.id,location='external_test_column',coupling=PressureCoupling('air_crystal','crystallization',1e6,.5))
    return {'status':'trial_explicit_stocks_not_canon','solid_context':context,'solid_formation':formed,'moved':moved,'unknown_stability':retention(p,moved,{'structural_reinforcement':0}),'persistent_trial':retention(persistent,moved,{}),'conditional_trial':reverse(conditional,moved,{'structural_reinforcement':0},100,12000),'gas_context_note':'column explicitly supplied at generated planar sample; no claim about local terrain/water or physical area; deposit extracted outside column','gas_geometry':geometry,'gas_formation':gas}
if __name__=='__main__':
    Path(__file__).with_name('demo_v26_result.json').write_text(json.dumps(run(),default=asdict,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
