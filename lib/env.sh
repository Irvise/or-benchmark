#!/bin/bash
# Shared environment for the Manta/OpenCourant benchmark suite.
#
#   . <repo>/lib/env.sh
#
# Exports: BENCH_ROOT, MANTA_ROOT (the Manta workspace with env.sh/install/),
# OR_TEST_ROOT (upstream decks), OPENCOURANT_ROOT (solver), MFRONT_BIN,
# ANIM_TO_VTK, BENCH_PYTHON, OMP_NUM_THREADS.
BENCH_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export BENCH_ROOT
export MANTA_ROOT="${MANTA_ROOT:-$(cd "$BENCH_ROOT/.." && pwd)}"
export OR_TEST_ROOT="${OR_TEST_ROOT:-$(cd "$MANTA_ROOT/../or_test" && pwd)}"
export OPENCOURANT_ROOT="${OPENCOURANT_ROOT:-$(cd "$MANTA_ROOT/../OpenCourant" && pwd)}"
export ANIM_TO_VTK="${ANIM_TO_VTK:-$OPENCOURANT_ROOT/Tools/exec/anim_to_vtk_linux64_gf}"

# Manta toolchain + installed runtime (guards unbound vars, sets BENCH_PYTHON)
# shellcheck source=/dev/null
. "$MANTA_ROOT/activate.sh"

# or_test environment: TFEL (mfront/mtest), user-library SDK, OpenCourant solver
# shellcheck source=/dev/null
. "$OR_TEST_ROOT/tests/lib/env.sh"

# Two MFront installations are in play: OpenCourant/or_test ships its own TFEL
# (with the OpenRadioss interface) while Manta's behaviours must be compiled
# with the TFEL that matches Manta's MGIS. Keep both explicit:
#   * MFRONT_BIN  - left at the value chosen by or_test's env (OpenCourant's
#                   TFEL); it is what run_test.sh uses to build the
#                   OpenRadioss user library. Do not override it here.
#   * MANTA_MFRONT - Manta's own TFEL, used by materials/build.sh.
export MFRONT_BIN="${MFRONT_BIN:-$(ls -d "$MANTA_ROOT"/spack/opt/spack/linux-*/tfel-*/bin/mfront 2>/dev/null | head -1)}"
export MANTA_MFRONT="${MANTA_MFRONT:-$(ls -d "$MANTA_ROOT"/spack/opt/spack/linux-*/tfel-*/bin/mfront 2>/dev/null | head -1)}"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-6}"
