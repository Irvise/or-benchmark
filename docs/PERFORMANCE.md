# Performance: where Manta spends its time

This note records the measurements behind the `perf M/OC` column, for the cases
where Manta is substantially slower than the explicit OpenCourant engine
(`dogbone-tet4` 4.7x, `law2-jc` 6.5x, `dogbone-tet4-csrk` 239x, `cyclic` 3.4x,
`rate-fast` 2.0x, `rate-slow` 5.0x, `extreme-x300` 5.8x).

All measurements: single process, `OMP_NUM_THREADS=6` unless stated, medians or
single runs as noted, on the benchmark machine (Ryzen 7 7840HS).

## Two different regressions

The slow cases split into two groups with different causes.

### 1. RungeKutta behaviours: the cost is inside the law, per unit of simulated time

`law2-jc` (Johnson-Cook, `RungeKutta` DSL, **one** hex8 element) takes ~13 s
for 0.02 s of simulated time. Measurements:

| variant | simulation time |
|---|---|
| `nIncr = 10` | 13.16 s |
| `nIncr = 25` | 13.06 s |
| `nIncr = 50` | 12.96 s |
| `nIncr = 100` | 13.29 s |
| `nIncr = 200` | 13.90 s |
| `tEnd = 0.002`, `nIncr = 20` | 0.042 s |
| `tEnd = 0.02`, `nIncr = 20` | 13.01 s |
| `tEnd = 0.05`, `nIncr = 20` | 23.42 s |

* The cost is **independent of the number of increments** and grows with the
  simulated time span. Manta sub-steps automatically when Newton does not
  converge, so reducing `nIncr` does not reduce the work; it only moves the
  same physical integration inside fewer outer increments.
* Debug runs show **207 Newton iterations** at `nIncr = 5` (≈ 41 per
  increment, 14 s) and **293 iterations** at `nIncr = 100` (≈ 3 per increment,
  13.3 s) for a single element. Each iteration re-integrates the rate-form law
  over the (sub-)step: ≈ 68 ms and ≈ 45 ms per iteration respectively for one
  3x3 ODE. The law integration therefore costs a fixed amount per unit of
  *simulated time* (≈ 650 s of CPU per second simulated here), which is what
  makes the ratio independent of `nIncr`.
* `defaultTangentOperator` does not help: `ConsistentTangent` 13.58 s,
  `Elastic` 13.44 s, `Secant` 13.76 s. The `RungeKutta` behaviours used here
  already declare an elastic tangent (`@TangentOperator`), so Newton converges
  slowly regardless and the law is re-integrated at every iteration.

OpenCourant calls the same law **once per explicit cycle** with `dt ≈ 1e-6 s`
and no Newton iterations: each call integrates a tiny interval with the
minimum number of RK stages. For the same physical time it does far less law
work. This is an algorithmic difference between explicit integration of a
rate-form law and implicit Newton with a rate-form law, not a numerical bug.

Consequence: `dogbone-tet4-csrk` (10 224 elements, 20 increments) needs
≈ 234 s in Manta versus ≈ 1 s in OpenCourant (239x). `rate-slow` (0.2 s of
physical time) needs 87 s versus 18 s.

### 2. Structural implicit case: assembly + direct solve per Newton iteration

`dogbone-tet4` (10 224 tet4, 2 370 nodes, 7 110 dofs, Cowper-Symonds implicit
law):

| variant | time |
|---|---|
| elastic law, 20 increments (1 solve per increment) | 1.69 s |
| plastic law, 20 increments | 9.0-9.2 s |
| plastic law, 5 increments | 5.1 s (and 65 Newton iterations) |
| plastic law, 10 increments | 5.6 s |
| plastic law, 40 increments | 18.6 s |

* The plastic run needs ≈ 13 Newton iterations per increment (65 iterations
  for 5 increments), i.e. ≈ 260 assemblies and MUMPS factorizations of a
  7 110-dof system.
* The elastic run needs one factorization per increment and takes 1.69 s →
  ≈ 85 ms per assembly + factorization.
* OpenCourant replaces this with 1 001 explicit cycles over the same physical
  time (2.0 s engine): no assembly of a global matrix, no factorization.

## Setup options tried (none change the picture)

| option | result |
|---|---|
| `nIncr` 5 → 40 | structural case scales with the number of increments (expected); RungeKutta cases unchanged (auto-substepping) |
| `nIncr` 20 → 10 on `dogbone-tet4` | **5.49 s instead of 9.2 s**, final stress within 0.04 % (median) of the 20-increment run and the OpenCourant agreement unchanged (0.26 %). The 20-increment setting was over-resolved; the case now uses 10 |
| Newton `maximumNumberOfIterations` 10 → 25 | 8.72 s (no change) — the same number of assemblies is needed |
| `allowSubStepping = false` with 25 iterations | 8.81 s (no change) |
| Newton `relativeConvergenceTolerance` 1e-4 | 8.47 s (≈ 6 %); on `law2-jc` 1e-4 / 1e-3 give 13.6 / 13.4 s (no change) |
| `linearSolver = {'direct': {'factorizationBackend': 'superlu_dist'}}` | 11.4 s (slower than MUMPS 9.0 s) |
| `defaultTangentOperator` = Elastic / Secant / ConsistentTangent | 13.4 / 13.8 / 13.6 s on `law2-jc` — no effect |
| `OMP_NUM_THREADS` 1 / 2 / 4 / 6 / 8 | 8.65 / 8.61 / 8.67 / 8.80 / 8.72 s on `dogbone-tet4` — no scaling |
| PETSc `-fieldsplit_u_ksp_type gmres -fieldsplit_u_pc_type ilu` | solver does not converge (fails during the first increment) |
| PETSc `-mat_mumps_icntl_7 2` (AMD ordering) | 8.70 s (≈ 3 %, within noise) |
| PETSc `-mat_mumps_icntl_13 1` (ScaLAPACK) | 8.69 s — MUMPS is built without ScaLAPACK (`~scalapack` in the Spack spec) |

The lack of thread scaling matches the MUMPS build: the Spack spec is
`mumps@5.7.3~openmp~scalapack`, so the sparse factorization is serial. The
`OMP_NUM_THREADS` setting is therefore irrelevant for these runs (it is kept
at 6 for consistency with the OpenCourant side, where it matters).

## What this means

* The `perf M/OC` ratios for RungeKutta laws are dominated by the law
  integration inside the implicit solver; they are not a measure of Manta's
  assembly or linear-solver performance.
* For the structural case the ratio is the classical implicit-versus-explicit
  trade-off: a few hundred direct factorizations versus a thousand cheap
  element loops for a short transient.
* Manta is *faster* than OpenCourant for the cases where an implicit solve is
  cheap: `kin` (0.52x), `csrk`/`law44-shear` single element (0.15x),
  `ortho-elastic` (0.01x) and the moderate-strain Ogden cases (1.3-1.5x).
* No user-facing setup change improves the slow cases materially; the
  regression is inherent to the algorithm/law pairing used for those cases.
