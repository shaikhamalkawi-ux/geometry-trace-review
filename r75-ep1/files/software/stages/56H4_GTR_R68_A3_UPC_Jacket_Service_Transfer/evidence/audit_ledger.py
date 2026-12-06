"""Independent ledger arithmetic / admission audit (not a second raw-data algorithm)."""
import csv, json, sys, itertools
from pathlib import Path
from fractions import Fraction
from collections import Counter, defaultdict
p=Path(sys.argv[1] if len(sys.argv)>1 else 'results')
R=list(csv.DictReader((p/'comparison_ledger.csv').open()))
P=list(csv.DictReader((p/'parent_witness.csv').open()))
S=list(csv.DictReader((p/'source_admission.csv').open()))
C=list(csv.DictReader((p/'summary.csv').open()))
n=0
def ck(x):
 global n
 assert x
 n+=1
def key(r):return r['record'],r['policy'],r['parent']
def v(l,u):return 1 if l>0 else -1 if u<0 else 0 if l==u==0 else None
ck(len(R)==2880);ck(len(P)==80);ck(len(S)==5);ck(sum(x['role']=='test' for x in S)==4)
ck(len({x['source'] for x in S})==5);ck(len({x['pair_sha256'] for x in S})==5)
ck(all(x['status']=='PASS' and int(x['rows'])==99097 and int(x['columns'])==24 for x in S))
parent={key(r):r for r in P};src={r['record']:r['source'] for r in S if r['role']=='test'}
ck(len(parent)==80);ck(len({(key(r),r['metric'],r['query']) for r in R})==2880)
counts=Counter(key(r) for r in R);ck(set(counts)==set(parent));ck(all(x==36 for x in counts.values()))
for r in P:
 ck(r['source']==src[r['record']]);ck(0<Fraction(r['tolerance']));ck(0<=Fraction(r['max_export_error'])<=Fraction(r['tolerance']));ck(2<=int(r['knots'])<=int(r['rows']));ck(int(r['rows'])==int(r['end'])-int(r['origin'])+1);ck(r['verified']=='PASS')
for r in R:
 q=parent[key(r)];ck(r['source']==q['source'] and r['base']==q['base']);l,u,a,b,z=map(int,(r['lo'],r['hi'],r['ind_lo'],r['ind_hi'],r['actual']));ck(a<=l<=z<=u<=b);truth=(z>0)-(z<0);ck(int(r['truth'])==truth);iv,cv=v(a,b),v(l,u);ck(int(r['ind_initial'])==int(iv is not None));ck(int(r['coupled_initial'])==int(cv is not None));ck(iv is None or iv==cv==truth);ck(cv is None or cv==truth);ck(int(r['held'])==truth or cv is None);ck(0<=int(r['oracle_rows'])<=int(r['coupled_rows'])<=int(r['ind_rows']));ck((int(r['ind_rows'])==0)==(int(r['ind_bytes'])==0)==(iv is not None));ck((int(r['coupled_rows'])==0)==(int(r['coupled_bytes'])==0)==(cv is not None));ck((int(r['direct_bytes'])==0)==(cv is not None))
for r in C:
 rr=[x for x in R if x['policy']==r['policy'] and r['record'] in ('ALL',x['record']) and r['metric'] in ('ALL',x['metric'])]
 ck(len(rr)==int(r['comparisons']));ck(sum(x['held']!=x['truth'] for x in rr)==int(r['held_errors']))
 for f in ['ind_initial','coupled_initial','ind_rows','coupled_rows','oracle_rows','ind_bytes','coupled_bytes','direct_bytes']:
  ck(sum(int(x[f]) for x in rr)==int(r[f]))
 for op,f in [(lambda a,b:a<b,'lower_byte_cases'),(lambda a,b:a>b,'higher_byte_cases'),(lambda a,b:a==b,'tie_byte_cases')]:ck(sum(op(int(x['coupled_bytes']),int(x['ind_bytes'])) for x in rr)==int(r[f]))
 a,b=int(r['ind_bytes']),int(r['coupled_bytes']);ck((a==0 and not r['saving_pct']) or (a>0 and abs(float(r['saving_pct'])-100*(1-b/a))<1e-7))
out={'status':'PASS','assertions':n,'comparisons':len(R),'parents':len(P),'source_records':len(S),'summary_rows':len(C),'scope':'Independent arithmetic and aggregation of recorded bounds and costs; not independent raw-data recomputation.'}
(p/'independent_audit.json').write_text(json.dumps(out,indent=2)+'\n');print(out)
