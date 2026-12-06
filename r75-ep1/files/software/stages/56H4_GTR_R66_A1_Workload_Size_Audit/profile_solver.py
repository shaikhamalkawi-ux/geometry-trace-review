#!/usr/bin/env python3
"""R66-A1: frozen-query subset workload, exact outer bounds on expected unique rows.
Optimization is untrusted; rational duals and integer arithmetic establish bounds.
Run: python profile_solver.py R65.zip A3.zip output_dir
"""
import csv,io,itertools,hashlib,json,math,sys,zipfile
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import numpy as np
from scipy.optimize import linprog
BASE='e7518e948d6b1d6133aa86ae03f19fa93698d95534acc266062acb904684ef1f'
SOURCES={'UPC Jacket':'56H4_GTR_R64_E1_External_Pilot_PRIVATE_Evidence.zip','Hell Bridge':'56H4_GTR_R64_E2_HellBridge_Partition_Replay_PRIVATE.zip'}
KS=(1,2,4,8,12,18,24,36)
def sha(b):return hashlib.sha256(b).hexdigest()
def comb(n,k):return math.comb(n,k) if n>=k else 0
def read(z,n):return list(csv.DictReader(io.StringIO(z.read(n).decode('utf-8-sig'))))
def key(r):return r['record'],r['policy'],int(r['parent'])
def proof(A,B,C,D,c,den):
    n=len(c);j=n//2
    # Trivial zero objective: exact zero lower bound, no optimization needed.
    if not any(c):return {'y':['0']*len(B),'z':['0']*len(D),'bound':0}
    sol=linprog(np.array(c,dtype=float)/den,A_ub=C,b_ub=D,A_eq=A,b_eq=B,bounds=(0,None),method='highs',options={'dual_feasibility_tolerance':1e-9,'primal_feasibility_tolerance':1e-9})
    if not sol.success:raise RuntimeError(sol.message)
    y=[F(float(v)*den).limit_denominator(4096) for v in sol.eqlin.marginals]
    z=[min(F(0),F(float(v)*den).limit_denominator(4096)) for v in sol.ineqlin.marginals]
    # Exact feasibility repair using the disjoint atom-capacity constraints.
    v=[sum(y[i]*int(A[i,t]) for i in range(len(y)))+z[t%j]-c[t] for t in range(n)]
    z=[u-max(F(0),v[t],v[t+j]) for t,u in enumerate(z)]
    assert all(sum(y[i]*int(A[i,t]) for i in range(len(y)))+z[t%j]<=c[t] for t in range(n))
    bound=math.ceil(sum(int(b)*v for b,v in zip(B,y))+sum(int(d)*v for d,v in zip(D,z)))
    return {'y':[str(v) for v in y],'z':[str(v) for v in z],'bound':bound}
def run(base,a3,out,source,start=0,stop=320):
    start,stop=int(start),int(stop)
    assert sha(base.read_bytes())==BASE
    with zipfile.ZipFile(a3) as z:
        assert z.testzip() is None
        for l in z.read('SHA256SUMS.txt').decode().splitlines():
            if l.strip():h,p=l.split('  ',1);assert sha(z.read(p))==h,p
        cert={(r['source'],*key(r)):r for r in json.loads(z.read('results/certificates.json'))}
    allproof=[];rows=[]
    with zipfile.ZipFile(base) as z:
        for s,fn in SOURCES.items():
            if s!=str(source):continue
            with zipfile.ZipFile(io.BytesIO(z.read(fn))) as e:
                qs=defaultdict(list)
                for r in read(e,'results/comparison_ledger.csv'):qs[key(r)].append(r)
                for p,q in sorted(qs.items())[start:stop]:
                    cc=cert[(s,*p)];ends=cc['atom_ends'];J=len(ends)-1;assert len(q)==36 and J==8
                    A,B,C,D=[np.array(cc[t],dtype=np.int64) for t in ('A','B','C','D')];f={m:[0]*(2*J) for m in ('ind','coupled')}
                    for r in q:
                        a,b=map(int,r['A'].split(':'));c,d=map(int,r['B'].split(':'))
                        for m in f:
                            if int(r[m+'_initial']):continue
                            for j,t in enumerate(ends[:-1]):
                                a0=int(a<=t<b);b0=int(c<=t<d)
                                on=int(a0 or b0) if m=='ind' else int((d-c)*a0!=(b-a)*b0)
                                f[m][j]+=on
                                if r['metric']!='exceedance':f[m][J+j]+=on
                    assert all(0<=v<=u<=36 for u,v in zip(f['ind'],f['coupled']))
                    cases=[];memo={}
                    for k in KS:
                        den=comb(36,k);obj={m:[den-comb(36-i,k) for i in f[m]] for m in f};obj['difference']=[x-y for x,y in zip(obj['ind'],obj['coupled'])]
                        row={'source':s,'record':p[0],'policy':p[1],'parent':p[2],'queries':k,'denominator':den,'missing_rows':int(B[0])};ob={}
                        for m,c in obj.items():
                            # Reuse proof on equal signed objective / denominator (identical objectives only).
                            proofs=[]
                            for sg in (1,-1):
                                cv=tuple(sg*v for v in c);cache=(den,cv)
                                if cache not in memo:memo[cache]=proof(A,B,C,D,cv,den)
                                proofs.append(memo[cache])
                            lo=max(0,proofs[0]['bound']);hi=min(den*int(B[0]),-proofs[1]['bound']);assert 0<=lo<=hi
                            row[m+'_lo_num']=lo;row[m+'_hi_num']=hi;ob[m]=proofs
                        if k==1:
                            for m in ('ind','coupled'):
                                assert row[m+'_lo_num']<=sum(int(r[m+'_rows']) for r in q)<=row[m+'_hi_num']
                        if k==36:
                            for m in obj:
                                old=cc['objectives'][m]; assert row[m+'_lo_num']<=old['min']['bound']<=-old['negated_min']['bound']<=row[m+'_hi_num']
                        rows.append(row);cases.append({'k':k,'proofs':ob})
                    allproof.append(dict(source=s,record=p[0],policy=p[1],parent=p[2],cases=cases))
            print(s,'complete',flush=True)
    assert len(allproof)==stop-start and len(rows)==len(allproof)*len(KS)
    out.mkdir(exist_ok=True,parents=True)
    (out/'proofs.json').write_text(json.dumps(allproof,separators=(',',':'))+'\n')
    with (out/'parent_bounds.csv').open('w',newline='') as o:w=csv.DictWriter(o,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
    print('Wrote',len(rows),'cases',flush=True)
if __name__=='__main__':run(*map(Path,sys.argv[1:4]),*sys.argv[4:])
