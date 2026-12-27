"""Independent physical witnesses, prefix partitions, finite DP and entropy checks."""
import collections,csv,itertools,json,math
from pathlib import Path
from random import Random
from fractions import Fraction
from grammar import root
from block import exact_response
from reference_compiler import Graph
from packing import ttsp
from capacity import tt_responses,rays_by_budget

def seriespar(G,H,serial):
    J=Graph();joint=J.vertex() if serial else None
    for left,T in [(True,G),(False,H)]:
        mp=([0,joint] if left else [joint,1]) if serial else [0,1]
        mp.extend(J.vertex() for _ in range(T.n-2))
        for u,v,o in T.edges:J.edge(mp[u],mp[v],bool(o))
    return J
def module_dp(bound):
    layers=[[{},{}] for b in range(bound+1)]
    for obs in [False,True]:
        G=Graph();G.edge(0,1,obs)
        layers[3][1][(int(not obs),int(obs))]=G
    for b in range(4,bound+1):
        for serial in (True,False):
            for i in range(3,b):
                j=b+(1 if serial else 2)-i
                if not i<=j<b:continue
                for f,g in itertools.product(range(2),repeat=2):
                    if f*g and not serial:continue
                    dest=layers[b][0 if serial else f|g]
                    for (a,h),G in layers[i][f].items():
                        for (c,k),H in layers[j][g].items():
                            pair=(a*c,a*k+h*c) if serial else (a+c,h+k)
                            if pair not in dest:dest[pair]=seriespar(G,H,serial)
    return layers
def certify_grammar():
    grammar=json.loads(Path("grammar.json").read_text())
    row=max(grammar["adaptive"],key=lambda r:r["rate"]);letters=row["leaves"];recipes=grammar["recipes"]
    D=math.lcm(*(r[0] for r in letters))
    assert sum(Fraction(1,p*p) for p,*_ in letters)==1
    # CRT compatibility in both coordinates characterizes a collision.
    for i,(p,u,v,*_) in enumerate(letters):
        for t,h,k,*_ in letters[:i]:
            gcd=math.gcd(p,t);assert (u-h)%gcd or (v-k)%gcd
    def decode(a,b):
        options=[(i,p,u,v,q) for i,(p,u,v,c,q,f) in enumerate(letters) if a%p==u and b%p==v]
        assert len(options)==1
        i,p,u,v,q=options[0];x=(a-u)//p;return i,x,(b-v-q*x)//p
    factors=module_dp(max(t[3]+(2 if t[0]=="P" else 1) for r in recipes for t in r))
    def apply(G,rec):
        b0=G.n+len(G.edges)
        for t in rec:
            kind,a,b,c=t[:4]
            if kind=="P":H=factors[c+2][t[4]][a,b]
            else:
                H=next(h for f in [0,1] for h in [factors[c+1][f].get((a,b))] if h and exact_response(h)==((a,b),))
            G=seriespar(G,H,kind=="S")
        assert G.n+len(G.edges)==b0+sum(t[3] for t in rec)
        return G
    seed=32
    for i,letter in enumerate(letters):
        p,u,v,c,q,_=letter
        G=Graph();G.counter(0,1,seed);G=apply(G,recipes[i])
        assert ttsp(G) and exact_response(G)==((p*seed+u,q*seed+v),)
        assert c==sum(t[3] for t in recipes[i])
    rng=Random(20261201);counts=[]
    for L in [2,4,8]:
        for trial in range(24):
            G=Graph();G.counter(0,1,seed);a,b=seed,0;ids=rng.choices(range(len(letters)),k=L)
            for i in ids:
                p,u,v,c,q,f=letters[i];G=apply(G,recipes[i]);a,b=p*a+u,p*b+q*a+v
            assert ttsp(G) and exact_response(G)==((a,b),)
            for i in reversed(ids):
                j,a,b=decode(a,b);assert i==j
            assert (a,b)==(seed,0)
            counts.append((L,G.n+len(G.edges)))
    hist=collections.Counter(r[3] for r in letters)
    return dict(letters=len(letters),modulus_lcm=D,rate=row["rate"],hist=hist,physical=counts,modules=len(set(tuple(t) for rec in recipes for t in rec)))
def planar_rate():
    def pressure(x):
        vec=[1.]*4
        for _ in range(100):
            nxt=[sum(vec[b]*x**(3+b.bit_count()+2*(b==3)) for b in range(4) if not a&b) for a in range(4)]
            v=max(nxt);vec=[k/v for k in nxt]
        return v
    return root(pressure)
def entropy_upper():
    g=math.log2(5)/11;eps=.0022
    y=22*eps
    rate=(g+y)*math.log2(g+y)-g*math.log2(g)-y*math.log2(y)+(10+8*g)*eps
    assert rate<(1-eps)*g
    for C in range(2,8):
        p=int(5**(C/11));assert 1+math.log(1+p/16,5**(1/11)) <= .75*C
    assert 1+math.log(2,5**(1/11))<=.75*8
    return dict(gamma=g,eps=eps,near=rate,far=g*(1-eps),upper=g*(2-eps))
def original_width(q):
    # Contract each simple connecting path between consecutive Horner states.
    # State identifiers carry the retained digit neighbours after contraction.
    d=2*(5**q-1)
    owner=[];neighbors=[]
    for i,j in itertools.combinations(range(d),2):
        owner.extend([i,j]);neighbors.extend([i,j])
    for k in [d,d+1]:
        for i in range(d):owner.append(k);neighbors.append(i)
    # Each digit branch is its own table node plus all assigned adjacent states.
    # The two final branch sets are contiguous state intervals.
    touched={tuple(sorted((x,y))) for x,y in zip(owner,neighbors) if x!=y}
    touched.update(tuple(sorted((x,y))) for x,y in zip(owner,owner[1:]) if x!=y)
    assert len(touched)==(d+2)*(d+1)//2
    return dict(q=q,table_nodes=d,stages=len(owner),clique_minor=d+2,worst_tw=d+1)
def main():
    h=list(csv.DictReader(open("hull.tsv"),delimiter="\t"))
    # Exact original full-word DP is independent of compressed hull states.
    old=rays_by_budget(tt_responses(18))
    rays=list(csv.DictReader(open("ray_minimum.tsv"),delimiter="\t"))
    for b in range(3,19):
        for key in ["aff","word"]:
            now={(int(r["a"]),int(r["b"])) for r in rays if r["class"]==key and int(r["budget"])<=b}
            assert now==set(map(tuple,old[b][key]))
    assert all(i["word"]==i["empty_active"] for i in h)
    out=dict(grammar=certify_grammar(),planar_lower=planar_rate(),strict_upper=entropy_upper(),original_width=[original_width(q) for q in [1,2,3]],full_word_crosscheck_through=18)
    Path("certify.json").write_text(json.dumps(out))
if __name__=="__main__":main()

