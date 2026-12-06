#!/usr/bin/env python3
"""R65-A2: retrospective no-cache workload audit; no raw signal reads.
Run: python audit_workload.py R65.zip output_directory
Requires Python 3.9+, standard library only. The original R65 is immutable.
"""
import argparse, csv, hashlib, io, itertools, json, statistics, struct, zipfile
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

BASE_SHA='e7518e948d6b1d6133aa86ae03f19fa93698d95534acc266062acb904684ef1f'
SOURCES={
    'UPC Jacket':('56H4_GTR_R64_E1_External_Pilot_PRIVATE_Evidence.zip',4),
    'Hell Bridge':('56H4_GTR_R64_E2_HellBridge_Partition_Replay_PRIVATE.zip',12),
}
POLICIES=('primary_1pct','sensitivity_5pct')
METRICS=('abs','square','exceedance')
QUERY_NAMES={f'{i}-{j}' for i,j in itertools.combinations(range(5),2)}|{'first-full','middle-full'}
H=struct.calcsize('<4s32s32sBBIQ')
ROW_BYTES=struct.calcsize('<I')+struct.calcsize('<Idd')
assert (H,ROW_BYTES)==(82,24)
def upper(m):
    assert m>=0
    return 2*H+ROW_BYTES*m if m else 0

def sha(b):return hashlib.sha256(b).hexdigest()
def verify(z):
    assert z.testzip() is None
    count=0
    for l in z.read('SHA256SUMS.txt').decode().splitlines():
        if not l.strip():continue
        h,n=l.split('  ',1)
        assert sha(z.read(n))==h,n
        count+=1
    return count

def readcsv(z,p):return list(csv.DictReader(io.StringIO(z.read(p).decode('utf-8-sig'))))
def key(r):return r['record'],r['policy'],int(r['parent'])
def writecsv(p,rows):
    assert rows
    with p.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)

def first_cross(seq,b):
    s=0
    for i,x in enumerate(seq,1):
        s+=x
        if s>b:return i
    return None

def stats(g):
    rep=sum(r['coupled_no_cache_bytes'] for r in g)
    ub=sum(r['all_missing_once_upper_bytes'] for r in g)
    dom=[r for r in g if r['strictly_dominated_by_full_missing_upper']]
    fixed=min(rep,ub) # one policy for the entire cohort, retrospective
    hybrid=sum(min(r['coupled_no_cache_bytes'],r['all_missing_once_upper_bytes']) for r in g)
    some=[r['min_k_some_subset_crosses'] for r in dom]
    every=[r['min_k_every_subset_crosses'] for r in dom]
    return dict(parent_policy_instances=len(g),comparisons=36*len(g),
        strict_dominance_count=len(dom),unresolved_or_equal_count=len(g)-len(dom),
        coupled_no_cache_bytes=rep,all_missing_once_upper_bytes=ub,
        full_fetch_lower_bound_saving_bytes=rep-ub,
        full_fetch_lower_bound_saving_pct=round(100*(rep-ub)/rep,8) if rep else None,
        retrospective_parentwise_min_upper_bytes=hybrid,
        retrospective_parentwise_saving_lower_bound_bytes=rep-hybrid,
        retrospective_parentwise_saving_lower_bound_pct=round(100*(rep-hybrid)/rep,8) if rep else None,
        min_k_some_subset_crosses_min=min(some) if some else None,
        min_k_some_subset_crosses_median=statistics.median(some) if some else None,
        min_k_some_subset_crosses_max=max(some) if some else None,
        min_k_every_subset_crosses_min=min(every) if every else None,
        min_k_every_subset_crosses_median=statistics.median(every) if every else None,
        min_k_every_subset_crosses_max=max(every) if every else None,
        parents_some_3_or_fewer=sum(x<=3 for x in some),
        parents_every_5_or_fewer=sum(x<=5 for x in every),
        parents_every_10_or_fewer=sum(x<=10 for x in every))

