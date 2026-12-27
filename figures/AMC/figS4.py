"""At exactly r deletions, distinguish the two change points and show their order."""
from plates import *
from math import comb
from fractions import Fraction as F
def P(b,r):
    if b<0:return 0
    k,u=divmod(b,r)
    return (1+k)**(r-u)*(k+2)**u
d=Board(191,texwidth(468))
d.rule(1,7,16,7,'ink',1.17,dash)
d.label(21,7,'Bypass','west')
d.rule(79,7,94,7,'hint',1.19)
d.label(99,7,'Optional labels','west','','hint')
d.mark(209,7,2.46,'ink','s','white',.89)
d.label(217,7,'First switch to optional','west','s')
d.mark(339,7,2.84,'hint','d','hint',.8)
d.label(347,7,'First strict lead over 1','west','s')
d.label(10.7,84,r'Ratio to $H_0^{(r)}(b)$','center','s','ink','rotate=90')
for j,r in enumerate([2,3,4]):
    x=33+147*j
    vals=[(P(b-1,r),comb(b,r),P(b,r))for b in range(17)]
    switch=next(i for i,(p,q,t) in enumerate(vals)if p<q)
    lead=next(i for i,(p,q,t) in enumerate(vals)if max(p,q)>t)
    assert lead==7+j and switch==(5,6,8)[j]
    d.head(x-16,28,'(%s)  $r=%d$'%('abc'[j],r))
    d.label(x+123,28,r'$R\to '+('2','9/2','32/3')[j]+'$','base east','s','muted')
    with d.axes('order'+str(r),x,38,128,90,(-.5,16.5),(-.14,3.1))as a:
        a.frame([0,4,8,12,16],[0,1,2,3],grid='y')
        a.rule(-.5,1,16.5,1,'muted',.77)
        a.box(switch-.38,-.12,lead+.38,3.09,'light',data=False)
        a.rule(switch-.38,1,lead+.38,1,'muted',.77)
        for h in (0,1):
            series=[(i,float(F(z[h],z[2])))for i,z in enumerate(vals)]
            a.line(series,['ink','hint'][h],1.09,dash if not h else'')
        for i in (switch,lead):
            val=vals[i][1]/vals[i][2]
            a.mark(i,val,2.27 if i==switch else 2.76,'ink'if i==switch else'hint','s'if i==switch else'd','white'if i==switch else'hint',.95)
        y=vals[lead][1]/vals[lead][2];a.rule(lead,y+.17,lead-2.5,2.1,'hint',.66)
        a.label(lead-2.5,2.23,'$%d/%d$'%vals[lead][1:],'south','','hint')
    d.label(x+66,153,'Cycle rank $b$','center','s')
    for i,v in enumerate((switch,lead)):
        Y=167+14*i
        d.mark(x+17,Y,2.65,'ink'if not i else'hint','s'if not i else'd','white'if not i else'hint',.82)
        msg=['Switch at ','$R>1$ at '][i]
        d.label(x+24,Y,msg+'$b='+str(v)+'$','west','','ink'if not i else'hint')
d.write()
