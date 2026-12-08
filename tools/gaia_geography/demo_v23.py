"""Reproducible sample of procedural priors; not a physical-area survey."""
from collections import Counter
import json
from bramfatura import Bramfatura
from world import World


def main():
    world=World(); b=Bramfatura(world.planar_catalog()); g=world.generation_source()
    count=Counter(); sources=Counter(); modes=Counter(); depth={}; example=None; n=0
    for y in range(10,1065,32):
        for x in range(10,2048,32):
            r=b.at(x+.375,y+.625,0.,0.); ms=r['manifestations']; n+=1; count[len(ms)]+=1
            for m in ms:
                sources[m['source_id']]+=1
                modes.update(e['nature'] for e in m['exchange']['active_modes'])
            if example is None and len({m['source_id'] for m in ms})>=4:
                example=g.sample_volume(x+.375,y+.625,0.,0.,b)
    for z in (-100.,-20.,0.,20.,100.):
        vals=[b.at(x+.375,y+.625,z,0.) for y in range(10,1065,64) for x in range(10,2048,64)]
        depth[str(z)]={'sample_points':len(vals),'active_points':sum(bool(v['manifestations']) for v in vals),'distinct_sources':len({m['source_id'] for v in vals for m in v['manifestations']})}
    result={'status':'trial_regular_map_space_sample_not_area_or_canon','profile_seed':b.seed,'profile_sha256':b.revision,
            'source_profiles':len(b.profiles),'scales':len(b.scales),'points_z0_year0':n,'active_count_histogram':dict(sorted(count.items())),
            'source_occurrences':dict(sorted(sources.items())), 'mode_occurrences':dict(sorted(modes.items())),
            'depth_sample':depth,'example':example}
    print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))

if __name__=='__main__': main()
