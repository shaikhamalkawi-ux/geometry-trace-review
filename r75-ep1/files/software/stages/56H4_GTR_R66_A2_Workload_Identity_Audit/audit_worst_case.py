#!/usr/bin/env python3
"""R66-A2: deterministic maximum fixed-request union over k-subsets.
Generate with SciPy; verify saved rational proofs without SciPy (--verify).
All bounds are for frozen initial request sets, not adaptive retrieval or packet costs.
"""
import argparse, csv, hashlib, io, itertools, json, math, zipfile
from collections import defaultdict, Counter
from fractions import Fraction as F
from pathlib import Path
BASE='e7518e948d6b1d6133aa86ae03f19fa93698d95534acc266062acb904684ef1f'
A3='9620f791f2f3c192aa9b3152cc7e4e0d499e9a65cd2281769b7913057b81d90a'
SOURCES={'UPC Jacket':'56H4_GTR_R64_E1_External_Pilot_PRIVATE_Evidence.zip','Hell Bridge':'56H4_GTR_R64_E2_HellBridge_Partition_Replay_PRIVATE.zip'}
METHODS=('coupled','ind')
def sha(b):return hashlib.sha256(b).hexdigest()
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def read(z,n):return list(csv.DictReader(io.StringIO(z.read(n).decode('utf-8-sig'))))
def key(r):return (r['record'],r['policy'],int(r['parent']))
def bits(v):return [(v>>j)&1 for j in range(16)]
def mask(v):return sum(x<<j for j,x in enumerate(v))
def write(p,rs):
    with p.open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rs[0]),lineterminator='\n');w.writeheader();w.writerows(rs)
def manifests(z):
    assert z.testzip() is None
    count=0
    for l in z.read('SHA256SUMS.txt').decode().splitlines():
        if l.strip():
            h,n=l.split('  ',1);assert sha(z.read(n))==h,n;count+=1
    return count

def dualcheck(A,B,C,D,c,p):
    y=list(map(F,p['y']));z=list(map(F,p['z']));assert len(y)==len(A)==len(B) and len(z)==len(C)==len(D);assert all(t<=0 for t in z)
    for j in range(16):assert sum(a[j]*v for a,v in zip(A,y))+sum(a[j]*v for a,v in zip(C,z))<=c[j]
    val=math.ceil(dot(B,y)+dot(D,z));assert val==p['bound'];return val

def dualgen(A,B,C,D,c):
    from scipy.optimize import linprog
    r=linprog(c,A_ub=C,b_ub=D,A_eq=A,b_eq=B,bounds=(0,None),method='highs');assert r.success,r.message
    y=[F(float(v)).limit_denominator(1000000) for v in r.eqlin.marginals];z=[F(float(v)).limit_denominator(1000000) for v in r.ineqlin.marginals]
    p={'y':list(map(str,y)),'z':list(map(str,z)),'bound':math.ceil(dot(B,y)+dot(D,z))};dualcheck(A,B,C,D,c,p);return p

def feasible(A,B,C,D,x):return len(x)==16 and all(type(v)==int and v>=0 for v in x) and [dot(a,x) for a in A]==B and all(dot(a,x)<=d for a,d in zip(C,D))

