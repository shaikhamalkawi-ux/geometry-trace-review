import argparse,csv,hashlib,importlib.util,io,json,os,platform,statistics,struct,sys,time,zipfile
from pathlib import Path
from collections import defaultdict
from types import SimpleNamespace

def loadmod(path):
    spec=importlib.util.spec_from_file_location('a1codec',path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def readcsv(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))
def write(p,rs):
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
def sha(b):return hashlib.sha256(b).hexdigest()
def main(a):
    a.out.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(a.a1) as z:
        assert z.testzip() is None
        lines=z.read('SHA256SUMS.txt').decode().splitlines()
        for line in lines:
            h,n=line.split(maxsplit=1);assert sha(z.read(n.lstrip('*').removeprefix('./')))==h,n
        z.extractall(a.out/'baseline')
    base=a.out/'baseline';m=loadmod(base/'run.py');old=readcsv(base/'results/frame_ledger.csv');seen=set();unique=[]
    for r in old:
        k=tuple(r[x] for x in ('apparatus','record','policy','parent','raw_sha256'))
        if k not in seen:seen.add(k);unique.append(r)
    assert len(unique)==11118
    profs=m.PROFILES;codecs=m.CODECS;timing=[];checks=0;counter=0;clock=time.perf_counter_ns
    def encode(b,p):
        if p=='adaptive':
            cand=[b,m.gzip.compress(b,compresslevel=9,mtime=0),m.zstd(b,3),m.zstd(b,9),m.lz4.frame.compress(b,compression_level=0,store_size=True)]
            i=min(range(5),key=lambda k:len(cand[k]));payload=cand[i]
        else:
            j=codecs.index(p)
            c=m.gzip.compress(b,compresslevel=9,mtime=0) if j==1 else m.zstd(b,3 if j==2 else 9) if j in (2,3) else m.lz4.frame.compress(b,compression_level=0,store_size=True)
            i,payload=(j,c) if len(c)<len(b) else (0,b)
        return struct.pack('!I',len(payload)+1)+bytes([i])+payload
    def decode(f,n):
        assert struct.unpack('!I',f[:4])[0]==len(f)-4
        i=f[4];p=f[5:];return p if i==0 else m.gzip.decompress(p) if i==1 else m.unzstd(p,n) if i in (2,3) else m.lz4.frame.decompress(p)
    for p in profs:
        b=b'codec warmup'*1000;assert decode(encode(b,p),len(b))==b
    def sizes(b):
        nonlocal counter,checks
        r=unique[counter];assert sha(b)==r['raw_sha256'] and len(b)+5==int(r['raw']);counter+=1
        d={c:int(r[c]) for c in codecs}
        for p in profs:
            d[p+'_selected']=r[p+'_selected'];d[p+'_size']=int(r[p+'_size'])
        for rep in range(3):
            shift=(counter+rep)%len(profs);order=profs[shift:]+profs[:shift]
            for p in order:
                t0=clock();f=encode(b,p);t1=clock();dec=decode(f,len(b));t2=clock()
                assert dec==b and len(f)==d[p+'_size'] and codecs[f[4]]==d[p+'_selected'];checks+=1
                timing.append({k:r[k] for k in ('apparatus','record','policy','parent','raw_sha256')}|dict(raw_bytes=len(b),profile=p,repeat=rep,order=order.index(p),codec=codecs[f[4]],frame_bytes=len(f),encode_ns=t1-t0,decode_ns=t2-t1))
        return d
    m.sizes=sizes
    m.main(SimpleNamespace(a1=next((base/'evidence').glob('*Cold_Start*')),evidence=a.out/'extracted',bridge_dir=a.bridge_dir,upc_dir=a.upc_dir,pamy_dir=a.pamy_dir,out=a.out/'replay'))
    assert counter==11118 and checks==166770
    for n in ('frame_ledger.csv','workload_ledger.csv','summary.csv'):
        assert (a.out/'replay'/n).read_bytes()==(base/'results'/n).read_bytes(),n
    write(a.out/'frame_timings.csv',timing)
    (a.out/'QA.json').write_text(json.dumps(dict(status='PASS',baseline_manifest=len(lines),a1_sha256=sha(a.a1.read_bytes()),unique_frames=counter,roundtrip_size_codec_checks=checks,repeats=3,profiles=5,matching_ledgers=3,python=sys.version,numpy=m.np.__version__,lz4=m.lz4.__version__,libzstd=m.lib.ZSTD_versionString().decode(),platform=platform.platform(),cpu=os.cpu_count(),affinity=sorted(os.sched_getaffinity(0)),clock=time.get_clock_info('perf_counter').__dict__,scope='Measured individual encode/decode stages; workload sums are conditional accounting, not observed latency.'),indent=2)+'\n')
    print('TIMING PASS',counter,checks,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for n in ('a1','bridge-dir','upc-dir','pamy-dir','out'):p.add_argument('--'+n,type=Path,required=True)
    main(p.parse_args())
