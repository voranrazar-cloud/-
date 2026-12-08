"""Sparse scenario anomalies conditioned on existing world and planar priors.
Horizontal units remain source-map pixels; z is km. Not physical placements.
"""
from dataclasses import dataclass
from functools import lru_cache
from itertools import product
import hashlib
import json
import math
from pathlib import Path
from typing import TYPE_CHECKING
from anomalies import compact_weight, EnvironmentAnomaly, MATERIALS, evaluate_environment
if TYPE_CHECKING:
    from generation import GenerationSource, Tile
    from bramfatura import Bramfatura


@dataclass(frozen=True)
class Scale:
    id: str
    xy: float
    occupancy: float
    def __post_init__(self):
        if not self.id or not math.isfinite(self.xy) or self.xy <= 0 or not 0 <= self.occupancy <= 1:
            raise ValueError('invalid anomaly scale')


@dataclass(frozen=True)
class Rule:
    id: str
    channels: tuple[str, ...]
    minimum: float
    medium: str
    offset_km: tuple[float, float]
    vertical_radius_km: tuple[float, float]
    effect: str
    magnitude: tuple[float, float]
    def __post_init__(self):
        if not self.id or not self.channels or len(set(self.channels))!=len(self.channels) or not math.isfinite(self.minimum) or self.minimum <= 0:
            raise ValueError('invalid rule')
        if self.medium not in ('any', 'land') or self.effect not in ('relief','gravity_trial','support_unresolved','material_candidate','flux_potential','ecology_potential','thermal_potential','field_potential','topology_potential','mind_potential','time_potential','radiation_potential'):
            raise ValueError('invalid rule semantics')
        for pair in (self.offset_km,self.vertical_radius_km,self.magnitude):
            if len(pair)!=2 or not all(math.isfinite(v) for v in pair) or pair[0]>pair[1]: raise ValueError('invalid range')
        if self.vertical_radius_km[0]<=0 or self.magnitude[0]<0: raise ValueError('invalid magnitude or radius')


@dataclass(frozen=True)
class Feature:
    id: str
    rule: Rule
    center: tuple[float,float,float]
    radii: tuple[float,float,float]
    source_ids: tuple[str,...]
    source_links: tuple[str,...]
    formation_channel: float
    magnitude: float
    delta_g: tuple[float,float,float]
    formation_year: float
    def horizontal_weight(self,x,y):
        return compact_weight((x,y),self.center[:2],self.radii[:2])
    def weight(self,x,y,z):
        return compact_weight((x,y,z),self.center,self.radii)


def evidence(rule:Rule, planar:dict, links:tuple[str,...]|None=None):
    """One link must meet the criterion; weak independent links cannot pool thresholds."""
    out=[]
    for m in planar['manifestations']:
        if links is not None and m['id'] not in links: continue
        v=max((m['channels'].get(k,0.) for k in rule.channels),default=0.)
        if v>=rule.minimum: out.append((m['id'],m['source_id'],v))
    return out


