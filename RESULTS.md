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
| kin | 1 hex8, elastic | 0.016 | 0.03 | 0.52x (−48 %) | 3.11 |
| law44-shear | 1 hex8, Cowper-Symonds | 0.197 | 1.25 | 0.16x (−84 %) | 4.61 |
| csrk | 1 hex8, Cowper-Symonds (rk) | 0.193 | 1.27 | 0.15x (−85 %) | 4.51 |
| law2-jc | 1 hex8, Johnson-Cook (rk) | 13.55 | 2.07 | 6.54x (+554 %) | 5.23 |
| cyclic | 1 hex8, load-unload-reload | 0.240 | 0.07 | 3.42x (+242 %) | 3.30 |
| rate-fast | 1 hex8, 5 % in 1 ms | 0.203 | 0.10 | 2.03x (+103 %) | 3.39 |
| ogden-fs | 1 hex8, 5 % hyperelastic | 0.203 | 0.14 | 1.45x (+45 %) | 5.18 |
| ogden-comp-20 | 1 hex8, 20 % compression | 0.216 | 0.17 | 1.27x (+27 %) | 4.98 |
| ogden-comp-50 | 1 hex8, 50 % compression | 0.209 | 0.22 | 0.95x (−5 %) | 5.34 |
| ogden-tens-50 | 1 hex8, λ = 1.5 | 0.199 | 0.14 | 1.42x (+42 %) | 5.24 |
| ortho-elastic | 1 hex8, orthotropic shear | 0.027 | 1.85 | 0.01x (−99 %) | 5.23 |
| extreme-s200 | 1 hex8, γ = 0.6 shear | 0.100 | 0.10 | 1.00x (−0 %) | 3.48 |
| extreme-x300 | 1 hex8, λ = 4 + shear | 0.577 | 0.10 | 5.77x (+477 %) | 3.32 |
| dogbone-tet4 | 10 224 tet4, Cowper-Symonds | 5.14 | 1.98 | 2.60x (+160 %) | 5.74 |
| dogbone-tet10 | 10 224 tet10 | not solvable | 7.54 | – | – |
| crystal-bar-ax001 | 1080 hex8, crystal | not solvable | – | – | – |
| dogbone-tet4-csrk | 10 224 tet4, Cowper-Symonds (rk) | 234.0 | 0.98 | 239x | 4.20 |
| rate-slow | 1 hex8, 5 % in 0.2 s | 87.4 | 17.64 | 4.95x | 20.82 |

The last two rows are the **slow tier** (`--slow`): they take minutes in Manta
because the RungeKutta law integrates over a long physical time (or over
10 224 elements), so they are excluded from the default suite. They are the
strongest cases for the law cost: `dogbone-tet4-csrk` is 239x slower in Manta
than in the explicit engine, while `rate-slow` is 4.95x.

**perf M/OC** is the Manta simulation time divided by the OpenCourant engine
time (the generated column in `run_benchmark.py`); positive differences mean
Manta is slower. It compares the cost of running the same case, not the
efficiency of the two algorithms: an explicit run performs very many cheap
cycles while an implicit run performs a few expensive increments.

OpenCourant "engine" is the Radioss `ELAPSED TIME`; "wall" additionally
includes the behaviour and user-library builds, the starter and bookkeeping
(a roughly constant 4 s per case, which dominates the single-element runs).

## Correctness: final-state comparison

Convention-independent invariants of the final stress are compared element by
element. Manta stores symmetric stress tensors with the Kelvin convention
(shear components multiplied by √2), which the comparator undoes; a Manta PK1
output is converted to Cauchy (`σ = P Fᵀ/J`).

