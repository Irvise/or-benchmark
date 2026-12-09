# Methodology

This document explains how the benchmark is built and why, so results can be
interpreted (and reproduced) correctly.

## Goal

Run the **same MFront behaviour** through two solvers and compare

1. **cost** (solver time for the same case), and
2. **the final stress state**, where the two setups are equivalent.

Only MFront laws are used on both sides — no native Radioss law — so the
comparison isolates the law implementation and the solver, not a native
versus user-law difference.

## The two sides

| | Manta | OpenCourant |
|---|---|---|
| integration | implicit (Newton, MUMPS) | explicit (central difference) |
| driver | Python frontend (`ImplicitMechanics`) | `or_test` MFront/OpenRadioss interface |
| behaviour interface | `generic` | `OpenRadioss` |
| deformation measure | `ImplicitMechanicsSolidMaterial` brick | engine element routine |

Both behaviours are generated from the same `.mfront` source. The only
difference is the interface keyword, which is rewritten by
`manta/materials/build.sh` for the Manta copy.

## Case definition

One JSON file drives both codes. It contains the mesh, material, constraints,
loadings, time span and the OpenCourant deck to use (or to regenerate).

```jsonc
{
  "name": "law44-shear",
  "mesh": {"type": "grid", "numberOfElements": [1,1,1], "lengths": [10,10,10]},
  "material": {"library": "...so", "behavior": "...", "properties": {},
               "options": {}, "rotationMatrix": [[1,0,0],[0,1,0],[0,0,1]]},
  "constraints": [{"boundary": "bottom", "component": "UX"}, ...],
  "loadings":    [{"boundary": "top", "component": "UX", "value": 0.2}],
  "times": {"tEnd": 0.02, "nIncr": 100},
  "post": {"field": "Stress", "deformationGradient": false},
  "radioss": {"ismstr": 1},
  "opencourant": {"source_dir": "...", "behaviour": "...",
                  "starter": "...", "engine": "...",
                  "equivalent_deck": true, "case_file": "..."},
  "compare": true
}
```

`mesh.type = "grid"` builds an in-memory hex8 cube; `"file"` reads a Gmsh
2.2 mesh with node groups (generated from the Radioss deck by
`tools/rad2msh.py`).

## Making the two problems equivalent

### Same boundary-value problem

The original or_test single-element decks fix **every** node and then move a
single node. That is usable by an explicit code but meaningless for an
implicit equilibrium solve (no free degree of freedom). It is also
ill-posed as a comparison, because with free lateral faces the driven face can
both shear *and* tilt rigidly — the two codes may end on different solution
branches.

The single-element cases therefore use a **kinematically determined
homogeneous deformation**: the driven face is also fixed in the non-driven
directions, so the strain field is uniform and the stress is determined by the
law alone. `opencourant/make_deck.py` regenerates the Radioss starter/engine
with exactly those BCs, and adds the material card and mesh from the original
deck.

For the structural dogbone the original deck already matches the Manta setup
(same mesh, left grip fixed, right grip pulled), so it is used verbatim.

### Quasi-static loading

The ramp is slow compared with the wave transit time (e.g. 0.2 mm over 20 ms
on a 10 mm steel element, ~10^4 transits), so the explicit run is
quasi-static and the final states are comparable.

### Flat ramp after `t_end`

The engine deck runs 5 % past the ramp so the last animation frame is written
at the fully loaded state. **Radioss extrapolates a two-point `FUNCT`
linearly**, so a two-point ramp imposes 5 % extra displacement on that frame.
The generated curves therefore have a third point at `1.1·t_end` with the same
value. This mattered: it produced a spurious 42 % difference on the stiff
Ogden 50 %-compression case.

### Which frame is compared

