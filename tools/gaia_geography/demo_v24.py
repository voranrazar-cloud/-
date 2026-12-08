"""Reproducible sample of candidate lattice cells, not area or prevalence."""
from collections import Counter
import json
from pathlib import Path
import random
from world import World
from basin import Column, PressureCoupling


def run():
    g=World().anomaly_generator(); rng=random.Random(24); counts=Counter(); tested=0
    for s in g.scales:
        seen=set()
        while len(seen)<6000:
            i=rng.randrange(int(g.source.width/s.xy)); j=rng.randrange(int(g.source.height/s.xy))
            if (i,j) in seen: continue
            seen.add((i,j)); tested+=1; f=g._cached(s,i,j)
            if f: counts[f.rule.id]+=1
    basin=g._cached(g.scales[1],7583,1316); crystal=g._cached(g.scales[0],44371,14772); gravity=g._cached(g.scales[0],20045,32082)
    def sample(f):
        r=g.at(*f.center,0)
        return {'map_xy_z_km':list(f.center),'base_surface_km':r['scenario_surface_km'],'base_gravity_g':r['fields']['gravity_g'],'base_surface_class':r['fields']['surface_class'],'base_vector_g':r['gravity_vector_g'],**r['anomaly_generation']}
    r=g.at(*crystal.center,0); col=Column(20,3,1); couple=PressureCoupling('air_crystal','crystallization',1e6,.5)
    def assess(m):
        atm=col.state(m)
        return {'explicit_column':atm,'assessment':g.material_assessment(r,medium='gas',atmosphere={'temperature_k':col.temperature_k,'fluid_reference':{'pressure_pa':atm['bottom_pressure_pa']}},pressure_coupling=couple)}
    return {'status':'trial_lattice_counts_not_area; no canonical placements','candidate_cells_sampled':tested,'accepted':sum(counts.values()),'counts_by_family':dict(sorted(counts.items())), 'family_count':len(counts),'high_gravity_basin':sample(basin),'vector_distortion':sample(gravity),'crystal_feature':sample(crystal),'crystal_without_confirmed_medium':g.material_assessment(r),'external_column_trial_not_local_pressure_prediction':{'empty':assess(0),'supplied_gas':assess(1e6)},'candidate_cache_max':g._cached.cache_info().maxsize}

if __name__=='__main__':
    Path(__file__).with_name('demo_v24_result.json').write_text(json.dumps(run(),ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
