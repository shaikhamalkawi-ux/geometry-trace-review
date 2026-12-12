#!/usr/bin/env python3
"""R86 independent ledger-level exact arithmetic, source-lock, and accounting reconciliation.
Does not rerun compression, acquire source measurements, or establish source authenticity.
Usage: python reconcile_locked_ledgers.py --data DIR --out DIR
"""
from pathlib import Path
from collections import Counter, defaultdict
from fractions import Fraction
import csv, json, hashlib, zipfile, argparse, io

LOCK={
 '56H4_GTR_R79_JER_RESEARCH_CANDIDATE_20261208.zip':'21d1e8b2b601d90903faa88870d38fb2f9b1887658a41c202c22738dc87f8168',
 '56H4_R80_DEV2_Independent_Raw_Replay_and_Engineering_Audit.zip':'a53519e4e4279b4bc6ab29b373f7fd3033111f26b4f1d28042475c364d4b843c',
 '56H4_R81_DEV1_External_Robotic_Torque_Rotation.zip':'b812ad8f1b24454d821fec3843694f590fe435d0febce013da7baabfb4837996',
 '56H4_R81_DEV2_Ordered_Force_Displacement_Pilot.zip':'3e9b9099512fcffb62572b9e500328b8aee8c715e19768f7f48a8a15c1250db7',
 '56H4_R82_Cyclic_Rejection_and_Engineering_Evidence.zip':'9a381575c7d4832160a2187226d7a98fcb1ae0eee63ffc18fb42afa0a68b4082',
 '56H4_R82_DEV1_EPFL_ETH_Admission_Development.zip':'c9ba1b60f1535c3b020acc701b13c4487fab11be167187a3b092d58402b1d843',
 '56H4_R83_ETH_Native_Time_and_Processed_Trace_Verification.zip':'3bea35ecf9c6778fdde2e01a0ce9e7ef0598d3d172cf2cf788eb64a8fde4d569',
 '56H4_R84_Candidate_Contrast_and_Novelty_Audit.zip':'3d641ff25f5613ed76814a14c889afa8184f063af6714424b4f1504ce6051aab',
 '56H4_R85_Exact_Serialized_Engineering_Review.zip':'69ceb772a811b0ccd6b097b0d859557e11e5f38a182d795df23398a139bffe85',
}

