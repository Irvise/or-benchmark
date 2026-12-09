# Benchmark results

Machine: AMD Ryzen 7 7840HS (8C/16T), 30 GB RAM, openSUSE Tumbleweed.
Manta: GCC 16.2.1, `RelWithDebInfo` (`-O3 -march=native`), OpenMPI 4.1.8.
OpenCourant: shipped by the `../OpenCourant` tree, run through `../or_test`
(`OMP_NUM_THREADS=6`). Timings are medians over 3 repetitions
(`python3 run_benchmark.py --reps 3`).

## What is compared

The **same MFront behaviour** compiled twice:

* for Manta, with the `generic` interface (`materials/build.sh`);
* for OpenCourant, with the OpenRadioss interface (done by `or_test`).

Manta solves the problem implicitly through its Python frontend; OpenCourant
integrates it explicitly. The imposed motion is identical on both sides: for
the single-element cases the Radioss deck is regenerated from the case
definition (`opencourant/make_deck.py`), so both codes solve the same
kinematically determined, homogeneous boundary-value problem.

## Timings

| case | model | Manta (s) | OC engine (s) | perf M/OC | OC wall (s) |
|---|---|---|---|---|---|
| kin | 1 hex8, elastic | 0.014 | 0.03 | 0.47x (−53 %) | 3.06 |
| law44-shear | 1 hex8, Cowper-Symonds | 0.184 | 1.23 | 0.15x (−85 %) | 4.54 |
| csrk | 1 hex8, Cowper-Symonds (rk) | 0.187 | 1.22 | 0.15x (−85 %) | 4.32 |
| law2-jc | 1 hex8, Johnson-Cook (rk) | 13.35 | 2.06 | 6.48x (+548 %) | 5.17 |
| ogden-fs | 1 hex8, 5 % hyperelastic | 0.185 | 0.13 | 1.42x (+42 %) | 4.78 |
| ogden-comp-20 | 1 hex8, 20 % compression | 0.183 | 0.14 | 1.31x (+31 %) | 4.78 |
| ogden-comp-50 | 1 hex8, 50 % compression | 0.184 | 0.21 | 0.88x (−12 %) | 4.82 |
| ogden-tens-50 | 1 hex8, λ = 1.5 | 0.184 | 0.13 | 1.41x (+41 %) | 4.84 |
| dogbone-tet4 | 10 224 tet4, Cowper-Symonds | 8.71 | 1.89 | 4.61x (+361 %) | 5.26 |
| dogbone-tet10 | 10 224 tet10 | not solvable | 6.98 | – | 10.39 |

**perf M/OC** is the Manta simulation time divided by the OpenCourant engine
time (the generated column in `run_benchmark.py`); positive differences mean
Manta is slower. It compares the cost of running the same case, not the
efficiency of the two algorithms: an explicit run performs very many cheap
cycles while an implicit run performs a few expensive increments, so a single
ratio should be read together with the model and the number of steps.

OpenCourant "engine" is the Radioss `ELAPSED TIME`; "wall" additionally
includes the behaviour and user-library builds, the starter and bookkeeping
(a roughly constant 4 s per case, which dominates the single-element runs).

Notes on the Manta timings: they are dominated by the *law integration*, not
the solver. `law2-jc` (13.4 s for 100 increments on one element) uses the
Johnson-Cook Runge-Kutta formulation, which is much stiffer than the
Cowper-Symonds one; `law44-shear` and `csrk` converge in a couple of Newton
iterations per increment.

## Correctness: final-state comparison

Convention-independent invariants of the final stress are compared element by
element. Manta stores symmetric stress tensors with the Kelvin convention
(shear components multiplied by √2), which the comparator undoes; a Manta PK1
output is converted to Cauchy (`σ = P Fᵀ/J`).

