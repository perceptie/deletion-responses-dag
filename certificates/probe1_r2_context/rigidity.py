"""Independent path check of extremal witnesses, isomorphism classes and surplus constructions."""
from collections import Counter,defaultdict
from itertools import combinations,permutations
from pathlib import Path
import json
from graphs import oracle,topology

ROOT=Path(__file__).resolve().parent

def rectangle(p,q,missing,full=False):
    # Source-to-middle choices use distinct marked labels. The restricted last
    # entry starts at B, so it cannot reach the 'missing' exits attached at A.
    edges=[];s=0;a=1;b=2;t=3;fresh=4
    def bundle(u,v,k):
        nonlocal fresh
        if not k:return
        edges.append((u,v,1))
        for j in range(1,k):
            w=fresh;fresh+=1;edges.extend([(u,w,0),(w,v,1)])
    if missing:
        bundle(s,a,p-1);bundle(s,b,1);edges.append((a,b,0))
        bundle(a,t,missing);bundle(b,t,q-missing)
    else:bundle(s,a,p);bundle(a,t,q)
    if full:edges.append((s,t,0))
    used=sorted({z for u,v,o in edges for z in (u,v)})
    edges=[(used.index(u),used.index(v),o) for u,v,o in edges]
    return len(used),topology(len(used),edges)


def interval(k,h):
    # k-1 pairwise disjoint short chords on a silent spine. One long chord
    # can coexist with exactly m of them. Enough unused positions avoid duplicate arcs.
    m=h-(k-1)*(k-2)//2
    n=4*k+5
    ed=[(j,j+1,0) for j in range(n-1)]
    ed.extend((4*i+1,4*i+3,1) for i in range(k-1))
    ed.append((4*m,4*k+3,1))
    return n,ed

def capacity(beta,full):
    return max(beta*(beta-1)//2,(beta+1)**2//4) if full else (beta+2)**2//4

def construction(h,full):
    b=0
    while capacity(b,full)<h:b+=1
    if full and b>=4:n,e=interval(b,h)
    else:
        w=b+1 if full else b+2;p=w//2;q=w-p
        if full and b==0:raise AssertionError()
        n,e=rectangle(p,q,p*q-h,full)
    ct=oracle(n,e);a=max(x[0] for x in ct.values())
    real=max((z for x,y,z in ct.values() if (x==1 if full else not x and not y)),default=0)
    assert a==1 and real==h and len(e)-n+1==b,(h,full,b,real,n,e)
    return dict(H=h,sector='full' if full else 'zero',beta=b,surplus=b-1,V=n,E=len(e),edges=e,
                prev_capacity=capacity(b-1,full) if b else None,capacity=capacity(b,full),oracle_H=real)

def allpaths(n,e):
    out=[[] for _ in range(n)]
    for i,(u,v,o) in enumerate(e):out[u].append((v,i))
    def rec(u,verts,labels):
        if u==n-1:yield verts,labels
        for v,i in out[u]:yield from rec(v,verts+(v,),labels+((i,) if e[i][2] else ()))
    return list(rec(0,(0,),()))

def canonical(n,e):
    adjacency={(u,v):o+1 for u,v,o in e}
    return min(tuple(adjacency.get((u,v),0) for u in (0,*p,n-1) for v in (0,*p,n-1))
        for p in permutations(range(1,n-1)))

def ttsp(n,e):
    arcs=Counter((u,v) for u,v,o in e);nodes=set(range(n))
    while True:
        arcs=Counter({edge:1 for edge in arcs if arcs[edge]})
        for x in nodes-{0,n-1}:
            pre=[u for u,v in arcs if v==x];post=[v for u,v in arcs if u==x]
            if len(pre)==len(post)==1:
                u,v=pre[0],post[0];del arcs[u,x],arcs[x,v];arcs[u,v]+=1;nodes.remove(x);break
        else:return len(nodes)==2 and arcs=={(0,n-1):1}

def structures():
    seen=defaultdict(dict);stats=defaultdict(Counter);seen_graphs=defaultdict(set)
    for line in (ROOT/'extremal_equality.jsonl').read_text().splitlines():
        r=json.loads(line);n=r['V'];e=r['edges'];k=r['sector'];h=r['H']
        c=oracle(n,e);full=k=='full'
        filtered={w:z for w,(x,y,z) in c.items() if (x==1 if full else not x and not y)}
        assert max(filtered.values())==h
        key=f'{k}/{h}';code=canonical(n,e);is_new=code not in seen[key]
        if not is_new:
            seen[key][code]['number_of_encodings']+=1;continue
        paths=allpaths(n,e);maxwords=[w for w,z in filtered.items() if z==h];cart=separator=False;shapes=set()
        for w in maxwords:
            pairs=set();common=None;ordered=True
            for verts,obs in paths:
                if len(obs)!=len(w)+2 or not set(w)<=set(obs):continue
                i,j=[i for i in obs if i not in w];pairs.add((i,j))
                choices=set(verts[verts.index(e[i][1]):verts.index(e[j][0])+1])
                common=choices if common is None else common&choices
            first={i for i,j in pairs};last={j for i,j in pairs}
            assert len(pairs)==h
            rect=not first&last and len(first)*len(last)==len(pairs)
            cart|=rect;separator|=bool(common)
            shapes.add((len(first),len(last),len(first&last),len(common or ())))
        seen[key][code]=dict(V=n,E=len(e),edges=e,number_of_encodings=1,ttsp=ttsp(n,e),
                any_cartesian_witness=cart,any_mid_separator=separator,witness_shapes=sorted(shapes),
                maximizing_words=maxwords,empty_maximizer=() in maxwords)
    for key,types in seen.items():
        for v in types.values():
            for flag in ('ttsp','any_cartesian_witness','any_mid_separator','empty_maximizer'):
                stats[key][flag+'_types']+=int(v[flag]);stats[key][flag+'_encodings']+=int(v[flag])*v['number_of_encodings']
            stats[key]['types']+=1;stats[key]['encodings']+=v['number_of_encodings']
    return dict(stats=stats,classes={k:list(v.values()) for k,v in seen.items()})

if __name__=='__main__':
    (ROOT/'surplus_certificates.json').write_text(json.dumps([construction(h,f) for f in (False,True) for h in range(1,17)],indent=1)+'\n')
    (ROOT/'rigidity_classes.json').write_text(json.dumps(structures(),indent=1)+'\n')

