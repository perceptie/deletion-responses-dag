"""Medians on the full feasible lattice and all twenty trials at the two mixed cells."""
from plates import *
from math import log2, gcd
from fractions import Fraction as F
from statistics import median
from collections import defaultdict
cells=defaultdict(list)
for m,l,b,c in json.loads(Path('data/radix.json').read_text()):
    cells[m,l].append(F(b,c))
ms=sorted({m for m,l in cells});ls=sorted({l for m,l in cells})
assert (len(cells),len(ms),len(ls))==(60,7,10)
def limit(m):
    # Sum the first m-1 denominators, counting each reduced proper fraction.
    return sum([q for q in range(2,100)for p in range(1,q)if gcd(p,q)==1][:m-1])
assert all(((m,l)in cells)==(limit(m)<=2**l-2) for l in ls for m in ms)
d=Board(224,texwidth(468))
d.head(1,10,'(a)  Median budget ratio')
d.label(290,10,r'Radix / grouping','base east','s','muted')
d.head(313,10,'(b)  Ten draws in rank order')
d.label(.7,29,'$m$','base west')
d.label(164,24,r'Bit length $\ell$','base')
d.label(314,30,r'$m=8,\ \ell=12$','base west')
d.label(462,30,r'9 radix, 1 tie','base east','s','muted')
d.label(314,130,r'$m=32,\ \ell=32$','base west')
d.label(462,130,'1 radix, 9 grouping','base east','s','muted')
def tone(v):
    # Luminance is asymmetric, with sign labels and a median boundary as independent cues.
    strength=abs(v)/.6
    return ('ink' if v<0 else 'hint')+'!%.4f!white'%(8+min(strength,1)*(91 if v<0 else 65))
with d.axes('cells',27,44,266,136,(-.5,9.5),(-.5,6.5))as a:
    path=[]
    for i,m in enumerate(ms):
        y=6-i
        a.label(-.5,y,str(m),'east',dx=-6)
        for j,l in enumerate(ls):
            if i==0:a.label(j,6.5,str(l),'south','s',dy=-5)
            q=(m,l)
            if q not in cells:
                a.rule(j-.155,y-.19,j+.155,y+.19,'rule',.82);continue
            v=log2(median(cells[q]))
            color=tone(v)
            a.box(j-.49,y-.482,j+.49,y+.482,color)
            if q in [(8,12),(32,32)]:a.mark(j,y,4.39,'ink','s'if m==8 else'o','white',1.12)
        j=next((j for j,l in enumerate(ls) if (m,l)in cells and median(cells[m,l])>1),len(ls))
        path.extend([(j-.5,y+.5),(j-.5,y-.5)])
    a.line(path,'white',3, data=False)
    a.line(path,'ink',1.04,data=False)
for i,(m,l) in enumerate([(8,12),(32,32)]):
    base=40+100*i
    d.mark(307,base-13.3,3.15,'ink','o'if i else's','white',1)
    with d.axes('draws'+str(i),332,base,124,56,(.42,10.58),(-.135,.052))as a:
        a.frame([],[(-.10,'$-0.10$'),(0,'0'),(.05,'$0.05$')],grid='y',sides='l',ticks=1.8,sep=2)
        a.rule(.42,0,10.58,0,'muted',.78)
        for j,r in enumerate(sorted(cells[m,l])):
            x=j+1;h=log2(r)
            if h:a.box(x-.329,0,x+.329,h,'hint'if h>0 else'ink')
            else:a.mark(x,0,2.41,'ink','o','white',.93)

d.rule(300,37,300,182,'rule',.42)
for i in range(60):
    v=(i-29.5)/30
    d.box(28+i*4.4,190,28+(i+1)*4.4+.15,197,tone(v*.6))
for x,t in [(28,'$-0.6$'),(160,'$0$'),(292,'$+0.6$')]:
    d.label(x,205,t,'center','s')
d.label(57,217,r'Radix $<$ Group','center','s')
d.label(263,217,r'Group $<$ Radix','center','s','hint')
d.label(160,217,r'$\log_2(B_{\mathrm{radix}}/B_{\mathrm{group}})$','center','s')
d.label(388,211,r'$\log_2(B_{\rm radix}/B_{\rm group})$')
d.write()