The OpenCourant animation frame **closest to `t_end`** and the last time step
of the Manta run. The engine runs one animation interval past `t_end` so that
a frame at `t_end` is always written, but the extra frame is not compared: it
holds the imposed strain and would let viscoplastic laws relax (this caused a
spurious 2-9 % difference before it was found). Manta ends exactly at `t_end`. Elements are paired by index:
Radioss `ELEMENT_ID` is `1..N` in order and `tools/rad2msh.py` preserves the
deck's element order. For the dogbone the pairing was cross-checked against
centroid distances.

## Stress measures and conventions

* OpenCourant writes the element **Cauchy** stress (9 components, row-major).
* Manta writes the element mean of the integration-point field:
  * small-strain behaviours: `Stress` (6 components);
  * finite-strain behaviours: `FirstPiolaKirchhoffStress` (9 components) and,
    when requested, `DeformationGradient`. The comparator converts PK1 to
    Cauchy with `σ = P Fᵀ / J`.
* Manta stores **symmetric tensors with the Kelvin convention**: the three
  shear components are multiplied by √2 (the same convention the
  MFront/OpenRadioss interface uses when converting). `tools/compare.py`
  divides them back by √2. Without this the elastic case was off by 31 % and
  the dogbone by 0.73 % instead of 0.07 % / 0.27 %.

Only convention-independent invariants are compared: `trace(σ)` and
`von Mises(σ)`. They separate the volumetric from the deviatoric response,
which turned out to be the key diagnostic.

## Timing

* Manta: `Simulation.run()` wall time (mesh/model construction excluded; it is
  reported separately as `initialize`).
* OpenCourant: the Radioss `ELAPSED TIME` from the `.out` listing (solver only).
  The full runner wall time (behaviour build + starter + bookkeeping) is also
  recorded.
* Each case is repeated and the **median** is reported.
* `perf M/OC = Manta / OpenCourant (engine)` with its relative difference.
  This is a cost ratio for the same case, not an efficiency metric: an
  explicit run performs many cheap cycles while an implicit run performs few
  expensive increments.

## Execution model

Every Manta case runs in a **fresh process** (`manta/_runner.py`):

* Manta cannot build two `PhysicalSystem` objects in one interpreter (heap
  corruption, later crashes);
* some builds crash in C++ static destructors at shutdown, so the runner ends
  with `os._exit(0)` after writing its results;
* the harness treats a nonzero exit status as fatal only when no result JSON
  was printed.

Fields are read through the API
(`StateManager.getIPField(...).toNumPy()`) rather than through `VTKExport`,
which can corrupt the process for hex8/Grid meshes.

## Adding a case

1. Put the behaviour in `manta/materials/src/` and run `manta/materials/build.sh`.
2. Add a case JSON under `cases/`.
3. For a mesh from an or_test deck, convert it with
   `tools/rad2msh.py <starter> <starter-or-groups> meshes/<name>.msh`
   (the script handles `/TETRA4`, `/TETRA10` — including the Radioss→Gmsh
   midside ordering — and `/BRICK`, and imports `/GRNOD` node groups).
4. Set `opencourant.equivalent_deck = true` and `case_file` to regenerate the
   deck with the case's BCs, or point at an existing deck.
5. Run `./tools/check.sh`; it validates the case JSON (mesh, library, decks,
   boundary names, `case_file`) and runs the harness unit tests.
6. Run one case quickly (`python3 manta/run.py ... --reps 1`,
   `python3 opencourant/run.py ...`, `python3 tools/compare.py ...`), then
   the full suite.

## Self-checks

`tools/check.sh` runs, without invoking a solver:

* shell and Python syntax checks;
* `tests/test_compare.py` — Kelvin shear convention, PK1→Cauchy, missing
  stress tensors, non-positive `J`, cell-count mismatch;
* `tests/test_make_deck.py` — flat ramp after `t_end`, BC/IMPDISP layout,
  Ismstr, rejection of unsupported element sections and property mismatches;
* `tests/test_rad2msh.py` — tet4/brick connectivity, tet10 midside ordering
  and orientation;
* `tests/test_cases.py` — every case's schema and references.
