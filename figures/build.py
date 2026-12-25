"""Build the figures in manuscript order, using the frozen Python, TeX and data sources."""
from render import SRC, run, publish, tex, verify_frozen
from concurrent.futures import ThreadPoolExecutor
import sys, tempfile, argparse, shutil, os, json
from pathlib import Path
journal='AMC'
spec={'1': ('01', 'fig01_switch.pdf'), '2': ('02', 'fig02_bypass.pdf'), '3': ('03', 'fig03_compilation.pdf'), '4': ('04', 'fig04_budget.pdf'), '5': ('06', 'fig05_rates.pdf'), '6': ('07', 'fig06_corridor.pdf'), '7': ('08', 'fig07_layouts.pdf'), '8': ('09', 'fig08_intervals.pdf'), 'SF1': ('S1', 'sf01_gap.pdf'), 'SF2': ('S2', 'sf02_sharing.pdf'), 'SF3': ('S3', 'sf03_radix.pdf'), 'SF4': ('05', 'sf04_cores.pdf'), 'SF5': ('S4', 'sf05_switches.pdf'), 'SF6': ('S5', 'sf06_coverage.pdf'), 'SF7': ('S6', 'sf07_timings.pdf')}
preamble='\\documentclass[final,3p,times,number]{elsarticle}\\usepackage[T1]{fontenc}\\usepackage{amsmath,amsthm}\\usepackage{newtxtext,newtxmath}'
def vector(n,target,trace):
    no=spec[n][0]
    src=SRC/journal
    with tempfile.TemporaryDirectory(prefix='drawing-') as path:
        wd=Path(path)
        for folder in ['data','layer']:
            if (src/folder).is_dir():shutil.copytree(src/folder,wd/folder)
        for f in [SRC/'plate.tex',src/'style.tex']:shutil.copyfile(f,wd/f.name)
        start=preamble
        cls=next((SRC/'classes').glob('*.cls'))
        shutil.copyfile(cls,wd/cls.name)
        run([sys.executable,'-B',src/('fig'+no+'.py')],wd)
        start+=r'\def\SearchPlot{1}\def\PlateFile{drawing.tex}'
        (wd/'print.tex').write_text(start+r'\input{plate}'+'\n')
        build=tex(wd,'print',2)
        publish(build,target)
        if trace:
            dst=trace/target.stem;dst.mkdir()
            for f in wd.iterdir():
                if f.is_file() and f.suffix in {'.tex','.dat','.json','.log','.txt'}:shutil.copyfile(f,dst/f.name)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',required=True,type=Path,help='An empty or new directory outside the source tree')
    p.add_argument('--fig',nargs='+',choices=spec,help='Figure numbers in the current manuscript')
    p.add_argument('--trace',action='store_true',help='Save generated TeX, data and plot coordinates')
    args=p.parse_args()
    verify_frozen()
    target=args.out.resolve()
    if target.is_relative_to(SRC) or (target.exists() and any(target.iterdir())):p.error('Choose an empty output directory outside the source tree')
    target.mkdir(parents=True,exist_ok=True)
    trace=target/'trace' if args.trace else None
    if trace:trace.mkdir()
    requested=list(dict.fromkeys(args.fig or spec))
    def one(n):
        no,file=spec[n];pdf=target/file
        vector(n,pdf,trace)
    with ThreadPoolExecutor(4) as ex:list(ex.map(one,requested))
if __name__=='__main__':main()
