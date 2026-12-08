"""Explicit ideal-mixture reference only; not real-fluid or phase equilibrium.
No default composition, no inferred stocks, no metaphysical conversion rule.
All units are SI. Moles refer to explicitly supplied molecular components.
"""
from dataclasses import dataclass
import math
from typing import Mapping
from thermodynamics import R

@dataclass(frozen=True)
class Component:
    id: str
    molar_mass_kg: float
    cv_j_mol_k: float | None = None

    def __post_init__(self):
        if not self.id or not math.isfinite(self.molar_mass_kg) or self.molar_mass_kg <= 0:
            raise ValueError('invalid component')
        if self.cv_j_mol_k is not None and (not math.isfinite(self.cv_j_mol_k) or self.cv_j_mol_k <= 0):
            raise ValueError('invalid heat capacity')

@dataclass(frozen=True)
class Amount:
    component: Component
    moles: float

    def __post_init__(self):
        if not math.isfinite(self.moles) or self.moles < 0:
            raise ValueError('invalid component inventory')

@dataclass(frozen=True)
class IdealMixture:
    amounts: tuple[Amount, ...]

    def __post_init__(self):
        if len({a.component.id for a in self.amounts}) != len(self.amounts):
            raise ValueError('duplicate component')

    def state(self, temperature_k: float, volume_m3: float) -> dict:
        positive(temperature_k, volume_m3)
        parts = {}
        mass = {}
        for a in self.amounts:
            parts[a.component.id] = finite(a.moles * R * temperature_k / volume_m3, a.moles != 0)
            mass[a.component.id] = finite(a.moles * a.component.molar_mass_kg, a.moles != 0)
        total = math.fsum(parts.values())
        return dict(status='ideal_gas_reference_not_phase_validation', pressure_pa=total,
                    partial_pressures_pa=parts, density_kg_m3=finite(math.fsum(mass.values())/volume_m3, bool(total)),
                    component_mass_kg=mass, phase_equilibrium_solved=False)

    def energy_change(self, start_k: float, end_k: float) -> float | None:
        """Constant Cv, fixed composition and volume; not absolute internal energy."""
        positive(start_k, end_k)
        if start_k == end_k:
            return 0.
        active = [a for a in self.amounts if a.moles > 0]
        if any(a.component.cv_j_mol_k is None for a in active):
            return None
        cv = math.fsum(a.moles*a.component.cv_j_mol_k for a in active)
        result = cv*(end_k-start_k)
        if not math.isfinite(result) or (cv != 0 and result == 0):
            raise ArithmeticError('energy outside numeric scope')
        return result

    def diffusive_column(self, temperature_k: float, reference_partial_pa: Mapping[str,float], work_j_kg: float) -> dict:
        """Independent ideal components, isothermal diffusive equilibrium.
        W = integral g_z dz. No mixing dynamics, inventory or global equilibrium.
        """
        positive(temperature_k)
        if not math.isfinite(work_j_kg): raise ValueError('invalid work')
        if set(reference_partial_pa) != {a.component.id for a in self.amounts}:
            raise ValueError('explicit partial pressure required for each component')
        parts = {}; density = {}
        for a in self.amounts:
            c=a.component; p=reference_partial_pa[c.id]
            if not math.isfinite(p) or p < 0: raise ValueError('invalid reference pressure')
            try:
                if p == 0: q=0.
                elif work_j_kg == 0: q=p
                else: q=finite(math.exp(math.log(p)+c.molar_mass_kg*work_j_kg/(R*temperature_k)),True)
                rho=finite(q*c.molar_mass_kg/(R*temperature_k), q!=0)
            except (OverflowError, ArithmeticError):
                return dict(status='outside_numeric_scope', pressure_pa=None, partial_pressures_pa=None,
                            density_kg_m3=None, phase_equilibrium_solved=False, inventory_solved=False)
            parts[c.id]=q; density[c.id]=rho
        try:
            total=math.fsum(parts.values()); rho=math.fsum(density.values())
        except OverflowError:
            return dict(status='outside_numeric_scope', pressure_pa=None, partial_pressures_pa=None,
                        density_kg_m3=None, phase_equilibrium_solved=False, inventory_solved=False)
        return dict(status='ideal_diffusive_reference_not_phase_validation', pressure_pa=total,
                    partial_pressures_pa=parts,density_kg_m3=rho,phase_equilibrium_solved=False,inventory_solved=False)

def positive(*values):
    if not all(math.isfinite(v) and v > 0 for v in values): raise ValueError('invalid positive quantity')

def finite(value, nonzero):
    if not math.isfinite(value) or (nonzero and value==0): raise ArithmeticError('outside numeric scope')
    return value

@dataclass(frozen=True)
class EnergyReservoir:
    """An explicit typed stock, no implicit equivalence of unlike energies."""
    nature: str
    unit: str
    amount: float

    def __post_init__(self):
        if not self.nature or not self.unit or not math.isfinite(self.amount) or self.amount<0:
            raise ValueError('invalid energy reservoir')
        if self.nature == 'physical' and self.unit != 'J':
            raise ValueError('physical energy uses joules')

    def transfer_to(self, destination: 'EnergyReservoir', amount: float) -> tuple['EnergyReservoir','EnergyReservoir']:
        if (self.nature,self.unit)!=(destination.nature,destination.unit):
            raise ValueError('conversion rule required for unlike energies')
        if not math.isfinite(amount) or amount<0 or amount>self.amount:
            raise ValueError('invalid transfer')
        from stock_math import transfer
        a,b=transfer(self.amount,destination.amount,amount)
        return EnergyReservoir(self.nature,self.unit,a),EnergyReservoir(destination.nature,destination.unit,b)
