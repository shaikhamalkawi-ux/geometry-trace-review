"""Separate ledger-level audit; not a second source or timing run."""
import csv,json,collections,math,statistics
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
read=lambda p:list(csv.DictReader(p.open()))
parents=read(ROOT/'evidence/results/parent_witness.csv');ledger=read(ROOT/'evidence/results/comparison_ledger.csv');rec='MVS_P1_DS1_SM_Y_01';parents={(r['policy'],r['parent']):r for r in parents if r['record']==rec};q=collections.defaultdict(list)
for r in ledger:
 if r['record']==rec:q[(r['policy'],r['parent'])].append(r)
assert len(parents)==20 and len(q)==20 and all(len(v)==36 for v in q.values())
checks=0;counts={};original={}
for folder in ('results','controls'):
 r=read(ROOT/folder/'trials.csv');groups=collections.defaultdict(list);expected_methods={'full','separate','coupled'}|({'trusted_answer'} if folder=='controls' else set());assert len(r)==920*3*len(expected_methods)
 for a in r:
  key=(a['policy'],a['parent']);ids=tuple(map(int,a['query_ids'].split(';')));k=int(a['workload_size']);method=a['method'];nr=int(a['rows']);b=int(a['application_bytes']);assert k==len(ids) and method in expected_methods
  p=parents[key];missing=int(p['rows'])-int(p['knots']);assert 0<=nr<=missing;assert b==int(a['request_bytes'])+int(a['response_bytes'])
  if method=='full':assert nr==missing
  elif method=='trusted_answer':assert nr==0 and int(a['requested_answers'])==sum(int(q[key][i]['coupled_initial'])==0 for i in ids)
  elif k==1:assert nr==int(q[key][ids[0]]['ind_rows' if method=='separate' else 'coupled_rows'])
  if method!='trusted_answer':assert (nr==0)==(b==0)
  for f in ('encode_ms','rtt_ms','client_verification_ms','measured_total_ms'):assert math.isfinite(float(a[f])) and float(a[f])>=0
  assert math.isclose(float(a['measured_total_ms']),sum(float(a[f]) for f in ('encode_ms','rtt_ms','client_verification_ms')),abs_tol=1e-8)
  groups[(key,ids,method)].append(a);checks+=1
 for (key,ids,method),v in groups.items():
  assert {a['repeat'] for a in v}=={'0','1','2'} and len(v)==3
  assert len({(a['rows'],a['request_bytes'],a['response_bytes']) for a in v})==1
  b=(v[0]['rows'],v[0]['application_bytes']);ident=(key,ids,method)
  if folder=='results':original[ident]=b
  elif method!='trusted_answer':assert b==original[ident]
  if method=='coupled':assert int(v[0]['rows'])<=int(groups[(key,ids,'separate')][0]['rows'])<=int(groups[(key,ids,'full')][0]['rows'])
  checks+=1
  assert len(ids) in (1,4,36)
 for key in parents:
  for method in expected_methods:
   assert {i for (j,i,m) in groups if j==key and m==method}=={(i,) for i in range(36)}|{tuple(range(i,i+4)) for i in range(0,36,4)}|{tuple(range(36))}
 for a in read(ROOT/folder/'summary.csv'):
  key=(a['policy'],a['workload_size'],a['method']);v=[x for x in r if (x['policy'],x['workload_size'],x['method'])==key];u=[x for x in v if x['repeat']=='0'];assert len(u)==int(a['workloads']) and len(v)==int(a['timed_trials']);assert sum(int(x['application_bytes']) for x in u)==int(a['application_bytes']) and sum(int(x['rows']) for x in u)==int(a['rows']);assert math.isclose(statistics.median(float(x['measured_total_ms']) for x in v),float(a['median_total_ms']),abs_tol=1e-9)
  checks+=1
 counts[folder]={'trials':len(r),'workload_method_groups':len(groups),'query_completions':sum(int(x['workload_size']) for x in r)}
print(json.dumps({'status':'PASS','ledger_rows_and_group_summary_checks':checks,'matched_repeated_and_cross_run_row_bytes':len(original),'counts':counts,'scope':'Independent aggregation and archived singleton identity checks; no new source or hardware replay, no timing reproducibility assertion.'},indent=2))
