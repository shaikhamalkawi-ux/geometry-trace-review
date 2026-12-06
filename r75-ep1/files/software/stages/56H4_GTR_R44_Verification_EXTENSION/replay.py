from pathlib import Path
import argparse,zipfile,hashlib,io,sys,subprocess,shutil,json
p=argparse.ArgumentParser();p.add_argument('parent',type=Path);p.add_argument('--regenerate',action='store_true');a=p.parse_args();r=Path(__file__).resolve().parent;sha=lambda b:hashlib.sha256(b).hexdigest()
for line in (r/'SHA256SUMS.txt').read_text().splitlines():
 h,n=line.split(None,1);assert sha((r/n).read_bytes())==h,n
b=a.parent.read_bytes();assert sha(b)=='77503d5e38021d4662b0c15f3c6d37538f6442dcb731c80d6eb4975a9500a92c';z=zipfile.ZipFile(io.BytesIO(b));assert z.testzip() is None
for n,h,sub in [('56H4_GTR_R39_Verification_EXTENSION.zip','90dafd664eeff640c5a0759d208f52ce9ed65974324820e85e41138f0718c15d','darus'),('56H4_GTR_R40_GapBridge_PRIVATE_Research_Extension.zip','39da509958ac3ba87da265708a9fbb76297d504b9661299fd4442dc7d4cfe543','r40')]:
 bb=z.read('payload/'+n);assert sha(bb)==h;zz=zipfile.ZipFile(io.BytesIO(bb));assert zz.testzip() is None;zz.extractall(r/'base'/sub)
if a.regenerate:
 for sub in ['checkpoints','archives']:
  d=r/'results'/sub
  if d.exists():shutil.rmtree(d)
 subprocess.run([sys.executable,str(r/'code/benchmark.py')],check=True,cwd=r)
subprocess.run([sys.executable,str(r/'code/verify_selected.py')],check=True,cwd=r);subprocess.run([sys.executable,str(r/'code/summarize.py')],check=True,cwd=r)
