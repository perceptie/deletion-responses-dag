#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
root="$PWD"
export PYTHONDONTWRITEBYTECODE=1 LC_ALL=C OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export CXX=g++ AUDIT_THREADS=32 CORE_THREADS=32 AUDIT_LIMIT_MIB=768 AUDIT_WORKERS=32 AUDIT_VERIFY_WORKERS=32
case "$1" in
 build)
   for v in synthesis_and_treewidth/treewidth auditing_and_multideletion/envdp; do bash "$v/build.sh"; done
   cd auditing_and_multideletion/auditing
   mkdir -p build results
   export TMPDIR="$PWD/build"
   for v in solver core_solver frontier; do g++ -std=c++17 -O3 -Wall -Wextra -Werror "src/$v.cpp" -o "build/$v"; done
   ;;
 tree)
   cd synthesis_and_treewidth/treewidth
   python3 -u src/run.py C --jobs 32
   ;;
 ab)
   cd auditing_and_multideletion/envdp
   python3 -u src/run.py A B --jobs 16
   ;;
 audit)
   cd auditing_and_multideletion/auditing
   export TMPDIR="$PWD/build"
   python3 src/portable_benchmark.py manifest
   python3 src/portable_benchmark.py benchmark.py --jobs 32
   python3 src/portable_benchmark.py core_bench.py --jobs 32
   python3 src/suite1.py
   python3 src/dense_check.py
   python3 src/structural_detail.py
   python3 src/portable_benchmark.py reductions --jobs 32
   python3 src/literal_reduction.py
   taskset -c 0 build/frontier
   taskset -c 0 python3 src/verify_r2_regressions.py --report results/solver_regressions.json
   python3 src/report.py
   ;;
esac
touch "$root/$1.complete"

