"""Deterministic independent scan, rational, brute-force and metamorphic checks."""
import random,itertools,json
from fractions import Fraction as F
from pathlib import Path
from weighted_prefix import WeightedRanges,exact_prefix,contrast
from query_math import coefficients,bounds,separate,transform,verdict

def main():
    rng=random.Random(6804); counts={k:0 for k in ('scan_equal','separate_equal','extrema_enumerated','truth_contains','disclosure_narrows','affine_time','uniform_regression','invalid_rejected','exact_tie','unweighted_counterexample')};cases=0
    for j in range(1200):
        n=rng.randint(3,9) if j<400 else rng.randint(10,100)
        t=[rng.randint(-10**15,10**15)]
        for i in range(n-1):t.append(t[-1]+rng.choice([1,3,11,1000,10**9, rng.randint(1,3000)]))
        A,C=[tuple(sorted(rng.sample(range(n),2))) for _ in range(2)]
        if j%10==0:C=A
        if j%13==0:A=(0,n-1);C=(0,(n-1)//2)
        # Exact dyadic and non-dyadic rational intervals in half the tests.
        vv=[tuple(sorted((F(rng.randint(0,40),rng.choice([1,2,3,5,7])),F(rng.randint(0,40),rng.choice([1,2,3,5,7]))))) for _ in range(n-1)] if j%2 else [tuple(sorted(rng.sample(range(40),2))) for _ in range(n-1)]
        xx=[l+(u-l)*F(rng.randint(0,4),4) for l,u in vv];yy=[(l+u)*F(1,2) for l,u in vv];ids=set(rng.sample(range(n-1),rng.randrange(n)))
        for kind in ('abs','square','exceedance'):
            B,z,_,_=transform(vv,xx,yy,kind);Q={i:z[i] for i in ids};R=WeightedRanges(t,B);D=R.corrected(Q);V=[(z[i],z[i]) if i in Q else w for i,w in enumerate(B)];cc=coefficients(t,A,C)
            L,U=R.calc(A,C,D);assert (L,U)==bounds(cc,V);counts['scan_equal']+=1
            il,iu=R.calc(A,C,D,True);assert (il,iu)==separate(t,A,C,V) and il<=L<=U<=iu;counts['separate_equal']+=1
            if j<400:
                vals=[sum(c*x for c,x in zip(cc,a)) for a in itertools.product(*(set(v) for v in V))];assert (L,U)==(min(vals),max(vals));counts['extrema_enumerated']+=1
            truth=sum(c*x for c,x in zip(cc,z));assert truth==contrast(t,exact_prefix(t,z),A,C) and L<=truth<=U;counts['truth_contains']+=1
            l,u=R.calc(A,C);assert l<=L<=U<=u;counts['disclosure_narrows']+=1
            t2=[5*x+1234567 for x in t];R2=WeightedRanges(t2,B);assert R2.calc(A,C,R2.corrected(Q))==(25*L,25*U);counts['affine_time']+=1
            tu=list(range(n));Ru=WeightedRanges(tu,B);Rv=WeightedRanges([7*i for i in tu],B);ul,uu=Ru.calc(A,C,Ru.corrected(Q));assert Rv.calc(A,C,Rv.corrected(Q))==(49*ul,49*uu)==bounds(coefficients([7*i for i in tu],A,C),V);counts['uniform_regression']+=1
            if A==C:assert L==U==0;counts['exact_tie']+=1
            cases+=1
    for t,B in [([0,0],[(0,1)]),([1,0],[(0,1)]),([0,1.0],[(0,1)]),([0],[]),([0,1],[]),([0,1],[(2,1)]),([0,1],[(0,1.0)])]:
        try:WeightedRanges(t,B)
        except ValueError:counts['invalid_rejected']+=1
        else:raise AssertionError('invalid input accepted')
    R=WeightedRanges([0,1,2],[(0,1),(1,2)])
    for f in [lambda:R.corrected({0:2}),lambda:R.corrected({0:0.5}),lambda:exact_prefix([0,1],[0.5]),lambda:R.corrected({-1:0}),lambda:R.corrected({3:0}),lambda:R.calc((0,0),(0,1)),lambda:R.calc((0,3),(0,1))]:
        try:f()
        except ValueError:counts['invalid_rejected']+=1
        else:raise AssertionError('invalid input accepted')
    # Same samples, different weights: A mean (0*1+10*9)/10=9, C=6.
    t=[0,1,10,11];z=[0,10,6];A=(0,2);C=(2,3)
    assert contrast(t,exact_prefix(t,z),A,C)>0 and contrast(range(4),exact_prefix(range(4),z),A,C)<0;counts['unweighted_counterexample']+=1
    result=dict(status='PASS',metric_cases=cases,checks=counts,total_checks=sum(counts.values()),seed=6804)
    print(json.dumps(result,indent=2));return result
if __name__=='__main__':main()
