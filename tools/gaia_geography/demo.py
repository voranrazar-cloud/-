"""Synthetic local scenarios, NOT placed geography. Run python demo.py."""
import json
from world import LocalPatch,LocalAnomaly,FloatingBody,Atmosphere
p=LocalPatch((0,0),0,3,11,anomalies=(LocalAnomaly('dry_basin',(0,0,0),(34,21,20),surface_delta_km=-12),),confirmed_dry=True)
f=LocalPatch((0,0),0,1,1,anomalies=(LocalAnomaly('field',(0,0,25),(13,13,10),(0,0,2)),),floating_bodies=(FloatingBody('island',(0,0,25),(8,5,1),3),))
print(json.dumps({'status':'synthetic, no geographic placement','basin':p.sample(0,0,-11.99),'basin_rim':p.sample(34,0,.01),'floating_solid':f.sample(0,0,25),'floating_below':f.sample(0,0,23)},ensure_ascii=False,indent=2,allow_nan=False))
