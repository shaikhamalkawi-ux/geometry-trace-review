"""R68-A2: fixed evidence-contract routing and exact prefix completion.
Uniform native-time bridge only. No new theoretical or field claim.
"""
import argparse,bisect,csv,hashlib,io,itertools,json,platform,random,socket,struct,threading,zipfile,sys
from pathlib import Path
from fractions import Fraction as F
import numpy as np
from service_pilot_controls import (HDR,ROW,Server,Handler,clock,h,packet,receive,prefix,eval_prefix,read_csv,save)
from external_transfer import parent_copy,sha,POLICIES
from query_math import transform,coefficients,bounds,separate,verdict,sign
N=10001
RECORDS=('MVS_P1_DS1_SM_Y_01','MVS_P1_DS1_SM_Z_01','MVS_P1_DS2_SM_Y_01')
METHODS=('full','separate_prefix','coupled_scan','coupled_prefix','hybrid','trusted_answer')
KINDS=('abs','square','exceedance')
def value(kind,x,tau):return x if kind=='abs' else x*x if kind=='square' else int(x>tau)
class Ranges:
    def __init__(self,B):
        self.B=B; self.L=prefix(l for l,u in B); self.U=prefix(u for l,u in B)
    def corrected(self,decoded,kind,tau):
        ids=sorted(decoded); dl=[];du=[]
        for i in ids:
            x=value(kind,decoded[i],tau);l,u=self.B[i];assert l<=x<=u;dl.append(x-l);du.append(x-u)
        return (ids,prefix(dl),prefix(du))
    def get(self,a,b,D):
        ids,dl,du=D;i=bisect.bisect_left(ids,a);j=bisect.bisect_left(ids,b)
        return self.L[b]-self.L[a]+dl[j]-dl[i],self.U[b]-self.U[a]+du[j]-du[i]
    def calc(self,A,C,D,ind=False):
        a,b=A;c,d=C;da=b-a;db=d-c
        if ind:
            al,au=self.get(a,b,D);bl,bu=self.get(c,d,D);return db*al-da*bu,db*au-da*bl
        lo=hi=0; ends=sorted(set((a,b,c,d)))
        for i,j in zip(ends,ends[1:]):
            q=db*(a<=i<b)-da*(c<=i<d)
            if q:
                l,u=self.get(i,j,D);lo+=q*(l if q>0 else u);hi+=q*(u if q>0 else l)
        return lo,hi

def synth():
    rng=random.Random(6802);checks=0
    for _ in range(1000):
        n=rng.randint(4,40);B=[tuple(sorted((rng.randrange(100),rng.randrange(100)))) for i in range(n)];X=[rng.randint(l,u) for l,u in B];Q=rng.sample(range(n),rng.randint(0,n));dec={i:X[i] for i in Q};A,C=[tuple(sorted(rng.sample(range(n),2))) for i in range(2)];R=Ranges(B);D=R.corrected(dec,'abs',None);V=[(dec[i],dec[i]) if i in dec else v for i,v in enumerate(B)]
        assert R.calc(A,C,D)==bounds(coefficients(list(range(n)),A,C),V);assert R.calc(A,C,D,True)==separate(list(range(n)),A,C,V);checks+=2
    return checks

