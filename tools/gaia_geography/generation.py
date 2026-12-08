"""Deterministic map-space generation inputs. No physical projection is implied."""
from dataclasses import dataclass
import hashlib
import math
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from world import World

CONTINUOUS = ('substrate_km', 'gravity_g', 'temperature_mean_c_v10',
              'temperature_amplitude_c_v10', 'precipitation_v10',
              'precipitation_v11', 'pet_v11', 'wind_x_m_s_v11', 'wind_y_m_s_v11')
CATEGORICAL = ('surface_class', 'seal_class', 'land_lithotype_trial',
               'marine_lithotype_trial', 'lithotype_provenance',
               'geological_process_flags_v14', 'anomalous_material_trial_v14',
               'drainage_basin_id', 'flow_direction_d8', 'flow_accumulation_pixels',
               'water_pressure_gpa')

@dataclass(frozen=True)
class Tile:
    """Dyadic tile: level 0 = source cell, level n = 2**-n cell widths."""
    level: int
    x: int
    y: int
    def __post_init__(self):
        if any(type(v) is not int or v < 0 for v in (self.level, self.x, self.y)) or self.level > 32:
            raise ValueError('invalid tile address (level 0..32 is a numeric implementation limit)')
    def bounds(self):
        scale = 2**self.level
        return self.x/scale, self.y/scale, (self.x+1)/scale, (self.y+1)/scale
    def children(self):
        return tuple(Tile(self.level+1, 2*self.x+dx, 2*self.y+dy)
                     for dy in (0,1) for dx in (0,1))

@dataclass(frozen=True)
class DetailProfile:
    seed: int = 22062026
    relief_amplitude_km: float = .3
    def __post_init__(self):
        if type(self.seed) is not int or not math.isfinite(self.relief_amplitude_km) or self.relief_amplitude_km < 0:
            raise ValueError('invalid profile')