def run(baseline,out):
    bb=baseline.read_bytes();assert sha(bb)==BASE_SHA
    results=[]; verified={}; input_hashes={}; row_checks=0
    with zipfile.ZipFile(io.BytesIO(bb)) as base:
        verified['R65']=verify(base)
        for source,(fn,nrec) in SOURCES.items():
            with zipfile.ZipFile(io.BytesIO(base.read(fn))) as z:
                verified[source]=verify(z)
                # Bind wire assumptions to actual source code. This is a format audit,
                # not a new serialized raw exchange measurement.
                code=z.read('external_transfer.py').decode()
                for s in ("struct.Struct('<4s32s32sBBIQ')", "struct.pack('<I',i+origin)","struct.pack('<Idd',i+origin", "min((b,gzip.compress(b,compresslevel=9,mtime=0)),key=len)"):
                    assert s in code,(source,s)
                for n in ['external_transfer.py','results/comparison_ledger.csv','results/parent_witness.csv']:
                    input_hashes[f'{source}/{n}']=sha(z.read(n))
                parents=readcsv(z,'results/parent_witness.csv'); queries=readcsv(z,'results/comparison_ledger.csv')
                assert len(parents)==nrec*20 and len(queries)==nrec*720
                pm={key(r):r for r in parents};assert len(pm)==len(parents)
                assert len({r['record'] for r in parents})==nrec
                grouped=defaultdict(list)
                for r in queries:grouped[key(r)].append(r)
                assert pm.keys()==grouped.keys()
                for k in sorted(pm):
                    p=pm[k];q=grouped[k];record,policy,parent=k
                    assert policy in POLICIES and 0<=parent<10 and p['verified']=='PASS'
                    assert len(q)==36 and {(r['metric'],r['query']) for r in q}==set(itertools.product(METRICS,QUERY_NAMES))
                    n,knots=int(p['rows']),int(p['knots']);assert n==int(p['end'])-int(p['origin'])+1 and 2<=knots<=n
                    m=n-knots;ub=upper(m);costs=[];separate=[]
                    for r in q:
                        assert r['base']==p['base'] and r['source']==p['source']
                        c,ci,ni,nn=int(r['coupled_bytes']),int(r['ind_bytes']),int(r['ind_rows']),int(r['coupled_rows'])
                        assert 0<=nn<=ni<=m and 0<=c<=ci and c<=upper(nn)<=ub and ci<=upper(ni)<=ub
                        assert (c==0)==(nn==0) and (ci==0)==(ni==0)
                        assert (c==0)==(r['coupled_initial']=='1') and (ci==0)==(r['ind_initial']=='1')
                        costs.append(c);separate.append(ci);row_checks+=1
                    ordered=sorted(costs);total=sum(costs);a=first_cross(reversed(ordered),ub);b=first_cross(ordered,ub)
                    assert (a is not None)==(b is not None)==(total>ub)
                    if a is not None:
                        assert sum(ordered[-a:])>ub and (a==1 or sum(ordered[-(a-1):])<=ub)
                        assert sum(ordered[:b])>ub and sum(ordered[:b-1])<=ub and a<=b
                    results.append(dict(source=source,record=record,policy=policy,parent=parent,rows=n,knots=knots,missing_rows=m,
                        coupled_no_cache_bytes=total,separate_no_cache_bytes=sum(separate),all_missing_once_upper_bytes=ub,
                        strictly_dominated_by_full_missing_upper=int(total>ub),strict_lower_bound_saving_bytes=max(0,total-ub),
                        min_k_some_subset_crosses=a,min_k_every_subset_crosses=b))
    assert row_checks==11520 and len(results)==320
    groups=defaultdict(list);recs=defaultdict(list)
    for r in results:
        groups[(r['source'],r['policy'])].append(r);recs[(r['source'],r['policy'],r['record'])].append(r)
    agg=[dict(source=s,policy=p,**stats(g)) for (s,p),g in sorted(groups.items())]
    rec=[dict(source=s,policy=p,record=r,**stats(g)) for (s,p,r),g in sorted(recs.items())]
    assert sum(x['strict_dominance_count'] for x in agg)==268
    assert [(a['strict_dominance_count'],a['parent_policy_instances']) for a in agg]==[(106,120),(120,120),(2,40),(40,40)]
    out.mkdir(parents=True,exist_ok=False)
    writecsv(out/'parent_workload.csv',results);writecsv(out/'cohort_summary.csv',agg);writecsv(out/'record_summary.csv',rec)
    report=dict(status='PASS_RETROSPECTIVE_NO_CACHE_BOUND_AUDIT',baseline_sha256=BASE_SHA,verified_manifest_entries=verified,input_hashes=input_hashes,
        comparison_rows_checked=row_checks,parent_policy_instances=len(results),distinct_parent_segments=160,recordings=16,strict_dominance_instances=268,
        packet_header_bytes=H,request_plus_response_bytes_per_missing_row=ROW_BYTES,
        all_missing_once_upper='0 when m=0, otherwise 164+24*m; raw uncompressed packet upper, not measured packet',cohorts=agg,
        scope='Post-hoc reuse of existing ledgers; no new recordings, no raw replay or packet measurement, no cache-aware baseline; 36 distinct constructed queries per parent-policy. Base sunk and common; no acquisition, storage, compute, latency or network framing costs. No conclusion when no strict bound crossing.')
    (out/'audit.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print('PASS',row_checks,'queries',len(results),'parent-policy instances',sum(x['strict_dominance_count'] for x in agg),'strict crossings')

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('baseline',type=Path);ap.add_argument('output',type=Path);a=ap.parse_args();run(a.baseline,a.output)
