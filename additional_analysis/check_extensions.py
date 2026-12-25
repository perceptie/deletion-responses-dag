"""One-loss placement before an uncertain serial extension (untimed).
Run python3 -B check_extensions.py ROOT [--table FILE] on an extracted snapshot.
The table gives two strong controls and checks the two suffix classes.
"""
from argparse import ArgumentParser
from fractions import Fraction as F
from math import lcm
from collections import Counter
from itertools import product,combinations
from statistics import median
from pathlib import Path
import csv,sys
if not __debug__:
    raise SystemExit("Run with assertions enabled")
# The companion scripts also expect ROOT as the first argument.
from check_corridors import models,statistics,bundles,digest
from check_corridor_optima import local,convolution,mask_for

def H(p):
    a,b,c=p
    return max(a+b,c)

def ratio(left,right,one):
    # Parameter t=x-1. For a single monitored edge t is the number of
    # paths using the edge divided by the number of silent paths.
    def pieces(p):
        a,b,c=p
        return [(a,a+b),(0,c)]+([(H(p),0)] if one else [])
    num,den=pieces(left),pieces(right)
    # Only active changes of the denominator are needed; inspecting all
    # its pairwise nonnegative intersections also covers the active ones.
    points={F(0)}
    for (a,b),(c,d) in combinations(den,2):
        if a!=c and F(d-b,a-c)>=0:
            points.add(F(d-b,a-c))
    values=[F(max(a for a,b in num),max(a for a,b in den))]
    for t in points:
        values.append(max(a*t+b for a,b in num)/max(a*t+b for a,b in den))
    return max(values)

def upper_controls(groups,m,e):
    reserved=[arm for g in groups for arm in g[1:]]
    assert len(reserved)<=m and all(len(a)>=2 for a in reserved)
    sequence=[arm[index] for index in (0,1) for arm in reserved]
    two=set(sequence[:m])
    two.update(sorted(set(range(e))-two)[:m-len(two)])
    fixed=set(sequence)
    if len(fixed)>m:
        for count in (3,2):
            for g in groups:
                if len(g)!=count or len(fixed)==m:
                    continue
                if count==3:
                    fixed.add(g[0][0])
                for arm in g[1:]:
                    fixed.remove(arm[1])
    else:
        fixed.update(sorted(set(range(e))-fixed)[:m-len(fixed)])
    assert len(two)==len(fixed)==m
    return two,fixed

def covers(p,a,b,c):
    # Compare p to max(a*x+b,c) at the endpoint of its constant part
    # (or x=1 if there is none) and at infinity. The function of p is
    # nondecreasing before that point and its slope never exceeds p[0].
    h=max(a+b,c)
    return p[0]<=a and p[2]<=h and p[0]*(h-b)+a*p[1]<=h*a

