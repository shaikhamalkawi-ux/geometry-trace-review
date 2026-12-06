import csv, hashlib, json, sys
from pathlib import Path
from collections import defaultdict
src=Path(sys.argv[1]); out=Path(sys.argv[2]); out.mkdir(exist_ok=True,parents=True)
with src.open() as f: rows=list(csv.DictReader(f))
for r in rows:
 for k in ['workload_size','parent','support_total_bytes','coupled_total_bytes','common_bytes','held_payload_bytes','coupled_online_bytes','support_payload_bytes']:r[k]=int(r[k])
 assert r['support_total_bytes']==r['common_bytes']+r['support_payload_bytes']
 assert r['coupled_total_bytes']==r['common_bytes']+r['held_payload_bytes']+r['coupled_online_bytes']
assert len(rows)==5520 and len({(r['apparatus'],r['record'],r['policy'],r['parent'],r['query_ids']) for r in rows})==5520
methods=['direct','coupled','same_apparatus','pooled','leave_apparatus','oracle']
cache={}; ledger=[]
for r in rows:
 key=tuple(r[k] for k in ('apparatus','record','policy','workload_size'))
 if key not in cache:
  a,rec,p,w=key
  sets=[[s for s in rows if s['record']!=rec and s['apparatus']==a and s['policy']==p and s['workload_size']==w], [s for s in rows if s['record']!=rec and s['workload_size']==w], [s for s in rows if s['apparatus']!=a and s['workload_size']==w]]
  ds=[]
  for train in sets:
   assert train and all(s['record']!=rec for s in train)
   b=sum(s['support_total_bytes'] for s in train); c=sum(s['coupled_total_bytes'] for s in train)
   ds.append(('coupled' if c<b else 'direct',len(train),b,c))
  cache[key]=ds
 d,c=r['support_total_bytes'],r['coupled_total_bytes']; v={k:r[k] for k in ['apparatus','record','policy','parent','query_ids','workload_size']};v.update(direct=d,coupled=c,oracle=min(d,c))
 for m,(choice,n,b,t) in zip(methods[2:5],cache[key]):v.update({m:c if choice=='coupled' else d,m+'_choice':choice,m+'_train_n':n,m+'_train_direct':b,m+'_train_coupled':t})
 assert all(v[m]>=v['oracle'] for m in methods);ledger.append(v)
def write(name,l):
 with (out/name).open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(l[0]));w.writeheader();w.writerows(l)
write('routing_ledger.csv',ledger)
summary=[]
for level,fields in [('all',[]),('apparatus',['apparatus']),('record',['apparatus','record']),('policy_workload',['apparatus','policy','workload_size'])]:
 groups=defaultdict(list)
 for v in ledger:groups[tuple(v[k] for k in fields)].append(v)
 for key,g in sorted(groups.items()):
  d=sum(v['direct'] for v in g); o=sum(v['oracle'] for v in g)
  for m in methods:
   b=sum(v[m] for v in g);summary.append(dict(level=level,group=' | '.join(map(str,key)) or 'all',method=m,n=len(g),bytes=b,saving_vs_direct_pct=100*(d-b)/d,regret_bytes=b-o,wins=sum(v[m]<v['direct'] for v in g),ties=sum(v[m]==v['direct'] for v in g),losses=sum(v[m]>v['direct'] for v in g)))
write('summary.csv',summary)
(out/'QA.json').write_text(json.dumps(dict(rows=len(rows),fold_keys=len(cache),source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),record_count=len({r['record'] for r in rows}),checks='unique workload keys; source byte identities; target record exclusion; nonempty training groups; hindsight lower bound',scope='retrospective ledger diagnostic'),indent=2)+'\n')
