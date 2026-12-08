"""Sparse chronological changes of an explicitly supplied local basin inventory.
Replay uses the existing basin solver; elapsed time alone does not produce matter.
"""
from dataclasses import dataclass, asdict
import math
from typing import Iterable
from basin import BasinState, Column, PressureCoupling, step
from material_exchange import Transformation
from world import LocalPatch

@dataclass(frozen=True)
class BasinEvent:
    id: str
    year: float
    incoming_gas_kg: float = 0.
    requested_kg: float = 0.
    energy_j: float = 0.
    source: str = 'scenario'
    def __post_init__(self):
        if not self.id or not self.source or not math.isfinite(self.year) or not all(math.isfinite(v) and v >= 0 for v in (self.incoming_gas_kg, self.requested_kg, self.energy_j)):
            raise ValueError('invalid event')

@dataclass(frozen=True)
class BasinHistory:
    initial_year: float
    initial: BasinState
    events: tuple[BasinEvent, ...] = ()
    def __post_init__(self):
        if not math.isfinite(self.initial_year): raise ValueError('invalid initial year')
        if len({e.id for e in self.events}) != len(self.events): raise ValueError('duplicate event id')
        if any(e.year < self.initial_year for e in self.events) or any(b.year < a.year for a,b in zip(self.events,self.events[1:])): raise ValueError('events must be chronological')
    def replay(self, column: Column, patch: LocalPatch, x: float, y: float, year: float, rule: Transformation, coupling: PressureCoupling | None = None) -> dict:
        if not math.isfinite(year) or year < self.initial_year: raise ValueError('query predates initial state')
        state=self.initial; records=[]; supplied=[]; energy=[]
        for event in self.events:
            if event.year > year: break
            result=step(column,patch,x,y,event.year,state,rule,event.requested_kg,event.energy_j,coupling,event.incoming_gas_kg)
            if result['before']['bottom_pressure_pa'] is None or result['after']['bottom_pressure_pa'] is None:
                raise ValueError(f'event {event.id}: atmospheric state unresolved')
            state=BasinState(**result['state']); supplied.append(event.incoming_gas_kg); energy.append(result['conversion']['energy_budget_used_j'])
            records.append({'event':asdict(event),'converted_kg':result['conversion']['converted_kg'],'state':asdict(state),'pressure_pa':result['after']['bottom_pressure_pa'],'threshold_pa':result['effective_pressure_threshold_pa']})
        balance=math.fsum((state.gas_kg,state.deposit_kg,-self.initial.gas_kg,-self.initial.deposit_kg,-math.fsum(supplied)))
        if not math.isclose(balance,0.,abs_tol=max(1e-8,1e-12*(state.gas_kg+state.deposit_kg))): raise ArithmeticError('history mass balance')
        return {'year':year,'state':asdict(state),'events':records,'incoming_gas_kg':math.fsum(supplied),'energy_used_j':math.fsum(energy),'mass_balance_kg':balance,'atmosphere':column.state(state.gas_kg),'status':'explicit_events_not_continuous_kinetics'}
    @classmethod
    def from_records(cls, initial_year: float, initial: BasinState, records: Iterable[dict]):
        return cls(initial_year,initial,tuple(BasinEvent(**r) for r in records))
