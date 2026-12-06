"""R68-A4 fresh native-time coordinate-only pilot; exact duration-weighted TCP completion."""
import argparse,csv,gzip,hashlib,io,json,math,platform,random,socket,socketserver,struct,threading,time,zipfile
from pathlib import Path
from fractions import Fraction as F
import numpy as np
from weighted_prefix import WeightedRanges,exact_prefix,contrast,value
from query_math import coefficients,bounds,separate,verdict,sign,transform
HDR=struct.Struct('<4s32sI');ROW=struct.Struct('<Idd');FRAME=struct.Struct('!I');clock=time.perf_counter_ns
METHODS=('full','separate_prefix','coupled_scan','coupled_prefix','hybrid','trusted_answer');KINDS=('abs','square','exceedance');EPS=F('0.005');ROOT=Path(__file__).resolve().parents[1]
def h(b):return hashlib.sha256(b).hexdigest()
def hashfile(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def readcsv(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))
def save(p,rows):
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def packet(b):
    g=gzip.compress(b,compresslevel=9,mtime=0);p=(b'\x01'+g) if len(g)<len(b) else (b'\x00'+b);return FRAME.pack(len(p))+p
def readn(s,n):
    b=bytearray()
    while len(b)<n:
        a=s.recv(n-len(b));assert a;b.extend(a)
    return bytes(b)
def receive(s):
    n=FRAME.unpack(readn(s,4))[0];assert 0<n<1000000;b=readn(s,n);assert b[0] in (0,1);return (gzip.decompress(b[1:]) if b[0] else b[1:]),4+n
class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        s=self.request;s.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
        while True:
            b,_=receive(s);magic,key,count=HDR.unpack_from(b)
            if magic==b'STOP':return
            assert len(b)==HDR.size+4*count;ids=[x[0] for x in struct.iter_unpack('<I',b[HDR.size:])];assert ids==sorted(set(ids))
            if magic==b'ANS1':
                t,defs,prefs=self.server.index[key];assert all(i<len(defs) for i in ids);ans=[]
                for i in ids:
                    k,A,C=defs[i];ans.append(sign(contrast(t,prefs[k],A,C)))
                s.sendall(packet(HDR.pack(b'ANS2',key,count)+struct.pack('<'+'b'*count,*ans)))
            else:
                assert magic==b'GET1';raw=self.server.parents[key];assert all(i<len(raw) for i in ids)
                s.sendall(packet(HDR.pack(b'ROW1',key,count)+b''.join(ROW.pack(i,*raw[i]) for i in ids)))
class Server(socketserver.TCPServer):allow_reuse_address=True

