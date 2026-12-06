import csv,sys,hashlib,json
from pathlib import Path
p=Path(sys.argv[1]); src=Path(sys.argv[2]); x=list(csv.DictReader(src.open())); y=list(csv.DictReader((p/'routing_ledger.csv').open())); assert len(x)==len(y)==5520
keys=['apparatus','record','policy','parent','query_ids','workload_size']; tests=0
# independently compute totals by subtracting target record from full group, or target apparatus from global group.
from collections import Counter
T=Counter(); N=Counter()
for r in x:
 a,rec,pol,w=[r[k] for k in ['apparatus','record','policy','workload_size']]
 for k in [('all',w),('rec',rec,w),('app',a,w),('policy',a,pol,w),('recpol',rec,pol,w)]:
  N[k]+=1
  for m in ['support','coupled']:T[k,m]+=int(r[m+'_total_bytes'])
for r,v in zip(x,y):
 assert all(r[k]==v[k] for k in keys); tests+=1
 a,rec,pol,w=[r[k] for k in ['apparatus','record','policy','workload_size']]
 for method,k,j in [('same_apparatus',('policy',a,pol,w),('recpol',rec,pol,w)),('pooled',('all',w),('rec',rec,w)),('leave_apparatus',('all',w),('app',a,w))]:
  b=T[k,'support']-T[j,'support']; c=T[k,'coupled']-T[j,'coupled']; n=N[k]-N[j]; choice='coupled' if c<b else 'direct'
  assert (b,c,n,choice)==(int(v[method+'_train_direct']),int(v[method+'_train_coupled']),int(v[method+'_train_n']),v[method+'_choice']); tests+=1
  assert int(v[method])==int(r[('support' if choice=='direct' else 'coupled')+'_total_bytes']); tests+=1
print(json.dumps({'status':'PASS','checks':tests,'rows':len(y),'method':'group subtraction independent of direct filtering'},indent=2))
