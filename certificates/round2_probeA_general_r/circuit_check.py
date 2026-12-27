"""Independent no-bound tuples for b<=4 and constructive solver-from-zero replays up to b=9."""
import itertools
import json
import os
from pathlib import Path
import subprocess
from graphs import topology,oracle


def unpruned(last=4):
    maximum=[0]*(last+1)
    counts=[0]*(last+1)
    def visit(states):
        step=len(states)
        outputs=set()
        for i,(u,anc_u) in enumerate(states):
            for v,anc_v in states[i:]:
                for x,y in itertools.product(range(4),repeat=2):
                    if x==y==0 and anc_u&anc_v:continue
                    anc=(1<<step)|(anc_u if x==0 else 0)|(anc_v if y==0 else 0)
                    coef=tuple((u[j-x] if j>=x else 0)+(v[j-y] if j>=y else 0) for j in range(4))
                    outputs.add((coef,anc))
        counts[step]+=len(outputs)
        for coef,anc in outputs:
            if coef[0]:maximum[step]=max(maximum[step],coef[3])
            if step<last:visit(states+[(coef,anc)])
    visit([((1,0,0,0),1)])
    return dict(maximum=maximum[1:],distinct_extensions_per_prefix_summed=counts[1:])


def replay(wiring):
    n=len(wiring)+1;edges=[]
    for i,(a,b,x,y) in enumerate(wiring,1):
        for u,d in ((a,x),(b,y)):
            k=max(1,d-1)
            path=[u]+list(range(n,n+k))+[i];n+=k
            edges.extend((s,t,int(j<d)) for j,(s,t) in enumerate(zip(path,path[1:])))
    es=topology(n,edges)
    words=oracle(n,es,3)
    assert max(a[0] for a in words.values())==1 and words[()][0]==1
    return dict(V=n,E=len(es),b=len(es)-n+1,empty=words[()],edges=es)


def main():
    independent=unpruned();rows=[]
    for b in range(1,10):
        ref=json.loads(Path(f'full_{b}.json').read_text())['max']
        ans=json.loads(subprocess.check_output(['./full_circuit',str(b),'0'],text=True))
        physical=replay(ans['improving_witness'])
        assert ans['max']==ref==physical['empty'][3] and physical['b']==b
        if b<=4:assert independent['maximum'][b-1]==ref
        rows.append(dict(solver=ans,literal=physical))
    Path('circuit_check.json').write_text(json.dumps(dict(unpruned=independent,from_zero=rows),indent=2)+'\n')


if __name__=='__main__':main()
