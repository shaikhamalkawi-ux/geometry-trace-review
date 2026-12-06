import argparse,csv,hashlib,io,json,zipfile
from pathlib import Path
from collections import defaultdict
A1='56H4_GTR_R69_A1_Cold_Start_Exact_Review_Audit_PRIVATE.zip'
A2='56H4_GTR_R69_A2_RecordBlocked_Routing_Diagnostic_PRIVATE.zip'
def verified(z):
    assert z.testzip() is None
    entries=[line.split(maxsplit=1) for line in z.read('SHA256SUMS.txt').decode().splitlines() if line.strip()]
    for digest,name in entries: assert hashlib.sha256(z.read(name.lstrip('*'))).hexdigest()==digest,(name,digest)
    return len(entries)
def read(z,name):return list(csv.DictReader(io.StringIO(z.read(name).decode())))
def write(p,rows):
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def gate(h,s,qmax,q=None):
    assert 0<=h and 0<=s and qmax>=0 and (q is None or 0<=q<=qmax)
    u=qmax if q is None else q
    low=10 if q is not None and q>0 else 0
    high=90+24*u if u else 0
    if h+low>=s: return 'DIRECT_PROVEN',low,high
    if h+high<s: return 'COUPLED_PROVEN',low,high
    return 'HOLD_DIRECT',low,high

def key(r):return tuple(r[x] for x in ('apparatus','record','policy','parent','query_ids'))
def main(evidence,out):
    out.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(evidence/A1) as z,zipfile.ZipFile(evidence/A2) as a:
        checks={'A1_manifest_entries':verified(z),'A2_manifest_entries':verified(a)}
        src=z.read('results/cold_start_workloads.csv');assert src==a.read('source_ledger.csv');rows=read(z,'results/cold_start_workloads.csv');prior=read(a,'summary.csv')
        checks['source_ledger_sha256']=hashlib.sha256(src).hexdigest()
    assert len(rows)==5520 and len(set(map(key,rows)))==5520
    result=[]
    for r in rows:
        h,s,n,k,m,o,c,q=[int(r[f]) for f in ('held_payload_bytes','support_payload_bytes','raw_rows','knots','support_rows','coupled_online_bytes','common_bytes','coupled_rows')]
        qmax=min(n-k,m);assert 0<=q<=qmax and s<=45+16*m and h<=45+20*k
        d=c+s;g=c+h+o;assert d==int(r['support_total_bytes']) and g==int(r['coupled_total_bytes'])
        a,al,au=gate(h,s,qmax);b,bl,bu=gate(h,s,qmax,q)
        assert al<=o<=au and bl<=o<=bu
        cheap=h>=45+16*m
        rec=dict(r);rec.update(cheap_direct_proven=int(cheap),q_max=qmax,count_gate=a,plan_gate=b,plan_online_lower=bl,plan_online_upper=bu,plan_certified_saving_min=max(0,s-h-bu) if b=='COUPLED_PROVEN' else 0)
        for nm,decision in [('count',a),('plan',b)]:
            cost=g if decision=='COUPLED_PROVEN' else d
            assert cost<=d and (decision!='DIRECT_PROVEN' or d<=g) and (decision!='COUPLED_PROVEN' or g<d)
            rec[nm+'_bytes']=cost
        assert not cheap or d<=g
        rec['oracle_bytes']=min(d,g);rec['plan_saving_bytes']=d-rec['plan_bytes'];rec['plan_regret_bytes']=rec['plan_bytes']-rec['oracle_bytes'];result.append(rec)
    write(out/'dispatch_ledger.csv',result)
    groups=defaultdict(list)
    for r in result:
        for level,group in [('all','all'),('apparatus',r['apparatus']),('record',r['apparatus']+'/'+r['record']),('policy_size','/'.join([r['apparatus'],r['policy'],r['workload_size']]))]:groups[(level,group)].append(r)
    summaries=[]
    for (level,group),rs in sorted(groups.items()):
        d=sum(int(x['support_total_bytes']) for x in rs);o=sum(x['oracle_bytes'] for x in rs);p=sum(x['plan_bytes'] for x in rs);cnt=sum(x['count_bytes'] for x in rs);saved=d-p
        row=dict(level=level,group=group,n=len(rs),direct_bytes=d,oracle_bytes=o,count_gate_bytes=cnt,plan_gate_bytes=p,plan_saving_bytes=saved,plan_saving_pct=100*saved/d,oracle_capture_pct=100*saved/(d-o) if d>o else '',plan_regret_bytes=p-o,break_even_extra_bytes_per_workload=saved/len(rs),min_proven_aggregate_savings=sum(x['plan_certified_saving_min'] for x in rs),cheap_direct=sum(x['cheap_direct_proven'] for x in rs))
        for prefix in ['count','plan']:
            for label in ['DIRECT_PROVEN','COUPLED_PROVEN','HOLD_DIRECT']:row[prefix+'_'+label.lower()]=sum(x[prefix+'_gate']==label for x in rs)
        row['fallback_missed_wins']=sum(x['plan_gate']=='HOLD_DIRECT' and x['oracle_bytes']<int(x['support_total_bytes']) for x in rs)
        row['plan_losses_vs_direct']=sum(x['plan_bytes']>int(x['support_total_bytes']) for x in rs)
        summaries.append(row)
    write(out/'summary.csv',summaries)
    totals=next(x for x in summaries if x['level']=='all');a2=next(x for x in prior if x['level']=='all' and x['method']=='same_apparatus');checks.update(workloads=len(rows),records=len({r['record'] for r in rows}),parent_policy_instances=len({key(r)[:4] for r in rows}),A2_same_apparatus_bytes=int(a2['bytes']),summary=totals,status='PASS',scope='retrospective source-side byte dispatch; excludes preparation and extra metadata costs')
    (out/'QA.json').write_text(json.dumps(checks,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--evidence',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();main(a.evidence,a.out)
