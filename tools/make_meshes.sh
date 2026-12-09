#!/bin/bash
# Regenerate the Gmsh meshes used by the dogbone cases from the or_test
# Radioss decks (the meshes are derived data, so they are not committed).
set -eu
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$HERE/../lib/env.sh"
OUT="$HERE/../meshes"
mkdir -p "$OUT"
for case in tet4:dogbone_tet4.rad tet10:dogbone.rad; do
    sub=${case%%:*}; deck=${case##*:}
    python3 "$HERE/rad2msh.py" \
        "$OR_TEST_ROOT/tests/dogbone/$sub/$deck" \
        "$OR_TEST_ROOT/tests/dogbone/$sub/groups.rad" \
        "$OUT/dogbone_$sub.msh"
done