class GenerationSource:
    """Lazy source sampling, stable across tiles and query order.

    x/y are source-image edge coordinates; cell (i,j) center is (i+.5,j+.5).
    Map edges are not identified with each other. Class changes are intentional
    macro boundaries; finer coastlines and the physical projection remain unknown.
    """
    def __init__(self, world: 'World', profile: DetailProfile = DetailProfile()):
        self.world = world
        self.profile = profile
        self.height, self.width = world.manifest['shape_yx']
    def _anchor(self, x, y):
        if not (math.isfinite(x) and math.isfinite(y) and 0 <= x <= self.width and 0 <= y <= self.height):
            raise ValueError('outside source map')
        return min(int(x), self.width-1), min(int(y), self.height-1)
    def _stencil(self, x, y):
        u=max(0.,min(self.width-1.,x-.5)); v=max(0.,min(self.height-1.,y-.5))
        i,j=math.floor(u),math.floor(v); a,b=u-i,v-j
        return tuple((min(i+dx,self.width-1), min(j+dy,self.height-1), w)
                     for dx,dy,w in ((0,0,(1-a)*(1-b)),(1,0,a*(1-b)),(0,1,(1-a)*b),(1,1,a*b)) if w>0)
    def _value(self, name, i, j):
        v=self.world.field(name)[j,i].item()
        return v if math.isfinite(v) else None
    def _blend(self, name, stencil, anchor, domain):
        # Do not smear 100g seal or marine depth across unrelated domains.
        values=[]
        for i,j,w in stencil:
            if (self._value('surface_class',i,j),self._value('seal_class',i,j)) != domain:
                continue
            v=self._value(name,i,j)
            if v is not None: values.append((v,w))
        if not values: return self._value(name,*anchor)
        return math.fsum(v*w for v,w in values)/math.fsum(w for _,w in values)
    def _random(self, octave, i, j):
        key=f'gaia-detail-v1:{self.profile.seed}:{octave}:{i}:{j}'.encode()
        return 2*int.from_bytes(hashlib.sha256(key).digest()[:8],'big')/(2**64-1)-1
    def _noise(self, x, y, octave):
        s=2**octave; u,v=x*s,y*s; i,j=math.floor(u),math.floor(v)
        a,b=u-i,v-j; a=a*a*(3-2*a); b=b*b*(3-2*b)
        return math.fsum(self._random(octave,i+dx,j+dy)*w for dx,dy,w in
                        ((0,0,(1-a)*(1-b)),(1,0,a*(1-b)),(0,1,(1-a)*b),(1,1,a*b)))
    def _relief(self,x,y,stencil):
        # Residual preserves every source center. Global coordinates, not tile seeds.
        return self.profile.relief_amplitude_km * math.fsum(
            weight*(self._noise(x,y,k)-math.fsum(w*self._noise(i+.5,j+.5,k) for i,j,w in stencil))/2
            for k,weight in ((3,.5),(5,.3),(7,.2)))
    def sample(self,x:float,y:float)->dict:
        anchor=self._anchor(x,y); stencil=self._stencil(x,y)
        sc,seal=(self._value(n,*anchor) for n in ('surface_class','seal_class'))
        domain=(sc,seal)
        raw={n:self._value(n,*anchor) for n in CATEGORICAL}
        # Special areas remain exact at source resolution pending authored geometry.
        fields={n:(self._value(n,*anchor) if seal else self._blend(n,stencil,anchor,domain)) for n in CONTINUOUS}
        delta=self._relief(x,y,stencil) if sc==1 and seal==0 else 0.
        return {'map_xy':[x,y], 'anchor_xy':list(anchor), 'fields':{**fields,**raw},
                'scenario_surface_km':fields['substrate_km']+delta,
                'relief_detail_km':delta,
                'gravity_vector_g':None if seal==1 else [0.,0.,-fields['gravity_g']],
                'geometry_status':('ring_vector_unresolved' if seal==1 else 'protected_seal' if seal else
                                   'visible_land_macro_prior' if sc==1 else 'archipelago_unresolved' if sc==2 else 'water_or_unresolved'),
                'local_water_state':'unknown', 'climate_validated':False,
                'planar_placement':'not_generated', 'projection':None,
                'detail_status':'opt_in_scenario_not_canon', 'profile_seed':self.profile.seed}
    def tile(self, address:Tile, intervals:int=4)->dict:
        if type(intervals) is not int or not 1<=intervals<=128 or intervals & (intervals-1):
            raise ValueError('intervals must be a power of two in 1..128')
        x0,y0,x1,y1=address.bounds()
        self._anchor(x0,y0); self._anchor(x1,y1)
        if x0>=self.width or y0>=self.height: raise ValueError('tile outside map')
        # Dyadic vertices are bit-identical at neighboring and parent/child boundaries.
        d=2**address.level*intervals
        samples=[[self.sample((address.x*intervals+i)/d,(address.y*intervals+j)/d)
                  for i in range(intervals+1)] for j in range(intervals+1)]
        return {'address':[address.level,address.x,address.y], 'bounds_map':list(address.bounds()),'vertices':samples}

    def sample_volume(self,x:float,y:float,z_km:float,year:float,bramfatura)->dict:
        """Explicit opt-in to a map-space planar scenario; no modification of base fields."""
        if bramfatura.shape!=(self.height,self.width): raise ValueError('incompatible map shape')
        result=self.sample(x,y)
        result['bramfatura']=bramfatura.at(x,y,z_km,year)
        result['planar_placement']='procedural_prior_not_canon'
        return result

    def volume_tile(self,address:Tile,z_km:float,year:float,bramfatura,intervals:int=4)->dict:
        if bramfatura.shape!=(self.height,self.width): raise ValueError('incompatible map shape')
        result=self.tile(address,intervals)
        for row in result['vertices']:
            for vertex in row:
                vertex['bramfatura']=bramfatura.at(*vertex['map_xy'],z_km,year)
                vertex['planar_placement']='procedural_prior_not_canon'
        return result
