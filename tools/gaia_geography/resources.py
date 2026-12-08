"""Finite material resources. Scenario priors are not stocks or ore grades.
Explicit batch conversions, not kinetics, chemical equilibrium or mechanics.
"""
from dataclasses import dataclass, asdict, replace
from pathlib import Path
import json
import math
from stock_math import transfer, debit_energy
from typing import Literal
from anomalies import MATERIALS
from material_exchange import Transformation, apply
from hydrometeor import Geometry, Stock, state, nonnegative
from basin import PressureCoupling

@dataclass(frozen=True)
class Profile:
    id: str
    feed: str
    energy_j_per_kg: float
    stability: Literal['unknown','persistent','conditional'] = 'unknown'
    retention_channel: str | None = None
    retention_minimum: float | None = None
    reverse_energy_j_per_kg: float | None = None
    def __post_init__(self):
        if self.id not in MATERIALS or not self.feed or self.feed == self.id or self.stability not in ('unknown','persistent','conditional'):
            raise ValueError('invalid profile')
        nonnegative(self.energy_j_per_kg)
        if self.stability=='conditional':
            if not self.retention_channel or self.retention_minimum is None or self.reverse_energy_j_per_kg is None: raise ValueError('conditional profile requires explicit retention and reversal rules')
            nonnegative(self.retention_minimum,self.reverse_energy_j_per_kg)
        elif any(v is not None for v in (self.retention_channel,self.retention_minimum,self.reverse_energy_j_per_kg)):
            raise ValueError('unexpected retention rule')

def load_profiles(path: Path | None=None):
    raw=json.loads((path or Path(__file__).with_name('data')/'resource_profiles_v26.json').read_text(encoding='utf8'))
    profiles=[Profile(**p) for p in raw['profiles']]
    if len({p.id for p in profiles})!=len(profiles): raise ValueError('duplicate profile')
    return {p.id:p for p in profiles}

@dataclass(frozen=True)
class Deposit:
    id: str
    material: str
    feed: str
    mass_kg: float
    origin: str
    location: str
    formed_year: float
    def __post_init__(self):
        if not all((self.id,self.material,self.feed,self.origin,self.location)) or self.material==self.feed or not math.isfinite(self.formed_year): raise ValueError('invalid deposit')
        nonnegative(self.mass_kg)
    def move(self, destination: str):
        # Whole parcel relocation; caller replaces old record, not a copy in the stock ledger.
        return replace(self,location=destination)


def family_materials():
    return json.loads((Path(__file__).with_name('data')/'resource_profiles_v26.json').read_text(encoding='utf8'))['family_materials']


def geology_context(generator,x:float,y:float,z:float,year:float)->dict:
    r=generator.at(x,y,z,year); f=r['fields']; a=r['anomaly_generation']; solid=a['medium_prior']=='solid'
    # Land and marine types are alternative priors in unresolved archipelago cells.
    return {'map_xy_z_km':[x,y,z],'year':year,'projection':None,'medium_prior':a['medium_prior'],
            'land_host_candidate':f['land_lithotype_trial'] or None,'marine_host_candidate':f['marine_lithotype_trial'] or None,
            'selected_solid_host':(f['land_lithotype_trial'] or None) if solid else None,
            'host_provenance_bits':f['lithotype_provenance'],'process_prior_bits':f['geological_process_flags_v14'],
            'available_mass_kg':None,'ore_grade':None,'assessment':generator.material_assessment(r,family_materials=family_materials()),
            'status':'host_and_process_priors_not_deposits'}


def form(profile:Profile, feed_kg:float|None, requested_kg:float, energy_j:float, assessment:dict, *, deposit_id:str, origin:str, location:str, year:float)->dict:
    nonnegative(requested_kg,energy_j)
    if feed_kg is None: return {'status':'unknown_feed_stock','deposit':None,'feed_remaining_kg':None,'converted_kg':0.,'energy_remaining_j':energy_j}
    nonnegative(feed_kg)
    rule=Transformation('formation:'+profile.id,profile.feed,profile.id,profile.id,profile.energy_j_per_kg)
    r=apply(rule,{profile.feed:feed_kg},requested_kg,energy_j,assessment)
    m=r['converted_kg']; d=Deposit(deposit_id,profile.id,profile.feed,m,origin,location,year) if m else None
    return {'status':r['condition_status'],'deposit':d,'feed_remaining_kg':r['inventory_kg'][profile.feed],'converted_kg':m,
            'energy_remaining_j':r['energy_budget_remaining_j'],'energy_used_j':r['energy_budget_used_j'],'mass_balance_kg':r['mass_balance_kg']}


