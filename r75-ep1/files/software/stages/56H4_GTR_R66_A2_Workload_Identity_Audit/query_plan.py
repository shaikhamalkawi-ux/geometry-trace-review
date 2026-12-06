#!/usr/bin/env python3
"""Source-side fixed-request workload planning from archived counts.
No claim that counts are free at the receiver. No new packet or adaptive policy model.
"""
import argparse,csv,io,json,zipfile,itertools
from pathlib import Path
from collections import defaultdict,Counter
from audit_worst_case import BASE,A3,SOURCES,sha,read,key,incidence,bits,dot,dualcheck,feasible

def contexts(base,a3):
    assert sha(base.read_bytes())==BASE and sha(a3.read_bytes())==A3
    with zipfile.ZipFile(a3) as z:cert={(r['source'],*key(r)):r for r in json.loads(z.read('results/certificates.json'))}
    with zipfile.ZipFile(base) as z:
        for src,fn in SOURCES.items():
            with zipfile.ZipFile(io.BytesIO(z.read(fn))) as e:
                ps={key(r):r for r in read(e,'results/parent_witness.csv')};qs=defaultdict(list)
                for r in read(e,'results/comparison_ledger.csv'):qs[key(r)].append(r)
                for pk,p in sorted(ps.items()):
                    q=qs[pk];cc=cert[(src,*pk)];A,B,C,D,ends,ms,ns=incidence(p,q);assert (A,B,C,D,ends)==tuple(cc[t] for t in ('A','B','C','D','atom_ends'))
                    ids=[f"{r['metric']}:{r['query']}" for r in q];x=cc['objectives']['coupled']['min']['x'];assert feasible(A,B,C,D,x)
                    masks=ms['coupled'];counts=ns['coupled'];full=0
                    for v,n in zip(masks,counts):assert dot(bits(v),x)==n;full|=v
                    o=cc['objectives']['coupled'];assert o['c']==bits(full)
                    flo=dualcheck(A,B,C,D,bits(full),o['min']);fhi=-dualcheck(A,B,C,D,[-v for v in bits(full)],o['negated_min']);assert flo==fhi
                    known={0:0,full:flo}
                    for v,n in zip(masks,counts):assert known.get(v,n)==n;known[v]=n
                    yield (src,*pk),ids,masks,counts,B[0],known,x

def bounds(masks,counts,m,known,selected):
    u=0
    for i in selected:u|=masks[i]
    # Nonnegative counts make any known subset/superset a certified lower/upper bound.
    lo=max(n for v,n in known.items() if v&~u==0)
    hi=min(m,sum(counts[i] for i in selected),min(n for v,n in known.items() if u&~v==0))
    assert 0<=lo<=hi<=m
    return lo,hi,('NO_ROWS_REQUIRED' if hi==0 else 'SELECTIVE_ROWS_CERTIFIED' if hi<m else 'ALL_MISSING_ROWS_REQUIRED' if lo==m else 'HOLD_COMPARE_COSTS')

def main(args):
    stats=Counter();groups=defaultdict(Counter)
    for k,ids,masks,counts,m,known,x in contexts(args.base,args.a3):
        if args.self_test:
            for i in range(36):
                lo,hi,status=bounds(masks,counts,m,known,[i]);assert lo==hi==counts[i];stats['single_exact']+=1
            lo,hi,status=bounds(masks,counts,m,known,list(range(36)));assert lo==hi==max(known.values());stats['all_exact']+=1
            assert bounds(masks,counts,m,known,[])[:2]==(0,0);stats['empty_exact']+=1
            for i,j in itertools.combinations(range(36),2):
                lo,hi,status=bounds(masks,counts,m,known,[i,j]);assert lo<=dot(bits(masks[i]|masks[j]),x)<=hi;stats['pair_witness_containment']+=1;stats['pair_singleton']+=lo==hi;groups[(k[0],k[2])][status]+=1
        elif k==(args.source,args.record,args.policy,args.parent):
            if args.queries==['ALL']: selected=list(range(36))
            else:
                assert len(set(args.queries))==len(args.queries),'Duplicate IDs';selected=[ids.index(v) for v in args.queries]
            lo,hi,status=bounds(masks,counts,m,known,selected)
            print(json.dumps({'source':k[0],'record':k[1],'policy':k[2],'parent':k[3],'selected_queries':[ids[i] for i in selected],'missing_rows':m,'distinct_rows_lower':lo,'distinct_rows_upper':hi,'decision':status,'scope':'Row-count gate for frozen initial requests from source-side counts; not a measured byte/latency saving or optimal policy.'},indent=2));return
    if args.self_test:
        assert stats['single_exact']==11520 and stats['all_exact']==320 and stats['empty_exact']==320 and stats['pair_witness_containment']==201600
        print(json.dumps({'status':'PASS','checks':dict(stats),'pair_gate_counts':[dict(source=s,policy=p,**dict(c)) for (s,p),c in sorted(groups.items())],'note':'Pair containment tests use feasible archived integer count witnesses, not recovered physical row identities.'},indent=2))
    else:raise SystemExit('Parent not found; use parent_full_fetch_frontier.csv to identify exact parent.')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('base',type=Path);p.add_argument('a3',type=Path);p.add_argument('--self-test',action='store_true');p.add_argument('--source');p.add_argument('--record');p.add_argument('--policy');p.add_argument('--parent',type=int);p.add_argument('--queries',nargs='*',default=[]);main(p.parse_args())
