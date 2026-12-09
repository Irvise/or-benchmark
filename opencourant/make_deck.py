#!/usr/bin/env python3
"""Generate a Radioss starter/engine pair that reproduces exactly the same
boundary-value problem as the Manta side of a benchmark case.

The original or_test single-element decks fix *all* nodes and then impose a
displacement on one node. That is fine for an explicit code but meaningless
for an implicit equilibrium solve (no free dof), so the Manta cases use
homogeneous-deformation BCs instead. This tool rewrites the Radioss deck with
those same BCs (same mesh, material and property, same imposed motion), so both
codes solve the same problem and final states can be compared.

Usage:
    make_deck.py <case.json> <out_dir> <root>
"""
import json
import os
import re
import sys
from collections import OrderedDict


def expand_includes(path, seen=None):
    """Return the deck's lines with #include directives spliced in."""
    seen = seen or set()
    path = os.path.abspath(path)
    if path in seen:
        return []
    seen.add(path)
    out = []
    base = os.path.dirname(path)
    for line in open(path, errors="ignore"):
        stripped = line.strip()
        if stripped.startswith("#include"):
            inc = os.path.join(base, stripped.split(None, 1)[1])
            out.extend(expand_includes(inc, seen))
        else:
            out.append(line)
    return out


def parse_sections(path):
    """Return [(keyword, [raw lines])] for a Radioss starter deck."""
    sections = []
    current = None
    header = []
    for line in expand_includes(path):
        if line.lstrip().startswith("/"):
            current = [line.rstrip("\n"), []]
            sections.append(current)
        elif current is None:
            header.append(line.rstrip("\n"))
        else:
            current[1].append(line.rstrip("\n"))
    return header, sections


def section_data(lines):
    """Non-comment, non-empty data lines of a section."""
    return [l for l in lines if l.strip() and not l.lstrip().startswith("#")]


def parse_nodes(lines):
    nodes = {}
    for l in section_data(lines):
        p = l.split()
        if len(p) >= 4 and re.fullmatch(r"-?\d+", p[0]):
            nodes[int(p[0])] = (float(p[1]), float(p[2]), float(p[3]))
    return nodes


def parse_groups(sections):
    """Named /GRNOD/NODE groups of a deck (name -> node ids)."""
    groups = {}
    for kw, lines in sections:
        if not kw.startswith("/GRNOD/NODE"):
            continue
        data = section_data(lines)
        if not data:
            continue
        name = data[0].strip()
        ids = [int(x) for l in data[1:] for x in l.split() if re.fullmatch(r"\d+", x)]
        if ids:
            groups[name] = sorted(ids)
    return groups


def select_nodes(nodes, name):
    """Select node ids for a named set (faces, corners like x0y1z0)."""
    xs = [c[0] for c in nodes.values()]
    ys = [c[1] for c in nodes.values()]
    zs = [c[2] for c in nodes.values()]
    lo = {"x": min(xs), "y": min(ys), "z": min(zs)}
    hi = {"x": max(xs), "y": max(ys), "z": max(zs)}
    faces = {"left": ("x", lo["x"]), "right": ("x", hi["x"]),
             "rear": ("y", lo["y"]), "front": ("y", hi["y"]),
             "bottom": ("z", lo["z"]), "top": ("z", hi["z"])}
    if name in faces:
        axis, value = faces[name]
        idx = "xyz".index(axis)
        return sorted(n for n, c in nodes.items() if abs(c[idx] - value) < 1e-9)
    m = re.fullmatch(r"x([01])y([01])z([01])", name)
    if m:
        target = {axis: (hi if bit == "1" else lo)[axis]
                  for axis, bit in zip("xyz", m.groups())}
        return sorted(n for n, c in nodes.items()
                      if all(abs(c["xyz".index(a)] - target[a]) < 1e-9 for a in "xyz"))
    raise ValueError(f"unknown boundary {name!r}")


def loading_points(load, t_end):
    """Piecewise-linear curve of a loading, extended flat after the ramp end.

    Radioss extrapolates a two-point curve linearly, so a frame written past
    the last abscissa would impose a larger value; the trailing flat point
    prevents that.
    """
    if "points" in load:
        points = [(float(t), float(v)) for t, v in load["points"]]
        if any(b[0] <= a[0] for a, b in zip(points, points[1:])):
            raise SystemExit(f"loading times must increase: {points}")
    else:
        points = [(0.0, 0.0), (t_end, float(load["value"]))]
    last_t, last_v = points[-1]
    if last_t < 1.1 * t_end:
        points.append((1.1 * t_end, last_v))
    return points


