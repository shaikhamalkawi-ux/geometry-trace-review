import argparse, ctypes as C, ctypes.util, csv, gzip, hashlib, importlib.util, io, json, platform, struct, sys, zipfile
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import lz4, lz4.frame
PROFILES=('gzip9','zstd3','zstd9','lz4','adaptive');CODECS=('raw','gzip9','zstd3','zstd9','lz4');sha=lambda b: hashlib.sha256(b).hexdigest()
lib=C.CDLL(ctypes.util.find_library('zstd'))
for name,args,res in [('ZSTD_compressBound',[C.c_size_t],C.c_size_t),('ZSTD_compress',[C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t,C.c_int],C.c_size_t),('ZSTD_decompress',[C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t],C.c_size_t),('ZSTD_isError',[C.c_size_t],C.c_uint),('ZSTD_versionString',[],C.c_char_p)]:
    f=getattr(lib,name);f.argtypes=args;f.restype=res

def zstd(b,l):
    n=lib.ZSTD_compressBound(len(b)); dst=C.create_string_buffer(n);ret=lib.ZSTD_compress(dst,n,b,len(b),l);assert not lib.ZSTD_isError(ret);return dst.raw[:ret]
def unzstd(b,n):
    dst=C.create_string_buffer(n);ret=lib.ZSTD_decompress(dst,n,b,len(b));assert not lib.ZSTD_isError(ret) and ret==n;return dst.raw[:ret]
def sizes(b):
    cand=[b,gzip.compress(b,compresslevel=9,mtime=0),zstd(b,3),zstd(b,9),lz4.frame.compress(b,compression_level=0,store_size=True)]
    out={}
    for i,(c,payload) in enumerate(zip(CODECS,cand)):
        f=struct.pack('!I',len(payload)+1)+bytes([i])+payload;assert struct.unpack('!I',f[:4])[0]==len(f)-4 and f[4]==i;p=f[5:];decoded=p if i==0 else gzip.decompress(p) if i==1 else unzstd(p,len(b)) if i in (2,3) else lz4.frame.decompress(p);assert decoded==b;out[c]=len(f)
    for p in PROFILES:
        allowed=CODECS if p=='adaptive' else ('raw',p);c=min(allowed,key=out.__getitem__);out[p+'_selected']=c;out[p+'_size']=out[c];assert out[p+'_size']<=out['raw']
    return out

def verify(z):
    assert z.testzip() is None
    lines=z.read('SHA256SUMS.txt').decode().splitlines()
    for line in lines:
        h,n=line.split(maxsplit=1);assert sha(z.read(n.lstrip('*').removeprefix('./')))==h,n
    return len(lines)
