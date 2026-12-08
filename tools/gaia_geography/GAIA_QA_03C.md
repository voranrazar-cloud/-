# GAIA-QA-03C — independent recovery candidate

The earlier report of 197 passing tests survives but its exact source files could not be recovered. This branch contains a new independently implemented candidate, not a claimed byte-identical recovery.

Explicit ideal-gas components and mole quantities; partial pressures and mass density; isothermal diffusive reference with specified partial pressures and integrated gravitational work; fixed-composition constant-Cv energy increments; dimensioned energy stocks, reusing stock_math.transfer. Unknown heat capacity is not inferred. No phase equilibrium, high-pressure gas validity, atmosphere inventory or spontaneous planar conversion is implied. No new canonical substance or parameter.

Local recovery validation: original v0.28 archive, nine new tests, temporary compatible transfer helper: 183/183 PASS. Existing accepted QA03B: CI 875, 188/188 PASS. The combined 197-test suite must be run after full archive migration and integration with exact QA03B, not inferred from separate results.

Open: real-fluid mixtures and phase stability, experimental reference properties, coupled thermal and mechanical energy, explicitly authorized metaphysical exchange rules, numerical representability at extreme scales. Keep existing Peng-Robinson and inventory models unchanged.
