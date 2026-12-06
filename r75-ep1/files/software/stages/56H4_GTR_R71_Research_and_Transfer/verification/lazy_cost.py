"""Exact stage-reallocation diagnostic, not a new timing measurement."""
import csv,io,zipfile,hashlib,json,sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
p=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(exist_ok=True,parents=True)
with zipfile.ZipFile(p) as z:
 assert z.testzip() is None
 lines=z.read('SHA256SUMS.txt').decode().splitlines()
 for line in lines:
  h,n=line.split(maxsplit=1);assert hashlib.sha256(z.read(n)).hexdigest()==h
 def read(n):return list(csv.DictReader(io.StringIO(z.read('results/'+n+'.csv').decode())))
 parents,work=read('parent_timings'),read('workload_timings')
base=('apparatus','record','policy','parent');key=lambda r:tuple(r[x] for x in base+('repeat',));P={key(r):r for r in parents}; W=defaultdict(list)
for r in work:W[key(r)].append(r)
assert len(P)==len(W)==240 and len(work)==11040 and set(P)==set(W)
rows=[];checks=0
for k,rr in sorted(W.items()):
 p=P[k];a=int(p['parent_build_ns'])+int(p['held_encode_ns']);b=int(p['transform_ns'])+int(p['index_ns']);assert a+b==int(p['setup_ns']);checks+=1
 assert len(rr)==46 and len({r['query_ids'] for r in rr})==46;checks+=1
 needed=any(int(r['q_evaluated']) for r in rr)
 for r in rr:
  q=int(r['q_evaluated']);s=int(r['saving_bytes']);inc=int(r['increment_ns']);d=int(r['direct_bytes']);v=int(r['selected_bytes']);assert d-v==s>=0 and inc==int(r['decision_ns'])+int(r['retrieval_encode_ns']);checks+=2
  assert not int(r['coupled_chosen']) or q;checks+=1
  rows.append({**{x:r[x] for x in base+('repeat','query_ids','workload_size')},'q_evaluated':q,'coupled_chosen':int(r['coupled_chosen']),'saving_bytes':s,'prepared_ns':F(inc),'eager_shared_ns':F(inc)+F(a+b,46),'lazy_shared_ns':F(inc)+F(a+b*needed,46),'eager_fresh_ns':F(inc+a+b),'lazy_fresh_ns':F(inc+a+b*q)})
  assert rows[-1]['lazy_shared_ns']<=rows[-1]['eager_shared_ns'] and rows[-1]['lazy_fresh_ns']<=rows[-1]['eager_fresh_ns'];checks+=2
fields=['prepared','eager_shared','lazy_shared','eager_fresh','lazy_fresh']; group=defaultdict(list)
for r in rows:group[r['repeat'],r['apparatus']].append(r);group[r['repeat'],'all'].append(r)
for app in ['Bridge','Jacket','Pamy2','all']:
 group['pooled',app]=group['0',app]+group['1',app]
summary=[]
for (rep,app),rr in sorted(group.items()):
 div=2 if rep=='pooled' else 1;n=len(rr)//div;s=F(sum(r['saving_bytes'] for r in rr),div);assert s.denominator==1
 o=dict(repeat=rep,apparatus=app,workloads=n,index_needed=sum(r['q_evaluated'] for r in rr)//div,selected=sum(r['coupled_chosen'] for r in rr)//div,saving_bytes=int(s))
 for f in fields:
  ns=sum(r[f+'_ns'] for r in rr)/div;o[f+'_ns_exact']=str(ns);o[f+'_seconds']=float(ns/10**9);o[f+'_crossing_Mbps']=float(8000*s/ns) if ns>0 else 'NA'
  if s==0:assert o[f+'_crossing_Mbps']==0
 summary.append(o)
# Verify original reported pooled arithmetic against the archive's original summary.
with zipfile.ZipFile(sys.argv[1]) as z: old=list(csv.DictReader(io.StringIO(z.read('results/summary.csv').decode())))
for app in ['Bridge','Jacket','Pamy2','all']:
 r=next(r for r in summary if r['repeat']=='pooled' and r['apparatus']==app);o=next(r for r in old if r['group']==app)
 assert r['saving_bytes']==int(o['saving_bytes']);checks+=1
 for f,g in [('prepared','prepared'),('eager_shared','shared'),('eager_fresh','fresh')]:
  assert abs(r[f+'_seconds']-float(o[g+'_extra_s']))<1e-9;checks+=1
 assert r['selected']==int(o['coupled_choices']);checks+=1

def write(name,rr):
 with (out/name).open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rr[0]));w.writeheader();w.writerows(rr)
write('stage_reallocation_ledger.csv',rows);write('stage_reallocation_summary.csv',summary)
qa=dict(status='PASS',manifest_entries=len(lines),parent_repeat_instances=len(P),workload_repeat_rows=len(rows),exact_checks=checks,parents_requiring_index_per_repeat={rep:sum(any(int(r['q_evaluated']) for r in rr) for k,rr in W.items() if k[-1]==rep) for rep in ['0','1']},scope='Counterfactual subtraction of recorded transform/index stages only; no new timing or execution of lazy implementation. Setup of held representation and exact quote remains charged. No change to byte gate, queries, or outcomes.')
(out/'QA.json').write_text(json.dumps(qa,indent=2)+'\n');print(json.dumps(qa,indent=2));
for r in summary:
 if r['repeat']=='pooled':print(r)
