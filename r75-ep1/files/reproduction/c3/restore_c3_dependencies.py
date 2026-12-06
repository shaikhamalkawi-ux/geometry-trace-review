"""Stage the exact original artifacts in a new working directory; no network.
Usage: python restore_dependencies.py WORK R42.zip R44.zip QPET_evidence.zip Safeguards_wheelhouse.zip
Then extract the C3 package into WORK/evidence. Set C3_WORK=WORK, R44_ZIP, C2_ZIP, HPEZ=WORK/hpez, SG_TARGET=WORK/sg_target. Use verify_c3.py all for saved output replay. Do not overwrite archived results.
"""
from pathlib import Path
import sys,hashlib,zipfile,io,json,subprocess,os,shutil,stat
work=Path(sys.argv[1]).resolve();work.mkdir(parents=True,exist_ok=False)
paths=list(map(lambda s:Path(s).resolve(),sys.argv[2:]));assert len(paths)==4
expected=['77503d5e38021d4662b0c15f3c6d37538f6442dcb731c80d6eb4975a9500a92c','051cbdc08ca66020e1e9bc0e0a940e070632a03f09c7c34167012abc54e1a2f7','ddd573316b7785267cdf9d36415b0c76985909a4c24b674c619f917a774fda0a','ac6680dc57ef47a30f5967c92a5655adfdbe24f6deef7cd92edc2b3cc403a8ec']
sha=lambda b:hashlib.sha256(b).hexdigest()
for p,h in zip(paths,expected):assert sha(p.read_bytes())==h,p
for p in paths:
 with zipfile.ZipFile(p) as z:assert z.testzip() is None,p
with zipfile.ZipFile(paths[0]) as z:
 b=z.read('payload/56H4_GTR_R39_Verification_EXTENSION.zip');assert sha(b)=='90dafd664eeff640c5a0759d208f52ce9ed65974324820e85e41138f0718c15d'
with zipfile.ZipFile(io.BytesIO(b)) as z:
 assert z.testzip() is None;ms=json.loads(z.read('results/source_admission.json'));assert len(ms)==11 and [m['record_id'] for m in ms]==list(range(11)) and sum(m['rows'] for m in ms)==554226
 names=[n for n in z.namelist() if n.startswith('code/') and n.endswith('.py')]+['results/source_admission.json']+['inputs/'+m['name'] for m in ms]
 for n in names:
  p=(work/'darus'/n).resolve();assert p.is_relative_to(work/'darus');p.parent.mkdir(exist_ok=True,parents=True);p.write_bytes(z.read(n))
 assert all(sha((work/'darus'/'inputs'/m['name']).read_bytes())==m['sha256'] and hashlib.md5((work/'darus'/'inputs'/m['name']).read_bytes()).hexdigest()==m['publisher_md5'] for m in ms)
with zipfile.ZipFile(paths[2]) as z:
 b=z.read('hpez');assert sha(b)=='9c7f0314fba598873c700eb8ca7cb94ad32ad6de0e5080959fa557e354efd153';p=work/'hpez';p.write_bytes(b);p.chmod(0o700)
with zipfile.ZipFile(paths[3]) as z:
 m=json.loads(z.read('wheelhouse_manifest.json'));w=work/'wheels';w.mkdir();assert len(m['wheels'])==7
 for a in m['wheels']:
  n=a['name'];assert Path(n).name==n;b=z.read('wheelhouse/'+n);assert len(b)==a['bytes'] and sha(b)==a['sha256'];(w/n).write_bytes(b)
subprocess.run([sys.executable,'-m','pip','install','--no-index','--no-deps','--target',str(work/'sg_target'),*map(str,sorted(w.glob('*.whl')))],check=True)
subprocess.run([sys.executable,'-I','-S','-c',f"import sys;sys.path.insert(0,{str(work/'sg_target')!r});import numpy,compression_safeguards;assert numpy.__version__=='2.4.6'"],check=True)
print('Staged exact locked dependencies. HPEZ binary is platform-specific; verify its dynamic libraries, or rebuild from pinned source as in the C1 evidence. R44_ZIP='+str(paths[1]))
