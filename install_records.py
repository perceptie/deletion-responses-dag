"""Verify and install the two compressed records for full offline replay."""
from hashlib import sha256
from pathlib import Path
import argparse
import shutil

ROOT = Path(__file__).resolve().parent
EXPECTED = {
    "auditing_and_multideletion/auditing/results/paired_hulls.jsonl.gz":
        "e3560857f339044f938296bdb80179ac65864b45d20426f76a7aa8147b636ef8",
    "certificates/round2_probeB_ttsp_hierarchy/empty_costs.bin.gz":
        "b0cd65ffbc2b9a414d71384cc6711ea0a0b30d8979ccff82f5426b3d7ac9004a",
}


def digest(path):
    h = sha256()
    with path.open("rb") as fp:
        for block in iter(lambda: fp.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    folder = parser.parse_args().directory
    todo = []
    for rel, expected in EXPECTED.items():
        target = ROOT / rel
        source = folder / target.name
        if digest(source) != expected:
            raise SystemExit(f"Digest mismatch for {source}")
        if target.exists():
            if digest(target) != expected:
                raise SystemExit(f"Refusing to replace {target}")
        else:
            todo.append((source, target, expected))
    for source, target, expected in todo:
        target.parent.mkdir(parents=True, exist_ok=True)
        with source.open("rb") as fp, target.open("xb") as out:
            shutil.copyfileobj(fp, out, 1024 * 1024)
        if digest(target) != expected:
            raise SystemExit(f"Copy verification failed for {target}")
    print("Both compressed records verified.")


if __name__ == "__main__":
    main()