| case | von Mises: OC / Manta | median diff | trace: OC / Manta |
|---|---|---|---|
| kin (elastic) | 4.271 / 4.274 MPa | **0.07 %** | 10.53 / 10.50 |
| law44-shear | 232.5 / 231.3 MPa | **0.51 %** | 56.5 / 0.0 |
| csrk | 288.2 / 286.6 MPa | **0.55 %** | 56.5 / 0.0 |
| law2-jc | 309.3 / 308.1 MPa | **0.40 %** | 10819 / 10250 |
| ogden-fs (5 %) | 0.0510 / 0.0510 MPa | **0.03 %** | 9.92 / 10.42 |
| ogden-comp-20 | 0.2954 / 0.2953 MPa | **0.04 %** | −52.1 / −41.7 |
| ogden-tens-50 (λ = 1.5) | 44.55 / 44.52 MPa | **0.07 %** | 69.4 / 104.2 |
| dogbone-tet4 | 408.0 / 408.6 MPa | **0.27 %** (corr. 0.9999) | 442.0 / 442.9 |
| ogden-comp-50 | 74.37 / 43.11 MPa | **42 %** | −230.3 / −104.2 |

### Interpretation

* The **deviatoric response agrees to better than 1 %** for every case up to
  moderate finite strain, including a 10 224-element structure. This validates
  both the harness (BC equivalence, stress-measure conversion) and the two
  implementations of the constitutive laws.
* The **hydrostatic part systematically differs at finite strain**:

  * Ogden 20 % compression: trace −52.1 (OpenCourant) vs −41.7 MPa (Manta),
    20 % relative difference while the von Mises stress agrees to 0.04 %;
  * Ogden λ = 1.5 tension: trace 69.4 vs 104.2 MPa (33 %), von Mises 0.07 %.

  The OpenRadioss interface *replaces* the hydrostatic part of the law's
  returned stress by a pressure computed from the density ratio (`−K·AMU`),
  with a bulk modulus derived from the behaviour's elastic properties, whereas
  Manta keeps the law's own response. The same effect gives the shear cases a
  small non-zero trace in OpenCourant (≈ 56 MPa) where Manta has exactly zero.
* **50 % compression is the only case where the deviatoric part also
  diverges** (42 %). The Ogden law is extremely stiff in compression
  (`alpha = 28.8`), so the hydrostatic mismatch above feeds back into the
  whole stress state. This is a property of the interface's pressure treatment
  at large compressive strain rather than a Manta model error.
* The `kin` case initially disagreed by 31 % because its constraint set left
  the bottom face free, making the problem non-homogeneous (the driven face
  could both shear and tilt). With the kinematically determined BCs used for
  the other cases it agrees to 0.07 %.

## Failures and limitations

* **dogbone-tet10 (Manta)**: the implicit solve fails. MUMPS reports
  `FACTOR_OUTMEMORY` (also with relaxed work-array estimates); SuperLU_DIST
  reports `FACTOR_NUMERIC_ZEROPIVOT`. The failure persists with every
  tetrahedral quadrature (`tet1`, `tet4`, `tet5`, `tet15`) and with an elastic
  tangent. A simple elastic behaviour *does* solve on the same mesh, and a
  6-element tet10 cube solves with the plastic behaviour, so the issue is
  size/conditioning-related. There is no implicit-mechanics test using tet10 in
  the Manta project and the default `tet5` rule has a negative centroid
  weight; tet10 implicit mechanics is effectively untested territory in this
  version. The case is kept in the suite (skipped by default, see
  `cases/dogbone/tet10.json`) to document the failure; OpenCourant runs it
  normally.
* **Finite-strain dogbone with Ogden on tet4 (OpenCourant)**: the starter
  cannot estimate a time step for a behaviour without material properties on
  tetrahedra (it reports a fixed 1e7 s step and completes one cycle), so this
  case was dropped. Supplying linear-equivalent rho/E/ν on the material card
  fixes the starter error but not the time step. The single-element hexa
  versions work.
* **maxwell**: Manta's `Constant` property only accepts scalars, so
  `GeneralizedMaxwell` (array-valued `ki[Nv]`, `mui[Nv]`, `taui[Nv]`) cannot be
  driven from the frontend without an adapted behaviour. The source is kept in
  `materials/src/` for future use.

## Reproducing

```bash
. lib/env.sh
./materials/build.sh          # Manta (generic interface) behaviours
./tools/make_meshes.sh        # dogbone meshes from the or_test decks
python3 run_benchmark.py --reps 3
```

Raw per-case logs, stress arrays and generated decks are written under
`results/` (git-ignored). A single case can be run quickly with:

```bash
python3 manta/run.py cases/single-element/law44-shear.json --reps 1
python3 opencourant/run.py cases/single-element/law44-shear.json
python3 tools/compare.py results/oc/law44-shear/final.vtk results/law44-shear.npz
```
