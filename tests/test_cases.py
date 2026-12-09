"""Consistency checks for the case definitions in cases/.

These catch drift between a case JSON and the assets it references (mesh,
libraries, Radioss decks, boundary names) without running any solver.

Run with:  python3 -m unittest discover -s tests -v
"""
import glob
import json
import os
import re
import sys
import unittest

BENCH = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BENCH, "opencourant"))

import make_deck  # noqa: E402

FACES = {"left", "right", "rear", "front", "bottom", "top"}
COMPONENTS = {"UX", "UY", "UZ"}
GRID_BOUNDARY = re.compile(r"(x[01]y[01]z[01]|x[01]y[01]|x[01]z[01]|y[01]z[01])")


def case_paths():
    return sorted(glob.glob(os.path.join(BENCH, "cases", "**", "*.json"),
                            recursive=True))


def load(path):
    with open(path) as f:
        return json.load(f)


def physical_names(msh_path):
    lines = open(msh_path).read().splitlines()
    if "$PhysicalNames" not in lines:
        return set()
    i = lines.index("$PhysicalNames")
    n = int(lines[i + 1])
    return {line.split(maxsplit=2)[2].strip().strip('"')
            for line in lines[i + 2:i + 2 + n]}


class CaseTest(unittest.TestCase):
    def test_case_schema(self):
        paths = case_paths()
        self.assertTrue(paths, "no case definitions found")
        for path in paths:
            with self.subTest(case=os.path.relpath(path, BENCH)):
                self.check_schema(load(path))

    def test_case_assets(self):
        for path in case_paths():
            with self.subTest(case=os.path.relpath(path, BENCH)):
                self.check_assets(load(path), path)

    def test_behaviour_libraries(self):
        libdir = os.path.join(BENCH, "manta", "materials", "lib")
        if not os.path.isdir(libdir):
            self.skipTest("materials not built; run ./manta/materials/build.sh")
        for path in case_paths():
            case = load(path)
            lib = os.path.join(BENCH, case["material"]["library"])
            with self.subTest(case=case["name"]):
                self.assertTrue(os.path.exists(lib),
                                f"missing behaviour library {lib}")

    # -- helpers ---------------------------------------------------------- #
    def entries(self, case):
        return case.get("constraints", []) + case.get("loadings", [])

    def check_schema(self, case):
        for key in ("name", "mesh", "material", "constraints", "loadings",
                    "times", "opencourant"):
            self.assertIn(key, case, f"{case.get('name')}: missing key {key}")
        self.assertGreater(case["times"]["tEnd"], 0)
        self.assertGreaterEqual(case["times"]["nIncr"], 1)
        self.assertIn(case["mesh"]["type"], ("grid", "file"))
        for entry in self.entries(case):
            self.assertIn(entry["component"], COMPONENTS)
        for entry in case["loadings"]:
            self.assertTrue(("value" in entry) != ("points" in entry),
                            f"{case['name']}: a loading needs either 'value' or 'points'")
            if "points" in entry:
                times = [p[0] for p in entry["points"]]
                self.assertEqual(times, sorted(times))
                self.assertAlmostEqual(times[0], 0.0)
        if "tier" in case:
            self.assertIn(case["tier"], ("default", "slow"))
        if case.get("manta", {}).get("skip"):
            self.assertTrue(case["manta"].get("skip_reason"),
                            f"{case['name']}: a skipped case must state why")

    def check_assets(self, case, path):
        mesh = case["mesh"]
        if mesh["type"] == "grid":
            self.assertEqual(len(mesh["numberOfElements"]), 3)
            self.assertEqual(len(mesh["lengths"]), 3)
            for entry in self.entries(case):
                name = entry["boundary"]
                self.assertTrue(name in FACES or GRID_BOUNDARY.fullmatch(name),
                                f"{case['name']}: unknown Grid boundary {name!r}")
        else:
            msh = os.path.join(BENCH, mesh["file"])
            self.assertTrue(os.path.exists(msh),
                            f"{case['name']}: missing mesh {mesh['file']}; "
                            f"run tools/make_meshes.sh")
            names = physical_names(msh)
            for group in mesh.get("domains", []) + mesh.get("nodes", []):
                self.assertIn(group, names,
                              f"{case['name']}: {group!r} not in {mesh['file']}")

        oc = case["opencourant"]
        self.assertTrue(os.path.isdir(oc["source_dir"]),
                        f"{case['name']}: missing source_dir {oc['source_dir']}")
        self.assertTrue(os.path.exists(oc["behaviour"]),
                        f"{case['name']}: missing behaviour {oc['behaviour']}")
        for f in [oc["starter"], oc["engine"], *oc.get("extra_files", [])]:
            self.assertTrue(os.path.exists(os.path.join(oc["source_dir"], f)),
                            f"{case['name']}: missing deck {f}")

        if oc.get("equivalent_deck"):
            expected = os.path.relpath(path, os.path.join(BENCH, "cases"))
            self.assertEqual(oc.get("case_file"), expected,
                             f"{case['name']}: case_file must point at its own file")
            self.check_generatable(case, oc)

    def check_generatable(self, case, oc):
        starter = os.path.join(oc["source_dir"], oc["starter"])
        _, sections = make_deck.parse_sections(starter)
        keywords = [kw for kw, _ in sections]
        self.assertTrue(any(k.startswith("/NODE") for k in keywords),
                        f"{case['name']}: {starter} has no /NODE section")
        self.assertTrue(any(k.startswith("/PROP/") for k in keywords),
                        f"{case['name']}: {starter} has no /PROP section")
        nodes = make_deck.parse_nodes(
            next(ls for kw, ls in sections if kw.startswith("/NODE")))
        groups = make_deck.parse_groups(sections)
        for entry in self.entries(case):
            name = entry["boundary"]
            if name in groups:
                continue
            make_deck.select_nodes(nodes, name)   # raises for unknown names


if __name__ == "__main__":
    unittest.main()
