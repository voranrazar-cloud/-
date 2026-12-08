"""Explicit ideal Raoult-law vapour/liquid flash and typed energy audit.

This is a numerical reference model, not a universal material law. Every
component's saturation pressure and latent heat are supplied explicitly.
No default chemistry, EOS mixing rule, solid phase, or metaphysical conversion.
"""
from dataclasses import dataclass
import math
from typing import Mapping
from mixture_reference import Amount
from stock_math import checked_delta, TRANSFER_RTOL


@dataclass(frozen=True)
class Volatility:
    saturation_pressure_pa: float
    latent_heat_j_mol: float | None = None

    def __post_init__(self):
        if not math.isfinite(self.saturation_pressure_pa) or self.saturation_pressure_pa <= 0:
            raise ValueError("saturation pressure must be finite and positive")
        if self.latent_heat_j_mol is not None and (
            not math.isfinite(self.latent_heat_j_mol) or self.latent_heat_j_mol < 0
        ):
            raise ValueError("latent heat must be finite and nonnegative")


@dataclass(frozen=True)
class PhaseMixture:
    amounts: tuple[Amount, ...]
    volatility: Mapping[str, Volatility]

    def __post_init__(self):
        ids = {a.component.id for a in self.amounts}
        if len(ids) != len(self.amounts):
            raise ValueError("duplicate component")
        if set(self.volatility) != ids:
            raise ValueError("explicit volatility required for every component")

    def flash(self, temperature_k: float, pressure_pa: float) -> dict:
        if not all(math.isfinite(v) and v > 0 for v in (temperature_k, pressure_pa)):
            raise ValueError("temperature and pressure must be finite and positive")
        try:
            total = math.fsum(a.moles for a in self.amounts)
        except OverflowError:
            return self._unresolved("outside_numeric_scope")
        if total == 0:
            return dict(status="empty_inventory", vapor_fraction=None,
                        vapor_moles={}, liquid_moles={}, vapor_composition={},
                        liquid_composition={}, phase_equilibrium_solved=True,
                        phase_model="ideal_raoult_trial")
        z = {}
        for a in self.amounts:
            fraction = a.moles / total
            if a.moles > 0 and fraction == 0:
                return self._unresolved("outside_numeric_scope")
            z[a.component.id] = fraction
        k = {}
        for cid, props in self.volatility.items():
            logk = math.log(props.saturation_pressure_pa) - math.log(pressure_pa)
            if logk > math.log(float.fromhex("0x1.fffffffffffffp+1023")) or logk < math.log(float.fromhex("0x0.0000000000001p-1022")):
                return self._unresolved("outside_numeric_scope")
            kval = math.exp(logk)
            if kval == 0 or not math.isfinite(kval):
                return self._unresolved("outside_numeric_scope")
            k[cid] = kval

        def rr(beta):
            return math.fsum(z[cid] * (k[cid] - 1.0) /
                             (1.0 + beta * (k[cid] - 1.0)) for cid in z)

        try:
            f0, f1 = rr(0.0), rr(1.0)
        except (OverflowError, ZeroDivisionError):
            return self._unresolved("outside_numeric_scope")
        if all(value == 1.0 for value in k.values()):
            return dict(status="phase_split_underdetermined", vapor_fraction=None,
                        vapor_moles=None, liquid_moles=None, vapor_composition=None,
                        liquid_composition=None, k_values=k,
                        phase_equilibrium_solved=False, phase_model="ideal_raoult_trial")
        if f0 <= 0:
            beta, status = 0.0, "liquid_only"
        elif f1 >= 0:
            beta, status = 1.0, "vapor_only"
        else:
            lo, hi = 0.0, 1.0
            try:
                for _ in range(100):
                    mid = lo + (hi - lo) * 0.5
                    if rr(mid) > 0:
                        lo = mid
                    else:
                        hi = mid
            except (OverflowError, ZeroDivisionError):
                return self._unresolved("outside_numeric_scope")
            beta, status = lo + (hi - lo) * 0.5, "two_phase"

        try:
            xraw = {cid: z[cid] / (1.0 + beta * (k[cid] - 1.0)) for cid in z}
            xsum = math.fsum(xraw.values())
            x = {cid: value / xsum for cid, value in xraw.items()}
            yraw = {cid: k[cid] * x[cid] for cid in z}
            ysum = math.fsum(yraw.values())
            y = {cid: value / ysum for cid, value in yraw.items()}
            vapor = {cid: total * beta * y[cid] for cid in z}
            liquid = {cid: total * (1.0 - beta) * x[cid] for cid in z}
        except (OverflowError, ZeroDivisionError):
            return self._unresolved("outside_numeric_scope")
        if any(not math.isfinite(v) for v in (*vapor.values(), *liquid.values())):
            return self._unresolved("outside_numeric_scope")
        balances = {cid: math.fsum((vapor[cid], liquid[cid], -a.moles))
                    for cid, a in ((a.component.id, a) for a in self.amounts)}
        original = {a.component.id: a.moles for a in self.amounts}
        if any(not math.isclose(math.fsum((vapor[cid], liquid[cid])), original[cid],
                                rel_tol=1e-10, abs_tol=0.0) for cid in balances):
            raise ArithmeticError("component balance")
        latent = None
        if all(self.volatility[cid].latent_heat_j_mol is not None for cid in z):
            latent = math.fsum(vapor[cid] * self.volatility[cid].latent_heat_j_mol for cid in z)
            if not math.isfinite(latent):
                return self._unresolved("outside_numeric_scope")
        return dict(status=status, vapor_fraction=beta, vapor_moles=vapor,
                    liquid_moles=liquid, vapor_composition=y, liquid_composition=x,
                    k_values=k, component_balance_mol=balances,
                    vaporization_energy_required_j=latent,
                    phase_equilibrium_solved=True,
                    phase_model="ideal_raoult_trial_not_real_fluid_validation",
                    assumptions=("ideal_vapor", "ideal_liquid", "supplied_saturation_pressures",
                                  "isothermal_isobaric_flash", "no_solid_phase"))

    @staticmethod
    def _unresolved(status):
        return dict(status=status, vapor_fraction=None, vapor_moles=None,
                    liquid_moles=None, vapor_composition=None, liquid_composition=None,
                    phase_equilibrium_solved=False,
                    phase_model="ideal_raoult_trial_not_real_fluid_validation")


