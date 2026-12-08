"""Opt-in ecological generation inputs; suitability is not existence or population.
Facts carry provenance; unknown differs from zero. Explicit resource budgets are
accessible reserves or sustained rates, never inferred from planar descriptors.
"""
from dataclasses import dataclass, asdict, field
from pathlib import Path
import json
import math
from typing import Literal, Mapping
from hydrometeor import Geometry, Stock, state, nonnegative

@dataclass(frozen=True)
class Fact:
    value: float | str | None
    source: str
    def __post_init__(self):
        if not self.source or (self.value is not None and (type(self.value) not in (str,int,float) or (type(self.value) in (int,float) and not math.isfinite(self.value)))):
            raise ValueError('invalid fact')

@dataclass(frozen=True)
class Requirement:
    key: str
    minimum: float | None = None
    maximum: float | None = None
    allowed: tuple[str,...] = ()
    def __post_init__(self):
        if not self.key or (self.allowed and (self.minimum is not None or self.maximum is not None)) or (not self.allowed and self.minimum is None and self.maximum is None):
            raise ValueError('invalid requirement')
        if any(not isinstance(v,str) or not v for v in self.allowed): raise ValueError('invalid categories')
        if any(v is not None and not math.isfinite(v) for v in (self.minimum,self.maximum)) or (self.minimum is not None and self.maximum is not None and self.minimum>self.maximum):
            raise ValueError('invalid interval')
    def assess(self,fact:Fact|None)->str:
        if fact is None or fact.value is None: return 'unknown'
        v=fact.value
        if self.allowed: return 'met' if v in self.allowed else 'not_met'
        if type(v) not in (float,int): raise ValueError('numeric requirement on nonnumeric fact')
        return 'met' if (self.minimum is None or v>=self.minimum) and (self.maximum is None or v<=self.maximum) else 'not_met'

@dataclass(frozen=True)
class Demand:
    resource: str
    unit: str
    per_individual: float
    def __post_init__(self):
        if not self.resource or not self.unit or not math.isfinite(self.per_individual) or self.per_individual<=0: raise ValueError('invalid demand')

@dataclass(frozen=True)
class Budget:
    resource: str
    unit: str
    available: float | None
    source: str
    def __post_init__(self):
        if not self.resource or not self.unit or not self.source: raise ValueError('invalid budget')
        if self.available is not None: nonnegative(self.available)

@dataclass(frozen=True)
class Profile:
    id: str
    description: str
    requirements: tuple[Requirement,...]
    demands: tuple[Demand,...]
    def __post_init__(self):
        if not self.id or not self.description or not self.requirements or not self.demands: raise ValueError('incomplete profile')
        if len({r.key for r in self.requirements})!=len(self.requirements) or len({d.resource for d in self.demands})!=len(self.demands): raise ValueError('duplicate key')


def load_profiles(path:Path|None=None)->dict[str,Profile]:
    data=json.loads((path or Path(__file__).with_name('data')/'ecology_profiles_v27.json').read_text(encoding='utf8'))
    profiles=[Profile(p['id'],p['description'],tuple(Requirement(**{**r,'allowed':tuple(r.get('allowed',()))}) for r in p['requirements']),tuple(Demand(**d) for d in p['demands'])) for p in data['profiles']]
    if len({p.id for p in profiles})!=len(profiles): raise ValueError('duplicate profile')
    return {p.id:p for p in profiles}


def generated_facts(generator,x:float,y:float,z:float,year:float)->dict[str,Fact]:
    r=generator.at(x,y,z,year); a=r['anomaly_generation']; p=r['bramfatura']; f=r['fields']; g=a['scenario_gravity_vector_g']
    result={'gravity_g':Fact(math.hypot(*g) if g is not None else None,'v24 vector scenario'),
            'medium':Fact('solid' if a['medium_prior']=='solid' else None,'v24 medium prior; archipelagos and fluids unresolved'),
            'temperature_k':Fact(None,'local thermal profile unresolved'),
            'pressure_pa':Fact(None,'local pressure unresolved'),
            'fluid_phase':Fact(None,'phase equilibrium unresolved'),
            'water_activity':Fact(None,'water chemical availability unresolved'),
            'oxygen_partial_pressure_pa':Fact(None,'gas composition unresolved'),
            'ether_density':Fact(None,'actual ether stock unresolved'),
            'land_host_candidate':Fact(str(f['land_lithotype_trial']) if f['land_lithotype_trial'] else None,'v14/v15 geological prior'),
            'surface_temperature_mean_k_prior':Fact(f['temperature_mean_c_v10']+273.15 if f['temperature_mean_c_v10'] is not None else None,'v10 climate scenario, not local temperature'),
            'precipitation_mm_v10_prior':Fact(f['precipitation_v10'],'v10 climate scenario'),
            'precipitation_mm_v11_prior':Fact(f['precipitation_v11'],'v11 climate scenario')}
    # Absence in the sampled scenario is zero *for that scenario only*, not measured absence in canon.
    for key in generator.bramfatura.catalog.channels:
        result['planar:'+key]=Fact(p['channels_trial_dimensionless'].get(key,0.),'v23 active scenario descriptor; not material or energy flux')
    return result


