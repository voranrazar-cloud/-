"""Sparse local planar manifestations. Affiliations are metadata, not causal rules.
Time is in relative world years, positions in local kilometres. No canon placement.
"""
from dataclasses import dataclass, replace
from typing import Literal, Optional
from anomalies import EnvironmentAnomaly
from planar_exchange import ExchangeProfile, parse_profile
import math

SourceKind = Literal['heaven','plane','other']

@dataclass(frozen=True)
class Source:
    id: str
    kind: SourceKind
    affiliations: Optional[tuple[str,...]]=None # None unknown, () no registered affiliations
    status: str='trial'
    def __post_init__(self):
        if not self.id or self.kind not in ('heaven','plane','other'):
            raise ValueError('invalid source')
        if self.affiliations is not None and (self.id in self.affiliations or len(set(self.affiliations))!=len(self.affiliations)):
            raise ValueError('invalid affiliation list')

@dataclass(frozen=True)
class Period:
    period_years: float
    active_years: float
    origin_year: float=0.
    def __post_init__(self):
        if not all(math.isfinite(x) for x in (self.period_years,self.active_years,self.origin_year)) or not 0<self.active_years<=self.period_years:
            raise ValueError('invalid period')
    def active(self,year:float)->bool:
        return (year-self.origin_year)%self.period_years<self.active_years

@dataclass(frozen=True)
class Manifestation:
    field: EnvironmentAnomaly
    source_id: str
    period: Optional[Period]=None
    exchange: Optional[ExchangeProfile]=None
    def __post_init__(self):
        if not self.field.id or not self.source_id or any(v is not None and not math.isfinite(v) for v in (self.field.start_year,self.field.end_year)):
            raise ValueError('invalid manifestation')
        if len({k for k,_ in self.field.channels})!=len(self.field.channels):
            raise ValueError('duplicate channel')
    def active(self,x:float,y:float,z:float,year:float)->bool:
        return (self.period is None or self.period.active(year)) and self.field.weight(x,y,z,year)>0

@dataclass(frozen=True)
class PlanarSystem:
    sources: tuple[Source,...]=()
    manifestations: tuple[Manifestation,...]=()
    def __post_init__(self):
        known={s.id for s in self.sources}
        if len(known)!=len(self.sources) or len({m.field.id for m in self.manifestations})!=len(self.manifestations):
            raise ValueError('duplicate identifier')
        if any(a not in known for s in self.sources for a in (s.affiliations or ())):
            raise ValueError('unknown affiliation target; register a placeholder source')
        if any(m.source_id not in known for m in self.manifestations):
            raise ValueError('unknown manifestation source')
    def at(self,x:float,y:float,z:float,year:float)->tuple[tuple[EnvironmentAnomaly,...],dict]:
        if not all(math.isfinite(v) for v in (x,y,z,year)):
            raise ValueError('nonfinite query')
        known={s.id:s for s in self.sources}; fields=[]; records=[]
        for m in self.manifestations:
            if not m.active(x,y,z,year): continue
            s=known[m.source_id]; f=m.field; weight=f.weight(x,y,z,year)
            exchange=None
            if m.exchange is not None:
                channels,exchange=m.exchange.evaluate(weight,f.channels)
                if exchange['intensity']==0: continue
                f=replace(f,channels=channels)
            fields.append(replace(f,source=s.id))
            records.append({'id':f.id,'source_id':s.id,'source_kind':s.kind,'affiliations':s.affiliations,'source_status':s.status,'weight':weight,'channels':{k:v*weight for k,v in f.channels},'temporal_mode':'periodic' if m.period else ('bounded' if f.start_year is not None or f.end_year is not None else 'persistent')})
            if exchange is not None: records[-1]['exchange']=exchange
        return tuple(fields),{'manifestations':records,'direct_heaven_active':any(r['source_kind']=='heaven' for r in records),'affiliation_implies_effect':False,'status':'local_manifestation_scenario'}

def load_system(path)->PlanarSystem:
    """Read explicit, editable sources and fields from JSON. No implicit placement."""
    import json
    from pathlib import Path
    d=json.loads(Path(path).read_text(encoding='utf8'))
    sources=tuple(Source(s['id'],s['kind'],None if s.get('affiliations') is None else tuple(s['affiliations']),s.get('status','trial')) for s in d['sources'])
    manifestations=[]
    for m in d['manifestations']:
        f=m['field']; f=EnvironmentAnomaly(f['id'],tuple(f['center_km']),tuple(f['radii_km']),tuple((k,v) for k,v in f.get('channels',())),tuple(f.get('material_candidates',())),f.get('source','procedural_trial'),f.get('start_year'),f.get('end_year'))
        manifestations.append(Manifestation(f,m['source_id'],Period(**m['period']) if m.get('period') is not None else None,parse_profile(m.get('exchange'))))
    return PlanarSystem(sources,tuple(manifestations))

def trial_system()->PlanarSystem:
    from pathlib import Path
    return load_system(Path(__file__).resolve().parent/'data/planar_trial_registry.json')
