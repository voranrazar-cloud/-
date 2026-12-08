"""Editable source catalog, distinct from placed manifestations and physical consumers."""
from dataclasses import dataclass
from pathlib import Path
import json, math
from typing import Optional
from planar import Source, SourceKind, Period, Manifestation, PlanarSystem
from anomalies import EnvironmentAnomaly, MATERIALS
from planar_exchange import ExchangeProfile, parse_profile

@dataclass(frozen=True)
class Entry:
    id: str
    name_ru: str
    group: str
    kind: SourceKind
    status: str
    gaia_connection: str
    affiliations: Optional[tuple[str,...]]
    parent_plane: Optional[str]
    example_channels: tuple[str,...]
    note: str

@dataclass(frozen=True)
class Placement:
    id: str
    source_id: str
    center_km: tuple[float,float,float]
    radii_km: tuple[float,float,float]
    channels: tuple[tuple[str,float],...]
    material_candidates: tuple[str,...]=()
    start_year: Optional[float]=None
    end_year: Optional[float]=None
    period: Optional[Period]=None
    exchange: Optional[ExchangeProfile]=None

class Catalog:
    def __init__(self,path=None):
        path=Path(path) if path is not None else Path(__file__).resolve().parent/'data/planar_catalog_v18.json'
        d=json.loads(path.read_text(encoding='utf8'))
        self.entries=tuple(Entry(**{**r,'affiliations':None if r['affiliations'] is None else tuple(r['affiliations']),'example_channels':tuple(r['example_channels'])}) for r in d['entries'])
        self.by_id={e.id:e for e in self.entries}
        self.channels={k:v['implementation'] for k,v in d['channel_registry'].items()}
        if len(self.by_id)!=len(self.entries): raise ValueError('duplicate catalog ID')
        if any(v not in ('descriptor_only','candidate_gate_only') for v in self.channels.values()): raise ValueError('unknown channel status')
        self.sources=tuple(Source(e.id,e.kind,e.affiliations,e.status) for e in self.entries)
        PlanarSystem(self.sources) # affiliation validation, no placement
        for e in self.entries:
            if not e.name_ru or not e.group or len(set(e.example_channels))!=len(e.example_channels) or any(c not in self.channels for c in e.example_channels): raise ValueError('invalid entry channels or metadata')
            seen={e.id}; p=e.parent_plane
            while p is not None:
                if p in seen or p not in self.by_id or self.by_id[p].kind!='plane': raise ValueError('invalid parent hierarchy')
                seen.add(p); p=self.by_id[p].parent_plane
    def compile(self,placements:tuple[Placement,...]=())->PlanarSystem:
        fields=[]
        for p in placements:
            if p.source_id not in self.by_id: raise ValueError('unknown catalog source')
            e=self.by_id[p.source_id]
            # All placements are explicit; no inferred effects or automatic heaven schedule.
            if (not p.channels and not (p.exchange and p.exchange.modes)) or any(k not in self.channels or not math.isfinite(v) for k,v in p.channels): raise ValueError('invalid placement channels')
            if p.exchange and any(k not in self.channels for m in p.exchange.modes for k,_ in m.channels): raise ValueError('unknown exchange channel')
            if any(k not in MATERIALS for k in p.material_candidates): raise ValueError('unknown material candidate')
            f=EnvironmentAnomaly(p.id,p.center_km,p.radii_km,p.channels,p.material_candidates,e.id,p.start_year,p.end_year)
            fields.append(Manifestation(f,e.id,p.period,p.exchange))
        return PlanarSystem(self.sources,tuple(fields))
    def describe(self,source_id:str)->dict:
        from dataclasses import asdict
        e=self.by_id[source_id]
        return {**asdict(e),'channel_implementation':{c:self.channels[c] for c in e.example_channels},'placement_implied':False}
    def load_placements(self,path)->PlanarSystem:
        d=json.loads(Path(path).read_text(encoding='utf8'))
        return self.compile(tuple(Placement(**{**r,'center_km':tuple(r['center_km']),'radii_km':tuple(r['radii_km']),'channels':tuple(tuple(c) for c in r['channels']),'material_candidates':tuple(r.get('material_candidates',())),'period':Period(**r['period']) if r.get('period') is not None else None,'exchange':parse_profile(r.get('exchange'))}) for r in d['placements']))