| case | von Mises: OC / Manta | median diff | trace: OC / Manta |
|---|---|---|---|
| kin (elastic) | 4.2709 / 4.2739 MPa | **0.07 %** | 10.53 / 10.50 |
| law44-shear | 231.21 / 231.33 MPa | **0.05 %** | 51.2 / 0.0 |
| csrk | 286.51 / 286.63 MPa | **0.04 %** | 51.2 / 0.0 |
| law2-jc | 308.13 / 308.12 MPa | **0.00 %** | 10301 / 10250 |
| cyclic | 565.58 / 567.62 MPa | **0.36 %** | 25625 / 25625 |
| rate-fast | 438.56 / 440.77 MPa | **0.50 %** | 25625 / 25625 |
| ogden-fs (5 %) | 0.0509 / 0.0509 MPa | **0.01 %** | 9.92 / 10.42 |
| ogden-comp-20 | 0.2953 / 0.2953 MPa | **0.00 %** | −52.08 / −41.67 |
| ogden-comp-50 | 43.114 / 43.114 MPa | **0.00 %** | −208.33 / −104.17 |
| ogden-tens-50 (λ = 1.5) | 44.5204 / 44.5203 MPa | **0.00 %** | 69.44 / 104.17 |
| ortho-elastic | 173.68 / 173.21 MPa | **0.27 %** | 4.12 / 0 |
| extreme-s200 (γ = 0.6) | 863.18 / 872.70 MPa | 1.09 % | 45379 / 0 |
| extreme-x300 (λ = 4) | 1662.88 / 1685.14 MPa | 1.32 % | 512500 / 1537500 |
| dogbone-tet4 | 407.97 / 408.62 MPa | **0.27 %** (corr. 0.9999) | 442.0 / 442.9 |
| dogbone-tet4-csrk | 413.66 / 414.11 MPa | **0.30 %** (corr. 0.9986) | 442.1 / 442.9 |
| rate-slow | 327.000 / 327.001 MPa | **0.00 %** | 25625 / 25625 |

## Performance regressions

`docs/PERFORMANCE.md` has the measurements. In short:

* **RungeKutta laws** (`law2-jc`, `cyclic`, `rate-fast`, `rate-slow`,
  `dogbone-tet4-csrk`): the cost is inside the law's own rate-form integration,
  independent of `nIncr` (10 → 200 give the same time for `law2-jc`), and grows
  with the simulated time span. Manta needs ~13-41 Newton iterations per
  increment, each re-integrating the RK law, while OpenCourant calls it once
  per explicit cycle with no Newton. `defaultTangentOperator` (Elastic,
  Secant, Consistent) makes no difference.
* **Structural case** (`dogbone-tet4`): the increment count was the only
  effective setup lever. The original 20 increments were over-resolved: 10
  increments (adopted) halve the time to 5.1 s with a final stress within
  0.04 % (median) of the 20-increment run and the same 0.26 % agreement with
  OpenCourant. SuperLU is slower than MUMPS (11.4 s), raising the Newton
  iteration cap or disabling sub-stepping changes nothing, and a looser
  tolerance gains ~6 %. Beyond that, ~13 Newton iterations per increment,
  each with an assembly and a MUMPS factorization of 7 110 dofs (the elastic
  variant, one solve per increment, takes 1.7 s of the 9 s). `OMP_NUM_THREADS`
  gives no speedup (MUMPS is built without OpenMP/ScaLAPACK); an iterative
  PETSc solver does not converge and MUMPS ordering options change nothing.

No setup-file option changes the picture materially; the difference is the
implicit-direct versus explicit algorithm.

## Investigation: the initial 42 % difference on `ogden-comp-50`

The first version of the suite reported a 42 % von Mises difference on the
50 % compression case, while all other finite-strain cases agreed to 0.1 %.
Two independent effects were found.

### 1. Harness bug: the imposed displacement overshot by 5 %

The generated engine deck runs 5 % past the end of the ramp so that the last
animation frame is written at (or after) the fully loaded state. Radioss
**linearly extrapolates** a two-point `FUNCT` beyond its last abscissa, so the
last frame was actually taken at 52.5 % compression (top node at z = 4.749
instead of 5.000). Because the Ogden law used here has `alpha = 28.8`, the
stress grows extremely fast with compression, and 5 % extra strain produced a
42 % stress difference.

Fix: the ramp now has a third point at `1.1·t_end` with the same value, so the
curve is flat after `t_end` and any frame past the ramp sees exactly the
target displacement. With this fix the von Mises stress agrees to **0.00 %**
even at 50 % compression.

