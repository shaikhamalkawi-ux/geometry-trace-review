# Independently reconstruct each scenario cost using the frame ledger, then check R70 parity.
import argparse,csv,hashlib,io,json,zipfile
from collections import Counter,defaultdict
from pathlib import Path
from fractions import Fraction as F
P=['gzip9','zstd3','zstd9','lz4','adaptive'];C=['raw','gzip9','zstd3','zstd9','lz4']
K=['apparatus','record','policy','parent','query_ids'];B=['apparatus','record','policy','parent']
def read(p):
 with open(p,newline='') as f:return list(csv.DictReader(f))
def key(r,k):return tuple(r[x] for x in k)
def main(a):
 frames=read(a.results/'frame_ledger.csv');rows=read(a.results/'workload_ledger.csv');sums=read(a.results/'summary.csv');qa=json.loads((a.results/'QA.json').read_text());fc={};checks=0;unique=set();choices=Counter()
 def ck(cond):
  nonlocal checks
  assert cond;checks+=1
 for r in frames:
  k=key(r,K)+(r['frame'],);ck(k not in fc);fc[k]=r;unique.add(key(r,B)+(r['raw_sha256'],))
  for p in P:
   options=C if p=='adaptive' else ['raw',p];chosen=min(options,key=lambda x:int(r[x]));ck(r[p+'_selected']==chosen);ck(int(r[p+'_size'])==int(r[chosen]));ck(int(r[p+'_size'])<=int(r['raw']));choices[r['frame'],p,chosen]+=1
 ck(len(unique)==qa['unique_frames_within_parents']);ck(5*len(unique)==qa['codec_roundtrips'])
 with zipfile.ZipFile(a.a3) as z:orig={key(r,K):r for r in csv.DictReader(io.StringIO(z.read('results/dispatch_ledger.csv').decode()))}
 ck(len(orig)==5520);ck(len(rows)==27600);seen=set();groups=defaultdict(Counter)
 for r in rows:
  k=key(r,K);p=r['profile'];v=orig[k];ck((k,p) not in seen);seen.add((k,p));f=p+'_size';get=lambda tag:int(fc[k+(tag,)][f]) if k+(tag,) in fc else 0
  q=int(v['coupled_rows']);H=int(fc[k[:4]+('', 'held')][f]);S=get('support');cm=get('common');online=get('coupled_request')+get('coupled_response');U=0 if not q else 90+24*q;D=cm+S;G=cm+H+online;pick=int(H+U<S);sel=G if pick else D;oracle=min(D,G)
  ck(online<=U);ck(oracle<=sel<=D)
  for label,value in [('q',q),('common_bytes',cm),('held_bytes',H),('support_bytes',S),('online_bytes',online),('bound_bytes',U),('direct_bytes',D),('coupled_bytes',G),('selected_bytes',sel),('oracle_bytes',oracle),('choose',pick),('saving',D-sel),('oracle_saving',D-oracle)]:ck(int(r[label])==value)
  if p=='gzip9':
   for label,old in [('direct_bytes','support_total_bytes'),('coupled_bytes','coupled_total_bytes'),('selected_bytes','plan_bytes'),('oracle_bytes','oracle_bytes'),('saving','plan_saving_bytes')]:ck(int(r[label])==int(v[old]))
   ck(bool(pick)==(v['plan_gate']=='COUPLED_PROVEN'))
  for g in [('ALL','ALL','ALL'),(r['apparatus'],'ALL','ALL'),(r['apparatus'],r['policy'],r['workload_size'])]:
   t=groups[(p,)+g];t.update({x:int(r[x]) for x in ('direct_bytes','coupled_bytes','selected_bytes','oracle_bytes','choose','saving','oracle_saving')});t.update({'workloads':1,'wins':int(G<D),'ties':int(G==D)})
 ck(len(sums)==len(groups));
 for s in sums:
  g=groups[key(s,['profile','apparatus','policy','workload_size'])]
  for k,v in g.items():ck(int(s[k])==v)
  D=g['direct_bytes'];saved=g['saving'];o=g['oracle_saving'];ck(abs(float(s['saving_pct'])-float(F(100*saved,D)))<1e-10);ck(abs(float(s['coupled_saving_pct'])-float(F(100*(D-g['coupled_bytes']),D)))<1e-10);ck(s['oracle_capture_pct']=='NA' if o==0 else abs(float(s['oracle_capture_pct'])-float(F(100*saved,o)))<1e-10)
 g=groups[('gzip9','ALL','ALL','ALL')];ck(g['direct_bytes']==94432041);ck(g['selected_bytes']==90303323);ck(g['choose']==1131)
 # Adaptive min includes all fixed profiles, so both arms' bytes cannot increase per workload.
 by=defaultdict(dict)
 for r in rows:by[key(r,K)][r['profile']]=r
 for k,d in by.items():
  for p in P[:-1]:
   ck(int(d['adaptive']['direct_bytes'])<=int(d[p]['direct_bytes']));ck(int(d['adaptive']['coupled_bytes'])<=int(d[p]['coupled_bytes']))
 # R71 manifest integrity, no raw data written by this audit.
 with zipfile.ZipFile(a.r71) as z:
  ck(z.testzip() is None);m=z.read('PACKAGE_SHA256SUMS.txt').decode().splitlines()
  for line in m:
   h,n=line.split(maxsplit=1);ck(hashlib.sha256(z.read(n.strip().lstrip('*').removeprefix('./'))).hexdigest()==h)
 report=dict(status='PASS',checks=checks,frame_rows=len(frames),profile_workload_rows=len(rows),original_gzip_gate_rows=len(orig),r71_manifest_entries=len(m),r71_sha256=hashlib.sha256(a.r71.read_bytes()).hexdigest(),scope='Independent arithmetic/ledger verification; not second analyst or second raw encode run.')
 (a.results/'independent_audit.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--results',type=Path,required=True);p.add_argument('--a3',type=Path,required=True);p.add_argument('--r71',type=Path,required=True);main(p.parse_args())
