"""Finite isothermal column and explicit material exchange; local trial, not circulation.
Constant cross-section, vertical constant positive gravity; pressure at rim is solved,
not imposed independently of the gas mass. No solid volume or heat balance yet.
"""
from dataclasses import dataclass
import math
from stock_math import checked_delta
from thermodynamics import AIR, Fluid, G0, MIN_P, MAX_P, R, solve_column, volume, primitive, bisect
from anomalies import MATERIALS, evaluate_environment
from material_exchange import Transformation, apply
from world import LocalPatch

@dataclass(frozen=True)
class Column:
    depth_km: float
    gravity_g: float
    area_m2: float
    temperature_k: float = 288.15
    fluid: Fluid = AIR
    outside_pressure_pa: float = 100000.
    def __post_init__(self):
        if not all(math.isfinite(v) and v>0 for v in (self.depth_km,self.gravity_g,self.area_m2,self.temperature_k,self.outside_pressure_pa)):
            raise ValueError('invalid column dimensions or boundary')
    @property
    def g(self): return self.gravity_g*G0
    @property
    def work(self): return self.g*self.depth_km*1000
    def mass_at_bottom_pressure(self,p:float)->float|None:
        top=solve_column(self.fluid,self.temperature_k,p,-self.work)
        q=top['pressure_pa']
        return (p-q)*self.area_m2/self.g if q is not None else None
    def reference(self)->dict:
        r=solve_column(self.fluid,self.temperature_k,self.outside_pressure_pa,self.work)
        p=r['pressure_pa']
        return {**r,'mass_kg':(p-self.outside_pressure_pa)*self.area_m2/self.g if p is not None else None}
    def state(self,mass_kg:float)->dict:
        if not math.isfinite(mass_kg) or mass_kg<0: raise ValueError('invalid mass')
        out={'mass_kg':mass_kg,'bottom_pressure_pa':None,'rim_pressure_pa':None,'bottom_density_kg_m3':None,'boundary':'unresolved','status':'unresolved','solid_phase_solved':False}
        if mass_kg==0: return {**out,'bottom_pressure_pa':0.,'rim_pressure_pa':0.,'bottom_density_kg_m3':0.,'status':'empty','boundary':'outside_inflow_possible'}
        if not 1.05*self.fluid.critical_temperature_k<=self.temperature_k<=2000: return {**out,'status':'outside_single_fluid_scope'}
        dp=self.g*mass_kg/self.area_m2
        if not math.isfinite(dp) or dp>=MAX_P-MIN_P: return {**out,'status':'above_pressure_scope'}
        f,t=self.fluid,self.temperature_k
        def h(p): return primitive(f,t,volume(f,t,p))
        # For fixed delta pressure the enthalpy difference decreases with rim pressure.
        def residual(logp):
            p=math.exp(logp)
            return self.work-(h(p+dp)-h(p))
        lo,hi=math.log(MIN_P),math.log(MAX_P-dp)
        if residual(lo)>0: return {**out,'status':'below_pressure_scope'}
        if residual(hi)<0: return {**out,'status':'above_pressure_scope'}
        top=math.exp(bisect(residual,lo,hi)); bottom=top+dp
        v=volume(f,t,bottom)
        ratio=top/self.outside_pressure_pa
        return {**out,'bottom_pressure_pa':bottom,'rim_pressure_pa':top,'bottom_density_kg_m3':f.molar_mass_kg/v,'boundary':'outside_inflow_possible' if ratio<.99999 else ('outflow_or_confinement_required' if ratio>1.00001 else 'matches_outside_reference'),'status':'high_pressure_extrapolation' if bottom>1e8 else 'approximate_fluid_reference','hydrostatic_residual_pa':bottom-top-dp}

@dataclass(frozen=True)
class PressureCoupling:
    """Optional material-specific trial rule: pressure floor + saturating relief.
    Channel value is dimensionless, not a physical pressure or energy supply.
    """
    candidate_id: str
    channel: str
    floor_pa: float
    half_strength: float
    def __post_init__(self):
        spec=MATERIALS.get(self.candidate_id,{})
        if not self.channel or 'min_pressure_pa' not in spec or not math.isfinite(self.floor_pa) or not 0<self.floor_pa<=spec['min_pressure_pa'] or not math.isfinite(self.half_strength) or self.half_strength<=0: raise ValueError('invalid material pressure coupling')
    def threshold(self,channels:dict)->float:
        base=MATERIALS[self.candidate_id]['min_pressure_pa']; strength=max(0.,channels.get(self.channel,0.))
        return self.floor_pa+(base-self.floor_pa)/(1+strength/self.half_strength)

