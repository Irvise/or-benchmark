#!/usr/bin/env python3
"""Convert a Radioss starter mesh (/NODE + /TETRA4 or /TETRA10) plus
/GRNOD node groups into a Gmsh 2.2 ASCII .msh file readable by Manta.

Usage: rad2msh.py <mesh.rad> <groups.rad> <out.msh> [elem_group_name]
"""
import re
import sys

POINT_TYPE = 15


def parse_nodes(path):
    nodes = {}
    active = False
    for ln in open(path, errors="ignore"):
        s = ln.strip()
        if s.startswith("/NODE"):
            active = True
            continue
        if s.startswith("/"):
            active = False
        if active and s and not s.startswith("#"):
            p = s.split()
            if len(p) >= 4:
                nodes[int(p[0])] = (float(p[1]), float(p[2]), float(p[3]))
    return nodes


def parse_elements(path):
    """Return (keyword, [(eid, [n1..nk])]).

    Handles Radioss' wrapped layout: for TETRA10 the element id is on its
    own line and the ten node ids on the next one.
    """
    elements = []
    keyword = None
    found_keyword = None
    pending_id = None
    for ln in open(path, errors="ignore"):
        s = ln.strip()
        m = re.match(r"/(TETRA4|TETRA10|BRICK)(/\d+)?$", s)
        if m:
            keyword = m.group(1)
            found_keyword = found_keyword or keyword
            continue
        if s.startswith("/"):
            keyword = None
        if keyword and s and not s.startswith("#"):
            p = s.split()
            if all(re.fullmatch(r"-?\d+", x) for x in p):
                if len(p) == 1:
                    pending_id = int(p[0])
                elif pending_id is not None:
                    elements.append((pending_id, [int(x) for x in p]))
                    pending_id = None
                else:
                    elements.append((int(p[0]), [int(x) for x in p[1:]]))
    return found_keyword, elements


def parse_groups(path):
    groups = {}
    cur = None
    pending_name = False
    for ln in open(path, errors="ignore"):
        s = ln.strip()
        m = re.match(r"/GRNOD/NODE/\d+", s)
        if m:
            cur = s
            groups[cur] = {"name": None, "ids": []}
            pending_name = True
            continue
        if s.startswith("/"):
            cur = None
            pending_name = False
            continue
        if cur and s and not s.startswith("#"):
            if pending_name and not re.fullmatch(r"[\d\s]+", s):
                groups[cur]["name"] = s
                pending_name = False
                continue
            pending_name = False
            groups[cur]["ids"] += [int(x) for x in s.split() if re.fullmatch(r"\d+", x)]
    return groups


def reorder_tet10(conn, nodes):
    """Map Radioss tet10 connectivity to the Gmsh tet10 order.

    Corners are kept (orientation fixed if needed); each midside node is
    assigned to the Gmsh edge slot whose corner-pair midpoint matches its
    coordinates.
    """
    corners = conn[:4]
    mids = conn[4:10]
    c = [nodes[n] for n in corners]
    vol = ((c[1][0] - c[0][0]) * ((c[2][1] - c[0][1]) * (c[3][2] - c[0][2]) - (c[2][2] - c[0][2]) * (c[3][1] - c[0][1]))
           - (c[1][1] - c[0][1]) * ((c[2][0] - c[0][0]) * (c[3][2] - c[0][2]) - (c[2][2] - c[0][2]) * (c[3][0] - c[0][0]))
           + (c[1][2] - c[0][2]) * ((c[2][0] - c[0][0]) * (c[3][1] - c[0][1]) - (c[2][1] - c[0][1]) * (c[3][0] - c[0][0])))
    if vol < 0:
        corners = [corners[0], corners[2], corners[1], corners[3]]
    c = [nodes[n] for n in corners]
    gmsh_edges = [(0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)]
    ordered = list(corners)
    for (i, j) in gmsh_edges:
        target = [(c[i][k] + c[j][k]) / 2 for k in range(3)]
        best = None
        bestd = None
        for m in mids:
            d = sum((nodes[m][k] - target[k]) ** 2 for k in range(3))
            if bestd is None or d < bestd:
                best, bestd = m, d
        ordered.append(best)
    return ordered


def main():
    mesh_path, groups_path, out_path = sys.argv[1:4]
    elem_group_name = sys.argv[4] if len(sys.argv) > 4 else "domain"

    nodes = parse_nodes(mesh_path)
    keyword, elements = parse_elements(mesh_path)
    if keyword is None:
        sys.exit("no supported element section found")
    groups = parse_groups(groups_path)

    used = sorted({n for _, conn in elements for n in conn})
    renum = {old: i + 1 for i, old in enumerate(used)}

    lines = []
    lines.append("$MeshFormat\n2.2 0 8\n$EndMeshFormat")

    physical = [(3, 1, elem_group_name)]
    group_tags = {}
    tag = 2
    for gname, g in groups.items():
        nodes_in = sorted(set(g["ids"]) & set(used))
        if not nodes_in:
            continue
        name = g["name"] or f"group_{tag}"
        group_tags[gname] = (tag, name)
        physical.append((0, tag, name))
        tag += 1
    # point elements: one per node per group
    point_elems = []
    for gname, g in groups.items():
        if gname not in group_tags:
            continue
        tag_, _ = group_tags[gname]
        for n in sorted(set(g["ids"]) & set(used)):
            point_elems.append((POINT_TYPE, tag_, [renum[n]]))

    lines.append("$PhysicalNames")
    lines.append(str(len(physical)))
    for dim, t, name in physical:
        lines.append(f'{dim} {t} "{name}"')
    lines.append("$EndPhysicalNames")

    lines.append("$Nodes")
    lines.append(str(len(used)))
    for old in used:
        x, y, z = nodes[old]
        lines.append(f"{renum[old]} {x!r} {y!r} {z!r}")
    lines.append("$EndNodes")

    gmsh_type = {"TETRA4": 4, "TETRA10": 11, "BRICK": 5}[keyword]
    lines.append("$Elements")
    lines.append(str(len(elements) + len(point_elems)))
    eid = 1
    for _, conn in elements:
        if keyword == "TETRA10":
            conn = reorder_tet10(conn, nodes)
        nodes_str = " ".join(str(renum[n]) for n in conn)
        lines.append(f"{eid} {gmsh_type} 2 1 1 {nodes_str}")
        eid += 1
    for t, phys, conn in point_elems:
        nodes_str = " ".join(str(n) for n in conn)
        lines.append(f"{eid} {t} 2 {phys} 1 {nodes_str}")
        eid += 1
    lines.append("$EndElements")

    with open(out_path, "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"wrote {out_path}: {len(used)} nodes, {len(elements)} {keyword} elements, {len(point_elems)} group points")


if __name__ == "__main__":
    main()
