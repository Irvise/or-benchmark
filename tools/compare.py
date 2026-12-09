#!/usr/bin/env python3
"""Compare final-state stresses between OpenCourant and Manta.

* OpenCourant: legacy VTK animation converted to ``final.vtk``; element-centred
  9-component Cauchy stress in row-major 3x3 order.
* Manta: ``.npz`` written by ``manta/_runner.py``. ``stress`` holds the
  element-mean stress at the integration points; ``deformation_gradient`` is
  present for finite-strain cases. Manta stores 9-component tensors in Voigt
  order ``[xx, yy, zz, xy, xz, yz, yx, zx, zy]`` and 6-component tensors as
  ``[xx, yy, zz, xy, xz, yz]``, with the Kelvin convention on the shear
  components.

For finite-strain cases the Manta field is the first Piola-Kirchhoff stress,
so it is converted to Cauchy (``sigma = P F^T / J``) before comparing with the
Radioss output. Elements with ``J <= 0`` (inverted/collapsed) are excluded and
reported.

Only convention-independent invariants (trace, von Mises) are compared.
Elements are paired by index: Radioss ``ELEMENT_ID`` is 1..N in order and the
generated meshes preserve the deck's element order.

Usage:
    python3 tools/compare.py results/oc/<case>/final.vtk results/<case>.npz
"""
import sys

import numpy as np


# --------------------------------------------------------------------------- #
# readers
# --------------------------------------------------------------------------- #
def read_legacy_vtk(path):
    """Return ``(points, cells, tensors)``; ``tensors`` is ``None`` when the
    file has no ``TENSORS`` block (e.g. a deck that only outputs strains)."""
    lines = open(path).read().splitlines()
    points, cells, tensors = None, [], None
    n_cells = 0
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("POINTS"):
            n = int(line.split()[1])
            values, j = [], i + 1
            while len(values) < 3 * n:
                values += [float(v) for v in lines[j].split()]
                j += 1
            points = np.array(values[:3 * n]).reshape(n, 3)
            i = j
            continue
        if line.startswith("CELLS"):
            n, j = int(line.split()[1]), i + 1
            while len(cells) < n:
                parts = [int(x) for x in lines[j].split()]
                if len(parts) >= 5:
                    cells.append(parts[1:5])
                j += 1
            i = j
            continue
        if line.startswith("CELL_DATA"):
            n_cells = int(line.split()[1])
            i += 1
            continue
        if line.startswith("TENSORS"):
            values, j = [], i + 1
            while len(values) < 9 * n_cells and j < len(lines):
                s = lines[j].strip()
                if s.startswith(("SCALARS", "VECTORS", "TENSORS", "FIELD",
                                 "POINT_DATA", "CELL_DATA")):
                    break
                values += [float(v) for v in s.split()]
                j += 1
            if len(values) < 9 * n_cells:
                raise ValueError(f"{path}: truncated TENSORS block "
                                 f"({len(values)} values for {n_cells} cells)")
            tensors = np.array(values[:9 * n_cells]).reshape(n_cells, 9)
            i = j
            continue
        i += 1
    return points, np.array(cells), tensors


# --------------------------------------------------------------------------- #
# tensor conventions
# --------------------------------------------------------------------------- #
def manta_voigt_to_matrix(t, kelvin_shear=True):
    """(n, 6|9) Manta storage -> (n, 3, 3).

    Manta stores *symmetric stress tensors* with the Kelvin convention: the
    three shear components are multiplied by sqrt(2) (the same convention the
    MFront/OpenRadioss interface converts to). ``kelvin_shear=False`` is used
    for the deformation gradient, which is stored as a plain tensor.
    """
    t = np.atleast_2d(np.asarray(t, dtype=float))
    out = np.zeros((t.shape[0], 3, 3))
    shear = t[:, 3:6] / np.sqrt(2.0) if (kelvin_shear and t.shape[1] == 6) else t[:, 3:6]
    out[:, 0, 0] = t[:, 0]
    out[:, 1, 1] = t[:, 1]
    out[:, 2, 2] = t[:, 2]
    out[:, 0, 1] = out[:, 1, 0] = shear[:, 0]
    out[:, 0, 2] = out[:, 2, 0] = shear[:, 1]
    out[:, 1, 2] = out[:, 2, 1] = shear[:, 2]
    if t.shape[1] == 9:          # keep the skew part (matters for F)
        out[:, 1, 0] = t[:, 6]
        out[:, 2, 0] = t[:, 7]
        out[:, 2, 1] = t[:, 8]
    return out


