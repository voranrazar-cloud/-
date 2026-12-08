"""Opt-in procedural planar priors in source-map space, not canonical placements.
Horizontal units are source pixels; vertical coordinate is km relative to the
scenario's unconfirmed vertical datum. No geodetic conversion is implied.
"""
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
from itertools import product
from planar_catalog import Catalog
from planar_exchange import ExchangeProfile, parse_profile
from planar import Period
from anomalies import compact_weight


@dataclass(frozen=True)
class Scale:
    id: str
    xy: float
    z_km: float
    occupancy: float
    strength: tuple[float, float]

    def __post_init__(self):
        if (not self.id or len(self.strength)!=2 or
                not all(math.isfinite(v) for v in (self.xy,self.z_km,self.occupancy,*self.strength)) or
                min(self.xy,self.z_km)<=0 or not 0<=self.occupancy<=1 or
                not 0<=self.strength[0]<=self.strength[1]):
            raise ValueError('invalid bramfatura scale')


@dataclass(frozen=True)
class Candidate:
    id: str
    source_id: str
    center: tuple[float,float,float]
    radii: tuple[float,float,float]
    profile: ExchangeProfile
    period: Period | None = None
    interval: tuple[float,float] | None = None

    def weight(self,x:float,y:float,z:float,year:float)->float:
        if self.interval is not None and not self.interval[0]<=year<self.interval[1]:
            return 0.
        if self.period is not None and not self.period.active(year):
            return 0.
        return compact_weight((x,y,z),self.center,self.radii)


class Bramfatura:
    """Stateless by address; bounded neighborhood, cache is only an optimization."""
    def __init__(self, catalog: Catalog | None = None, path: Path | None = None,
                 seed: int | None = None, shape_yx: tuple[int,int] = (1065,2048)):
        self.catalog=catalog if catalog is not None else Catalog()
        raw=json.loads((Path(path) if path is not None else Path(__file__).parent/'data/bramfatura_trial_v23.json').read_text(encoding='utf8'))
        self.seed=raw['seed'] if seed is None else seed
        self.shape=tuple(shape_yx)
        if type(self.seed) is not int or len(self.shape)!=2 or any(type(v) is not int or v<=0 for v in self.shape):
            raise ValueError('invalid seed or shape')
        self.scales=tuple(Scale(**{**s,'strength':tuple(s['strength'])}) for s in raw['scales'])
        if not self.scales or len({s.id for s in self.scales})!=len(self.scales): raise ValueError('invalid scales')
        self.profiles={k:parse_profile(v) for k,v in raw['profiles'].items()}
        if not self.profiles: raise ValueError('empty source profile pool')
        for k,p in self.profiles.items():
            entry=self.catalog.by_id.get(k)
            if entry is None or entry.kind=='heaven' or p is None or not p.modes:
                raise ValueError('invalid procedural source; direct heavens must be explicit')
            if any(c not in self.catalog.channels for m in p.modes for c,_ in m.channels):
                raise ValueError('unknown channel')
        # Sorting avoids accidental dependence on JSON key order.
        self.source_ids=tuple(sorted(self.profiles))
        self.revision=hashlib.sha256(json.dumps(raw,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        # Cache belongs to this instance, not to the universe or a global singleton.
        self._cached=lru_cache(maxsize=4096)(self._candidate)

    def _random(self,scale:Scale,i:int,j:int,k:int,label:str)->float:
        key=f'gaia-bramfatura-v1:{self.seed}:{self.revision}:{scale.id}:{i}:{j}:{k}:{label}'
        return int.from_bytes(hashlib.sha256(key.encode()).digest()[:8],'big')/2**64

    def _candidate(self,scale:Scale,i:int,j:int,k:int)->Candidate | None:
        r=lambda name:self._random(scale,i,j,k,name)
        if r('occupancy')>=scale.occupancy: return None
        center=((i+r('x'))*scale.xy,(j+r('y'))*scale.xy,(k+r('z'))*scale.z_km)
        # A radius less than one lattice spacing proves the 3^3 search is complete.
        radii=tuple((.45+.45*r('radius'+str(a)))*s for a,s in enumerate((scale.xy,scale.xy,scale.z_km)))
        source=self.source_ids[min(int(r('source')*len(self.source_ids)),len(self.source_ids)-1)]
        base=self.profiles[source]
        lo,hi=scale.strength
        profile=ExchangeProfile(base.strength*(lo+(hi-lo)*r('strength')),
                                base.proximity*(.6+.4*r('proximity')),
                                base.permeability*(.6+.4*r('permeability')),base.modes)
        temporal=r('temporal'); period=None; interval=None
        if temporal>=.95:
            start=-20000+40000*r('start'); interval=(start,start+100+9900*r('duration'))
        elif temporal>=.85:
            period_years=10+990*r('period'); period=Period(period_years,period_years*(.2+.6*r('duty')),r('origin')*period_years)
        return Candidate(f'proc:{self.revision[:16]}:{self.seed}:{scale.id}:{i}:{j}:{k}',source,center,radii,profile,period,interval)

    def at(self,x:float,y:float,z_km:float,year:float)->dict:
        if not all(math.isfinite(v) for v in (x,y,z_km,year)) or not (0<=x<=self.shape[1] and 0<=y<=self.shape[0]):
            raise ValueError('invalid map-space query')
        records=[]; checked=0; values={}
        for scale in self.scales:
            i,j,k=math.floor(x/scale.xy),math.floor(y/scale.xy),math.floor(z_km/scale.z_km)
            for dx,dy,dz in product((-1,0,1),repeat=3):
                checked+=1
                c=self._cached(scale,i+dx,j+dy,k+dz)
                if c is None: continue
                weight=c.weight(x,y,z_km,year)
                if weight<=0: continue
                channels,exchange=c.profile.evaluate(weight)
                if exchange['intensity']<=0: continue
                contribution={name:v*weight for name,v in channels}
                for name,v in contribution.items(): values[name]=values.get(name,0.)+v
                records.append({'id':c.id,'source_id':c.source_id,'scale':scale.id,
                    'center_map_xy_z_km':list(c.center),'radii_map_xy_z_km':list(c.radii),
                    'weight':weight,'exchange':exchange,'channels':contribution,
                    'temporal_mode':'periodic' if c.period else 'bounded' if c.interval else 'persistent',
                    'affiliations':self.catalog.by_id[c.source_id].affiliations,
                    'source_connection_status':self.catalog.by_id[c.source_id].gaia_connection})
        return {'map_xy_z_km':[x,y,z_km],'year':year,'seed':self.seed,'profile_sha256':self.revision,
                'manifestations':records,'channels_trial_dimensionless':values,'candidates_checked':checked,
                'direct_heaven_active':False,'direct_heaven_scheduling':'not_evaluated',
                'physical_flux_solved':False,'projection':None,'status':'procedural_prior_not_canon'}
