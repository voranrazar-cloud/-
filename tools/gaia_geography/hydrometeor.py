"""Finite, open, constant-area basin scenario; no global circulation or phase equilibrium.
Geometry from map-space priors; physical area, spill level, gas/liquid stocks and
boundary budgets explicitly supplied. Water vapour is not dry atmospheric gas.
"""
from dataclasses import dataclass, asdict
import math
from stock_math import transfer, rate_bound
from typing import Literal
from basin import Column
from thermodynamics import G0


def nonnegative(*values: float) -> None:
    if not all(math.isfinite(v) and v >= 0 for v in values):
        raise ValueError('invalid nonnegative quantity')

@dataclass(frozen=True)
class Geometry:
    floor_km: float
    rim_km: float
    area_m2: float
    gravity_vector_g: tuple[float,float,float] | None
    temperature_k: float
    outside_pressure_pa: float = 100000.
    liquid_density: float = 1000.
    def __post_init__(self):
        if not all(math.isfinite(v) for v in (self.floor_km,self.rim_km,self.area_m2,self.temperature_k,self.outside_pressure_pa,self.liquid_density)) or self.rim_km<=self.floor_km or min(self.area_m2,self.temperature_k,self.outside_pressure_pa,self.liquid_density)<=0:
            raise ValueError('invalid basin geometry')
        if self.gravity_vector_g is not None and (len(self.gravity_vector_g)!=3 or not all(math.isfinite(v) for v in self.gravity_vector_g)):
            raise ValueError('invalid gravity vector')
        if not math.isfinite(self.capacity): raise ValueError('invalid capacity')
    @property
    def vertical_g(self) -> float | None:
        v=self.gravity_vector_g
        return -v[2] if v is not None and v[0]==0 and v[1]==0 and v[2]<0 else None
    @property
    def capacity(self) -> float:
        return (self.rim_km-self.floor_km)*1000*self.area_m2*self.liquid_density
    def column(self,water_kg:float) -> Column:
        depth=(self.capacity-water_kg)/(self.area_m2*self.liquid_density*1000)
        if self.vertical_g is None or depth<=0: raise ValueError('no supported gas column')
        return Column(depth,self.vertical_g,self.area_m2,self.temperature_k,outside_pressure_pa=self.outside_pressure_pa)

@dataclass(frozen=True)
class Stock:
    gas_kg: float | None
    water_kg: float | None
    ambient_gas_kg: float=0.
    atmospheric_water_kg: float=0.
    runoff_kg: float=0.
    def __post_init__(self):
        nonnegative(*(v for v in asdict(self).values() if v is not None))
    def known(self): return self.gas_kg is not None and self.water_kg is not None

@dataclass(frozen=True)
class Weather:
    precipitation_mm: float=0.
    evaporation_mm: float=0.
    gas_conductance_kg_pa_s: float=0.
    duration_s: float=0.
    def __post_init__(self): nonnegative(*asdict(self).values())

@dataclass(frozen=True)
class PlanarTransfer:
    link_id: str
    medium: Literal['gas','water']
    direction: Literal['into_gaia','out_of_gaia']
    requested_kg: float
    external_kg: float
    rate_kg_s_per_channel: float
    mode_id: str
    def __post_init__(self):
        if not self.link_id or not self.mode_id or self.medium not in ('gas','water') or self.direction not in ('into_gaia','out_of_gaia'): raise ValueError('invalid transfer')
        nonnegative(self.requested_kg,self.external_kg,self.rate_kg_s_per_channel)


def from_generation(generator,x:float,y:float,year:float,*,rim_km:float,area_m2:float,temperature_k:float,outside_pressure_pa:float=100000.) -> tuple[Geometry,dict]:
    """Use actual generated floor; externally specified spill level and physical area.
    Vertical constancy is screened at floor, midpoint, rim, not proven everywhere.
    Does not assert closure, water availability or a physical map projection.
    """
    r=generator.at(x,y,0.,year)
    if r['fields']['surface_class']!=1: raise ValueError('unresolved land/water geometry')
    floor=r['anomaly_generation']['scenario_surface_with_anomalies_km']
    if not rim_km>floor: raise ValueError('rim must be above generated floor')
    profiles=[generator.at(x,y,z,year) for z in (floor,(floor+rim_km)/2,rim_km)]
    vectors=[p['anomaly_generation']['scenario_gravity_vector_g'] for p in profiles]
    # No scalar projection of sideways/upward/unknown gravity into hydrostatics.
    vector=tuple(vectors[0]) if vectors[0] is not None and all(v==vectors[0] for v in vectors) else None
    geometry=Geometry(floor,rim_km,area_m2,vector,temperature_k,outside_pressure_pa)
    return geometry,{'map_xy':[x,y],'year':year,'projection':None,'gravity_samples_g':vectors,'area_and_rim':'explicit_trial_not_inferred','legacy_precipitation_v10':r['fields']['precipitation_v10'],'legacy_precipitation_v11':r['fields']['precipitation_v11'],'legacy_pet_v11':r['fields']['pet_v11'],'planar_at_floor':profiles[0]['bramfatura'],'anomaly_ids':[f['id'] for f in r['anomaly_generation']['features']]}


