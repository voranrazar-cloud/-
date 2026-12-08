"""Classical Peng–Robinson 1978 mixture EOS.

All critical data, composition, and every binary kij are explicit inputs.
This module is independent of the legacy pseudo-pure dry-air column.
"""
from dataclasses import dataclass
import math
from typing import Mapping

R = 8.31446261815324
OMEGA_A = 0.4572355289
OMEGA_B = 0.0777960739
SQRT2 = math.sqrt(2.0)


@dataclass(frozen=True)
class PRComponent:
    id: str
    critical_temperature_k: float
    critical_pressure_pa: float
    acentric_factor: float

    def __post_init__(self):
        values = (self.critical_temperature_k, self.critical_pressure_pa,
                  self.acentric_factor)
        if not self.id or not all(math.isfinite(v) for v in values):
            raise ValueError("invalid PR component")
        if self.critical_temperature_k <= 0 or self.critical_pressure_pa <= 0:
            raise ValueError("critical temperature and pressure must be positive")


@dataclass(frozen=True)
class PRRoot:
    z_factor: float
    molar_volume_m3_mol: float
    mechanically_stable: bool
    dp_dv_pa_mol_m3: float
    ln_phi: Mapping[str, float]
    phi: Mapping[str, float]
    fugacity_pa: Mapping[str, float]
    residual_gibbs_rt: float


@dataclass(frozen=True)
class PRState:
    temperature_k: float
    pressure_pa: float
    composition: Mapping[str, float]
    a_mix_pa_m6_mol2: float
    b_mix_m3_mol: float
    A: float
    B: float
    roots: tuple[PRRoot, ...]
    stable_roots: tuple[PRRoot, ...]


def _cuberoot(value: float) -> float:
    return math.copysign(abs(value) ** (1.0 / 3.0), value)


def _real_cubic_roots(c2: float, c1: float, c0: float) -> tuple[float, ...]:
    """Real roots of x^3+c2*x^2+c1*x+c0 using a scaled Cardano solve."""
    p = c1 - c2 * c2 / 3.0
    q = 2.0 * c2 ** 3 / 27.0 - c2 * c1 / 3.0 + c0
    half_q = q * 0.5
    third_p = p / 3.0
    discriminant = half_q * half_q + third_p * third_p * third_p
    scale = max(1.0, abs(half_q * half_q), abs(third_p * third_p * third_p))
    tolerance = 64.0 * math.ulp(scale)
    shift = c2 / 3.0
    if discriminant > tolerance:
        root = math.sqrt(discriminant)
        value = _cuberoot(-half_q + root) + _cuberoot(-half_q - root) - shift
        return (value,)
    if discriminant >= -tolerance:
        u = _cuberoot(-half_q)
        values = (2.0 * u - shift, -u - shift)
    elif p < 0:
        radius = 2.0 * math.sqrt(-third_p)
        argument = (3.0 * q / (2.0 * p)) * math.sqrt(-3.0 / p)
        angle = math.acos(max(-1.0, min(1.0, argument))) / 3.0
        values = tuple(radius * math.cos(angle - 2.0 * math.pi * k / 3.0) - shift
                       for k in range(3))
    else:
        values = (-shift,)
    ordered = []
    for value in sorted(values):
        if not ordered or not math.isclose(value, ordered[-1], rel_tol=1e-12, abs_tol=1e-14):
            ordered.append(value)
    return tuple(ordered)


