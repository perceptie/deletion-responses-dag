"""A joint budget--width trajectory instead of two unrelated orderings."""
from plates import *
from math import log2 as lg
from statistics import median
raw=json.loads(Path('data/width.json').read_text())
ms=[16,32,64,128]
w=texwidth(468);d=Board(188,w)
d.head(1,9,'(a)  Sharing across blocks')
d.head(251,9,'(b)  Specialized budgets')
d.label(250,27,r'Ratio to $s=1$ on the same target','base west')
d.label(.8,27,'Treewidth bound','base west')
for x,t,shape in [(111,'$s=1$','s'),(156,'$s=m$','d')]:
    d.mark(x,24.5,3.25 if shape=='d' else 2.43,'ink',shape,'white'if shape=='s' else'ink',.92)
    d.label(x+6,24.5,t,'west')
d.rule(194,24.5,208,24.5,'ink',.8,arrow);d.label(211,24.5,r'$2s$','west')
with d.axes('blocks',24,39,203,115,(lg(360),lg(155000)),(lg(2.3),lg(220)))as a:
    a.frame([(lg(i),s)for i,s in [(500,'500'),(2000,'2,000'),(10000,'10,000'),(100000,'100,000')]],[(lg(i),str(i))for i in (3,6,12,24,48,96,192)],grid='y')
    for j,m in enumerate(ms):
        t=[]
        for i in range(int(lg(m))+1):
            rec=[v[3:]for v in raw['general'] if v[:2]==[m,2**i]]
            assert len(rec)==10
            t.append(tuple(lg(median(k))for k in zip(*rec)))
        assert all(a[0]>b[0] and a[1]<b[1]for a,b in zip(t,t[1:]))
        c='hint' if m==128 else'ink'
        a.line(t,c,.94 if m!=128 else 1.23)
        s1,s2=max(zip(t,t[1:]),key=lambda p:(a.X(p[0][0])-a.X(p[1][0]))**2+(a.Y(p[0][1])-a.Y(p[1][1]))**2)
        a.line([s1,[.38*u+.62*v for u,v in zip(s1,s2)]],c,1.24 if m==128 else .94,'-{Stealth[length=5.1bp,width=4.9bp]}' if m==128 else arrow,False)
        for i,(x,y)in enumerate(t):
            a.mark(x,y,3.54 if i==len(t)-1 else 2.47 if i==0 else 1.64,c,'s' if i==0 else'd' if i==len(t)-1 else'o',c if i else 'white',.78)
        x,y=t[-1]
        a.label(x,y,'$m=%d$'%m,'west','s',c,dx=5.3,ex='fill=white,inner xsep=.42bp')
with d.axes('ratios',272,39,184,115,(3.8,7.2),(.16,1.27))as a:
    a.box(3.8,1,7.2,1.27,'light',data=False)
    a.frame([(lg(x),str(x))for x in ms],[.25,.5,.75,1,1.25],grid='y')
    a.rule(3.8,1,7.2,1,'muted',.75)
    for i,(f,lab,col,m,form,bg,r)in enumerate([('sha256','SHA-256','hint','^',dash,'hint',2.59),('zero','Zero','ink','o','','ink',2.03),('square','Square','ink','s','','white',3.58),('rotation','Rotation','hint','d',dash,'hint',1.91)]):
        curve=[(lg(s),b/c)for kind,s,b,c in sorted(raw['special'])if kind==f]
        assert len(curve)==4
        a.line(curve,col,.99,form)
        for t,v in curve:a.mark(t,v,r,col,m,bg,.74)
d.label(126,179,r'Median budget $V+E$')
d.label(456,27,r'Pieces $m$','base east')
for x,t,m,c in [(252,'Zero','o','ink'),(293,'Square','s','ink'),(345,'Rotation','d','hint'),(405,'SHA-256','^','hint')]:
    d.rule(x-7,179,x+7,179,c,.94,dash if c=='hint' else '')
    d.mark(x,179,2.8 if m!='o' else 2.12,c,m,'white'if m=='s' else c,.85)
    d.label(x+10,179,t,'west','s',c)
d.write()
