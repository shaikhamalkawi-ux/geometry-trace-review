#!/usr/bin/env python3
"""Independent small-instance checks of proof logic in R94-EP7.
Genuine determinant-chain vertex enumeration for P1/P3 and abstract disjoint-interval
cut algebra for P2/P4/P5. Synthetic examples only, not physical data or proof.
"""
from __future__ import annotations
from fractions import Fraction
from itertools import combinations, product
import random,json
SEED=2026121108
R=random.Random(SEED)
counts={'determinant_chain_extrema':0,'realized_one_sided_dp':0,'one_cut_pure_side_extrema':0,'two_cut_pattern_common_set':0,'strict_common_witness_example':0}
def det(a,b): return a[0]*b[1]-a[1]*b[0]
def subs(xs):
    return [frozenset(x for i,x in enumerate(xs) if mask & (1<<i)) for mask in range(1<<len(xs))]
def bounds_chain(p, truth, lo, hi, anchors):
    sets=[]
    for i in range(len(p)):
        if i in anchors: sets.append([truth[i]])
        else: sets.append([lo[i],hi[i]] if lo[i]!=hi[i] else [lo[i]])
    vals=[]
    for ys in product(*sets):
        rows=list(zip(p,ys))
        vals.append(sum(det(rows[i],rows[i+1]) for i in range(len(p)-1)))
    return min(vals),max(vals)
def arc_bound(p,truth,lo,hi,i,j):
    vals=[]
    for ymid in product(*[[lo[k],hi[k]] for k in range(i+1,j)]):
        ys=[truth[i],*ymid,truth[j]]
        pts=[(p[k],ys[k-i]) for k in range(i,j+1)]
        vals.append(sum(det(pts[k],pts[k+1]) for k in range(len(pts)-1)))
    return min(vals),max(vals)
for _ in range(100):
    n=R.randint(4,7)
    p=[Fraction(R.randint(-3,3)) for _ in range(n)]
    truth=[Fraction(R.randint(-3,3)) for _ in range(n)]
    lo=[q-Fraction(R.randint(0,2)) for q in truth]
    hi=[q+Fraction(R.randint(0,2)) for q in truth]
    anchors={0,n-1}
    L,U=bounds_chain(p,truth,lo,hi,anchors)
    # Genuine geometry with fixed p and interval q is an instance of convex polygons.
    values=[]
    for ys in product(*[[lo[i],hi[i]] for i in range(n)]):
        rows=list(zip(p,ys))
        values.append(sum(det(rows[i],rows[i+1]) for i in range(n-1)))
    assert L>=min(values) and U<=max(values)
    counts['determinant_chain_extrema']+=1
    mids=list(range(1,n-1))
    for k in range(len(mids)+1):
        best_l,best_u=None,None
        for anchors_mid in combinations(mids,k):
            a={0,n-1,*anchors_mid}
            l,u=bounds_chain(p,truth,lo,hi,a)
            best_l=l if best_l is None else max(l,best_l)
            best_u=u if best_u is None else min(u,best_u)
        # Segment arc decomposition independent after truthful anchors.
        arcs={(i,j):arc_bound(p,truth,lo,hi,i,j) for i in range(n) for j in range(i+1,n)}
        dp_l={(0,0):Fraction(0)}; dp_u={(0,0):Fraction(0)}
        for h in range(1,k+2):
            for j in range(1,n):
                la=[dp_l[(h-1,i)]+arcs[(i,j)][0] for i in range(j) if (h-1,i) in dp_l]
                ua=[dp_u[(h-1,i)]+arcs[(i,j)][1] for i in range(j) if (h-1,i) in dp_u]
                if la: dp_l[(h,j)]=max(la);dp_u[(h,j)]=min(ua)
        assert dp_l[(k+1,n-1)]==best_l, (n,k,dp_l[(k+1,n-1)],best_l)
        assert dp_u[(k+1,n-1)]==best_u, (n,k,dp_u[(k+1,n-1)],best_u)
        counts['realized_one_sided_dp']+=1

def side_range(side,known):
    return (sum((v if i in known else l) for i,(l,v,u) in enumerate(side)),
            sum((v if i in known else u) for i,(l,v,u) in enumerate(side)))
def cut_bounds(block,mask):
    q,o=block
    qset={i for i in range(len(q)) if i in mask}
    oset={i-len(q) for i in mask if i>=len(q)}
    lq,uq=side_range(q,qset);lo,uo=side_range(o,oset)
    Q=sum(v for l,v,u in q);O=sum(v for l,v,u in o);T=Q+O
    L=max(lq,T-uo);U=min(uq,T-lo)
    assert L<=Q<=U
    return L,U,Q,(Q-lq,uq-Q,O-lo,uo-O)
