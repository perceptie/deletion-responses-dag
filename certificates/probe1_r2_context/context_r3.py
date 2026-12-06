"""Two-terminal context tests at r=1 and exact fourth-coordinate design checks at r=3."""
from itertools import combinations
from collections import defaultdict
from pathlib import Path
import random,json
from functools import lru_cache
from graphs import small_graphs,random_graph,context,oracle
from geometry import upper2
from r2 import gaps
ROOT=Path(__file__).resolve().parent

def sig(n,e):
    c=oracle(n,e,1);p=lambda x:(x[0],x[0]+x[1])
    return upper2(map(p,c.values())),upper2(p(v) for w,v in c.items() if w),tuple(c.get((),(0,0)))

def context_test():
    groups=defaultdict(list)
    for n,e in small_graphs():
        if n>4:break
        groups[sig(n,e)].append((n,e))
    pairs=[];used=set()
    for signature,gs in sorted(groups.items(),key=str):
        for a,b in combinations(gs,2):
            if a[0]!=b[0] and abs(len(a[1])-len(b[1]))>=2 and signature not in used:
                pairs.append((a,b));used.add(signature);break
        if len(pairs)==5:break
    quiet=(2,[(0,1,0)]);marked=(2,[(0,1,1)])
    bypass=(3,[(0,1,0),(1,2,0),(0,2,0)]);slot=2
    # Same f and empty vector, different private envelopes even with nonempty-word
    # witnesses present only in the second graph.
    a=(3,[(0,1,0),(1,2,0),(0,2,0)])
    b=(4,[(0,1,0),(1,3,0),(0,3,0),(0,2,1),(2,3,1)])
    assert sig(*a)[0]==sig(*b)[0] and sig(*a)[2]==sig(*b)[2] and sig(*a)[1]!=sig(*b)[1]
    masked=(a,b);fail=[];rows=[]
    for k,(g,h) in enumerate(pairs+[masked,(quiet,marked)]):
        equal=diff=0
        for i in range(500):
            rr=random.Random(230000+i);n=3+i%7;e=random_graph(n,rr,rr.uniform(.12,.88));slot_id=rr.randrange(len(e))
            f=sig(*context(n,e,slot_id,g))[0];t=sig(*context(n,e,slot_id,h))[0]
            if f==t:equal+=1
            else:
                diff+=1
                if k<len(pairs)+1:fail.append(dict(i=i,pair=[g,h],context=[n,e,slot_id],hulls=[f,t]))
        rows.append(dict(pair=[g,h],signatures=[sig(*g),sig(*h)],equal=equal,different=diff,
                    type='same_triple' if k<len(pairs) else ('masked' if k==len(pairs) else 'different_empty')))
    assert sig(*quiet)[0]==sig(*marked)[0]
    return dict(rows=rows,failures=fail,signatures_format='(full upper2 cumulative, nonempty upper2 cumulative, exact empty pair)',
                separator=dict(ambient=bypass,slot=slot,graphs=[quiet,marked],composed=[sig(*context(*bypass,slot,z))[0] for z in (quiet,marked)]))

def det3(a):
    return a[0][0]*(a[1][1]*a[2][2]-a[1][2]*a[2][1])-a[0][1]*(a[1][0]*a[2][2]-a[1][2]*a[2][0])+a[0][2]*(a[1][0]*a[2][1]-a[1][1]*a[2][0])

def cum(p):return tuple(sum(p[:j+1]) for j in range(len(p)))

@lru_cache(maxsize=10000)
def hull4(pts):
    q=[p for p in pts if not any(p!=t and all(a<=b for a,b in zip(p,t)) for t in pts)]
    keep=[]
    for p in q:
        planes=[tuple(int(i==j) for j in range(4)) for i in range(4)]
        planes.extend(tuple(a-b for a,b in zip(p,t)) for t in q if p!=t)
        seen=set()
        for trip in combinations(planes,3):
            v=tuple((-1)**i*det3([row[:i]+row[i+1:] for row in trip]) for i in range(4))
            if max(v)<=0:v=tuple(-x for x in v)
            if min(v)<0 or not max(v):continue
            s=[sum(a*b for a,b in zip(v,d)) for d in planes]
            if min(s)<0:continue
            seen.update(i for i,x in enumerate(s) if x>0)
            if len(seen)==len(planes):keep.append(p);break
    return tuple(sorted(keep))

def r3():
    bad=[];queries=0;holes=0;peak=0
    for i in range(250):
        r=random.Random(965000+i);n=4+i%6;e=random_graph(n,r,r.uniform(.15,.9))
        ct=oracle(n,e,3);inc,cols=gaps(n,e,3)
        def exact(h):return [tuple(a-(q[j-1] if j else 0) for j,a in enumerate(q)) for q in h]
        def prune(its):return hull4(tuple(sorted(set(cum(p) for p in its if any(p)))))
        L=[() for _ in range(n)];R=[() for _ in range(n)];L[0]=((1,1,1,1),)
        for v in range(n):
            if inc[v]:L[v]=prune(p for u,_ in inc[v] for p in exact(R[u]))
            if cols[v]:R[v]=prune(tuple(sum(p[k]*g[j-k] for k in range(j+1)) for j in range(4)) for u,g in cols[v] for p in exact(L[u]))
            peak=max(peak,len(L[v]),len(R[v]))
        ref=prune(ct.values())
        if R[-1]!=ref:bad.append([i,n,e,R[-1],ref])
        holes+=sum(1 for p in ct.values() if p[:3]==[0,0,0])
        for direction in [(1,0,0,0),(0,1,0,0),(0,0,1,0),(0,0,0,1)]+[tuple(r.randrange(6) for _ in range(4)) for _ in range(10)]:
            literal=max(sum(a*sum(direction[:4-j]) for j,a in enumerate(p)) for p in ct.values())
            support=max(sum(a*b for a,b in zip(q,reversed(direction))) for q in R[-1]);queries+=1
            if literal!=support:bad.append([i,n,e,direction,literal,support])
    return dict(cases=250,queries=queries,pure_three_word_instances=holes,max_local=peak,failures=bad)
if __name__=='__main__':
    for name,fn in [('context',context_test),('r3',r3)]:
        (ROOT/f'{name}.json').write_text(json.dumps(fn(),indent=2)+'\n')