def scale_for(X):return math.lcm(EPS.denominator,max(float(v).as_integer_ratio()[1] for v in X.ravel()))
def ints(X,S):
    out=[]
    for r in X:
        q=[float(v).as_integer_ratio() for v in r];assert all(S%d==0 for n,d in q);out.append(tuple(n*(S//d) for n,d in q))
    return out

def make_parent(t,X):
    n=len(t);S=scale_for(X);P=ints(X,S);e=int(EPS*S);assert F(e,S)==EPS
    K={0,n-1};stack=[(0,n-1)]
    while stack:
        a,b=stack.pop();d=t[b]-t[a];assert d>0
        if b-a<2:continue
        err,i=max((max(abs((P[k][j]-P[a][j])*d-(P[b][j]-P[a][j])*(t[k]-t[a])) for j in (0,1)), -k) for k in range(a+1,b));i=-i
        if 2*err>e*d:K.add(i);stack.extend(((i,b),(a,i)))
    K=sorted(K);Y=np.empty_like(X)
    for a,b in zip(K,K[1:]):
        d=t[b]-t[a];Y[a]=X[a];Y[b]=X[b]
        for i in range(a+1,b):Y[i]=[float(F(P[a][j]*d+(P[b][j]-P[a][j])*(t[i]-t[a]),S*d)) for j in (0,1)]
    S=math.lcm(S,scale_for(Y));XX=ints(X,S);YY=ints(Y,S);e=int(EPS*S);assert F(e,S)==EPS
    err=max(abs(x[j]-y[j]) for x,y in zip(XX,YY) for j in (0,1));assert err<=e
    assert np.array_equal(X[K].view('u8'),Y[K].view('u8'));ks=set(K);V=[];truth=[];held=[]
    for i,(x,y) in enumerate(zip(XX,YY)):
        z=abs(x[0]-x[1]);g=y[0]-y[1];hy=abs(g);l,u=g-2*e,g+2*e
        v=(hy,hy) if i in ks else (0 if l<=0<=u else min(abs(l),abs(u)),max(abs(l),abs(u)));assert v[0]<=z<=v[1];V.append(v);truth.append(z);held.append(hy)
    return K,Y,V,truth,held,S,F(err,S)

def load_source(batch_dir,lock):
    p=batch_dir/lock['batch_file'];assert p.stat().st_size==lock['batch_bytes'] and hashfile(p)==lock['batch_sha256']
    with zipfile.ZipFile(p) as z:
        assert z.testzip() is None;b=z.read(lock['npz_member']);assert h(b)==lock['npz_sha256'];mb=z.read('Source_Metadata/metadata.json');assert h(mb)==lock['metadata_sha256'];m=json.loads(mb);col={c['name']:c['array_key'] for c in m['columns']};assert all(col[k]==v for k,v in lock['columns'].items());a=np.load(io.BytesIO(b),allow_pickle=False);t0=a[col['time_stamp']];X=np.column_stack([a[col['position_0']],a[col['position_1']]]).astype('<f8');sr=a['source_row_0based'];assert len(sr)==len(t0)==len(X)==lock['rows'] and np.all(np.diff(sr)==1) and np.isfinite(t0).all() and np.isfinite(X).all() and np.all(t0==np.floor(t0));t=[int(v) for v in t0];assert all(a<b for a,b in zip(t,t[1:]));return t,X

def main(batch_dir,out):
    out.mkdir(parents=True,exist_ok=False);ev=ROOT/'evidence';locks=json.loads((ev/'source_lock.json').read_text())['sources'];adm=readcsv(ev/'R61_selected_admission.csv');ledger=readcsv(ev/'R61_selected_ledger.csv');parents={};index={};ctx={};tasks=[];setup=[];qledger=[];sourcemeta=[]
    for lock in locks:
        record=lock['record'];start=clock();T,X=load_source(batch_dir,lock);load_ms=(clock()-start)/1e6;dt=[b-a for a,b in zip(T,T[1:])];sourcemeta.append(dict(record=record,rows=len(T),npz_sha256=lock['npz_sha256'],distinct_dt=len(set(dt)),dt_min=min(dt),dt_median=float(np.median(dt)),dt_max=max(dt),source_load_hash_ms=load_ms))
        for p in range(10):
            rs=[r for r in ledger if r['record']==record and int(r['parent'])==p];w=next(r for r in adm if r['record']==record and int(r['parent'])==p);assert len(rs)==36 and all(r['source']==lock['npz_sha256'] and r['base']==w['base'] for r in rs);origin=int(rs[0]['origin']);n=int(w['rows']);assert all(int(r['origin'])==origin for r in rs);raw=X[origin:origin+n];t=T[origin:origin+n];start=clock();K,Y,V,xx,yy,S,err=make_parent(t,raw);parent_ms=(clock()-start)/1e6
            key=hashlib.sha256(json.dumps([lock['npz_sha256'],'R68-A4-fresh-native-coordinate-only',str(EPS),origin,n],separators=(',',':')).encode()+np.asarray(t,dtype='<i8').tobytes()+np.asarray(K,dtype='<i8').tobytes()+Y.tobytes()).digest();assert key.hex()!=w['base'];parents[key]=raw;missing=set(range(n))-set(K)
            start=clock();trans={k:transform(V,xx,yy,k) for k in KINDS};ranges={k:WeightedRanges(t,trans[k][0][:-1]) for k in KINDS};prefix_ms=(clock()-start)/1e6
            qs=[];plan_ns=0;audit_ns=0
            for r in rs:
                k=r['metric'];A,C=[tuple(map(int,r[x].split(':'))) for x in ('A','B')];B,z,held,tau=trans[k];B=B[:-1];z=z[:-1];a,b=A;c,d=C
                start=clock();R=ranges[k];L,U=R.calc(A,C);il,iu=R.calc(A,C,ind=True);vi,vc=verdict(il,iu),verdict(L,U);da=t[b]-t[a];db=t[d]-t[c];Q0=set() if vi is not None else {i for i,(l,u) in enumerate(B) if l<u and (a<=i<b or c<=i<d)};Q1=set() if vc is not None else {i for i,(l,u) in enumerate(B) if l<u and db*(a<=i<b)-da*(c<=i<d)};plan_ns+=clock()-start
                start=clock();cc=coefficients(t,A,C);truth=sum(v*q for v,q in zip(z,cc));assert (L,U)==bounds(cc,B) and (il,iu)==separate(t,A,C,B) and il<=L<=truth<=U<=iu;assert vi is None or vi==vc==sign(truth);assert vc is None or vc==sign(truth);assert Q1<=Q0<=missing
                hist=int(r['truth']);assert k=='exceedance' or hist==sign(truth)
                unweighted=sum(v*q for v,q in zip(z,coefficients(range(n),A,C)));qledger.append(dict(record=record,parent=p,query_id=len(qs),metric=k,query=r['query'],A=r['A'],B=r['B'],origin=origin,source=lock['npz_sha256'],historical_base=w['base'],new_base=key.hex(),scale=S,tau=str(tau),truth=sign(truth),historical_truth=hist,historical_sign_match=int(hist==sign(truth)),unweighted_truth=sign(unweighted),actual=str(truth),lo=str(L),hi=str(U),ind_lo=str(il),ind_hi=str(iu),coupled_initial=int(vc is not None),separate_initial=int(vi is not None),coupled_rows=len(Q1),separate_rows=len(Q0)))
                qs.append(dict(kind=k,A=A,C=C,B=B,cc=cc,tau=tau,Q0=Q0,Q1=Q1,vc=vc,vi=vi,truth=sign(truth)));audit_ns+=clock()-start
            start=clock();prefs={k:exact_prefix(t,trans[k][1][:-1]) for k in KINDS};defs=[(q['kind'],q['A'],q['C']) for q in qs];index[key]=(t,defs,prefs);index_ms=(clock()-start)/1e6
            for i,(k,A,C) in enumerate(defs):assert sign(contrast(t,prefs[k],A,C))==qs[i]['truth']
            ctx[key]=(qs,ranges,S,t,yy,missing);setup.append(dict(record=record,parent=p,origin=origin,rows=n,knots=len(K),historical_knots=w['knots'],missing_rows=len(missing),new_base=key.hex(),historical_base=w['base'],max_error=float(err),max_error_exact=str(err),parent_build_ms=parent_ms,interval_prefix_setup_ms=prefix_ms,query_plan_ms=plan_ns/1e6,query_audit_ms=audit_ns/1e6,trusted_answer_index_ms=index_ms))
            for ids in [[i] for i in range(36)]+[list(range(i,i+4)) for i in range(0,36,4)]+[list(range(36))]:tasks.append((record,p,key,ids))
    print('PASS source identity and new parent setup',len(parents),len(qledger),flush=True)
    save(out/'source_admission.csv',sourcemeta);save(out/'parent_build.csv',setup);save(out/'query_ledger.csv',qledger)
    rng=random.Random(6804);rng.shuffle(tasks);results=[];completions=0;intervalchecks=0;rowchecks=0
    srv=Server(('127.0.0.1',0),Handler);srv.parents=parents;srv.index=index;thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
    try:
        with socket.create_connection(srv.server_address) as sock:
            sock.settimeout(10);sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
            for record,p,key,ids in tasks:
                raw=parents[key];qs,ranges,S,t,yy,missing=ctx[key];trial_order=[(m,r) for m in METHODS for r in range(2)];rng.shuffle(trial_order)
                for method,rep in trial_order:
                    start=clock();selected=method
                    if method=='full':wanted=missing
                    elif method=='separate_prefix':wanted=set().union(*(qs[i]['Q0'] for i in ids))
                    elif method=='trusted_answer':wanted={i for i in ids if qs[i]['vc'] is None}
                    else:
                        wanted=set().union(*(qs[i]['Q1'] for i in ids))
                        if method=='hybrid':selected='full' if wanted and wanted==missing else 'coupled_prefix'
                    Q=sorted(wanted);plan=(clock()-start)/1e6
                    start=clock();req=packet(HDR.pack(b'ANS1' if selected=='trusted_answer' else b'GET1',key,len(Q))+b''.join(struct.pack('<I',i) for i in Q)) if Q else b'';encode=(clock()-start)/1e6
                    start=clock();received=[];answers={};resp_bytes=0
                    if Q:
                        sock.sendall(req);resp,resp_bytes=receive(sock);magic,k,count=HDR.unpack_from(resp);assert (magic,k,count)==(b'ANS2' if selected=='trusted_answer' else b'ROW1',key,len(Q))
                        if selected=='trusted_answer':answers=dict(zip(Q,struct.unpack('<'+'b'*count,resp[HDR.size:])))
                        else:received=list(ROW.iter_unpack(resp[HDR.size:]));assert [i for i,x,y in received]==Q
                    rtt=(clock()-start)/1e6;start=clock();decoded={};labels={};intervals={}
                    for i,x,y in received:
                        nx,dx=x.as_integer_ratio();ny,dy=y.as_integer_ratio();assert S%dx==S%dy==0;decoded[i]=abs(nx*(S//dx)-ny*(S//dy))
                    kinds={qs[i]['kind']:qs[i]['tau'] for i in ids}
                    if selected=='full':
                        assert set(decoded)==missing;gaps=[decoded.get(i,x) for i,x in enumerate(yy[:-1])];prefs={k:exact_prefix(t,[value(k,x,tau) for x in gaps]) for k,tau in kinds.items()}
                        for i in ids:q=qs[i];labels[i]=sign(contrast(t,prefs[q['kind']],q['A'],q['C']))
                    elif selected=='trusted_answer':
                        for i in ids:labels[i]=answers[i] if i in answers else qs[i]['vc']
                    elif selected=='coupled_scan':
                        for i in ids:
                            q=qs[i];B=list(q['B'])
                            for j,x in decoded.items():
                                if j<len(B):v=value(q['kind'],x,q['tau']);B[j]=(v,v)
                            intervals[i]=bounds(q['cc'],B);labels[i]=verdict(*intervals[i])
                    else:
                        D={k:ranges[k].corrected({i:value(k,x,tau) for i,x in decoded.items()}) for k,tau in kinds.items()}
                        for i in ids:q=qs[i];intervals[i]=ranges[q['kind']].calc(q['A'],q['C'],D[q['kind']],selected=='separate_prefix');labels[i]=verdict(*intervals[i])
                    verify=(clock()-start)/1e6
                    for i,x,y in received:assert struct.pack('<dd',x,y)==struct.pack('<dd',*raw[i]);rowchecks+=1
                    for i in ids:
                        q=qs[i];assert labels[i]==q['truth'];completions+=1
                        if i in intervals:
                            B=[(value(q['kind'],decoded[j],q['tau']),)*2 if j in decoded else v for j,v in enumerate(q['B'])];ref=separate(t,q['A'],q['C'],B) if selected=='separate_prefix' else bounds(coefficients(t,q['A'],q['C']),B);assert intervals[i]==ref;intervalchecks+=1
                    results.append(dict(record=record,parent=p,workload_size=len(ids),query_ids=';'.join(map(str,ids)),method=method,selected=selected,repeat=rep,rows=len(received),requested_answers=len(answers),request_bytes=len(req),response_bytes=resp_bytes,application_bytes=len(req)+resp_bytes,plan_ms=plan,encode_ms=encode,rtt_ms=rtt,client_verify_ms=verify,measured_total_ms=plan+encode+rtt+verify))
            sock.sendall(packet(HDR.pack(b'STOP',b'\x00'*32,0)))
    finally:srv.shutdown();srv.server_close();thread.join()
    assert len(results)==len(tasks)*len(METHODS)*2 and completions==20*108*6*2
    save(out/'trials.csv',results)
    def summary(rec):
        ans=[]
        for k in (1,4,36):
            for method in METHODS:
                a=[r for r in results if (rec=='ALL' or r['record']==rec) and r['workload_size']==k and r['method']==method];u=[r for r in a if r['repeat']==0];ans.append(dict(record=rec,workload_size=k,method=method,workloads=len(u),timed_trials=len(a),rows=sum(r['rows'] for r in u),application_bytes=sum(r['application_bytes'] for r in u),requests=sum(r['application_bytes']>0 for r in u),median_ms=float(np.median([r['measured_total_ms'] for r in a])),p95_ms=float(np.percentile([r['measured_total_ms'] for r in a],95))))
        return ans
    save(out/'summary.csv',sum((summary(r) for r in ['ALL']+[l['record'] for l in locks]),[]));info=dict(status='PASS_LOCAL_WEIGHTED_PAMY_PILOT',records=len(locks),distinct_source_rows=sum(r['rows'] for r in sourcemeta),parents=len(parents),queries=len(qledger),historical_abs_square_signs_matched=sum(r['historical_sign_match'] for r in qledger if r['metric']!='exceedance'),historical_abs_square_signs_tested=sum(r['metric']!='exceedance' for r in qledger),historical_exceedance_signs_matched_diagnostic=sum(r['historical_sign_match'] for r in qledger if r['metric']=='exceedance'),unweighted_sign_disagreements=sum(r['truth']!=r['unweighted_truth'] for r in qledger),distinct_workloads=len(tasks),actual_trials=len(results),query_completions=completions,interval_scan_checks=intervalchecks,received_row_bit_checks=rowchecks,python=platform.python_version(),numpy=np.__version__,platform=platform.platform());(out/'verification.json').write_text(json.dumps(info,indent=2)+'\n');print(json.dumps(info,indent=2),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--batch-dir',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();main(a.batch_dir,a.out)
