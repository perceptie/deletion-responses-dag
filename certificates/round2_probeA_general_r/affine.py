"""Exact rank allocation certificates, actual simplex maps and GL-normalized bitset search."""
import itertools as it
import json
from functools import lru_cache
from pathlib import Path


def ranks(r,b):
    if r==1:
        yield (b,)
    else:
        for k in range(b+1):
            for tail in ranks(r-1,b-k):
                yield (k,)+tail


def prod(k):
    value=1
    for d in k:
        value*=1+d
    return value


def span(rows):
    result={0}
    for v in rows:
        result |= {x^v for x in result}
    return frozenset(result)


def bits(b,rows):
    return sum(1<<x for x in range(1<<b) if sum((x&m).bit_count()%2 for m in rows)<=1)


def all_maps_search(r,b,lower):
    # Pick any surviving point as affine origin. Recode each block by the
    # remaining occupied simplex coordinates after deleting the origin label.
    # Full affine span makes these k coordinate forms independent in that block.
    # Simultaneous GL(b,2) normalizes the first block; all later bases are literal.
    target=lower+1
    total=1<<b
    allowed=[k for k in range(b+1) if (k+1)*(total>>k)>=target]
    if not allowed or r*max(allowed)<b:
        return dict(candidates=0,states=0,threshold=target,reason="single-block density and joint rank")
    choices=[]
    for k in allowed:
        for rows in it.combinations(range(1,total),k):
            s=span(rows)
            if len(s)==1<<k:
                choices.append((s,bits(b,rows),k))
    tried=0
    @lru_cache(None)
    def visit(left,live,dual):
        nonlocal tried
        if left==0:
            return len(dual)==total
        for sub,valid,k in choices:
            tried+=1
            common=live&valid
            if common.bit_count()<target:continue
            dim=(len(dual)*len(sub)//len(dual&sub)).bit_length()-1
            if dim+(left-1)*max(allowed)<b:continue
            if left==1:
                if dim==b:return True
                continue
            joined=frozenset(x^y for x in dual for y in sub)
            if visit(left-1,common,joined):return True
        return False
    for k in allowed:
        rows=tuple(1<<i for i in range(k))
        assert not visit(r-1,bits(b,rows),span(rows)), "strict counterexample exists"
    return dict(candidates=tried,states=visit.cache_info().misses,threshold=target,reason="exhausted affine simplex maps")


def cases():
    out=[]
    for r,last in [(3,6),(4,5)]:
        for b in range(1,last+1):
            allocation=max(ranks(r,b),key=prod)
            opt=prod(allocation)
            rows=[]
            for k in allocation:
                shift=sum(map(len,rows))
                rows.append(tuple(1<<(i+shift) for i in range(k)))
            live=(1<<(1<<b))-1
            for block in rows: live &= bits(b,block)
            points=[x for x in range(1<<b) if (live>>x)&1]
            assert len(points)==opt and len(span(points))==1<<b
            assert all(prod(a)<=opt for a in ranks(r,b))
            direct=all_maps_search(r,b,opt) if b<=5 else six_cube_search(opt)
            out.append(dict(r=r,b=b,optimum=opt,rank_increment_vectors=sum(1 for a in ranks(r,b)),
                            witness_forms=rows,witness_points=points,strict_counterexample_search=direct))
    # A separate literal subset test: inspect every high-density S in the 4-cube.
    # Any one-hot restriction on S with k+1 occupied labels has full-cube hit
    # count (k+1)2^(4-k). Test all rank-two obstructions on each explicit S.
    bad_masks=set()
    for a,c in it.combinations(range(1,16),2):
        for sign_a,sign_c in it.product((0,1),repeat=2):
            bad_masks.add(sum(1<<x for x in range(16) if ((x&a).bit_count()%2)^sign_a and ((x&c).bit_count()%2)^sign_c))
    counts={}
    for size in range(13,17):
        tested=0
        for absent in it.combinations(range(16),16-size):
            s=65535^sum(1<<x for x in absent)
            assert all(s&flat for flat in bad_masks)
            tested+=1
        counts[size]=tested
    return dict(cases=out,all_high_density_subsets_b4=counts,affine_codim2_flats_b4=len(bad_masks))


def six_cube_search(lower):
    """Enumerate both actual first blocks. Bound the last on each concrete fiber."""
    target=lower+1
    allowed=[k for k in range(7) if (k+1)*(64>>k)>=target]
    pair_count=0
    viable=0
    highest=0
    for k in allowed:
        first=tuple(1<<j for j in range(k))
        first_live=bits(6,first)
        for k2 in allowed:
            for second in it.combinations(range(1,64),k2):
                if len(span(second))!=1<<k2:continue
                pair_count+=1
                remaining=first_live & bits(6,second)
                if remaining.bit_count()<target:continue
                joined=span(first+second)
                kernel_dim=6-(len(joined).bit_length()-1)
                if kernel_dim>max(allowed):continue
                viable+=1
                groups={}
                for x in range(64):
                    if remaining & (1<<x):
                        label=tuple((x&r).bit_count()%2 for r in first+second)
                        groups[label]=groups.get(label,0)+1
                # Each fiber is a coset of the common kernel. A last affine
                # simplex map meets it in <=dim(kernel)+1 distinct output labels;
                # injectivity on the whole chosen space forbids duplicate tuples.
                bound=sum(min(v,kernel_dim+1) for v in groups.values())
                highest=max(bound,highest)
                assert bound<target
    return dict(threshold=target,normalized_first_plus_literal_second=pair_count,
                nontrivial_fiber_checks=viable,max_last_fiber_bound=highest)


if __name__=="__main__":
    Path("affine.json").write_text(json.dumps(cases(),indent=2)+"\n")
