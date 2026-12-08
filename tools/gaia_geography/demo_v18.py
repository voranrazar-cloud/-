import json
from pathlib import Path
from world import World,LocalPatch

def run():
    w=World(); c=w.planar_catalog(); system=c.load_placements(w.root/'data/planar_example_v18.json')
    p=LocalPatch((0,0),0,1,1,confirmed_dry=True,planar=system)
    def q(t,x=0):
        e=p.sample(x,0,1,t)['environment']
        return {'year':t,'local_x_km':x,'channels':e['channels_trial_dimensionless'],'sources':[r['source_id'] for r in e['planar']['manifestations']],'direct_heaven_active':e['planar']['direct_heaven_active']}
    return {'catalog_entries':len(c.entries),'channel_count':len(c.channels),'implementation_counts':{k:sum(v==k for v in c.channels.values()) for k in set(c.channels.values())},'unplaced_manifestations':len(c.compile().manifestations),'examples':[q(1199),q(1200),q(1200.5),q(1200,13)],'status':'synthetic_local_example_not_canon'}
if __name__=='__main__': print(json.dumps(run(),ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False))
