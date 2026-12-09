#!/bin/bash
# Fast checks: unit tests, script syntax, case-definition consistency.
# Does not run any solver. Use run_benchmark.py for the benchmarks.
set -eu
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$HERE/../lib/env.sh"
PY="${BENCH_PYTHON:-python3}"

echo "== shell syntax"
for s in "$HERE/../lib/env.sh" "$HERE/../manta/materials/build.sh" \
         "$HERE/../tools/make_meshes.sh" "$HERE/check.sh"; do
    bash -n "$s"
done
echo "ok"

echo "== python syntax"
"$PY" -m py_compile \
    "$HERE/../manta/common.py" "$HERE/../manta/run.py" \
    "$HERE/../manta/_runner.py" "$HERE/../opencourant/run.py" \
    "$HERE/../opencourant/make_deck.py" "$HERE/../tools/compare.py" \
    "$HERE/../tools/rad2msh.py" "$HERE/../run_benchmark.py"
echo "ok"

echo "== unit tests"
cd "$HERE/.."
"$PY" -m unittest discover -s tests -t . -v

echo "== done"
