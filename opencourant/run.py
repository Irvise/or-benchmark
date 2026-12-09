#!/usr/bin/env python3
"""Run the OpenCourant side of each benchmark case.

Each case JSON carries an ``opencourant`` block::

    "opencourant": {
      "source_dir": "/path/to/or_test/tests/...",
      "behaviour":  "/path/to/behaviour.mfront",
      "starter":    "mfront_0000.rad",
      "engine":     "mfront_0001.rad",
      "extra_files": ["groups.rad"]
    }

The decks are copied into ``results/oc/<case>/`` and run through or_test's
``run_test.sh``. Engine time is read from the Radioss ``.out`` listing
(``ELAPSED TIME``); the last animation is converted to VTK for comparison.
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH_ROOT = os.path.dirname(HERE)


def parse_engine_time(out_path):
    try:
        text = open(out_path, errors="ignore").read()
    except OSError:
        return None
    matches = re.findall(r"ELAPSED TIME\s*=\s*([0-9.]+)", text)
    return float(matches[-1]) if matches else None


def run_case(case, results_dir):
    oc = case.get("opencourant")
    if not oc:
        return {"name": case["name"], "status": "skipped"}
    name = case["name"]
    t_end = float(case["times"]["tEnd"])
    work = os.path.join(results_dir, "oc", name)
    os.makedirs(work, exist_ok=True)
    if oc.get("equivalent_deck"):
        # generate a deck with exactly the Manta boundary conditions
        root = name.replace("-", "_")
        gen = subprocess.run([os.environ.get("BENCH_PYTHON", sys.executable),
                              os.path.join(HERE, "make_deck.py"),
                              os.path.join(os.path.dirname(HERE), "cases",
                                           oc["case_file"]), work, root],
                             capture_output=True, text=True)
        if gen.returncode != 0:
            detail = (gen.stderr or gen.stdout).strip().splitlines()
            return {"name": name, "status": "failed",
                    "error": "deck generation failed: " +
                             (detail[-1] if detail else f"exit {gen.returncode}")}
        oc = dict(oc, starter=f"{root}_0000.rad", engine=f"{root}_0001.rad")
    else:
        # always refresh: a stale copy would silently benchmark an old deck
        for f in [oc["starter"], oc["engine"], *oc.get("extra_files", [])]:
            shutil.copy(os.path.join(oc["source_dir"], f), work)
    env = dict(os.environ, OR_TEST_ROOT=os.environ["OR_TEST_ROOT"],
               MAXTIME=str(oc.get("maxTime", 3600)))
    t0 = time.perf_counter()
    proc = subprocess.run(
        [os.path.join(os.environ["OR_TEST_ROOT"], "run_test.sh"),
         oc["behaviour"], oc["starter"], oc["engine"], "."],
        cwd=work, env=env, capture_output=True, text=True)
    wall = time.perf_counter() - t0
    with open(os.path.join(work, "run.log"), "w") as f:
        f.write(proc.stdout + proc.stderr)
    if proc.returncode != 0:
        return {"name": name, "status": "failed", "wall": round(wall, 3),
                "error": (proc.stdout + proc.stderr).strip().splitlines()[-1]
                if (proc.stdout + proc.stderr).strip() else "unknown"}

    root = oc["starter"].replace("_0000.rad", "")
    engine_time = parse_engine_time(os.path.join(work, root + "_0001.out"))
    record = {"name": name, "status": "ok", "wall": round(wall, 3),
              "engine": engine_time}

    anims = sorted(glob.glob(os.path.join(work, root + "A0*")))
    if anims and os.environ.get("ANIM_TO_VTK"):
        vtk, frame_time = select_frame(anims, work, t_end)
        if vtk:
            record["vtk"] = vtk
            record["frame_time"] = frame_time
    return record


def vtk_time(path):
    """Time value written by anim_to_vtk in the FIELD block, or None."""
    try:
        lines = open(path, errors="ignore").read().splitlines()
    except OSError:
        return None
    for i, line in enumerate(lines[:20]):
        if line.split()[:1] == ["TIME"]:
            for value in lines[i + 1:i + 3]:
                try:
                    return float(value.split()[0])
                except (ValueError, IndexError):
                    continue
    return None


def select_frame(anims, work, t_end):
    """Convert the animations and return the VTK whose time is closest to
    ``t_end`` (the end of the imposed ramp). Returns ``(path, time)``."""
    best = (None, None, None)      # (distance, path, time)
    for anim in anims:
        path = anim + ".vtk"
        with open(path, "w") as f:
            subprocess.run([os.environ["ANIM_TO_VTK"], anim],
                           stdout=f, stderr=subprocess.DEVNULL)
        t = vtk_time(path)
        if t is None:
            continue
        distance = abs(t - t_end)
        if best[0] is None or distance < best[0]:
            best = (distance, path, t)
    if best[1] is None:
        return None, None
    final = os.path.join(work, "final.vtk")
    shutil.copy(best[1], final)
    return final, best[2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cases", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--results", default=os.path.join(BENCH_ROOT, "results"))
    ap.add_argument("--slow", action="store_true",
                    help="also run cases marked with a slow tier")
    args = ap.parse_args()

    paths = args.cases
    if args.all:
        paths = sorted(glob.glob(os.path.join(BENCH_ROOT, "cases", "**", "*.json"),
                                  recursive=True))
    if not paths:
        ap.error("give at least one case file or --all")
    os.makedirs(args.results, exist_ok=True)
    out = []
    for path in paths:
        case = json.load(open(path))
        if args.all and case.get("tier") == "slow" and not args.slow:
            record = {"name": case["name"], "status": "skipped",
                      "reason": "slow tier (rerun with --slow)"}
            print(json.dumps(record), flush=True)
            out.append(record)
            continue
        record = run_case(case, args.results)
        print(json.dumps(record), flush=True)
        out.append(record)
    with open(os.path.join(args.results, "opencourant.json"), "w") as f:
        json.dump(out, f, indent=2)


if __name__ == "__main__":
    main()
