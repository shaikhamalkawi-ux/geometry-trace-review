import argparse,json,csv,statistics,collections,hashlib
from pathlib import Path

def main():
 p=argparse.ArgumentParser();p.add_argument('runs',type=Path);p.add_argument('out',type=Path);a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True);dirs=[a.runs/f'pass{i}_all' for i in (1,2)];ev=[];tim=[]
 for d in dirs:assert json.loads((d/'RUN_QA.json').read_text())['batches']==84
 for j in range(84):
  n=f'{j:03d}_evidence.json';b=(dirs[0]/n).read_bytes();assert b==(dirs[1]/n).read_bytes();e=json.loads(b);assert e['ordinal']==j;ev.append(e)
  for i,d in enumerate(dirs,1):
   t=json.loads((d/f'{j:03d}_timing.json').read_text());assert all(t[k]==e[k] for k in ['ordinal','scope','trace','kind','queries','rows']);t['pass_id']=i;tim.append(t)
  assert tim[-2]['order']!=tim[-1]['order']
 q=[r for e in ev for r in e['queries_result']];assert len(q)==1012 and sum(e['unresolved'] for e in ev)==88
 assert len(set((e['scope'],e['trace']) for e in ev))==66
 for r in q:assert int(r['lower'])<=int(r['reference'])<=int(r['upper'])
 s=[]
 for i in (1,2):
  for sc in ['all','UCSD','UPC','EPFL','ETH_raw_time','ETH_processed']:
   v=[r for r in tim if r['pass_id']==i and (sc=='all' or r['scope']==sc)];l=sum(r['legacy_cpu_ns'] for r in v);c=sum(r['checked_cpu_ns'] for r in v)
   s.append(dict(pass_id=i,scope=sc,batches=len(v),queries=sum(r['queries'] for r in v),legacy_cpu_s=l/1e9,checked_cpu_s=c/1e9,cpu_sum_ratio=c/l,median_paired_cpu_ratio=statistics.median(r['checked_cpu_ns']/r['legacy_cpu_ns'] for r in v),legacy_wall_s=sum(r['legacy_wall_ns'] for r in v)/1e9,checked_wall_s=sum(r['checked_wall_ns'] for r in v)/1e9,largest_checked_cpu_s=max(r['checked_cpu_ns'] for r in v)/1e9))
 for name,v in [('timing_summary.csv',s),('timing_observations.csv',tim)]:
  with (a.out/name).open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(v[0]));w.writeheader();w.writerows(v)
 qa=dict(traces=66,batches=84,queries=1012,deterministic_batch_files_byte_identical=84,initial=dict(collections.Counter(r['initial'] for r in q)),final=dict(collections.Counter(r['final'] for r in q)),block_checks_per_pass={k:sum(e['block_checks'][k] for e in ev) for k in ['archive','endpoints','completion']},unique_query_completions=88,source_files_verified_per_invocation=16,timing_observations=len(tim),evidence_sha256=hashlib.sha256(b''.join((dirs[0]/f'{j:03d}_evidence.json').read_bytes() for j in range(84))).hexdigest(),claim='local sequential in-memory receiver CPU/wall time only; no network, authentication, calibration, new instrument experiments or independent human review')
 (a.out/'FULL_QA.json').write_text(json.dumps(qa,indent=2)+'\n');print(json.dumps(qa,indent=2))
if __name__=='__main__':main()
