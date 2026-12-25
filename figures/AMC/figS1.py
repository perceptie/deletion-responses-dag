"""Count the gap while conditioning on the two retained boundary labels."""
from paths import *
d=Board(124,texwidth(468))
d.head(.6,9,r'(a)  Fixed boundary labels')
d.head(193,9,'(b)  Retain or delete')
d.head(361,9,'(c)  Counts')
d.box(38,29,149,101,'light')
fork(d,45,71,97,False,False,False)
for x,u,s in [(4,45,'sigma'),(142,181,'tau')]:
    edge(d,(x,71),(u,71),'ink',1,.39)
    d.label(x+.38*(u-x),62,'$\\'+s+'$')
vertex(d,(4,71),True);vertex(d,(181,71),True)
d.label(94,112,r'Four paths from $u$ to $v$')
for x,n in [(45,'u'),(142,'v')]:d.label(x,82,'$'+n+'$')
d.rule(194,22,210,22,'ink',.9)
d.label(215,22,'Retain','west','s')
d.rule(259,22,275,22,'hint',1,dash)
d.label(280,22,r'Delete $\alpha$','west','s','hint')
paths=['st','sat','sat','sat']
assert tally(paths)['st']==(1,3) and tally(paths)['sat']==(3,0)
for i,s in enumerate(paths):
    y=41+23*i
    d.label(214,y,r'$\sigma\tau$'if not i else r'$\sigma\alpha\tau$')
    for g in ([0]if not i else [0,1]):
        Y=(47 if not i else 92)+[0,-6.5,0,6.5][i]if not g else 47+6.5*(i-1)
        if not i:Y=40.5
        col='hint'if g else'ink'
        d.put(r'\draw['+style(col,.89 if g else .78, opt(arrow,dash if g else ''))+'] '+coord(230,y)+' .. controls '+coord(268,y)+' and '+coord(270,Y)+' .. '+coord(305,Y)+';')
for y,txt,value in [(47,r'$\sigma\tau$',r'$1+3z$'),(92,r'$\sigma\alpha\tau$',r'$3$')]:
    d.label(326,y,txt)
    d.rule(345,y,359,y,'muted',.66,arrow)
    d.label(378,y,'$(1,3)$' if y==47 else'$(3,0)$')
    d.label(436,y,value)
d.label(379,22,'$(a_0,a_1)$','center','s','muted')
d.label(436,22,'$a_0+a_1z$','center','s','muted')
d.write()
