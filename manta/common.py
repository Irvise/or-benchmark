"""Shared helpers for the Manta side of the benchmark.

A benchmark case is a JSON document (see ``cases/``)::

    {
      "name": "law44-shear",
      "mesh": {"type": "grid", "numberOfElements": [1, 1, 1], "lengths": [10, 10, 10]},
      "material": {
        "library": "materials/lib/libCowperSymondsPlasticity-generic.so",
        "behavior": "CowperSymondsPlasticity",
        "properties": {},
        "options": {}
      },
      "constraints": [{"boundary": "bottom", "component": "UZ"}, ...],
      "loadings": [{"boundary": "top", "component": "UX", "value": 6.0}],
      "times": {"tEnd": 0.001, "nIncr": 100},
      "post": {"field": "Stress"}
    }

A loading is either a single ramp from 0 at t=0 to ``value`` at ``tEnd``, or
an explicit piecewise-linear curve ``points: [[t, value], ...]`` (used for
cyclic loadings).

IMPORTANT: Manta must not build more than one ``PhysicalSystem`` per
interpreter process (doing so corrupts the heap and crashes at shutdown), so
every case is run in a fresh process by :mod:`manta.run`.
"""
import json
import os
import time

import numpy as np

import manta

BENCH_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_case(path):
    with open(path) as f:
        case = json.load(f)
    case["_path"] = os.path.abspath(path)
    _resolve_paths(case)
    return case


def _resolve_paths(case):
    lib = case["material"]["library"]
    if not os.path.isabs(lib):
        case["material"]["library"] = os.path.join(BENCH_ROOT, lib)
    mesh = case["mesh"]
    if mesh.get("type") == "file" and not os.path.isabs(mesh["file"]):
        mesh["file"] = os.path.join(BENCH_ROOT, mesh["file"])


def loading_curve(load, t_end):
    """Return the (times, values) of a loading's piecewise-linear curve."""
    if "points" in load:
        points = load["points"]
        if not points:
            raise ValueError("empty loading curve")
        ts = [float(p[0]) for p in points]
        vs = [float(p[1]) for p in points]
        if any(b <= a for a, b in zip(ts, ts[1:])):
            raise ValueError(f"loading times must increase: {ts}")
        if abs(ts[0]) > 1e-12:
            raise ValueError(f"loading curve must start at t=0: {ts[0]}")
        return ts, vs
    return [0.0, t_end], [0.0, float(load["value"])]


def domain_name(case):
    mesh = case["mesh"]
    return mesh.get("domain", "cube") if mesh["type"] == "grid" else mesh["domains"][0]


def _mesh_parameters(case):
    mesh = case["mesh"]
    if mesh["type"] == "grid":
        return {"generator": "Grid",
                "spaceDimension": 3,
                "numberOfElements": mesh["numberOfElements"],
                "lengths": mesh["lengths"]}
    params = {"file": mesh["file"],
              "format": mesh.get("format", "gmsh"),
              "spaceDimension": 3,
              "partitionMethod": mesh.get("partitionMethod", "RIB"),
              "domains": mesh["domains"]}
    if mesh.get("nodes"):
        params["nodes"] = mesh["nodes"]
    return params


def run_case(case):
    """Build and run the case once.

    Returns ``(timings, (stress, deformation_gradient))`` where ``timings``
    holds the initialize and simulation durations in seconds and the two
    arrays are element means (either may be ``None``).
    """
    domain = domain_name(case)
    material = case["material"]
    ps = manta.PhysicalSystem(mesh=_mesh_parameters(case))

    bricks = [{"ImplicitMechanicsSolidMaterial": {
        "material": domain,
        "library": material["library"],
        "behavior": material["behavior"],
        **material.get("options", {}),
    }}]
    for c in case.get("constraints", []):
        bricks.append({"ImposedDisplacement": {"boundary": c["boundary"],
                                               "component": c["component"]}})
    for i, l in enumerate(case.get("loadings", [])):
        bricks.append({"ImposedDisplacement": {"boundary": l["boundary"],
                                               "component": l["component"],
                                               "value": f"load_{i}"}})

    model_parameters = {"bricks": bricks}
    if case.get("solver"):
        # e.g. {"Newton": {"maximumNumberOfIterations": 25, ...}}
        model_parameters["nonlinearSolver"] = case["solver"]
    if case.get("linearSolver"):
        model_parameters["linearSolver"] = case["linearSolver"]
    ps.setModel(manta.Model("ImplicitMechanics", ps, **model_parameters))

    for name, value in material.get("properties", {}).items():
        ps.addProperty("Constant", material=domain, name=name, value=value)

    ps.addLoading("ConstantUniformScalar", material=domain, name="Temperature",
                  value=material.get("temperature", 293.15))

    # Behaviours designed for an oriented material frame (e.g. single-crystal
    # laws) declare a RotationMatrixToMaterialFrame dependency.
    rotation = material.get("rotationMatrix")
    if rotation:
        ps.addLoading("ConstantUniform", material=domain,
                      name="RotationMatrixToMaterialFrame", value=rotation)

    t_end = case["times"]["tEnd"]
    for i, l in enumerate(case.get("loadings", [])):
        times, values = loading_curve(l, t_end)
        ps.addLoadingEvolution(
            f"load_{i}",
            lambda t, ts=times, vs=values: float(np.interp(t, ts, vs)))

    t0 = time.perf_counter()
    ps.initialize()
    t1 = time.perf_counter()

    n_incr = case["times"]["nIncr"]
    times = [i * t_end / n_incr for i in range(n_incr + 1)]
    manta.Simulation(ps, times=times).run()
    t2 = time.perf_counter()

    timings = {"initialize": t1 - t0, "simulation": t2 - t1, "total": t2 - t0}
    return timings, _post_fields(ps, case, domain)


def _mean_per_cell(ps, domain, field_name):
    # FieldDataStore stores each entity's values contiguously (entityOffset +
    # valueStride * valueRank), so flattening yields cell-major blocks. This
    # assumes a single quadrature, i.e. the same number of IPs per cell.
    field = ps.getStateManager().getIPField(
        domain, manta.TimeStepStage.endOfTimeStep, field_name)
    values = np.asarray(field.toNumPy(), dtype=float)
    n_cells = ps.getMeshSet(domain).numItems()
    flat = values.reshape(-1, values.shape[-1])
    if n_cells == 0 or flat.shape[1] not in (6, 9):
        return None
    per_cell = flat.shape[0] // n_cells
    return flat.reshape(n_cells, per_cell, flat.shape[1]).mean(axis=1)


def _post_fields(ps, case, domain):
    """Return (stress, deformation_gradient) element means (either may be None)."""
    post = case.get("post")
    if not post:
        return None, None
    stress = _mean_per_cell(ps, domain, post["field"])
    deformation_gradient = None
    if post.get("deformationGradient", False):
        deformation_gradient = _mean_per_cell(ps, domain, "DeformationGradient")
    return stress, deformation_gradient
