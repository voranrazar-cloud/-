"""Generated conditions with deliberately explicit ecological resource scenarios."""
from dataclasses import asdict
import json
from pathlib import Path
from world import World
from hydrometeor import from_generation, Stock
from ecology import load_profiles, generated_facts, basin_facts, assess, Budget, community_budget, deposit_rate, finite_reserve_rate

def run():
    g=World().anomaly_generator(); profiles=load_profiles()
    feature=g._cached(g.scales[1],7583,1316); x,y,_=feature.center
    geometry,meta=from_generation(g,x,y,0,rim_km=g.source.sample(x,y)['scenario_surface_km'],area_m2=1,temperature_k=288.15)
    stocks={'unknown':Stock(None,None),'dry':Stock(100000,0),'wet':Stock(100000,1000000)}
    budgets=(Budget('accessible_gas_rate','kg/s',.02,'explicit hypothetical replenishment'),Budget('usable_energy_rate','J/s',600,'explicit hypothetical power'))
    scenarios={}
    for key,stock in stocks.items():
        facts=basin_facts(g,x,y,0,geometry,stock,'floor')
        scenarios[key]={'facts':{k:asdict(v) for k,v in facts.items()},'assessments':{p.id:assess(p,facts,budgets) for p in profiles.values()}}
    solid=g._cached(g.scales[1],2929,424)
    f=generated_facts(g,*solid.center,0)
    mineral=assess(profiles['mineral_trial'],f,(Budget('accessible_mineral_rate','kg/s',.002,'explicit hypothetical feed'),Budget('usable_energy_rate','J/s',600,'explicit hypothetical power')))
    community=community_budget(profiles,{'dense_atmosphere_trial':6,'mineral_trial':3},budgets+(Budget('accessible_mineral_rate','kg/s',.002,'explicit hypothetical feed'),))
    from demo_v26 import run as material_trial
    deposit=material_trial()['solid_formation']['deposit']
    reserve=deposit_rate(deposit,deposit.location,'accessible_mineral_rate',.5,10000.)
    gas_reserve=finite_reserve_rate('accessible_gas_rate',stocks['dry'].gas_kg,.01,100000.,'v25 explicit gas stock')
    return {'finite_resource_trials':{'actual_formed_deposit':asdict(deposit),'deposit_budget':asdict(reserve),'gas_budget':asdict(gas_reserve)},'status':'trial_profiles_not_species_or_population','basin_geometry':asdict(geometry),'basin_scenarios':scenarios,'mineral_site':{'map_xy_z_km':solid.center,'assessment':mineral},'shared_budget_trial':community,'note':'shared budget check is hypothetical co-location, not assertion the two generated sites share resources; phase, chemistry, ether densities and actual access unresolved'}

if __name__=='__main__':
    Path(__file__).with_name('demo_v27_result.json').write_text(json.dumps(run(),ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
