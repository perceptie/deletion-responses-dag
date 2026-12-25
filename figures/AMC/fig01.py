"""Enumerate every route and every record with at most one lost label."""
from plates import *
from collections import Counter,defaultdict
from fractions import Fraction as F
from itertools import product
bundles=[(('a',''),('b','','')),(('a','g'),('','',''))]
exits=('d','')
def matching(paths):
    z=defaultdict(Counter)
    for m in paths:
        z[m][0]+=1
        for j in range(len(m)):z[m[:j]+m[j+1:]][1]+=1
    return z
def response(z,x):return max(k[0]*x+k[1]for k in z.values())
def analytic(i,x):return max(6,3*x)if i else 2*x+3
for i,pair in enumerate(bundles):
    words=[''.join(u)for u in product(*pair)]
    assert words==(['ab','a','a','b','',''],['a','a','a','g','g','g'])[i]
    z=matching(words)
    assert sum(z[''].values())==response(z,1)==[5,6][i]
    zz=matching([s+l for s,l in product(words,exits)])
    assert sum(zz[''].values())==response(z,2)==response(zz,1)==[7,6][i]
    for x in (1,F(3,2),2,3,4):
        assert response(z,x)==analytic(i,x)
# The same two terminal coordinates appear in each network and in its trace expansion.
w=texwidth(468);d=Board(157,w)
d.head(.5,10.4,'(a)  Moving one sensor')
d.head(169,10.4,r'(b)  Paths matching $\varepsilon$')
d.head(309,10.4,'(c)  One-loss response')
d.box(103,18,157,150,'light')
d.label(130,25,r'Fork $S$','center','bs','hint')
for i,y in enumerate([54,123]):
    xs=(17,62,108,152)
    d.label(.8,y,('$P$','$Q$')[i],'west','b')
    for n,arms in enumerate([(-1,1),(-1,0,1),(-1,1)]):
        x,z=xs[n:n+2]
        for j,k in enumerate(arms):
            mid=((x+z)/2,y+15.8*k)
            label=(bundles[i][n] if n<2 else exits)[j]
            swap=label in ('b','g')
            col='hint'if swap else'ink'if label else'muted'
            d.line([(x,y),mid],col,1.2 if swap else .8 if label else .6)
            d.line([mid,(z,y)],'muted',.6)
            d.line([mid,(.39*mid[0]+.61*z,.39*mid[1]+.61*y)],'muted',.6,arrow)
            if label:
                import math
                vx,vy=mid[0]-x,mid[1]-y
                a,b=x+vx*.55,y+vy*.55
                dx,dy=vy*3.3/math.hypot(vx,vy),-vx*3.3/math.hypot(vx,vy)
                d.rule(a-dx,b-dy,a+dx,b+dy,col,2.55 if swap else 1.9)
                d.label(a-4,b+k*9,'$\\'+dict(a='alpha',b='beta',d='delta',g='gamma')[label]+'$','center','b',col)
            d.mark(*mid,1.8,'ink','o','white',.73)
    for j,x in enumerate(xs):
        d.mark(x,y,2.1,'ink')
        if j!=1:d.label(x,y+11,[r'$s$','',r'$t$',r"$t'$"][j])
# Fan-outs are drawn once per eligible prefix, including both silent paths.
x0,x1,x2=209,229,263
d.label(x0,20,r'$t$')
d.label(x2,20,r"$t'$")
for i,words in enumerate([['','','a','a','b'],['a']*3+['g']*3]):
    y=[54,123][i]
    R=[y+(k-(len(words)+words.count('')-1)*.5)*6.65 for k in range(len(words)+words.count(''))]
    if i:R=[v+(-1.65 if k<3 else 1.65) for k,v in enumerate(R)]
    L=R if i else [(R[0]+R[1])/2,(R[2]+R[3])/2,*R[4:]]
    d.label(174,y,('$P$','$Q$')[i],'west','b')
    head=0
    for k,word in enumerate(words):
        a=L[k];dest=R[head:head+1+(not word)];head+=len(dest)
        col='ink'if word else'hint'
        d.rule(x0,a,x1,a,col,1.04 if not word else.62)
        for b in dest:
            d.put(r'\draw['+col+',line width='+('1.04' if not word else'.62')+'bp] '+coord(x1,a)+' .. controls '+coord(x1+10,a)+' and '+coord(x2-15,b)+' .. '+coord(x2,b)+';')
            d.mark(x2,b,1.45,col,'o','white' if word else col,.78)
        d.mark(x0,a,1.52,col,'o','white' if word else col,.78)
    assert head==[7,6][i]
    for label in dict.fromkeys(words):
        loc=[u for u,m in zip(L,words)if m==label]
        glyph={'':r'\varepsilon','a':r'\alpha','b':r'\beta','g':r'\gamma'}[label]
        d.label(199,.5*(min(loc)+max(loc)),'$'+glyph+'$','east','','ink'if label else'hint')
        if len(loc)>1:
            d.line([(201,min(loc)),(203,min(loc)),(203,max(loc)),(201,max(loc))],'muted',.5)
    d.label(272,y,(r'$5\to7$',r'$6\to6$')[i],'west','b','hint'if not i else'ink')

# Responses are piecewise linear, including the kink of Q at 2.
with d.axes('response',327,23,128,108,(1,4),(4,12))as a:
    a.frame([1,(1.5,r'$3/2$'),2,3,4],[5,6,7,9,12],grid='')
    for left,right in [(1,1.5),(1.5,2),(2,3),(3,4)]:
        a.line([(left,analytic(0,left)),(right,analytic(0,right)),(right,analytic(1,right)),(left,analytic(1,left)),(left,analytic(0,left))],'',.3,'fill='+('wash'if left in (1.5,2)else'black!10'),False)
    for x in [1.5,2,3]:a.rule(x,4,x,max(analytic(i,x)for i in (0,1)),'rule',.54,dot if x!=2 else dash)
    a.line([(1,5),(4,11)],'hint',1.3)
    a.line([(1,6),(2,6),(4,12)],'ink',1.2,dash)
    for x in (1,2):
        a.mark(x,analytic(0,x),2,'hint','o','hint',.55)
        a.mark(x,analytic(1,x),2.2,'ink','s','white',.95)
    a.label(1,5,'$t$','west','b',dx=6,dy=2.5)
    a.label(2,7,"$t'$",'east','b',dx=-5,dy=-6)
    a.label(1.18,11.4,r'$P:\ 2x+3$','west','','hint')
    a.label(1.18,10.4,r'$Q:\ \max(6,3x)$','west')
    a.label(4,11,'$P$','west','b','hint',dx=3)
    a.label(4,12,'$Q$','west','b','ink',dx=3)
d.label(391,151.5,r'Weight of exact matches $x$')
d.write()