def catalogue(groups,m,feasible=()):
    # A feasible completed placement that is already no worse for all
    # weights can cover an entire subtree of more expensive continuations.
    scale=lcm(*range(1,1+max(map(len,groups))))
    layer={(0,0,0):1}
    for g in groups:
        nxt={}
        for (w,v,z),price in local(tuple(map(len,g))):
            for (cost,d,c),a in layer.items():
                if cost+price>m:
                    continue
                aa,dd,cc=a*w,d+v*(scale//w),max(c,z)
                b,r=divmod(aa*dd,scale)
                assert r==0
                if any(covers(p,aa,b,aa*cc) for p in feasible):
                    continue
                key=cost+price,dd,cc
                if key not in nxt or nxt[key]>aa:
                    nxt[key]=aa
        layer=nxt
        if not layer:break
    end={}
    for (_,d,c),a in layer.items():
        key=d,c
        end[key]=min(a,end.get(key,a))
    return set(feasible)|{(a,a*d//scale,a*c) for (d,c),a in end.items()}

def factors(pool,one):
    return {p:max(ratio(p,q,one) for q in pool) for p in pool}

def regress():
    # Every exact-cost subset, including budgets above the clipping level,
    # is compared to both versions of the catalogue on these toy graphs.
    tested=0
    for sizes in (((1,2),),((1,2,2),),((1,2),(1,2)),((1,2,2),(1,2)),((1,2,3),(1,2),(1,)),
                  ((2,3,3),(1,2)),((1,2,2,2),(2,2))):
        e=0
        groups=[]
        for row in sizes:
            g=[]
            for s in row:
                g.append(tuple(range(e,e+s)))
                e+=s
            groups.append(g)
        for m in range(e+1):
            full={statistics(groups,set(mark)) for mark in combinations(range(e),m)}
            example=min(full,key=lambda p:(H(p),p))
            small=catalogue(groups,m)
            pruned=catalogue(groups,m,[example])
            for core in [small,pruned]:
                assert all(any(ratio(q,p,False)<=1 for q in core) for p in full)
                assert all(any(ratio(q,p,False)<=1 for q in full) for p in core)
            for one in [False,True]:
                result=min(factors(full,one).values())
                assert all(min(factors(core,one).values())==result for core in [small,pruned])
            if sizes in (((1,2,2),),((1,2),(1,2))) and m==2:
                # A terminal-only cutoff keeps just 2x. This loses the
                # minimax response x+2 when extensions are unrestricted.
                double,split=(2,0,0),(1,2,0)
                assert full==({double,split} if e==5 else {double,split,(2,0,4)})
                for one,expected in [(True,F(10,9)),(False,F(2))]:
                    scores=factors(full,one)
                    assert scores[double]==expected and scores[split]==F(3,2)
                # Same suffix values A=4, H=7, opposite optimal layouts.
                def score(p,a,b):
                    return max(p[0]*(a+b)+p[1]*a,p[2]*a,H(p)*b)
                for a,b,x,y in [(4,3,14,15),(3,4,14,13),(2,3,10,9)]:
                    assert (score(double,a,b),score(split,a,b))==(x,y)
                    assert min(score(p,a,b) for p in full)==min(x,y)
            tested+=1
    print('All budgets compared to exact-size subsets on seven small corridors',tested)

def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('export',type=Path)
    parser.add_argument('--table',type=Path)
    args=parser.parse_args()
    with (args.export/'analysis'/'corridors.csv').open() as f:
        raw={(int(r['V']),F(r['eta']),int(r['rep'])):r for r in csv.DictReader(f)}
    with (args.export/'corridor_case_study'/'instances.csv').open() as f:
        graphs={r['id']:r for r in csv.DictReader(f) if r['family']=='G2'}
    out=[]
    ratios=[]
    slacks=[]
    for case in models.cases():
        family,_,eta,rep,_,policy=case
        if family!='G2' or policy!='path-priority':continue
        n,graph,*_=models.generate(case)
        edges=tuple((s,t) for s,t,_ in graph)
        original={i for i,(_,_,v) in enumerate(graph) if v}
        assert digest(n,edges,original)==graphs[models.case_key(case)]['graph_sha256']
        groups=bundles(n,edges)
        row=raw[n,F(eta,100),rep]
        e,m=len(edges),len(original)
        assert m==int(row['sensors'])
        gap=2*(e-n+1)-m
        t=sum(len(group)==3 for group in groups)
        slacks.append(m-(e-n+1)-t)
        assert slacks[-1]>=0
        two,first=upper_controls(groups,m,e)
        current=mask_for(groups,m,e)
        naive,trip,now=[statistics(groups,marks) for marks in (two,first,current)]
        assert H(naive)==1+max(gap,0)
        for p,marks in ((naive,two),(trip,first),(now,current)):
            assert H(p)==convolution(groups,marks)
            assert H(p)<min(int(row['priority']),int(row['uniform']))
        pool=catalogue(groups,m,{trip,now})
        assert min(map(H,pool))==H(now)
        all_suffixes=factors(pool,False)
        one_edge=factors(pool,True)
        if gap>0:
            ratios.append(F(H(naive),H(now)))
        if gap==2:
            assert t>=2 and any(len(group)==2 for group in groups)
            assert now==(2,0,0) and trip==(1,0,3)
            assert naive==(1,2,0)
            assert max(ratio(naive,q,True) for q in pool)==F(3,2)
            assert max(ratio(naive,q,False) for q in pool)==F(5,3)
            assert all(H(p)>2 or p[0]==2 for p in pool)
            assert min(all_suffixes.values())==all_suffixes[trip]==F(3,2)
            assert min(one_edge.values())==one_edge[now]==F(4,3)
            assert all_suffixes[now]==2 and one_edge[trip]==F(3,2)
        else:
            assert now==trip and all_suffixes[now]==one_edge[now]==1
            if gap<=0:assert H(now)==1
            elif gap<=t:assert gap>=3 and now==(1,0,3)
            else:assert gap==23 and t==19 and now==(1,4,3)
        out.append(dict(V=n,eta=row['eta'],rep=rep,sensors=m,deficit=gap,triples=t,
                        H_two_pass=H(naive),H_triples_first=H(trip),H_min=H(now),
                        now_all=all_suffixes[now],triples_first_all=all_suffixes[trip],
                        now_one=one_edge[now],triples_first_one=one_edge[trip],
                        two_pass_sha256=digest(n,edges,two),triples_first_sha256=digest(n,edges,first)))
    assert len(out)==len(raw)==len({(r['V'],r['eta'],r['rep']) for r in out})
    print('Paired corridor instances with a strict gain over both original rules',len(out))
    print('Minimum of m-c-t',min(slacks))
    print('Two-pass matches, triples-first matches',*[sum(r[k]==r['H_min'] for r in out)
                                                   for k in ('H_two_pass','H_triples_first')])
    print('Below threshold, two-pass divided by optimum: count, min, median, max',
          len(ratios),min(ratios),median(ratios),max(ratios))
    print('All suffixes and at most one monitored edge: current optimum then triples first.')
    for item in sorted(Counter(tuple(r[n] for n in ('now_all','triples_first_all','now_one','triples_first_one'))
                               for r in out).items()):
        print(tuple(map(str,item[0])),item[1])
    if args.table:
        with args.table.open('x',encoding='utf-8',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(out[0]),delimiter='\t',lineterminator='\n')
            writer.writeheader()
            writer.writerows(out)

if __name__=='__main__':
    regress()
    main()
