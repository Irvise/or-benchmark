# Benchmark results

Machine: AMD Ryzen 7 7840HS (8C/16T), 30 GB RAM, openSUSE Tumbleweed.
Manta: GCC 16.2.1, `RelWithDebInfo` (`-O3 -march=native`), OpenMPI 4.1.8.
OpenCourant: shipped by the `../OpenCourant` tree, run through `../or_test`
(`OMP_NUM_THREADS=6`). Timings are medians over 3 repetitions.

## What is compared

The **same MFront behaviour** compiled twice:

* for Manta, with the `generic` interface (`materials/build.sh`);
* for OpenCourant, with the OpenRadioss interface (done by `or_test`).

Manta solves the problem implicitly through its Python frontend; OpenCourant
integrates it explicitly. The imposed motion is identical on both sides: for
the single-element cases the Radioss deck is regenerated from the case
definition (`opencourant/make_deck.py`) so that both codes solve the same
boundary-value problem.

## Timing

| case | mesh | Manta (s) | OpenCourant engine (s) | OpenCourant wall (s) |
|---|---|---|---|---|
| kin | 1 hex8 | 0.013 | 1.0 | 4.6 |
| law44-shear | 1 hex8, plastic | 0.21 | 0.10 | 4.3 |
| csrk | 1 hex8, plastic (RK) | 5.3 | 0.10 | 3.7 |
| law2-jc | 1 hex8, plastic (RK) | 3.0 | 0.13 | 4.5 |
| ogden-fs | 1 hex8, 5% hyperelastic | 0.15 | 0.16 | 5.4 |
| ogden-comp-20/50, ogden-tens-50 | 1 hex8, finite strain | 0.2-0.3 | 0.14-0.25 | ~5 |
| dogbone-tet4 | 10 224 tet4, plastic | 8.3 | 2.0-2.2 | 5.4-6.0 |
| dogbone-tet10 | 10 224 tet10 | fails (see below) | 8.1 | 11.5 |

OpenCourant "engine" is the Radioss `ELAPSED TIME`; "wall" additionally includes
the behaviour and user-library builds, the starter, and bookkeeping (constant
~4 s per case).

## Correctness: final-state comparison

Convention-independent invariants of the final stress are compared element by
element. Manta stores symmetric stress tensors with the Kelvin convention
(shear components multiplied by √2), which the comparator undoes; a Manta PK1
output is converted to Cauchy (`σ = P Fᵀ/J`).

| case | von Mises: OC / Manta | median relative difference |
|---|---|---|
| kin (elastic) | 4.271 / 4.274 MPa | **0.07 %** |
| law44-shear | 232.5 / 231.3 MPa | **0.51 %** |
| csrk | 288.2 / 286.6 MPa | **0.55 %** |
| law2-jc | 309.3 / 308.1 MPa | **0.40 %** |
| ogden-fs (5 %, finite strain) | 0.0510 / 0.0510 MPa | **0.03 %** |
| ogden-comp-20 (finite strain) | 0.2954 / 0.2953 MPa | **0.04 %** |
| ogden-tens-50 (λ = 1.5, finite strain) | 44.55 / 44.52 MPa | **0.07 %** |
| dogbone-tet4 (10 224 tet4) | 408.0 / 408.6 MPa | **0.27 %** (corr. 0.9999) |
| ogden-comp-50 (50 % compression) | 74.37 / 43.11 MPa | **42 %** |

### Interpretation

* The deviatoric response (von Mises) agrees **to better than 1 %** for all
  cases up to moderate finite strain, including a 10 224-element structure.
  This validates both the harness and the equivalence of the two setups.
* The **hydrostatic** part systematically differs at finite strain, e.g.
  Ogden compression: trace −52.1 MPa (OpenCourant) vs −41.7 MPa (Manta) at
  20 % compression, and 69.4 vs 104.2 MPa in 50 % tension. The OpenRadioss
  interface replaces the hydrostatic part of the law's stress with a pressure
  computed from the density ratio (`-K·AMU`), using a bulk modulus it derives
  from the behaviour's elastic properties; Manta uses the law's own response.
  For shear cases the same effect gives OpenCourant a small non-zero trace
  (≈ 56 MPa) where Manta has exactly zero.
* **50 % compression is the only case where the deviatoric part also
  diverges** (42 %). The Ogden law is extremely stiff in compression
  (`alpha = 28.8`), so the hydrostatic mismatch above feeds back into the whole
  stress state. This is a property of the interface's pressure treatment at
  large compressive strain, not a consequence of the Manta model.
* The `kin` case initially disagreed by 31 % because its constraint set left
  the bottom face free (a non-homogeneous problem); with the same
  kinematically determined BCs used for the other cases it agrees to 0.07 %.

## Failures and limitations

* **dogbone-tet10 (Manta)**: the implicit solve fails (`MUMPS
  FACTOR_OUTMEMORY`, SuperLU zero pivot, all quadratures). See the README for
  the analysis: Manta has no implicit-mechanics test using tet10 and the
  default `tet5` rule has a negative weight.
* **Finite-strain dogbone with Ogden on tet4 (OpenCourant)**: the starter
  cannot estimate a time step for a behaviour without material properties on
  tetrahedra (fixed 1e7 s step, one cycle), so the case was dropped. The
  single-element hexa version works.
* **maxwell**: Manta's `Constant` property only accepts scalars, so the
  `GeneralizedMaxwell` behaviour (array-valued `ki[Nv]`, `mui[Nv]`, `taui[Nv]`)
  cannot be driven from the frontend without an adapted behaviour.

## Reproducing

```bash
. lib/env.sh
./materials/build.sh          # Manta (generic interface) behaviours
./tools/make_meshes.sh        # dogbone meshes from the or_test decks
python3 run_benchmark.py --reps 3
```

Raw per-case logs, stress arrays and generated decks are written under
`results/` (git-ignored).
