"""Data-first query model. Coordinates: global pixel indices, local km, z up.
No implied physical map projection. Local patches are independent until georeferenced.
"""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
import math, json, hashlib
import numpy as np
from thermodynamics import AIR, Fluid, solve_column
from anomalies import EnvironmentAnomaly, evaluate_environment
from planar import PlanarSystem
G0=9.80665
R=8.314462618
AIR_M=0.028965

@dataclass(frozen=True)
class Atmosphere:
    reference_pressure_pa: float=100000.0
    temperature_k: float=288.15
    molar_mass_kg: float=AIR_M
    reference_z_km: float=0.0
    fluid: Optional[Fluid]=None
    def __post_init__(self):
        if not all(math.isfinite(v) for v in (self.reference_pressure_pa,self.temperature_k,self.molar_mass_kg,self.reference_z_km)) or min(self.reference_pressure_pa,self.temperature_k,self.molar_mass_kg)<=0: raise ValueError('invalid atmospheric reference')
    def log_pressure(self,z_km:float,down_g:float)->float:
        return math.log(self.reference_pressure_pa)-self.molar_mass_kg*G0*down_g*(z_km-self.reference_z_km)*1000/(R*self.temperature_k)
    def sample(self,z_km:float,down_g:float)->dict:
        lp=self.log_pressure(z_km,down_g)
        # Avoid overflow and avoid passing ideal-gas values off as validated high-pressure physics.
        p=math.exp(lp) if -700<lp<700 else None
        fluid=self.fluid or (AIR if math.isclose(self.molar_mass_kg,AIR_M,rel_tol=1e-6) else None)
        actual=solve_column(fluid,self.temperature_k,self.reference_pressure_pa,-down_g*G0*(z_km-self.reference_z_km)*1000) if fluid and math.isclose(fluid.molar_mass_kg,self.molar_mass_kg,rel_tol=1e-6) else {'status':'unknown_fluid_eos','pressure_pa':None}
        return {'log_pressure_pa':lp,'ideal_pressure_pa':p,'ideal_pressure_status':'legacy_diagnostic_only','fluid_reference':actual,'temperature_k':self.temperature_k,'molar_mass_kg':self.molar_mass_kg,'regime':'high_pressure_EOS_required' if lp>math.log(1e6) else 'ideal_reference_only','scale_height_km':R*self.temperature_k/(self.molar_mass_kg*G0*abs(down_g))/1000 if down_g else None}

@dataclass(frozen=True)
class LocalAnomaly:
    id:str
    center_km:tuple[float,float,float]
    radii_km:tuple[float,float,float]
    delta_g:tuple[float,float,float]=(0.,0.,0.)
    surface_delta_km:float=0.
    start_year:Optional[float]=None
    end_year:Optional[float]=None
    source:str='scenario'
    def __post_init__(self):
        if min(self.radii_km)<=0 or (self.start_year is not None and self.end_year is not None and self.end_year<=self.start_year): raise ValueError('invalid anomaly bounds')
    def active(self,year): return (self.start_year is None or year>=self.start_year) and (self.end_year is None or year<self.end_year)
    def weight(self,x,y,z=None):
        c=self.center_km; r=self.radii_km
        q=((x-c[0])/r[0])**2+((y-c[1])/r[1])**2+(0 if z is None else ((z-c[2])/r[2])**2)
        return max(0.,1.-q)**2

@dataclass(frozen=True)
class FloatingBody:
    id:str
    center_km:tuple[float,float,float]
    radii_km:tuple[float,float,float]
    lithotype:int
    def __post_init__(self):
        if min(self.radii_km)<=0 or not 1<=self.lithotype<=20: raise ValueError('invalid floating body')
    def contains(self,x,y,z): return sum(((v-c)/r)**2 for v,c,r in zip((x,y,z),self.center_km,self.radii_km))<=1

