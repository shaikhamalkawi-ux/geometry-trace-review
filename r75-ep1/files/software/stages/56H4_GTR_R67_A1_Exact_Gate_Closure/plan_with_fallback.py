#!/usr/bin/env python3
"""Review-only two-stage planner for the 320 archived parent-policy cases.
Fast containment gate, then exact verified stored count certificates for held pairs.
Does not support arbitrary new requests, actual row IDs, optimal communication or recertification.
"""
import argparse,json,itertools,collections,zipfile
from pathlib import Path
from query_plan import contexts,bounds
from audit_worst_case import bits,dot,dualcheck,feasible

def run(a):
    cert=json.loads(a.certificates.read_text())
    with zipfile.ZipFile(a.a3) as z: ar={(r['source'],r['record'],r['policy'],int(r['parent'])):r for r in json.loads(z.read('results/certificates.json'))}
    total=collections.Counter();verified=set();out=[]
    for k,ids,masks,counts,m,known,x in contexts(a.base,a.a3):
        if not a.self_test and k!=(a.source,a.record,a.policy,a.parent):continue
        r=ar[k];aa,bb,cc,dd=[r[t] for t in ('A','B','C','D')];assert bb[0]==m
        if a.self_test:pairs=itertools.combinations(range(36),2)
        else:
            assert len(a.queries)==2 and len(set(a.queries))==2
            pairs=[tuple(ids.index(v) for v in a.queries)]
        cache={}
        for i,j in pairs:
            lo,hi,s=bounds(masks,counts,m,known,[i,j]);first=s;used=False
            if s=='HOLD_COMPARE_COSTS':
                used=True;u=masks[i]|masks[j];name='|'.join(map(str,(*k,u)))
                if u not in cache:
                    p=cert[name];c=bits(u);neg=[-v for v in c];lo=dualcheck(aa,bb,cc,dd,c,p['min']['dual']);hi=-dualcheck(aa,bb,cc,dd,neg,p['negmax']['dual'])
                    for v,o,b in [(p['min']['x'],c,lo),(p['negmax']['x'],neg,-hi)]:assert feasible(aa,bb,cc,dd,v) and dot(o,v)==b
                    assert lo==hi and 0<lo<=m;cache[u]=(lo,hi);verified.add(name)
                lo,hi=cache[u];s='ALL_MISSING_ROWS_REQUIRED' if lo==m else 'SELECTIVE_ROWS_CERTIFIED'
            assert 0<=lo<=dot(bits(masks[i]|masks[j]),x)<=hi<=m
            total[s]+=1;total['singleton']+=lo==hi;total['fallback']+=used;total['workloads']+=1
            if not a.self_test:
                print(json.dumps(dict(source=k[0],record=k[1],policy=k[2],parent=k[3],queries=[ids[i],ids[j]],missing=m,lower=lo,upper=hi,original_gate=first,decision=s,fallback=used,scope='Archived fixed-request pairs only. No row identity or cost optimality.'),indent=2));return
    if not a.self_test:raise SystemExit('Parent not found')
    assert total['workloads']==201600 and total['fallback']==7193 and total['HOLD_COMPARE_COSTS']==0
    assert len(verified)==len(cert)==1048 and total['singleton']==186202
    print(json.dumps({'status':'PASS','counts':dict(total),'verified_fallback_masks':len(verified),'scope':'Conditional archive scope gate; no field validation or cost measurement.'},indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('base',type=Path);p.add_argument('a3',type=Path);p.add_argument('certificates',type=Path);p.add_argument('--self-test',action='store_true');p.add_argument('--source');p.add_argument('--record');p.add_argument('--policy');p.add_argument('--parent',type=int);p.add_argument('--queries',nargs='*',default=[]);run(p.parse_args())