def read(z,f): return list(csv.DictReader(io.StringIO(z.read(f).decode('utf-8-sig'))))
def sha(b): return hashlib.sha256(b).hexdigest()
def output_csv(p,rows):
 with p.open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def audit(data,out):
 out.mkdir(parents=True,exist_ok=True);zz={};manifest=[]
 for name,h in LOCK.items():
  b=(data/name).read_bytes();assert sha(b)==h,name
  z=zipfile.ZipFile(io.BytesIO(b));assert z.testzip() is None
  # Older manifests are either root or under a package root. Check every entry.
  candidates=[n for n in z.namelist() if n.endswith('SHA256SUMS.txt') and n.count('/')==0]
  assert len(candidates)==1,(name,candidates)
  lines=z.read(candidates[0]).decode().splitlines();count=0
  for line in lines:
   if not line.strip():continue
   h2,fn=line.split(maxsplit=1);fn=fn.lstrip('*').removeprefix('./');assert sha(z.read(fn))==h2,(name,fn);count+=1
  manifest.append({'archive':name,'sha256':h,'manifest_entries':count,'crc':'PASS'});zz[name]=z
 def get(prefix):return next(z for n,z in zz.items() if n.startswith(prefix))
 old={}
 def put(scope,trace,r):
  k=(scope,trace,r['kind'],int(r['a']),int(r['b']));assert k not in old,k;old[k]=r
 for r in read(get('56H4_R82_Cyclic'),'query_ledger.csv'):put('UCSD',r['specimen'],r)
 for r in read(get('56H4_R82_Cyclic'),'upc_query_ledger.csv'):put('UPC','S1_L1',r)
 for r in read(get('56H4_R82_DEV1'),'results/query_ledger.csv'):put('EPFL',r['file']+'/'+r['sheet'],r)
 for r in read(get('56H4_R83'),'results/query_ledger.csv'):
  if r['scope']=='processed_wall':put('ETH_processed',r['trace'],r)
  elif r['scope']=='raw_actuator' and r['mode']=='recorded_time':put('ETH_raw_time',r['trace'],r)
 assert len(old)==1012
 z=get('56H4_R85');new=read(z,'results/receiver_queries.csv');seen=set();totals=defaultdict(Counter);bybatch=defaultdict(Counter)
 # Independently express the acceptance set as exact rationals, rather than using the receiver's integer judge.
 def verdict(l,u,r):
  a,b=sorted((Fraction(r*20,21),Fraction(r*20,19))) if r else (Fraction(0),Fraction(0))
  return 'P' if a<=l<=u<=b else ('F' if u<a or l>b else 'U')
 def truth(w,r):
  return 'P' if (w==r==0 or w*r>0 and 20*abs(r-w)<=abs(w)) else 'F'
 for r in new:
  k=(r['scope'],r['trace'],r['kind'],int(r['a']),int(r['b']));assert k not in seen;seen.add(k);o=old[k]
  for field,oldfield in [('reference','reference'),('held','held'),('lower','conditioned_lower'),('upper','conditioned_upper'),('initial','conditioned'),('final','truth')]:assert r[field]==o[oldfield],(k,field)
  w,h,l,u=map(int,(r['reference'],r['held'],r['lower'],r['upper']));assert l<=w<=u
  assert verdict(l,u,h)==r['initial'];assert truth(w,h)==r['final']
  if r['initial']=='U':assert r['completed_reference']==r['reference']
  else:assert r['completed_reference']=='' and r['initial']==r['final']
  for c in (totals[r['scope']],bybatch[k[:3]]):
   c['queries']+=1;c['initial_'+r['initial']]+=1;c['truth_'+r['final']]+=1;c['completed']+=r['initial']=='U'
 assert seen==set(old)
 batches=read(z,'results/wire_batches.csv');sens=read(z,'results/negotiation_sensitivity.csv');summ=read(z,'results/wire_summary.csv');smap={(r['scope'],r['trace'],r['kind']):r for r in sens};assert len(smap)==len(sens)==len(batches)==84
 grouped=defaultdict(list);unique=set()
 for r in batches:
  k=(r['scope'],r['trace'],r['kind']);assert k not in unique;unique.add(k);s=smap[k];c=bybatch[k]
  for f in ['queries','initial_P','initial_F','initial_U','truth_P','truth_F']:assert int(r[f])==c[f],(k,f)
  for codec in ('plain','zlib'):
   assert int(r['certificate_cold_'+codec])==int(r['certificate_warm_'+codec])+int(r['archive_'+codec])
   assert int(s['request2_'+codec])>=0
   for t in ('cold','warm'):
    v=int(s[f'cert_{t}_{codec}']);d=int(s[f'direct_{t}_{codec}']);assert v==int(r[f'certificate_{t}_{codec}'])+int(s[f'request2_{codec}']);assert d==int(r[f'direct_{t}_{codec}']);assert (v<d)==(s[f'win_{t}_{codec}']=='True')
  grouped[r['scope']].append((r,s))
 assert unique==set(bybatch)
 rows=[];srmap={r['scope']:r for r in summ}
 for scope,g in grouped.items():
  base=srmap[scope];res={'scope':scope,'traces':len({r['trace'] for r,s in g}),'batches':len(g),**{f:totals[scope][f] for f in ('queries','truth_P','truth_F','initial_P','initial_F','initial_U','completed')}}
  for f in ('traces','batches','queries','initial_P','initial_F','initial_U'):assert res[f]==int(base[f])
  for codec in ('plain','zlib'):
   for t in ('cold','warm'):
    ck=f'certificate_{t}_{codec}';dk=f'direct_{t}_{codec}';win=f'wins_{t}_{codec}'
    res[ck]=sum(int(r[ck]) for r,s in g);res[dk]=sum(int(r[dk]) for r,s in g);res[win]=sum(int(r[ck])<int(r[dk]) for r,s in g)
    for f in (ck,dk,win):assert res[f]==int(base[f]),(scope,f)
    res[f'sensitivity_cert_{t}_{codec}']=sum(int(s[f'cert_{t}_{codec}']) for r,s in g);res[f'sensitivity_wins_{t}_{codec}']=sum(s[f'win_{t}_{codec}']=='True' for r,s in g)
   res[f'scalar_cold_{codec}']=sum(int(r['trusted_scalar_'+codec])<int(r['certificate_cold_'+codec]) for r,s in g)
   res[f'scalar_warm_{codec}']=sum(int(r['trusted_scalar_'+codec])<int(r['certificate_warm_'+codec]) for r,s in g)
  rows.append(res)
 # R84 no-gain statement checked directly against all retained pairs.
 rr=read(get('56H4_R84'),'results/contrast_ledger.csv');assert len(rr)==631
 for r in rr:
  assert r['A_lower']==r['B_lower']==r['C_lower'] and r['A_upper']==r['B_upper']==r['C_upper']
  assert int(r['C_lower'])<=int(r['reference'])<=int(r['C_upper'])
  assert r['C_sign'] in ('?',r['truth_sign'])
 output_csv(out/'reconciled_scopes.csv',rows);output_csv(out/'inherited_package_integrity.csv',manifest)
 status={'archive_count':len(manifest),'manifest_entries':sum(x['manifest_entries'] for x in manifest),'unique_prior_query_matches':len(seen),'exact_rational_verdict_matches':len(seen),'reference_containment_checks':len(seen),'completion_exact_reference_matches':sum(r['completed'] for r in rows),'batch_accounting_checks':len(batches),'contrast_endpoint_equality_checks':len(rr),'status':'PASS','scope':'Locked-ledger reconciliation; not raw data replay, network measurements, new empirical evaluation, or human review.'}
 (out/'reconciliation_QA.json').write_text(json.dumps(status,indent=2)+'\n');print(json.dumps(status,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();audit(a.data,a.out)
