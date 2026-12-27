"""Replay the article's untimed checks against the source snapshot."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

here=Path(__file__).resolve().parent
parser=ArgumentParser(description=__doc__)
parser.add_argument("root",type=Path,help="Extracted source snapshot bd165eced0d2")
args=parser.parse_args()
if not __debug__ or sys.version_info<(3,9):
    parser.error("Use Python 3.9 or later with assertions enabled.")
root=args.root.resolve(strict=True)
# Check the scientific inputs, including the four imported generator files.
manifest=here/"inputs.sha256"
if sha256(manifest.read_bytes()).hexdigest()!="c920f2f31405959c8e64221704eb6f0731e02a0bbf678d78eb13886206d59da8":
    sys.exit("Unexpected input manifest.")
paths=set()
for row in manifest.read_text(encoding="ascii").splitlines():
    expected,r=row.split("  ",1)
    file=(root/r).resolve()
    if file in paths or not file.is_relative_to(root) or not file.is_file():
        sys.exit("Missing or invalid input: "+r)
    if sha256(file.read_bytes()).hexdigest()!=expected:
        sys.exit("Input differs from bd165eced0d2: "+r)
    paths.add(file)
print("Reference inputs verified:",len(paths),flush=True)

def run(name,*extra):
    print("\n"+name,flush=True)
    subprocess.run([sys.executable,"-E","-s","-B",str(here/name),str(root),*extra],
                   cwd=here,check=True)

for name in ("check_rankings.py","check_margins.py","check_paired_results.py",
             "check_corridors.py","check_bundle_support.py","check_generator_baselines.py",
             "check_grid_cover.py"):
    run(name)
with TemporaryDirectory() as work:
    for script,table in (("check_corridor_optima.py","corridor_optima.tsv"),
                         ("check_extensions.py","extension_choices.tsv")):
        rebuilt=Path(work)/table
        run(script,"--table",str(rebuilt))
        if rebuilt.read_bytes()!=(here/table).read_bytes():
            sys.exit("Results differ in "+table)
print("\nAll nine checks completed. Both corridor tables reproduced byte for byte.")