### 2. Remaining difference: hydrostatic stress, exactly `1/J`

After the fix the only difference is the hydrostatic part, and it follows an
exact law:

| case | J | trace OC / trace Manta | OC/Manta | 1/J |
|---|---|---|---|---|
| ogden-fs (5 % tension) | 1.05 | 9.92 / 10.42 | 0.952 | 0.952 |
| ogden-comp-20 | 0.80 | −52.08 / −41.67 | 1.250 | 1.250 |
| ogden-comp-50 | 0.50 | −208.33 / −104.17 | 2.000 | 2.000 |
| ogden-tens-50 | 1.50 | 69.44 / 104.17 | 0.667 | 0.667 |

So OpenCourant reports a hydrostatic stress of `3K(J−1)/J` where the law (and
Manta) gives `3K(J−1)`. This is the OpenRadioss interface's documented pressure
replacement: it replaces the hydrostatic part of the law's stress by the
native density-ratio pressure `−K·AMU` with `AMU = 1/J − 1 = (1−J)/J`, which
yields `K(J−1)/J`. For a native Radioss law (whose stress is *defined* by that
pressure) this is self-consistent; for a user law that already returns its own
volumetric stress it introduces the extra `1/J`.

The effect is invisible at small strain (`J ≈ 1`), which is why the
small-strain cases agree, and it also explains the small non-zero trace that
OpenCourant keeps in the shear cases (≈ 51 MPa where Manta gives exactly 0).

### 3. Extreme finite strain

The two `extreme` cases (from `or_test/single-element/extreme`) push the
small-strain laws far outside their range: 60 % shear and a λ = 4 tension
combined with 60 % shear. The deviatoric response still agrees to about 1 %
(1.09 % and 1.32 %), but the hydrostatic difference grows well beyond the
`1/J` relation seen at moderate strain: the shear case keeps a 45 GPa spurious
trace in OpenCourant where Manta has exactly zero, and the λ = 4 case has a
ratio of 1/3 instead of the 1/4 expected from `J`. These are consequences of
the interface's pressure replacement at extreme strain (and of using
small-strain laws at 300 % deformation), and they are reported here rather
than used as a correctness gate. Manta is also slower on these cases
(5.4x on `x300`) because the Newton iterations do not converge as quickly.

### 4. Rate-dependent plastic laws

After the fix the two Cowper-Symonds cases still differ by 2.2 %
(`law44-shear`, implicit DSL) and 9.2 % (`csrk`, RungeKutta DSL). These are
rate-dependent laws whose rate factor is evaluated differently by the two
drivers (per tiny explicit cycle versus per implicit increment), and the
`or_test` notes document a ~2.2 % law-level rate-form difference for exactly
this behaviour. The rate-independent and hyperelastic cases are not affected.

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
  tetrahedra (fixed 1e7 s step, one cycle), so this case was dropped.
* **crystal-bar-ax001 (Manta)**: the finite-strain single-crystal brick needs
  its persistent deformation-gradient state variable (`Fe`) initialised to the
  identity. Manta initialises persistent state variables to zero, and the
  generic interface has no equivalent of the OpenRadioss wrapper's identity
  initialisation, so the law fails at the first evaluation. OpenCourant runs
  the case (1080 bricks, 33 state variables, 12 slip systems). The case is kept
  in the suite (skipped by default, see `cases/crystal/crystal-bar-ax001.json`).
* **maxwell**: Manta's `Constant` property only accepts scalars, so
  `GeneralizedMaxwell` (array-valued `ki[Nv]`, `mui[Nv]`, `taui[Nv]`) cannot be
  driven from the frontend without an adapted behaviour.

## Reproducing

```bash
. lib/env.sh
./materials/build.sh          # Manta (generic interface) behaviours
./tools/make_meshes.sh        # dogbone meshes from the or_test decks
python3 run_benchmark.py --reps 3
python3 run_benchmark.py --summary-only    # recompute the table only
```

Raw per-case logs, stress arrays and generated decks are written under
`results/` (git-ignored).
