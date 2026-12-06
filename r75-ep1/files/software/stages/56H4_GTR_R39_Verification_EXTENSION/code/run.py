import csv, json, os, time, sys, platform
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
import numpy as np
from fractions import Fraction
from decimal import Decimal
from extract import extract
from pair_gtr import *
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results';

def run_one(meta):
    f=ROOT/'inputs'/meta['name'];raw=f.read_bytes();assert SHA(raw)==meta['sha256'];t,x,m=extract(raw);assert m['position_sha256']==meta['position_sha256'] and m['time_sha256']==meta['time_sha256'];prep=prepare(t,x);T,dx,X,P=prep;n=len(t);W=deciles(n);full=list(range(n));rows=[];detail=[];decisions=[];certs=[];record=int(meta['record_id']);src={k:meta[k] for k in ('source','sha256','publisher_md5','axis_index','position_sha256','time_sha256')}
    for Etext in POLICIES:
        E=Fraction(Decimal(Etext));s=time.perf_counter();cf,yf,df=audit(t,x,full,W,E,prep);bf,lf,sf=archive(t,full,x,src,W,Etext,cf);cc,yy,dd,kk=verify(bf,t,x,src,W,Etext,prep);assert cc==cf and dd==df and kk==full and np.array_equal(yy.view('u8'),x.view('u8'));fullbytes=len(bf)
        methods=[('full',full,0.0,cf,yf,df,bf,lf,sf)]
        for method,windows,mode in [('peak_only',[],'peak'),('global_strong',[],'strong'),('anchored_peak',W,'peak'),('direct_query',W,'direct'),('strong_query',W,'strong')]:
            st=time.perf_counter();k=propose(t,x,X,P,windows,E,mode);ptime=time.perf_counter()-st
            methods.append((method,k,ptime,None,None,None,None,None,None))
        for method,k,ptime,c,y,d,b,layout,sizes in methods:
            start=time.perf_counter();cand_k=len(k)
            if c is None:
                c,y,d=audit(t,x,k,W,E,prep);b,layout,sizes=archive(t,k,x,src,W,Etext,c);cc,yy,dd,kk=verify(b,t,x,src,W,Etext,prep);assert c==cc and d==dd and k==kk and np.array_equal(yy.view('u8'),y.view('u8'))
            can_pass=(c['global_direct'] and c['local_direct']) if method=='direct_query' else (c['global_strong'] and c['local_strong']) if method=='strong_query' else None
            cand_bytes=len(b);fallback=False;reason=''
            if method in ('direct_query','strong_query') and (not can_pass or len(k)==n or len(b)>=fullbytes):
                fallback=True;reason='PREDICATE_FAIL' if not can_pass else 'FULL_KNOTS' if len(k)==n else 'NO_BYTE_SAVING';c,y,d,b,layout,sizes,k=cf,yf,df,bf,lf,sf,full
            case=dict(record_id=record,name=meta['name'],family='SProfile' if '/SProfile/' in meta['source'] else 'SineTrajectory',peak_m=Etext,method=method)
            row=dict(**case,rows=n,knots=len(k),candidate_knots=cand_k,archive_bytes=len(b),candidate_bytes=cand_bytes,full_bytes=fullbytes,layout=layout,raw_bytes=sizes['raw'],xorplane_bytes=sizes['xorplane'],archive_sha256=SHA(b),global_direct=c['global_direct'],global_strong=c['global_strong'],peak_pass=c['peak_pass'],local_direct_checks=sum(r['direct'] for r in c['windows'][1:]),local_strong_checks=sum(r['strong'] for r in c['windows'][1:]),sign_misses=sum(r['sign'] is False for r in c['windows'][1:]),zero_references=sum(r['sign'] is None for r in c['windows'][1:]),candidate_contract_pass=can_pass,fallback=fallback,fallback_reason=reason,compressed_contract=bool(method in ('direct_query','strong_query') and not fallback and len(k)<n),peak_error_m=int(c['export_peak_num'])/int(c['export_peak_den']),proposal_s=ptime,audit_pack_reaudit_s=time.perf_counter()-start)
            rows.append(row);detail.extend(dict(**case,window_id=j,scale_pow2=c['scale_pow2'],**r) for j,r in enumerate(c['windows']));decisions.append(dict(**case,**d));certs.append(dict(**case,certificate=c,retained_indices=k,archive_sha256=SHA(b)))
            if method in ('full','direct_query','strong_query'):
                (OUT/'archives'/f'{record:02d}_{Etext}_{method}.gtr.gz').write_bytes(b)
            print(record,Etext,method,'k',len(k),'B',len(b),'checks',row['local_direct_checks'],'fallback',reason,flush=True)
    o=dict(rows=rows,windows=detail,decisions=decisions,certificates=certs);tmp=OUT/'checkpoints'/f'{record:02d}.tmp';tmp.write_text(json.dumps(o,separators=(',',':')));tmp.rename(OUT/'checkpoints'/f'{record:02d}.json');return record

def main():
    (OUT/'archives').mkdir(exist_ok=True);(OUT/'checkpoints').mkdir(exist_ok=True)
    source=json.loads((OUT/'source_admission.json').read_text());todo=[m for m in source if not (OUT/'checkpoints'/f"{m['record_id']:02d}.json").exists()];print('todo',len(todo),flush=True)
    if len(sys.argv)>1:todo=[m for m in todo if m['record_id'] in set(map(int,sys.argv[1:]))]
    with ProcessPoolExecutor(max_workers=min(4,len(todo) or 1)) as pool:
        futures={pool.submit(run_one,m):m for m in todo}
        for f in as_completed(futures):print('COMPLETE',f.result(),flush=True)
    rows=[];wins=[];decs=[];cs=[]
    for m in source:
        p=OUT/'checkpoints'/f"{m['record_id']:02d}.json"
        if not p.exists():continue
        d=json.loads(p.read_text());rows+=d['rows'];wins+=d['windows'];decs+=d['decisions'];cs+=d['certificates']
    for name,records in [('results.csv',rows),('window_audit.csv',wins),('gap_priority.csv',decs)]:
        if records:
            with (OUT/name).open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
    complete=len(rows)==11*2*6
    assert len(wins)==len(rows)*11 and len(decs)==len(rows)
    qa=dict(status='PASS' if complete else 'PARTIAL',records=len(rows)//12,source_rows=sum(m['rows'] for m in source if (OUT/'checkpoints'/f"{m['record_id']:02d}.json").exists()),scenarios=2,method_cases=len(rows),archived_selected_cases=len(rows)//2,window_records=len(wins),python=platform.python_version(),numpy=np.__version__,note='Retrospective apparatus transfer; no physical calibration or independent experimental replicate claim. All candidate payloads decoded and audits recomputed.')
    (OUT/'QA.json').write_text(json.dumps(qa,indent=2)+'\n');print(qa,flush=True)
if __name__=='__main__':main()
