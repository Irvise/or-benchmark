#!/usr/bin/env python3
"""Run one Manta benchmark case in its own process.

Invoked by :mod:`manta.run` as::

    python _runner.py <case.json> <output.npz>

Prints one JSON record on stdout; writes the element-mean stress tensor to
the ``.npz`` file. Exits with ``os._exit`` to skip C++ static destructors
(some Manta builds crash there after all results have been produced).
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common  # noqa: E402


def main():
    case_path, out_path = sys.argv[1], sys.argv[2]
    case = common.load_case(case_path)
    timings, (stress, deformation_gradient) = common.run_case(case)

    payload = {"stress": stress if stress is not None else np.empty((0, 0))}
    if deformation_gradient is not None:
        payload["deformation_gradient"] = deformation_gradient
    np.savez(out_path, **payload)

    record = {"name": case["name"], **{k: round(v, 4) for k, v in timings.items()}}
    print(json.dumps(record), flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