def tra(components):
    """Radioss /BCS translation flags, e.g. ['UX','UZ'] -> '101'."""
    return "".join("1" if f"U{a}" in components else "0" for a in "XYZ")


def format_node_list(ids, per_line=10):
    out = []
    for i in range(0, len(ids), per_line):
        out.append("".join(f"{n:>10d}" for n in ids[i:i + per_line]))
    return out


def main():
    case_path, out_dir, root = sys.argv[1:4]
    case = json.load(open(case_path))
    oc = case["opencourant"]
    src = os.path.join(oc["source_dir"], oc["starter"])
    mesh_src = os.path.join(oc["source_dir"], oc["mesh_source"]) if oc.get("mesh_source") else src
    mat_src = os.path.join(oc["source_dir"], oc["mat_source"]) if oc.get("mat_source") else src
    _, sections = parse_sections(src)
    _, mesh_sections = parse_sections(mesh_src)
    _, mat_sections = parse_sections(mat_src)

    # Sections copied verbatim. Only solid elements are supported: the
    # benchmark compares solid MFront behaviours, and a partially copied mesh
    # would produce an incomplete deck that fails much later in the starter.
    supported = ("/NODE", "/PART", "/BRICK", "/TETRA4", "/TETRA10")
    unsupported_elements = ("/SHELL", "/TRIA3", "/QUAD4", "/TRUSS", "/BEAM",
                            "/SPRING", "/SPH", "/TYPE")
    keep = OrderedDict()
    for kw, lines in mesh_sections:
        if kw.startswith(supported):
            keep[kw] = lines
        elif kw.startswith(unsupported_elements):
            raise SystemExit(
                f"{mesh_src}: element section {kw.split('/')[1]} is not "
                f"supported by the deck generator (solid elements only: "
                f"BRICK/TETRA4/TETRA10)")
    for kw, lines in mat_sections:
        if kw.startswith("/MAT"):
            override = case.get("radioss", {}).get("mat_params")
            if override:
                # Keep the material name, replace the numeric data lines. The
                # OpenRadioss starter only reads rho/E/nu from this card to
                # estimate the initial time step; laws such as Ogden ignore it.
                name = section_data(lines)[0]
                comments = [l for l in lines if l.lstrip().startswith("#")]
                lines = [name] + comments[:1] + [f"{v:>20.6E}" for v in override]
            keep[kw] = lines
    nodes = None
    for kw, lines in mesh_sections:
        if kw.startswith("/NODE"):
            nodes = parse_nodes(lines)
    named_groups = parse_groups(mesh_sections)
    if not nodes:
        raise SystemExit("no /NODE section in source deck")

    # keep /BEGIN verbatim: it carries the input format and unit system
    begin = next(ls for kw, ls in sections if kw.startswith("/BEGIN"))
    lines = ["#RADIOSS STARTER", "/BEGIN"] + begin

    for kw, ls in keep.items():
        if kw.startswith(("/BEGIN", "/TITLE")):
            continue  # /BEGIN copied above; /TITLE is inside it
        lines.append(kw)
        lines += ls

    # property: same as the source except for an explicit Ismstr, which the
    # or_test documentation recommends for user laws.
    ismstr = case.get("radioss", {}).get("ismstr", 1)
    prop_sections = [(kw, ls) for kw, ls in mesh_sections if kw.startswith("/PROP/")]
    if not prop_sections:
        raise SystemExit(f"{mesh_src}: no /PROP section to base the property "
                         f"card on")
    prop_kw, prop_lines = prop_sections[0]
    prop_parts = prop_kw.split("/")
    prop_id = prop_parts[3] if len(prop_parts) > 3 else "1"
    # /PART data: a title line followed by the numeric line "prop mat ..."
    part_values = next(
        ([int(x) for x in l.split()] for kw, ls in mesh_sections
         if kw.startswith("/PART") for l in section_data(ls)
         if all(re.fullmatch(r"-?\d+", x) for x in l.split())), None)
    if part_values and str(part_values[0]) != prop_id:
        raise SystemExit(
            f"{mesh_src}: /PART references property {part_values[0]} but the "
            f"source property card is /PROP/SOLID/{prop_id}")
    if prop_kw.startswith("/PROP/SOLID"):
        lines += [f"/PROP/SOLID/{prop_id}", "prop"]
        lines.append("#   Isolid    Ismstr")
        lines.append(f"{0:>10d}{ismstr:>10d}")
        lines.append(f"{0:>10d}{0:>10d}{0:>10d}")
        lines.append(f"{0:>10d}{1:>10d}")
    else:
        # Frame-based property cards (/PROP/TYPE6, ...) are copied verbatim:
        # Ismstr cannot be overridden without rewriting their fixed layout.
        lines.append(prop_kw)
        lines += prop_lines

    # boundary conditions: one card per constraint group, merged by group
    groups = OrderedDict()
    for c in case.get("constraints", []):
        groups.setdefault(c["boundary"], []).append(c["component"])
    for i, (name, comps) in enumerate(groups.items(), start=1):
        ids = named_groups.get(name) or select_nodes(nodes, name)
        lines.append(f"/BCS/{i}")
        lines.append(f"bc_{name}")
        # Tra and rot share one 10-character field: "  111 111"
        lines.append(f"{tra(comps) + ' 000':>10s}{0:>10d}{100 + i:>10d}")
        lines.append(f"/GRNOD/NODE/{100 + i}")
        lines.append(f"bc_{name}")
        lines += format_node_list(ids)

    # loadings: one imposed displacement per (group, component); distinct
    # groups per direction (two /IMPDISP on the same group is unreliable)
    t_end = case["times"]["tEnd"]
    for i, load in enumerate(case.get("loadings", []), start=1):
        ids = named_groups.get(load["boundary"]) or select_nodes(nodes, load["boundary"])
        gid = 200 + i
        lines.append(f"/FUNCT/{i}")
        lines.append(f"ramp_{i}")
        # Three points: the third one makes the curve flat after t_end, so a
        # frame written slightly past t_end still sees the target value.
        # Radioss extrapolates a two-point curve linearly (5% of overshoot for
        # a 5% longer run), which is significant for stiff laws.
        for t, v in loading_points(load, t_end):
            lines.append(f"{t:>20.6f}{v:>20.6f}")
        lines.append(f"/GRNOD/NODE/{gid}")
        lines.append(f"load_{load['boundary']}_{load['component']}")
        lines += format_node_list(ids)
        lines.append(f"/IMPDISP/{i}")
        lines.append(f"imp_{load['component']}")
        axis = "XYZ".index(load["component"][1])
        lines.append(f"{i:>10d}{'XYZ'[axis]:>10s}"
                     f"{0:>10d}{0:>10d}{gid:>10d}{0:>10d}")
        # second data line: FSCALE ASCALE TSTART TSTOP. The scale factor is
        # the first field whatever the direction (see or_test decks).
        lines.append("".join(f"{v:>20d}" for v in (1, 0, 0, 0)))

    lines.append("/END")
    os.makedirs(out_dir, exist_ok=True)
    starter = os.path.join(out_dir, f"{root}_0000.rad")
    with open(starter, "w") as f:
        f.write("\n".join(lines) + "\n")

    # engine deck: fixed integration settings (see docs/METHODOLOGY.md). The
    # source engine deck is deliberately not reused, so every generated case
    # runs with the same output frequency and time-step control.
    # Run one animation interval past the ramp so that a frame at exactly
    # t_end is written (a frame at the very end of the run can be missed by
    # floating point). The comparison then selects the frame at t_end, not the
    # last one: an extra held frame would let viscoplastic laws relax and was
    # measured as a spurious 7-9% difference on the Cowper-Symonds cases.
    out = ["#RADIOSS ENGINE", "/TITLE", f"{root} manta-equivalent", "/VERS/110",
           "/TFILE", "1.0E-4", "/PRINT/100", f"/RUN/{root}/1",
           f"{1.05 * t_end:>20.6f}",
           "/ANIM/DT", f"0.0 {t_end / 20:.6e}", "/ANIM/BRICK/TENS/STRESS",
           "/DT/NODA/CST", "0.90 1E-6", "/END"]
    engine = os.path.join(out_dir, f"{root}_0001.rad")
    with open(engine, "w") as f:
        f.write("\n".join(out) + "\n")
    print(f"generated {starter} and {engine}")


if __name__ == "__main__":
    main()