def basin_facts(generator,x:float,y:float,year:float,geometry:Geometry,stock:Stock,position:Literal['floor','gas_interface'])->dict[str,Fact]:
    """Use explicit local column; sample planar fields at the same z as pressure.
    No confirmed chemical composition or phase inferred from stock labels.
    """
    if position not in ('floor','gas_interface'): raise ValueError('invalid position')
    s=state(geometry,stock); valid=s['status']=='conditional_hydrostatic_trial'
    if position=='gas_interface' and (not valid or not stock.gas_kg or not s['gas_height_km']): raise ValueError('gas interface unresolved or absent')
    z=geometry.floor_km if position=='floor' else (s['water_level_km'] if s['water_level_km'] is not None else geometry.floor_km)
    result=generated_facts(generator,x,y,z,year)
    # Explicit column is a separate scenario, not proof of actual generated geometry.
    result.update(gravity_g=Fact(math.hypot(*geometry.gravity_vector_g) if geometry.gravity_vector_g is not None else None,'explicit column vector'),
                  temperature_k=Fact(geometry.temperature_k,'explicit isothermal column scenario'),
                  medium=Fact(('water_stock' if position=='floor' and stock.water_kg else 'gas_or_dense_fluid' if stock.gas_kg else 'empty_trial') if valid else None,'v25 stock geometry, phase not verified'),
                  pressure_pa=Fact(s['floor_pressure_pa'] if position=='floor' else s['gas_interface_pressure_pa'],'v25 conditional hydrostatics'),
                  water_stock_kg=Fact(stock.water_kg,'explicit local column stock; not accessible resource budget'),
                  gas_stock_kg=Fact(stock.gas_kg,'explicit local column stock; not accessible resource budget'),
                  gas_density_kg_m3=Fact(s['gas_density_kg_m3'] if valid and (position=='gas_interface' or not stock.water_kg) and stock.gas_kg else None,'v25 conditional gas EOS'))
    return result


def assess(profile:Profile,facts:Mapping[str,Fact],budgets:tuple[Budget,...]=())->dict:
    by_resource={b.resource:b for b in budgets}
    if len(by_resource)!=len(budgets): raise ValueError('duplicate resource budget')
    checks=[]
    for r in profile.requirements:
        f=facts.get(r.key); checks.append({'key':r.key,'requirement':asdict(r),'fact':asdict(f) if f else None,'status':r.assess(f)})
    statuses={r['status'] for r in checks}
    suitability='not_met' if 'not_met' in statuses else 'unknown' if 'unknown' in statuses else 'met_in_scenario'
    limits=[]
    for d in profile.demands:
        b=by_resource.get(d.resource)
        if b is not None and b.unit!=d.unit: raise ValueError('resource unit mismatch: '+d.resource)
        n=None if b is None or b.available is None else math.floor(b.available/d.per_individual)
        limits.append({'demand':asdict(d),'budget':asdict(b) if b else None,'individual_upper_bound':n})
    known=[v['individual_upper_bound'] for v in limits if v['individual_upper_bound'] is not None]
    # A known zero excludes support even with other unknown limits. A positive
    # upper bound is not a full capacity estimate if other requirements are unknown.
    upper=min(known) if known else None
    capacity=0 if suitability=='not_met' or upper==0 else upper if suitability=='met_in_scenario' and len(known)==len(limits) else None
    return {'profile':profile.id,'suitability':suitability,'checks':checks,'resource_limits':limits,'known_resource_upper_bound':upper,'joint_capacity_upper_bound':capacity,'population':None,'status':'conditional_profile_assessment_not_population'}


def community_budget(profiles:Mapping[str,Profile],counts:Mapping[str,int],budgets:tuple[Budget,...])->dict:
    """Check explicit joint resource demands; no spawning or budget mutation."""
    available={b.resource:b for b in budgets}
    if len(available)!=len(budgets): raise ValueError('duplicate resource budget')
    required={}
    for key,count in counts.items():
        if type(count) is not int or count<0: raise ValueError('invalid count')
        if not count: continue
        for d in profiles[key].demands:
            unit,amount=required.get(d.resource,(d.unit,0.))
            if unit!=d.unit: raise ValueError('incompatible demand units')
            required[d.resource]=(unit,amount+count*d.per_individual)
    checks=[]
    for key,(unit,amount) in sorted(required.items()):
        b=available.get(key)
        if b and b.unit!=unit: raise ValueError('resource unit mismatch')
        v=b.available if b else None
        checks.append({'resource':key,'unit':unit,'required':amount,'available':v,'status':'unknown' if v is None else 'met' if v>=amount else 'not_met'})
    s={r['status'] for r in checks}
    return {'status':'not_met' if 'not_met' in s else 'unknown' if 'unknown' in s else 'budget_met','checks':checks,'population_created':False}


def finite_reserve_rate(resource:str, mass_kg:float|None, accessible_fraction:float, duration_s:float, source:str)->Budget:
    """Average accessible kg/s over an explicit finite horizon, not renewability.
    Caller owns the reserve and must deduct actual consumption elsewhere.
    """
    if not math.isfinite(accessible_fraction) or not 0<=accessible_fraction<=1 or not math.isfinite(duration_s) or duration_s<=0:
        raise ValueError('invalid accessible fraction or horizon')
    if mass_kg is not None: nonnegative(mass_kg)
    return Budget(resource,'kg/s',None if mass_kg is None else mass_kg*accessible_fraction/duration_s,source+f'; finite reserve over {duration_s:g} s')


def deposit_rate(deposit,location:str,resource:str,accessible_fraction:float,duration_s:float)->Budget:
    """Use actual v26 deposit, not a candidate or duplicate parcel at old site."""
    if deposit.location!=location: raise ValueError('deposit is not at requested location')
    return finite_reserve_rate(resource,deposit.mass_kg,accessible_fraction,duration_s,'v26 deposit:'+deposit.id)
