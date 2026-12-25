"""Common directed networks and the exact one-loss count used in the examples."""
import math
from collections import defaultdict,Counter
from plates import *
def tally(words):
    pairs=defaultdict(Counter)
    for word in words:
        pairs[word][0]+=1
        for i in range(len(word)):pairs[word[:i]+word[i+1:]][1]+=1
    return {record:(v[0],v[1]) for record,v in pairs.items()}
def edge(d,a,b,c='ink',w=.79,tick=0,ex='',arr=True):
    x,y=a;u,v=b;L=math.dist(a,b)
    d.rule(x,y,u,v,c,w,ex)
    if tick:
        dx,dy=(v-y)*3.05/L,(x-u)*3.05/L
        t=x+(u-x)*tick;s=y+(v-y)*tick
        d.rule(t-dx,s-dy,t+dx,s+dy,c,2.15)
    if arr and L>=11:
        f=min(.75,1-3.95/L);h=f-5.3/L
        d.rule(x+h*(u-x),y+h*(v-y),x+f*(u-x),y+f*(v-y),c,w,arrow)
def vertex(d,p,end=False,c='ink'):
    d.mark(*p,2.12 if end else 1.83,c,'o',c if end else'white',.7)
def arch(d,p,q,h,c='muted',w=.8):
    a,b=p;x,y=q
    d.put(r'\draw['+style(c,w)+',-{Stealth[length=3.6bp,width=3.1bp]},shorten >=2.5bp] '+coord(*p)+' .. controls '+coord(a+4,b-1.333*h)+' and '+coord(x-4,y-1.333*h)+' .. '+coord(*q)+';')
def fork(d,x,y,w=83,pre=False,add=False,ends=True):
    a=(x,y);b=(x+.37*w,y);z=(x+w,y);s=(x-23,y)if pre else a
    arch(d,a,z,24)
    if add:
        m=(x+.65*w,y+26)
        edge(d,s,m,'hint',1.29);edge(d,m,z,'hint',1.29)
        vertex(d,m,False,'hint')
    if pre:
        edge(d,s,a,'ink',.94,.50)
        d.label(x-11.5,y-8,'$g$')
        vertex(d,s,True)
    edge(d,a,b,'ink',.98,.38)
    d.label(x+.135*w,y-8,r'$\alpha$')
    for dy in (-12,12):
        p=(x+.675*w,y+dy)
        edge(d,b,p,'muted',.69)
        edge(d,p,z,'muted',.69)
        vertex(d,p)
    edge(d,b,z,'muted',.69)
    vertex(d,a,ends and not pre);vertex(d,b);vertex(d,z,ends)
