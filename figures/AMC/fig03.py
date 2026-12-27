"""Time-ratio distribution and exact state growth have different input families."""
from plates import *
from math import log2 as lg
from statistics import median,quantiles
w=texwidth(468);d=Board(183,w)
raw=json.loads(Path('data/runtime.json').read_text())
d.head(1,9,'(a)  TTSP, one deletion')
d.head(213,9,'(b)  Subset sum, two deletions')
d.label(2,27,r'$V$','base west')
d.label(115,27,'Paired kernel time ratio','base','','muted')
d.label(214,27,'Stages','base west','s')
d.label(280,27,'Exact runs','base','s')
d.label(394,27,'Peak states on completion','base','s')
M=raw['ttsp']
with d.axes('time',30,35,168,112,(0,5.18),(.5,8.5))as a:
    a.frame([(i,str(2**i))for i in range(6)],[(8-i,f'{32*2**i:,}')for i in range(8)],grid='x')
    for i in range(8):
        r=sorted(float(t)/float(u)for V,j,t,u in M if V==32*2**i)
        assert len(r)==30 and min(r)>1
        p,l,m,h,q=map(lg,[r[0],*quantiles(r,n=4,method='inclusive'),r[-1]])
        y=8-i
        a.rule(p,y,q,y,'muted',.9,data=True)
        for x in (p,q):a.cap(x,y,2.1,'muted',.76)
        a.box(l,y-.255,h,y+.255,'wash','hint',.74)
        a.rule(m,y-.26,m,y+.26,'ink',1.55,data=True)
        if i in (0,7):
            a.label(q if not i else p,y,r'$%.2f\times$'%median(r),'west'if not i else'east','','hint',dx=5 if not i else -5,ex='fill=white,inner xsep=1bp')
d.label(115,173,r'Exact / SP, 30 pairs per size')
d.rule(206,19,206,179,'rule',.4)
stages=(4,6,8,10,12,14,16,20)
get=lambda n,m:[v for k,i,z,v in raw['subset']if (k,z)==(n,m)]
with d.axes('runs',252,35,44,112,(0,10),(.5,8.5))as a:
    for i,n in enumerate(stages):
        y=8-i
        z=get(n,'Exact')
        assert len(z)==10
        k=sum(x is not None for x in z)
        a.label(0,y,n,'east',dx=-19)
        a.box(0,y-.2,10,y+.2,'white','rule',.56,data=False)
        if k:a.box(0,y-.2,k,y+.2,'hint')
        a.label(10,y,str(k)+'/10','west','s','ink',dx=5)
with d.axes('states',337,35,115,112,(1.45,14.56),(.5,8.5))as a:
    a.frame([(i,'$2^{%d}$'%i)for i in (2,5,8,11,14)],[],grid='x',sides='b')
    for i,n in enumerate(stages):
        y=8-i
        values={v for v in get(n,'Exact')if v is not None}
        if values:
            assert values=={2**n+1}
            peak=lg(next(iter(values)))
            a.rule(2,y,peak,y,'hint',.74,data=True)
            a.mark(peak,y,2.32,'hint')
        approx=[]
        for method in ('FPTAS(0.1)','FPTAS(0.05)'):
            v=get(n,method);assert len(v)==10 and len(set(v))==1
            approx.append(v[0])
        first,second=approx
        if first==second:
            a.mark(lg(second),y,4.22,'ink','d','white',.84)
            a.mark(lg(first),y,1.12,'ink','s','ink',.38)
        else:
            assert n==4 and approx==[4,5]
            a.mark(lg(second),y,1.47,'ink','d','white',.63)
            a.mark(lg(first),y,.91,'ink','s','ink',.35)
for x,m,c,text in [(222,'o','hint','Exact'),(287,'s','ink',r'$\varepsilon=0.10$'),(374,'d','ink',r'$\varepsilon=0.05$')]:
    d.mark(x,173,3.29 if m=='d' else 1.58 if m=='s' else 2.3,c,m,'white'if m=='d'else c,.77)
    d.label(x+7,173,text,'west')
d.write()
