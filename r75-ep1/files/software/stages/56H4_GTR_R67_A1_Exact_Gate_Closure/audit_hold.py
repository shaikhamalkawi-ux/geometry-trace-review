"""Research review: check whether R67 HOLD pairs can be resolved by archived constraints.
No new raw replay, field data or measurement. Verify mode uses exact arithmetic only.
"""
import sys, json, csv, itertools, collections, math, zipfile
from pathlib import Path
from fractions import Fraction as F
from audit_worst_case import bits,dot,dualcheck,feasible,BASE,A3
from query_plan import contexts,bounds
B=Path(sys.argv[1]);A=Path(sys.argv[2]);O=Path(sys.argv[3]);O.mkdir(exist_ok=True);verify='--verify' in sys.argv
old=json.loads((O/'certificates.json').read_text()) if verify else {}
with zipfile.ZipFile(A) as z: archive={(r['source'],r['record'],r['policy'],int(r['parent'])):r for r in json.loads(z.read('results/certificates.json'))}
def solve(aa,bb,cc,dd,c):
    from scipy.optimize import linprog,milp,Bounds,LinearConstraint
    import numpy as np
    r=linprog(c,A_eq=aa,b_eq=bb,A_ub=cc,b_ub=dd,bounds=(0,None),method='highs');assert r.success
    y=[F(float(v)).limit_denominator(1000000) for v in r.eqlin.marginals];z=[F(float(v)).limit_denominator(1000000) for v in r.ineqlin.marginals]
    v=math.ceil(dot(bb,y)+dot(dd,z));p={'y':list(map(str,y)),'z':list(map(str,z)),'bound':v}
    x=[round(float(v)) for v in r.x]
    if not (feasible(aa,bb,cc,dd,x) and dot(c,x)==v):
        a=np.array(aa+cc+[c]);l=np.array(bb+[-np.inf]*len(cc)+[v]);u=np.array(bb+dd+[v]);r=milp(np.zeros(16),integrality=np.ones(16),bounds=Bounds(np.zeros(16),np.full(16,np.inf)),constraints=LinearConstraint(a,l,u),options={'time_limit':3})
        x=[round(float(v)) for v in r.x] if r.success else None
        if x is not None and not(feasible(aa,bb,cc,dd,x) and dot(c,x)==v):x=None
    return {'dual':p,'x':x}
def endpoint(aa,bb,cc,dd,c,p):
    v=dualcheck(aa,bb,cc,dd,c,p['dual']);x=p['x']
    if x is not None:assert feasible(aa,bb,cc,dd,x) and dot(c,x)==v
    return v,x is not None
new={}; groups=collections.defaultdict(collections.Counter); stats=collections.Counter(); rows=[]
for k,ids,masks,counts,m,known,x in contexts(B,A):
    r=archive[k];aa,bb,cc,dd=[r[t] for t in ('A','B','C','D')];assert bb[0]==m and feasible(aa,bb,cc,dd,x)
    holds=collections.Counter()
    for i,j in itertools.combinations(range(36),2):
        l,h,s=bounds(masks,counts,m,known,[i,j]);stats['original_'+s]+=1
        if s=='HOLD_COMPARE_COSTS':holds[masks[i]|masks[j]]+=1
    stats['held_parent_cases']+=bool(holds)
    for u,w in sorted(holds.items()):
        c=bits(u);neg=[-v for v in c];name='|'.join(map(str,(*k,u)))
        p=old[name] if verify else {'min':solve(aa,bb,cc,dd,c),'negmax':solve(aa,bb,cc,dd,neg)}
        lo,wl=endpoint(aa,bb,cc,dd,c,p['min']);hi,wh=endpoint(aa,bb,cc,dd,neg,p['negmax']);hi=-hi
        assert 0<lo<=dot(c,x)<=hi<=m
        s='SELECTIVE_PROVED' if hi<m else 'FULL_PROVED' if lo==m else 'AMBIGUITY_WITNESSED' if wl and wh else 'UNRESOLVED_OUTER_BOUND'
        stats['dual_checks']+=2;stats['integer_extremum_witnesses']+=wl+wh;stats['held_pair_workloads']+=w;stats['held_masks']+=1
        g=groups[(k[0],k[2])];g[s]+=w;g['total']+=w;g['exact_endpoints']+=w*int(wl and wh)
        new[name]=p;rows.append(dict(source=k[0],record=k[1],policy=k[2],parent=k[3],mask=u,workloads=w,missing=m,lower=lo,upper=hi,lower_attained=wl,upper_attained=wh,status=s))
assert stats['held_pair_workloads']==7193 and stats['held_masks']==1048
summary=[dict(source=s,policy=p,**{t:g[t] for t in ['total','SELECTIVE_PROVED','FULL_PROVED','AMBIGUITY_WITNESSED','UNRESOLVED_OUTER_BOUND','exact_endpoints']}) for (s,p),g in sorted(groups.items())]
qa={'status':'PASS_CONDITIONAL_COUNT_MODEL','checks':dict(stats),'summary':summary,'scope':'Previously held pair workloads. Rational duals checked against pinned archived count constraints; attained integer endpoints witness ambiguity in count model, not necessarily physically realizable signals. No raw replay or measured cost.'}
if verify:
    assert old==new and qa==json.loads((O/'verification.json').read_text())
    with (O/'mask_results.csv').open() as f:assert list(csv.DictReader(f))==[{k:str(v) for k,v in r.items()} for r in rows]
else:
    (O/'certificates.json').write_text(json.dumps(new,sort_keys=True,separators=(',',':'))+'\n');(O/'verification.json').write_text(json.dumps(qa,indent=2)+'\n')
    with (O/'mask_results.csv').open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print(json.dumps(qa,indent=2))
