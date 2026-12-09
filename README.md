# Manta / MFront vs OpenCourant benchmark suite

Reproducible benchmarks that run the **same MFront behaviours** through two
solvers — [Manta](https://manta-project.gitlab.io/manta) (implicit FEM, Python
frontend) and [OpenCourant](https://github.com/OpenRadioss/OpenRadioss) (explicit
dynamics, through the `or_test` MFront/OpenRadioss interface) — and compare
run time and final states.

Only MFront material laws are used on both sides (no native Radioss laws), so
the comparison isolates the law + solver cost.

## Layout

```
├── lib/env.sh              shared environment (Manta + or_test + TFEL + solver)
├── cases/
│   ├── single-element/     homogeneous-deformation law benchmarks
│   ├── dogbone/            structural benchmarks (10 224 tet4/tet10)
│   └── crystal/            finite-strain single-crystal bar (Manta limitation)
├── manta/                  Manta side
│   ├── common.py           case model building + metric extraction
│   ├── _runner.py          one case per process (see "Constraints" below)
│   ├── run.py              orchestrator (repetitions, medians, results JSON)
│   └── materials/
│       ├── src/*.mfront    behaviour sources (@Interface generic)
│       ├── build.sh        compiles them with Manta's TFEL into lib/
│       └── lib/            generated shared libraries (git-ignored)
├── opencourant/
│   ├── make_deck.py        generates Radioss decks with the same BCs as Manta
│   └── run.py              runs the decks through or_test's run_test.sh
├── tools/
│   ├── rad2msh.py          Radioss mesh -> Gmsh 2.2 (with node groups)
│   ├── make_meshes.sh      regenerates meshes/ from the or_test decks
│   ├── compare.py          final-state comparison (trace, von Mises)
│   └── check.sh            fast self-checks (no solver run)
├── tests/                  unit tests for the harness and case definitions
├── run_benchmark.py        runs everything and prints the summary table
├── docs/
│   ├── METHODOLOGY.md      how cases are built and compared, and why
│   ├── FINDINGS.md         detailed findings with evidence
│   └── PERFORMANCE.md      where Manta spends its time on the slow cases
└── results/                outputs (git-ignored)
```

## Prerequisites

* A built Manta workspace one level above this directory (`../env.sh`,
  `../activate.sh`, `../install/`), see the top-level README.
* A checkout of `or_test` (`../../or_test`) and OpenCourant
  (`../../OpenCourant`), as used by the project's own test suite.
