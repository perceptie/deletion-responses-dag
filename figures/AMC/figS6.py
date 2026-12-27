"""Paired clocks in the corridor. Normalise summary statistics, never individual observations."""
from plates import *
from statistics import quantiles,median
from decimal import Decimal
from math import log2
from collections import defaultdict
db={}
for f,n,m,rows in json.loads(Path('data/timing.json').read_text()):
    assert [r[0]for r in rows]==list(range(20))
    db[f,n,m]=[tuple(map(Decimal,r[1:])) for r in rows]
assert len(db)==54
K={}
for key,obs in db.items():
    a,b,c=quantiles([x[0]for x in obs],n=4,method='inclusive')
    assert b==median(x[0]for x in obs)
    K[key]=(a,b,c)
w=texwidth(468);d=Board(304,w)
d.head(.5,10.4,'Relative kernel time')
d.label(110,10.4,r'Quartiles and median','base west','s','muted')
d.box(208,3.4,224,11.4,'black!14')
d.rule(208,7.4,224,7.4,'ink',.85)
d.label(228,7.4,'Exact','west')
d.rule(271,7.4,286,7.4,'hint',1.2)
d.rule(279,3.25,279,11.55,'hint',1.1)
d.label(290,7.4,r'FPTAS $(0.10)$','west')
d.rule(370,7.4,386,7.4,'ink',.96,dash)
d.mark(378,7.4,1.8,'ink','s','white',.88)
d.label(391,7.4,'SP','west')
# Equal lengths represent equal differences in ratios in all four panels. Vertical ranges shift by 0.5.
for r in (1,2):
    for j,f in enumerate(['G1','G2']):
        exact='Exact'+str(r);appro='F'+str(r)+'_10'
        N=sorted({n for fam,n,_ in K if f==fam})
        assert N==[64,132 if not j else 128,256,512,1024,2048]
        x0=29+j*236;top=32+(r-1)*80
        X=list(map(log2,N))
        y0=.25 if r==1 else .75;y1=y0+1
        ytick=[.5,.75,1,1.25] if r==1 else [.75,1,1.25,1.5,1.75]
        title=['G1 grids','G2 corridors'][j]+r',\quad $r='+str(r)+'$'
        d.head(x0-27,top-8,'('+'abcd'[2*r-2+j]+r')\enspace '+title)
        with d.axes(f+'_'+str(r),x0,top,191,58,(5.89,11.11),(y0,y1))as a:
            a.frame([(x,(f'{v:,}' if r==2 else''))for x,v in zip(X,N)],ytick,grid='',ticks=1.85,sep=2.1)
            def stats(m):return [[float(v/K[f,n,exact][1])for v in K[f,n,m]]for n in N]
            E=stats(exact);A=stats(appro)
            for u in ytick:
                if u!=1 and u>y0:a.rule(5.89,u,11.11,u,'black!16',.34)
            low,high=([(x,v[i])for x,v in zip(X,E)]for i in (0,2))
            for x,v in zip(X,E):assert v[1]==1
            a.line(low+high[::-1]+low[:1],'black!23',.32,'fill=black!13')
            a.line([(x,1) for x in X],'ink',.95)
            def layer(m,Q):
                isSP=m=='SP';co='ink' if isSP else'hint'
                a.line([(x,v[1])for x,v in zip(X,Q)],co,1.04 if isSP else 1.26,dash if isSP else'')
                for x,(l,h,u)in zip(X,Q):
                    assert y0<l<h<u<y1
                    a.rule(x,l,x,u,co,.92,'',True)
                    for v in (l,u):a.cap(x,v,2,co,.72,True)
                    if isSP:a.mark(x,h,1.74,'ink','s','none',.8)
                    else:a.mark(x,h,1.48,'hint','o','hint',.4)
            layer(appro,A)
            if j==1 and r==1:layer('SP',stats('SP'))
            if r==1 and j==0:
                a.label(6.20,.67,'Reference at each size','west','s','muted')
                a.label(6.2,.45,r'Exact median $=1$','west','','ink')

d.label(242,192,r'Vertices $V$ (log scale)')
# The lower chart is linear; its opposite signs are not different horizontal offsets.
d.rule(.5,201,w-.5,201,'rule',.47)
d.head(.5,214,r'(e)\enspace G2 corridors at $V=2{,}048$, one deletion')
d.label(w-.7,214,'SP minus Exact (ms)','base east','b')
sp=db['G2',2048,'SP'];gen=db['G2',2048,'Exact1']
diff=[[float(x[j]-y[j])for j in (0,1)]for x,y in zip(sp,gen)]
assert all(-2.5<i<0<j<9 for i,j in diff)
with d.axes('clock',29,224,333,62,(-.6,19.6),(-3,9))as a:
    a.frame([(v,str(v)) for v in (0,4,8,12,16,19)],[-2,0,4,8],grid='')
    for y in (-2,4,8):a.rule(-.6,y,19.6,y,'black!18',.4)
    for k,(kernel,wall)in enumerate(diff):
        a.box(k-.253,0,k+.253,wall,'hint')
        a.box(k-.253,kernel,k+.253,0,'ink')
    a.rule(-.6,0,19.6,0,'ink',.53)
    a.label(8,diff[8][1],f'{diff[8][1]:.2f}','south','s','hint',dy=-2.3)
    a.label(17,diff[17][1],f'{diff[17][1]:.2f}','west','s','hint',dx=8,dy=1.3,ex='fill=white,inner sep=1bp')
d.label(372,295,'Replicate','west','s','muted')
d.box(373,230,380,237,'hint')
d.label(385,233.5,'Wall time','west','b','hint')
d.label(385,245,'SP slower in 20/20','west','s')
d.box(373,262,380,269,'ink')
d.label(385,265.5,'Kernel time','west','b')
d.label(385,277,'SP faster in 20/20','west','s')
d.write()