def incidence(p,q):
    n=int(p['rows']);m=n-int(p['knots']);last=n-1;assert m>0 and p['verified']=='PASS'
    W=[(j*last//8,(j+4)*last//8) for j in range(5)]
    pairs={f'{i}-{j}':(W[i],W[j]) for i,j in itertools.combinations(range(5),2)};pairs.update({'first-full':(W[0],(0,last)),'middle-full':(W[2],(0,last))})
    assert len(q)==36 and {(r['metric'],r['query']) for r in q}==set(itertools.product(('abs','square','exceedance'),pairs))
    ends=sorted({t for a in pairs.values() for w in a for t in w}|{0,last});assert len(ends)==9
    A=[[1]*16];B=[m];C=[[int(j%8==i) for j in range(16)] for i in range(8)];D=[b-a-int(a==0) for a,b in zip(ends,ends[1:])]
    ms={method:[] for method in METHODS};ns={method:[] for method in METHODS}
    for r in q:
        (a,b),(c,d)=pairs[r['query']];assert r['A']==f'{a}:{b}' and r['B']==f'{c}:{d}' and r['base']==p['base'] and r['source']==p['source']
        for method in ('ind','coupled'): # matches original constraint order
            initial=int(r[method+'_initial']);nr=int(r[method+'_rows']);assert initial in (0,1) and 0<=nr<=m and (nr==0)==bool(initial)
            s=[]
            for t,u in zip(ends,ends[1:]):
                def active(i):
                    x,y=int(a<=i<b),int(c<=i<d)
                    return int(x or y) if method=='ind' else int((d-c)*x!=(b-a)*y)
                assert active(t)==active(u-1);s.append(active(t))
            v=[0]*16 if initial else s+([0]*8 if r['metric']=='exceedance' else s)
            if not initial:A.append(v);B.append(nr)
            ms[method].append(mask(v));ns[method].append(nr)
        assert ms['coupled'][-1]&~ms['ind'][-1]==0 and ns['coupled'][-1]<=ns['ind'][-1]
    return A,B,C,D,ends,ms,ns

def mincover(masks, reverse=False):
    # Union states: minimal number of distinct query identities needed to reach mask.
    # Duplicate masks can be dropped for an at-most-k union problem.
    reach={0:0}
    for v in sorted(set(masks),reverse=reverse):
        for u,c in list(reach.items()):
            w=u|v;reach[w]=min(reach.get(w,37),c+1)
    return reach

def run(base,a3,out,verify=False):
    assert sha(base.read_bytes())==BASE and sha(a3.read_bytes())==A3
    out.mkdir(exist_ok=True,parents=True)
    prev=json.loads((out/'additional_duals.json').read_text()) if verify else {}
    saved={};cnt=Counter();rs=[];query_groups=defaultdict(Counter);records=defaultdict(list);g=defaultdict(list);frontiers=[]
    with zipfile.ZipFile(a3) as z:
        cnt['a3_manifest_entries']=manifests(z)
        cert={(r['source'],*key(r)):r for r in json.loads(z.read('results/certificates.json'))};assert len(cert)==320
    with zipfile.ZipFile(base) as z:
        cnt['r65_manifest_entries']=manifests(z)
        for src,fn in SOURCES.items():
            with zipfile.ZipFile(io.BytesIO(z.read(fn))) as e:
                cnt['external_manifest_entries']+=manifests(e)
                ps={key(r):r for r in read(e,'results/parent_witness.csv')};qs=defaultdict(list)
                for r in read(e,'results/comparison_ledger.csv'):qs[key(r)].append(r)
                assert ps.keys()==qs.keys()
                for pk,p in sorted(ps.items()):
                    q=qs[pk];cc=cert[(src,*pk)];A,B,C,D,ends,ms,ns=incidence(p,q);assert (A,B,C,D,ends)==tuple(cc[t] for t in ('A','B','C','D','atom_ends'));m=B[0]
                    cnt['parent_policy_cases']+=1;cnt['comparisons']+=len(q)
                    x=cc['objectives']['coupled']['min']['x'];assert feasible(A,B,C,D,x)
                    for r,n in zip(q,ns['coupled']):
                        v=query_groups[(src,pk[1],'nested' if 'full' in r['query'] else 'overlap',r['metric'])];v['queries']+=1;v['zero']+=n==0;v['partial']+=0<n<m;v['full']+=n==m;v['requested_rows']+=n;v['missing_rows_sum']+=m
                    per={}
                    for method in METHODS:
                        masks=ms[method];counts=ns[method];assert all(dot(bits(v),x)==n for v,n in zip(masks,counts));one=max(counts);full=0
                        for v in masks:full|=v
                        old=cc['objectives'][method];assert old['c']==bits(full)
                        flo=dualcheck(A,B,C,D,bits(full),old['min']);fhi=-dualcheck(A,B,C,D,[-v for v in bits(full)],old['negated_min']);cnt['inherited_duals_rechecked']+=2
                        assert 0<=one<=flo<=fhi<=m
                        reach=mincover(masks,reverse=verify);assert reach[0]==0 and full in reach
                        cnt['union_states']+=len(reach);cnt['method_cases']+=1
                        name='|'.join(map(str,(src,*pk,method)))
                        # Common endpoint shortcut: W_1 <= W_k <= W_36, independent of x.
                        if one==flo==fhi:
                            cases=[(one,one)]*36;cnt['constant_endpoint_cases']+=1
                        else:
                            countmap={0:0}
                            for v,n in zip(masks,counts):assert countmap.get(v,n)==n;countmap[v]=n
                            intervals={};sp={};cnt['nonconstant_endpoint_cases']+=1
                            for v,kmin in sorted(reach.items()):
                                if v in countmap:lo=hi=countmap[v]
                                elif v==full:lo,hi=flo,fhi
                                else:
                                    c=bits(v);neg=[-i for i in c];sk=str(v)
                                    pr=prev[name][sk] if verify else [dualgen(A,B,C,D,c),dualgen(A,B,C,D,neg)]
                                    lo=max(0,dualcheck(A,B,C,D,c,pr[0]));hi=min(m,fhi,-dualcheck(A,B,C,D,neg,pr[1]));sp[sk]=pr;cnt['new_duals_rechecked']+=2
                                assert 0<=lo<=dot(bits(v),x)<=hi<=m;intervals[v]=(lo,hi)
                            if sp:saved[name]=sp
                            # Max over all reachable masks (at most k). A k-subset can pad with unused IDs.
                            cases=[(max(lo for v,(lo,hi) in intervals.items() if reach[v]<=k),max(hi for v,(lo,hi) in intervals.items() if reach[v]<=k)) for k in range(1,37)]
                        assert cases[0]==(one,one) and cases[-1]==(flo,fhi)
                        assert all(a<=c and b<=d for (a,b),(c,d) in zip(cases,cases[1:]));assert all(lo<=hi<=m for lo,hi in cases)
                        per[method]=cases
                        for k,(lo,hi) in enumerate(cases,1):
                            row=dict(source=src,record=pk[0],policy=pk[1],parent=pk[2],method=method,k=k,missing_rows=m,worst_lo=lo,worst_hi=hi,status='NO_REQUEST' if hi==0 else 'GUARANTEED_PARTIAL' if hi<m else 'FULL_POSSIBLE_FOR_ACTUAL_COUNT' if lo==m else 'FULL_NOT_EXCLUDED')
                            rs.append(row);g[(src,pk[1],method,k)].append(row);cnt['size_cases']+=1;cnt['identified_maxima']+=lo==hi
                        lower_next=next((k for k,(lo,hi) in enumerate(cases,1) if hi==m),None)
                        upper_next=next((k for k,(lo,hi) in enumerate(cases,1) if lo==m),None)
                        frontiers.append(dict(source=src,record=pk[0],policy=pk[1],parent=pk[2],method=method,missing_rows=m,max_single=one,full_union_lo=flo,full_union_hi=fhi,first_k_full_not_excluded=lower_next,first_k_full_exists_for_actual_count=upper_next))
                    # Pointwise subset inclusion implies maximum union for coupled <= separate for actual x.
                    for a,b in zip(per['coupled'],per['ind']):assert a[0]<=b[1]
    assert cnt['comparisons']==11520 and cnt['parent_policy_cases']==320 and cnt['size_cases']==23040
    summary=[]
    for (s,p,m,k),v in sorted(g.items()):
        total=sum(r['missing_rows'] for r in v);lo=sum(r['worst_lo'] for r in v);hi=sum(r['worst_hi'] for r in v)
        c=Counter(r['status'] for r in v)
        summary.append(dict(source=s,policy=p,method=m,k=k,parents=len(v),missing_rows=total,worst_total_lo=lo,worst_total_hi=hi,worst_fraction_pct_lo=100*lo/total,worst_fraction_pct_hi=100*hi/total,no_request=c['NO_REQUEST'],guaranteed_partial=c['GUARANTEED_PARTIAL'],full_exists=c['FULL_POSSIBLE_FOR_ACTUAL_COUNT'],full_not_excluded=c['FULL_NOT_EXCLUDED']))
    query_rows=[dict(source=s,policy=p,window_family=w,metric=m,**{key:c[key] for key in ('queries','zero','partial','full','requested_rows','missing_rows_sum')}) for (s,p,w,m),c in sorted(query_groups.items())]
    assert sum(r['queries'] for r in query_rows)==11520 and all(r['zero']+r['partial']+r['full']==r['queries'] for r in query_rows)
    files={'parent_worst_case.csv':rs,'cohort_worst_case.csv':summary,'parent_full_fetch_frontier.csv':frontiers,'query_family_counts.csv':query_rows}
    if verify:
        assert prev==saved
        for name,rows in files.items():
            actual=list(csv.DictReader((out/name).open()));assert actual==[{k:'' if v is None else str(v) for k,v in r.items()} for r in rows],name
    else:
        for name,rows in files.items():write(out/name,rows)
        (out/'additional_duals.json').write_text(json.dumps(saved,sort_keys=True,separators=(',',':'))+'\n')
    qa={'status':'PASS_CONDITIONAL_FIXED_REQUEST_MODEL','checks':dict(sorted(cnt.items())),'source_sha256':BASE,'a3_sha256':A3,'scope':'Actual worst-case over subsets of distinct frozen query identities, fixed request sets, ideal parent-local reuse; bounds apply to every feasible archived count vector. No operational workload probability, packet timing, adaptive recertification, or field validation.'}
    if verify:assert qa==json.loads((out/'verification.json').read_text())
    else:(out/'verification.json').write_text(json.dumps(qa,indent=2)+'\n')
    print(json.dumps(qa,indent=2))
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('base',type=Path);a.add_argument('a3',type=Path);a.add_argument('out',type=Path);a.add_argument('--verify',action='store_true');r=a.parse_args();run(r.base,r.a3,r.out,r.verify)
