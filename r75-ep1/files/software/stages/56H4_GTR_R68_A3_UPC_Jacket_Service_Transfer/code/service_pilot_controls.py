"""Actual framed TCP loopback row retrieval, one frozen Hell Bridge record.
Same held parents, archived 36 queries and two tolerances. Cold cache per workload;
all methods retrieve in one batch, no repeated row transfers. No network deployment claim.
"""
import argparse,csv,gzip,hashlib,io,itertools,json,platform,random,socket,socketserver,struct,threading,time,zipfile
from pathlib import Path
from fractions import Fraction as F
import numpy as np
from external_transfer import parent_copy,sha,POLICIES
from query_math import transform,coefficients,bounds,separate,verdict,sign
RECORD='MVS_P1_DS1_SM_Y_01'; N=10001
MANIFEST_SHA='fdc02ec3394d58b6aa907e7c06d3c54a3697367d24c0fc3fb962f94a6e8bb585'
BATCH_SHA='623ad7bffc371720d6e4e04b0054b9aa0eb981653259a0eca23c32547b02a853'
PAIR_SHA='7372e919eadf57ee706f151b93cb60cc9ad45eb8f1aa17129124cd0c870f4ee2'
HDR=struct.Struct('<4s32sI'); ROW=struct.Struct('<Idd'); FRAME=struct.Struct('!I'); clock=time.perf_counter_ns

def h(b):return hashlib.sha256(b).hexdigest()
def read_csv(p):return list(csv.DictReader(p.open()))
def save(p,rows):
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def readn(s,n):
    b=bytearray()
    while len(b)<n:
        a=s.recv(n-len(b));assert a;b.extend(a)
    return bytes(b)
def packet(b):
    g=gzip.compress(b,compresslevel=9,mtime=0);p=(b'\x01'+g) if len(g)<len(b) else (b'\x00'+b)
    return FRAME.pack(len(p))+p
def prefix(vals):return list(itertools.accumulate(vals,initial=0))
def eval_prefix(pref,A,C):
    a,b=A;c,d=C;return (d-c)*(pref[b]-pref[a])-(b-a)*(pref[d]-pref[c])
def receive(s):
    n=FRAME.unpack(readn(s,4))[0];assert 0<n<1000000;b=readn(s,n);assert b[0] in (0,1);return (gzip.decompress(b[1:]) if b[0] else b[1:]),4+n
class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        s=self.request;s.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
        while True:
            b,n=receive(s);magic,key,count=HDR.unpack_from(b)
            if magic==b'STOP':return
            if magic==b'ANS1':
                assert len(b)==HDR.size+count*4
                ids=[x[0] for x in struct.iter_unpack('<I',b[HDR.size:])];defs,prefs=self.server.answer_index[key]
                answers=[]
                for i in ids:
                    kind,A,C=defs[i];answers.append(sign(eval_prefix(prefs[kind],A,C)))
                s.sendall(packet(HDR.pack(b'ANS2',key,count)+struct.pack('<'+'b'*count,*answers)));continue
            assert magic==b'GET1' and len(b)==HDR.size+count*4
            raw=self.server.parents[key];q=[x[0] for x in struct.iter_unpack('<I',b[HDR.size:])];assert q==sorted(set(q)) and all(i<len(raw) for i in q)
            payload=HDR.pack(b'ROW1',key,count)+b''.join(ROW.pack(i,*raw[i]) for i in q);s.sendall(packet(payload))
class Server(socketserver.TCPServer):allow_reuse_address=True

