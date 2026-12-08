import json
from dataclasses import replace
from planar import trial_system, PlanarSystem, Source, Manifestation
from anomalies import EnvironmentAnomaly
from trial_generation import basin_scenario
from world import LocalPatch
from material_exchange import Transformation, apply

def run():
    p=LocalPatch((0,0),0,1,1,confirmed_dry=True,planar=trial_system())
    rows=[]
    for t in (0.,5.,1199.,1200.,1200.2):
        env=p.sample(0,0,1,t)['environment']
        rows.append({'year':t,'planar':env['planar'],'channels':env['channels_trial_dimensionless']})
    b=basin_scenario(); b.planar=PlanarSystem((Source('trial_crystallization_plane','plane',()),),(Manifestation(EnvironmentAnomaly('plane_crystal',(0,0,-19),(8,8,2),(('crystallization',.7),),('air_crystal',)), 'trial_crystallization_plane'),))
    env=b.sample(0,0,-19)['environment']
    rule=Transformation('air_crystal_trial','atmospheric_material','air_crystal','air_crystal',2000.)
    stock={'atmospheric_material':100.,'air_crystal':0.}
    return {'status':'synthetic_test_not_canon','timeline':rows,'unaffiliated_or_unknown_at_other_location':p.sample(21,0,1,5)['environment']['planar'],'basin_environment':env,'conversion':apply(rule,stock,30.,40000.,env),'original_inventory_unchanged':stock}
if __name__=='__main__': print(json.dumps(run(),ensure_ascii=False,indent=2,allow_nan=False))
