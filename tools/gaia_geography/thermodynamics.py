"""Isothermal one-component Peng–Robinson reference; not a solid/mixture phase solver.
Air is treated as a pseudo-pure fluid. No additional dependencies.
"""
from dataclasses import dataclass
import math
R=8.314462618
G0=9.80665

@dataclass(frozen=True)
class Fluid:
    id: str
    molar_mass_kg: float
    critical_temperature_k: float
    critical_pressure_pa: float
    acentric: float
    def __post_init__(self):
        if not all(math.isfinite(x) for x in (self.molar_mass_kg,self.critical_temperature_k,self.critical_pressure_pa,self.acentric)) or min(self.molar_mass_kg,self.critical_temperature_k,self.critical_pressure_pa)<=0: raise ValueError('invalid fluid')
    @property
    def b(self): return .07780*R*self.critical_temperature_k/self.critical_pressure_pa
    def a(self,t):
        k=.37464+1.54226*self.acentric-.26993*self.acentric**2
        return .45724*(R*self.critical_temperature_k)**2/self.critical_pressure_pa*(1+k*(1-math.sqrt(t/self.critical_temperature_k)))**2

AIR=Fluid('dry_air_pseudopure',.028965,132.5306,3786000.,.0335)
# Deliberate computational envelope, not claimed validation or physical limit.
MAX_P=2e9
MIN_P=1e-9

def bisect(f,lo,hi):
    if f(lo)>0 or f(hi)<0: raise ValueError('root outside bracket')
    for _ in range(72):
        mid=(lo+hi)/2
        if f(mid)>0: hi=mid
        else: lo=mid
    return (lo+hi)/2

def pressure(fluid,t,v):
    b=fluid.b
    return R*t/(v-b)-fluid.a(t)/(v*v+2*b*v-b*b)

def volume(fluid,t,p):
    # Above critical temperature the model has a single stable fluid root.
    b=fluid.b
    return b+math.exp(bisect(lambda u:p-pressure(fluid,t,b+math.exp(u)),math.log(b*1e-10),math.log(max(10*R*t/p,100*b))))

def primitive(fluid,t,v):
    # integral v dP = Pv - integral P dv, divided by molar mass for J/kg.
    b=fluid.b; s=math.sqrt(2)*b
    return (pressure(fluid,t,v)*v-R*t*math.log(v-b)+fluid.a(t)/(2*s)*math.log((v+b-s)/(v+b+s)))/fluid.molar_mass_kg

def solve_column(fluid:Fluid,t:float,p0:float,work_j_kg:float)->dict:
    """Solve integral dP/rho = gravitational work along reference column."""
    out={'model':'Peng-Robinson_pseudopure_isothermal','fluid_id':fluid.id,'pressure_pa':None,'density_kg_m3':None,'compressibility_z':None,'phase_candidate':None,'status':'unresolved','gravitational_work_j_kg':work_j_kg,'solid_phase_solved':False,'global_mass_balance_solved':False}
    if not all(math.isfinite(v) for v in (t,p0,work_j_kg)) or t<=0 or p0<=0: raise ValueError('invalid column')
    if not 1.05*fluid.critical_temperature_k<=t<=2000 or not MIN_P<=p0<=MAX_P:
        out['status']='outside_single_fluid_scope'; return out
    v0=volume(fluid,t,p0); target=primitive(fluid,t,v0)+work_j_kg
    vlo=volume(fluid,t,MAX_P); vhi=volume(fluid,t,MIN_P)
    if target>primitive(fluid,t,vlo): out['status']='above_pressure_scope'; return out
    if target<primitive(fluid,t,vhi): out['status']='below_pressure_scope'; return out
    b=fluid.b
    u=bisect(lambda u:target-primitive(fluid,t,b+math.exp(u)),math.log(vlo-b),math.log(vhi-b)); v=b+math.exp(u)
    # The bracket has already established that the solution is in scope.
    # Avoid roundoff outside the closed pressure interval; zero work is identity.
    p=p0 if work_j_kg==0 else min(MAX_P,max(MIN_P,pressure(fluid,t,v)))
    rho=fluid.molar_mass_kg/v
    out.update(pressure_pa=p,density_kg_m3=rho,compressibility_z=p*v/(R*t),phase_candidate='supercritical_fluid_candidate' if p>=fluid.critical_pressure_pa else 'gas_candidate',status='high_pressure_extrapolation' if p>1e8 else 'approximate_fluid_reference')
    return out