class AnomalyGenerator:
    def __init__(self, source:'GenerationSource', bramfatura:'Bramfatura', path:Path|None=None, seed:int|None=None):
        self.source=source; self.bramfatura=bramfatura
        if bramfatura.shape!=(source.height,source.width): raise ValueError('incompatible shape')
        raw=json.loads((Path(path) if path is not None else source.world.root/'data/anomaly_rules_v24.json').read_text(encoding='utf8'))
        self.seed=raw['seed'] if seed is None else seed
        self.formation_year=raw['formation_year']
        if type(self.seed) is not int or not math.isfinite(self.formation_year): raise ValueError('invalid seed or epoch')
        self.scales=tuple(Scale(**s) for s in raw['scales'])
        self.rules=tuple(Rule(**{**r,**{k:tuple(r[k]) for k in ('channels','offset_km','vertical_radius_km','magnitude')}}) for r in raw['rules'])
        for seq in (self.rules,self.scales):
            if not seq or len({v.id for v in seq})!=len(seq): raise ValueError('duplicate or empty profile')
        if any(c not in bramfatura.catalog.channels for r in self.rules for c in r.channels): raise ValueError('unknown channel')
        base_hashes={}
        for name in ('substrate_km','gravity_g','surface_class','seal_class'):
            with (source.world.root/'data'/f'{name}.npy').open('rb') as f:
                h=hashlib.sha256()
                for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
                base_hashes[name]=h.hexdigest()
        self.revision=hashlib.sha256(json.dumps({'base_hashes':base_hashes,'profile':raw,'seed':self.seed,'bramfatura':bramfatura.revision,'bramfatura_seed':bramfatura.seed,'detail':vars(source.profile),'world_source':source.world.manifest['source_sha256']},sort_keys=True).encode()).hexdigest()
        self._cached=lru_cache(maxsize=4096)(self._candidate)

    def _random(self,scale,i,j,label):
        return int.from_bytes(hashlib.sha256(f'gaia-anomaly-v1:{self.revision}:{scale.id}:{i}:{j}:{label}'.encode()).digest()[:8],'big')/2**64

    def _safe_footprint(self,x,y,rx,ry,require_land):
        # Conservative full-footprint test for physical trial geometry. No clipping seams.
        if x-rx<0 or y-ry<0 or x+rx>=self.source.width or y+ry>=self.source.height: return False
        seal=self.source.world.field('seal_class'); surface=self.source.world.field('surface_class')
        for j in range(math.floor(y-ry),math.floor(y+ry)+1):
            for i in range(math.floor(x-rx),math.floor(x+rx)+1):
                if seal[j,i]!=0 or (require_land and surface[j,i]!=1): return False
        return True

    def _candidate(self,scale:Scale,i:int,j:int)->Feature|None:
        r=lambda label:self._random(scale,i,j,label)
        if r('occupancy')>=scale.occupancy: return None
        x=(i+r('x'))*scale.xy; y=(j+r('y'))*scale.xy
        if not 0<=x<self.source.width or not 0<=y<self.source.height: return None
        base=self.source.sample(x,y)
        s=base['scenario_surface_km']
        if s is None or not math.isfinite(s): return None
        rx=scale.xy*(.28+.58*r('rx')); ry=scale.xy*(.28+.58*r('ry'))
        # One reproducible rule draw per lattice cell; ineligible draws leave empty space.
        rule=self.rules[min(int(r('rule')*len(self.rules)),len(self.rules)-1)]
        if rule.medium=='land' and base['fields']['surface_class']!=1: return None
        if rule.effect in ('relief','gravity_trial') and not self._safe_footprint(x,y,rx,ry,rule.effect=='relief'): return None
        z=s+rule.offset_km[0]+(rule.offset_km[1]-rule.offset_km[0])*r('z')
        rz=rule.vertical_radius_km[0]+(rule.vertical_radius_km[1]-rule.vertical_radius_km[0])*r('rz')
        candidates=evidence(rule,self.bramfatura.at(x,y,z,self.formation_year))
        if not candidates: return None
        strength=rule.magnitude[0]+(rule.magnitude[1]-rule.magnitude[0])*r('magnitude')
        vector=(0.,0.,0.)
        if rule.effect=='gravity_trial':
            u=2*r('axis_z')-1; phi=2*math.pi*r('axis_phi'); h=math.sqrt(max(0.,1-u*u))
            vector=tuple(strength*v for v in (h*math.cos(phi),h*math.sin(phi),u))
        return Feature(f'anomaly:{self.revision[:20]}:{scale.id}:{i}:{j}',rule,(x,y,z),(rx,ry,rz),tuple(sorted({a[1] for a in candidates})),tuple(sorted({a[0] for a in candidates})),max(a[2] for a in candidates),strength,vector,self.formation_year)

    def at(self,x:float,y:float,z:float,year:float)->dict:
        base=self.source.sample_volume(x,y,z,year,self.bramfatura)
        planar=base['bramfatura']; records=[]; relief=[]; grav=[]; checked=0
        for scale in self.scales:
            i,j=math.floor(x/scale.xy),math.floor(y/scale.xy)
            for di,dj in product((-1,0,1),repeat=2):
                checked+=1
                f=self._cached(scale,i+di,j+dj)
                if f is None or year<f.formation_year: continue
                w=f.horizontal_weight(x,y) if f.rule.effect=='relief' else f.weight(x,y,z)
                if w<=0: continue
                current=evidence(f.rule,planar,f.source_links)
                active=bool(current)
                # Geometry may persist after the formative link ends; fields do not.
                applied=f.rule.effect=='relief' or (f.rule.effect=='gravity_trial' and active)
                if f.rule.effect=='relief': relief.append(-f.magnitude*w)
                if f.rule.effect=='gravity_trial' and active:
                    # Smoothly open the physical trial channel above its gate.
                    t=min(1.,max(0.,max(a[2] for a in current)/f.rule.minimum-1.))
                    grav.append(tuple(v*w*t*t*(3-2*t) for v in f.delta_g))
                records.append({'id':f.id,'family':f.rule.id,'effect':f.rule.effect,'center_map_xy_z_km':list(f.center),'radii_map_xy_z_km':list(f.radii),'formation_year':f.formation_year,'formation_sources':list(f.source_ids),'formation_links':list(f.source_links),'formation_channel':f.formation_channel,'weight':w,'current_link_active':active,'current_channel':max((a[2] for a in current),default=0.),'scenario_effect_applied':applied,'status':'persistent_relief_trial' if f.rule.effect=='relief' else 'active_potential' if active else 'inactive_potential'})
        # No geometric replacement of the seal, no automatic confirmation of dry land.
        dz=math.fsum(relief); g=base['gravity_vector_g']
        gravity=None if g is None else [v+math.fsum(a[k] for a in grav) for k,v in enumerate(g)]
        return {**base,'anomaly_generation':{'features':records,'candidates_checked':checked,'profile_sha256':self.revision,'relief_delta_km':dz,'scenario_surface_with_anomalies_km':base['scenario_surface_km']+dz,'scenario_gravity_vector_g':gravity,'material_mass_created_kg':0.,'medium_prior':'solid' if z<=base['scenario_surface_km']+dz and base['fields']['surface_class']==1 and base['fields']['seal_class']!=1 else 'unknown','water_state':'unknown','projection':None,'status':'opt_in_conditioned_scenario_not_canon'}}

    def material_assessment(self,result:dict,*,medium:str|None=None,atmosphere:dict|None=None,pressure_coupling=None,family_materials=None)->dict:
        """Use actual active formative links and local weight, not global summed channels.
        Caller must supply the gas medium and a physically compatible pressure state.
        No mass is manufactured by assessment. Unknown medium stays unknown.
        """
        a=result['anomaly_generation']; p=result['bramfatura']; x,y,z=p['map_xy_z_km']; year=p['year']
        if a['profile_sha256']!=self.revision: raise ValueError('incompatible feature result')
        specs=family_materials if family_materials is not None else {'air_crystal':('air_crystal',),'mineral_reaction':('reinforced_lattice','hot_fluid_precipitate')}
        rules={r.id:r for r in self.rules}
        weights={}; candidates={}
        fields=[]
        for f in a['features']:
            if not f['current_link_active'] or f['family'] not in specs: continue
            for link in (a[0] for a in evidence(rules[f['family']],p,tuple(f['formation_links']))):
                weights[link]=max(weights.get(link,0.),f['weight'])
                candidates.setdefault(link,set()).update(specs[f['family']])
        for m in p['manifestations']:
            link=m['id']
            if link not in weights: continue
            channels=tuple((k,v*weights[link]) for k,v in m['channels'].items())
            fields.append(EnvironmentAnomaly(link,(x,y,z),(1.,1.,1.),channels,tuple(sorted(candidates[link]))))
        chosen=medium if medium is not None else a['medium_prior']
        overrides={}
        if pressure_coupling is not None:
            channels=evaluate_environment(fields,x,y,z,year,chosen,atmosphere)['channels_trial_dimensionless']
            k=pressure_coupling.candidate_id
            overrides[k]={**MATERIALS[k],'min_pressure_pa':pressure_coupling.threshold(channels)}
        env=evaluate_environment(fields,x,y,z,year,chosen,atmosphere,material_rules=overrides)
        if chosen in ('unknown','gas_or_unresolved_liquid'):
            for c in env['material_candidates']:
                c['status']='requirements_unresolved'
        return {**env,'medium':chosen,'pressure_threshold_overrides_pa':{k:v['min_pressure_pa'] for k,v in overrides.items()},'mass_created_kg':0.}

    def tile(self,address:'Tile',z:float,year:float,intervals:int=4)->dict:
        if type(intervals) is not int or not 1<=intervals<=128 or intervals & (intervals-1): raise ValueError('invalid intervals')
        x0,y0,x1,y1=address.bounds(); self.source._anchor(x0,y0); self.source._anchor(x1,y1)
        if x0>=self.source.width or y0>=self.source.height: raise ValueError('tile outside map')
        d=2**address.level*intervals
        return {'address':[address.level,address.x,address.y],'vertices':[[self.at((address.x*intervals+i)/d,(address.y*intervals+j)/d,z,year) for i in range(intervals+1)] for j in range(intervals+1)]}
