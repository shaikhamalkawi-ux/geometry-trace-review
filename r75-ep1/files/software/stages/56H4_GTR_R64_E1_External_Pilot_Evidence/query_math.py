"""Exact weighted additive comparison; no source values used by bound calculation."""
from itertools import product,combinations
from random import Random
from fractions import Fraction as F
from math import lcm

def sign(v):return (v>0)-(v<0)
def verdict(l,u):
    assert l<=u
    return 1 if l>0 else -1 if u<0 else 0 if l==u==0 else None

def coefficients(t,A,B):
    a,b=A;c,d=B;da=t[b]-t[a];db=t[d]-t[c];assert da>0 and db>0
    return [(t[i+1]-t[i])*(db*(a<=i<b)-da*(c<=i<d)) for i in range(len(t)-1)]

def bounds(c,v):
    lo=hi=0
    for q,(l,u) in zip(c,v):
        if q>=0:lo+=q*l;hi+=q*u
        else:lo+=q*u;hi+=q*l
    return lo,hi

def separate(t,A,B,v):
    a,b=A;c,d=B;da=t[b]-t[a];db=t[d]-t[c]
    al,au=(sum((t[i+1]-t[i])*v[i][j] for i in range(a,b)) for j in (0,1))
    bl,bu=(sum((t[i+1]-t[i])*v[i][j] for i in range(c,d)) for j in (0,1))
    return db*al-da*bu,db*au-da*bl

def oracle(c,v,x,L,U,z):
    if verdict(L,U) is not None:return []
    if z==0:return [i for i,(q,(l,u)) in enumerate(zip(c,v)) if q and l<u]
    gains=[]
    for i,(q,(l,u),y) in enumerate(zip(c,v,x)):
        if not q or l==u:continue
        p=q*y;g=p-min(q*l,q*u) if z>0 else max(q*l,q*u)-p
        assert g>=0
        if g:gains.append((g,i))
    gains.sort(key=lambda a:(-a[0],a[1]));out=[];s=0
    for g,i in gains:
        s+=g;out.append(i)
        if (z>0 and L+s>0) or (z<0 and U-s<0):return sorted(out)
    raise AssertionError('oracle did not resolve realized sign')

def transform(V,X,Y,kind):
    if kind=='abs':return V,X,Y,None
    if kind=='square':return [(l*l,u*u) for l,u in V],[x*x for x in X],[y*y for y in Y],None
    tau=sorted(Y)[(len(Y)-1)//2]
    return [(int(l>tau),int(u>tau)) for l,u in V],[int(x>tau) for x in X],[int(y>tau) for y in Y],tau

def exact_times(t):
    if all(isinstance(x,int) for x in t):return t
    v=[F(float(x)) for x in t];s=max(q.denominator for q in v)
    assert all(s%q.denominator==0 for q in v)
    out=[q.numerator*(s//q.denominator) for q in v];assert all(a<b for a,b in zip(out,out[1:]));return out

def synth():
    rng=Random(5661);checks=0;cases=500;strict=0;oracle_sets=0
    for k in range(cases):
        n=rng.randrange(3,9);t=[0]
        for i in range(n-1):t.append(t[-1]+rng.randint(1,5))
        A,B=[tuple(sorted(rng.sample(range(n),2))) for j in range(2)]
        VV=[tuple(sorted((rng.randrange(0,7),rng.randrange(0,7)))) for i in range(n-1)]
        X=[rng.randint(l,u) for l,u in VV];Y=[(l+u)//2 for l,u in VV]
        for kind in ('abs','square','exceedance'):
            V,x,_,_=transform(VV,X,Y,kind);c=coefficients(t,A,B);L,U=bounds(c,V);il,iu=separate(t,A,B,V)
            outcomes=[sum(q*y for q,y in zip(c,ys)) for ys in product(*[sorted(set(v)) for v in V])]
            assert (L,U)==(min(outcomes),max(outcomes));assert il<=L<=U<=iu;checks+=2
            z=sign(sum(q*y for q,y in zip(c,x)));assert verdict(L,U) is None or verdict(L,U)==z;checks+=1
            q=oracle(c,V,x,L,U,z);unknown=[i for i,(v,w) in enumerate(zip(V,c)) if v[0]<v[1] and w]
            def ok(Q):
                s=set(Q);return verdict(*bounds(c,[(x[i],x[i]) if i in s else v for i,v in enumerate(V)]))==z
            assert ok(q);checks+=1
            for r in range(len(q)):
                for C in combinations(unknown,r):assert not ok(C);oracle_sets+=1
            assert len(q)<=len(unknown);checks+=1;strict+=int((L,U)!=(il,iu))
    return dict(cases=cases,metrics_per_case=3,checks=checks,smaller_subsets_checked=oracle_sets,tighter_ranges=strict)
if __name__=='__main__':print(synth())
