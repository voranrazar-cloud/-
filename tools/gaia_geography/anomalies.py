"""Independent, overlapping, time-aware trial environmental fields.
No implied creation of matter, no automatic canon placement.
"""
from dataclasses import dataclass
from typing import Optional
import math

def compact_weight(point,center,radii):
    """Shared ellipsoidal falloff; each axis must use matching units."""
    return max(0.,1.-sum(((v-c)/r)**2 for v,c,r in zip(point,center,radii)))**2

@dataclass(frozen=True)
class EnvironmentAnomaly:
    id: str
    center_km: tuple[float,float,float]
    radii_km: tuple[float,float,float]
    channels: tuple[tuple[str,float],...]=()
    material_candidates: tuple[str,...]=()
    source: str='procedural_trial'
    start_year: Optional[float]=None
    end_year: Optional[float]=None
    def __post_init__(self):
        if len(self.center_km)!=3 or len(self.radii_km)!=3 or not all(math.isfinite(v) for v in (*self.center_km,*self.radii_km)) or min(self.radii_km)<=0: raise ValueError('invalid geometry')
        if any(not math.isfinite(v) for _,v in self.channels): raise ValueError('invalid channel')
        if self.start_year is not None and self.end_year is not None and self.end_year<=self.start_year: raise ValueError('invalid interval')
    def weight(self,x,y,z,year):
        if (self.start_year is not None and year<self.start_year) or (self.end_year is not None and year>=self.end_year): return 0.
        return compact_weight((x,y,z),self.center_km,self.radii_km)

# Experimental requirements, NOT canon and NOT automatically created matter.
# Gas-phase pressure is not substituted for stress in solids or liquids.
MATERIALS={
 'air_crystal': {'mediums':('gas','gas_or_unresolved_liquid'),'min_pressure_pa':1e7,'max_temperature_k':350.,'channel':'crystallization','minimum':.4},
 'hot_fluid_precipitate': {'mediums':('gas','gas_or_unresolved_liquid'),'min_pressure_pa':1e7,'min_temperature_k':350.,'channel':'phase_conversion','minimum':.4},
 'ether_binding_rock': {'mediums':('solid',),'channel':'ether_binding','minimum':.4},
 'gravity_coupled_mineral': {'mediums':('solid',),'channel':'gravity_coupling','minimum':.4},
 'reinforced_lattice': {'mediums':('solid',),'channel':'structural_reinforcement','minimum':.4},
 'vital_mineral': {'mediums':('solid',),'channel':'life_support','minimum':.4},
 'necrotic_mineral': {'mediums':('solid',),'channel':'necros','minimum':.4},
 'thermal_exchange_mineral': {'mediums':('solid',),'channel':'thermal_exchange','minimum':.4},
 'reactive_sediment': {'mediums':('solid','liquid_candidate'),'channel':'chemical_activity','minimum':.4},
}

def evaluate_environment(anomalies,x,y,z,year,medium,atmosphere,material_rules=None):
    values={}; candidates=set(); active=[]
    for a in anomalies:
        w=a.weight(x,y,z,year)
        if w<=0: continue
        active.append({'id':a.id,'source':a.source,'weight':w})
        candidates.update(a.material_candidates)
        for k,v in a.channels: values[k]=values.get(k,0.)+w*v
    conditions=[]
    for k in sorted(candidates):
        spec=(material_rules or {}).get(k,MATERIALS.get(k))
        if spec is None: conditions.append({'id':k,'status':'unknown_rule'}); continue
        status='candidate_requirements_met'
        if medium not in spec['mediums'] or values.get(spec['channel'],0.)<spec['minimum']: status='requirements_not_met'
        elif any(key in spec for key in ('min_pressure_pa','min_temperature_k','max_temperature_k')):
            pressure=(atmosphere or {}).get('fluid_reference',{}).get('pressure_pa')
            t=(atmosphere or {}).get('temperature_k')
            if pressure is None or t is None: status='requirements_unresolved'
            elif pressure<spec.get('min_pressure_pa',0.) or t<spec.get('min_temperature_k',0.) or t>spec.get('max_temperature_k',math.inf): status='requirements_not_met'
        conditions.append({'id':k,'status':status,'matter_created':False})
    return {'active':active,'channels_trial_dimensionless':values,'material_candidates':conditions,'mass_transfer_solved':False,'status':'local_trial_effects_not_canon'}
