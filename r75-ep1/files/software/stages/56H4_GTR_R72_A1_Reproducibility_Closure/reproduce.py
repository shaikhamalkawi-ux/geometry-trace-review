"""R72-A1: verify frozen codec evidence and optionally replay original frames.
No raw redistribution, no network access, no manuscript modifications.
Run with Python assertions enabled. Each output directory must be new.
"""
import argparse,hashlib,io,json,posixpath,subprocess,sys,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
R72_SHA='6954d4671b260896841499f54954c927c901c3ba85bd1aa30ec3fb30b8cab3b3'
A2_SHA='3f950850ff67766714468218c58948aa110dd44138ccf35235e47d62baff7be8'
R61_SHA='a7567370787926b8def766faf50c876dda686affcb7208db987d61471e40ad8c'
def require(ok,msg):
    if not ok: raise RuntimeError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def filehash(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def manifest(data):
    for line in data.decode().splitlines():
        if line.strip():
            h,p=line.split(maxsplit=1);yield h,p.lstrip('*').removeprefix('./')
def audit_archive(p,expected):
    require(filehash(p)==expected,'Outer archive hash mismatch: '+str(p))
    seen={};references=[];counts={'unique_zip_archives':0,'manifest_files':0,'local_manifest_entries':0,'cross_reference_entries':0}
    ref61=None
    def walk(data,name):
        nonlocal ref61
        h=sha(data)
        if h in seen:return
        seen[h]=name;counts['unique_zip_archives']+=1
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            require(z.testzip() is None,'CRC failure '+name);ns=set(z.namelist())
            if h==R61_SHA:ref61=z.read('EVIDENCE_SHA256SUMS.txt')
            for n in z.namelist():
                if n.endswith('SHA256SUMS.txt'):
                    counts['manifest_files']+=1
                    m=z.read(n)
                    if n=='evidence/R61_EVIDENCE_SHA256SUMS.txt':
                        references.append(m);continue
                    for digest,rel in manifest(m):
                        key=posixpath.normpath(posixpath.join(posixpath.dirname(n),rel))
                        require(key in ns and sha(z.read(key))==digest,'Manifest mismatch '+name+'!'+key)
                        counts['local_manifest_entries']+=1
                if n.endswith('.zip'):walk(z.read(n),name+'!'+n)
    walk(p.read_bytes(),p.name)
    if expected==R72_SHA:
        for m in references:
            require(ref61 is not None and m==ref61,'R61 cross reference mismatch');counts['cross_reference_entries']+=len(list(manifest(m)))
    else:
        # A2 alone contains an R61 manifest copy but not the entire R61 archive.
        counts['external_R61_manifest_pending_full_lineage']=len(references)
    return counts

def safe_extract(z,d):
    d.mkdir(parents=True,exist_ok=True);base=d.resolve()
    for n in z.namelist():require((d/n).resolve().is_relative_to(base),'Unsafe archive member')
    z.extractall(d)
def run(*args):subprocess.run([sys.executable,*map(str,args)],check=True)
def main():
    require(__debug__,'Do not run with -O')
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);p.add_argument('--r72',type=Path);p.add_argument('--inputs',type=Path);p.add_argument('--raw',action='store_true',help='Optional complete source-bound R71-A1 replay; may exceed short execution limits');a=p.parse_args()
    a.out=a.out.resolve();a.out.mkdir(parents=True,exist_ok=False)
    report={'scope':'Frozen timing arithmetic reproduced, not independently remeasured. Raw replay optional.'}
    if a.r72:report['full_R72_archive']=audit_archive(a.r72,R72_SHA)
    f=next((HERE/'evidence').glob('*Measured_Codec_Stage_Cost_PRIVATE.zip'));report['codec_archive']=audit_archive(f,A2_SHA)
    if a.inputs:
        checks=[]
        for q in json.loads((HERE/'source_lock.json').read_text())['files']:
            t=a.inputs/q['path'];require(t.is_file() and t.stat().st_size==q['size'] and filehash(t)==q['sha256'],'Source mismatch '+str(t));checks.append(q['path'])
        report['locked_source_files_verified']=checks
    a2=a.out/'a2'
    with zipfile.ZipFile(f) as z:safe_extract(z,a2)
    a1=a.out/'a1'
    with zipfile.ZipFile(next((a2/'evidence').glob('*Matched_Lossless_Codec_Audit_PRIVATE.zip'))) as z:safe_extract(z,a1)
    frozen=a.out/'frozen';(frozen/'replay').mkdir(parents=True)
    import shutil
    for n in ('frame_ledger.csv','workload_ledger.csv'):shutil.copyfile(a1/'results'/n,frozen/'replay'/n)
    shutil.copyfile(a2/'results/frame_timings.csv',frozen/'frame_timings.csv')
    regenerated=a.out/'regenerated';run(a2/'aggregate.py',frozen,regenerated);run(a2/'audit.py',frozen,regenerated)
    files=('workload_codec_accounting.csv','summary.csv','adaptive_vs_zstd3.csv','independent_audit.json')
    for n in files:require(filehash(regenerated/n)==filehash(a2/'results'/n),'Frozen accounting mismatch: '+n)
    report['frozen_replay']={'identical_files':list(files),'audit':json.loads((regenerated/'independent_audit.json').read_text())}
    report['raw_replay']='NOT_REQUESTED'
    if a.raw:
        require(a.inputs is not None,'--raw requires --inputs');root=a.inputs.resolve();raw=a.out/'raw_replay';run(a1/'run.py','--a1',next((a1/'evidence').glob('*Cold_Start_Exact_Review_Audit_PRIVATE.zip')),'--evidence',a.out/'raw_evidence','--bridge-dir',root/'bridge','--upc-dir',root/'upc','--pamy-dir',root/'pamy','--out',raw)
        for n in ('frame_ledger.csv','workload_ledger.csv','summary.csv'):require(filehash(raw/n)==filehash(a1/'results'/n),'Raw replay mismatch: '+n)
        report['raw_replay']='PASS_3_IDENTICAL_LEDGERS'
    (a.out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
