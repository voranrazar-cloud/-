"""Synthetic scenarios and one reproducible opt-in trial patch. No canon changes."""
import json
from dataclasses import asdict
import numpy as np
from world import World,Atmosphere
from trial_generation import basin_scenario

def main():
    out={'status':'all examples are trials, not placed canon','columns':[],'basins':[]}
    for t in (-50,150):
        for g,d in ((3,12),(10,20)):
            a=Atmosphere(temperature_k=t+273.15).sample(-d,g)
            out['columns'].append({'temperature_c':t,'gravity_g':g,'depth_km':d,'fluid_reference':a['fluid_reference'],'ideal_pressure_pa_legacy_diagnostic':a['ideal_pressure_pa']})
        p=basin_scenario(temperature_c=t)
        out['basins'].append({'temperature_c':t,'gas_sample':p.sample(0,0,-19),'rock_sample':p.sample(0,0,-21),'rim_sample':p.sample(34,0,0.01)})
    w=World(); y,x=map(int,np.argwhere((w.field('surface_class')==1)&(w.field('seal_class')==0))[10000]); p=w.trial_patch(x,y,count=16)
    out['trial_patch']={'anchor_xy':[x,y],'seed':p.seed,'geometry':[asdict(a) for a in p.anomalies],'bodies':[asdict(a) for a in p.floating_bodies],'environment':[asdict(a) for a in p.environment_anomalies]}
    print(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False))
if __name__=='__main__': main()
