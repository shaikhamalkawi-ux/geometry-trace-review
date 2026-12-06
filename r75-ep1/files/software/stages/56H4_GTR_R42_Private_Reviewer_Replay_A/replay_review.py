"""Private, source-bound reviewer replay. Original scientific code is unchanged.
Usage: python replay_review.py --out NEW_DIRECTORY [--history R38_COMPLETE.zip] [--exact]
The R39/R40/R41 payload ZIPs are next to this script under payload/. --history
adds the R35/R36 saved-ledger checks from the exact R38 lineage. --exact adds
R39's independent raw arithmetic and R41's 44 source-bound arithmetic rechecks.
This is not a full historical proposal rerun; see each original README for that.
"""
from pathlib import Path
import argparse,hashlib,zipfile,subprocess,sys,stat,os,json
if sys.flags.optimize:raise SystemExit('Run without -O')
ROOT=Path(__file__).resolve().parent
LOCKS={
'56H4_GTR_R39_Verification_EXTENSION.zip':'90dafd664eeff640c5a0759d208f52ce9ed65974324820e85e41138f0718c15d',
'56H4_GTR_R40_GapBridge_PRIVATE_Research_Extension.zip':'39da509958ac3ba87da265708a9fbb76297d504b9661299fd4442dc7d4cfe543',
'56H4_GTR_R41_Verification_EXTENSION.zip':'a1203598cbc03a2c3cff07223309f30edc6b4c0e61110cd3105aa3cd03e6a195',
'56H4_GTR_R38_Complete_PRIVATE_NewChat_Transfer.zip':'3562fac9e686b5da00409722dece27d21f6444d898981614e57a2070e6becfbf'}
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def extract(p,d,lock=None):
 if lock and sha(p)!=lock:raise ValueError(f'archive hash: {p.name}')
 d.mkdir(parents=True,exist_ok=True)
 with zipfile.ZipFile(p) as z:
  names=z.namelist();assert len(names)==len(set(names)) and z.testzip() is None
  for i in z.infolist():
   assert (d/i.filename).resolve().is_relative_to(d.resolve()) and not stat.S_ISLNK(i.external_attr>>16)
  if 'SHA256SUMS.txt' in names:
   rows=z.read('SHA256SUMS.txt').decode().splitlines()
   for row in rows:
    h,n=row.split(maxsplit=1);assert hashlib.sha256(z.read(n.lstrip('*'))).hexdigest()==h,(p.name,n)
   print(p.name, 'manifest',len(rows),'PASS',flush=True)
  z.extractall(d)
def run(d,*cmd):
 print('RUN',d.name,*cmd,flush=True);subprocess.run(list(map(str,cmd)),cwd=d,check=True,env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'))
def main():
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--history',type=Path);p.add_argument('--exact',action='store_true');a=p.parse_args();o=a.out.resolve();o.mkdir(parents=True,exist_ok=False)
 for name,d in [(list(LOCKS)[0],o/'core'),(list(LOCKS)[1],o),(list(LOCKS)[2],o/'r41')]:extract(ROOT/'payload'/name,d,LOCKS[name])
 run(o/'r41',sys.executable,'code/verify_delivery.py',o/'core',o/'bridge')
 if a.exact:
  run(o/'core',sys.executable,'code/independent_verify.py');run(o,sys.executable,ROOT/'reaudit_gap.py',o/'core',o/'bridge',o/'r41')
 if a.history:
  h=o/'history';base=a.history.resolve()
  for v,child in [(38,'56H4_GTR_R37_Complete_PRIVATE_NewChat_Transfer.zip'),(37,'56H4_GTR_R36_Complete_PRIVATE_NewChat_Transfer.zip'),(36,'Parent_R35_Complete_PRIVATE_NewChat_Transfer.zip'),(35,None)]:
   d=h/f'r{v}';extract(base,d,LOCKS[list(LOCKS)[3]] if v==38 else None)
   if child:base=d/child
  for v in (35,36):
   d=h/f'r{v}';extract(d/f'56H4_GTR_R{v}_Private_Verification.zip',d/'verify');run(d/'verify',sys.executable,'code/reproduce.py' if v==35 else 'code/verify_delivery.py')
  print('R37/R38 full runtime replay remains a separate optional command documented in their exact README files.',flush=True)
 print('REVIEWER REPLAY PASS (requested scope only)',flush=True)
if __name__=='__main__':main()