class PengRobinsonMixture:
    """PR78 with classical quadratic-a / linear-b van der Waals mixing.

    kij is a mapping from unordered (component_id, component_id) pairs.
    Every unlike pair must be explicitly supplied; no silent kij=0 default.
    """

    def __init__(self, components: tuple[PRComponent, ...],
                 kij: Mapping[tuple[str, str], float]):
        if not components or len({c.id for c in components}) != len(components):
            raise ValueError("components must be nonempty and uniquely identified")
        self.components = tuple(components)
        self.ids = tuple(c.id for c in components)
        expected_pairs = {self._pair(self.ids[i], self.ids[j])
                          for i in range(len(self.ids)) for j in range(i + 1, len(self.ids))}
        supplied = {}
        for pair, value in kij.items():
            if not isinstance(pair, tuple) or len(pair) != 2 or pair[0] == pair[1]:
                raise ValueError("kij keys must be unlike component pairs")
            key = self._pair(*pair)
            if key not in expected_pairs or not math.isfinite(value):
                raise ValueError("unknown pair or non-finite kij")
            if key in supplied and supplied[key] != value:
                raise ValueError("conflicting asymmetric kij")
            supplied[key] = value
        if set(supplied) != expected_pairs:
            raise ValueError("explicit kij required for every unlike pair")
        self.kij = supplied

    @staticmethod
    def _pair(first: str, second: str) -> tuple[str, str]:
        return tuple(sorted((first, second)))

    @staticmethod
    def _normalize(composition: Mapping[str, float], ids: tuple[str, ...]) -> dict[str, float]:
        if set(composition) != set(ids):
            raise ValueError("composition must explicitly cover every component")
        values = {}
        for cid in ids:
            value = composition[cid]
            if not math.isfinite(value) or value < 0:
                raise ValueError("mole fractions must be finite and nonnegative")
            values[cid] = value
        total = math.fsum(values.values())
        if not math.isfinite(total) or total <= 0:
            raise ValueError("composition must have positive total")
        normalized = {cid: values[cid] / total for cid in ids}
        if any(values[cid] > 0 and normalized[cid] == 0 for cid in ids):
            raise ArithmeticError("composition outside numeric scope")
        return normalized

    @staticmethod
    def _pure_parameters(component: PRComponent, temperature_k: float) -> tuple[float, float]:
        tr = temperature_k / component.critical_temperature_k
        omega = component.acentric_factor
        if omega <= 0.491:
            kappa = 0.37464 + 1.54226 * omega - 0.26992 * omega * omega
        else:
            kappa = (0.379642 + 1.48503 * omega - 0.164423 * omega * omega
                     + 0.016666 * omega ** 3)
        alpha = (1.0 + kappa * (1.0 - math.sqrt(tr))) ** 2
        a = OMEGA_A * R * R * component.critical_temperature_k ** 2 / component.critical_pressure_pa * alpha
        b = OMEGA_B * R * component.critical_temperature_k / component.critical_pressure_pa
        if not math.isfinite(a) or not math.isfinite(b) or a <= 0 or b <= 0:
            raise ArithmeticError("pure-component PR parameters outside numeric scope")
        return a, b

    def state(self, temperature_k: float, pressure_pa: float,
              composition: Mapping[str, float]) -> PRState:
        if not math.isfinite(temperature_k) or temperature_k <= 0:
            raise ValueError("temperature must be finite and positive")
        if not math.isfinite(pressure_pa) or pressure_pa <= 0:
            raise ValueError("pressure must be finite and positive")
        x = self._normalize(composition, self.ids)
        pure = {c.id: self._pure_parameters(c, temperature_k) for c in self.components}
        aij = {}
        for ci in self.ids:
            for cj in self.ids:
                kij = 0.0 if ci == cj else self.kij[self._pair(ci, cj)]
                aij[(ci, cj)] = (1.0 - kij) * math.sqrt(pure[ci][0] * pure[cj][0])
        amix = math.fsum(x[ci] * x[cj] * aij[(ci, cj)]
                         for ci in self.ids for cj in self.ids)
        bmix = math.fsum(x[c.id] * pure[c.id][1] for c in self.components)
        if not math.isfinite(amix) or amix <= 0 or not math.isfinite(bmix) or bmix <= 0:
            raise ArithmeticError("mixture parameters are not positive and finite")
        A = amix * pressure_pa / (R * R * temperature_k * temperature_k)
        B = bmix * pressure_pa / (R * temperature_k)
        if not math.isfinite(A) or not math.isfinite(B) or B <= 0:
            raise ArithmeticError("dimensionless PR parameters outside numeric scope")
        roots_z = _real_cubic_roots(B - 1.0, A - 3.0 * B * B - 2.0 * B,
                                    -(A * B - B * B - B ** 3))
        roots = []
        for z_factor in roots_z:
            if not math.isfinite(z_factor) or z_factor <= B:
                continue
            volume = z_factor * R * temperature_k / pressure_pa
            denominator = volume * volume + 2.0 * bmix * volume - bmix * bmix
            if volume <= bmix or denominator <= 0:
                continue
            dp_dv = (-R * temperature_k / ((volume - bmix) ** 2)
                     + 2.0 * amix * (volume + bmix) / (denominator ** 2))
            log_ratio = math.log1p(2.0 * math.sqrt(2.0) * B /
                                   (z_factor - (math.sqrt(2.0) - 1.0) * B))
            log_z_minus_b = math.log(z_factor - B)
            ln_phi = {}
            phi = {}
            fugacity = {}
            for component in self.components:
                cid = component.id
                bi = pure[cid][1]
                sum_aij = math.fsum(x[cj] * aij[(cid, cj)] for cj in self.ids)
                ln_value = (bi / bmix * (z_factor - 1.0) - log_z_minus_b
                            + amix / (2.0 * math.sqrt(2.0) * bmix * R * temperature_k)
                            * (bi / bmix - 2.0 * sum_aij / amix) * log_ratio)
                if not math.isfinite(ln_value):
                    raise ArithmeticError("fugacity coefficient outside numeric scope")
                phi_value = math.exp(ln_value)
                f_value = x[cid] * pressure_pa * phi_value
                if not math.isfinite(phi_value) or not math.isfinite(f_value):
                    raise ArithmeticError("fugacity outside numeric scope")
                ln_phi[cid] = ln_value
                phi[cid] = phi_value
                fugacity[cid] = f_value
            residual_gibbs = math.fsum(x[cid] * ln_phi[cid] for cid in self.ids if x[cid] > 0)
            roots.append(PRRoot(z_factor, volume, dp_dv < 0.0, dp_dv,
                                ln_phi, phi, fugacity, residual_gibbs))
        if not roots:
            raise ArithmeticError("no physical PR compressibility root")
        stable_roots = tuple(root for root in roots if root.mechanically_stable)
        if not stable_roots:
            raise ArithmeticError("no mechanically stable PR root")
        return PRState(temperature_k, pressure_pa, x, amix, bmix, A, B,
                       tuple(roots), stable_roots)

    @staticmethod
    def select_root(state: PRState, phase: str = "stable") -> PRRoot:
        if phase not in ("liquid", "vapor", "stable"):
            raise ValueError("phase must be liquid, vapor, or stable")
        roots = state.stable_roots
        if phase == "liquid":
            return min(roots, key=lambda root: root.molar_volume_m3_mol)
        if phase == "vapor":
            return max(roots, key=lambda root: root.molar_volume_m3_mol)
        return min(roots, key=lambda root: root.residual_gibbs_rt)

    def evaluate(self, temperature_k: float, pressure_pa: float,
                 composition: Mapping[str, float], phase: str = "stable") -> dict:
        state = self.state(temperature_k, pressure_pa, composition)
        root = self.select_root(state, phase)
        return {
            "model": "Peng-Robinson-1978-van-der-Waals-mixing",
            "status": "single_homogeneous_root" if len(state.stable_roots) == 1 else "multiple_mechanical_roots",
            "temperature_k": state.temperature_k,
            "pressure_pa": state.pressure_pa,
            "composition": dict(state.composition),
            "a_mix_pa_m6_mol2": state.a_mix_pa_m6_mol2,
            "b_mix_m3_mol": state.b_mix_m3_mol,
            "A": state.A, "B": state.B,
            "all_roots_z": tuple(root.z_factor for root in state.roots),
            "mechanically_stable_roots_z": tuple(root.z_factor for root in state.stable_roots),
            "selected_root": root,
            "phase_equilibrium_solved": False,
        }

    def stability_screen(self, temperature_k: float, pressure_pa: float,
                         composition: Mapping[str, float], reference_phase: str = "stable",
                         max_iterations: int = 200, tolerance: float = 1e-10,
                         tpd_tolerance: float = 1e-9) -> dict:
        """Deterministic multistart tangent-plane-distance local stability screen.

        A negative TPD is an instability witness. Nonnegative converged starts
        are only a multistart screen, not a proof of global stability.
        """
        if max_iterations < 1 or tolerance <= 0 or tpd_tolerance < 0:
            raise ValueError("invalid stability solver controls")
        reference = self.state(temperature_k, pressure_pa, composition)
        reference_root = self.select_root(reference, reference_phase)
        active = tuple(cid for cid in self.ids if reference.composition[cid] > 0)
        if len(active) == 1:
            return {"status": "stable_single_component", "minimum_tpd_rt": 0.0,
                    "global_stability_proven": False, "starts": 1}
        d = {cid: math.log(reference.composition[cid]) + reference_root.ln_phi[cid]
             for cid in active}
        seeds = [dict(reference.composition)]
        for enriched in active:
            remainder = 0.1 / (len(active) - 1)
            seeds.append({cid: (0.9 if cid == enriched else remainder) for cid in self.ids})
        minima = []
        converged = 0
        attempted = 0
        for branch in ("liquid", "vapor"):
            for seed in seeds:
                attempted += 1
                w = {cid: seed[cid] for cid in self.ids}
                did_converge = False
                for _ in range(max_iterations):
                    trial_state = self.state(temperature_k, pressure_pa, w)
                    trial_root = self.select_root(trial_state, branch)
                    logs = {cid: d[cid] - trial_root.ln_phi[cid] for cid in active}
                    maximum = max(logs.values())
                    weights = {cid: math.exp(logs[cid] - maximum) for cid in active}
                    weight_sum = math.fsum(weights.values())
                    proposed = {cid: weights.get(cid, 0.0) / weight_sum for cid in self.ids}
                    updated = {cid: 0.5 * w[cid] + 0.5 * proposed[cid] for cid in self.ids}
                    difference = math.fsum(abs(updated[cid] - w[cid]) for cid in self.ids)
                    w = updated
                    if difference <= tolerance:
                        did_converge = True
                        break
                if not did_converge:
                    continue
                final_state = self.state(temperature_k, pressure_pa, w)
                final_root = self.select_root(final_state, branch)
                tpd = math.fsum(w[cid] * (math.log(w[cid]) + final_root.ln_phi[cid] - d[cid])
                                for cid in active if w[cid] > 0)
                converged += 1
                minima.append(tpd)
                if tpd < -tpd_tolerance:
                    return {"status": "unstable_negative_tpd_found",
                            "minimum_tpd_rt": min(minima), "global_stability_proven": False,
                            "converged_starts": converged, "attempted_starts": attempted,
                            "witness_composition": w, "trial_branch": branch}
        if converged != attempted:
            return {"status": "inconclusive_nonconverged_starts",
                    "minimum_tpd_rt": min(minima) if minima else None,
                    "global_stability_proven": False,
                    "converged_starts": converged, "attempted_starts": attempted}
        minimum = min(minima) if minima else 0.0
        return {"status": "no_negative_tpd_in_multistart_screen" if minimum >= -tpd_tolerance
                else "unstable_negative_tpd_found",
                "minimum_tpd_rt": minimum, "global_stability_proven": False,
                "converged_starts": converged, "attempted_starts": attempted}
