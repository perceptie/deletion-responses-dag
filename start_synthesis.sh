#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/synthesis_and_treewidth/synthesis"
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
mkdir -p results
taskset -c 0-47 python3 -u synthesis_portable.py suite . --jobs 48
taskset -c 0 python3 src/frontiers.py
taskset -c 0 python3 src/report.py
taskset -c 0 python3 src/examples_and_timing.py
touch results/complete

