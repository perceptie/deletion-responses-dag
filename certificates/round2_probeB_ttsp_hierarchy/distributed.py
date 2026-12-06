"""Injecting short digit-library taps inside the rank-one 223 spine."""
import itertools,json,math
from pathlib import Path
from random import Random
from reference_compiler import Graph
from packing import trim
from block import exact_response
from topology import bm,eliminate
from grammar import root

def costs(D,q):
    n=5**q
    taps=[(j,phase,d,5**(q-1-j)*w*d) for j in range(q) for phase,w in enumerate((5,3,2)) for d in D]
    rows=[(999,0)]*n;rows[0]=(0,0)
    for i,(_,_,_,w) in enumerate(taps):
        prev=rows.copy()
        for j,(c,mask) in enumerate(prev):
            k=(j+w)%n
            if c+1<rows[k][0]:rows[k]=(c+1,mask|(1<<i))
    return rows,taps

def pairrate(rows,q):
    # Variational product lower bound including the exact average collision cost.
    # Frequencies from the independently weighted one-counter problem.
    rows=[(c,m) for c,m in rows if c<999]
    a=root(lambda x:x**(10*q)*sum(x**c for c,_ in rows)**2);x=2**-a
    z=sum(x**c for c,_ in rows);prob=[x**c/z for c,_ in rows]
    ma=sum(t*c for t,(c,_) in zip(prob,rows));H=math.log2(z)+a*ma
    use={}
    for f,(_,mask) in zip(prob,rows):
        while mask:
            bit=mask&-mask;mask-=bit;use[bit]=use.get(bit,0)+f
    collisions=sum(f*f for f in use.values())
    return 2*H/(10*q+2*ma+2*collisions),a

def sim(D,q,digits,rows,taps,observed_rows=None):
    g=Graph()
    # Silent table. The source itself supplies one copy.
    table={1:0}
    for d in D:
        if d!=1:
            v=g.vertex();g.counter(0,v,d);table[d]=v
    if observed_rows is None:observed_rows=rows
    # Large fixed leading slope guarantees a >= b even with redundant digits.
    seed=4*(max(D)*sum(5**(q-1-j)*(5+3+2) for j in range(q))*len(D)+1)
    y=g.vertex();g.counter(0,y,seed);x=g.vertex();aux=g.vertex()
    g.edge(y,x);g.edge(y,aux);g.edge(aux,x)
    a,b=5*seed,0
    for da,db in digits:
        before=g.n+len(g.edges)
        masks=[rows[da][1],observed_rows[db][1]]
        shifts=[sum(w for i,(_,_,_,w) in enumerate(taps) if mask>>i&1) for mask in masks]
        a=5**q*a+shifts[0];b=5**q*b+shifts[1]
        for j in range(q):
            u,v,w=[g.vertex() for _ in range(3)]
            g.edge(x,u);g.edge(y,u);g.edge(x,v);g.edge(u,v)
            g.edge(x,w);g.edge(u,w);g.edge(v,w)
            for i,(stage,phase,d,_) in enumerate(taps):
                if stage!=j:continue
                dst=(u,v,w)[phase];src=table[d]
                if masks[0]>>i&1:g.edge(src,dst)
                if masks[1]>>i&1:
                    if masks[0]>>i&1:
                        mid=g.vertex();g.edge(src,mid,True);g.edge(mid,dst)
                    else:g.edge(src,dst,True)
            x,y=w,v
        assert g.n+len(g.edges)-before==10*q+sum(m.bit_count() for m in masks)+2*(masks[0]&masks[1]).bit_count()
    u=g.vertex();g.edge(x,u);g.edge(y,u);g.edge(x,1);g.edge(u,1)
    G=trim(g)
    assert len(G.edges)==len(set((i,j) for i,j,_ in G.edges))
    assert exact_response(G)==((a,b),)
    # Round-trip through the unique digit residuals.
    for da,db in reversed(digits):
        n=5**q
        assert (a%n,b%n)==(da,db)
        for k,d in enumerate((da,db)):
            chosen=observed_rows if k else rows
            shift=sum(w for i,(_,_,_,w) in enumerate(taps) if chosen[d][1]>>i&1)
            if k:b=(b-shift)//n
            else:a=(a-shift)//n
    assert (a,b)==(5*seed,0)
    return G

def main():
    rng=Random(20261201); search=[]
    for n in [1,2,3,4,5,6,7,8,9,10]:
        candidates={tuple(range(1,n+1)),tuple([1,3,6,8,11,13,16,18,21,23][:n])}
        for _ in range(30 if n>1 else 0):
            candidates.add(tuple(sorted([1]+rng.sample(range(2,31),n-1))))
        for q in [1,2,3,4]:
            opts=[]
            for D in candidates:
                rows,taps=costs(D,q)
                rate,upper=pairrate(rows,q)
                opts.append((rate,D,upper))
            rate,D,upper=max(opts)
            search.append(dict(n=n,q=q,D=D,product_rate=rate,no_collision_relaxation=upper))
    focused=[]
    for n in [4,5,6,7,8,9,10]:
        for q in [2,3,4,5,6]:
            candidate=next(r for r in search if r["n"]==n and r["q"]==min(q,4))
            D=candidate["D"]
            rows,taps=costs(D,q)
            rate,uncollided=pairrate(rows,q)
            exact=None
            if q<=4:
                hist={}
                for c,i in rows:
                    for e,j in rows:
                        if max(c,e)>=999:continue
                        cost=10*q+c+e+2*(i&j).bit_count()
                        hist[cost]=hist.get(cost,0)+1
                exact=root(lambda x:sum(v*x**k for k,v in hist.items()))
            focused.append(dict(n=n,q=q,D=D,product=rate,no_collision=uncollided,joint=exact))
    special=[1,3,6,8,11,13,16,18,21,23]
    rows,taps=costs(special,2);assert max(x for x,_ in rows)==1
    hist={}
    for c,i in rows:
        for e,j in rows:
            v=20+c+e+2*(i&j).bit_count();hist[v]=hist.get(v,0)+1
    tests=[]
    for D,q in [(special,2)]+[(r["D"],r["q"]) for r in sorted(focused,key=lambda a:a["joint"] or a["product"],reverse=True)[:3]]:
        rows,taps=costs(D,q)
        for L in [1,4,12]:
            n=5**q;ds=[(rng.randrange(n),rng.randrange(n)) for _ in range(L)]
            G=sim(D,q,ds,rows,taps)
            tests.append(dict(D=D,q=q,L=L,digits=ds,V=G.n,E=len(G.edges),planar=bm(G)))
    Path("distributed.json").write_text(json.dumps(dict(search=search,focused=focused,special=dict(D=special,hist=hist,rate=root(lambda x:sum(v*x**k for k,v in hist.items()))),physical=tests)))
if __name__=="__main__":main()

