"""Independent graph-theoretic recognition, edge-union checks and trimming."""
from collections import defaultdict


class DSU:
    def __init__(self,n): self.p=list(range(n))
    def root(self,x):
        while self.p[x]!=x:
            self.p[x]=self.p[self.p[x]];x=self.p[x]
        return x
    def join(self,x,y):
        a,b=self.root(x),self.root(y)
        if a==b: return False
        self.p[a]=b
        return True


def observed_bridges(n,e):
    und=[[] for _ in range(n)]
    for i,(u,v,o) in enumerate(e):
        und[u].append((v,i));und[v].append((u,i))
    tin=[-1]*n;low=[-1]*n;clock=0;br=set()
    def dfs(u,pe):
        nonlocal clock
        tin[u]=low[u]=clock;clock+=1
        for v,i in und[u]:
            if i==pe: continue
            if tin[v]<0:
                dfs(v,i);low[u]=min(low[u],low[v])
                if low[v]>tin[u] and e[i][2]: br.add(e[i][:2])
            else: low[u]=min(low[u],tin[v])
    dfs(0,-1)
    return tuple(sorted(br))


def shape(n,e):
    """Return compulsory observed spine bridges and number of admissible chords."""
    bridges=observed_bridges(n,e)
    ds=DSU(n)
    for u,v,o in e:
        if not o and not ds.join(u,v): return None
    boundaries=list(zip([0]+[v for u,v in bridges],[u for u,v in bridges]+[n-1]))
    blocks={ds.root(left):(left,right) for left,right in boundaries}
    if len(blocks)!=len(boundaries): return None
    if any(ds.root(x)!=ds.root(y) for x,y in boundaries): return None
    verts={x for u,v,_ in e for x in (u,v)}
    if any(ds.root(x) not in blocks for x in verts): return None
    start={x for x,y in boundaries};end={y for x,y in boundaries}
    for u,v,o in sorted(e):
        if not o and u in start: start.add(v)
    for u,v,o in reversed(sorted(e)):
        if not o and v in end: end.add(u)
    if any(y not in start for x,y in boundaries): return None
    chords=set()
    for u,v,o in e:
        if not o:
            if not ((u in start and v in start) or (u in end and v in end)): return None
        elif (u,v) not in bridges:
            if ds.root(u)!=ds.root(v) or u not in start or v not in end: return None
            chords.add((u,v))
    return bridges,len(chords)


def extend_trim(n,e,core):
    ds=DSU(n)
    for u,v in core: ds.join(u,v)
    retained=set(core)
    for u,v,_ in e:
        if ds.join(u,v): retained.add((u,v))
    src={0};sink={n-1}
    for u,v in sorted(retained):
        if u in src: src.add(v)
    for u,v in reversed(sorted(retained)):
        if v in sink: sink.add(u)
    trimmed={(u,v) for u,v in retained if u in src and v in sink}
    return len(e)-len(retained),trimmed


def e_checks(n,e,oracle):
    from collections import Counter
    paths,a,b=oracle
    A=max(a.values());h=max(b[w] for w in a)
    z=max((count for w,count in b.items() if w not in a),default=0)
    affine=A==1 and h>=1 and z<=h+1
    actual_shape=shape(n,e)
    positive_shape=actual_shape and actual_shape[1]>0
    rows=[("E.converse",not positive_shape or (affine and h==actual_shape[1])),
          ("E.chord_bound",not positive_shape or z<=actual_shape[1]+1)]
    if not affine: return rows
    eq=len(e)==n+h-1
    rows.append(("E.equality_iff",bool(positive_shape)==eq))
    witnesses=[w for w in a if b[w]==h]
    if eq:
        rows.append(("E.unique",len(witnesses)==1 and actual_shape==(witnesses[0],h)))
    for w in witnesses:
        comp=[set(tr) for tr,word in paths if word==w or
              (len(word)==len(w)+1 and any(word[:i]+word[i+1:]==w for i in range(len(word))))]
        core=set().union(*comp)
        es=[edge for edge in e if edge[:2] in core]
        vc=len({v for edge in core for v in edge})
        aa=Counter();bb=Counter()
        for trail,word in paths:
            if set(trail)<=core:
                aa[word]+=1
                for i in range(len(word)): bb[word[:i]+word[i+1:]]+=1
        zc=max((b for w,b in bb.items() if w not in aa),default=0)
        ok=max(aa.values())==1 and max(bb[w] for w in aa)==h and zc<=h+1
        de,tr=extend_trim(n,e,core)
        rows+= [("E.core_response",ok),("E.core_edges",len(core)==vc+h-1),
                ("E.core_shape",shape(n,es)==(w,h)),("E.trim",de==len(e)-(n+h-1) and tr==core)]
    return rows