def main(a):
    out=a.out;out.mkdir(parents=True,exist_ok=False);ev=a.evidence
    mbytes=(ev/'PARTITION_MANIFEST.json').read_bytes();assert h(mbytes)==MANIFEST_SHA;m=json.loads(mbytes)
    t0=clock();bb=a.batch.read_bytes();assert h(bb)==BATCH_SHA and hashlib.md5(bb).hexdigest()=='b0590a7fb90541759094b66dcfd77507';batch_hash_ms=(clock()-t0)/1e6
    t0=clock();vs=[];tiles=[]
    with zipfile.ZipFile(io.BytesIO(bb)) as z:
        for chan in ('AG01/y','AG02/y'):
            v=next(t for t in m['payload_index'] if t['original_path']==f'/{RECORD}/acceleration/{chan}');b=z.read(v['member']);assert h(b)==v['payload_sha256'] and len(b)==v['payload_bytes'];x=np.load(io.BytesIO(b),allow_pickle=False);assert list(x.shape)==v['shape'] and x.dtype.str==v['dtype'];vs.append(x[:N]);tiles.append({'path':v['original_path'],'sha256':h(b)})
    X=np.column_stack(vs).astype('<f8');assert h(X.tobytes())==PAIR_SHA;source_decode_ms=(clock()-t0)/1e6
    span=F(json.loads((ev/'results/calibration.json').read_text())['span']);ad=[r for r in read_csv(ev/'results/parent_witness.csv') if r['record']==RECORD];ledger=[r for r in read_csv(ev/'results/comparison_ledger.csv') if r['record']==RECORD];assert len(ad)==20 and len(ledger)==720
    parents={};answer_index={};known_gap={};meta=[];tasks=[];truth_checks=0
    for pol,ratio in POLICIES:
      for par in range(10):
        w=next(r for r in ad if r['policy']==pol and int(r['parent'])==par);origin,end=int(w['origin']),int(w['end']);raw=X[origin:end+1];eps=span*ratio;t0=clock();K,Y,V,xx,yy,S,err=parent_copy(raw,eps);parent_build=(clock()-t0)/1e6
        base=sha(json.dumps([w['source'],pol,str(eps),origin,end],separators=(',',':')).encode()+np.asarray(K,dtype='<i8').tobytes()+Y.tobytes());assert base==w['base'] and len(K)==int(w['knots']) and F(w['max_export_error'])==err
        key=bytes.fromhex(base);parents[key]=raw;t=list(range(len(raw)));missing=set(t)-set(K);qs=[]
        for r in [r for r in ledger if r['policy']==pol and int(r['parent'])==par]:
          t0=clock();A,C=[tuple(map(int,r[k].split(':'))) for k in ('A','B')];B,z,held,tau=transform(V,xx,yy,r['metric']);c=coefficients(t,A,C);L,U=bounds(c,B);il,iu=separate(t,A,C,B);assert (str(L),str(U),str(il),str(iu))==tuple(r[k] for k in ('lo','hi','ind_lo','ind_hi'));j=sum(v*q for v,q in zip(c,z));assert str(j)==r['actual'] and sign(j)==int(r['truth']);truth_checks+=1
          a0,b0=A;g,e=C;Q0=set() if verdict(il,iu) is not None else {i for i,(l,u) in enumerate(B[:-1]) if l<u and (a0<=i<b0 or g<=i<e)};Q1=set() if verdict(L,U) is not None else {i for i,(q,(l,u)) in enumerate(zip(c,B)) if q and l<u};assert Q1<=Q0<=missing and (len(Q0),len(Q1))==(int(r['ind_rows']),int(r['coupled_rows']));plan_ms=(clock()-t0)/1e6;qs.append((r,A,C,B,c,tau,Q0,Q1,plan_ms))
        assert len(qs)==36
        t0=clock();tau=next(q[5] for q in qs if q[0]['metric']=='exceedance');prefs={'abs':prefix(xx),'square':prefix(x*x for x in xx),'exceedance':prefix(int(x>tau) for x in xx)};defs=[(q[0]['metric'],q[1],q[2]) for q in qs];answer_index[key]=(defs,prefs);index_ms=(clock()-t0)/1e6;known_gap[key]=(yy,missing,tau)
        for i,(kind,A,C) in enumerate(defs):assert sign(eval_prefix(prefs[kind],A,C))==int(qs[i][0]['truth'])
        meta.append(dict(policy=pol,parent=par,rows=len(raw),knots=len(K),missing_rows=len(missing),parent_build_ms=parent_build,query_precompute_ms=sum(q[-1] for q in qs),trusted_answer_index_ms=index_ms,parent_base=base))
        # All singleton queries, all nine successive four-query blocks in ledger order, complete workload.
        for ids in [[i] for i in range(36)]+[list(range(i,i+4)) for i in range(0,36,4)]+[list(range(36))]:
          t0=clock();inds=set().union(*(qs[i][6] for i in ids));tm0=(clock()-t0)/1e6;t0=clock();coupled=set().union(*(qs[i][7] for i in ids));tm1=(clock()-t0)/1e6;assert coupled<=inds<=missing
          tasks.append((pol,par,key,qs,ids,{'full':(missing,0.),'separate':(inds,tm0),'coupled':(coupled,tm1),'trusted_answer':({i for i in ids if qs[i][7]},0.)},S,t))
    print('Verified source and 720 archived queries; starting socket benchmark',flush=True)
    srv=Server(('127.0.0.1',0),Handler);srv.parents=parents;srv.answer_index=answer_index;thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start();results=[];rng=random.Random(5681);verify_count=0
    try:
      with socket.create_connection(srv.server_address) as sock:
        sock.settimeout(10);sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1);order=list(range(len(tasks)));rng.shuffle(order)
        for idx in order:
          pol,par,key,qs,ids,methods,S,t=tasks[idx];raw=parents[key];trial_order=[(method,rep) for method in methods for rep in range(a.repeats)];rng.shuffle(trial_order)
          for method,rep in trial_order:
            wanted,union_ms=methods[method];t0=clock();Q=sorted(wanted);request_magic=b'ANS1' if method=='trusted_answer' else b'GET1';req=packet(HDR.pack(request_magic,key,len(Q))+b''.join(struct.pack('<I',i) for i in Q)) if Q else b'';encode_ms=(clock()-t0)/1e6;start=clock();received=[];answers={}
            if Q:
              sock.sendall(req);response,resp_bytes=receive(sock);magic,key2,count=HDR.unpack_from(response);assert (magic,key2,count)==(b'ANS2' if method=='trusted_answer' else b'ROW1',key,len(Q))
              if method=='trusted_answer':answers=dict(zip(Q,struct.unpack('<'+'b'*count,response[HDR.size:])))
              else:received=list(ROW.iter_unpack(response[HDR.size:]));assert [i for i,_,_ in received]==Q
            else:resp_bytes=0
            rtt=(clock()-start)/1e6;t0=clock();decoded={};labels={}
            for i,x,y in received:
              v=abs(F(x)-F(y))*S;assert v.denominator==1;decoded[i]=int(v)
            if method=='full':
              held,missing,tau=known_gap[key];assert set(decoded)==missing;gaps=[decoded.get(i,x) for i,x in enumerate(held)];kinds={qs[i][0]['metric'] for i in ids};prefs={}
              for kind in kinds:prefs[kind]=prefix(gaps if kind=='abs' else (x*x for x in gaps) if kind=='square' else (int(x>tau) for x in gaps))
              for i in ids:
                r,A,C,*_=qs[i];labels[i]=sign(eval_prefix(prefs[r['metric']],A,C))
            else:
              for i in ids:
                r,A,C,B,c,tau,*_=qs[i];kind=r['metric']
                if method=='trusted_answer' and i in answers:labels[i]=answers[i];continue
                V2=list(B)
                for k,x in decoded.items():V2[k]=((x,x) if kind=='abs' else (x*x,x*x) if kind=='square' else (int(x>tau),int(x>tau)))
                lo,hi=separate(t,A,C,V2) if method=='separate' else bounds(c,V2);labels[i]=verdict(lo,hi)
            verify_ms=(clock()-t0)/1e6
            # Audit after stopping the timed client processing; no original signal read is needed by the timed client.
            for i,x,y in received:assert struct.pack('<dd',x,y)==struct.pack('<dd',*raw[i])
            for i in ids:assert labels[i]==int(qs[i][0]['truth']);verify_count+=1
            results.append(dict(policy=pol,parent=par,workload_size=len(ids),query_ids=';'.join(map(str,ids)),method=method,repeat=rep,rows=len(Q) if method!='trusted_answer' else 0,requested_answers=len(Q) if method=='trusted_answer' else 0,request_bytes=len(req),response_bytes=resp_bytes,application_bytes=len(req)+resp_bytes,union_ms=union_ms,encode_ms=encode_ms,rtt_ms=rtt,client_verification_ms=verify_ms,measured_total_ms=encode_ms+rtt+verify_ms))
        sock.sendall(packet(HDR.pack(b'STOP',b'\x00'*32,0)))
    finally:srv.shutdown();srv.server_close();thread.join()
    save(out/'trials.csv',results);save(out/'parent_build.csv',meta);summary=[]
    for pol,_ in POLICIES:
      for k in (1,4,36):
        for method in ('full','separate','coupled','trusted_answer'):
          r=[v for v in results if v['policy']==pol and v['workload_size']==k and v['method']==method];u=[v for v in r if v['repeat']==0];med=lambda f:float(np.median([v[f] for v in r]));p95=lambda f:float(np.percentile([v[f] for v in r],95))
          summary.append(dict(policy=pol,workload_size=k,method=method,workloads=len(u),timed_trials=len(r),rows=sum(v['rows'] for v in u),application_bytes=sum(v['application_bytes'] for v in u),nonempty_transfers=sum(v['application_bytes']>0 for v in u),requested_answers=sum(v['requested_answers'] for v in u),median_rtt_ms=med('rtt_ms'),p95_rtt_ms=p95('rtt_ms'),median_verify_ms=med('client_verification_ms'),median_total_ms=med('measured_total_ms'),p95_total_ms=p95('measured_total_ms')))
    save(out/'summary.csv',summary)
    info=dict(status='PASS_LOCAL_LOOPBACK_PILOT',record=RECORD,source_pair_sha256=PAIR_SHA,raw_batch_sha256=BATCH_SHA,manifest_sha256=MANIFEST_SHA,tiles=tiles,source_rows=N,parent_policies=len(parents),archived_queries_matched=truth_checks,distinct_workloads=len(tasks),methods=4,repeats=a.repeats,actual_timed_trials=len(results),verified_query_completions=verify_count,batch_hash_ms=batch_hash_ms,source_decode_ms=source_decode_ms,python=platform.python_version(),numpy=np.__version__,platform=platform.platform(),cpu_count=__import__('os').cpu_count(),limits='One preselected recording; inherited calibration; retrospective fixed union, warm persistent local TCP, application frame bytes not physical network bytes; common held representation and source index excluded; planning precomputed separately; optimized full-missing control uses exact prefixes, trusted answer control has preshared query IDs and a source-side exact prefix index and returns no row evidence; timing excludes audit checks; no QPET comparison or field claim.')
    (out/'verification.json').write_text(json.dumps(info,indent=2)+'\n');print(json.dumps(info,indent=2),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--batch',type=Path,required=True);p.add_argument('--evidence',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--repeats',type=int,default=3);main(p.parse_args())
