import json
from world import World,LocalPatch

def run():
    w=World(); c=w.planar_catalog()
    patch=LocalPatch((0,0),0,1,1,confirmed_dry=True,planar=c.load_placements(w.root/'data/planar_exchange_examples_v19.json'))
    rows=[]
    for x in (9,7,5,3,0,10):
        env=patch.sample(x,0,1)['environment']
        rows.append({'x_km':x,'connections':[{'source_id':r['source_id'],**r['exchange']} for r in env['planar']['manifestations']], 'channels':env['channels_trial_dimensionless'],'mass_transfer_solved':env['mass_transfer_solved']})
    return {'status':'synthetic_local_example_not_canon','samples':rows}
if __name__=='__main__': print(json.dumps(run(),ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False))