* `MFront` (shipped with the Manta Spack install and with or_test's TFEL).

## Usage

```bash
# build the behaviours (generic interface, for Manta)
. lib/env.sh
./manta/materials/build.sh

# regenerated meshes (only needed for the dogbone cases)
./tools/make_meshes.sh

# everything, 3 repetitions per case
python3 run_benchmark.py --reps 3          # default cases
python3 run_benchmark.py --reps 3 --slow   # also the expensive cases

# a single case (much faster while developing)
python3 manta/run.py cases/single-element/law44-shear.json --reps 1
python3 opencourant/run.py cases/single-element/law44-shear.json
python3 tools/compare.py results/oc/law44-shear/final.vtk results/law44-shear.npz
```

Fast checks (no solver run) — run these after changing the harness or a case:

```bash
./tools/check.sh
```

It checks shell/Python syntax, runs the unit tests in `tests/` (comparator
conventions, deck generation, mesh conversion, case-definition consistency) and
validates that every case references existing meshes, libraries and decks.

`run_benchmark.py` writes `results/summary.json` and prints a table with the
Manta simulation time, the OpenCourant engine time, the **performance ratio**
(Manta / OpenCourant, and its relative difference) and, where the case is
comparable, the median relative difference of the von Mises stress.
`--summary-only` regenerates `summary.json` and the table from existing
results without running anything.

## Case definition

A case is a JSON file; one file drives both codes:

```json
{
  "name": "law44-shear",
  "mesh": {"type": "grid", "numberOfElements": [1,1,1], "lengths": [10,10,10]},
  "material": {
    "library": "manta/materials/lib/libCowperSymondsPlasticity-generic.so",
    "behavior": "CowperSymondsPlasticity",
    "properties": {},
    "options": {}
  },
  "constraints": [{"boundary": "bottom", "component": "UX"}, ...],
  "loadings":    [{"boundary": "top", "component": "UX", "value": 0.2}],
  "times": {"tEnd": 0.02, "nIncr": 100},
  "post": {"field": "Stress"},
  "radioss": {"ismstr": 1},
  "opencourant": { "source_dir": ..., "behaviour": ..., "starter": ...,
                   "engine": ..., "equivalent_deck": true,
                   "case_file": "single-element/law44-shear.json" }
}
```

* `mesh.type = "grid"` builds an in-memory hex8 cube (no mesh I/O); `"file"`
  reads a Gmsh mesh and optional node groups.
* `opencourant.equivalent_deck = true` generates a Radioss starter/engine pair
  from the case's own constraints/loadings (`opencourant/make_deck.py`), so
  both solvers solve the same boundary-value problem. Without it the original
  or_test decks are used verbatim.
* `material.rotationMatrix` provides the `RotationMatrixToMaterialFrame`
  loading required by behaviours with a material frame (single-crystal laws).
* A loading is `{"boundary", "component", "value"}` for a single ramp, or
  `{"boundary", "component", "points": [[t, value], ...]}` for a
  piecewise-linear (e.g. cyclic) curve.
* Cases with `"tier": "slow"` are skipped by `--all` unless `--slow` is given
  (explicit case paths always run).
* Optional `solver` / `linearSolver` blocks are passed to
  `manta.Model('ImplicitMechanics', ...)` (`nonlinearSolver` /
  `linearSolver`), e.g.
  `{"Newton": {"maximumNumberOfIterations": 25}}`. See
  `docs/PERFORMANCE.md` for the options that were measured.
* `post.field` is the Manta integration-point field to compare. For
  finite-strain behaviours use `FirstPiolaKirchhoffStress` together with
  `"deformationGradient": true`; `tools/compare.py` converts it to Cauchy
  (`σ = P Fᵀ/J`) before comparing with Radioss's Cauchy output.

## Test-design notes

### Single-element cases: kinematically determined deformation

The original or_test single-element decks fix *every* node and then move a
single node. An explicit code can integrate that, but an implicit equilibrium
solve has no free degree of freedom left. More importantly, leaving the lateral
faces free makes the problem ill-posed for a comparison: the driven face can
both shear *and* tilt rigidly, and the two codes may converge to different
branches.

The single-element cases therefore impose a **kinematically determined
homogeneous deformation**: the driven face is also fixed in the non-driven
directions, so the strain field is uniform and both codes must reproduce the
same stress. The generated Radioss deck uses exactly the same BCs.

The ramp is chosen slow compared with the wave transit time so that the
explicit run is quasi-static (e.g. 0.2 mm over 20 ms on a 10 mm element), and
it is given a flat segment after the end of the ramp: Radioss extrapolates a
two-point `FUNCT` linearly, so a frame written after `t_end` would otherwise
impose a slightly larger displacement (see `docs/FINDINGS.md` section F).

### Comparison is restricted to comparable cases

`"compare": true` is set only where both sides solve the same problem. For the
small-strain structural dogbone the original deck already matches; for the
single-element cases the equivalent deck is generated.

## Failure handling

* A failing Manta case is recorded as `{"status": "failed", "error": ...}`
  and does not stop the remaining cases.
* A failing OpenCourant deck generation or run is recorded the same way.
* A comparison error (unreadable VTK, missing stress field, non-positive `J`)
  is recorded per case instead of aborting the summary.
* The OpenCourant result compared is the animation frame closest to `t_end`
  (the end of the imposed ramp), not the last frame: the run extends one
  animation interval past the ramp so that frame exists, and a frame after it
  would hold the strain and let viscoplastic laws relax.
* Cases that cannot run on one side are marked with
  `"manta": {"skip": true, "skip_reason": ...}`; the other side still runs.

## Constraints and known issues

These were found while building the suite and are relevant when extending it:

* **One `PhysicalSystem` per process.** Building two in one interpreter
  corrupts the heap and crashes later (sometimes as a bogus
  `RuntimeError: dictionary changed size during iteration`). `manta/_runner.py`
  runs exactly one case per process.
* **C++ static destructors can crash at shutdown** in this Manta build (after
  all results are produced). The runner ends with `os._exit(0)`; the harness
  treats a nonzero exit as fatal only if no result was printed.
* **VTKExport can corrupt the process** for hex8/Grid meshes. The benchmark
  therefore reads fields through the API
  (`StateManager.getIPField(...).toNumPy()`) instead of exporting VTK.
* **tet10 implicit mechanics is not usable in this Manta build**: the tet10
  dogbone fails in the linear solve (MUMPS `FACTOR_OUTMEMORY`, SuperLU
  zero-pivot, across quadratures). Manta has no implicit-mechanics test using
  tet10, and the default `tet5` rule has a negative weight. The case is kept in
  the suite to document the failure and is reported as `failed`.
* **Manta's `Constant` property only accepts scalars**, so behaviours with
  array-valued material properties (e.g. `GeneralizedMaxwell`'s `ki[Nv]`) cannot
  be driven from the frontend without an adapted behaviour.
* **Finite-strain dogbone with Ogden on tet4**: the OpenRadioss starter cannot
  estimate a time step for a behaviour without material properties on
  tetrahedra (it reports a fixed 1e7 s step and completes one cycle), so this
  case was dropped. The single-element hexa finite-strain cases work.
* **The installed `share/manta/env.sh`** dereferences `$PYTHONPATH`
  unconditionally (breaks `set -u`) and needs Spack on `PATH`; `activate.sh`
  provides the defaults and silences it.
* **The Gmsh reader crashes** (`segfault`) when `partitionMethod` is not given:
  `read_and_partition.cpp` tests `formatOpt` instead of `partitionMethodOpt`
  before dereferencing. Always pass `partitionMethod` in the mesh dictionary.
* **MED/HDF5 runtime**: MED is linked against Spack's parallel HDF5; the
  installed environment does not export its library directory and the system
  serial HDF5 has the same SONAME, so `import manta` can fail with
  `undefined symbol: H5Pset_fapl_mpio`. `env.sh` puts the parallel HDF5
  directory first on `LD_LIBRARY_PATH`.

## Case inventory

| family | cases | notes |
|---|---|---|
| `single-element/kin` | linear elasticity | regression baseline |
| `single-element/law44-shear`, `csrk` | Cowper-Symonds, implicit and RK | rate-dependent plasticity |
| `single-element/law2-jc` | Johnson-Cook (RK) | stiff viscoplasticity |
| `single-element/cyclic`, `rate-fast`, `rate-slow` | cyclic and rate sweep | piecewise loadings; `rate-slow` is slow tier |
| `single-element/damage` | isotropic damage (softening) | generic-interface law from or_test |
| `single-element/ogden-*` | Ogden hyperelasticity, 5 % to 50 % | finite strain |
| `single-element/ortho-elastic`, `ortho-plastic` | orthotropic elasticity, Hill48 | material frame |
| `single-element/extreme-s200`, `extreme-x300` | γ = 0.6, λ = 4 + shear | extreme finite strain |
| `dogbone/tet4` | 10 224 tet4, Cowper-Symonds | structural |
| `dogbone/tet4-csrk` | same, RungeKutta law | slow tier |
| `dogbone/tet10` | 10 224 tet10 | Manta limitation (skipped) |
| `crystal/crystal-bar-ax001` | 1080 hex8, crystal viscoplasticity | Manta limitation (skipped) |

## Documentation

* `docs/METHODOLOGY.md` — case construction, equivalence rules, stress
  conventions, timing definition, execution model, how to add a case.
* `docs/PERFORMANCE.md` — measurements behind the performance column and the
  diagnosis of the cases where Manta is much slower.
* `docs/FINDINGS.md` — every finding with the evidence behind it: the
  OpenRadioss hydrostatic `1/J` factor, rate-dependent law differences, extreme
  finite strain, the tet10 and single-crystal limitations, the harness bugs
  that were fixed, and the Manta build/runtime issues.

## Provenance and license

The benchmark scripts in this repository are released under the MIT license.
The MFront behaviour sources in `manta/materials/src/` come from the TFEL gallery and
the `or_test` MFront/OpenRadioss test suite and keep their original licenses
(TFEL is GPL-compatible; see the upstream files). The Radioss decks are read
from an `or_test` checkout at run time; the generated decks, meshes and stress
arrays under `results/` are derived data and are not committed.