def state(geometry:Geometry,stock:Stock)->dict:
    out={'status':'unresolved','medium':'unknown','water_level_km':None,'gas_height_km':None,'rim_pressure_pa':None,'gas_interface_pressure_pa':None,'floor_pressure_pa':None,'gas_density_kg_m3':None,'phase_equilibrium_solved':False,'water_density_assumed_kg_m3':geometry.liquid_density,'stock':asdict(stock)}
    if not stock.known(): return {**out,'status':'unknown_inventory'}
    if geometry.vertical_g is None: return {**out,'status':'unsupported_gravity_geometry'}
    if stock.water_kg>geometry.capacity: return {**out,'status':'overflow_pending'}
    depth=stock.water_kg/(geometry.area_m2*geometry.liquid_density)
    height=(geometry.capacity-stock.water_kg)/(geometry.area_m2*geometry.liquid_density)
    out.update(water_level_km=geometry.floor_km+depth/1000 if depth>0 else None,gas_height_km=height/1000)
    if height==0:
        if stock.gas_kg!=0: return {**out,'status':'gas_displacement_pending'}
        p=geometry.outside_pressure_pa; rim=p; density=None
    else:
        a=geometry.column(stock.water_kg).state(stock.gas_kg)
        p=a['bottom_pressure_pa']; rim=a['rim_pressure_pa']; density=a['bottom_density_kg_m3']
        if p is None: return {**out,'status':a['status']}
    bottom=p+stock.water_kg/geometry.area_m2*geometry.vertical_g*G0
    medium=('liquid_stock_and_gas' if stock.gas_kg else 'liquid_stock') if stock.water_kg else ('gas_or_dense_fluid' if stock.gas_kg else 'empty_trial')
    return {**out,'status':'conditional_hydrostatic_trial','medium':medium,'rim_pressure_pa':rim,'gas_interface_pressure_pa':p,'floor_pressure_pa':bottom,'gas_density_kg_m3':density,'water_pressure_increment_pa':bottom-p,'high_pressure_caution':bottom>1e8,'liquid_phase_assumed_not_verified':bool(stock.water_kg)}


def transfer_capacity(request:PlanarTransfer,planar:dict,seconds:float)->float:
    """Only a named active mode with matching matter/direction/channel may transfer.
    Dimensionless channel is not a flux: explicit conversion coefficient and time.
    """
    channel=request.medium+('_source_potential' if request.direction=='into_gaia' else '_sink_potential')
    matches=[m for m in planar.get('manifestations',[]) if m['id']==request.link_id]
    if len(matches)!=1: return 0.
    modes=[m for m in matches[0]['exchange']['active_modes'] if m['id']==request.mode_id and m['nature']=='matter_transfer' and m['direction'] in (request.direction,'bidirectional')]
    if len(modes)!=1: return 0.
    return min(request.requested_kg,rate_bound(max(0.,modes[0]['channels'].get(channel,0.)),request.rate_kg_s_per_channel,seconds))


