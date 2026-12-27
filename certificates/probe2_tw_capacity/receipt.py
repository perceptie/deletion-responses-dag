"""Record source and results checksums after a complete, single-run replay."""
import hashlib
import json
import os
import platform
import subprocess
from pathlib import Path


def main():
    files=sorted(p for p in Path(".").iterdir() if p.is_file() and p.name not in
                 {"verification.json","graph_checks"} and p.suffix in {".py",".cpp",".sh",".md",".json",".gz"})
    digest=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
    manifest={p.name:digest(p) for p in files}
    for name in ("codec","blocks","capacity","rank_witness","extremal","packing","crosscheck","audit","supplement"):
        assert name+".json" in manifest
    cert=json.loads(Path("extremal.json").read_text())
    assert len(cert["rows"])==26 and len(cert["all_budget"])==58
    assert all(os.environ[x]=="1" for x in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"))
    boost=next(s for s in Path("/usr/include/boost/version.hpp").read_text().splitlines()
               if s.startswith("#define BOOST_LIB_VERSION "))
    receipt=dict(host=platform.node(),kernel=platform.release(),python=platform.python_version(),
                 gpp=subprocess.check_output(["g++","-dumpfullversion"],text=True).strip(),
                 boost=boost.split()[-1].strip('"'),compute_execution="sequential, one computational thread",
                 SHA256=manifest,proven_constants=dict(gamma_D="log2(5)/10",gamma_S="log2(5)/11",
                 alpha_D="log2(5)/5",alpha_S_limsup_ub="2*log2(5)/11",
                 alpha_S_liminf_lb="root of 2^(-5x)+2*2^(-6x)+2^(-9x)=1",
                 alpha_S_exact=None,lambda_S_graph="-log2(rho), implicit OGFs in report"))
    Path("verification.json").write_text(json.dumps(receipt,indent=2)+"\n")


if __name__=="__main__":
    main()
