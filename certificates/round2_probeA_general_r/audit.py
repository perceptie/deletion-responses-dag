"""Independent continuum error reconstruction: all plane-pair rays of each approximate normal cone."""
import gzip
import hashlib
import itertools
import json
import math
import os
import platform
import re
import socket
import subprocess
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

if hasattr(sys,"set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)
def dot(p,q):
    return sum(x*y for x,y in zip(p,q))
def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def independent_error(exact,approx):
    if exact==approx:return Fraction(0)
    best=Fraction(0)
    for p in approx:
        planes=[(1,0,0),(0,1,0),(0,0,1)]+[tuple(x-y for x,y in zip(p,q)) for q in approx if p!=q]
        for a,b in itertools.combinations(planes,2):
            ray=cross(a,b)
            if max(ray)<=0:ray=tuple(-x for x in ray)
            if max(ray)==0 or min(dot(ray,h) for h in planes)<0:continue
            e=max(dot(ray,q) for q in exact)
            if e:best=max(best,Fraction(e-dot(ray,p),e))
    return best
def main():
    curves={}
    with gzip.open('hulls.jsonl.gz','rt') as f:
        for line in f:
            h=json.loads(line)
            curves[h['family'],h['seed'],h['mode']]=h['points']
    rows=[json.loads(s) for s in Path('bench.jsonl').read_text().splitlines()]
    assert len(rows)==44 and len({(r['family'],r['seed']) for r in rows})==44
    pairs=0;timeouts=[];maxerr=Fraction()
    for r in rows:
        if r['continuum_loss'] is None:
            assert r['exact']['status']=='timeout' and r['approx']['status']=='ok'
            timeouts.append([r['family'],r['parameter']]);continue
        e=curves[r['family'],r['seed'],'exact'];a=curves[r['family'],r['seed'],'approx']
        err=independent_error(e,a);pairs+=1;maxerr=max(err,maxerr)
        assert err==Fraction(r['continuum_loss']) and err<=Fraction(1,11)
        ray=r['attaining_ray'];den=max(dot(ray,q) for q in e)
        assert den and Fraction(den-max(dot(ray,q) for q in a),den)==err
    c=json.loads(Path('contexts.json').read_text());u=json.loads(Path('unit.json').read_text())
    assert len(c['cases'])==5 and not any(row['failures'] for row in c['cases'])
    assert all(row['runs']==500 for row in c['cases'])
    assert len({(a['n'],tuple(map(tuple,a['edges'])),a['slot']) for a in c['ambients']})==500
    assert sum(len(row['signatures'][0][0])>=2 for row in c['cases'])>=2
    assert len(u['rows'])==500 and not u['failures']
    assert all(r.get('literal_match',True) for r in rows)
    assert len(json.loads(Path('physical.json').read_text()))==10
    assert len(json.loads(Path('circuit_check.json').read_text())['from_zero'])==9
    assert json.loads(Path('checks.json').read_text())['epsilon_cli']
    cpu=Path('/proc/cpuinfo').read_text()
    boost=Path('/usr/include/boost/version.hpp').read_text()
    data=dict(host=socket.gethostname(),cpu_model=re.search(r'^model name\s*: (.+)$',cpu,re.M)[1],
              boost=re.search(r'#define BOOST_LIB_VERSION "([^"]+)"',boost)[1],
              python=platform.python_version(),source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
               sorted([*Path('.').glob('*.cpp'),*Path('.').glob('*.py'),Path('run.sh')])},
              seed_reference='bench.py, literal_checks.py, dag_search.cpp and certify.py',
              exact_error_checks=pairs,worst_loss=str(maxerr),worst_loss_float=float(maxerr),exact_timeouts=timeouts,
              envelopes_saved=len(curves),contexts_equal=sum(x['runs'] for x in c['cases']),unit_matches=len(u['rows']),
              literal_benchmark_matches=sum(bool(x.get('literal_match')) for x in rows))
    Path('audit.json').write_text(json.dumps(data,indent=2)+'\n')


if __name__=='__main__':main()
