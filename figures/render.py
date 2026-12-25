"""Offline typesetting and verification of frozen local inputs."""
from pathlib import Path
import hashlib, os, re, shutil, subprocess, sys, tempfile
import pymupdf as fitz
SRC=Path(__file__).resolve().parent
def run(argv,cwd,extra=None):
    env={**os.environ,'SOURCE_DATE_EPOCH':'1796083200','FORCE_SOURCE_DATE':'1','TZ':'UTC',
         'PYTHONDONTWRITEBYTECODE':'1','TEXINPUTS':'.:','PYTHONPATH':str(SRC),**(extra or {})}
    result=subprocess.run(list(map(str,argv)),cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    msg=result.stdout.decode(errors='replace')
    if result.returncode:raise RuntimeError(str(argv)+'\n'+msg[-2350:])
    return msg
def tex(folder,stem,reps=1):
    for _ in range(reps):
        run(['pdflatex','-shell-restricted','-interaction=nonstopmode','-file-line-error','-halt-on-error',stem+'.tex'],folder)
    lines=(folder/(stem+'.log')).read_text(errors='replace').splitlines()
    issues=[l for l in lines if re.search(r"(?i)\bwarning(?=:|--| \()|^! |^Overfull |^Underfull |^Missing character:",l)]
    if issues:raise RuntimeError((stem,issues[:10]))
    return folder/(stem+'.pdf')
def publish(pdf,target):
    target.parent.mkdir(exist_ok=True,parents=True)
    if pdf!=target:shutil.copyfile(pdf,target)
    if shutil.which('qpdf'):run(['qpdf','--check',target],target.parent)
    with fitz.open(target) as doc:
        assert len(doc)==1
        page=doc[0]
        for font in page.get_fonts(full=True):
            assert font[2]!='Type3' and doc.extract_font(font[0])[3],font
        assert page.get_text().strip() and page.get_drawings()
        pix=page.get_pixmap(dpi=300,alpha=False)
        pix.save(target.with_suffix('.png'))
        print(f'{target.name}: {page.rect.width:.3f} x {page.rect.height:.3f} bp, {pix.width} x {pix.height} px',flush=True)
def verify_frozen():
    if not __debug__ or os.getenv("PYTHONOPTIMIZE"):raise RuntimeError('Use Python with assertions enabled')
    for line in (SRC/'inputs.sha256').read_text().splitlines():
        h,f=line.split('  ',1)
        if hashlib.sha256((SRC/f).read_bytes()).hexdigest()!=h:raise ValueError('Frozen input changed: '+f)