def main(a):
    out=a.out;out.mkdir(parents=True,exist_ok=False);ev=a.evidence
    synthetic=synth();mbytes=(ev/'PARTITION_MANIFEST.json').read_bytes();assert h(mbytes)=='fdc02ec3394d58b6aa907e7c06d3c54a3697367d24c0fc3fb962f94a6e8bb585';m=json.loads(mbytes)
    batches={r['batch']:r for r in read_csv(ev/'results/batch_verification.csv')};pays=read_csv(ev/'results/payload_verification.csv');admissions={r['record']:r for r in read_csv(ev/'results/source_admission.csv')};witness=read_csv(ev/'results/parent_witness.csv');ledger=read_csv(ev/'results/comparison_ledger.csv');span=F(json.loads((ev/'results/calibration.json').read_text())['span'])
    rec=a.record;assert rec in RECORDS;bp=[r for r in pays if r['record']==rec];assert len(bp)==2 and len({r['batch'] for r in bp})==1;bt=batches[bp[0]['batch']];path=a.batch_dir/bt['batch'];t0=clock();bb=path.read_bytes();assert len(bb)==int(bt['bytes']) and h(bb)==bt['sha256'] and hashlib.md5(bb).hexdigest()==bt['md5'];batch_hash_ms=(clock()-t0)/1e6
    t0=clock();vs=[];tiles=[]
    with zipfile.ZipFile(io.BytesIO(bb)) as z:
      for chan in ('AG01/y','AG02/y'):
        v=next(t for t in m['payload_index'] if t['original_path']==f'/{rec}/acceleration/{chan}');r=next(r for r in bp if r['original_path']==v['original_path']);b=z.read(v['member']);assert h(b)==v['payload_sha256']==r['payload_sha256'] and len(b)==v['payload_bytes'];x=np.load(io.BytesIO(b),allow_pickle=False);assert list(x.shape)==v['shape'] and x.dtype.str==v['dtype'];x=x[:N];assert h(x.tobytes())==r['selected_native_prefix_sha256'];vs.append(x);tiles.append({'path':v['original_path'],'sha256':h(b)})
    X=np.column_stack(vs).astype('<f8');assert X.shape==(N,2) and h(X.tobytes())==admissions[rec]['pair_sha256'];source_decode_ms=(clock()-t0)/1e6
    ad=[r for r in witness if r['record']==rec];ledger=[r for r in ledger if r['record']==rec];assert len(ad)==20 and len(ledger)==720
    parents={};answer_index={};ctx={};meta=[];tasks=[];truth_checks=0;initial_interval_checks=0
    for pol,ratio in POLICIES:
      for par in range(10):
        w=next(r for r in ad if r['policy']==pol and int(r['parent'])==par);origin,end=int(w['origin']),int(w['end']);raw=X[origin:end+1];eps=span*ratio;t0=clock();K,Y,V,xx,yy,S,err=parent_copy(raw,eps);parent_build=(clock()-t0)/1e6
        base=sha(json.dumps([w['source'],pol,str(eps),origin,end],separators=(',',':')).encode()+np.asarray(K,dtype='<i8').tobytes()+Y.tobytes());assert base==w['base'] and len(K)==int(w['knots']) and F(w['max_export_error'])==err
        key=bytes.fromhex(base);parents[key]=raw;t=list(range(len(raw)));missing=set(t)-set(K)
        t0=clock();trans={kind:transform(V,xx,yy,kind) for kind in KINDS};ranges={kind:Ranges(trans[kind][0]) for kind in KINDS};prefix_setup=(clock()-t0)/1e6
        qs=[];plan_ns=0;audit_ns=0
        for r in [r for r in ledger if r['policy']==pol and int(r['parent'])==par]:
          kind=r['metric'];A,C=[tuple(map(int,r[k].split(':'))) for k in ('A','B')];B,z,held,tau=trans[kind];a0,b0=A;g,e=C
          t0=clock();R=ranges[kind];D=([],[0],[0]);L,U=R.calc(A,C,D);il,iu=R.calc(A,C,D,True);Q0=set() if verdict(il,iu) is not None else {i for i in range(len(t)-1) if B[i][0]<B[i][1] and (a0<=i<b0 or g<=i<e)};Q1=set() if verdict(L,U) is not None else {i for i in range(len(t)-1) if (e-g)*(a0<=i<b0)-(b0-a0)*(g<=i<e) and B[i][0]<B[i][1]};plan_ns+=clock()-t0
          t0=clock();c=coefficients(t,A,C);assert (L,U)==bounds(c,B) and (il,iu)==separate(t,A,C,B);initial_interval_checks+=2;assert (str(L),str(U),str(il),str(iu))==tuple(r[k] for k in ('lo','hi','ind_lo','ind_hi'));j=sum(v*q for v,q in zip(c,z));assert str(j)==r['actual'] and sign(j)==int(r['truth']);truth_checks+=1;assert Q1<=Q0<=missing and (len(Q0),len(Q1))==(int(r['ind_rows']),int(r['coupled_rows']));qs.append((r,A,C,B,c,tau,Q0,Q1,verdict(L,U),verdict(il,iu)));audit_ns+=clock()-t0
        assert len(qs)==36;t0=clock();tau=trans['exceedance'][3];prefs={k:prefix(value(k,x,tau) for x in xx) for k in KINDS};defs=[(q[0]['metric'],q[1],q[2]) for q in qs];answer_index[key]=(defs,prefs);index_ms=(clock()-t0)/1e6
        for i,(kind,A,C) in enumerate(defs):assert sign(eval_prefix(prefs[kind],A,C))==int(qs[i][0]['truth'])
        ctx[key]=(qs,ranges,S,t,yy,missing,tau);meta.append(dict(record=rec,policy=pol,parent=par,rows=len(raw),knots=len(K),missing_rows=len(missing),parent_build_ms=parent_build,interval_prefix_setup_ms=prefix_setup,query_plan_ms=plan_ns/1e6,query_audit_ms=audit_ns/1e6,trusted_answer_index_ms=index_ms,parent_base=base))
        for ids in [[i] for i in range(36)]+[list(range(i,i+4)) for i in range(0,36,4)]+[list(range(36))]:tasks.append((pol,par,key,ids))
    print(rec,'verified 720 original comparisons; running live TCP',flush=True)
    srv=Server(('127.0.0.1',0),Handler);srv.parents=parents;srv.answer_index=answer_index;thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start();results=[];rng=random.Random(6802);verify_count=0;final_interval_checks=0
    try:
      with socket.create_connection(srv.server_address) as sock:
        sock.settimeout(10);sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1);order=list(range(len(tasks)));rng.shuffle(order)
        for idx in order:
          pol,par,key,ids=tasks[idx];raw=parents[key];qs,ranges,S,t,yy,missing,tau=ctx[key];trial_order=[(method,rep) for method in METHODS for rep in range(a.repeats)];rng.shuffle(trial_order)
          for method,rep in trial_order:
            t0=clock();selected=method
            if method=='full':wanted=missing
            elif method=='separate_prefix':wanted=set().union(*(qs[i][6] for i in ids))
            elif method=='trusted_answer':wanted={i for i in ids if qs[i][7]}
            else:
                wanted=set().union(*(qs[i][7] for i in ids))
                if method=='hybrid':selected='full' if wanted==missing and wanted else 'coupled_prefix'
            Q=sorted(wanted);plan_ms=(clock()-t0)/1e6
            t0=clock();request_magic=b'ANS1' if selected=='trusted_answer' else b'GET1';req=packet(HDR.pack(request_magic,key,len(Q))+b''.join(struct.pack('<I',i) for i in Q)) if Q else b'';encode_ms=(clock()-t0)/1e6;start=clock();received=[];answers={}
            if Q:
              sock.sendall(req);response,resp_bytes=receive(sock);magic,key2,count=HDR.unpack_from(response);assert (magic,key2,count)==(b'ANS2' if selected=='trusted_answer' else b'ROW1',key,len(Q))
              if selected=='trusted_answer':answers=dict(zip(Q,struct.unpack('<'+'b'*count,response[HDR.size:])))
              else:received=list(ROW.iter_unpack(response[HDR.size:]));assert [i for i,_,_ in received]==Q
            else:resp_bytes=0
            rtt=(clock()-start)/1e6;t0=clock();decoded={};labels={};intervals={}
            for i,x,y in received:
              # Exact binary64-to-integer conversion with shared parent scale.
              nx,dx=x.as_integer_ratio();ny,dy=y.as_integer_ratio();assert S%dx==S%dy==0;decoded[i]=abs(nx*(S//dx)-ny*(S//dy))
            kinds={qs[i][0]['metric'] for i in ids}
            if selected=='full':
              assert set(decoded)==missing;gaps=[decoded.get(i,x) for i,x in enumerate(yy)];prefs={kind:prefix(value(kind,x,tau) for x in gaps) for kind in kinds}
              for i in ids:
                r,A,C,*_=qs[i];labels[i]=sign(eval_prefix(prefs[r['metric']],A,C))
            elif selected=='trusted_answer':
              for i in ids:labels[i]=answers[i] if i in answers else qs[i][8]
            elif selected=='coupled_scan':
              for i in ids:
                r,A,C,B,c,*_=qs[i];kind=r['metric'];V2=list(B)
                for k,x in decoded.items():v=value(kind,x,tau);V2[k]=(v,v)
                intervals[i]=bounds(c,V2);labels[i]=verdict(*intervals[i])
            else:
              ind=selected=='separate_prefix';D={kind:ranges[kind].corrected(decoded,kind,tau) for kind in kinds}
              for i in ids:
                r,A,C,*_=qs[i];intervals[i]=ranges[r['metric']].calc(A,C,D[r['metric']],ind);labels[i]=verdict(*intervals[i])
            verify_ms=(clock()-t0)/1e6
            for i,x,y in received:assert struct.pack('<dd',x,y)==struct.pack('<dd',*raw[i])
            for i in ids:
                assert labels[i]==int(qs[i][0]['truth']);verify_count+=1
                if rep==0 and i in intervals:
                    r,A,C,B,c,*_=qs[i];V2=[(value(r['metric'],decoded[k],tau),)*2 if k in decoded else v for k,v in enumerate(B)];expected=separate(t,A,C,V2) if selected=='separate_prefix' else bounds(c,V2);assert intervals[i]==expected;final_interval_checks+=1
            results.append(dict(record=rec,policy=pol,parent=par,workload_size=len(ids),query_ids=';'.join(map(str,ids)),method=method,selected=selected,repeat=rep,rows=len(Q) if selected!='trusted_answer' else 0,requested_answers=len(Q) if selected=='trusted_answer' else 0,request_bytes=len(req),response_bytes=resp_bytes,application_bytes=len(req)+resp_bytes,plan_ms=plan_ms,encode_ms=encode_ms,rtt_ms=rtt,client_verification_ms=verify_ms,measured_total_ms=plan_ms+encode_ms+rtt+verify_ms))
        sock.sendall(packet(HDR.pack(b'STOP',b'\x00'*32,0)))
    finally:srv.shutdown();srv.server_close();thread.join()
    save(out/'trials.csv',results);save(out/'parent_build.csv',meta);summary=[]
    for pol,_ in POLICIES:
      for k in (1,4,36):
        for method in METHODS:
          r=[v for v in results if v['policy']==pol and v['workload_size']==k and v['method']==method];u=[v for v in r if v['repeat']==0];med=lambda f:float(np.median([v[f] for v in r]));p95=lambda f:float(np.percentile([v[f] for v in r],95))
          summary.append(dict(record=rec,policy=pol,workload_size=k,method=method,workloads=len(u),timed_trials=len(r),rows=sum(v['rows'] for v in u),application_bytes=sum(v['application_bytes'] for v in u),nonempty_transfers=sum(v['application_bytes']>0 for v in u),requested_answers=sum(v['requested_answers'] for v in u),full_routes=sum(v['selected']=='full' for v in u),median_plan_ms=med('plan_ms'),median_rtt_ms=med('rtt_ms'),median_verify_ms=med('client_verification_ms'),median_total_ms=med('measured_total_ms'),p95_total_ms=p95('measured_total_ms')))
    save(out/'summary.csv',summary)
    info=dict(status='PASS_LOCAL_LOOPBACK_EXTENSION',record=rec,source_pair_sha256=h(X.tobytes()),raw_batch_sha256=bt['sha256'],tiles=tiles,source_rows=N,parent_policies=len(parents),archived_queries_matched=truth_checks,initial_interval_checks=initial_interval_checks,synthetic_interval_checks=synthetic,final_interval_checks=final_interval_checks,distinct_workloads=len(tasks),methods=len(METHODS),repeats=a.repeats,actual_timed_trials=len(results),verified_query_completions=verify_count,batch_hash_ms=batch_hash_ms,source_decode_ms=source_decode_ms,python=platform.python_version(),numpy=np.__version__,platform=platform.platform(),limits='Uniform native-time bridge only; repeated fixed workload; evidence contract not an optimization of network costs; warm localhost; no raw redistribution; includes union/selection/sorting in online timing, excludes common held setup and query plan creation; trusted answer different evidence product.')
    (out/'verification.json').write_text(json.dumps(info,indent=2)+'\n');print(json.dumps(info,indent=2),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--batch-dir',type=Path,required=True);p.add_argument('--evidence',type=Path,required=True);p.add_argument('--record',choices=RECORDS,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--repeats',type=int,default=2);main(p.parse_args())
