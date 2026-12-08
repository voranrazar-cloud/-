"""Intensity-dependent exchange capabilities, not a physical flux solver."""
from dataclasses import dataclass
from typing import Literal
import math

Direction = Literal['into_gaia','out_of_gaia','bidirectional']

@dataclass(frozen=True)
class ExchangeMode:
    id: str
    nature: str
    direction: Direction
    onset: float
    full_at: float
    channels: tuple[tuple[str,float],...]=()

    def __post_init__(self):
        if not self.id or not self.nature or self.direction not in ('into_gaia','out_of_gaia','bidirectional'):
            raise ValueError('invalid exchange mode')
        if not all(math.isfinite(v) for v in (self.onset,self.full_at)) or not 0<=self.onset<self.full_at:
            raise ValueError('invalid intensity interval')
        if len({k for k,_ in self.channels})!=len(self.channels) or any(not k or not math.isfinite(v) for k,v in self.channels):
            raise ValueError('invalid exchange channels')

    def activation(self,intensity:float)->float:
        t=max(0.,min(1.,(intensity-self.onset)/(self.full_at-self.onset)))
        return t*t*(3-2*t)

@dataclass(frozen=True)
class ExchangeProfile:
    strength: float
    proximity: float
    permeability: float
    modes: tuple[ExchangeMode,...]=()

    def __post_init__(self):
        if not all(math.isfinite(v) for v in (self.strength,self.proximity,self.permeability)) or self.strength<0 or not 0<=self.proximity<=1 or not 0<=self.permeability<=1:
            raise ValueError('invalid coupling parameters')
        if len({m.id for m in self.modes})!=len(self.modes):
            raise ValueError('duplicate exchange mode')

    @property
    def coupling(self)->float:
        return self.strength*self.proximity*self.permeability

    def evaluate(self,weight:float,base_channels:tuple[tuple[str,float],...]=())->tuple[tuple[tuple[str,float],...],dict]:
        if not math.isfinite(weight) or not 0<=weight<=1: raise ValueError('invalid field weight')
        intensity=self.coupling*weight
        # EnvironmentAnomaly applies the spatial weight later, exactly once.
        values={k:v*self.coupling for k,v in base_channels} if intensity>0 else {}
        records=[]
        for mode in self.modes:
            a=mode.activation(intensity)
            if a<=0: continue
            for k,v in mode.channels:
                values[k]=values.get(k,0.)+v*self.coupling*a
            records.append({'id':mode.id,'nature':mode.nature,'direction':mode.direction,'activation':a,'channels':{k:v*intensity*a for k,v in mode.channels}})
        if any(not math.isfinite(v) for v in values.values()): raise ValueError('exchange channel overflow')
        return tuple(sorted(values.items())),{'intensity':intensity,'strength':self.strength,'proximity':self.proximity,'permeability':self.permeability,'active_modes':records,'flux_solved':False,'status':'trial_capabilities_not_transfer'}


def parse_profile(raw:dict|None)->ExchangeProfile|None:
    if raw is None: return None
    return ExchangeProfile(raw['strength'],raw['proximity'],raw['permeability'],tuple(ExchangeMode(**{**m,'channels':tuple(tuple(c) for c in m.get('channels',()))}) for m in raw.get('modes',())))
