#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
BASE="$(realpath "$1")"
A3="$(realpath "$2")"
OUT="$(realpath -m "$3")"
mkdir -p "$OUT"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python "$HERE/profile_solver.py" "$BASE" "$A3" "$OUT/jacket" 'UPC Jacket' 0 80
python "$HERE/profile_solver.py" "$BASE" "$A3" "$OUT/bridge0" 'Hell Bridge' 0 80
python "$HERE/profile_solver.py" "$BASE" "$A3" "$OUT/bridge1" 'Hell Bridge' 80 160
python "$HERE/profile_solver.py" "$BASE" "$A3" "$OUT/bridge2" 'Hell Bridge' 160 240
python "$HERE/verify_profile.py" "$BASE" "$A3" "$OUT"
