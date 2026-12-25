"""Exact fixed-vertex frontier rays, explicit threshold witnesses, and spot checks."""
import csv
import itertools
import json
from pathlib import Path
from compiler import Graph, cut_vertices
from suite import chord_vertices
from verify import inspect

OUT=Path(__file__).resolve().parents[1]/"results"
HEIGHTS=tuple(1<<i for i in range(11))
LENGTHS=(0,2,4,8,16)


def frontier(target,H,kind,r):
    if target=="affine":
        n={"DAG":chord_vertices(H),"DAG-depth1":cut_vertices(H+1),
           "DAG-no-direct":chord_vertices(H+1),"TTSP":H+2,
           "DAG-word":r+chord_vertices(H)}[kind]
        return n,H-1
    n={"DAG":cut_vertices(H),"DAG-depth1":cut_vertices(H),
       "DAG-no-direct":cut_vertices(H+1),"TTSP":H+1,
       "DAG-word":r+cut_vertices(H)}[kind]
    return n,H-2


def build(target,H,kind,r,V):
    g=Graph()
    start=0
    for _ in range(r):
        mid=g.vertex()
        g.edge(start,mid,True)
        start=mid
    if kind=="TTSP":
        minV,_=frontier(target,H,kind,0)
        for _ in range(V-minV):
            mid=g.vertex()
            g.edge(start,mid)
            start=mid
        if target=="affine":
            g.edge(start,1)
            mid=g.vertex()
            g.edge(start,mid)
            start=mid
        g.quotient(start,1,H,False)
        return g
    n=V-r
    nodes=[start]+[g.vertex() for _ in range(n-2)]+[1]
    half=n//2
    if target=="affine":
        for u,v in zip(nodes,nodes[1:]):
            g.edge(u,v)
        candidates=((u,v) for u in range(n) for v in range(u+2,n)
                    if (kind!="DAG-no-direct" or (u,v)!=(0,n-1))
                    and (kind!="DAG-depth1" or u<half<=v))
        for u,v in itertools.islice(candidates,H):
            g.edge(nodes[u],nodes[v],True)
    else:
        for j in range(n-1):
            g.edge(nodes[j],nodes[j+1],j==half-1)
        candidates=((u,v) for u in range(half) for v in range(half,n)
                    if (u,v)!=(half-1,half)
                    and (kind!="DAG-no-direct" or (u,v)!=(0,n-1)))
        for u,v in itertools.islice(candidates,H-1):
            g.edge(nodes[u],nodes[v],True)
    return g


def main():
    rays,points=[],[]
    for H in HEIGHTS:
        for target in ("affine","constant"):
            for kind in ("DAG","DAG-depth1","DAG-no-direct","TTSP","DAG-word"):
                for r in LENGTHS if kind=="DAG-word" else (0,):
                    n,bias=frontier(target,H,kind,r)
                    word_a=int(target=="affine")
                    checked=0
                    for V in (n,n+1):
                        graph=build(target,H,kind,r,V)
                        assert graph.n==V and len(graph.edges)==V+bias
                        assert len({(u,v) for u,v,label in graph.edges})==len(graph.edges)
                        assert len({label for u,v,label in graph.edges if label})==graph.labels
                        if kind=="DAG-no-direct":
                            assert all((u,v)!=(0,1) for u,v,_ in graph.edges)
                        if H<=8 or target=="constant" or kind in ("TTSP","DAG-depth1"):
                            hull,d,words,_=inspect(graph)
                            expected=(((1,H),) if target=="affine" else
                                      ((0,H),(1,0)) if H>1 else ((1,0),))
                            assert hull==expected
                            if kind=="DAG-word":
                                assert any(len(w)==r and counts==(word_a,H) for w,counts in words.items())
                            if kind=="DAG-depth1":
                                assert d<=1
                            checked+=1
                    rays.append(dict(target=target,H=H,graph_class=kind,r=r if kind=="DAG-word" else "",
                                     word_a=word_a if kind=="DAG-word" else "",V_min=n,E_min=n+bias,
                                     B_min=2*n+bias,E_minus_V=bias,graph_witnesses=2,
                                     exact_word_enumerations=checked))
                    for V in range(2,H+max(LENGTHS)+5):
                        points.append(dict(target=target,H=H,graph_class=kind,
                                           r=r if kind=="DAG-word" else "",V=V,
                                           E_min=V+bias if V>=n else "inf"))
    for filename,rows in (("frontier_rays.csv",rays),("frontier_points.csv",points)):
        with (OUT/filename).open("w") as f:
            writer=csv.DictWriter(f,fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
    print("frontier rays",len(rays),"expanded points",len(points),
          "explicit graphs",2*len(rays),"exact checks",sum(row["exact_word_enumerations"] for row in rays))


if __name__=="__main__":
    main()
