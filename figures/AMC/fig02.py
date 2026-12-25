"""A common bypass changes the score of the empty record but not equally in both rows."""
from paths import *
w=texwidth(468);d=Board(145,w)
for x,t in [(1,'(a)  Original'),(138,'(b)  Silent bypass'),(268,'(c)  Record matches')]:
    d.head(x,9,t)
for iy,y in enumerate([50,115]):
    d.label(.8,y-31,['Without $g$','With $g$'][iy],'west','s','muted')
    for x,add in [(30,False),(164,True)]:
        fork(d,x,y,82,iy,add)
    paths=[('g' if iy else '')+item for item in ('','a','a','a')]
    before=tally(paths);paths+=[''];after=tally(paths)
    for x in [1,2,3,4]:assert max(x*a+b for a,b in before.values())==max(x+3,3*x)
    key='g' if iy else ''
    assert after[key]==((2,3),(1,3))[iy]
    assert max(a+b for a,b in after.values())==[5,4][iy]
    assert before['']==[(1,3),(0,1)][iy]and after['']==[(2,3),(1,1)][iy]
    d.label(268,y-19,r'$\varepsilon\!:\;(%s,%s)\ \to\ (%s,%s)$'%(*before[''],*after['']),'west','')
    d.label(w-8,y-19,'$H_1=%d$'%sum(after[key]),'east','b')
    for j,s in enumerate(paths):
        x=278+j*33
        d.label(x,y,('$'+(s.replace('a',r'\alpha')or r'\varepsilon')+'$'),'center','','hint'if j==4 else'ink')
    d.rule(393.5,y-6,393.5,y+6,'rule',.52)
    last=422 if not iy else 391
    d.line([(269,y+6),(269,y+10),(last-3,y+10),(last-3,y+6)],'hint',.88)
    d.label((269+last-3)/2,y+19,'Best record $'+('g'if iy else r'\varepsilon')+'$','center','','hint')
d.write()
