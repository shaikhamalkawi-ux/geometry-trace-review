"""Reconcile two R90 passes and summarize measured CPU/wall cost without changing evidence."""
import csv,json,statistics,hashlib,sys
from pathlib import Path

def main(p):
    p=Path(p);b1=(p/'pass1/evidence.json').read_bytes();b2=(p/'pass2/evidence.json').read_bytes();assert b1==b2
    ev=json.loads(b1);assert len(ev)==84;assert len({(x['scope'],x['trace']) for x in ev})==66
    assert sum(x['queries'] for x in ev)==1012 and sum(x['cache_hit'] for x in ev)==18
    counts={x:{k:sum(z[x][k] for z in ev) for k in ('archive','endpoints','completion')} for x in ('R88_checks','R90_cold_checks','R90_persistent_checks')}
    assert counts['R88_checks']==counts['R90_cold_checks']==dict(archive=43599,endpoints=1021,completion=139);assert counts['R90_persistent_checks']==dict(archive=37198,endpoints=1021,completion=139)
    vals=[q for z in ev for q in z['queries_result']];assert len(vals)==1012
    init={x:sum(q['initial']==x for q in vals) for x in 'PFU'};final={x:sum(q['final']==x for q in vals) for x in 'PFU'};assert init==dict(P=764,F=160,U=88) and final==dict(P=820,F=192,U=0);assert sum(q['exact_reference_when_completed'] is not None for q in vals)==88
    s=json.loads((p/'synthetic_QA.json').read_text());syn={k:v for k,v in s.items() if k!='inherited_R88_suite'};assert all(syn.values()) and s['inherited_R88_suite']['vertex_oracles']==500 and s['inherited_R88_suite']['outside_totals_rejected']==1000
    out=[]
    for i in (1,2):
        with (p/f'pass{i}/timing.csv').open() as f:r=list(csv.DictReader(f))
        assert len(r)==84
        for x,z in zip(r,ev):assert int(x['ordinal'])==z['ordinal'] and x['scope']==z['scope'] and (x['cache_hit']=='True')==z['cache_hit']
        groups=[('all',r),('multi_batch',[x for x in r if x['multi_batch']=='True']),('actual_hit',[x for x in r if x['cache_hit']=='True']),('miss',[x for x in r if x['cache_hit']=='False'])]+[(sc,[x for x in r if x['scope']==sc]) for sc in sorted({x['scope'] for x in r})]
        for group,rows in groups:
            a,b,c=[sum(int(x[k+'_cpu_ns']) for x in rows) for k in ('R88','R90_cold','R90_persistent')]
            row=dict(pass_id=i,group=group,batches=len(rows),traces=len({(x['scope'],x['trace']) for x in rows}),queries=sum(int(x['queries']) for x in rows),hits=sum(x['cache_hit']=='True' for x in rows),R88_cpu_ns=a,R90_cold_cpu_ns=b,R90_persistent_cpu_ns=c,R88_wall_ns=sum(int(x['R88_wall_ns']) for x in rows),R90_cold_wall_ns=sum(int(x['R90_cold_wall_ns']) for x in rows),R90_persistent_wall_ns=sum(int(x['R90_persistent_wall_ns']) for x in rows),persistent_reduction_vs_cold_pct=100*(1-c/b),persistent_reduction_vs_R88_pct=100*(1-c/a),persistent_faster_than_cold_batches=sum(int(x['R90_persistent_cpu_ns'])<int(x['R90_cold_cpu_ns']) for x in rows),persistent_faster_than_R88_batches=sum(int(x['R90_persistent_cpu_ns'])<int(x['R88_cpu_ns']) for x in rows))
            out.append(row)
    with (p/'timing_summary.csv').open('w') as f:w=csv.DictWriter(f,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
    qa=dict(batches=84,traces=66,queries=1012,actual_cache_hits=18,cache_misses=66,multi_batch_traces=18,completions=88,initial=init,final=final,checks=counts,archive_checks_saved=6401,archive_check_reduction_pct=100*6401/43599,deterministic_evidence_sha256=hashlib.sha256(b1).hexdigest(),evidence_identical=True,new_synthetic_checks=len(syn),inherited_vertex_oracles=500,inherited_impossible_totals=1000)
    (p/'QA.json').write_text(json.dumps(qa,sort_keys=True,indent=2)+'\n');print(json.dumps(qa,indent=2));print('\n',[(x['pass_id'],x['group'],round(x['persistent_reduction_vs_cold_pct'],2),x['persistent_faster_than_cold_batches']) for x in out])
if __name__=='__main__':main(sys.argv[1])
