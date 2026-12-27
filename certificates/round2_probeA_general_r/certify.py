"""Replay physical lower witnesses, finite searches, cone predicates and the state-growth family."""
import json
import math
import random
import subprocess
from collections import Counter
from functools import reduce
from pathlib import Path
from graphs import encode_tree, parallel, serial, oracle
from literal_checks import unit_dp
from geometry import brute_hull

ROOT=Path(__file__).parent
def product_sizes(r,b):
    return [1+b//r+(j<b%r) for j in range(r)]
def chain(stages):
    return reduce(serial,stages) if stages else 0
def fan(k):
    return reduce(parallel,[serial(1,0) for _ in range(k)])
def funnel(sizes):
    return chain([fan(k) for k in sizes])
def spine(b):
    return chain([parallel(0,serial(1,0)) for _ in range(b)])
def literal_empty(tree):
    _,n,es=encode_tree(tree)
    adj=[[] for _ in range(n)]
    for i,(u,v,o) in enumerate(es):adj[u].append((v,i if o else None))
    seen=set();counts=[0]*4
    def walk(u,word):
        if u==n-1:
            assert word not in seen
            seen.add(word)
            if len(word)<4:counts[len(word)]+=1
            return
        for v,label in adj[u]:
            walk(v,word+(label,) if label is not None else word)
    walk(0,())
    return dict(V=n,E=len(es),b=len(es)-n+1,empty=counts,edges=es,full_words=len(seen))


def capacities():
    rows=[]
    for b in range(1,11):
        z=literal_empty(funnel(product_sizes(3,b)))
        fs=literal_empty(spine(b))
        fp=literal_empty(parallel(0,funnel(product_sizes(3,b-1))))
        assert z['empty']==[0,0,0,math.prod(product_sizes(3,b))]
        assert fs['empty']==[math.comb(b,j) for j in range(4)]
        assert all(g['b']==b for g in (z,fs,fp))
        computed=json.loads(Path(f'full_{b}.json').read_text())['max']
        assert computed==max(fs['empty'][3],fp['empty'][3])
        mixed=[]
        for s in range(1,b):
            for q in [1,2,3]:
                cost=b-s-1
                p=math.prod(product_sizes(q,cost))
                m=literal_empty(serial(spine(s),parallel(0,funnel(product_sizes(q,cost)))))
                pred=math.comb(s,3)+math.comb(s,3-q)*p
                assert m['b']==b and m['empty'][3]==pred<=computed
                mixed.append([s,q,cost,p,pred])
        rows.append(dict(b=b,zero=z,spine=fs,parallel=fp,full_exact=computed,mixed=mixed))
    return rows


def state_growth():
    rows=[]
    for m in [2,4,8]:
        def switch(active):
            return parallel(serial(1,serial(0,0)),serial(1,active))
        first=[switch(parallel(0,serial(1,0))) for _ in range(m)]
        levels=2*(m.bit_length()-1)
        second=[switch(parallel(0,funnel([1<<(i//2),1<<((i+1)//2)]))) for i in range(levels)]
        _,n,e=encode_tree(chain(first+second))
        table,peak=unit_dp(n,e)
        expected={(1,q,math.comb(q,2)+k) for q in range(m+1) for k in range(m*m)}
        assert expected<=set(table)
        rows.append(dict(m=m,V=n,E=len(e),necessary_full_keys=len(expected),sink_keys=len(table),peak=peak))
    return rows


def geometry_test():
    rng=random.Random(170434)
    cases=[]
    for i in range(360):
        pts=[]
        for _ in range(rng.randrange(4,20)):
            x,y=rng.randrange(14),rng.randrange(14)
            z=(32-x-y if i%3==0 else (y if i%3==1 else rng.randrange(16)))
            pts.append((x,y,z))
        if i%7==0:pts=[tuple(v*(1<<180) for v in p) for p in pts]
        cases.append(pts)
    text=''.join(str(len(pts))+'\n'+''.join('%d %d %d\n'%p for p in pts) for pts in cases)
    raw=subprocess.check_output([str(ROOT.resolve()/'env'),'hull'],input=text,text=True).splitlines()
    assert len(raw)==len(cases)
    for line,pts in zip(raw,cases):
        nums=list(map(int,line.split()))
        got=set(zip(nums[1::3],nums[2::3],nums[3::3]))
        ref={p for p in set(pts) if not any(p!=q and all(a<=b for a,b in zip(p,q)) for q in pts)}
        assert len(got)==nums[0] and got==set(brute_hull(ref)), (pts,got,brute_hull(ref))
    return len(raw)


def original_witnesses():
    rows=json.loads(Path('dag_search.json').read_text())
    tot=Counter()
    for row in rows:
        for k,graph in enumerate(row['zero_full']):
            if graph['score']<=0:continue
            es=graph['edges']
            words=oracle(graph['V'],es,3)
            word=next(w for w in words if sum(1<<i for i in w)==graph['word_mask'])
            a=words[word]
            assert max(x[0] for x in words.values())==1
            assert (a[0]==1 if k else not any(a[:3])) and a[3]==graph['score']
            tot['replayed_positive_witnesses']+=1
        if row['stratum'].startswith('exhaustive_V') and row['stratum']!='exhaustive_V6':
            tot['small_legal']+=row['legal'];tot['small_unit']+=row['unit']
    assert (tot['small_legal'],tot['small_unit'])==(19910,11293)
    return tot


def epsilon_check():
    # Test rational, decimal and arbitrary-precision bin counts through the CLI.
    _,n,es=encode_tree(serial(spine(3),parallel(0,funnel([2,2]))))
    graph=f'{n} {len(es)}\n'+''.join(f'{u} {v} {o}\n' for u,v,o in es)
    def run(args):
        p=subprocess.run([str(ROOT.resolve()/'env')]+args,input=graph,text=True,capture_output=True)
        return p.returncode,sorted(p.stdout.splitlines()[1:])
    exact=run(['exact'])
    assert exact[0]==0 and run(['approx','.1'])==run(['approx','1/10'])==run(['approx'])
    assert run(['approx','1/'+str(10**55)])==exact
    assert run(['approx','0'])[0]==2 and run(['approx','4/3'])[0]==2
    return True


if __name__=='__main__':
    Path('physical.json').write_text(json.dumps(capacities(),indent=2)+'\n')
    Path('checks.json').write_text(json.dumps(dict(states=state_growth(),geometry_cases=geometry_test(),epsilon_cli=epsilon_check(),dag=original_witnesses()),indent=2)+'\n')
