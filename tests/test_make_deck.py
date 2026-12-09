"""Tests for the equivalent-deck generator (opencourant/make_deck.py)."""
import json
import os
import sys
import tempfile
import unittest

BENCH = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BENCH, "opencourant"))

import make_deck  # noqa: E402

SOURCE_STARTER = """#RADIOSS STARTER
/BEGIN
test
       110         0
                  Mg                  mm                   s
                  Mg                  mm                   s
/MAT/USER01/1
MFront_test
#              RHO_I
              7.8E-9
#                  E                  nu
              205000                  .3
/PROP/SOLID/1
prop
#   Isolid    Ismstr
         0         1                   0                   0         0         0                   0
                   0                   0                   0
                    0         1
/NODE
         1                   0                   0                   0
         2                  10                   0                   0
         3                  10                  10                   0
         4                   0                  10                   0
         5                   0                   0                  10
         6                  10                   0                  10
         7                  10                  10                  10
         8                   0                  10                  10
/PART/1
part
         1         1         0
/BRICK/1
         7         1         2         3         4         5         6         7         8
/END
"""

ENGINE = """#RADIOSS ENGINE
/TITLE
x
/VERS/110
/RUN/test/1
        1.0
/END
"""


def make_case(t_end=0.01, value=0.2, extra_mesh=""):
    return {
        "name": "unit-test",
        "constraints": [
            {"boundary": "bottom", "component": "UX"},
            {"boundary": "bottom", "component": "UY"},
            {"boundary": "bottom", "component": "UZ"},
        ],
        "loadings": [{"boundary": "top", "component": "UX", "value": value}],
        "times": {"tEnd": t_end, "nIncr": 10},
        "radioss": {"ismstr": 10},
        "opencourant": {
            "source_dir": "",
            "behaviour": "b.mfront",
            "starter": "test_0000.rad",
            "engine": "test_0001.rad",
            "equivalent_deck": True,
            "case_file": "unit-test.json",
        },
    }


class MakeDeckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.src = os.path.join(self.tmp.name, "src")
        os.makedirs(self.src)
        self.write("test_0000.rad", SOURCE_STARTER)
        self.write("test_0001.rad", ENGINE)

    def write(self, name, body):
        with open(os.path.join(self.src, name), "w") as f:
            f.write(body)

    def generate(self, case):
        case_path = os.path.join(self.tmp.name, "unit-test.json")
        case["opencourant"]["source_dir"] = self.src
        with open(case_path, "w") as f:
            json.dump(case, f)
        out = os.path.join(self.tmp.name, "out")
        old = sys.argv
        try:
            sys.argv = ["make_deck.py", case_path, out, "root"]
            make_deck.main()
        finally:
            sys.argv = old
        return (open(os.path.join(out, "root_0000.rad")).read(),
                open(os.path.join(out, "root_0001.rad")).read())

    def test_ramp_has_a_flat_segment(self):
        starter, engine = self.generate(make_case(t_end=0.01, value=0.2))
        funct = starter.split("/FUNCT/1")[1].split("/GRNOD")[0]
        rows = [l.split() for l in funct.splitlines() if l.strip()
                and l.strip()[0].isdigit() or l.strip().startswith("-")]
        self.assertEqual(len(rows), 3)
        self.assertAlmostEqual(float(rows[1][0]), 0.01)
        self.assertAlmostEqual(float(rows[2][0]), 0.011)
        self.assertAlmostEqual(float(rows[1][1]), 0.2)
        self.assertAlmostEqual(float(rows[2][1]), 0.2)   # flat after t_end
        # run one animation interval past t_end so a frame at t_end exists;
        # the runner selects that frame (not the last one)
        run_line = engine.split("/RUN/root/1")[1].splitlines()[1].strip()
        self.assertAlmostEqual(float(run_line), 1.05 * 0.01)

    def test_boundary_conditions_and_driver(self):
        starter, _ = self.generate(make_case())
        self.assertIn("111 000", self.bc_line(starter, "bc_bottom"))
        impdisp = starter.split("/IMPDISP/1")[1].splitlines()
        self.assertEqual(impdisp[1].strip(), "imp_UX")
        fields = impdisp[2].split()
        self.assertEqual(fields[1], "X")        # direction
        self.assertEqual(fields[4], "201")      # node-group id

    def test_ismstr_is_applied(self):
        starter, _ = self.generate(make_case())
        prop = starter.split("/PROP/SOLID/1")[1].split("/BCS")[0]
        isolid_ismstr = next(line for line in prop.splitlines()
                             if len(line.split()) >= 2
                             and all(x.lstrip("-").isdigit() for x in line.split()))
        self.assertEqual(isolid_ismstr.split()[1], "10")

    def test_named_groups_are_reused(self):
        starter, _ = self.generate(make_case())
        # the source deck has no named groups, so the geometric "bottom" and
        # "top" selectors must have been used
        self.assertIn("bc_bottom", starter)
        self.assertIn("load_top_UX", starter)

    def test_piecewise_ramp_is_reproduced(self):
        case = make_case(t_end=6e-4)
        case["loadings"] = [{"boundary": "top", "component": "UZ",
                             "points": [[0.0, 0.0], [2e-4, 0.5],
                                        [4e-4, 0.0], [6e-4, 0.5]]}]
        starter, _ = self.generate(case)
        funct = starter.split("/FUNCT/1")[1].split("/GRNOD")[0]
        rows = [l.split() for l in funct.splitlines()
                if l.strip() and l.strip()[0].isdigit()]
        self.assertEqual(len(rows), 5)              # 4 points + flat tail
        self.assertAlmostEqual(float(rows[1][0]), 2e-4)
        self.assertAlmostEqual(float(rows[1][1]), 0.5)
        self.assertAlmostEqual(float(rows[2][1]), 0.0)
        self.assertAlmostEqual(float(rows[3][1]), 0.5)
        self.assertAlmostEqual(float(rows[4][0]), 1.1 * 6e-4)
        self.assertAlmostEqual(float(rows[4][1]), 0.5)

    def test_non_solid_property_card_is_copied(self):
        self.write("test_0000.rad", SOURCE_STARTER.replace(
            "/PROP/SOLID/1\nprop",
            "/PROP/TYPE6/1\northo_frame\n#   Isolid    Ismstr\n"
            "         0         1                   0                   0"
            "                   0\n                   0                   0"
            "                   0\n                   1                   0"
            "                   0         0         0         1"))
        starter, _ = self.generate(make_case())
        self.assertIn("/PROP/TYPE6/1", starter)
        self.assertIn("ortho_frame", starter)

    def test_unsupported_element_section_is_rejected(self):
        self.write("test_0000.rad", SOURCE_STARTER.replace(
            "/END", "/SHELL/1\nshell\n         1         1         1         2         3\n/END"))
        with self.assertRaises(SystemExit) as ctx:
            self.generate(make_case())
        self.assertIn("not supported", str(ctx.exception))

    def test_part_property_mismatch_is_rejected(self):
        self.write("test_0000.rad", SOURCE_STARTER.replace(
            "/PART/1\npart\n         1         1         0",
            "/PART/1\npart\n         2         1         0"))
        with self.assertRaises(SystemExit) as ctx:
            self.generate(make_case())
        self.assertIn("references property 2", str(ctx.exception))

    @staticmethod
    def bc_line(starter, title):
        block = starter.split(title)[1]
        return block.splitlines()[1]


if __name__ == "__main__":
    unittest.main()
