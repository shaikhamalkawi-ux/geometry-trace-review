"""Independent finite cross-check of R94 geometry/certificate special cases.
Standard library only. Tests constrain vertical coordinates while fixing horizontal
coordinates. A pass supports only the enumerated instances, not a general proof.
"""
from fractions import Fraction as F
from itertools import product, combinations
from random import Random
import json

rng = Random(20261211)
N1=100
N2=140
N3=130
checks={"P1_vertex_chain_open_closed":0,"P2_exact_linear_two_cuts":0,"P4_one_side_extrema":0,"P4_shorter_side_sufficiency":0,"P5_common_set_pattern_equivalence":0}

def det(x,y):return x[0]*y[1]-x[1]*y[0]
def chain(vs,closed=False):
    val=sum(det(a,b) for a,b in zip(vs,vs[1:]))
    return val+(det(vs[-1],vs[0]) if closed else 0)
def vertices_minmax(regions,closed):
    vals=[chain(vs,closed) for vs in product(*regions)]
    return min(vals),max(vals)
def recurrence(regions,closed):
    if not closed:
        lo={p:F(0) for p in regions[0]};hi=dict(lo)
        for region in regions[1:]:
            lo={v:min(lo[u]+det(u,v) for u in lo) for v in region}
            hi={v:max(hi[u]+det(u,v) for u in hi) for v in region}
        return min(lo.values()),max(hi.values())
    reslo=[];reshi=[]
    for init in regions[0]:
        lo={init:F(0)};hi=dict(lo)
        for region in regions[1:]:
            lo={v:min(lo[u]+det(u,v) for u in lo) for v in region}
            hi={v:max(hi[u]+det(u,v) for u in hi) for v in region}
        reslo.append(min(v+det(k,init) for k,v in lo.items()))
        reshi.append(max(v+det(k,init) for k,v in hi.items()))
    return min(reslo),max(reshi)

for _ in range(N1):
    regs=[]
    for i in range(rng.randint(3,6)):
        v=tuple((F(rng.randrange(-4,5)),F(rng.randrange(-4,5))) for _ in range(rng.randint(1,2)))
        regs.append(v)
    for closed in [False,True]:
        assert vertices_minmax(regs,closed)==recurrence(regs,closed)
        checks['P1_vertex_chain_open_closed']+=1

def coeff_open(a,b):
    c={}
    for i in range(a,b):
        c[i]=c.get(i,F(0))-F(i+1)
        c[i+1]=c.get(i+1,F(0))+F(i)
    return c

def value(coeff,q):return sum(c*v for i,c in coeff.items() for j,v in q.items() if i==j)

def extrema_box_lin(coeff, lo,hi):
    base=sum(c*lo[i] for i,c in coeff.items() if i in lo and c>=0)+sum(c*hi[i] for i,c in coeff.items() if i in hi and c<0)
    top=sum(c*hi[i] for i,c in coeff.items() if i in hi and c>=0)+sum(c*lo[i] for i,c in coeff.items() if i in lo and c<0)
    return base,top

def equality_box_minmax(obj,eq,rhs,lo,hi):
    """Enumerate all vertices of box ∩ one hyperplane exactly.
    Each candidate has at most one coordinate off its bound.
    """
    ids=list(lo)
    candidates=[]
    # all box corners, including fully zero eq coefficients
    for bits in product((0,1),repeat=len(ids)):
        v={i:hi[i] if b else lo[i] for i,b in zip(ids,bits)}
        if value(eq,v)==rhs:candidates.append(value(obj,v))
    for free in ids:
        if not eq.get(free):continue
        rest=[i for i in ids if i!=free]
        for bits in product((0,1), repeat=len(rest)):
            v={i:hi[i] if b else lo[i] for i,b in zip(rest,bits)}
            v[free]=(rhs-value(eq,v))/eq[free]
            if lo[free]<=v[free]<=hi[free]:candidates.append(value(obj,v))
    assert candidates
    return min(candidates),max(candidates)

