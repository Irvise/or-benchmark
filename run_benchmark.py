#!/usr/bin/env python3
"""Run the whole benchmark: Manta, OpenCourant, and the final-state comparison.

Usage:
    python3 run_benchmark.py [--reps N] [--results DIR]
    python3 run_benchmark.py --summary-only [--results DIR]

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


def performance(manta, opencourant):
    """Manta simulation time relative to the OpenCourant engine time.

    Returns ``(ratio, rel_diff)`` where ``ratio = Manta / OC`` and
    ``rel_diff = ratio - 1``. Both times are solver times (no build/setup).
    Note that the two solvers are not doing the same amount of work per unit
    of simulated time (explicit cycles versus implicit increments), so this is
    a cost comparison for the same case, not an efficiency ratio.
    """
    if manta.get("status") != "ok" or opencourant.get("status") != "ok":
        return None, None
    m = manta.get("simulation")
    o = opencourant.get("engine")
    if not m or not o or o <= 0:
        return None, None
    ratio = m / o
    return ratio, ratio - 1.0


def build_summary(results_dir):
    manta = {r["name"]: r for r in
             json.load(open(os.path.join(results_dir, "manta.json")))}
    oc = {r["name"]: r for r in
          json.load(open(os.path.join(results_dir, "opencourant.json")))}

    cases = {}
    for path in sorted(glob.glob(os.path.join(HERE, "cases", "**", "*.json"),
                                 recursive=True)):
        case = json.load(open(path))
        cases[case["name"]] = case

    summary = []
    for name, case in cases.items():
        m, o = manta.get(name, {}), oc.get(name, {})
        entry = {"name": name, "manta": m, "opencourant": o}
        ratio, rel_diff = performance(m, o)
        if ratio is not None:
            entry["performance"] = {"ratio": ratio, "rel_diff": rel_diff}
        npz = os.path.join(results_dir, f"{name}.npz")
        if case.get("compare") and o.get("status") == "ok" \
                and m.get("status") == "ok" and o.get("vtk") \
                and os.path.exists(npz):
            try:
                entry["agreement"] = compare.compare(o["vtk"], npz)
            except (OSError, ValueError, KeyError) as e:
                # A single unreadable result must not discard the summary.
                entry["agreement"] = {"status": "comparison-failed",
                                      "error": f"{type(e).__name__}: {e}"}
        summary.append(entry)

    with open(os.path.join(results_dir, "summary.json"), "w") as f:
        json.dump(summary, f, indent=2)
    return summary


def print_table(summary, results_dir):
    header = ("case", "Manta (s)", "OC engine", "perf M/OC",
              "von Mises diff")
    print("\n{:<16} {:>11} {:>11} {:>14} {:>16}".format(*header))
    print("-" * 74)
    for e in summary:
        m, o = e["manta"], e["opencourant"]
        perf = e.get("performance")
        if perf:
            perf_text = f"{perf['ratio']:.2f}x ({100 * perf['rel_diff']:+.0f}%)"
        else:
            perf_text = "-"
        agree = e.get("agreement", {}).get("von_mises", {})
        diff = f"{100 * agree['median_rel']:.2f}% (median)" if agree else "-"
        manta_time = (f"{m['simulation']:.3f}"
                      if m.get("status") == "ok" else m.get("status", "?"))
        oc_time = (f"{o['engine']:.2f}"
                   if o.get("engine") is not None else "-")
        print("{:<16} {:>11} {:>11} {:>14} {:>16}".format(
            e["name"], manta_time[:11], oc_time, perf_text, diff))
    print("\nperf M/OC: Manta simulation time divided by the OpenCourant engine "
          "time (ratio, relative difference).")
    print(f"full results: {os.path.join(results_dir, 'summary.json')}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--results", default=os.path.join(HERE, "results"))
    ap.add_argument("--slow", action="store_true",
                    help="also run cases marked with a slow tier")
    ap.add_argument("--summary-only", action="store_true",
                    help="recompute summary.json and the table from existing results")
    args = ap.parse_args()
    env = dict(os.environ)
    py = env.get("BENCH_PYTHON", sys.executable)
    os.makedirs(args.results, exist_ok=True)

    if not args.summary_only:
        extra = ["--slow"] if args.slow else []
        run([py, "manta/run.py", "--all", "--reps", str(args.reps),
             "--results", args.results, *extra], env)
        run([py, "opencourant/run.py", "--all", "--results", args.results, *extra], env)

    print_table(build_summary(args.results), args.results)


if __name__ == "__main__":
    main()
