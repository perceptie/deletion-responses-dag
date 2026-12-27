"""Block compilation, elimination-bag validation and literal full-domain response."""
from collections import Counter,defaultdict,deque
from fractions import Fraction
from compiler import Graph

def hull(lines):
    best = {}
    for a,b in lines:
        best[a] = max(b,best.get(a,-1))
    H = []
    for a,b in sorted(best.items()):
        while H:
            c,d,start = H[-1]
            crossing = Fraction(d-b,a-c)
            if crossing > start:
                break
            H.pop()
        H.append((a,b,crossing if H else Fraction(1)))
    return tuple((a,b) for a,b,x in H)


def compile_block(rows,A,mode,q,details=False):
    g=Graph()
    values=sorted({v for a,b in rows for v in (a,b%A) if v})
    assert all(b<A for a,b in rows)
    masks=[]
    if mode=="radix":
        entries=g.radix(values,max(values),1<<q)
    else:
        powers=[1]
        for j in range(1,max(values).bit_length()):
            powers.append(g.power_step(powers[-1]))
        entries={v:g.vertex() for v in values}
        for i in range(0,len(values),q):
            group=values[i:i+q]
            patterns=defaultdict(list)
            for j,w in enumerate(powers):
                mask=sum(((v>>j)&1)<<u for u,v in enumerate(group))
                if mask:patterns[mask].append(w)
            for mask,ws in patterns.items():
                u=g.vertex()
                masks.append(u)
                for w in ws:g.edge(u,w)
                for j,v in enumerate(group):
                    if mask & (1<<j):g.edge(entries[v],u)
    suffix_vertices=g.n
    for a,b in rows:
        core=g.guards(2)
        g.edge(core,entries[a])
        if b:
            mid=g.vertex()
            g.edge(core,mid,True)
            g.edge(mid,entries[b])
    special=set(entries.values())|set(masks)
    order=[u for u in reversed(range(2,g.n)) if u not in special]+sorted(special)+[0,1]
    result=(g,order,len(special)+3)
    return (*result,entries,masks,suffix_vertices) if details else result


def structural(g,order):
    # The bag of u is u plus its surviving neighbours after eliminating earlier vertices.
    pos={v:i for i,v in enumerate(order)}
    assert len(pos)==len(order)==g.n
    a=[set() for u in order]
    for u,v,o in g.edges:
        assert v not in a[u]
        a[u].add(v)
        a[v].add(u)
    a[0].add(1)
    a[1].add(0)
    bags={}
    parent={}
    for v in order:
        later=a[v].copy()
        bags[v]=later|{v}
        if later:
            parent[v]=min(later,key=pos.get)
        for u in later:
            a[u].remove(v)
            a[u].update(later-{u})
    assert all(nb-{v}<=bags[parent[v]] for v,nb in bags.items() if v in parent)
    assert all({u,v}<=bags[min((u,v),key=pos.get)] for u,v,o in g.edges)
    return max(map(len,bags.values()))-1


def combine(blocks):
    G=Graph()
    for g in blocks:
        ids=[0,1]+[G.vertex() for _ in range(g.n-2)]
        for u,v,o in g.edges:
            G.edge(ids[u],ids[v],bool(o))
    return G


def exact_response(g):
    adj=[[] for u in range(g.n)]
    indeg=[0]*g.n
    for u,v,o in g.edges:
        adj[u].append((v,o))
        indeg[v]+=1
    assert [u for u in range(g.n) if not indeg[u]]==[0]
    assert [u for u in range(g.n) if not adj[u]]==[1]
    q=deque([0])
    order=[]
    while q:
        u=q.popleft()
        order.append(u)
        for v,o in adj[u]:
            indeg[v]-=1
            if not indeg[v]:q.append(v)
    assert len(order)==g.n
    traces=[None]*g.n
    traces[1]={():1}
    for u in reversed(order[:-1]):
        full=Counter()
        for v,o in adj[u]:
            for w,c in traces[v].items():
                full[((o,)+w) if o else w]+=c
        traces[u]=full
    a=traces[0]
    b=Counter()
    for w,c in a.items():
        for i in range(len(w)):
            b[w[:i]+w[i+1:]]+=c
    return hull((a[w],b[w]) for w in a.keys()|b.keys())


