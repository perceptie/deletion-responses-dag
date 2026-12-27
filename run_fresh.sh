#!/bin/bash
# Start a separate source-only replay under this artifact, preserving delivered results.
set -euo pipefail
cd "$(dirname "$0")"
base="$PWD"
test "$(g++ -dumpfullversion)" = 13.3.0
dest="$base/replays/$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$base/replays"
mkdir "$dest"
python3 -B - "$dest" <<'PY'
import json, shutil, sys
from pathlib import Path
base = Path.cwd()
dest = Path(sys.argv[1])
files = json.loads((base / "replay_inputs.json").read_text())["replay_inputs"]
for name in files:
    src = base / name
    target = dest / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, target)
PY
cd "$dest"
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
python3 -B -c 'import json,os,platform,time;from pathlib import Path;Path("preflight.json").write_text(json.dumps(dict(time_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),hostname="linux-host",load=os.getloadavg(),meminfo=Path("/proc/meminfo").read_text()),indent=2)+"\n")'
taskset -c 55 bash run_existing.sh build >build.log 2>&1
cores=(48 49 50 51 52 53 54)
parts=(context codec circuits finite dense dictionary topology)
cpids=()
for i in "${!parts[@]}"; do
  taskset -c "${cores[i]}" bash certificates/run.sh "${parts[i]}" >"certificates/${parts[i]}.log" 2>&1 &
  cpids+=("$!")
done
bash start_synthesis.sh >synthesis_and_treewidth/synthesis.log 2>&1
taskset -c 0-31 bash run_existing.sh tree >synthesis_and_treewidth/treewidth.log 2>&1 &
tree_pid=$!
taskset -c 32-47 bash run_existing.sh ab >auditing_and_multideletion/envdp.log 2>&1 &
ab_pid=$!
wait "$tree_pid"
taskset -c 0-31 bash run_existing.sh audit >auditing_and_multideletion/auditing.log 2>&1 &
audit_pid=$!
for pid in "${cpids[@]}"; do wait "$pid"; done
taskset -c 55 bash certificates/run.sh grammar >certificates/grammar.log 2>&1 &
gram_pid=$!
wait "$ab_pid"
taskset -c 32-54 python3 -B corridor_case_study/bench.py >corridor_case_study/benchmark.log 2>&1
taskset -c 32 python3 -B corridor_case_study/tables.py
wait "$gram_pid"
wait "$audit_pid"
taskset -c 32-54 python3 -B auditing_and_multideletion/auditing/replay_pairs.py --generate >paired_hulls.log
(cd synthesis_and_treewidth/treewidth/src && python3 -B -c "import summarize; summarize.suite_c()")
(cd auditing_and_multideletion/envdp/src && python3 -B -c "import summarize; summarize.suite_a(); summarize.suite_b()")
find corridor_case_study/tmp -maxdepth 1 -type f -name '*.lock' -size 0 -delete 2>/dev/null || true
python3 -B hardware.py
python3 -B verify_artifact.py --output verification.json
python3 -B seal.py write
python3 -B seal.py verify
