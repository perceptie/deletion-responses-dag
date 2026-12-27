"""The fifth path carries no marked label. Check the support of both networks by enumeration."""
from paths import *
d=Board(128,texwidth(468))
d.head(.7,10.5,'(a)  Add a silent edge')
d.head(172,10.5,r'(b)  Routes matching $\varepsilon$')
d.head(329,10.5,'(c)  Response')
P=dict(zip('sabct',[(7,52),(39,97),(80,52),(117,52),(154,97)]))
silent=['sa','bc','ct']
sensors=['sb','sc','ac','at']
def allpaths(s,edges):
    if s=='t':return ['t']
    return [s+k for p,q in edges if p==s for k in allpaths(q,edges)]
traces=lambda path:''.join(chr(65+sensors.index(a+b)) for a,b in zip(path,path[1:]) if a+b in sensors)
ways=allpaths('s',silent+sensors+['ab'])
assert set(ways)==set(allpaths('s',silent+sensors))|{'sabct'}=={'sbct','sct','sact','sat','sabct'}
for plus in [False,True]:
    counts=tally([traces(t) for t in ways if plus or t!='sabct'])
    assert counts['']==(int(plus),4)
    assert all(max(a*x+b for a,b in counts.values())==(4+x if plus else max(4,x))for x in range(7))
for n in silent+sensors:
    a,b=map(P.get,n)
    if n=='sc':
        arch(d,a,b,29,'ink',.9)
        d.rule(62,19.7,62,26.3,'ink',2.2)
    else:edge(d,a,b,'ink',.9,.43 if n in sensors else 0)
a,b=P['a'],P['b'];edge(d,a,b,'hint',1.48,0,dash)
for n,(x,y)in P.items():
    vertex(d,P[n],n in 'st')
    dx,dy=dict(s=(-1,10),a=(-3,9),b=(0,-9),c=(5,-7),t=(1,9))[n]
    d.label(x+dx,y+dy,'$'+n+'$')
d.label(80,121,r'Cycle rank $3\rightarrow4$','center','s','muted')
at=dict(zip(P,[180,201,222,243,264]))
d.label(222,26,'Visited vertices','center','s','muted')
d.label(291,26,'Losses','center','s','muted')
d.box(172,104,312,120,'light')
for i,s in enumerate(['sbct','sct','sact','sat','sabct']):
    y=40+18*i;co='ink'if i<4 else'hint'
    for u,v in zip(s,s[1:]):
        x=at[u];z=at[v]
        d.rule(x,y,z,y,co,.81 if i<4 else 1.07,'dash pattern=on 2.1bp off 1.7bp' if u+v=='ab'else'')
        if u+v in sensors:
            # Crossbar sits inside the first traversed gap, never at a skipped vertex.
            tick=x+(at['a']-at['s'])/2
            d.rule(tick,y-3,tick,y+3,co,1.89)
    for n in s:
        # The letter identifies each visited vertex locally.
        d.label(at[n],y,'$'+n+'$','center','',co,'fill='+('light' if i==4 else 'white')+',inner xsep=1.1bp')
    d.label(291,y,len(traces(s)),'center','b',co)
with d.axes('support',342,22,115,78,(0,6),(2,10.5))as a:
    a.frame([0,1,2,3,4,5,6],[2,4,6,8,10])
    a.line([(0,4),(4,4),(6,6)],'ink',1.25)
    a.line([(0,4),(6,10)],'hint',1.24,dash)
    a.mark(4,4,1.84)
    a.label(2.35,4,'$\\max(4,x)$','south',dy=-4,ex='fill=white')
    a.label(2.25,6.6,'$x+4$','south','','hint',dy=-4,ex='fill=white')
d.label(399,121,'Weight $x$','center','s')
d.write()