def write(p,rows):
    with open(p,'w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def key(r):return tuple(str(r[k]) for k in ('apparatus','record','policy','parent','query_ids'))
def main(a):
    a.out.mkdir(exist_ok=False,parents=True);a.evidence.mkdir(exist_ok=False,parents=True)
    with zipfile.ZipFile(a.a1) as z:
        n1=verify(z);loader=a.evidence/'loader.py';loader.write_bytes(z.read('run.py'));old=list(csv.DictReader(io.StringIO(z.read('results/cold_start_workloads.csv').decode())));old_sources=z.read('results/source_checks.csv')
        for sub in ('A2','A3','A4'):
            n=next(n for n in z.namelist() if n.startswith('service_evidence/') and 'R68_'+sub+'_' in n)
            with zipfile.ZipFile(io.BytesIO(z.read(n))) as zz:verify(zz);zz.extractall(a.evidence/sub)
    spec=importlib.util.spec_from_file_location('loader',loader);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    orig_packet=m.packet;orig_process=m.process;orig={key(r):r for r in old};assert len(orig)==5520
    data=[];frames=[];nframes=0;parents=0;baseline_checks=0
    def wrap(*args):
        nonlocal nframes,parents,baseline_checks
        app,rec,pol,p=args[:4];rs=args[-2];start=len(rs);captured=[];cache={}
        def packet(b):
            nonlocal nframes
            f=orig_packet(b);h=sha(b)
            if h not in cache:cache[h]=sizes(b);nframes+=1
            d=cache[h];assert len(f)==d['gzip9_size'];captured.append((b[:4],h,d));return f
        m.packet=packet
        try:orig_process(*args)
        finally:m.packet=orig_packet
        parents+=1;it=iter(captured)
        def get(tag,label,qid):
            t,h,d=next(it);assert tag is None or t==tag,(t,tag)
            frames.append(dict(apparatus=app,record=rec,policy=pol,parent=p,query_ids=qid,frame=label,raw_sha256=h,**d));return d
        h=get(b'KNT1','held','');dense=get(b'DEN1','dense','')
        for r in rs[start:]:
            k=key(r);o=orig[k];assert all(str(v)==o[f] for f,v in r.items()),k;baseline_checks+=len(r)
            cm=get(None,'common',r['query_ids']);s=get(b'SUP1','support',r['query_ids']);q=int(r['coupled_rows']);q0=int(r['separate_rows']);zero={p+'_size':0 for p in PROFILES}
            req0=get(b'GET1','separate_request',r['query_ids']) if q0 else zero;res0=get(b'ROW1','separate_response',r['query_ids']) if q0 else zero
            req=get(b'GET1','coupled_request',r['query_ids']) if q else zero;res=get(b'ROW1','coupled_response',r['query_ids']) if q else zero;U=0 if q==0 else 90+24*q
            for prof in PROFILES:
                f=prof+'_size';H=h[f];S=s[f];cb=cm[f];online=req[f]+res[f];separate=req0[f]+res0[f];assert online<=U
                D=cb+S;G=cb+H+online;choose=H+U<S;selected=G if choose else D;oracle=min(D,G);assert selected<=D and selected>=oracle
                if prof=='gzip9':assert (D,G,online,H,cb,cb+H+separate,cb+dense[f])==tuple(int(r[x]) for x in ('support_total_bytes','coupled_total_bytes','coupled_online_bytes','held_payload_bytes','common_bytes','separate_total_bytes','dense_total_bytes'))
                data.append(dict(apparatus=app,record=rec,policy=pol,parent=p,query_ids=r['query_ids'],workload_size=r['workload_size'],profile=prof,q=q,common_bytes=cb,held_bytes=H,support_bytes=S,online_bytes=online,bound_bytes=U,direct_bytes=D,coupled_bytes=G,selected_bytes=selected,oracle_bytes=oracle,choose=int(choose),saving=D-selected,oracle_saving=D-oracle))
        assert next(it,None) is None
    m.process=wrap;m.main(SimpleNamespace(evidence=a.evidence,bridge_dir=a.bridge_dir,upc_dir=a.upc_dir,pamy_dir=a.pamy_dir,out=a.out/'original_replay'))
    assert (a.out/'original_replay/source_checks.csv').read_bytes()==old_sources
    assert parents==120 and len(data)==5520*len(PROFILES);write(a.out/'frame_ledger.csv',frames);write(a.out/'workload_ledger.csv',data)
    groups=defaultdict(list)
    for r in data:
        for g in [('ALL','ALL','ALL'),(r['apparatus'],'ALL','ALL'),(r['apparatus'],r['policy'],str(r['workload_size']))]:groups[(r['profile'],)+g].append(r)
    sums=[]
    for (pr,app,pol,w),g in sorted(groups.items()):
        vals={k:sum(int(r[k]) for r in g) for k in ('direct_bytes','coupled_bytes','selected_bytes','oracle_bytes','choose','saving','oracle_saving')};D=vals['direct_bytes'];S=vals['saving'];O=vals['oracle_saving'];sums.append(dict(profile=pr,apparatus=app,policy=pol,workload_size=w,workloads=len(g),**vals,saving_pct=100*S/D,coupled_saving_pct=100*(D-vals['coupled_bytes'])/D,oracle_capture_pct=100*S/O if O else 'NA',wins=sum(r['coupled_bytes']<r['direct_bytes'] for r in g),ties=sum(r['coupled_bytes']==r['direct_bytes'] for r in g)))
    write(a.out/'summary.csv',sums)
    q=dict(status='PASS',source_records=7,source_rows=237325,parents=parents,original_query_comparisons=4320,workload_alternatives=5520,profiles=len(PROFILES),profile_workload_rows=len(data),frame_occurrences=len(frames),unique_frames_within_parents=nframes,codec_roundtrips=nframes*5,original_workload_fields_checked=baseline_checks,original_archive_manifest=n1,original_archive_sha256=sha(a.a1.read_bytes()),python=sys.version,numpy=np.__version__,lz4=lz4.__version__,libzstd=lib.ZSTD_versionString().decode(),platform=platform.platform(),scope='Exact frame serialization, not timing or new live network.')
    (a.out/'QA.json').write_text(json.dumps(q,indent=2)+'\n');print(q,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for n in ('a1','evidence','bridge-dir','upc-dir','pamy-dir','out'):p.add_argument('--'+n,type=Path,required=True)
    main(p.parse_args())
