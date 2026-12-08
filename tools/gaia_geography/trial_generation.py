"""Opt-in procedural sample generator, no committed geography or map projection.
Local coordinates are km from anchor; independent patches are not yet seamless.
"""
import random, hashlib, math
from world import LocalAnomaly,FloatingBody,Atmosphere
from anomalies import EnvironmentAnomaly

# No named planar origins assigned. Each family can combine with others.
FAMILIES={
 'air_crystallization':(('crystallization',1.),('ether_binding',.6)),
 'fluid_transmutation':(('phase_conversion',1.),('chemical_activity',.6)),
 'ether_binding':(('ether_binding',1.),),
 'gravity_mineral':(('gravity_coupling',1.),),
 'strong_lattice':(('structural_reinforcement',1.),),
 'vital_field':(('life_support',1.),('ether_binding',.3)),
 'necrotic_field':(('necros',1.),),
 'thermal_exchange':(('thermal_exchange',1.),),
 'reactive_sediment':(('chemical_activity',1.),),
 'gas_source':(('gas_source_potential',1.),),
 'gas_sink':(('gas_sink_potential',1.),),
 'water_source':(('water_source_potential',1.),),
 'water_sink':(('water_sink_potential',1.),),
}
CANDIDATES=dict(zip(tuple(FAMILIES)[:9],('air_crystal','hot_fluid_precipitate','ether_binding_rock','gravity_coupled_mineral','reinforced_lattice','vital_mineral','necrotic_mineral','thermal_exchange_mineral','reactive_sediment')))

def build_trial_patch(world,x,y,*,seed=16062026,count=8,span_km=144.):
    if not 0<=count<=64 or span_km<=0: raise ValueError('invalid trial parameters')
    c=world.cell(x,y)
    if c['seal_class']!=0 or c['surface_class']!=1: raise ValueError('trial placement only for resolved non-seal land')
    rng=random.Random(int.from_bytes(hashlib.sha256(f'{seed}:{x}:{y}'.encode()).digest()[:8],'big'))
    z=c['substrate_km']; fields=[]; geom=[]; bodies=[]
    for i in range(count):
        family=rng.choice((*FAMILIES,'deep_basin','vector_field','floating_body'))
        px=rng.uniform(-span_km/2,span_km/2); py=rng.uniform(-span_km/2,span_km/2)
        radius=rng.choice((1,2,3,5,8,13,21,34)); radius=min(radius,span_km/4)
        ident=f'trial:{x}:{y}:{i}:{family}'
        if family=='deep_basin':
            geom.append(LocalAnomaly(ident,(px,py,z),(radius,radius,21),surface_delta_km=-rng.uniform(10,20)))
        elif family=='vector_field':
            geom.append(LocalAnomaly(ident,(px,py,z+5),(radius,radius,8),delta_g=(rng.uniform(-1,1),rng.uniform(-1,1),rng.uniform(-3,3))))
        elif family=='floating_body':
            height=z+rng.uniform(8,40); bodies.append(FloatingBody(ident,(px,py,height),(radius,radius,max(.1,radius/8)),c['land_rock_candidate']))
        else:
            pz=z+rng.choice((-8,-2,0,2,8)); fields.append(EnvironmentAnomaly(ident,(px,py,pz),(radius,radius,max(1,radius/2)),FAMILIES[family],(CANDIDATES[family],) if family in CANDIDATES else ()))
    return world.patch(x,y,seed=seed,anomalies=tuple(geom),floating_bodies=tuple(bodies),environment_anomalies=tuple(fields),atmosphere=Atmosphere(reference_z_km=z,temperature_k=float(world.field('temperature_mean_c_v10')[y,x])+273.15) if math.isfinite(float(world.field('temperature_mean_c_v10')[y,x])) else Atmosphere(reference_z_km=z))

def basin_scenario(*,depth_km=20.,gravity_g=10.,temperature_c=-50.,radius_km=34.):
    """Co-located synthetic basin and anomalous material fields; no world placement."""
    from world import LocalPatch
    if min(depth_km,radius_km)<=0 or gravity_g<0: raise ValueError('invalid basin')
    z=-depth_km
    fields=(
        EnvironmentAnomaly('crystal_trial',(0,0,z+1),(radius_km/3,radius_km/3,2),FAMILIES['air_crystallization'],('air_crystal',)),
        EnvironmentAnomaly('hot_trial',(0,0,z+1),(radius_km/3,radius_km/3,2),FAMILIES['fluid_transmutation'],('hot_fluid_precipitate',)),
        EnvironmentAnomaly('rock_trial',(0,0,z-1),(radius_km/2,radius_km/2,2),(('structural_reinforcement',1.),('ether_binding',1.)),('reinforced_lattice','ether_binding_rock')),
    )
    return LocalPatch((0,0),0,gravity_g,11,anomalies=(LocalAnomaly('synthetic_basin',(0,0,0),(radius_km,radius_km,depth_km),surface_delta_km=-depth_km),),confirmed_dry=True,atmosphere=Atmosphere(temperature_k=temperature_c+273.15),environment_anomalies=fields)