def step(geometry:Geometry,stock:Stock,weather:Weather,*,planar:dict|None=None,transfers:tuple[PlanarTransfer,...]=())->dict:
    """One ordered operator-split batch: planar exchange, rain/evap, spill,
    pressure-driven ambient gas exchange. All participating mass is conserved.
    Outside pressure is a prescribed boundary condition, not inferred from its pool.
    No gas exchange on a fully flooded basin except displacement to outside.
    """
    before=state(geometry,stock)
    keys=[(t.link_id,t.medium) for t in transfers]
    if len(set(keys))!=len(keys): raise ValueError('one explicit external pool per link and medium per batch')
    if not stock.known() or geometry.vertical_g is None:
        return {'before':before,'after':before,'stock':asdict(stock),'status':'unresolved_no_transfer','planar_transfers':[{**asdict(t),'moved_kg':0.,'external_after_kg':t.external_kg} for t in transfers],'mass_balance_kg':None}
    gas,water,ambient,airwater,runoff=stock.gas_kg,stock.water_kg,stock.ambient_gas_kg,stock.atmospheric_water_kg,stock.runoff_kg
    records=[]
    for t in transfers:
        cap=transfer_capacity(t,planar or {},weather.duration_s)
        local=gas if t.medium=='gas' else water
        inward=t.direction=='into_gaia'; moved=min(cap,t.external_kg if inward else local)
        if inward:
            external,local=transfer(t.external_kg,local,moved)
        else:
            local,external=transfer(local,t.external_kg,moved)
        if t.medium=='gas': gas=local
        else: water=local
        records.append({**asdict(t),'moved_kg':moved,'external_after_kg':external})
    factor=geometry.area_m2 # 1 mm water = 1 kg/m² for nominal water equivalent
    rain=min(airwater,rate_bound(weather.precipitation_mm,factor)); airwater,water=transfer(airwater,water,rain)
    evap=min(water,rate_bound(weather.evaporation_mm,factor)); water,airwater=transfer(water,airwater,evap)
    spill=max(0.,water-geometry.capacity); water,runoff=transfer(water,runoff,spill)
    displacement=0.; ambient_exchange=0.
    if water>=geometry.capacity:
        displacement=gas; gas,ambient=transfer(gas,ambient,displacement)
    else:
        col=geometry.column(water); a=col.state(gas); target=col.reference()['mass_kg']
        if a['rim_pressure_pa'] is not None and target is not None:
            delta=geometry.outside_pressure_pa-a['rim_pressure_pa']
            bound=rate_bound(weather.gas_conductance_kg_pa_s,weather.duration_s,abs(delta))
            if delta>0: ambient_exchange=min(ambient,bound,max(0.,target-gas))
            elif delta<0: ambient_exchange=-min(gas,bound,max(0.,gas-target))
            if ambient_exchange>=0: ambient,gas=transfer(ambient,gas,ambient_exchange)
            else: gas,ambient=transfer(gas,ambient,-ambient_exchange)
    new=Stock(gas,water,ambient,airwater,runoff)
    def balance(medium,local_before,local_after):
        external=[r for r in records if r['medium']==medium]
        return math.fsum([*local_after,*(-v for v in local_before),*(r['external_after_kg']-r['external_kg'] for r in external)])
    gb=balance('gas',(stock.gas_kg,stock.ambient_gas_kg),(gas,ambient))
    wb=balance('water',(stock.water_kg,stock.atmospheric_water_kg,stock.runoff_kg),(water,airwater,runoff))
    scale=max(1.,gas+ambient+water+airwater+runoff,*(r['external_kg'] for r in records))
    if max(abs(gb),abs(wb))>1e-12*scale: raise ArithmeticError('mass balance')
    return {'before':before,'after':state(geometry,new),'stock':asdict(new),'status':'finite_ordered_batch_not_dynamic_equilibrium','planar_transfers':records,'rain_kg':rain,'evaporation_kg':evap,'spill_kg':spill,'gas_displaced_kg':displacement,'ambient_gas_exchange_kg':ambient_exchange,'mass_balance_kg':{'gas':gb,'water':wb}}


def weather_from_prior(metadata:dict,scenario:Literal['v10','v11'],year_fraction:float,*,duration_s:float,gas_conductance_kg_pa_s:float=0.,evaporation_fraction:float=1.) -> Weather | None:
    """Explicit selection of legacy scenario, not a new climate forecast.
    PET is v11 for either rainfall scenario. The caller chooses local-year fraction;
    no silent calendar conversion, missing data or seasonal distribution assumptions.
    """
    if scenario not in ('v10','v11') or not math.isfinite(year_fraction) or not 0<=year_fraction<=1 or not math.isfinite(evaporation_fraction) or not 0<=evaporation_fraction<=1:
        raise ValueError('invalid climate selection')
    p=metadata['legacy_precipitation_'+scenario]; e=metadata['legacy_pet_v11']
    nonnegative(duration_s,gas_conductance_kg_pa_s)
    if p is None or e is None: return None
    return Weather(p*year_fraction,e*year_fraction*evaporation_fraction,gas_conductance_kg_pa_s,duration_s)


def assess_gas_materials(generator,x:float,y:float,year:float,geometry:Geometry,stock:Stock,pressure_coupling=None)->dict:
    """Existing v24 material gates evaluated in the gas above any water stock.
    No material is formed; liquid pressure is never substituted for gas pressure.
    """
    s=state(geometry,stock)
    if s['status']!='conditional_hydrostatic_trial' or not stock.gas_kg or not s['gas_height_km']:
        return {'status':'gas_environment_unresolved_or_absent','assessment':None}
    base=s['water_level_km'] if s['water_level_km'] is not None else geometry.floor_km
    z=math.nextafter(base,geometry.rim_km)
    r=generator.at(x,y,z,year)
    assessment=generator.material_assessment(r,medium='gas',atmosphere={'temperature_k':geometry.temperature_k,'fluid_reference':{'pressure_pa':s['gas_interface_pressure_pa']}},pressure_coupling=pressure_coupling)
    return {'status':'eligibility_only','gas_z_km':z,'gas_pressure_pa':s['gas_interface_pressure_pa'],'assessment':assessment}
