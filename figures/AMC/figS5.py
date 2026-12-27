"""Twenty deployments per group. Compute score quantiles before log2. Counts are nested."""
from plates import *
from math import log2
from fractions import Fraction as F
from statistics import quantiles
raw=json.loads(Path('data/placement.json').read_text())
w=texwidth(468);d=Board(222,w)
d.head(.7,10,r'(a)  Scores at $V=256$')
d.head(325,10,r'(b)  Identification')
for j,(m,c)in enumerate(zip('os^',['ink','hint','ink'])):
    x=119+56*j
    d.mark(x,7,2.21,c,m,'white'if j==2 else c,.85)
    d.label(x+6,7,'$\\eta=%.2f$'%(.15*j),'west','s',c)
d.label(325,22,'$\\eta=0.15$','west','s')
d.label(463,22,'Out of 20','east','s','muted')
d.box(325,30,334,35.4,'wash','ink',.72)
d.label(338,32.7,'$A=1$','west','s')
d.box(371,30,380,35.4,'hint','ink',.72)
d.label(384,32.7,'$H_1=1$','west','s','hint')
d.rule(281,6.8,293,6.8,'ink',.88)
for x in (281,293):d.rule(x,5,x,8.6,'ink',.72)
d.label(297,6.8,'IQR','west','s')
d.label(32,26,'$\\theta$')
d.rule(310,17,310,220,'rule',.5)
sets=[(a,f,t)for a,f in enumerate(['G1','G2'])for t in (.2,.4,.6,.8)]
ys=[8,7,6,5,3.6,2.6,1.6,.6]
yplot=lambda u:37+(8.5-u)*19.5
for i,f in enumerate(['G1','G2']):
    d.label(1,yplot(ys[4*i]),f,'west','bs')
for i,(_,f,t) in enumerate(sets):
    d.label(32,yplot(ys[i]),'%.1f'%t)
for j,x in enumerate([51,186]):
    d.label(x+56,26,r'$\log_2 '+['H_1','W_2'][j]+'$')
    with d.axes('quartiles'+str(j),x,37,110,19.5*8.4,(-1.2,36),(.1,8.5))as a:
        a.frame([0,8,16,24,32],[],grid='x',sides='b')
        a.rule(0,.1,0,8.5,'muted',.62)
        for i,(_,f,t)in enumerate(sets):
            for k,e in enumerate((0,.15,.3)):
                z=[F(p[5+j])for p in raw if p[:3]==[f,t,e]]
                assert len(z)==20
                lo,m,hi=[log2(q)for q in quantiles(z,n=4,method='inclusive')]
                assert hi<=36
                y=ys[i]+(1-k)*.304
                co='hint'if k==1 else'ink'
                a.rule(lo,y,hi,y,co,.88,data=True)
                for v in (lo,hi):a.cap(v,y,1.64,co,.72)
                a.mark(m,y,1.89 if k!=2 else 2.23,co,'os^'[k],'white'if k==2 else co,.84)
d.rule(1,yplot(4.3),303,yplot(4.3),'rule',.57)
with d.axes('identified',327,37,103,19.5*8.4,(0,20),(.1,8.5))as a:
    a.frame([0,10,20],[],grid='x')
    a.rule(0,4.3,20,4.3,'rule',.57)
    for i,(_,f,t) in enumerate(sets):
        data=[p[4:6]for p in raw if p[:3]==[f,t,.15]]
        assert len(data)==20 and all(not h==1 or a==1 for a,h in data)
        totals=[sum(v[j]==1 for v in data)for j in(0,1)]
        y=ys[i]
        for j,n in enumerate(totals):
            if not n:continue
            a.box(0,y-.204,n,y+.204,'hint'if j else'wash','ink',.72)
        a.label(20,y,'$%d$'%totals[0],'center','s',dx=12)
        a.label(20,y,'$%d$'%totals[1],'center','bs','hint',dx=29)
d.label(443,34,'$A$','east','s')
d.label(464,34,'$H_1$','east','s','hint')
d.write()