@dataclass
class LocalPatch:
    anchor_xy:tuple[int,int]
    baseline_surface_km:float
    baseline_g:float
    lithotype:int
    anomalies:tuple[LocalAnomaly,...]=()
    floating_bodies:tuple[FloatingBody,...]=()
    water_level_km:Optional[float]=None # None = unknown, NOT confirmed dry
    confirmed_dry:bool=False
    atmosphere:Atmosphere=field(default_factory=Atmosphere)
    seed:int=15062026
    environment_anomalies:tuple[EnvironmentAnomaly,...]=()
    planar:Optional[PlanarSystem]=None
    def __post_init__(self):
        if self.confirmed_dry and self.water_level_km is not None: raise ValueError('contradictory water state')
        if self.planar is not None and {a.id for a in self.environment_anomalies} & {m.field.id for m in self.planar.manifestations}: raise ValueError('duplicate local/planar manifestation id')
    def surface(self,x,y,year=0.):
        return self.baseline_surface_km+sum(a.surface_delta_km*a.weight(x,y) for a in self.anomalies if a.active(year))
    def gravity(self,x,y,z,year=0.):
        v=[0.,0.,-self.baseline_g]
        for a in self.anomalies:
            if a.active(year):
                w=a.weight(x,y,z)
                for i in range(3): v[i]+=w*a.delta_g[i]
        return tuple(v)
    def local_pressure(self,x,y,z,year):
        # Hydrostatic line integration along z, not a global equilibrium claim.
        ref=self.atmosphere.reference_z_km
        cuts={ref,z}; lo,hi=sorted((ref,z))
        for a in self.anomalies:
            if a.active(year):
                q=((x-a.center_km[0])/a.radii_km[0])**2+((y-a.center_km[1])/a.radii_km[1])**2
                if q<1:
                    d=a.radii_km[2]*math.sqrt(1-q)
                    cuts.update(v for v in (a.center_km[2]-d,a.center_km[2]+d) if lo<v<hi)
        # 3-point Gauss-Legendre integrates the quartic compact anomaly exactly on each interval.
        c=sorted(cuts); integral=0.
        for a,b in zip(c,c[1:]):
            m=(a+b)/2; h=(b-a)/2
            integral+=h*sum(w*self.gravity(x,y,m+h*t,year)[2] for t,w in ((-math.sqrt(3/5),5/9),(0,8/9),(math.sqrt(3/5),5/9)))
        if z<ref: integral=-integral
        effective_down=-integral/(z-ref) if z!=ref else -self.gravity(x,y,z,year)[2]
        result=self.atmosphere.sample(z,effective_down)
        local_g=abs(self.gravity(x,y,z,year)[2])
        result['scale_height_km']=R*self.atmosphere.temperature_k/(self.atmosphere.molar_mass_kg*G0*local_g)/1000 if local_g else None
        result['hydrostatic_path']='vertical_reference_column; horizontal equilibrium not solved'
        return result
    def sample(self,x,y,z,year=0.):
        s=self.surface(x,y,year); g=self.gravity(x,y,z,year)
        body=next((b for b in self.floating_bodies if b.contains(x,y,z)),None)
        solid=z<=s or body is not None
        # Reproducible, spatially continuous layer-boundary perturbation, not a reconstructed geology.
        shift=.12*math.sin(x/8+self.seed%31)*math.cos(y/13+self.anchor_xy[0])
        layer=max(0,math.floor((s-z+shift)/.5)) if solid and body is None else None
        medium='solid' if solid else ('liquid_candidate' if self.water_level_km is not None and z<self.water_level_km else ('gas' if self.confirmed_dry or self.water_level_km is not None else 'gas_or_unresolved_liquid'))
        atmosphere=self.local_pressure(x,y,z,year) if medium in ('gas','gas_or_unresolved_liquid') else None
        fields,planar=(self.planar.at(x,y,z,year) if self.planar is not None else ((),None))
        env=evaluate_environment(self.environment_anomalies+fields,x,y,z,year,medium,atmosphere)
        if planar is not None: env['planar']=planar
        return {'environment':env,'xyz_km':[x,y,z],'surface_km':s,'gravity_vector_g':g,'medium':medium,'rock_candidate':body.lithotype if body else (self.lithotype if solid else None),'procedural_layer_index':layer,'floating_body':body.id if body else None,'atmosphere':atmosphere,'water_state':'confirmed_dry_scenario' if self.confirmed_dry else ('specified_level' if self.water_level_km is not None else 'unknown')}
    def downhill_acceleration(self,x,y,year=0.,step=.01):
        # Tangential gravity projected onto the local surface; not a flux calculation.
        s=self.surface(x,y,year); dx=(self.surface(x+step,y,year)-self.surface(x-step,y,year))/(2*step); dy=(self.surface(x,y+step,year)-self.surface(x,y-step,year))/(2*step)
        n=np.array([-dx,-dy,1.]); n/=np.linalg.norm(n); g=np.array(self.gravity(x,y,s,year))*G0
        return tuple(g-n*np.dot(g,n))