for _ in range(N2):
    # 0..8; block endpoints 0,4,8 and query endpoints 2,6 are fixed.
    q={i:F(rng.randrange(-5,6),2) for i in range(9)}
    lo={};hi={}
    for i in (1,3,5,7):
        lo[i]=q[i]-F(rng.randint(0,3),2)
        hi[i]=q[i]+F(rng.randint(0,3),2)
    low_total=F(0);high_total=F(0);d_low=F(0);d_hi=F(0)
    for (ba,bb,qa,qb) in ((0,4,2,4),(4,8,4,6)):
        Oa,Ob=(ba,qa) if qa!=ba else (qb,bb)
        # input range Q can be [ba,qb] or [qa,bb]
        coQ=coeff_open(qa,qb)
        coO=coeff_open(Oa,Ob)
        # expand exactly the fixed endpoint contributions and variable ones
        qvars={i:v for i,v in q.items() if i in lo}
        fixed_q={i:v for i,v in q.items() if i not in lo}
        # use explicit values of exact endpoints as constants
        constQ=value(coQ,fixed_q);constO=value(coO,fixed_q)
        vQ={i:c for i,c in coQ.items() if i in lo};vO={i:c for i,c in coO.items() if i in lo}
        lQ,uQ=extrema_box_lin(vQ,lo,hi);lO,uO=extrema_box_lin(vO,lo,hi)
        lQ+=constQ;uQ+=constQ;lO+=constO;uO+=constO
        T=value(coeff_open(ba,bb),q)
        L=max(lQ,T-uO);U=min(uQ,T-lO)
        # direct joint LP on original unknown coordinates under truthful total
        obj=vQ
        eq={i:c for i,c in coeff_open(ba,bb).items() if i in lo}
        rhs=T-value(coeff_open(ba,bb),fixed_q)
        direct=equality_box_minmax(obj,eq,rhs,lo,hi)
        assert direct==(L-constQ,U-constQ),(direct,L,U,constQ)
        low_total+=L;high_total+=U
    # query 2..6 contains both cuts and no complete blocks
    ch=F(2)*q[6]-F(6)*q[2]
    direct_val=value(coeff_open(2,6),q)-ch
    assert low_total-ch<=direct_val<=high_total-ch
    checks['P2_exact_linear_two_cuts']+=1

for _ in range(N3):
    nq=rng.randrange(1,4);no=rng.randrange(1,4)
    actual=[F(rng.randrange(0,5),4) for i in range(nq+no)]
    lower=[min(F(0),v) for v in actual];upper=[max(F(1),v) for v in actual]
    true_q=sum(actual[:nq]);true_o=sum(actual[nq:]);T=true_q+true_o
    ids=list(range(len(actual)))
    def bounds(side,known):
        inds=range(nq) if side=='Q' else range(nq,len(actual))
        low=sum(actual[i] if i in known else lower[i] for i in inds)
        top=sum(actual[i] if i in known else upper[i] for i in inds)
        return low,top
    options=[]
    for k in range(len(ids)+1):
        for ss in combinations(ids,k):
            A=set(ss);lq,uq=bounds('Q',A);lo,uo=bounds('O',A)
            L=max(lq,T-uo);U=min(uq,T-lo)
            assert L<=true_q<=U
            dQm=true_q-lq;dQp=uq-true_q;dOm=true_o-lo;dOp=uo-true_o
            patterns={"QQ":(dQm,dQp),"OO":(dOp,dOm),"QO":(dQm,dOm),"OQ":(dOp,dQp)}
            assert (true_q-L,U-true_q)==(min(v[0] for v in patterns.values()),min(v[1] for v in patterns.values()))
            options.append((k,A,L,U,patterns))
    for k in range(len(ids)+1):
        avail=[x for x in options if x[0]<=k]
        maxL=max(x[2] for x in avail);minU=min(x[3] for x in avail)
        pureQ=[x for x in avail if all(i<nq for i in x[1])]
        pureO=[x for x in avail if all(i>=nq for i in x[1])]
        assert maxL==max(max(x[2] for x in pureQ),max(x[2] for x in pureO))
        assert minU==min(min(x[3] for x in pureQ),min(x[3] for x in pureO))
        checks['P4_one_side_extrema']+=1
    # any complete shorter side makes the clipped interval a singleton
    short=(set(range(nq)) if nq<=no else set(range(nq,len(ids))))
    lq,uq=bounds('Q',short);lo,uo=bounds('O',short)
    assert max(lq,T-uo)==min(uq,T-lo)==true_q
    checks['P4_shorter_side_sufficiency']+=1
    # test random tolerance margins: any successful set has some selected source pattern
    marginL=F(rng.randrange(0,5),4);marginU=F(rng.randrange(0,5),4)
    for k,A,L,U,patterns in options:
        cert=(L>=true_q-marginL and U<=true_q+marginU)
        pattern_cert=any(
            dm<=marginL and dp<=marginU for dm,dp in patterns.values()
        )
        assert cert==pattern_cert,(cert,pattern_cert)
        checks['P5_common_set_pattern_equivalence']+=1

print(json.dumps({'status':'PASS','scope':'independent exact rational finite enumerations on special cases, not a general proof','checks':checks},indent=2))