@dataclass(frozen=True)
class EnergyAccount:
    """One typed energy stock. Unlike natures/units never combine implicitly."""
    nature: str
    unit: str
    amount: float

    def __post_init__(self):
        if not self.nature or not self.unit or not math.isfinite(self.amount) or self.amount < 0:
            raise ValueError("invalid energy account")
        if self.nature == "physical" and self.unit != "J":
            raise ValueError("physical energy must use joules")

    def transfer(self, destination: "EnergyAccount", amount: float):
        if (self.nature, self.unit) != (destination.nature, destination.unit):
            raise ValueError("explicit conversion mechanism required")
        if not math.isfinite(amount) or amount < 0 or amount > self.amount:
            raise ValueError("invalid transfer")
        source, sink = checked_delta(self.amount, -amount), checked_delta(destination.amount, amount)
        return (EnergyAccount(self.nature, self.unit, source),
                EnergyAccount(destination.nature, destination.unit, sink))


def audit_energy(accounts_before: tuple[EnergyAccount, ...],
                 accounts_after: tuple[EnergyAccount, ...],
                 external_in: Mapping[tuple[str, str], float] | None = None,
                 external_out: Mapping[tuple[str, str], float] | None = None) -> dict:
    """Audit each (nature, unit) independently; no cross-domain summation."""
    external_in, external_out = external_in or {}, external_out or {}

    def totals(items):
        grouped = {}
        for item in items:
            key = (item.nature, item.unit)
            grouped.setdefault(key, []).append(item.amount)
        return {key: math.fsum(values) for key, values in grouped.items()}

    before, after = totals(accounts_before), totals(accounts_after)
    keys = set(before) | set(after) | set(external_in) | set(external_out)
    residuals = {}
    for key in keys:
        incoming, outgoing = external_in.get(key, 0.0), external_out.get(key, 0.0)
        if not math.isfinite(incoming) or incoming < 0 or not math.isfinite(outgoing) or outgoing < 0:
            raise ValueError("invalid external energy flow")
        initial = before.get(key, 0.0)
        expected = initial
        try:
            if incoming:
                expected = checked_delta(expected, incoming)
            if outgoing:
                expected = checked_delta(expected, -outgoing)
        except ArithmeticError as exc:
            raise ArithmeticError("energy flow below inventory precision or exceeds stock") from exc
        actual_delta = math.fsum((after.get(key, 0.0), -initial))
        expected_delta = math.fsum((incoming, -outgoing))
        if not math.isclose(actual_delta, expected_delta, rel_tol=TRANSFER_RTOL, abs_tol=0.0):
            raise ArithmeticError("energy balance or unrepresentable flow")
        residuals[key] = math.fsum((actual_delta, -expected_delta))
    return {"balanced": True, "residual_by_nature_and_unit": residuals,
            "cross_domain_conversion": "not_permitted_without_explicit_rule"}
