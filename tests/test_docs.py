"""Check that the numbers reported in RESULTS.md match results/summary.json.

Skipped when no benchmark has been run (results/ is git-ignored).
"""
import json
import os
import re
import unittest

BENCH = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUMMARY = os.path.join(BENCH, "results", "summary.json")
RESULTS = os.path.join(BENCH, "RESULTS.md")


def parse_results_table(path):
    """Rows of the default-tier table in RESULTS.md, keyed by case name."""
    rows = {}
    for line in open(path):
        if not line.startswith("| "):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 7:
            continue
        name = cells[0]
        try:
            manta = float(cells[2])
            oc = float(cells[3])
        except ValueError:
            continue                      # header / separator / skipped rows
        perf = re.search(r"([0-9.]+)x", cells[4])
        diff = re.search(r"([0-9.]+)\s*%", cells[6])
        rows[name] = {"manta": manta, "oc": oc,
                      "perf": float(perf.group(1)) if perf else None,
                      "diff": float(diff.group(1)) / 100 if diff else None}
    return rows


class ResultsDocTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.path.exists(SUMMARY):
            raise unittest.SkipTest("no results/; run the benchmark first")
        cls.summary = {e["name"]: e for e in json.load(open(SUMMARY))}
        cls.doc = parse_results_table(RESULTS)

    def test_every_measured_case_is_documented(self):
        for name, e in self.summary.items():
            if e["manta"].get("status") == "ok":
                self.assertIn(name, self.doc,
                              f"RESULTS.md has no row for {name}")

    def test_no_stale_rows(self):
        for name in self.doc:
            self.assertIn(name, self.summary,
                          f"RESULTS.md documents unknown case {name}")

    def test_numbers_match(self):
        for name, e in self.summary.items():
            row = self.doc.get(name)
            if not row or e["manta"].get("status") != "ok":
                continue
            with self.subTest(case=name):
                self.assertAlmostEqual(row["manta"], e["manta"]["simulation"],
                                       delta=0.03)
                if e["opencourant"].get("engine") is not None:
                    self.assertAlmostEqual(row["oc"], e["opencourant"]["engine"],
                                           delta=0.03)
                if "performance" in e:
                    self.assertAlmostEqual(row["perf"],
                                           e["performance"]["ratio"], delta=0.03)
                v = e.get("agreement", {}).get("von_mises", {})
                if v:
                    self.assertAlmostEqual(row["diff"], v["median_rel"],
                                           delta=5e-4)


if __name__ == "__main__":
    unittest.main()
