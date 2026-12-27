"""Synthetic two-terminal road networks with a fixed, reproducible sampling design."""
import hashlib
import random
from itertools import product

GRIDS = [(4,16),(6,22),(8,32),(8,64),(16,64),(16,128)]
SIZES = [64,128,256,512,1024,2048]
MASTER = 20261206

def seed(*keys):
    data = "/".join(str(x) for x in (MASTER,*keys)).encode()
    return int.from_bytes(hashlib.sha256(data).digest()[:8],"big")

def cases():
    for family,i,eta,rep in product(("G1","G2"),range(6),(0,15,30),range(20)):
        for theta in (20,40,60,80):
            yield family,i,eta,rep,theta,"bernoulli"
        for policy in ("uniform-budget","path-priority"):
            yield family,i,eta,rep,40,policy

def case_key(case):
    return "_".join(map(str,case))

def arterial(index,eta,topseed):
    w,l = GRIDS[index]
    edges = []
    for y,x in product(range(l),range(w)):
        u = w*y+x
        if x+1<w: edges.append((u,u+1))
        if y+1<l: edges.append((u,u+w))
        if x+1<w and y+1<l and seed(topseed,"bypass",u)%10000 < eta*100:
            edges.append((u,u+w+1))
    return w*l,edges,[]

def corridor(n,eta,topseed):
    rng = random.Random(topseed)
    ops,edges = [],[]
    def op(k,l=-1,r=-1):
        ops.append((k,l,r))
        return len(ops)-1
    def chain(vertices):
        head = None
        for a,b in zip(vertices,vertices[1:]):
            leaf = op("edge",len(edges))
            edges.append((a,b))
            head = leaf if head is None else op("S",head,leaf)
        return head
    start = 0
    root = None
    while start<n-1:
        remaining = n-1-start
        if remaining<3:
            end = n-1
            stage = chain(range(start,end+1))
        else:
            width = min(remaining,rng.randint(3,7))
            end = start+width
            split = rng.randint(start+2,end-1)
            main = chain([start,*range(start+1,split),end])
            frontage = chain([start,*range(split,end),end])
            stage = op("P",main,frontage)
            if seed(topseed,"bypass",start)%10000 < eta*100:
                stage = op("P",stage,chain([start,end]))
        root = stage if root is None else op("S",root,stage)
        start = end
    assert root == len(ops)-1
    return n,edges,ops

def generate(case):
    family,index,eta,rep,theta,policy = case
    topseed = seed(family,index,rep,"topology")
    fieldseed = seed(family,index,rep,"sensors")
    n,edges,ops = arterial(index,eta,topseed) if family=="G1" else corridor(SIZES[index],eta,topseed)
    assert len(set(edges))==len(edges) and all(0<=a<b<n for a,b in edges)
    field = [seed(fieldseed,a,b) for a,b in edges]
    k = (len(edges)*theta+50)//100
    if policy=="bernoulli":
        selected = {i for i,v in enumerate(field) if v*100 < theta*(1<<64)}
    elif policy=="uniform-budget":
        selected = set(sorted(range(len(edges)),key=field.__getitem__)[:k])
    else:
        incoming,outgoing = [[] for _ in range(n)],[[] for _ in range(n)]
        for a,b in edges:
            incoming[b].append(a)
            outgoing[a].append(b)
        prefixes,suffixes = [0]*n,[0]*n
        prefixes[0]=suffixes[-1]=1
        for i in range(1,n): prefixes[i]=sum(prefixes[j] for j in incoming[i])
        for i in range(n-2,-1,-1): suffixes[i]=sum(suffixes[j] for j in outgoing[i])
        order = sorted(range(len(edges)),key=lambda i:(-prefixes[edges[i][0]]*suffixes[edges[i][1]],field[i]))
        selected = set(order[:k])
    marked = sorted((a,b,int(i in selected)) for i,(a,b) in enumerate(edges))
    tree = [(str(int(l in selected)),-1,-1) if typ=="edge" else (typ,l,r) for typ,l,r in ops]
    return n,marked,tree,topseed,fieldseed

