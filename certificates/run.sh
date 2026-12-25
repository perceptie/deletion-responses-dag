#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export TMPDIR="$PWD"
build(){ g++ -std=c++17 -O3 -Wall -Wextra -Werror "$1.cpp" -o "$1"; }
case "$1" in
  context)
    cd probe1_r2_context
    python3 -u r2.py
    python3 context_r3.py
    python3 wheatstone.py
    ;;
  codec)
    cd probe2_tw_capacity
    python3 codec.py
    python3 extremal.py
    python3 capacity.py
    ;;
  circuits)
    cd round2_probeA_general_r
    build full_circuit
    lower=(0 1 2 4 8 12 20 35 56 84 120)
    for b in {1..10}; do ./full_circuit "$b" "${lower[b]}" > "full_${b}.json"; done
    python3 circuit_check.py
    python3 -c 'from certify import *; Path("physical.json").write_text(json.dumps(capacities())+"\n"); Path("switch.json").write_text(json.dumps(state_growth())+"\n")'
    python3 literal_checks.py
    ;;
  finite)
    cd round2_probeB_ttsp_hierarchy
    build exact
    ./exact hull 39 > hull.tsv
    ./exact empty 62 > empty.tsv
    ;;
  dense)
    cd round2_probeB_ttsp_hierarchy
    build empty_dense
    build audit_dense
    ./empty_dense 75 > dense.tsv
    ;;
  dictionary)
    cd round2_probeB_ttsp_hierarchy
    build long_digits
    python3 digit_search.py
    ;;
  topology)
    cd round2_probeB_ttsp_hierarchy
    build graph_checks
    python3 topology.py
    python3 families.py
    python3 distributed.py
    ;;
  grammar)
    cd round2_probeB_ttsp_hierarchy
    # Both dictionary (digit_search.json) and topology (graph_checks) have finished.
    python3 bounded_verify.py
    ./audit_dense empty_minimum.tsv < empty_costs.bin > dense_audit.tsv
    gzip -n1f empty_costs.bin
    python3 grammar.py
    python3 certify.py
    python3 -c 'import json; from packing import tt_digits; from pathlib import Path; Path("probe2_digit_reference.json").write_text(json.dumps(dict(rows=tt_digits())))'
    python3 audit_final.py
    gzip -n1f empty_minimum.tsv
    ;;
  *)
    echo "Unknown certificate task: $1" >&2
    exit 2
    ;;
esac
touch "../$1.complete"
