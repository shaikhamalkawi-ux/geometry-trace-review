'''Matched planning-only diagnostic; not part of deterministic primary output.'''
import argparse,csv,json,platform,statistics,time,sys
from pathlib import Path
import r81_transfer as rt
from collections import defaultdict

def main():
    p=argparse.ArgumentParser();p.add_argument('--raw-dir',type=Path,required=True);p.add_argument('--ledger',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    lock=json.loads((rt.ROOT/'source_lock.json').read_text());q=list(csv.DictReader(a.ledger.open()));rows=[]
    for rec in lock['records']:
        name=rec[0];X,_=rt.acquire(a.raw_dir,rec,lock,False);_,K,_=rt.archive(X);qq=[{**r,'a':int(r['a']),'b':int(r['b'])} for r in q if r['name']==name and r['kind']=='overlap'];assert len(qq)==8
        ep={i for r in qq for i in (r['a'],r['b'])}-set(K);known=set(K)|ep;inp=rt.prior.plan_inputs(K,qq,ep,known,list(zip(K,K[1:])),qq);modes=['shorter','row','byte'];expect={m:rt.prior.plan(ep,inp,m) for m in modes}
        for rep in range(10):
            for j,m in enumerate(modes[rep%3:]+modes[:rep%3]):
                start=time.perf_counter_ns();v=rt.prior.plan(ep,inp,m);elapsed=time.perf_counter_ns()-start;assert v==expect[m];rows.append(dict(name=name,kind='overlap',objective='X',rep=rep,order=j,mode=m,ns=elapsed,rows=len(v)))
    assert len(rows)==240;rt.write_csv(a.out/'planning_timing.csv',rows)
    summary={'scope':'precomputed indices, overlap_X only; 10 repeats; no archive/network/labor','platform':platform.platform(),'python':sys.version,'runs':len(rows),'median_ns':{m:statistics.median(r['ns'] for r in rows if r['mode']==m) for m in modes},'per_record_median_ns':{r[0]:{m:statistics.median(x['ns'] for x in rows if x['name']==r[0] and x['mode']==m) for m in modes} for r in lock['records']}}
    (a.out/'timing_summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
