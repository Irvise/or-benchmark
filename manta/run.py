#!/usr/bin/env python3
"""Run Manta benchmark cases, one subprocess per case and repetition.

Usage:
    python3 manta/run.py cases/single-element/law44-shear.json [--reps N]
    python3 manta/run.py --all [--reps N]

Results are written to ``results/manta.json``. Each case also leaves its
element-mean stress tensor in ``results/<case>.npz`` for the comparison
against OpenCourant.
"""
import argparse
import glob
import json
import os
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH_ROOT = os.path.dirname(HERE)
RUNNER = os.path.join(HERE, "_runner.py")


def python_executable():
    return os.environ.get("BENCH_PYTHON", sys.executable)


def run_once(case_path, out_path, log_path, extra_env=None):
    env = dict(os.environ)
    if extra_env:
        env.update(extra_env)
    proc = subprocess.run([python_executable(), "-u", RUNNER, case_path, out_path],
                          capture_output=True, text=True, env=env)
    with open(log_path, "w") as f:
        f.write(proc.stdout + proc.stderr)
    record = None
    for line in reversed(proc.stdout.splitlines()):
        line = line.strip()
        if line.startswith("{") and '"simulation"' in line:
            record = json.loads(line)
            break
    if record is None:
        detail = ""
        for line in reversed((proc.stdout + proc.stderr).splitlines()):
            if "Error" in line or "error" in line:
                detail = line.strip()
                break
        return {"status": "failed", "exit": proc.returncode, "error": detail}
    record["status"] = "ok"
    return record


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cases", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--reps", type=int, default=1)
    ap.add_argument("--slow", action="store_true",
                    help="also run cases marked with a slow tier")
    ap.add_argument("--results", default=os.path.join(BENCH_ROOT, "results"))
    args = ap.parse_args()

    paths = args.cases
    if args.all:
        paths = sorted(glob.glob(os.path.join(BENCH_ROOT, "cases", "**", "*.json"),
                                  recursive=True))
    if not paths:
        ap.error("give at least one case file or --all")
    if args.reps < 1:
        ap.error("--reps must be >= 1")

    os.makedirs(args.results, exist_ok=True)
    results = []
    for path in paths:
        cfg = json.load(open(path))
        name = cfg["name"]
        if args.all and cfg.get("tier") == "slow" and not args.slow:
            record = {"name": name, "status": "skipped",
                      "reason": "slow tier (rerun with --slow)"}
            print(json.dumps(record), flush=True)
            results.append(record)
            continue
        if cfg.get("manta", {}).get("skip"):
            record = {"name": name, "status": "skipped",
                      "reason": cfg["manta"].get("skip_reason", "")}
            print(json.dumps(record), flush=True)
            results.append(record)
            continue
        npz = os.path.join(args.results, f"{name}.npz")
        runs = []
        for rep in range(args.reps):
            log = os.path.join(args.results, f"{name}.run{rep}.log")
            runs.append(run_once(os.path.abspath(path), npz, log, cfg.get("env")))
            if runs[-1]["status"] != "ok":
                break
        if runs[-1]["status"] != "ok":
            record = {"name": name, **runs[-1]}
        else:
            keys = [k for k in runs[0] if k not in ("name", "status")]
            record = {"name": name, "status": "ok", "reps": len(runs)}
            for k in keys:
                record[k] = round(statistics.median(r[k] for r in runs), 4)
        print(json.dumps(record), flush=True)
        results.append(record)

    with open(os.path.join(args.results, "manta.json"), "w") as f:
        json.dump(results, f, indent=2)


if __name__ == "__main__":
    main()
