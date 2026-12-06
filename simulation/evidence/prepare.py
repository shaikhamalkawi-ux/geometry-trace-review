"""Assemble and verify the frozen public simulation ZIP in a new destination."""
from pathlib import Path
import argparse,hashlib,json,zipfile,os,tempfile
root=Path(__file__).resolve().parent
m=json.loads((root/'parts.json').read_text())
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('destination',type=Path)
a=p.parse_args()
dest=a.destination.resolve()
if dest.exists(): raise SystemExit('Destination already exists; use a new directory.')
dest.parent.mkdir(parents=True,exist_ok=True)
h=lambda b:hashlib.sha256(b).hexdigest()
payload=[]
for r in m['parts']:
 b=(root/r['path']).read_bytes()
 if len(b)!=r['bytes'] or h(b)!=r['sha256']: raise SystemExit('Part identity mismatch: '+r['path'])
 payload.append(b)
b=b''.join(payload)
if len(b)!=m['bytes'] or h(b)!=m['sha256']: raise SystemExit('ZIP identity mismatch')
with tempfile.TemporaryDirectory(dir=dest.parent) as t:
 t=Path(t); z=t/m['name'];z.write_bytes(b); out=t/'extracted';out.mkdir()
 with zipfile.ZipFile(z) as f:
  names=f.namelist()
  assert len(names)==len(set(names))==m['manifest_entries']+1
  assert f.testzip() is None
  for n in names:
   q=out/n
   assert q.resolve().is_relative_to(out.resolve()) and not n.startswith('/') and '\\' not in n
   assert not n.endswith('/')
  f.extractall(out)
 manifest={}
 for line in (out/'SHA256SUMS.txt').read_text().splitlines():
  sha,name=line.split(maxsplit=1);assert name not in manifest;manifest[name]=sha
 assert set(manifest)=={n for n in names if n!='SHA256SUMS.txt'}
 assert all(h((out/name).read_bytes())==sha for name,sha in manifest.items())
 if dest.exists():raise SystemExit('Destination appeared during verification')
 os.rename(out,dest)
print('ZIP and payload manifest PASS',len(manifest))
print('Run python',dest/'verify_public.py','in the documented environment.')
