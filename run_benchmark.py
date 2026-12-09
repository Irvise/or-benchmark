#!/usr/bin/env python3
"""Run the whole benchmark: Manta, OpenCourant, and the final-state comparison.

Usage:
    python3 run_benchmark.py [--reps N] [--results DIR]

Requires the environment from ``lib/env.sh`` (Manta runtime + or_test/OpenCourant).
"""
import argparse
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))

import compare  # noqa: E402


def run(cmd, env):
    print("+", " ".join(cmd), flush=True)
    proc = subprocess.run(cmd, cwd=HERE, env=env)
    if proc.returncode != 0:
        sys.exit(f"command failed: {' '.join(cmd)}")


def label(rec):
    if rec.get("status") != "ok":
        return rec.get("error", rec.get("status", "?"))
    return f"{rec['simulation']:.3f}s"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--results", default=os.path.join(HERE, "results"))
    args = ap.parse_args()
    env = dict(os.environ)
    py = env.get("BENCH_PYTHON", sys.executable)
    os.makedirs(args.results, exist_ok=True)

    run([py, "manta/run.py", "--all", "--reps", str(args.reps),
         "--results", args.results], env)
    run([py, "opencourant/run.py", "--all", "--results", args.results], env)

    manta = {r["name"]: r for r in
             json.load(open(os.path.join(args.results, "manta.json")))}
    oc = {r["name"]: r for r in
          json.load(open(os.path.join(args.results, "opencourant.json")))}

    cases = {}
    for path in sorted(glob.glob(os.path.join(HERE, "cases", "**", "*.json"),
                                 recursive=True)):
        case = json.load(open(path))
        cases[case["name"]] = case

    summary = []
    for name, case in cases.items():
        m, o = manta.get(name, {}), oc.get(name, {})
        entry = {"name": name, "manta": m, "opencourant": o}
        npz = os.path.join(args.results, f"{name}.npz")
        if case.get("compare") and o.get("status") == "ok" and m.get("status") == "ok" \
                and o.get("vtk") and os.path.exists(npz):
            entry["agreement"] = compare.compare(o["vtk"], npz)
        summary.append(entry)

    with open(os.path.join(args.results, "summary.json"), "w") as f:
        json.dump(summary, f, indent=2)

    print("\n{:<16} {:>12} {:>12} {:>18} {:>18}".format(
        "case", "Manta (s)", "OC engine (s)", "OC wall (s)", "von Mises diff"))
    print("-" * 82)
    for e in summary:
        m, o = e["manta"], e["opencourant"]
        agree = e.get("agreement", {}).get("von_mises", {})
        diff = (f"{100 * agree['median_rel']:.2f}% (median)"
                if agree else "-")
        print("{:<16} {:>12} {:>12} {:>18} {:>18}".format(
            e["name"], label(m)[:12],
            f"{o['engine']:.2f}" if o.get("engine") is not None else "-",
            f"{o['wall']:.2f}" if o.get("wall") is not None else "-", diff))
    print(f"\nfull results: {os.path.join(args.results, 'summary.json')}")


if __name__ == "__main__":
    main()
