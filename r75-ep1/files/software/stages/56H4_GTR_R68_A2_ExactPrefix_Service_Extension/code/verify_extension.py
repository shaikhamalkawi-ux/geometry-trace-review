"""Independent ledger/accounting audit. Does not substitute for live replay."""
import csv, json, math, statistics, sys
from pathlib import Path
from collections import defaultdict, Counter
ROOT=Path(__file__).resolve().parents[1]
METHODS=('full','separate_prefix','coupled_scan','coupled_prefix','hybrid','trusted_answer')
REC=('MVS_P1_DS1_SM_Y_01','MVS_P1_DS1_SM_Z_01','MVS_P1_DS2_SM_Y_01')
POL=('primary_1pct','sensitivity_5pct')
read=lambda p:list(csv.DictReader(p.open()))
N=0

def check(ok):
 global N
 assert ok
 N+=1

def med(v):return statistics.median(v)
def p95(v):
 x=sorted(v);t=(len(x)-1)*.95;i=int(t);j=min(i+1,len(x)-1);return x[i]+(t-i)*(x[j]-x[i])
def save(p,rows):
 with p.open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def audit(root):
 global N
 archived=read(root/'evidence/results/parent_witness.csv');adm={v['record']:v for v in read(root/'evidence/results/source_admission.csv')};batches={v['sha256']:v for v in read(root/'evidence/results/batch_verification.csv')};groups=defaultdict(list);alltr=[];perrec=[];previous={(v['policy'],int(v['workload_size']),v['method']):v for v in read(root/'evidence/A1_controls_summary.csv')};wsets={1:{str(i) for i in range(36)},4:{';'.join(str(i) for i in range(k,k+4)) for k in range(0,36,4)},36:{';'.join(map(str,range(36)))}}
 for rec in REC:
  d=root/'results'/rec;info=json.loads((d/'verification.json').read_text());tr=read(d/'trials.csv');meta=read(d/'parent_build.csv');summary=read(d/'summary.csv');check(len(tr)==11040);check(len(meta)==20);check(len(summary)==36);check(info['source_pair_sha256']==adm[rec]['pair_sha256']);check(info['raw_batch_sha256'] in batches);check(info['archived_queries_matched']==720);check(info['initial_interval_checks']==1440);check(info['verified_query_completions']==25920)
  missing={};g=defaultdict(dict);agg=defaultdict(list);comp=0;uniq=set()
  for v in meta:
   key=(v['policy'],int(v['parent']));check(key not in missing);missing[key]=int(v['missing_rows']);a=next(a for a in archived if a['record']==rec and a['policy']==v['policy'] and a['parent']==v['parent']);check(int(a['rows'])-int(a['knots'])==missing[key]);check(a['base']==v['parent_base'])
  for v in tr:
   check(v['record']==rec);p=v['policy'];par=int(v['parent']);k=int(v['workload_size']);ids=v['query_ids'];method=v['method'];rep=int(v['repeat']);key=(p,par,k,ids,rep);check(p in POL and 0<=par<10 and k in wsets and ids in wsets[k] and method in METHODS and rep in (0,1));check((key,method) not in uniq);uniq.add((key,method));check(method not in g[key]);g[key][method]=v;agg[(p,k,method)].append(v);comp+=k
   r=int(v['rows']);ans=int(v['requested_answers']);req=int(v['request_bytes']);resp=int(v['response_bytes']);total=int(v['application_bytes']);check(req+resp==total);check(r>=0 and r<=missing[(p,par)]);check(0<=ans<=k);check((total==0)==(r+ans==0));check((req==0)==(resp==0));check((method=='trusted_answer' and r==0) or (method!='trusted_answer' and ans==0));check(v['selected']==method or (method=='hybrid' and v['selected'] in ('full','coupled_prefix')));check(all(float(v[f])>=0 for f in ('plan_ms','encode_ms','rtt_ms','client_verification_ms')));check(math.isclose(sum(float(v[f]) for f in ('plan_ms','encode_ms','rtt_ms','client_verification_ms')),float(v['measured_total_ms']),rel_tol=1e-12,abs_tol=1e-10));
   if method=='full':check(r==missing[(p,par)])
  check(comp==info['verified_query_completions']);check(len(g)==1840);check(len(agg)==36)
  for key,v in g.items():
   check(set(v)==set(METHODS));r=lambda m:int(v[m]['rows']);b=lambda m:int(v[m]['application_bytes']);check(r('coupled_prefix')<=r('separate_prefix')<=r('full'));check(r('coupled_scan')==r('coupled_prefix')==r('hybrid'));check(b('coupled_scan')==b('coupled_prefix')==b('hybrid'));check(v['hybrid']['selected']==('full' if r('coupled_prefix')==r('full') and r('coupled_prefix') else 'coupled_prefix'))
   if v['hybrid']['selected']=='full':check(b('hybrid')==b('full'))
   if key[-1]==0:
    vv=g[key[:-1]+(1,)];check(all((v[m]['rows'],v[m]['application_bytes'],v[m]['selected'])==(vv[m]['rows'],vv[m]['application_bytes'],vv[m]['selected']) for m in METHODS))
  for s in summary:
   p=s['policy'];k=int(s['workload_size']);method=s['method'];v=agg[(p,k,method)];u=[r for r in v if r['repeat']=='0'];check(len(v)==int(s['timed_trials']) and len(u)==int(s['workloads']));check(sum(int(r['rows']) for r in u)==int(s['rows']));check(sum(int(r['application_bytes']) for r in u)==int(s['application_bytes']));check(sum(int(r['requested_answers']) for r in u)==int(s['requested_answers']));check(sum(int(r['application_bytes'])>0 for r in u)==int(s['nonempty_transfers']));check(sum(r['selected']=='full' for r in u)==int(s['full_routes']));check(math.isclose(med([float(r['measured_total_ms']) for r in v]),float(s['median_total_ms']),rel_tol=1e-12));check(math.isclose(p95([float(r['measured_total_ms']) for r in v]),float(s['p95_total_ms']),rel_tol=1e-12))
   if rec==REC[0] and method in ('full','separate_prefix','coupled_prefix','trusted_answer'):
    old=previous[(p,k,{'separate_prefix':'separate','coupled_prefix':'coupled'}.get(method,method))];check(s['rows']==old['rows'] and s['application_bytes']==old['application_bytes'] and s['requested_answers']==old['requested_answers'])
  alltr.extend(tr);perrec.append(info)
  for cohort in ['all']+(['extension_only'] if rec!=REC[0] else ['A1_record']):
   for (p,k,m),v in agg.items():groups[(cohort,p,k,m)].extend(v)
 out=[]
 for (cohort,p,k,m),v in sorted(groups.items()):
  u=[r for r in v if r['repeat']=='0'];out.append(dict(cohort=cohort,policy=p,workload_size=k,method=m,workloads=len(u),timed_trials=len(v),rows=sum(int(r['rows']) for r in u),application_bytes=sum(int(r['application_bytes']) for r in u),full_routes=sum(r['selected']=='full' for r in u),median_total_ms=med([float(r['measured_total_ms']) for r in v]),p95_total_ms=p95([float(r['measured_total_ms']) for r in v]),median_verify_ms=med([float(r['client_verification_ms']) for r in v])))
 save(root/'cohort_summary.csv',out)
 ans=dict(status='PASS',ledger_checks=N,records=len(REC),extension_records=2,archived_comparisons=sum(v['archived_queries_matched'] for v in perrec),initial_intervals=sum(v['initial_interval_checks'] for v in perrec),final_intervals=sum(v['final_interval_checks'] for v in perrec),synthetic_unique_checks=2000,timed_trials=len(alltr),verified_completions=sum(v['verified_query_completions'] for v in perrec),extension_trials=sum(v['actual_timed_trials'] for v in perrec if v['record']!=REC[0]),extension_completions=sum(v['verified_query_completions'] for v in perrec if v['record']!=REC[0]),same_bytes_coupled_scan_prefix_hybrid_groups=len(alltr)//len(METHODS),A1_summary_matches=24,scope='Independent ledger accounting and deterministic byte comparison; not an independent live network execution or proof of all recorded timings.')
 (root/'audit.json').write_text(json.dumps(ans,indent=2)+'\n');print(json.dumps(ans,indent=2))
if __name__=='__main__':audit(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT)
