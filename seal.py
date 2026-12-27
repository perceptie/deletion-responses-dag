"""Seal and verify complete directory inventories using relative SHA-256 manifests."""
import argparse
import hashlib
from pathlib import Path

ROOT=Path(__file__).resolve().parent
SUITES=("synthesis_and_treewidth","auditing_and_multideletion","certificates","corridor_case_study")

def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1<<20),b""):h.update(block)
    return h.hexdigest()

def inventory(base):
    return {p.relative_to(base).as_posix():digest(p) for p in sorted(base.rglob("*")) if p.is_file() and p!=base/"SHA256SUMS"}

def serialize(rows):
    return "".join(f"{h}  {name}\n" for name,h in sorted(rows.items()))
def action(mode):
    for base in [*(ROOT/s for s in SUITES),ROOT]:
        current=inventory(base)
        path=base/"SHA256SUMS"
        if mode=="write":path.write_text(serialize(current))
        else:
            expected={name:h for h,name in (s.split("  ",1) for s in path.read_text().splitlines())}
            missing=set(expected)-set(current);extra=set(current)-set(expected)
            changed={k for k in expected.keys()&current.keys() if expected[k]!=current[k]}
            if missing or extra or changed:
                raise ValueError(f"{base.name}: missing={sorted(missing)[:8]}, extra={sorted(extra)[:8]}, changed={sorted(changed)[:8]}")
            print(f"{base.name}: {len(current)} verified, 0 missing, 0 extra, 0 mismatches")
    print("root_manifest_sha256",digest(ROOT/"SHA256SUMS"))
if __name__=="__main__":
    cli=argparse.ArgumentParser();cli.add_argument("action",choices=("write","verify"))
    action(cli.parse_args().action)

