#!/usr/bin/env python3
"""Independent stdlib certificate verifier. No SciPy, network, raw data or random draws.
Usage: python verify_profile.py R65.zip A3.zip results_dir
All expectation bounds are computed for uniform size-k subsets of the frozen 36
queries, not measurements of operational workloads. Pooled ratios are ratios of
expectations. Count-model outer bounds need not be attained by a physical signal.
"""
import csv,io,hashlib,json,math,sys,zipfile,itertools
from collections import defaultdict,Counter
from pathlib import Path
from fractions import Fraction as F
BASE='e7518e948d6b1d6133aa86ae03f19fa93698d95534acc266062acb904684ef1f'
SOURCES={'Hell Bridge':'56H4_GTR_R64_E2_HellBridge_Partition_Replay_PRIVATE.zip','UPC Jacket':'56H4_GTR_R64_E1_External_Pilot_PRIVATE_Evidence.zip'}
KS=(1,2,4,8,12,18,24,36)
MS=('ind','coupled','difference')
def read(z,n):return list(csv.DictReader(io.StringIO(z.read(n).decode('utf-8-sig'))))
def key(r):return (r['source'],r['record'],r['policy'],int(r['parent']))
def localkey(r):return (r['record'],r['policy'],int(r['parent']))
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def choose(n,k):return math.comb(n,k) if n>=k else 0
def rational_bounds(A,B,C,D,c,p):
    y=list(map(F,p['y']));z=list(map(F,p['z']));assert len(y)==len(B)==len(A) and len(z)==len(D)==len(C);assert max(z)<=0
    den=math.lcm(*(q.denominator for q in y+z));Y=[int(q*den) for q in y];Z=[int(q*den) for q in z]
    for j,v in enumerate(c):assert sum(Y[i] for i in range(len(Y)) if A[i][j])+sum(Z[i] for i in range(len(Z)) if C[i][j])<=v*den
    lower=-(-(dot(Y,B)+dot(Z,D))//den);assert lower==p['bound'];return lower
def save(p,rows):
    with p.open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def summarize(rows):
    d=int(rows[0]['denominator']);assert all(int(r['denominator'])==d for r in rows)
    out={'parents':len(rows),'records':len(set(r['record'] for r in rows)),'denominator':d,'missing_rows':sum(int(r['missing_rows']) for r in rows)}
    for m in MS:
        for s in ('lo','hi'):
            v=sum(int(r[m+'_'+s+'_num']) for r in rows);out[m+'_'+s+'_num']=v;out[m+'_'+s+'_expected']=float(F(v,d))
        out[m+'_exact_parent_counts']=sum(r[m+'_lo_num']==r[m+'_hi_num'] for r in rows)
    il,iu,cl,cu,dl,du=[out[m+'_'+s+'_num'] for m in MS for s in ('lo','hi')];assert 0<=cl<=cu<=out['missing_rows']*d and 0<=il<=iu<=out['missing_rows']*d
    if il>0:
        lo=max(F(0),F(dl,iu),1-F(cu,il));hi=min(F(1),F(du,il),1-F(cl,iu));assert lo<=hi
        out['saving_pct_lo']=float(100*lo);out['saving_pct_hi']=float(100*hi)
    else:out['saving_pct_lo']=out['saving_pct_hi']=None
    out['coupled_missing_fraction_pct_lo']=float(F(100*cl,d*out['missing_rows'])) if out['missing_rows'] else None
    out['coupled_missing_fraction_pct_hi']=float(F(100*cu,d*out['missing_rows'])) if out['missing_rows'] else None
    return out
def main(base,a3,root):
    assert hashlib.sha256(base.read_bytes()).hexdigest()==BASE
    groups=[root/x for x in ('jacket','bridge0','bridge1','bridge2')]
    all_proofs=[];all_rows=[]
    for g in groups:
        all_proofs.extend(json.loads((g/'proofs.json').read_text()));all_rows.extend(csv.DictReader((g/'parent_bounds.csv').open()))
    proof={key(r):r for r in all_proofs};row={(key(r),int(r['queries'])):r for r in all_rows};assert len(all_proofs)==len(proof)==320 and len(all_rows)==len(row)==2560
    assert hashlib.sha256(a3.read_bytes()).hexdigest()=='9620f791f2f3c192aa9b3152cc7e4e0d499e9a65cd2281769b7913057b81d90a'
    with zipfile.ZipFile(a3) as z:
        assert z.testzip() is None
        for line in z.read('SHA256SUMS.txt').decode().splitlines():
            if line.strip():
                h,n=line.split('  ',1);assert hashlib.sha256(z.read(n)).hexdigest()==h,n
        old={key(x):x for x in json.loads(z.read('results/certificates.json'))};assert set(old)==set(proof)
    cnt=Counter();cohorts=defaultdict(list);records=defaultdict(list)
    with zipfile.ZipFile(base) as z:
        for s,fn in SOURCES.items():
            with zipfile.ZipFile(io.BytesIO(z.read(fn))) as e:
                pps={localkey(r):r for r in read(e,'results/parent_witness.csv')};qq=defaultdict(list)
                for r in read(e,'results/comparison_ledger.csv'):qq[localkey(r)].append(r)
                assert pps.keys()==qq.keys()
                for pk,q in qq.items():
                    p=pps[pk];kk=(s,*pk);cc=old[kk];nn=int(p['rows']);m=nn-int(p['knots']);last=nn-1;assert len(q)==36 and p['verified']=='PASS'
                    # Independently reconstruct half-window endpoints, query family and incidence.
                    W=[(i*last//8,(i+4)*last//8) for i in range(5)];pairs={f'{a}-{b}':(W[a],W[b]) for a,b in itertools.combinations(range(5),2)};pairs.update({'first-full':(W[0],(0,last)),'middle-full':(W[2],(0,last))})
                    assert {(r['metric'],r['query']) for r in q}==set(itertools.product(('abs','square','exceedance'),pairs))
                    ends=sorted({t for v in pairs.values() for w in v for t in w}|{0,last});assert len(ends)==9
                    J=8;A=[[1]*16];B=[m];C=[[int(j%8==i) for j in range(16)] for i in range(8)];D=[b-a-int(a==0) for a,b in zip(ends,ends[1:])]
                    freq={m:[0]*16 for m in MS[:2]}
                    for r in q:
                        (a,b),(c,d)=pairs[r['query']];assert r['A']==f'{a}:{b}' and r['B']==f'{c}:{d}' and r['source']==p['source'] and r['base']==p['base']
                        for method in MS[:2]:
                            assert int(r[method+'_initial']) in (0,1)
                            if int(r[method+'_initial']):assert int(r[method+'_rows'])==0;continue
                            ss=[]
                            for t in ends[:-1]:
                                v,w=int(a<=t<b),int(c<=t<d)
                                ss.append(int(v+w>0) if method=='ind' else int((d-c)*v-(b-a)*w!=0))
                            support=ss+([0]*8 if r['metric']=='exceedance' else ss)
                            A.append(support);B.append(int(r[method+'_rows']));freq[method]=[u+v for u,v in zip(freq[method],support)]
                    assert (A,B,C,D,ends)==tuple(cc[t] for t in ('A','B','C','D','atom_ends'));assert all(0<=u<=v<=36 for u,v in zip(freq['coupled'],freq['ind']))
                    witness=cc['objectives']['coupled']['min']['x'];assert all(type(x)==int and x>=0 for x in witness) and [dot(a,witness) for a in A]==B and all(dot(c,witness)<=d for c,d in zip(C,D))
                    cases={c['k']:c['proofs'] for c in proof[kk]['cases']};assert set(cases)==set(KS);previous=None
                    for k in KS:
                        r=row[(kk,k)];den=choose(36,k);assert int(r['denominator'])==den and int(r['missing_rows'])==m
                        ob={method:[den-choose(36-t,k) for t in freq[method]] for method in MS[:2]};ob['difference']=[a-b for a,b in zip(ob['ind'],ob['coupled'])]
                        for method,c in ob.items():
                            lo=max(0,rational_bounds(A,B,C,D,c,cases[k][method][0]));hi=min(m*den,-rational_bounds(A,B,C,D,[-v for v in c],cases[k][method][1]));assert lo<=dot(c,witness)<=hi
                            assert (lo,hi)==tuple(int(r[method+'_'+s+'_num']) for s in ('lo','hi'));cnt['verified_rational_dual_bounds']+=2;cnt[method+'_singleton']+=int(lo==hi)
                            if k==1:
                                val=sum(int(t[method+'_rows']) for t in q) if method!='difference' else sum(int(t['ind_rows'])-int(t['coupled_rows']) for t in q)
                                assert lo==hi==val;cnt['one_query_exact_checks']+=1
                            if k==36:
                                prev=cc['objectives'][method];assert lo<=prev['min']['bound']<=-prev['negated_min']['bound']<=hi;cnt['full_workload_crosschecks']+=1
                            if previous is not None and method!='difference':assert F(hi,den)>=F(int(previous[method+'_lo_num']),int(previous['denominator']))
                        previous=r;cnt['parent_size_cases']+=1;cohorts[(s,p['policy'],k)].append(r);records[(s,p['policy'],p['record'],k)].append(r)
                    cnt['parent_policy_cases']+=1;cnt['original_comparisons']+=len(q)
            print(s,'verified',flush=True)
    assert cnt['verified_rational_dual_bounds']==15360 and cnt['parent_size_cases']==2560 and cnt['original_comparisons']==11520
    cohort=[dict(source=s,policy=p,queries=k,**summarize(rs)) for (s,p,k),rs in sorted(cohorts.items())]
    per_record=[dict(source=s,policy=p,record=r,queries=k,**summarize(rs)) for (s,p,r,k),rs in sorted(records.items())]
    # Descriptive leave-one-record-out, not a confidence interval or independent replications.
    for a in cohort:
        rr=cohorts[(a['source'],a['policy'],a['queries'])];names=sorted(set(r['record'] for r in rr));loo=[summarize([r for r in rr if r['record']!=name]) for name in names]
        defined=[t for t in loo if t['saving_pct_lo'] is not None];a['loo_defined']=len(defined);a['loo_saving_lo_min']=min((t['saving_pct_lo'] for t in defined),default=None);a['loo_saving_hi_max']=max((t['saving_pct_hi'] for t in defined),default=None)
    save(root/'cohort_summary.csv',cohort);save(root/'record_summary.csv',per_record)
    result={'status':'PASS_CONDITIONAL_COUNT_MODEL','baseline_sha256':BASE,'a3_sha256':hashlib.sha256(a3.read_bytes()).hexdigest(),'checks':dict(cnt),'sizes':KS,'scope':'Uniform k-subsets of frozen 36 queries; fixed requests and perfect parent-local reuse, no recertification, no new source or packet measurements; outer bounds from count model; ratio of pooled expectations; leave-one-record-out is descriptive, not a CI.'}
    (root/'verification.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
