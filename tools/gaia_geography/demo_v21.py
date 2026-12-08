import json
from dataclasses import replace
from pathlib import Path
from basin import BasinState
from demo_v20 import setup
from history import BasinHistory

def run():
    c,p,r,k=setup()
    d=json.loads((Path(__file__).parent/'data/history_trial_v21.json').read_text())
    # The trial manifestation ceases at year 100; not a new canonical placement.
    p=replace(p,planar=replace(p.planar,manifestations=tuple(replace(m,field=replace(m.field,end_year=d["manifestation_end_year"])) for m in p.planar.manifestations)))
    h=BasinHistory.from_records(d['initial_year'],BasinState(**d['initial']),d['events'])
    return {'status':'synthetic_history_not_canon','epochs':[h.replay(c,p,0,0,t,r,k) for t in d['query_years']]}
if __name__=='__main__': print(json.dumps(run(),ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False))
