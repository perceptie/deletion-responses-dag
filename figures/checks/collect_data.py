"""Select rows by explicit experimental keys. Never round before grouping."""
import csv,json,io,math
from collections import defaultdict,Counter
from fractions import Fraction as F
from pathlib import PurePosixPath as Path
def collect(get,save):
    index={}
    for item in get('figures/inputs/INPUTS.sha256').decode().splitlines():
        h,path=item.split();path='figures/inputs/'+path.removeprefix('./')
        assert Path(path).stem not in index
        index[Path(path).stem]=(path,h)
    def rows(k):
        data=get(*index[k])
        return json.loads(data) if k=='bounded_verify' else csv.DictReader(io.StringIO(data.decode()))
    ttsp=defaultdict(dict);ss=[]
    for r in rows('v3a_sp_raw'):
        if r['family']=='TTSP':
            assert r['status']=='ok'
            t=(int(r['V']),int(r['replicate']),r['graph_sha256']);meth=r['method']
            assert meth not in ttsp[t]
            ttsp[t][meth]=r['kernel_ms']
    assert len(ttsp)==240
    for r in rows('v3b_r2_raw'):
        if r['family']=='SUBSET-SUM':
            assert r['status']=='ok' or (r['status']=='timeout' and r['method']=='Exact')
            ss.append([int(r['parameter']),int(r['replicate']),r['method'],int(r['peak_states']) if r['status']=='ok' else None])
    assert len(ss)==240 and len({tuple(s[:3]) for s in ss})==240
    save('runtime',dict(ttsp=[[v,i,j['EnvDP-Exact'],j['SP-EnvDP']] for (v,i,h),j in sorted(ttsp.items())],subset=ss))
    cost=[];special=[]
    for r in rows('v3c_tw_random_raw'):
        m,s,n,b,t,v,e=[int(r[k])for k in ('m','s','seed','B','tw_ub','V','E')]
        assert r['response_match']=='1' and t==min(int(r['explicit_tw_ub']),int(r['minfill_tw_ub'])) and b==e+v
        cost.append([m,s,n,b,t])
    base={r['target_sha256']:int(r['B']) for r in rows('v3c_tw_explicit')if r['s']=='1'and r['response_match']=='1'}
    for r in rows('v3c_tw_collapse'):
        assert r['response_match']=='1'
        special.append([r['family'],int(r['m']),int(r['B']),base[r['target_sha256']]])
    assert len(cost)==260 and len(special)==16
    save('width',dict(general=cost,special=special))
    save('rates',[[r[k]for k in ('width','entropy','mean_taps','mean_collision','rate')]for r in rows('bounded_verify')if r['q']==9 and r['width']in (8,10)])
    key=lambda r:(r['family'],int(r['V']),float(r['eta']),int(r['rep']))
    fixed={key(r):[str(F(int(r[k+'_priority']),int(r[k+'_uniform'])))for k in ('one','two','weighted')] for r in rows('pairs')}
    assert len(fixed)==720
    feas={}
    for r in rows('corridors'):
        if float(r['eta'])!=.15:continue
        idx=('G2',int(r['V']),.15,int(r['rep']))
        assert F(fixed[idx][0])==F(int(r['priority']),int(r['uniform']))
        flag=int(r['sensors'])>=int(r['threshold'])
        assert flag==int(r['feasible'])
        feas[idx]=[int(r['sensors']),int(r['threshold'])]
    assert len(feas)==120
    save('layout',[[f,n,rep,a,feas.get((f,n,e,rep))]for (f,n,e,rep),(a,b,c)in sorted(fixed.items())if e==.15])
    result=[]
    for r in rows('continuations'):
        if r['r']!='2':continue
        k=key(r);l,u=map(F,[r['lower'],r['upper']]);h,w=map(F,fixed[k][1:])
        assert l<=min(h,w)<=max(h,w)<=u and h==F(r['unextended']) and not w<1<h
        result.append([*k,*map(str,(l,u,h,w))])
    assert len(result)==len({tuple(q[:4])for q in result})==720
    save('intervals',sorted(result))
    cells=[]
    for r in rows('sharing_pairs'):
        q=[int(r[k])for k in ('m','ell','B_radix','B_group')]
        assert F(*q[2:])==F(r['radix_over_group'])
        cells.append(q)
    assert len(cells)==600
    save('radix',cells)
    top=[]
    for r in rows('instances'):
        if r['placement']=='bernoulli' and r['V']=='256':
            assert int(r['unit'])==(int(r['A'])==1)
            top.append([r['family'],float(r['theta']),float(r['eta']),int(r['rep']),int(r['A']),int(r['x1']),int(r['d111'])])
    assert len(top)==480
    save('placement',sorted(top))
