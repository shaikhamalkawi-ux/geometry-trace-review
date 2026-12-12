#!/usr/bin/env python3
"""Extract only figure inputs from the verified private EP1 saved-ledger capsule.
No source measurements, new queries or numerical model changes.
Usage: python prepare_visual_data.py /path/to/extracted_EP1_capsule [output.json]
"""
import csv, json, sys, hashlib
from pathlib import Path
from fractions import Fraction as Q
from collections import Counter
P=Path(sys.argv[1]); I=P/'inputs'
reg={r['packaged_path']:r for r in json.loads((P/'SOURCE_MEMBER_REGISTER.json').read_text())}
used={}
def get(rel):
    path='inputs/'+rel; b=(P/path).read_bytes(); h=hashlib.sha256(b).hexdigest(); assert h==reg[path]['sha256'] and len(b)==reg[path]['size']; used[path]=h;return list(csv.DictReader(b.decode().splitlines()))
q=get('R85/results/receiver_queries.csv'); assert len(q)==1012
examples=[]
for a,b,ini,fin in [(5821,8150,'P','P'),(56,273,'F','F'),(1164,3492,'U','P')]:
    rr=[r for r in q if r['scope']=='UCSD' and r['trace']=='experimental/data/BB/4x4x14-NHT/spec03.csv' and int(r['a'])==a and int(r['b'])==b]; assert len(rr)==1; r=rr[0]; h=int(r['held']); assert h>0 and r['initial']==ini and r['final']==fin
    vals={k:str(Q(int(r[k]),h)) for k in ('lower','upper','reference')}; examples.append(dict(trace=r['trace'],kind=r['kind'],a=a,b=b,initial=ini,final=fin,held=h,lower=int(r['lower']),upper=int(r['upper']),reference=int(r['reference']),ratios=vals))
assert Counter(r['initial'] for r in q)=={'P':764,'F':160,'U':88}
ws=get('R85/results/wire_summary.csv'); order=['UCSD','UPC','EPFL','ETH_raw_time','ETH_processed']; assert len(ws)==5
wire=[]
for s in order:
    r=next(x for x in ws if x['scope']==s); d={k:int(r[k]) for k in ['batches','certificate_cold_zlib','direct_cold_zlib','certificate_warm_zlib','direct_warm_zlib','wins_cold_zlib','wins_warm_zlib']}; wire.append(dict(scope=s,**d))
assert sum(r['batches'] for r in wire)==84 and sum(r['wins_cold_zlib'] for r in wire)==48 and sum(r['wins_warm_zlib'] for r in wire)==84
c=get('R87/cache/cache_trace_results.csv'); assert len(c)==264
repeat=[]
for tr in sorted({r['trace'] for r in c if r['order']=='inherited' and int(r['batches'])>1}):
    g=[r for r in c if r['trace']==tr and r['order']=='inherited']; assert len(g)==2 and all(r['scope']=='UCSD' and int(r['batches'])==2 for r in g)
    repeat.append(dict(trace=tr,**{r['start']:dict(direct=int(r['direct_zlib']),certificate=int(r['cert_req2_zlib'])) for r in g}))
assert len(repeat)==18 and sum(r['cold']['direct'] for r in repeat)==3083282 and sum(r['cold']['certificate'] for r in repeat)==216549
assert all(r[m]['certificate']<r[m]['direct'] for r in repeat for m in ('cold','common_archive'))
t=get('R90/results/timing_summary.csv');cpu=[]
for g in ['all','multi_batch','actual_hit','miss']:
    for p in ('1','2'):
        r=next(x for x in t if x['group']==g and x['pass_id']==p); z={k:int(r[k]) for k in ['batches','R88_cpu_ns','R90_cold_cpu_ns','R90_persistent_cpu_ns']}; s=100*Q(z['R90_cold_cpu_ns']-z['R90_persistent_cpu_ns'],z['R90_cold_cpu_ns']); assert abs(float(s)-float(r['persistent_reduction_vs_cold_pct']))<1e-10;cpu.append(dict(group=g,pass_id=int(p),**z,saving_pct=str(s)))
d=get('R92/results/paired_comparison.csv');assert len(d)==260
paired=[]
for r in d:
    diff=100*(Q(r['relative_abs_error_time'])-Q(r['relative_abs_error_index'])); sign='improved' if diff<0 else 'worsened' if diff>0 else 'tie';assert sign==r['error_comparison']; assert r['index_conditioned']==r['time_conditioned'] and r['index_truth']==r['time_truth'];paired.append(dict(file=r['file'],a=int(r['a']),b=int(r['b']),delta_pp=str(diff),comparison=sign))
assert Counter(r['comparison'] for r in paired)=={'improved':129,'worsened':129,'tie':2}
# The sample counts come from the previously verified source-grid result, not a new time inference.
srel='inputs/R92/results/summary.json';bb=(P/srel).read_bytes();assert hashlib.sha256(bb).hexdigest()==reg[srel]['sha256'];used[srel]=reg[srel]['sha256'];s=json.loads(bb);assert (s['source_files'],s['paired_rows'],s['table_rows'])==(26,286331,1145315)
out=dict(scope='Visual re-expression of frozen ledgers only; no R93 or raw measurements.',inputs_sha256=used,examples=examples,wire=wire,repeat=repeat,cpu=cpu,paired=paired,common_grid=dict(files=s['source_files'],force_pairs=s['paired_rows'],position_samples=s['table_rows']))
p=Path(sys.argv[2]) if len(sys.argv)>2 else Path(__file__).with_name('figure_data.json');p.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print('Figure data verified:',len(used),'members,',len(examples),'examples,',len(wire),'scopes,',len(repeat),'repeated traces,',len(cpu),'CPU groups/pass,',len(paired),'paired errors')
