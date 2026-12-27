from pathlib import Path
import hashlib,json,os,platform,subprocess,sys
from datetime import datetime,timezone
root=Path(__file__).resolve().parent
def command(*args):return subprocess.check_output(args,text=True).strip()
cpu=Path('/proc/cpuinfo').read_text()
fields={k.strip():v.strip() for line in cpu.split('\n\n')[0].splitlines() if ':' in line for k,v in [line.split(':',1)]}
data=dict(recorded_utc=datetime.now(timezone.utc).isoformat(),hostname=platform.node(),kernel=platform.release(),
    python=sys.version,cxx=command('g++','--version').splitlines()[0],cpu=fields['model name'],
    logical_cpus=os.cpu_count(),affinity=sorted(os.sched_getaffinity(0)),load=os.getloadavg(),
    boost=next(x for x in Path('/usr/include/boost/version.hpp').read_text().splitlines() if x.startswith('#define BOOST_LIB_VERSION ')),
    build_flags=['-O3','-std=c++17'],threads_per_solver=1,sp_timeout_seconds_per_run=180,sp_address_space_GiB=2,
    thread_environment={k:os.getenv(k) for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')},
    source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.iterdir()) if p.suffix in ('.cpp','.py','.sh')})
(root/'environment.json').write_text(json.dumps(data,indent=2)+'\n')