for _ in range(80):
    blocks=[]
    for j in range(R.randint(1,2)):
        q=[(Fraction((v:=R.randint(-2,2))-R.randint(0,2)),Fraction(v),Fraction(v+R.randint(0,2))) for _ in range(R.randint(1,3))]
        o=[(Fraction((v:=R.randint(-2,2))-R.randint(0,2)),Fraction(v),Fraction(v+R.randint(0,2))) for _ in range(R.randint(1,3))]
        blocks.append((q,o))
        ids=list(range(len(q)+len(o)))
        for k in range(len(ids)+1):
            all_s=[cut_bounds((q,o),s) for s in subs(ids) if len(s)<=k]
            true_best_lower=max(v[0] for v in all_s)
            true_best_upper=min(v[1] for v in all_s)
            qonly=[cut_bounds((q,o),s) for s in subs(range(len(q))) if len(s)<=k]
            oonly=[cut_bounds((q,o),s) for s in subs(range(len(q),len(q)+len(o))) if len(s)<=k]
            assert true_best_lower==max(max(v[0] for v in qonly),max(v[0] for v in oonly))
            assert true_best_upper==min(min(v[1] for v in qonly),min(v[1] for v in oonly))
            counts['one_cut_pure_side_extrema']+=1
    sizes=[len(q)+len(o) for q,o in blocks]
    n=sum(sizes)
    if n>10: continue
    base=sum(cut_bounds(block,frozenset())[2] for block in blocks)
    for _target in range(7):
        low_margin=Fraction(R.randint(0,3)); up_margin=Fraction(R.randint(0,3));k=R.randint(0,n)
        brute=False;pattern=False
        for chosen in subs(range(n)):
            if len(chosen)>k: continue
            idx=0;low=Fraction(0);up=Fraction(0);four=[]
            for block,size in zip(blocks,sizes):
                local={i-idx for i in chosen if idx<=i<idx+size};idx+=size
                L,U,Q,(dmq,dpq,dmo,dpo)=cut_bounds(block,local)
                low+=Q-L;up+=U-Q
                four.append([(dmq,dpq),(dpo,dmo),(dmq,dmo),(dpo,dpq)])
            if low<=low_margin and up<=up_margin:brute=True
            for choices in product(*four):
                if sum(z[0] for z in choices)<=low_margin and sum(z[1] for z in choices)<=up_margin:
                    pattern=True;break
            assert brute==pattern if brute else (not pattern or brute)
        assert brute==pattern
        counts['two_cut_pattern_common_set']+=1
# Counterexample on an open determinant chain with p=(1,0,0,-1), q endpoints 0:
# J = q1 + q2, q1,q2 in [0,1], realized q1=1, q2=0.
# Each one-sided best at one row is 1, yet no common 1-row set yields [1,1].
p=[Fraction(x) for x in (1,0,0,-1)];true=list(map(Fraction,(0,1,0,0)))
lo=list(map(Fraction,(0,0,0,0)));hi=list(map(Fraction,(0,1,1,0)))
assert bounds_chain(p,true,lo,hi,{0,3})==(0,2)
assert bounds_chain(p,true,lo,hi,{0,1,3})==(1,2)
assert bounds_chain(p,true,lo,hi,{0,2,3})==(0,1)
assert bounds_chain(p,true,lo,hi,{0,1,2,3})==(1,1)
counts['strict_common_witness_example']=1
# Vertex-state recurrence for full 2D independently uncertain polygons.
counts['open_vertex_dp_vs_exhaustive']=0
counts['closed_vertex_dp_vs_exhaustive']=0
for _ in range(90):
    m=R.randint(2,5)
    regions=[]
    for k in range(m):
        lx=R.randint(-3,3); ly=R.randint(-3,3)
        dx=R.randint(0,2); dy=R.randint(0,2)
        regions.append(sorted(set((Fraction(x),Fraction(y)) for x in [lx,lx+dx] for y in [ly,ly+dy])))
    tuples=product(*regions)
    brute_open=[];brute_closed=[]
    for pts in tuples:
        val=sum(det(pts[i],pts[i+1]) for i in range(m-1))
        brute_open.append(val);brute_closed.append(val-det(pts[0],pts[-1]))
    low={v:Fraction(0) for v in regions[0]}; high=low.copy()
    for j in range(1,m):
        low={v:min(low[u]+det(u,v) for u in low) for v in regions[j]}
        high={v:max(high[u]+det(u,v) for u in high) for v in regions[j]}
    assert (min(low.values()),max(high.values()))==(min(brute_open),max(brute_open))
    counts['open_vertex_dp_vs_exhaustive']+=1
    best_l=[];best_u=[]
    for first in regions[0]:
        dl={first:Fraction(0)};du={first:Fraction(0)}
        for j in range(1,m):
            dl={v:min(dl[u]+det(u,v) for u in dl) for v in regions[j]}
            du={v:max(du[u]+det(u,v) for u in du) for v in regions[j]}
        best_l.append(min(w-det(first,v) for v,w in dl.items()))
        best_u.append(max(w-det(first,v) for v,w in du.items()))
    assert (min(best_l),max(best_u))==(min(brute_closed),max(brute_closed))
    counts['closed_vertex_dp_vs_exhaustive']+=1
print(json.dumps({'status':'PASS','seed':SEED,'checks':counts,'scope':'finite synthetic determinant paths and disjoint-cut interval algebra; not a mathematical proof or raw experimental replay'},indent=2))
