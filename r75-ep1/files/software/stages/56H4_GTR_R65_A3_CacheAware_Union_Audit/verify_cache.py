#!/usr/bin/env python3
"""Independent stdlib verifier: reconstruct support incidence and verify rational proofs.
No optimization library is required to verify the delivered certificates.
"""
import argparse,csv,hashlib,io,json,itertools,math,zipfile
from pathlib import Path
from collections import defaultdict
from fractions import Fraction
SHA='e7518e948d6b1d6133aa86ae03f19fa93698d95534acc266062acb904684ef1f'
SOURCES={'Hell Bridge':'56H4_GTR_R64_E2_HellBridge_Partition_Replay_PRIVATE.zip','UPC Jacket':'56H4_GTR_R64_E1_External_Pilot_PRIVATE_Evidence.zip'}
def read(z,n):return list(csv.DictReader(io.StringIO(z.read(n).decode('utf-8-sig'))))
def key(x):return (x['source'],x['record'],x['policy'],int(x['parent']))
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def upper(n):return 164+24*n if n else 0

def verify(baseline,results):
    raw=baseline.read_bytes();assert hashlib.sha256(raw).hexdigest()==SHA
    cert={key(x):x for x in json.loads((results/'certificates.json').read_text())};out={key(x):x for x in csv.DictReader((results/'parent_union_bounds.csv').open())};assert len(cert)==len(out)==320 and cert.keys()==out.keys()
    nproof=0;nrows=0;unique=0;num_equal=0;strict=0;active=0;groups=defaultdict(list)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for src,fn in SOURCES.items():
            with zipfile.ZipFile(io.BytesIO(z.read(fn))) as e:
                parents={(p['record'],p['policy'],p['parent']):p for p in read(e,'results/parent_witness.csv')};qs=defaultdict(list)
                for r in read(e,'results/comparison_ledger.csv'):qs[(r['record'],r['policy'],r['parent'])].append(r)
                assert parents.keys()==qs.keys()
                for pk,p in parents.items():
                    k=(src,pk[0],pk[1],int(pk[2]));cc=cert[k];row=out[k];q=qs[pk];nrows+=len(q);assert len(q)==36
                    last=int(p['rows'])-1;missing=last+1-int(p['knots']);assert int(row['missing_rows'])==missing
                    windows=[(tuple(map(int,r['A'].split(':'))),tuple(map(int,r['B'].split(':')))) for r in q]
                    ends=sorted({0,last}|{a for w in windows for s in w for a in s});assert ends==cc['atom_ends'];J=len(ends)-1;assert J==8
                    # Reconstruct the incidence columns by evaluating integer duration coefficients at both atom endpoints.
                    caps=[b-a-int(a==0) for a,b in zip(ends,ends[1:])];C=[[int(i==j or i==j+J) for i in range(2*J)] for j in range(J)]
                    A=[[1]*(2*J)];B=[missing];unions={'ind':[0]*(2*J),'coupled':[0]*(2*J)}
                    for r,((a,b),(c,d)) in zip(q,windows):
                        assert r['base']==p['base'] and r['source']==p['source'];assert 0<=a<b<=last and 0<=c<d<=last
                        for method in ('ind','coupled'):
                            def support(i):
                                f=int(a<=i<b);g=int(c<=i<d)
                                return int(f or g) if method=='ind' else int((d-c)*f!=(b-a)*g)
                            s=[support(l) for l in ends[:-1]];assert s==[support(h-1) for h in ends[1:]]
                            if int(r[method+'_initial']):assert int(r[method+'_rows'])==0;continue
                            v=s+([0]*J if r['metric']=='exceedance' else s);A.append(v);B.append(int(r[method+'_rows']));unions[method]=[max(x,y) for x,y in zip(unions[method],v)]
                    assert (A,B,C,caps)==(cc['A'],cc['B'],cc['C'],cc['D'])
                    unions['difference']=[a-b for a,b in zip(unions['ind'],unions['coupled'])];assert min(unions['difference'])>=0
                    for name,c in unions.items():
                        ob=cc['objectives'][name];assert c==ob['c'];bounds=[]
                        for s,label in [(1,'min'),(-1,'negated_min')]:
                            pr=ob[label];x=pr['x'];y=list(map(Fraction,pr['y']));zv=list(map(Fraction,pr['z']));cv=[s*v for v in c]
                            assert len(x)==2*J and all(type(v)==int and v>=0 for v in x);assert [dot(a,x) for a in A]==B;assert all(dot(a,x)<=b for a,b in zip(C,caps));assert len(y)==len(A) and len(zv)==len(C) and max(zv)<=0
                            for j in range(2*J):assert dot([a[j] for a in A],y)+dot([a[j] for a in C],zv)<=cv[j]
                            dual=dot(B,y)+dot(caps,zv);assert Fraction(pr['dual'])==dual;assert math.ceil(dual)==pr['bound']==pr['witness']==dot(cv,x) and pr['exact'];bounds.append(s*pr['bound']);nproof+=1
                        assert bounds==[int(row[name+'_union_lo']),int(row[name+'_union_hi'])];assert 0<=bounds[0]<=bounds[1]<=missing
                    assert int(row['coupled_union_upper_bytes'])==upper(int(row['coupled_union_hi']));assert int(row['ind_union_upper_bytes'])==upper(int(row['ind_union_hi']))
                    for m in ('ind','coupled'):
                        assert int(row[m+'_query_rows'])==sum(int(r[m+'_rows']) for r in q);assert int(row[m+'_no_cache_bytes'])==sum(int(r[m+'_bytes']) for r in q)
                    unique+=int(row['coupled_union_lo']==row['coupled_union_hi']);num_equal+=int(int(row['difference_union_hi'])==0);strict+=int(int(row['difference_union_lo'])>0);active+=int(int(row['ind_union_hi'])>0);groups[(src,pk[1])].append(row)
    assert nproof==1920 and nrows==11520 and unique==320 and num_equal+strict==320
    cohorts=[]
    for (s,p),rs in sorted(groups.items()):
        f=lambda field:sum(int(r[field]) for r in rs)
        u=f('coupled_union_hi'); il=f('ind_union_lo');iu=f('ind_union_hi');missing=f('missing_rows');c=f('coupled_no_cache_bytes');b=f('coupled_union_upper_bytes')
        act=[r for r in rs if int(r['coupled_union_hi'])>0];ia=[r for r in rs if int(r['ind_union_hi'])>0]
        cohorts.append(dict(source=s,policy=p,parents=len(rs),coupled_union=u,ind_union_range=[il,iu],missing_rows=missing,independent_union_saving_rows_range=[il-u,iu-u],independent_union_saving_pct_range=[100*(il-u)/il if il else None,100*(iu-u)/iu if iu else None],full_fetch_saving_pct=100*(missing-u)/missing if missing else None,active_coupled_parents=len(act),active_independent_parents=len(ia),full_fetch_parents_active=sum(r['coupled_union_hi']==r['missing_rows'] for r in act),same_union_parents_active_independent=sum(r['difference_union_hi']=='0' for r in ia),row_union_cap_bytes=b,old_no_cache_bytes=c,union_cap_saving_vs_no_cache_pct=100*(c-b)/c if c else None))
    print(json.dumps(dict(status='PASS',independently_reconstructed_comparisons=nrows,verified_exact_extremum_certificates=nproof,exact_coupled_union_counts=unique,equal_union_all_parents=num_equal,strict_smaller_union_parents=strict,active_independent_parents=active,cohorts=cohorts),indent=2,sort_keys=True))
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('baseline',type=Path);a.add_argument('results',type=Path);p=a.parse_args();verify(p.baseline,p.results)
