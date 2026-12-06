"""R62 alternate component replay for frozen R61-Q1 evidence. Place this script in the extracted R61-Q1 evidence folder.
python reproduce_from_components.py R60_TRANSFER.zip R59_COMPLETE.zip NEW_DIRECTORY [--prepare-only | --smoke]
The original R60 archive identity is NOT reconstructed; verify exact payloads and dependencies before continuing with the original numerical workflow.
Use normal Python (not -O); numpy and h5py required.
"""
import sys,os,hashlib,json,zipfile,shutil,subprocess,csv,argparse
from pathlib import Path
H=Path(__file__).resolve().parent
p=argparse.ArgumentParser(description=__doc__);p.add_argument('r60',type=Path);p.add_argument('r59',type=Path);p.add_argument('dest',type=Path);g=p.add_mutually_exclusive_group();g.add_argument('--prepare-only',action='store_true');g.add_argument('--smoke',action='store_true');a=p.parse_args();root=a.dest.resolve();assert not root.exists();root.mkdir();r60dir=root/'r60';r58dir=root/'r58';r60dir.mkdir();r58dir.mkdir()
lock=json.loads((H/'source_lock.json').read_text())
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def checked(p,expected=None):
 if expected:assert sha(p)==expected,(p,'SHA256 mismatch')
 z=zipfile.ZipFile(p);assert len(set(z.namelist()))==len(z.namelist());assert z.testzip() is None
 for m in ['SHA256SUMS.txt','DEPENDENCY_SHA256SUMS.txt','EVIDENCE_SHA256SUMS.txt']:
  if m in z.namelist():
   for line in z.read(m).decode().splitlines():
    h,n=line.split(None,1);assert hashlib.sha256(z.read(n.strip())).hexdigest()==h,(p,m,n)
 return z
def take(z,n):
 out=root/Path(n).name
 with z.open(n) as f,out.open('wb') as g:shutil.copyfileobj(f,g)
 return out
def extract(z,d,keep=lambda n:True):
 for n in z.namelist():
  if not keep(n) or n.endswith('/'):continue
  o=(d/n).resolve();assert o.is_relative_to(d.resolve());o.parent.mkdir(parents=True,exist_ok=True)
  with z.open(n) as f,o.open('wb') as g:shutil.copyfileobj(f,g)
# R62 component preflight: the original R60 outer archive is unavailable.
# Verify all original R60 payload digests and the two exact dependency archives.
# No numerical protocol or computation is changed.
with checked(a.r60) as z:
 for n,h in lock['SHA256SUMS.txt'].items():
  assert hashlib.sha256(z.read(n)).hexdigest()==h,(n,'R60 payload hash mismatch')
 e60=take(z,'56H4_GTR_R60_Transfer_Private_Evidence.zip')
 r36=take(z,'dependencies/56H4_GTR_R36_Complete_PRIVATE_NewChat_Transfer.zip')
r59=a.r59.resolve()
assert sha(r59)==lock['DEPENDENCY_SHA256SUMS.txt']['dependencies/56H4_GTR_R59_Complete_PRIVATE_Research_Package.zip']
with checked(e60) as z:extract(z,r60dir,lambda n:n in ('transfer.py','overlap.py','opponent.py','prior_scalar_cohort.csv','admission.csv','source_lock.json'))
for n in ('transfer.py','overlap.py','opponent.py','admission.csv','prior_scalar_cohort.csv','source_lock.json'):assert sha(r60dir/n)==lock[n],n
with checked(r59,lock['DEPENDENCY_SHA256SUMS.txt']['dependencies/56H4_GTR_R59_Complete_PRIVATE_Research_Package.zip']) as z:r58=take(z,'dependencies/56H4_GTR_R58_Complete_PRIVATE_Research_Package.zip')
with checked(r58) as z:
 e58=take(z,'56H4_GTR_R58_Overlap_Committee_Private_Evidence.zip');r57=take(z,'dependencies/56H4_GTR_R57_Complete_PRIVATE_Research_Package.zip');omx=take(z,'dependencies/56H4_ET_R1_2_Private_Research_Package.zip')