class World:
    def __init__(self,root=None):
        self.root=Path(root) if root else Path(__file__).resolve().parent
        self.manifest=json.loads((self.root/'data/manifest.json').read_text(encoding='utf8'))
        self.fields={}
    def field(self,name):
        if name not in self.fields: self.fields[name]=np.load(self.root/'data'/f'{name}.npy',mmap_mode='r',allow_pickle=False)
        return self.fields[name]
    def cell(self,x:int,y:int):
        h,w=self.manifest['shape_yx']
        if not (0<=x<w and 0<=y<h): raise IndexError('outside source map')
        def v(n): return self.field(n)[y,x].item()
        sc=v('surface_class'); seal=v('seal_class'); g=v('gravity_g'); z=v('substrate_km'); prov=v('lithotype_provenance')
        return {'xy':[x,y],'surface_class':sc,'seal_class':seal,'substrate_km':z,'gravity_g':g,'gravity_vector_g':[0,0,-g] if seal!=1 else None,'gravity_vector_status':'ring_local_field_unresolved' if seal==1 else 'vertical_reference','land_rock_candidate':v('land_lithotype_trial') or None,'marine_rock_candidate':v('marine_lithotype_trial') or None,'land_candidate_origin':'v14' if prov&1 else ('extended_scenario' if sc in (1,2) else None),'marine_candidate_origin':'v14' if prov&2 else ('extended_scenario' if sc!=1 else None),'climate_scenario_v10_mm':v('precipitation_v10'),'climate_scenario_v11_mm':v('precipitation_v11'),'climate_validated':False,'water_geometry':'unresolved_archipelago' if sc==2 else ('land_visible; local water unknown' if sc==1 else 'mapped_water_or_unresolved')}
    def generation_source(self, profile=None):
        from generation import GenerationSource, DetailProfile
        return GenerationSource(self, profile if profile is not None else DetailProfile())
    def anomaly_generator(self, profile=None, bramfatura=None, **kwargs):
        from anomaly_generation import AnomalyGenerator
        from bramfatura import Bramfatura
        source=self.generation_source(profile)
        return AnomalyGenerator(source, bramfatura if bramfatura is not None else Bramfatura(self.planar_catalog(),path=self.root/'data/bramfatura_trial_v23.json',shape_yx=(source.height,source.width)), **kwargs)
    def planar_catalog(self):
        from planar_catalog import Catalog
        return Catalog(self.root/'data/planar_catalog_v18.json')
    def trial_patch(self,x,y,**kwargs):
        from trial_generation import build_trial_patch
        return build_trial_patch(self,x,y,**kwargs)
    def patch(self,x,y,**kwargs):
        c=self.cell(x,y)
        if c['seal_class']==1: raise ValueError('ring vector geometry not yet specified; no silent vertical substitution')
        if c['surface_class']!=1: raise ValueError('local land patch requires resolved land; choose child geometry explicitly for archipelagos')
        return LocalPatch((x,y),c['substrate_km'],c['gravity_g'],c['land_rock_candidate'],**kwargs)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('x',type=int); p.add_argument('y',type=int); a=p.parse_args(); print(json.dumps(World().cell(a.x,a.y),ensure_ascii=False,indent=2,allow_nan=False))
