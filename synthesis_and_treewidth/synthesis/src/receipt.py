"""Seal the computational sources and results on the server; compare local bytes."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
RECEIPT=ROOT/"results"/"delivery_sha256.json"


def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            h.update(block)
    return h.hexdigest()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--verify",action="store_true")
    args=parser.parse_args()
    files=[ROOT/"run_all.sh",ROOT/"hardware_manifest.json",ROOT/"SYNTHESIS_SUMMARY.md"]
    files.extend(p for p in (ROOT/"src").iterdir() if p.is_file())
    files.extend(p for p in (ROOT/"results").iterdir() if p.is_file() and p!=RECEIPT)
    hashes={str(p.relative_to(ROOT)):digest(p) for p in sorted(files)}
    hw=json.loads((ROOT/"hardware_manifest.json").read_text())
    assert all(hashes[path]==h for path,h in hw["source_sha256"].items())
    meta=json.loads((ROOT/"results"/"citation_metadata.json").read_text())
    assert len(meta["existing"])==19 and all("metadata" in m for m in meta["registrations"].values())
    if args.verify:
        assert hashes==json.loads(RECEIPT.read_text())
        print(len(hashes),"local files match server SHA-256")
    else:
        RECEIPT.write_text(json.dumps(hashes,indent=2)+"\n")
        print(len(hashes),"server files sealed")


if __name__=="__main__":
    main()
