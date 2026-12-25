"""The score distribution and the design count answer different questions."""
from plates import *
from fractions import Fraction as F
from math import log2 as lg
from statistics import quantiles
D=json.loads(Path('data/layout.json').read_text())
w=texwidth(468);d=Board(209,w)
for j,(f,x,lim,yt,t)in enumerate([('G1',29,(-4,23),[-4,0,5,10,15,20],'(a)  Grids'),('G2',273,(-6,93),[0,20,40,60,80],'(b)  Corridors')]):
    d.head(x-26,10,t)
    d.label(x+185,10,r'$\log_2[H_1(P)/H_1(Q)]$','base east')
    sizes=sorted(set(n for fam,n,*_ in D if fam==f))
    counts=[];series=[]
    for n in sizes:
        rows=[(F(a),z)for fam,N,i,a,z in D if fam==f and n==N]
        assert len(rows)==20
        counts.append(sum((r<1)if j==0 else(z[0]>=z[1])for r,z in rows))
        t=[lg(r)for r,z in rows]
        series.append([lg(n),min(t),*quantiles(t,n=4,method='inclusive'),max(t)])
    assert counts==[[20,9,1,0,0,0],[19,15,16,20,20,20]][j]
    with d.axes('score'+f,x,23,184,91,(5.74,11.26),lim)as a:
        a.frame([(lg(n),f'{n:,}')for n in sizes],yt,grid='y')
        a.rule(5.74,0,11.26,0,'muted',.79,dash)
        path=[(q[0],q[2])for q in series]+[(q[0],q[4])for q in series[::-1]]
        a.line(path+[path[0]],'',.45,'fill=wash')
        a.line([(q[0],q[3])for q in series],'hint',1.14)
        for u,lo,q1,m,q3,hi in series:
            a.rule(u,lo,u,hi,'ink',.69,data=True)
            for val in(lo,hi):a.cap(u,val,2.7,'ink',.7,True)
            a.mark(u,m,2.25,'hint','o','hint',.55)
    # Within-panel key. The size groups are independent, with 20 pairs each.
    d.box(x+2,24,x+86,49,'white')
    d.rule(x+10,25.2,x+10,34.8,'ink',.72)
    for Y in (25.2,34.8):d.rule(x+7,Y,x+13,Y,'ink',.74)
    d.box(x+3,40.2,x+17,46.9,'wash')
    d.rule(x+3,43.55,x+17,43.55,'hint',1.1)
    d.mark(x+10,43.55,2.15,'hint')
    d.label(x+21,30,'Range of 20 pairs','west','s','muted')
    d.label(x+21,43.55,'Median and IQR','west','s','muted')
    d.label(x+92,136,r'Vertices $V$','center','s')
    d.head(x-26,152,('$P$ beats $Q$ on $H_1$','Feasible $H_1=1$ after reallocation')[j])
    d.label(x+184,152,'Out of 20','base east','s','muted')
    with d.axes('success'+f,x,157,184,45,(5.74,11.26),(0,32))as a:
        a.frame([],[0,20],grid='y',sides='b')
        for n,v in zip(sizes,counts):
            s=lg(n)
            if v:a.box(s-.177,0,s+.177,v,'ink'if not j else 'white','ink',.9)
            a.label(s,v,v,'south','b',dy=-3.5,ex='fill=white,inner sep=.9bp')
d.rule(233,3,233,203,'rule',.48)
d.write()
