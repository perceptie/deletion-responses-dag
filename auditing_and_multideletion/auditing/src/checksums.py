"""Write or verify SHA-256 for the delivered sources, raw measurements and reports."""
import hashlib
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
index=ROOT/"checksums.json"
paths=[ROOT/x for x in ("run_all.sh","AUDITING_SUMMARY.md","hardware_manifest.json")]
for folder in ["src","results"]:
    paths.extend(p for p in (ROOT/folder).rglob("*") if p.is_file() and p.name!=".DS_Store" and "__pycache__" not in p.parts)
digest={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}
if sys.argv[1:]==["--verify"]:
    expected=json.loads(index.read_text())
    failed=[p for p in sorted(digest.keys()|expected.keys()) if digest.get(p)!=expected.get(p)]
    if failed:
        print(json.dumps(failed[:30]))
        raise SystemExit(1)
    print(f"{len(digest)} delivered files match SHA-256")
elif not sys.argv[1:]:
    index.write_text(json.dumps(digest,indent=2,sort_keys=True)+"\n")
    print(f"{len(digest)} artifact checksums recorded")
else:
    raise SystemExit("Usage: python3 src/checksums.py [--verify]")
