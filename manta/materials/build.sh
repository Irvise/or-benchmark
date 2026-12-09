#!/bin/bash
# Build every behaviour in src/ with MFront's `generic` interface (the
# interface Manta's Python frontend uses) into lib/.
#
# Each behaviour is compiled in its own scratch directory: MFront's --obuild
# writes ./src and ./include in the current directory, and reusing those
# directories across behaviours (or across MFront versions) is a documented
# source of stale-code bugs.
set -eu
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$HERE/../../lib/env.sh"
MFRONT="${MANTA_MFRONT:?set by lib/env.sh}"
[ -x "$MFRONT" ] || { echo "mfront not found" >&2; exit 1; }

SRC="$HERE/src"
OUT="$HERE/lib"
WORK="$HERE/.build"
mkdir -p "$OUT"
rm -rf "$WORK"
failed=0

for f in "$SRC"/*.mfront; do
    name=$(basename "$f" .mfront)
    d="$WORK/$name"
    mkdir -p "$d"
    cp "$f" "$d/"
    sed -i 's/^@Interface *OpenRadioss;/@Interface generic;/' "$d/$name.mfront"
    ( cd "$d" && "$MFRONT" --obuild --interface=generic "$name.mfront" > build.log 2>&1 ) \
        || { echo "FAILED: $name"; tail -5 "$d/build.log"; failed=1; continue; }
    # MFront names the library after the behaviour's @Library (or libBehaviour)
    so=$(ls "$d"/src/*.so 2>/dev/null | head -1)
    if [ -z "$so" ]; then echo "FAILED: $name (no library)"; failed=1; continue; fi
    cp "$so" "$OUT/lib$name-generic.so"
    echo "built lib$name-generic.so"
done
if [ "$failed" -ne 0 ]; then
    echo "one or more behaviours failed to build" >&2
    exit 1
fi
