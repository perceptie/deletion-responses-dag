"""Exact finite norm certificate for all indegrees and all periods; no floating comparisons."""
import json
from itertools import accumulate
from fractions import Fraction
from capacity import dag_paths


def transform(f,d):
    a,c=f
    return (tuple((a[j+1] if j+1<len(a) else 0)+(a[0] if j<d else 0)
                  for j in range(max(len(a)-1,d))),c+d+1)


def dominates(f,g):
    a,c=f
    b,k=g
    x=y=0
    for i in range(max(len(a),len(b))):
        x+=a[i] if i<len(a) else 0
        y+=b[i] if i<len(b) else 0
        if x**10 * 5**k < y**10 * 5**c:
            return False
    return True


def closure():
    fs=[((2,1),0)]
    while True:
        old=fs.copy()
        for f in old:
            for d in range(1,40):
                v=transform(f,d)
                if any(dominates(s,v) for s in fs):continue
                fs=[s for s in fs if not dominates(v,s)]+[v]
        if old==fs:break
    assert ((2,1),0) in fs
    # For d>=40 every transformed row sum is <=(3d+6)/r^(d+1)<=2.
    assert all(a[0]**10<=3**10*5**c and sum(a)**10<=6**10*5**c for a,c in fs)
    assert (3*40+6)**10<=2**10*5**41 and (3*41+6)**10<=5*(3*40+6)**10
    witness=[[next(j for j,h in enumerate(fs) if dominates(h,transform(f,d)))
                    for d in range(1,40)] for f in fs]
    return fs,witness


def low_bound(B):
    highest=1
    word=(1,)
    for init in [(1,), (1,2),(1,2,3)]:
        for pattern in [(2,),(2,2,3),(3,2,2),(2,3,2),(3,)]:
            for end in [(),(1,),(2,),(3,),(4,), (2,3),(1,3),(2,4)]:
                for t in range(B//3+1):
                    prefix=init+tuple(pattern[i%len(pattern)] for i in range(t))+end
                    if sum(d+1 for d in prefix)+1>B or any(d>i+1 for i,d in enumerate(prefix)):continue
                    state=[1]
                    for d in prefix:state.append(sum(state[-d:]))
                    if state[-1]>highest:highest,word=state[-1],prefix
    return highest,word


def all_cap(B,fs):
    best,word=low_bound(B)
    visits=0
    # For a putative integer result >=best+1, the norm at the end must
    # dominate h0*(best+1) for each row h with first coefficient h0.
    ah,ch=max(((a[0],c) for a,c in fs),key=lambda z:Fraction(z[0]**10,5**z[1]))
    def feasible(x,left):
        lower=(ah*(best+1))**10
        for a,c in fs:
            dot=sum(i*j for i,j in zip(a,reversed(x)))
            if dot**10*5**(left+ch)>=lower*5**c:return True
        return False
    def walk(x,path,left):
        nonlocal best,word,visits
        visits+=1
        if x[-1]>best:
            best,word=x[-1],path
        if left<2 or not feasible(x,left):return
        for d in [2,3,1,*range(4,min(len(x),left-1)+1)]:
            if d<=len(x) and d+1<=left:
                walk(x+[sum(x[-d:])],path+(d,),left-d-1)
    walk([1],(),B-1)
    return dict(M=best,indegrees=word,visits=visits)


if __name__=="__main__":
    fs,cert=closure()
    data={b:all_cap(b,fs) for b in range(3,61)}
    small,_=dag_paths(28)
    for b in range(3,29):
        assert data[b]["M"]==max(p for p,path in small[:b+1])
    with open("extremal.json","w") as f:
        json.dump(dict(rows=fs,dominators_d_1_to_39=cert,all_budget=data),f)
