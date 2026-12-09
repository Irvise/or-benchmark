# Findings

Everything learned while building and running the benchmark, with the evidence
used to reach each conclusion. Numbers are from `RESULTS.md` (medians of 3
repetitions).

---

## A. OpenCourant's hydrostatic stress differs by exactly `1/J` (interface design)

**Observation.** At finite strain the deviatoric response agrees to 0.00–0.01 %
while `trace(σ)` differs. The ratio is exactly the volume ratio:

| case | J | trace OC / trace Manta | OC/Manta | 1/J |
|---|---|---|---|---|
| ogden-fs (5 % tension) | 1.05 | 9.92 / 10.42 | 0.952 | 0.952 |
| ogden-comp-20 | 0.80 | −52.08 / −41.67 | 1.250 | 1.250 |
| ogden-comp-50 | 0.50 | −208.33 / −104.17 | 2.000 | 2.000 |
| ogden-tens-50 (λ=1.5) | 1.50 | 69.44 / 104.17 | 0.667 | 0.667 |

**Explanation.** The Ogden implementation used here has a volumetric energy
`K(J−1)²/2`. Its Cauchy stress is
`σ_vol = K(J−1) I`, i.e. `trace = 3K(J−1)` — which is what Manta reports.
The OpenRadioss interface *replaces* the hydrostatic part of the returned
stress with the native density-ratio pressure `−K·AMU`, with
`AMU = 1/J − 1 = (1−J)/J`, which gives `K(J−1)/J`, i.e.
`trace = 3K(J−1)/J`.

For a native Radioss law, whose stress is *defined* by that pressure, this is
self-consistent. For a user law that already returns its own volumetric stress
it introduces the extra `1/J`.

**Consequences.**

* It is invisible at small strain (`J ≈ 1`), which is why the small-strain
  cases agree.
* It also explains the small non-zero trace OpenCourant keeps in the shear
  cases (≈ 51 MPa where Manta gives exactly 0).
* It is a property of the interface's pressure treatment, not of the Manta
  model or of the law.

**Status.** Documented; not a gate. The deviatoric invariant is used for the
correctness comparison at finite strain.

---

## B. Rate-dependent plastic laws differ by a few percent

| case | law | von Mises diff |
|---|---|---|
| law44-shear | Cowper-Symonds, Implicit DSL | 2.22 % |
| csrk | Cowper-Symonds, RungeKutta DSL | 9.19 % |

Both are rate-dependent. The rate factor is evaluated from the plastic strain
rate, which the explicit driver computes per tiny cycle and the implicit driver
per increment. The `or_test` notes document a ~2.2 % *law-level* rate-form
difference for exactly this Cowper-Symonds behaviour, which matches
`law44-shear`. The RungeKutta variant is further off (9.19 %) — the RK
integration adds its own rate of accuracy; this is reported as a finding, not
hidden.

Rate-independent and hyperelastic cases are not affected (0.00–0.27 %).

---

## C. Extreme finite strain: deviatoric holds, hydrostatic degrades

From `or_test/single-element/extreme`:

| case | loading | von Mises diff | trace OC / Manta |
|---|---|---|---|
| extreme-s200 | γ = 0.6 shear | 1.09 % | 45 379 / 0 |
| extreme-x300 | λ = 4 tension + γ = 0.6 | 1.32 % | 512 500 / 1 537 500 |

The deviatoric response still agrees to ~1 % even though these are
small-strain laws driven to 300 % deformation. The hydrostatic difference
grows beyond the clean `1/J` relation (45 GPa spurious trace in the shear
case; ratio 1/3 instead of 1/4 at λ = 4), consistent with the pressure
replacement in section A being applied far outside its regime.

Manta is also notably slower on `x300` (5.4x vs 0.9x on shear) because the
Newton iterations converge much less easily under extreme deformation.

---

## D. tet10 implicit mechanics is not usable in this Manta build

**Observation.** The 10 224-element tet10 dogbone fails in Manta while
OpenCourant runs it (7.8 s engine).

**Evidence chain.**

| attempt | result |
|---|---|
| default MUMPS | `FACTOR_OUTMEMORY` (`INFOG(1)=-9`) |
| MUMPS `ICNTL(14)=1000`, `ICNTL(23)=8000` | still fails |
| SuperLU_DIST | `FACTOR_NUMERIC_ZEROPIVOT` |
| quadrature tet1 / tet4 / tet5 / tet15 | fails for all |
| elastic tangent (`defaultTangentOperator = Elastic`) | fails |
| simple elastic behaviour on the same mesh | **solves** |
| 6-element tet10 cube with the plastic law | **solves** |

So the mesh is valid (positive volumes, correct midside-node mapping) and the
failure is size/conditioning-related rather than a bad mesh or a missing
dependency.

**Context from the source.** There is *no* implicit-mechanics test using tet10
anywhere in the project (tet10 is covered only for shape functions, mesh
ordering and orientation), and the default stiffness quadrature for tet10 is
`tet5`, whose centroid weight is negative. There is no hourglass control or
B-bar/F-bar formulation.

