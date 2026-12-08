"""Explicit mass-balanced trial transformations in a bounded material inventory.
Not a kinetics, chemistry, energy-conservation or global transport solver.
Queries do not mutate inventories. All input/output reservoirs are explicit.
"""
from dataclasses import dataclass
from typing import Mapping
import math
from stock_math import transfer, debit_energy

@dataclass(frozen=True)
class Transformation:
    id:str
    input_material:str
    output_material:str
    candidate_id:str
    energy_j_per_kg:float
    def __post_init__(self):
        if not all((self.id,self.input_material,self.output_material,self.candidate_id)) or self.input_material==self.output_material or not math.isfinite(self.energy_j_per_kg) or self.energy_j_per_kg<0:
            raise ValueError('invalid rule')

def apply(rule:Transformation,inventory:Mapping[str,float],requested_kg:float,energy_available_j:float,environment:dict)->dict:
    if not all(math.isfinite(v) and v>=0 for v in (*inventory.values(),requested_kg,energy_available_j)):
        raise ValueError('invalid inventory or budget')
    stocks=dict(inventory); states={c['id']:c['status'] for c in environment.get('material_candidates',())}
    state=states.get(rule.candidate_id,'requirements_unresolved')
    amount=0.
    if state=='candidate_requirements_met':
        amount=min(requested_kg,stocks.get(rule.input_material,0.),energy_available_j/rule.energy_j_per_kg if rule.energy_j_per_kg else requested_kg)
    used=amount*rule.energy_j_per_kg
    if amount>0:
        stocks[rule.input_material], stocks[rule.output_material] = transfer(
            stocks[rule.input_material], stocks.get(rule.output_material,0.), amount)
    remaining=debit_energy(energy_available_j,used)
    if not all(math.isfinite(v) for v in stocks.values()): raise ValueError('inventory overflow')
    if not math.isclose(math.fsum(inventory.values()),math.fsum(stocks.values()),rel_tol=1e-12,abs_tol=1e-12): raise ArithmeticError('mass balance failure')
    return {'rule':rule.id,'condition_status':state,'converted_kg':amount,'inventory_kg':stocks,'energy_budget_used_j':used,'energy_budget_remaining_j':remaining,'mass_balance_kg':math.fsum(stocks.values())-math.fsum(inventory.values()),'energy_conservation_solved':False,'status':'explicit_trial_conversion_not_equilibrium'}