with checked(e58) as z:extract(z,r58dir,lambda n:n=='source_admission.csv')
assert sha(r58dir/'source_admission.csv')==lock['R58_source_admission.csv']
with checked(omx,'dd338aa88f6399ea5114a20735bf97832fd8891360603e50c97fb00c034fa3fb') as z:extract(z,r60dir/'omx',lambda n:n=='triage.py' or n=='results/source_registry.csv' or n.startswith('work/') and n.endswith('.csv'))
with checked(r36,lock['R36_complete_sha256']) as z:
 v36=take(z,'56H4_GTR_R36_Private_Verification.zip')
with checked(v36,'d9f71bc72584328584c2e1b7d2693483414a548393109802dbd7e98d57911ea9') as z:extract(z,r60dir/'r36')
with checked(r57,'21ef635001090b1c942e0c6be7c3b4ffd3c8b465b5a0b3dee0431ef6d2766a66') as z:
 r56c=take(z,'dependencies/56H4_GTR_R56C_Complete_PRIVATE_Research_Package.zip');e57=take(z,'56H4_GTR_R57_Committee_Private_Evidence.zip')
with checked(e57) as z:extract(z,root/'r57')
subprocess.run([sys.executable,'-B',str(root/'r57/reproduce.py'),str(r56c),str(root/'prepared'),'--prepare-only'],check=True)
for n in ('PROTOCOL.md','query_math.py','run.py','freeze.sha256','summarize.py','source_lock.json'):
 shutil.copy2(H/n,root/n)
for ln in (root/'freeze.sha256').read_text().splitlines():
 h,n=ln.split(None,1);assert sha(root/n.strip())==h
print('PASS exact R60 payloads and component dependency preparation',flush=True)
if a.prepare_only:sys.exit(0)
env={**os.environ,'R60_WORK':str(r60dir),'R58_WORK':str(r58dir),'R59_REPLAY_RUN':str(root/'prepared/run'),'ET_R3_BASE':str(root/'prepared/deps/ET_R3'),'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'}
if a.smoke:
 # Fixed first record per family; no outcome-based selection. Compare all fields for those records.
 code='''import run as r, json,csv,sys
from pathlib import Path
H=Path(sys.argv[1]);M=json.loads((r.R57/'et2/provenance/source_admission.json').read_text());Q=r.R.rows(r.R60/'omx/results/source_registry.csv');out=[];adm=[]
for f,arg in [(r.darus,M[0]),(r.omx,Q[0]),(r.pamy,r.SELECT[0])]:
 a,b=f(arg);out+=a;adm+=b;print('SMOKE',f.__name__,len(a),flush=True)
for name,arr in [('ledger.csv',out),('admission.csv',adm)]:
 keys={(str(q['app']),str(q['record'])) for q in arr}
 ref=[q for q in csv.DictReader((H/name).open()) if (q['app'],q['record']) in keys]
 def key(q):return tuple(str(q[k]) for k in ('app','record','policy','parent','joint'))+tuple(str(q.get(k,'')) for k in ('metric','query'))
 assert sorted([{k:str(v) for k,v in q.items()} for q in arr],key=key)==sorted(ref,key=key),name
 print('IDENTICAL',name,len(arr),flush=True)
'''
 subprocess.run([sys.executable,'-B','-c',code,str(H)],cwd=root,env=env,check=True)
else:
 subprocess.run([sys.executable,'-B','run.py'],cwd=root,env=env,check=True);subprocess.run([sys.executable,'-B','summarize.py'],cwd=root,env=env,check=True)
 for name in ('ledger.csv','admission.csv','synthetic.json','summary.json','metric_summary.csv'):
  assert sha(root/name)==sha(H/name),name;print('BYTE IDENTICAL',name,flush=True)