**Status.** Case kept in the suite, skipped for Manta
(`cases/dogbone/tet10.json`) and reported as a known limitation; OpenCourant
runs it normally.

---

## E. Finite-strain single-crystal laws cannot run in Manta (state initialisation)

**Observation.** `crystal-bar-ax001` (1080 hexa, Meric-Cailletaud FCC
viscoplasticity, 33 state variables, 12 slip systems) runs in OpenCourant
(1.9 s) but fails in Manta at the very first `computeNextState`, with **zero**
Newton iterations.

**Evidence.**

* First symptom: the law declares an orthotropic material frame, so Manta asks
  for `RotationMatrixToMaterialFrame`; providing the identity removes that
  error (the harness now supports `material.rotationMatrix`).
* The next failure happens before any Newton iteration is logged, i.e. during
  the first evaluation/assembly of the behaviour.
* The law uses the `FiniteStrainSingleCrystal` brick, whose persistent
  deformation-gradient state `Fe` must start at the identity: `det(Fe) = 0`
  makes the kinematics singular.
* Manta registers internal state variables as IP fields and leaves them
  zero-initialised; the frontend exposes no API to set initial values of
  internal state variables.
* The `or_test` notes document exactly this: the **OpenRadioss interface** was
  changed to initialise every persistent `DeformationGradientTensor` to the
  identity on the first call because "the engine zeroes UVAR, and a zero F is
  meaningless". The generic interface has no equivalent step.

**Possible fix (Manta side).** Initialise persistent state variables of type
`DeformationGradientTensor` to the identity in `MFrontBehavior` (or expose an
initial-state-variable API to the frontend). That is a Manta/TFEL change, out
of scope for the benchmark.

**Status.** Case kept and skipped for Manta (`cases/crystal/crystal-bar-ax001.json`),
documented here; OpenCourant runs it.

---

## F. Harness bugs found and fixed (each one changed the numbers)

1. **Kelvin shear convention.** Manta stores symmetric stress with the three
   shear components multiplied by √2. The first comparator ignored it: the
   elastic case looked 31 % off and the dogbone 0.73 %. After dividing by √2:
   **0.07 %** and **0.27 %**. This is the single most important correction.
2. **PK1 vs Cauchy.** Manta exports `FirstPiolaKirchhoffStress` for
   finite-strain laws, Radioss exports Cauchy. Comparing them directly gave
   ~42 % on Ogden. Now converted with `σ = P Fᵀ/J`.
3. **Ramp extrapolation.** Radioss extrapolates a two-point `FUNCT` linearly,
   so running 5 % past `t_end` imposed 5 % *more* displacement. At 52.5 %
   instead of 50 % compression the stiff Ogden law (α = 28.8) gave a 42 %
   stress difference. After adding a flat segment the von Mises agrees to
   **0.00 %**. The remaining difference is exactly the `1/J` of section A.
4. **Non-equivalent boundary conditions.** The first single-element cases left
   the lateral faces free, so the driven face could shear *and* tilt; the two
   codes converged to different modes (31 % on the elastic case). The cases now
   use a kinematically determined homogeneous deformation, and the Radioss
   deck is regenerated to match.
5. **Non-equivalent ramps between sides.** A temporary script pointed the deck
   generator at the original case file (1 ms ramp) while the Manta side used a
   different one (20 ms). The seen agreement (0.25 %) was a coincidence of
   matching final strain; the harness now always regenerates from the case that
   is run.

---

## G. Manta build and runtime issues encountered

These are documented in the workspace `README.md` as well; they matter when
reproducing.

1. **Gmsh reader segfault without `partitionMethod`** — `read_and_partition.cpp`
   tests `formatOpt` instead of `partitionMethodOpt` before dereferencing.
   Workaround: always pass `partitionMethod` in the mesh dictionary.
2. **One `PhysicalSystem` per process** — a second instance corrupts the heap
   and crashes later (sometimes as a bogus
   `RuntimeError: dictionary changed size during iteration`).
3. **C++ static destructors crash at interpreter exit** in some runs, after
   all results are produced.
4. **`VTKExport` corrupts the process** for hex8/Grid meshes; fields are read
   through `StateManager.getIPField(...).toNumPy()` instead.
5. **`Constant` material property accepts scalars only**, so behaviours with
   array-valued material properties (e.g. `GeneralizedMaxwell`) cannot be
   driven from the frontend without an adapted behaviour.
6. **System CMake 4.5 is unsupported** (`FindPython` fails); a CMake 3.28.3
   venv is used. The venv's `python3` (no NumPy) must not be on `PATH`.
7. **Installed `share/manta/env.sh`** dereferences `$PYTHONPATH` unconditionally
   (breaks `set -u`) and needs Spack on `PATH`.
8. **MED resolves to the serial system HDF5** (same SONAME) unless the Spack
   parallel-HDF5 directory is first on `LD_LIBRARY_PATH`.
