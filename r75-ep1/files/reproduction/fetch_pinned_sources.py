"""Acquire exact external source archives without redistributing them.
No install/build, no execution of downloaded code. Run from a trusted environment.
Use --offline to verify existing local copies without network access.
"""
import argparse, hashlib, json, urllib.request, zipfile
from pathlib import Path
SOURCES = [
 ('QPET_szfamily_qpet_revision_5d17cb1647caf001bd7355c617856c72c4b6475e.zip','https://codeload.github.com/JLiu-1/QPET-Artifact/zip/5d17cb1647caf001bd7355c617856c72c4b6475e','9ec031dc61a3d11cc3015245fd12e9d401522d2be1f1394e05d3d2dad248ceff',None),
 ('SymEngine_c1fc32cf0902ecd7b1a0e5369c38dd22ad75c726.zip','https://codeload.github.com/symengine/symengine/zip/c1fc32cf0902ecd7b1a0e5369c38dd22ad75c726','9b70532ec74815c847f6d6a37f439a248abf6d18f780bd445fefb7ff02605d3a',None),
 ('Safeguards_23776642_compression-safeguards-1.0.0rc1.post1.zip','https://zenodo.org/api/records/23776642/files/juntyr/compression-safeguards-1.0.0rc1.post1.zip/content','3c944959061e7471b8e7bda76ee573f93918b12ab370d1b2155916c795cb8f52','311243aab48db600fbb20eb66ff1fbe0')]
def verify(p,sha,md5):
 b=p.read_bytes()
 if hashlib.sha256(b).hexdigest()!=sha or (md5 and hashlib.md5(b).hexdigest()!=md5): raise ValueError('Source identity differs: '+str(p))
 with zipfile.ZipFile(p) as z:
  if z.testzip() is not None: raise ValueError('CRC failure: '+str(p))
def main():
 ap=argparse.ArgumentParser();ap.add_argument('destination',type=Path);ap.add_argument('--offline',action='store_true');args=ap.parse_args();d=args.destination.resolve();d.mkdir(parents=True,exist_ok=True)
 out=[]
 for name,url,h,m in SOURCES:
  p=d/name
  if not p.exists():
   if args.offline: raise FileNotFoundError(p)
   tmp=d/(name+'.partial')
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'GTR-reproduction/1'}),timeout=120) as r,tmp.open('wb') as f:
    total=0
    while (chunk:=r.read(1024*1024)):
     total+=len(chunk)
     if total>100*1024*1024: raise ValueError('unexpected source size')
     f.write(chunk)
   verify(tmp,h,m);tmp.rename(p)
  verify(p,h,m);out.append(dict(file=name,sha256=h,bytes=p.stat().st_size,url=url))
 print(json.dumps(out,indent=2))
if __name__=='__main__':main()
