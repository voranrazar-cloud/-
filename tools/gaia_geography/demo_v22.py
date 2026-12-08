"""Inspect neighboring tiles without generating or saving images."""
import json, time
import numpy as np
from world import World
from generation import Tile

def main():
    w=World(); s=w.generation_source(); m=(w.field('surface_class')==1)&(w.field('seal_class')==0)
    y,x=map(int,np.argwhere(m[:-1,:-1]&m[1:,:-1]&m[:-1,1:]&m[1:,1:])[0]); a=Tile(0,x,y); b=Tile(0,x+1,y)
    p=s.tile(a,8); q=s.tile(b,8); child=s.tile(a.children()[0],4)
    result={'status':'trial_map_space_not_physical_projection','tiles':[p['address'],q['address']],
            'shared_boundary_identical': [r[-1] for r in p['vertices']]==[r[0] for r in q['vertices']],
            'parent_child_identical': child['vertices']==[r[:5] for r in p['vertices'][:5]],
            'sample':s.sample(x+.23,y+.72),'source_shape':w.manifest['shape_yx'],
            'source_cells':int(m.size),'visible_land_cells':int((w.field('surface_class')==1).sum()),
            'archipelago_unresolved_cells':int((w.field('surface_class')==2).sum()),
            'water_or_unresolved_cells':int((w.field('surface_class')==0).sum())}
    print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
if __name__=='__main__':main()
