"""Rates per vertex plus edge. Keep the strict TTSP comparison separate from certified lower bounds."""
from plates import *
from math import log2
from decimal import Decimal as D, ROUND_CEILING, ROUND_FLOOR
d=Board(158,texwidth(468))
gamma=log2(5)/11;full=log2(5)/10
cert={}
for k,h,t,r,a in json.loads(Path('data/rates.json').read_text()):
    v=2*D(h)/(90+2*D(t)+2*D(r))
    assert abs(v-D(a))<D('1e-25')
    cert[k]=int(v*10**10)*1e-10
upper=.42170436;mid=gamma*2
# Conservative five-place text only. The endpoints below use the original precision.
hi=D(str(upper)).quantize(D('0.00001'),rounding=ROUND_CEILING)
lo=D(str(cert[8])).quantize(D('0.00001'),rounding=ROUND_FLOOR)
assert float(hi)>=upper and float(lo)<=cert[8] and float(hi)<mid<float(lo)
assert (2-.0022)*gamma<upper<mid<cert[8]<cert[10]<2*full
d.head(.8,10.5,'(a)  Path rate')
d.head(150,10.5,'(b)  Prefix capacity')
d.head(313,10.5,r'(c)  Near $2\gamma_{\mathcal S}$')
names=['TTSP','Planar',r'$\mathrm{tw}\le8$',r'$\mathrm{tw}\le10$','DAG']
for i,s in enumerate(names):d.label(.9,32+19*i,s,'west')
def bound(a,x,y,right,co,length):
    a.cap(x,y,3.38,co,1.4)
    a.rule(x,y,x+length*(1 if right else-1),y,co,1.04,arrow)
with d.axes('path_rate',48,22.5,85,95,(.205,.236),(.5,5.5))as a:
    a.frame([.21,.22,.23],[],grid='',sides='b')
    for i in range(5):
        a.rule(.205,5-i,.236,5-i,'black!22',.5)
        a.mark(full if i else gamma,5-i,3.04,'ink','d')
    a.label(gamma,5,'$\\gamma_{\\mathcal S}$','west',dx=7,ex='fill=white')
with d.axes('prefix',151,22.5,139,95,(.31,.48),(.5,5.5))as a:
    a.frame([.32,.36,.40,.44,.48],[],grid='',sides='b')
    a.box(.4214,.5,.4234,5.5,'wash','gold',.4,data=False)
    for i in range(5):
        a.rule(.31,5-i,.48,5-i,'black!22',.5)
        if i==4:a.mark(2*full,1,3.1,'ink','d')
        else:bound(a,[.3289303997,.3825422658,cert[8],cert[10]][i],5-i,True,'ink',.022)
    bound(a,upper,5,False,'hint',.022)
d.rule(302,15,302,153,'rule',.48)
with d.axes('detail',315,22.5,145,95,(.4214,.4234),(0,3))as a:
    a.frame([.4215,.4225,.423],[],grid='',sides='b')
    a.box(upper,0,cert[8],3,'light',data=False)
    a.rule(mid,.1,mid,2.97,'muted',.78,dash)
    bound(a,upper,2.57,False,'hint',.00027)
    a.mark(mid,1.5,3.1,'ink','d')
    bound(a,cert[8],.55,True,'ink',.00029)
    a.label(upper,2.57,r'TTSP $<%s$'%hi,'west','s','hint',dx=6.2,ex='fill=light,inner ysep=1.2bp')
    a.label(mid,1.5,r'$2\gamma_{\mathcal S}\approx %.5f$'%mid,'west','s',dx=6)
    a.label(cert[8],.55,r'$\mathrm{tw}\le8$: $\ge%s$'%lo,'east','s',dx=-6.2,ex='fill=light,inner ysep=1.2bp')
d.label(141,10.5,r'Bits per unit of $V+E$','base east','s','muted')
d.mark(10,146,3.08,'ink','d')
d.label(18,146,'Exact rate','west')
for x,side,c,text in [(90,1,'ink','Lower bound'),(208,-1,'hint','Upper bound')]:
    d.rule(x,142.6,x,149.4,c,1.4)
    d.rule(x,146,x+side*17,146,c,1.04,arrow)
    d.label(x+(23 if side>0 else 7),146,text,'west','',c)
d.label(386,147,r'$\gamma_{\mathcal S}=(\log_2 5)/11$')
d.write()