@dataclass(frozen=True)
class BasinState:
    gas_kg: float
    deposit_kg: float=0.
    def __post_init__(self):
        if not all(math.isfinite(v) and v>=0 for v in (self.gas_kg,self.deposit_kg)): raise ValueError('invalid inventory')


def step(column:Column, patch:LocalPatch, x:float, y:float, year:float, stock:BasinState, rule:Transformation, requested_kg:float, energy_j:float, coupling:PressureCoupling|None=None, incoming_gas_kg:float=0.)->dict:
    """One quasi-static batch. Incoming matter and energy are explicit external budgets.
    The deposit is stored outside the supporting gas column; no solid overburden.
    No automatic flow: mismatch at the rim is reported, not silently compensated.
    """
    if not all(math.isfinite(v) and v>=0 for v in (requested_kg,energy_j,incoming_gas_kg)): raise ValueError('invalid budget')
    if coupling and coupling.candidate_id!=rule.candidate_id: raise ValueError('coupling targets different material')
    floor=patch.surface(x,y,year); top=patch.atmosphere.reference_z_km
    if not patch.confirmed_dry or patch.floating_bodies or any(a.active(year) and any(a.delta_g) for a in patch.anomalies) or not math.isclose(top-floor,column.depth_km,abs_tol=1e-8) or not math.isclose(patch.baseline_g,column.gravity_g) or not math.isclose(patch.atmosphere.temperature_k,column.temperature_k): raise ValueError('column requires matching dry constant-gravity local geometry')
    if patch.atmosphere.fluid not in (None,column.fluid) or not math.isclose(patch.atmosphere.molar_mass_kg,column.fluid.molar_mass_kg) or not math.isclose(patch.atmosphere.reference_pressure_pa,column.outside_pressure_pa): raise ValueError('column atmosphere mismatch')
    z=math.nextafter(floor,top)
    fields,_=patch.planar.at(x,y,z,year) if patch.planar else ((),None)
    fields=patch.environment_anomalies+fields
    before=column.state(checked_delta(stock.gas_kg,incoming_gas_kg))
    atm={'temperature_k':column.temperature_k,'fluid_reference':{'pressure_pa':before['bottom_pressure_pa']}}
    env=evaluate_environment(fields,x,y,z,year,'gas',atm)
    threshold=None; min_mass=None
    spec=MATERIALS.get(rule.candidate_id,{})
    if 'min_pressure_pa' in spec:
        threshold=coupling.threshold(env['channels_trial_dimensionless']) if coupling else spec['min_pressure_pa']
        # Apply the same existing environmental gate with the explicitly selected rule.
        env=evaluate_environment(fields,x,y,z,year,'gas',atm,material_rules={rule.candidate_id:{**spec,'min_pressure_pa':threshold}})
        min_mass=column.mass_at_bottom_pressure(threshold)
    # Do not consume gas below the material's pressure requirement within a batch.
    cap=max(0.,before['mass_kg']-min_mass) if min_mass is not None else (before['mass_kg'] if threshold is None else 0.)
    result=apply(rule,{rule.input_material:before['mass_kg'],rule.output_material:stock.deposit_kg},min(requested_kg,cap),energy_j,env)
    after=BasinState(result['inventory_kg'][rule.input_material],result['inventory_kg'][rule.output_material])
    return {'before':before,'after':column.state(after.gas_kg),'state':{'gas_kg':after.gas_kg,'deposit_kg':after.deposit_kg},'incoming_gas_kg':incoming_gas_kg,'requested_kg':requested_kg,'effective_pressure_threshold_pa':threshold,'min_gas_mass_kg':min_mass,'pressure_limited_capacity_kg':cap,'conversion':result,'mass_balance_with_input_kg':math.fsum((after.gas_kg,after.deposit_kg,-stock.gas_kg,-stock.deposit_kg,-incoming_gas_kg)),'status':'finite_column_trial_not_phase_equilibrium'}
