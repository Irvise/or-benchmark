"""Tests for the Radioss mesh converter (tools/rad2msh.py)."""
import os
import subprocess
import sys
import tempfile
import unittest

BENCH = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CUBE_NODES = [(1, (0, 0, 0)), (2, (10, 0, 0)), (3, (10, 10, 0)), (4, (0, 10, 0)),
              (5, (0, 0, 10)), (6, (10, 0, 10)), (7, (10, 10, 10)), (8, (0, 10, 10))]


def write(path, body):
    with open(path, "w") as f:
        f.write(body)


def node_lines(nodes):
    return "".join(f"{n:>10d}{p[0]:>20}{p[1]:>20}{p[2]:>20}\n" for n, p in nodes)


def read_msh(path):
    lines = open(path).read().splitlines()
    nodes, elements = {}, []
    i = lines.index("$Nodes")
    n = int(lines[i + 1])
    for l in lines[i + 2:i + 2 + n]:
        p = l.split()
        nodes[int(p[0])] = (float(p[1]), float(p[2]), float(p[3]))
    i = lines.index("$Elements")
    m = int(lines[i + 1])
    for l in lines[i + 2:i + 2 + m]:
        p = [int(x) for x in l.split()]
        if p[1] != 15:          # skip the point elements used for node groups
            elements.append({"type": p[1], "conn": p[5:]})
    return nodes, elements


class Rad2MshTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def run_converter(self, mesh_body, groups_body=""):
        mesh = os.path.join(self.tmp.name, "mesh.rad")
        groups = os.path.join(self.tmp.name, "groups.rad")
        out = os.path.join(self.tmp.name, "out.msh")
        write(mesh, mesh_body)
        write(groups, groups_body)
        subprocess.run([sys.executable, os.path.join(BENCH, "tools", "rad2msh.py"),
                        mesh, groups, out], check=True, capture_output=True)
        return read_msh(out), out

    def header(self):
        return ("#RADIOSS STARTER\n/BEGIN\nt\n 110 0\n  Mg mm s\n  Mg mm s\n"
                "/NODE\n" + node_lines(CUBE_NODES))

    def test_brick_and_groups(self):
        body = (self.header() +
                "/BRICK/1\n         7         1         2         3         4"
                "         5         6         7         8\n/END\n")
        groups = ("/GRNOD/NODE/7\nleft\n         1         2         3         4\n"
                  "/GRNOD/NODE/8\nright\n         5         6         7         8\n")
        (nodes, elements), out = self.run_converter(body, groups)
        self.assertEqual(len(nodes), 8)
        self.assertEqual(len(elements), 1)
        self.assertEqual(elements[0]["type"], 5)     # Gmsh hexahedron
        text = open(out).read()
        self.assertIn('"left"', text)
        self.assertIn('"right"', text)

    def test_tet4(self):
        body = (self.header() +
                "/TETRA4/1\n         1         1         2         3         4\n/END\n")
        (nodes, elements), _ = self.run_converter(body)
        self.assertEqual(elements[0]["type"], 4)
        self.assertEqual(elements[0]["conn"], [1, 2, 3, 4])

    def test_tet10_midside_ordering(self):
        """Radioss midside nodes are mapped onto the Gmsh edge slots."""
        corners = {1: (0, 0, 0), 2: (10, 0, 0), 3: (0, 10, 0), 4: (0, 0, 10)}
        # Radioss edge order is not the Gmsh order; use an explicit, shuffled
        # labelling of the six midpoints to make sure the converter is
        # geometric and not order-based.
        mids_phys = {
            5: (5, 0, 0),      # edge 1-2
            6: (0, 5, 5),      # edge 2-4
            7: (0, 5, 0),      # edge 1-3
            8: (5, 0, 5),      # edge 1-4
            9: (5, 5, 0),      # edge 2-3
            10: (0, 0, 5),     # edge 3-4
        }
        nodes = list(corners.items()) + list(mids_phys.items())
        body = ("#RADIOSS STARTER\n/BEGIN\nt\n 110 0\n  Mg mm s\n  Mg mm s\n"
                "/NODE\n" + node_lines(nodes) +
                "/TETRA10/1\n         1\n"
                "         1         2         3         4         5         6"
                "         7         8         9        10\n/END\n")
        (out_nodes, elements), _ = self.run_converter(body)
        conn = elements[0]["conn"]
        self.assertEqual(len(conn), 10)
        c = [out_nodes[n] for n in conn[:4]]
        gmsh_edges = [(0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)]
        for k, (a, b) in enumerate(gmsh_edges):
            mid = tuple((c[a][i] + c[b][i]) / 2 for i in range(3))
            got = out_nodes[conn[4 + k]]
            for i in range(3):
                self.assertAlmostEqual(got[i], mid[i], places=6)
        # orientation: positive volume
        def det(u, v, w):
            return (u[0] * (v[1] * w[2] - v[2] * w[1])
                    - u[1] * (v[0] * w[2] - v[2] * w[0])
                    + u[2] * (v[0] * w[1] - v[1] * w[0]))
        u = [c[1][i] - c[0][i] for i in range(3)]
        v = [c[2][i] - c[0][i] for i in range(3)]
        w = [c[3][i] - c[0][i] for i in range(3)]
        self.assertGreater(det(u, v, w), 0)


if __name__ == "__main__":
    unittest.main()
