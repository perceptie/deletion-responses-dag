"""Guarded silent completions and a separate graph with reusable suffixes."""
from paths import *
w=texwidth(468);d=Board(137,w)
d.head(.6,10,'(a)  One guard')
d.head(152,10,'(b)  Two guards')
d.head(312,10,'(c)  Shared suffixes')
d.rule(233,1.8,233,12.4,'hint',1,dash)
d.rule(229.5,10.7,236.5,3.6,'hint',1.1)
d.label(241,7,'Deleted guard','west','s','hint')
for j,start in enumerate([0,152]):
    for t,n in enumerate([3,4]):
        r=2*t+1
        yc=43+t*49;mark='os'[t]
        l=start+8;g=start+37;h=start+70;e=start+98
        y1=yc-3.76*(n-1);y2=yc+3.76*(n-1)
        for i in range(n):
            y=y1+i*7.52
            v=y if j else 43+(3*t+i)*7.52
            d.mark(l,y,1.89,'ink',mark)
            d.rule(l+5,y,g-4,y,'muted',.69)
            d.put(r'\draw['+style('ink',.71,'')+'] '+coord(g+4,y)+' .. controls '+coord(g+24,y)+' and '+coord(e-18,v)+' .. '+coord(e-3.5,v)+';')
            d.mark(e,v,1.96,'ink',mark)
        d.rule(g,y1-3.5,g,y2+3.5,'hint',1,dash)
        d.label(g,y1-12,'$g_%s$'%(t+1),'center','','hint')
        d.rule(g-3.45,y1+3.5,g+3.45,y1-3.5,'hint',1)
        if j:
            d.rule(h,y1-3.5,h,y2+3.5,'ink',1.37)
            d.label(h,y1-12,'$h_%s$'%(t+1))
            d.line([(e+7,y1-3.8),(e+12,y1-3.8),(e+12,y2+3.8),(e+7,y2+3.8)],'ink',.84)
            d.label(e+18,yc,'$h_%s$'%(t+1),'west')
    if not j:
        d.line([(105,39),(110,39),(110,92),(105,92)],'hint',1.16)
        d.label(117,65,r'$\varepsilon$','west','b','hint')
    d.label(start+66,128,r'$7>F(1)=6$'if not j else'$3,4\\le F(1)$','center','b','hint'if not j else'ink')
d.rule(299,15,299,133,'rule',.53)
w0,u,v,t=(315,81),(365,81),(410,57),(460,81)
d.box(354,41,465,98,'light')
arch(d,w0,t,53)
for a,b in [(w0,u),(u,v),(v,t),(u,t)]:edge(d,a,b,'ink'if a==w0 else'hint',1 if a!=w0 else.78)
for p,n in zip((w0,u,v,t),'wuvt'):
    vertex(d,p,n in 'wt')
    d.label(p[0],p[1]+(-9.5 if n=='v'else 10.5),'$'+n+'$')
d.label(392,111,r'$N(u)=2$','center','b','hint')
d.label(392,128,r'$N(w)=1+N(u)=3$')
d.write()
