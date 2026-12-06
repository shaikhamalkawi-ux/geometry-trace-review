"""Recheck the 44 frozen R41 gap-only/joint states directly against original MAT bytes.
This is an arithmetic replay, not proposal optimization or a new experiment.
"""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import csv, hashlib, json, sys
if sys.flags.optimize: raise SystemExit('Run without -O')
core,bridge,r41=map(lambda x:Path(x).resolve(),sys.argv[1:4]);sys.path.insert(0,str(r41/'code'))
from extract import extract
from independent_ablation import independent
from pair_gtr import deciles

def check(m):
 raw=(core/'inputs'/m['name']).read_bytes();assert hashlib.sha256(raw).hexdigest()==m['sha256'];assert hashlib.md5(raw).hexdigest()==m['publisher_md5']
 t,x,z=extract(raw);assert z['time_sha256']==m['time_sha256'] and z['position_sha256']==m['position_sha256'];src={k:m[k] for k in ('source','sha256','publisher_md5','axis_index','position_sha256','time_sha256')};W=deciles(len(t));rows=[]
 for et in ('0.000005','0.000020'):
  for name,path in [('gap_only',r41/'results/archives'/f"{m['record_id']:02d}_{et}_gap_only.gtr.gz"),('joint',bridge/'results/archives'/f"{m['record_id']:02d}_{et}_gap_direct.gtr.gz")]:
   assert independent(path.read_bytes(),t,x,src,W,et,True);rows.append({'record':m['record_id'],'policy':et,'method':name,'status':'PASS'})
 return rows
if __name__=='__main__':
 ms=json.loads((core/'results/source_admission.json').read_text());assert len(ms)==11
 with ProcessPoolExecutor(max_workers=4) as pool: rows=[r for a in pool.map(check,ms) for r in a]
 assert len(rows)==44
 print(json.dumps({'status':'PASS','arithmetic_cases':len(rows),'geometry_records':len(rows)*11,'raw_mat_files':len(ms),'cases':rows},indent=2))