def retention(profile:Profile, deposit:Deposit, channels:dict|None)->str:
    if (deposit.material,deposit.feed)!=(profile.id,profile.feed): raise ValueError('profile mismatch')
    if profile.stability=='unknown': return 'unknown'
    if profile.stability=='persistent': return 'retained_by_trial_rule'
    if channels is None or profile.retention_channel not in channels or channels[profile.retention_channel] is None: return 'unknown'
    value=channels[profile.retention_channel]; nonnegative(value)
    return 'retained_by_trial_rule' if value>=profile.retention_minimum else 'reversal_allowed'


def reverse(profile:Profile, deposit:Deposit, channels:dict|None, requested_kg:float, energy_j:float)->dict:
    nonnegative(requested_kg,energy_j)
    status=retention(profile,deposit,channels); amount=0.
    if status=='reversal_allowed':
        cost=profile.reverse_energy_j_per_kg
        amount=min(deposit.mass_kg,requested_kg,energy_j/cost if cost else requested_kg)
    used=amount*(profile.reverse_energy_j_per_kg or 0.)
    remaining,released=transfer(deposit.mass_kg,0.,amount)
    budget=debit_energy(energy_j,used)
    return {'status':status,'deposit':replace(deposit,mass_kg=remaining),'released_material':deposit.feed,'released_kg':released,'energy_used_j':used,'energy_remaining_j':budget,'mass_balance_kg':math.fsum((remaining,released,-deposit.mass_kg))}


def form_from_gas(generator, point:tuple[float,float,float], year:float, geometry:Geometry, stock:Stock, profile:Profile, requested_kg:float,energy_j:float, *,deposit_id:str, origin:str,location:str,coupling:PressureCoupling|None=None)->dict:
    """Explicit column at the sampled gas interface. Deposits collected outside
    column (no solid loading/displacement yet). Never use liquid floor pressure."""
    nonnegative(requested_kg,energy_j)
    if profile.feed!='dry_gas' or 'gas' not in MATERIALS[profile.id]['mediums']: raise ValueError('not a gas transformation')
    if coupling and coupling.candidate_id!=profile.id: raise ValueError('coupling mismatch')
    before=state(geometry,stock); cap=0.; threshold=None
    def unresolved(reason): return {'status':reason,'stock':stock,'deposit':None,'converted_kg':0.,'energy_remaining_j':energy_j,'before':before,'after':before}
    if before['status']!='conditional_hydrostatic_trial' or not stock.gas_kg or not before['gas_height_km']: return unresolved('gas_unresolved_or_absent')
    interface=before['water_level_km'] if before['water_level_km'] is not None else geometry.floor_km
    if not math.isclose(point[2],interface,abs_tol=1e-8,rel_tol=0.): raise ValueError('sample must be gas interface')
    result=generator.at(point[0],point[1],math.nextafter(interface,geometry.rim_km),year)
    if result['anomaly_generation']['medium_prior']=='solid': return unresolved('gas_intersects_solid_prior')
    assessment=generator.material_assessment(result,medium='gas',atmosphere={'temperature_k':geometry.temperature_k,'fluid_reference':{'pressure_pa':before['gas_interface_pressure_pa']}},pressure_coupling=coupling,family_materials=family_materials())
    threshold=assessment['pressure_threshold_overrides_pa'].get(profile.id,MATERIALS[profile.id].get('min_pressure_pa'))
    minimum=geometry.column(stock.water_kg).mass_at_bottom_pressure(threshold) if threshold is not None else 0.
    if minimum is None: return unresolved('pressure_bound_unresolved')
    cap=max(0.,stock.gas_kg-minimum)
    r=form(profile,stock.gas_kg,min(cap,requested_kg),energy_j,assessment,deposit_id=deposit_id,origin=origin,location=location,year=year)
    new=replace(stock,gas_kg=r['feed_remaining_kg']); after=state(geometry,new)
    if r['converted_kg'] and (after['status']!='conditional_hydrostatic_trial' or (threshold is not None and after['gas_interface_pressure_pa']<threshold*(1-1e-9))): raise ArithmeticError('pressure bound failure')
    return {**r,'stock':new,'before':before,'after':after,'pressure_threshold_pa':threshold,'pressure_capacity_kg':cap,'assessment':assessment,'deposit_storage':'outside_column_trial'}
