# GAIA-QA-03D — explicit phase split and typed energy audit

## Scope

This package adds a bounded, reproducible two-phase reference for explicitly supplied molecular components. It does not replace the existing Peng–Robinson pseudo-pure dry-air column, the ideal-mixture reference, the basin model, resource rules, map data, or any canonical parameter.

## Phase model

\`phase_equilibrium.py\` implements an isothermal/isobaric ideal vapour–liquid flash using the Raoult-law trial relation \(K_i=P_i^{sat}(T)/P\) and the Rachford–Rice material-balance equation. The caller must provide a positive saturation pressure for every component and may provide its latent heat of vaporization. The solver returns component-resolved vapour and liquid mole inventories, phase compositions, vapour fraction, and per-component material residuals.

The solver distinguishes liquid-only, vapour-only, two-phase, empty, degenerate (\(K_i=1\) for every component), and numerically unresolved states. It does not infer a missing component, use a default air composition, invent zero properties, or silently clip an out-of-range result. The equal-\(K\) case is reported as underdetermined rather than assigning an arbitrary phase split.

This is an ideal-mixture algorithm, not a non-ideal EOS, experimental phase diagram, chemical reaction solver, solid/liquid equilibrium, or universal phase law. Saturation pressures are supplied inputs, not computed from an unverified correlation. A valid numerical flash is not evidence that the supplied properties are physically accurate for a real substance or for Gaia.

The returned \`vaporization_energy_required_j\` is a bookkeeping requirement relative to an all-liquid reference, only when latent heat is supplied for every component. It is not automatically debited from a thermal reservoir and is not a complete enthalpy or energy-conservation solution. Sensible heat, pressure-volume work, heat transfer, kinetic/potential energy, and solid-phase enthalpies remain outside this package.

## Numerical policy

- Uses normalized overall mole fractions and a bracketed 100-iteration Rachford–Rice solve; no unbounded Newton iteration.
- Checks finite positive T/P and explicit component-model coverage.
- Rejects unrepresentable equilibrium ratios and non-finite phase inventories as \`outside_numeric_scope\`.
- Verifies each component independently: vapour moles + liquid moles = supplied total moles within a relative tolerance; a positive inventory that underflows during normalization is rejected.
- Checks external energy flows against the representable change in each typed stock; a small flow hidden by a huge float inventory is rejected.
- Does not reinterpret a failed solve as an empty inventory or a single phase.

The tolerance is a software acceptance threshold, not a physical uncertainty estimate. No new dependency is introduced.

## Physical and metaphysical energy

\`EnergyAccount\` and \`audit_energy\` keep energy inventories partitioned by exact \`(nature, unit)\`. Physical energy uses joules. Ether or other metaphysical stores retain their own explicitly named units; they are not added to joules or converted by an assumed coefficient. Transfers between unlike natures or units are rejected until a separately specified conversion mechanism exists. External input/output is recorded per typed account, and the residual is checked independently for each domain using exact rational sums of the supplied binary floating-point values; small parallel reserves cannot disappear inside a large aggregate.

This supports bookkeeping and exposes missing flows; it does not assert that every metaphysical quantity is conserved, that ether/ЖС/некрос share a common unit, or that a canonical conversion coefficient exists. No new metaphysical law, source, sink, or cross-domain equivalence is introduced.

## Acceptance

\`test_qa03d.py\` adds 18 tests covering two-phase, liquid-only, vapour-only, empty and degenerate states; component-wise mass conservation; missing properties; numerical scope; invalid inputs; physical and metaphysical account transfers; cross-domain rejection; and independent balance residuals.

The existing 197 tests remain unchanged. The required acceptance is GitHub Actions \`Gaia QA\` on this branch, with all 215 tests passing. The original source data and map are not modified. Runtime and canonical lore are not modified.

## Remaining work

A real-fluid mixture requires an explicitly selected mixture EOS and validated mixing rules, fugacity coefficients, and independent reference data. Phase stability and solid phases need their own models. A closed thermal calculation additionally needs phase-specific heat capacities, enthalpy references, latent heats, heat/work boundaries, and a coupled energy solve. Metaphysical exchange requires author-approved per-nature rules before any conversion is implemented.
