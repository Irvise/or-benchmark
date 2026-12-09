"""Helpers to build synthetic inputs for the comparator tests."""
import numpy as np


def write_legacy_vtk(path, points, cells, stress9):
    """Write a minimal legacy VTK unstructured grid with a TENSORS field.

    ``stress9`` is one row-major 3x3 tensor per cell (9 values each).
    """
    n, m = len(points), len(cells)
    width = 1 + len(cells[0])
    lines = ["# vtk DataFile Version 3.0", "vtk output", "ASCII",
             "DATASET UNSTRUCTURED_GRID", f"POINTS {n} float"]
    lines += [" ".join(repr(float(c)) for c in p) for p in points]
    lines.append(f"CELLS {m} {m * width}")
    lines += [f"{len(c)} " + " ".join(str(i) for i in c) for c in cells]
    lines.append(f"CELL_TYPES {m}")
    lines += ["10"] * m
    lines.append(f"CELL_DATA {m}")
    lines.append("TENSORS stress float")
    for t in stress9:
        values = np.asarray(t, dtype=float).reshape(9)
        lines.append(" ".join(repr(float(v)) for v in values[:3]))
        lines.append(" ".join(repr(float(v)) for v in values[3:6]))
        lines.append(" ".join(repr(float(v)) for v in values[6:9]))
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")


def write_legacy_vtk_without_tensors(path, points, cells):
    n, m = len(points), len(cells)
    lines = ["# vtk DataFile Version 3.0", "vtk output", "ASCII",
             "DATASET UNSTRUCTURED_GRID", f"POINTS {n} float"]
    lines += [" ".join(repr(float(c)) for c in p) for p in points]
    lines.append(f"CELLS {m} {m * (1 + len(cells[0]))}")
    lines += [f"{len(c)} " + " ".join(str(i) for i in c) for c in cells]
    lines.append(f"CELL_TYPES {m}")
    lines += ["10"] * m
    lines.append(f"CELL_DATA {m}")
    lines.append("SCALARS part int 1")
    lines += ["1"] * m
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")


def write_npz(path, stress, deformation_gradient=None):
    payload = {"stress": np.asarray(stress, dtype=float)}
    if deformation_gradient is not None:
        payload["deformation_gradient"] = np.asarray(deformation_gradient, dtype=float)
    np.savez(path, **payload)


TET = [[0, 1, 2, 3]]
POINTS = [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
