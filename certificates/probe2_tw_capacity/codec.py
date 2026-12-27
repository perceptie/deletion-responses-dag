"""Forest of introduce events, reversible shadowing of fixed-width registers."""
import json
from collections import defaultdict
from random import Random
from fractions import Fraction
from math import log2


def validate_td(graph, td):
    n, edges, s, t = graph
    bags, parents = td
    counts, links = [0]*n, [0]*n
    covered = set()
    for i, (bag, parent) in enumerate(zip(bags, parents, strict=True)):
        assert parent == -1 if i == 0 else 0 <= parent < i
        for v in bag:
            counts[v] += 1
            links[v] += int(parent >= 0 and v in bags[parent])
            covered.update((min(v,u), max(v,u)) for u in bag if u != v)
    assert all(c and l+1 == c for c,l in zip(counts,links))
    assert all((min(u,v),max(u,v)) in covered for u,v,o in edges)


def encode_tw(graph, td):
    validate_td(graph, td)
    n, edges, s, t = graph
    bags, parents = td
    width = max(1,(max(map(len,bags))-1).bit_length())
    bits = ["1"*(width-1)+"0"]
    children = defaultdict(list)
    for i,p in enumerate(parents):
        children[p].append(i)
    adj = defaultdict(list)
    for u,v,obs in edges:
        adj[u].append((v,1,obs))
        adj[v].append((u,0,obs))
    def field(x):
        return format(x, "0"+str(width)+"b")
    def visit(i, inherited):
        reg = {v:j for v,j in inherited.items() if v in bags[i]}
        free = iter(sorted(set(range(1<<width))-set(reg.values())))
        new = sorted(bags[i]-reg.keys())
        for v in new:
            slot = next(free)
            bits.extend(("1",field(slot),format(1 if v==s else 2 if v==t else 0,"02b")))
            for u,out,obs in adj[v]:
                if u in reg:
                    bits.extend(("1",field(reg[u]),str(out),str(int(obs))))
            bits.append("0")
            reg[v] = slot
        for child in children[i]:
            visit(child,reg)
        bits.append("0"*len(new))
    visit(0,{})
    bits.append("0")  # virtual forest-root terminator
    return "".join(bits)


def decode_tw(bitstream):
    pos = 0
    def get(n):
        nonlocal pos
        if pos+n > len(bitstream):
            raise ValueError("truncated stream")
        val = int(bitstream[pos:pos+n],2)
        pos += n
        return val
    width = 1
    while get(1):
        width += 1
    edges, roles, stack, reg = [], [], [], {}
    while True:
        if not get(1):
            if not stack:
                break
            slot,old = stack.pop()
            if old is None:
                del reg[slot]
            else:
                reg[slot] = old
            continue
        v = len(roles)
        slot = get(width)
        stack.append((slot,reg.get(slot)))
        reg[slot] = v
        roles.append(get(2))
        while get(1):
            u = reg[get(width)]
            out,obs = get(1),get(1)
            edges.append((v,u,obs) if out else (u,v,obs))
    if pos != len(bitstream) or roles.count(1)!=1 or roles.count(2)!=1:
        raise ValueError("terminal or framing error")
    return len(roles),edges,roles.index(1),roles.index(2)


def generate(k, rng, case):
    n = rng.randint(k+4,k+40)
    bags = [set(range(k+1))]
    parents = [-1]
    order = list(range(k+1))
    edges = {(i,j) for i in order for j in order if i<j}
    for v in range(k+1,n):
        p = 0 if case%12==0 else rng.randrange(len(bags))
        face = bags[p]-{rng.choice(sorted(bags[p]))}
        members = sorted(face,key=order.index)
        cut = rng.randrange(1,k)
        order.insert(order.index(members[cut]),v)
        edges.update((u,v) for u in members[:cut] if u==members[0] or rng.randrange(2))
        edges.update((v,u) for u in members[cut:] if u==members[-1] or rng.randrange(2))
        parents.append(p)
        bags.append(face|{v})
    labels = list(range(n))
    rng.shuffle(labels)
    obs = lambda: 0 if case%17==0 else 1 if case%17==1 else rng.randrange(2)
    return ((n,[(labels[u],labels[v],obs()) for u,v in sorted(edges)],labels[0],labels[k]),
            ([{labels[u] for u in b} for b in bags],parents))


def check(graph,td):
    stream = encode_tw(graph,td)
    actual = decode_tw(stream)
    # Independent explicit isomorphism from topmost occurrence preorder.
    bags,parents = td
    children = defaultdict(list)
    for i,p in enumerate(parents):
        children[p].append(i)
    ids = {}
    def preorder(i):
        for u in sorted(bags[i]-(bags[parents[i]] if i else set())):
            ids[u] = len(ids)
        for j in children[i]:
            preorder(j)
    preorder(0)
    n,es,s,t = graph
    assert actual[0]==n and actual[2:]==(ids[s],ids[t])
    assert sorted((ids[u],ids[v],int(o)) for u,v,o in es)==sorted(actual[1])
    w = max(1,(max(map(len,bags))-1).bit_length())
    e = len(es)
    assert len(stream)==w*(n+e+1)+5*n+3*e+1
    return len(stream)


def run():
    rng = Random(20261201)
    rows = []
    for k in (2,3,4,6,8):
        for case in range(200):
            graph,td = generate(k,rng,case)
            n,es,_,_ = graph
            bits = check(graph,td)
            B = n+len(es)
            assert bits<=B*log2(k+2)+7*B
            rows.append(dict(k=k,case=case,V=n,E=len(es),bits=bits,
                             max_children=max(td[1].count(p) for p in set(td[1]))))
    # Redundant joins, empty separators, isolates, and both sibling overwrites.
    check((5,[(0,1,0),(1,2,1),(3,1,1)],0,2),
          ([set(),{0,1},{1},{1},{1,2},{1,3},set(),{4}],[-1,0,1,2,3,3,0,6]))
    with open("codec.json","w") as f:
        json.dump(dict(seed=20261201,c1=1,c2=7,rows=rows),f)
if __name__=="__main__":
    run()