def row_major_to_matrix(t):
    return t.reshape(-1, 3, 3)


def pk1_to_cauchy(pk1, deformation_gradient):
    """``sigma = P F^T / J`` for the cells with ``J > 0``.

    Returns ``(matrix, valid)`` where ``valid`` marks the cells with a
    positive determinant. Inverted/collapsed cells keep NaN and are excluded
    by the caller.
    """
    P = manta_voigt_to_matrix(pk1, kelvin_shear=False)
    F = manta_voigt_to_matrix(deformation_gradient, kelvin_shear=False)
    J = np.linalg.det(F)
    valid = J > 1e-12
    out = np.full((P.shape[0], 3, 3), np.nan)
    if np.any(valid):
        out[valid] = np.einsum("nij,nkj->nik", P[valid], F[valid]) / J[valid, None, None]
    return out, valid


def invariants(stress_matrix):
    xx, yy, zz = stress_matrix[:, 0, 0], stress_matrix[:, 1, 1], stress_matrix[:, 2, 2]
    xy, xz, yz = stress_matrix[:, 0, 1], stress_matrix[:, 0, 2], stress_matrix[:, 1, 2]
    trace = xx + yy + zz
    vm = np.sqrt(0.5 * ((xx - yy) ** 2 + (yy - zz) ** 2 + (zz - xx) ** 2)
                 + 3 * (xy ** 2 + xz ** 2 + yz ** 2))
    return trace, vm


# --------------------------------------------------------------------------- #
# comparison
# --------------------------------------------------------------------------- #
def compare(vtk_path, npz_path):
    """Return a dict describing the comparison, or ``{"status": ...}`` when
    the inputs cannot be compared (missing stress data, ...)."""
    _, _, oc_raw = read_legacy_vtk(vtk_path)
    if oc_raw is None:
        return {"status": "no-oc-stress"}

    data = np.load(npz_path)
    manta_raw = data["stress"]
    if manta_raw.size == 0:
        return {"status": "no-manta-stress"}
    if manta_raw.ndim == 1:            # single cell written by hand
        manta_raw = manta_raw.reshape(1, -1)

    valid = np.ones(manta_raw.shape[0], dtype=bool)
    if manta_raw.shape[1] == 9 and "deformation_gradient" in data:
        manta_matrix, valid = pk1_to_cauchy(manta_raw, data["deformation_gradient"])
        measure = "cauchy (from PK1)"
    elif manta_raw.shape[1] in (6, 9):
        manta_matrix = manta_voigt_to_matrix(manta_raw)
        measure = "cauchy/engineering"
    else:
        return {"status": f"unsupported-manta-stress-shape-{manta_raw.shape[1]}"}

    counts = {"oc": int(len(oc_raw)), "manta": int(len(manta_matrix))}
    n = min(counts["oc"], counts["manta"])
    oc_matrix = row_major_to_matrix(oc_raw[:n])
    manta_matrix = manta_matrix[:n]
    mask = valid[:n]

    tr_oc, vm_oc = invariants(oc_matrix)
    tr_m, vm_m = invariants(manta_matrix)
    if not np.all(mask):
        tr_oc, vm_oc = tr_oc[mask], vm_oc[mask]
        tr_m, vm_m = tr_m[mask], vm_m[mask]
    if len(tr_oc) == 0:
        return {"status": "no-valid-cells", "cell_counts": counts}

    def stats(a, b):
        rel = np.abs(a - b) / np.maximum(np.maximum(np.abs(a), np.abs(b)), 1e-12)
        return {"oc_mean": float(a.mean()), "manta_mean": float(b.mean()),
                "median_rel": float(np.median(rel)), "mean_rel": float(rel.mean())}

    result = {"n_cells": int(len(tr_oc)), "cell_counts": counts,
              "measure": measure,
              "trace": stats(tr_oc, tr_m),
              "von_mises": stats(vm_oc, vm_m)}
    if counts["oc"] != counts["manta"]:
        # Element deletion or a different mesh: pairing by index is only
        # meaningful while the element sequences agree.
        result["truncated"] = True
    if not np.all(mask):
        result["excluded_nonpositive_j"] = int((~mask).sum())
    if len(tr_oc) > 2:
        result["von_mises_correlation"] = float(np.corrcoef(vm_oc, vm_m)[0, 1])
    return result


def main():
    print(compare(sys.argv[1], sys.argv[2]))


if __name__ == "__main__":
    main()
