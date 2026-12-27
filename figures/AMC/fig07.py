"""Keep the sensor identities fixed while two pairs move to the last bundle."""
from paths import *
from itertools import product
w=texwidth(468);d=Board(169,w)
lengths=[(3,4),(4,4),(2,2,1)]
assignments=[(('12','34'),('56','78'),('','','')),(('12',''),('56',''),('34','78',''))]
d.head(.7,10,'(a)  Eight sensors')
d.head(299,10,'(b)  Three continuations')
for x,text,c in [(111,'Fixed sensor','ink'),(198,'Moved sensor','hint')]:
    d.rule(x-7,7,x+7,7,c,1.04)
    d.rule(x,3.8,x,10.2,c,2.15)
    d.label(x+11,7,text,'west','s',c)
d.label(442,10,'$H_1$','base','b')
xs=[52,135,218,282]
d.box(214,17,286,163,'light')
for i,label in enumerate(['6/12','6/12','4/12']):
    d.label((xs[i]+xs[i+1])/2,23,'$'+label+'$')
d.rule(291,17,291,163,'rule',.53)
for row,tag in enumerate(assignments):
    y=[59,129][row]
    words=[''.join(z)for z in product(*tag)]
    assert sorted(''.join(map(''.join,tag)))==list('12345678')
    assert sum(map(sum,lengths))==20 and len(words)==12
    worst=max(sum(v)for v in tally(words).values());assert worst==(3,1)[row]
    d.label(.9,y,['Priority','Correcting'][row],'west','b')
    for i,arms in enumerate(lengths):
        c='ink'
        for j,n in enumerate(arms):
            h=(-14,14)[j]if i!=2 else(-19,19,0)[j]
            xx,zz=xs[i:i+2]
            P=[(xx,y)]+[(xx+(zz-xx)*k/n,y+h) for k in range(1,n)]+[(zz,y)]
            word=tag[i][j]
            moved=word in ('34','78')
            col='hint'if moved else'ink'if word else'muted'
            for k,(a,b)in enumerate(zip(P,P[1:])):
                on=k<len(word)
                edge(d,a,b,col if on else'muted',1.04 if on else .64,.415 if on else 0,arr=(k==n-1 and n!=2)or n==1)
                if on:
                    x0=.585*a[0]+.415*b[0]
                    y0=.585*a[1]+.415*b[1]
                    dx=0 if a[1]==b[1] else (-2.7 if k==0 else 2.7)
                    d.label(x0+dx,y0+(-9.5 if h<0 else 9.5),word[k],'center','bs',col)
            for p in P[1:-1]:vertex(d,p)
    for x in xs:vertex(d,(x,y),True)
    for j,u in enumerate(('Upper','Lower','Direct')):
        Y=y+16*(j-1)
        d.label(300,Y,u,'west','s','muted')
        d.label(361,Y,r'$1\,2\,5\,6$')
        d.label(398,Y,('$'+r'\,'.join(tag[2][j])+'$') if tag[2][j] else r'$\varepsilon$','center','b','hint' if tag[2][j]else'muted')
    d.label(361,y-29,'Prefix','center','s','muted')
    d.label(398,y-29,'Suffix','center','s','muted')
    for j in range(1 if row==0 else 3):
        v=y if row==0 else y+16*(j-1);h=21 if row==0 else 5
        d.line([(415,v-h),(419,v-h),(419,v+h),(415,v+h)],'hint'if not row else'ink',.97)
    d.label(442,y,worst,'center','h','hint'if not row else'ink')
d.write()
