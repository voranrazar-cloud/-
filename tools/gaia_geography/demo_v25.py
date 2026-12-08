"""Reproducible, finite-stock experiments; physical area and all budgets explicit."""
import json
from pathlib import Path
from dataclasses import asdict
from world import World
from hydrometeor import Geometry, Stock, Weather, PlanarTransfer, from_generation, state, step, weather_from_prior, assess_gas_materials

def run():
    gen=World().anomaly_generator()
    def setup(i,j):
        f=gen._cached(gen.scales[1],i,j);x,y,z=f.center
        g,m=from_generation(gen,x,y,0,rim_km=gen.source.sample(x,y)['scenario_surface_km'],area_m2=1,temperature_k=288.15)
        return g,m,x,y
    g,m,x,y=setup(7583,1316)
    stocks={'unknown':Stock(None,None),'dry':Stock(100000,0),'water_1km':Stock(100000,1000000),'water_10km':Stock(100000,10000000)}
    climates={k:step(g,Stock(100000,0,500000,2000),weather_from_prior(m,k,1,duration_s=525*86400,evaporation_fraction=.1,gas_conductance_kg_pa_s=.001)) for k in ('v10','v11')}
    gas=step(g,Stock(100000,0,500000),Weather(duration_s=86400,gas_conductance_kg_pa_s=.001))
    g2,m2,x2,y2=setup(4532,3419)
    t=PlanarTransfer('proc:a0edbe1f6e05ee64:23062026:macro:35:26:-1','water','into_gaia',500,1000,1,'water_input')
    p=step(g2,Stock(100000,0),Weather(duration_s=100),planar=m2['planar_at_floor'],transfers=(t,))
    t2=PlanarTransfer(t.link_id,'water','out_of_gaia',500,p['planar_transfers'][0]['external_after_kg'],1,'water_return')
    back=step(g2,Stock(**p['stock']),Weather(duration_s=100),planar=m2['planar_at_floor'],transfers=(t2,))
    return {'status':'explicit_stock_and_geometry_trials_not_canon','geometry':asdict(g),'generation_context':m,'stock_scenarios':{k:state(g,v) for k,v in stocks.items()},'gas_inflow':gas,'climate_scenarios':climates,'material_assessment':assess_gas_materials(gen,x,y,0,g,stocks['water_1km']),'second_generated_basin':{'geometry':asdict(g2),'generation_context':m2,'planar_in':p,'planar_out':back},'note':'1 m² idealized columns, not physical sizes of basins; 525 Earth days used as illustrative scenario duration, not inferred calendar; 10% PET trial only'}
if __name__=='__main__':
    Path(__file__).with_name('demo_v25_result.json').write_text(json.dumps(run(),ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
