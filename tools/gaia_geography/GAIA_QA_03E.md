# GAIA-QA-03E — multicomponent Peng–Robinson EOS and stability screen

## Scope and separation

This package adds a new, explicit multicomponent Peng–Robinson 1978 fluid EOS. It does not replace the legacy thermodynamics.py pseudo-pure dry-air column, the ideal-mixture reference, the QA03D Raoult-law trial, any map data, resource rule, or canonical parameter. No new runtime or metaphysical law is introduced.

The implementation is a fluid EOS only. It does not model solids, chemical reactions, associating fluids, electrolytes, polar corrections, or a full energy/enthalpy balance. It does not yet solve a material flash or a complete phase envelope.

## Pure-component model

For each explicitly declared component, the input supplies critical temperature Tc, critical pressure Pc, and acentric factor omega. The standard Peng–Robinson constants use 0.4572355289 and 0.0777960739, with the PR78 piecewise kappa(omega) correlation. The temperature-dependent attraction parameter is ai(T)=Omega_a R^2 Tc_i^2 alpha_i/Pc_i, and bi=Omega_b R Tc_i/Pc_i.

The model explicitly identifies itself as PR78. It is not the exact same numerical parameterization as the existing pseudo-pure air routine, which remains untouched.

## Mixing rules and binary interaction data

The classical van der Waals one-fluid rules are used:

\[
a_{mix}=\sum_i\sum_j x_i x_j(1-k_{ij})\sqrt{a_i a_j},\qquad
b_{mix}=\sum_i x_i b_i.
\]

Every unlike binary kij must be supplied by the caller. Pair order is symmetric; contradictory duplicates and missing pairs are rejected. There is no implicit kij=0 fallback. A zero value is allowed only when explicitly supplied and means the conventional un-fitted baseline, not a measured interaction parameter. No cross-volume lij term or Wong–Sandler/Huron–Vidal mixing rule is inferred.

## Cubic roots and fugacity

The compressibility polynomial is solved using a real Cardano/trigonometric cubic solver. Physical roots must satisfy Z>B. Each root is checked against the original EOS derivative dP/dV: negative slope indicates mechanical stability; positive slope identifies a mechanically unstable branch. Root labels (liquid-like/vapour-like) refer only to the smallest/largest mechanically stable molar volumes. They are not phase-stability conclusions.

Component fugacity coefficients use the analytical PR mixture expression. Fugacity is fi=xi P phii. The implementation reports all physical roots, mechanically stable roots, log fugacity coefficients, fugacity coefficients, fugacities, and residual Gibbs energy. Stable root selection chooses the mechanically stable root with the lower residual molar Gibbs contribution at the fixed composition; this compares homogeneous roots only and does not establish global mixture stability.

## Phase stability

stability_screen implements a deterministic multistart tangent-plane-distance (TPD) successive-substitution screen inspired by Michelsen's stability analysis. It tests liquid-like and vapour-like trial branches from the overall composition and component-enriched initial compositions.

A negative TPD is a valid instability witness for the selected reference root. A nonnegative converged multistart screen is deliberately reported as no_negative_tpd_in_multistart_screen, not as a proof of global stability. Nonconverged starts return an inconclusive status. Critical regions and difficult mixtures may require more robust minimization, trust-region methods, or Michelsen's specialized critical-region treatment. This package does not claim global phase-stability certification.

## Independent numerical reference

The nitrogen/methane case at 115 K and 1 MPa with x=(0.5,0.5), k12=0, uses the published thermo 0.6.1 PRMIX example values for liquid and vapour molar volumes and component fugacities. The implementation uses the same standard PR mixture equations and the high-precision PR constants; the comparison is recorded as a regression fixture in test_pr_mixture.py. The reference is an independently maintained implementation example, not experimental data and not NIST REFPROP validation. The fixture follows the published example at https://thermo.readthedocs.io/thermo.eos_mix.html (PRMIX nitrogen/methane at 115 K and 1 MPa).

NIST TDE documents the quadratic attraction mixing rule, symmetric binary interaction parameter, and linear co-volume mixing rule: https://trc.nist.gov/TDE/Help/TDE103a/Model_Fitting_Control_Center/Activity_Coefficient_Model_Fitting/BinaryEOS-Peng-Robinson.htm. The PRMIX fugacity-coefficient expression is independently documented at https://thermo.readthedocs.io/thermo.eos_mix.html. The tangent-plane stability approach follows the criterion introduced by Michelsen (1982), https://doi.org/10.1016/0378-3812(82)85001-2. NIST's evaluated air-mixture Helmholtz reference is Lemmon et al. (2000): https://www.nist.gov/publications/thermodynamic-properties-air-and-mixtures-nitrogen-argon-and-oxygen-60-2000-k-pressures. NIST's evaluated air-mixture Helmholtz formulation is a distinct, more detailed model and is not interchangeable with PR78. Published phase-equilibrium literature also demonstrates that mixture phase envelopes may be topologically complex; a simple one-direction sweep or a root count is not a universal phase classifier.

## Acceptance

test_pr_mixture.py adds 12 tests for the independent nitrogen/methane benchmark, cubic root reconstruction, mechanical root classification, nonzero binary interaction sensitivity, symmetric pair keys, explicit interaction coverage, invalid inputs, pure-component limit, stability-screen boundaries, and fugacity consistency.

The 215-test GAIA-QA-03D baseline is retained. The required GitHub Actions run must pass all 227 tests and the existing original-data/map baseline verifier. No new dependency is introduced.

## Known limitations and next work

- The TPD routine is a multistart stationary-point screen, not a mathematically exhaustive global minimizer. A deliberately strong synthetic binary interaction test verifies that a negative-TPD instability witness is surfaced.
- A negative TPD witness identifies instability of the selected reference root, but does not calculate the final phase split.
- A full isothermal flash still needs a robust K-value/phase-composition solver, component material balance, and equality of component fugacities in all phases.
- Experimental binary kij(T) values and uncertainty must be sourced per real substance pair; no generic pair values are assumed.
- A real-air validation should compare the N2/Ar/O2 model against Lemmon et al.'s independent Helmholtz formulation and experimental datasets, not claim that PR is equally accurate.
- Solid phases, energy/enthalpy balance, and metaphysical exchanges remain separate research packages.
