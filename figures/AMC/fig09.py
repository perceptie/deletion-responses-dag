"""Read ratios as reduced fractions. Classify at one exactly before mapping to a log scale."""
from plates import *
from fractions import Fraction as F
from math import log2
raw=json.loads(Path('data/intervals.json').read_text())
def events(S):return sum(l<1<u for l,u,h,w in S),sum(h<1<w for l,u,h,w in S)
assert events([list(map(F,r[4:]))for r in raw])==(67,19)
import csv
def records(fname):
    with Path('data',fname).open(encoding='utf8',newline='') as t:
        return {(z['family'],int(z['V']),float(z['eta']),int(z['rep'])):z for z in csv.DictReader(t) if z.get('r','2')=='2'}
limits,pairs=records('continuations.csv'),records('pairs.csv')
assert len(raw)==len(limits)==len(pairs)==720
switch,fork=set(),set()
for fam,size,eta,rep,*values in raw:
    idx=(fam,size,eta,rep)
    z,b=limits[idx],pairs[idx]
    L,U,h,w=[F(a) for a in values]
    assert [L,U,h,w]==[F(z['lower']),F(z['upper']),F(z['unextended']),F(b['weighted_priority'])/F(b['weighted_uniform'])]
    assert h==F(b['two_priority'])/F(b['two_uniform'])
    if h<1<w:switch.add(idx)
    if (h-1)*(F(z['fixed_fork'])-1)<0:fork.add(idx)
def displayed(c):return {x[2:] for x in c if x[:2]==('G1',132)}
assert len(switch)==19 and len(fork)==17 and len(displayed(fork))==11
assert displayed(switch)^displayed(fork)=={(0,11),(.30,3)}
specific=limits['G1',132,.30,3]
assert F(specific['fixed_fork'])==F(960,1109)<F(specific['single_upper'])==F(691718,751689)<1
w=texwidth(468);d=Board(274,w)
d.head(1,10,r'$6\times22$ grids, $r=2$')
d.label(109,10,r'$P/Q$','base')
for x,m,t,c in [(137,'o','$H_2$','ink'),(173,'^','$W_2$','hint')]:
    d.mark(x,7,2.26,c,m,'white' if m=='^'else c,.84);d.label(x+7,7,t,'west')
for x,c,t in [(210,'muted',r'Both strict orders ($L<1<U$)'),(369,'hint',r'$H_2$ vs.\ $W_2$ switch')]:
    if c=='muted':
        d.rule(x,1.7,x,12,c,2.18)
        for y in (1.7,12):d.rule(x-3.2,y,x+3.2,y,c,.75)
    else:
        d.rule(x-5,7,x+5,7,c,2.1)
    d.label(x+9,7,t,'west')
d.label(1,25,'Column','base west','s','muted')
for k in range(20):d.label(90+18.8*k,25,k+1,'base','bs'if k in [0,3,11]else's')
for i,eta in enumerate([0,.15,.30]):
    data=[list(map(F,r[4:]))for r in raw if r[:3]==['G1',132,eta]]
    revs,flips=events(data)
    assert (revs,flips)==[(16,5),(17,3),(17,5)][i]
    yy=34+68*i
    d.label(1,yy+10,r'(%s)  $\eta=%.2f$'%('abc'[i],eta),'base west','b')
    d.rule(4,yy+22,4,yy+32,'muted',2.16)
    for y in [yy+22,yy+32]:d.rule(1,y,7,y,'muted',.74)
    d.label(15,yy+27,str(revs)+'/20','west')
    d.rule(1,yy+43,9,yy+43,'hint',2.12)
    d.label(15,yy+43,str(flips)+'/20','west','b','hint')
    with d.axes('range'+str(i),80.6,yy,376,58,(.5,20.5),(-3.42,3.42))as a:
        for column in range(2,21,2):
            a.box(column-.5,-3.42,column+.5,3.42,'ink!6!white',data=False)
        a.frame([],[(u,s)for u,s in [(-2,'$1/4$'),(0,'1'),(2,'4')]],grid='y',sides='l')
        a.rule(.5,0,20.5,0,'ink',.6)
        for col,(lo,hi,h,v)in enumerate(data,1):
            low,high=map(log2,[lo,hi]);hit=lo<1<hi;flip=h<1<v
            a.rule(col,low,col,high,'muted',2.15 if hit else .95,''if hit else'dash pattern=on 1.7bp off 1.6bp',True)
            for end in(low,high):a.cap(col,end,2.05,'muted',.68,True)
            if flip:a.rule(col-.286,3.82,col+.286,3.82,'hint',2.04)
            a.mark(col-.18,log2(h),1.78,'ink','o',None,.45)
            a.mark(col+.18,log2(v),2.19,'hint','^','white',.94)
    if i==2:
        v4=data[3][3]
        assert v4==F(1153,1149)and data[3][2]<1
d.rule(1,236,w-1,236,'rule',.49)
d.label(1,252,'(c), column 4','base west','b')
d.label(1,266,r'$W_2(P)/W_2(Q)=1{,}153/1{,}149$','base west','','hint')
with d.axes('linear',192,243,256,13,(.99,1.01),(0,1))as a:
    a.frame([.99,1,1.01],[],grid='',sides='b')
    a.rule(1,0,1,.95,'muted',.71,dash)
    a.rule(1,.52,float(v4),.52,'hint',.94,data=True)
    a.mark(float(v4),.52,2.85,'hint','^','white',.94)
    a.label(.992,.56,'Linear scale','west','s','muted')
d.write()
