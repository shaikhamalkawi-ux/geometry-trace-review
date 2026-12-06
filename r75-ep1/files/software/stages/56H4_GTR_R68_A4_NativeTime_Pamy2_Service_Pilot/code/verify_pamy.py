"""Independent ledger audit: rational native interpolation, explicit row scans,
reconstructed request sets and framed message lengths, no weighted-prefix code.
"""
import argparse,csv,gzip,hashlib,io,itertools,json,math,statistics,struct,zipfile
from pathlib import Path
from fractions import Fraction as F
from collections import defaultdict,Counter
import numpy as np
H=Path(__file__).resolve().parents[1];E=H/'evidence';EPS=F(1,200)
def rows(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))
def sha(b):return hashlib.sha256(b).hexdigest()
def fhash(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def sgn(x):return (x>0)-(x<0)
def verdict(l,u):return 1 if l>0 else -1 if u<0 else 0 if l==u==0 else None
def metric(k,x,tau):return x if k=='abs' else x*x if k=='square' else int(x>tau)
def bound(c,v):
    terms=[(min(a*l,a*u),max(a*l,a*u)) for a,(l,u) in zip(c,v)]
    return sum(x[0] for x in terms),sum(x[1] for x in terms)
def calc(t,A,C,V,ind=False):
    a,b=A;c,d=C;da=t[b]-t[a];db=t[d]-t[c];dt=[t[i+1]-t[i] for i in range(len(t)-1)]
    if ind:
        x=[sum(dt[i]*V[i][j] for i in range(a,b)) for j in (0,1)];y=[sum(dt[i]*V[i][j] for i in range(c,d)) for j in (0,1)];return db*x[0]-da*y[1],db*x[1]-da*y[0]
    return bound([dt[i]*(db*(a<=i<b)-da*(c<=i<d)) for i in range(len(dt))],V)
def framed_length(b):return 5+min(len(b),len(gzip.compress(b,compresslevel=9,mtime=0)))
def native_split(t,X):
    # Exact rational interpolation in source units, separately from integer splitter.
    X=[tuple(F(float(v)) for v in row) for row in X];knots={0,len(t)-1}
    def lerp(a,b,i,j):return ((t[b]-t[i])*X[a][j]+(t[i]-t[a])*X[b][j])/(t[b]-t[a])
    stack=[(0,len(t)-1)]
    while stack:
        a,b=stack.pop()
        if b-a<2:continue
        er,i=max((max(abs(X[i][j]-lerp(a,b,i,j)) for j in (0,1)),-i) for i in range(a+1,b));i=-i
        if er>EPS/2:knots.add(i);stack.extend(((a,i),(i,b)))
    K=sorted(knots);Y=[None]*len(t)
    for a,b in zip(K,K[1:]):
        for i in range(a,b+1):Y[i]=[float(lerp(a,b,i,j)) for j in (0,1)]
    return K,np.asarray(Y,dtype='<f8')

def main(batches,out):
    locks=json.loads((E/'source_lock.json').read_text())['sources'];hist=rows(E/'R61_selected_ledger.csv');adm=rows(E/'R61_selected_admission.csv');query=rows(out/'query_ledger.csv');setup=rows(out/'parent_build.csv');trial=rows(out/'trials.csv');summary=rows(out/'summary.csv');sv=rows(out/'source_admission.csv');assert len(query)==720 and len(setup)==20 and len(trial)==11040 and len(summary)==54
    bytrial=defaultdict(list)
    for r in trial:bytrial[r['record'],int(r['parent']),r['query_ids']].append(r)
    count=Counter();historical=Counter();unweighted=Counter();metacount=0
    def ck(name,ok):
        assert ok,name;count[name]+=1
    for lock in locks:
        record=lock['record'];p=batches/lock['batch_file'];ck('batch_hash',p.stat().st_size==lock['batch_bytes'] and fhash(p)==lock['batch_sha256'])
        with zipfile.ZipFile(p) as z:
            b=z.read(lock['npz_member']);mb=z.read('Source_Metadata/metadata.json');ck('npz_metadata_hash',sha(b)==lock['npz_sha256'] and sha(mb)==lock['metadata_sha256']);a=np.load(io.BytesIO(b),allow_pickle=False);m=json.loads(mb);cols={c['name']:c['array_key'] for c in m['columns']};t=[int(v) for v in a[cols['time_stamp']]];X=np.column_stack([a[cols['position_0']],a[cols['position_1']]]).astype('<f8');ck('source_shape',len(t)==len(X)==4564 and np.isfinite(X).all() and np.array_equal(a[cols['time_stamp']],np.asarray(t)) and all(i<j for i,j in zip(t,t[1:])))
        r=next(v for v in sv if v['record']==record);dt=np.diff(t);ck('time_diagnostics',int(r['rows'])==len(t) and int(r['distinct_dt'])==len(set(dt)) and int(r['dt_min'])==min(dt) and int(r['dt_max'])==max(dt) and float(r['dt_median'])==np.median(dt))
        for p in range(10):
            s=next(r for r in setup if r['record']==record and int(r['parent'])==p);old=next(r for r in adm if r['record']==record and int(r['parent'])==p);qq=[r for r in query if r['record']==record and int(r['parent'])==p];hh=[r for r in hist if r['record']==record and int(r['parent'])==p];ck('historical_parent_link',len(qq)==len(hh)==36 and s['historical_base']==old['base'] and int(s['rows'])==int(old['rows']));origin,n=int(s['origin']),int(s['rows']);raw=X[origin:origin+n];T=t[origin:origin+n];K,Y=native_split(T,raw);miss=set(range(n))-set(K)
            ck('fresh_knots',len(K)==int(s['knots']) and len(miss)==int(s['missing_rows']) and np.array_equal(Y[K].view('u8'),raw[K].view('u8')))
            key=hashlib.sha256(json.dumps([lock['npz_sha256'],'R68-A4-fresh-native-coordinate-only',str(EPS),origin,n],separators=(',',':')).encode()+np.asarray(T,dtype='<i8').tobytes()+np.asarray(K,dtype='<i8').tobytes()+Y.tobytes()).digest();ck('fresh_base',key.hex()==s['new_base'] and key.hex()!=old['base'])
            error=max(abs(F(float(x))-F(float(y))) for x,y in zip(raw.ravel(),Y.ravel()));ck('exact_error',error==F(s['max_error_exact']) and error<=EPS)
            S=int(qq[0]['scale']);rational=lambda x:F(float(x))*S;assert all(rational(x).denominator==1 for x in list(raw.ravel())+list(Y.ravel()));real=[int(abs(rational(x)-rational(y))) for x,y in raw];held=[int(abs(rational(x)-rational(y))) for x,y in Y];gap=[int(rational(x)-rational(y)) for x,y in Y];ep=EPS*S;assert ep.denominator==1;V=[]
            for i,g in enumerate(gap):
                lo,hi=g-2*ep,g+2*ep;V.append((held[i],held[i]) if i in K else (int(0 if lo<=0<=hi else min(abs(lo),abs(hi))),int(max(abs(lo),abs(hi)))));ck('source_containment',V[-1][0]<=real[i]<=V[-1][1])
            tau=sorted(held)[(n-1)//2];defs=[]
            for i,(q,o) in enumerate(zip(qq,hh)):
                ck('query_link',int(q['query_id'])==i and all(q[k]==o[k] for k in ('metric','query','A','B','origin','source')) and q['historical_base']==o['base'] and q['new_base']==key.hex() and int(q['scale'])==S)
                kind=q['metric'];A,C=[tuple(map(int,q[k].split(':'))) for k in ('A','B')];a,b=A;c,d=C;da=T[b]-T[a];db=T[d]-T[c];w=[(T[j+1]-T[j])*(db*(a<=j<b)-da*(c<=j<d)) for j in range(n-1)];v=[(metric(kind,l,tau),metric(kind,u,tau)) for l,u in V[:-1]];z=[metric(kind,x,tau) for x in real[:-1]];actual=sum(c*x for c,x in zip(w,z));L,U=calc(T,A,C,v);il,iu=calc(T,A,C,v,True);vc,vi=verdict(L,U),verdict(il,iu)
                ck('direct_intervals',tuple(map(int,[q[x] for x in ('lo','hi','ind_lo','ind_hi','actual')]))==(L,U,il,iu,actual));ck('source_truth',int(q['truth'])==sgn(actual) and L<=actual<=U and (vc is None or vc==sgn(actual)) and (vi is None or vi==vc));ck('initial_verdict',int(q['coupled_initial'])==int(vc is not None) and int(q['separate_initial'])==int(vi is not None));ck('threshold',q['tau']==(str(tau) if kind=='exceedance' else 'None'))
                ck('historical_sign',int(q['historical_truth'])==int(o['truth']) and int(q['historical_sign_match'])==int(q['truth']==o['truth']) and (kind=='exceedance' or q['truth']==o['truth']));historical[kind]+=int(q['truth']==o['truth'])
                u=sgn((d-c)*sum(z[a:b])-(b-a)*sum(z[c:d]));ck('unweighted_diagnostic',u==int(q['unweighted_truth']));unweighted[kind]+=int(u!=sgn(actual))
                Q0=set() if vi is not None else {j for j,(l,u) in enumerate(v) if l<u and (a<=j<b or c<=j<d)};Q1=set() if vc is not None else {j for j,(l,u) in enumerate(v) if l<u and w[j]};ck('request_sets',len(Q0)==int(q['separate_rows']) and len(Q1)==int(q['coupled_rows']) and Q1<=Q0<=miss)
                for Q,ind in [(Q0,True),(Q1,False)]:vv=[(z[j],z[j]) if j in Q else x for j,x in enumerate(v)];ck('exact_completion',verdict(*calc(T,A,C,vv,ind))==sgn(actual))
                defs.append((Q0,Q1,sgn(actual),vc))
            for ids in [[i] for i in range(36)]+[list(range(i,i+4)) for i in range(0,36,4)]+[list(range(36))]:
                group=bytrial[record,p,';'.join(map(str,ids))];ck('trial_design',len(group)==12 and len({(x['method'],x['repeat']) for x in group})==12)
                Q0=set.union(*(defs[i][0] for i in ids));Q1=set.union(*(defs[i][1] for i in ids));QA={i for i in ids if defs[i][3] is None}
                for r in group:
                    method=r['method'];ans=method=='trusted_answer';Q=sorted(QA if ans else miss if method=='full' else Q0 if method=='separate_prefix' else Q1);selected=('full' if Q and set(Q)==miss else 'coupled_prefix') if method=='hybrid' else method
                    req=struct.pack('<4s32sI',b'ANS1' if ans else b'GET1',key,len(Q))+b''.join(struct.pack('<I',i) for i in Q);reply=struct.pack('<4s32sI',b'ANS2' if ans else b'ROW1',key,len(Q))+(struct.pack('<'+'b'*len(Q),*[defs[i][2] for i in Q]) if ans else b''.join(struct.pack('<Idd',i,*raw[i]) for i in Q));a,b=(framed_length(req),framed_length(reply)) if Q else (0,0)
                    ck('wire_accounting',int(r['request_bytes'])==a and int(r['response_bytes'])==b and int(r['application_bytes'])==a+b);ck('trial_rows',r['selected']==selected and int(r['rows'])==(0 if ans else len(Q)) and int(r['requested_answers'])==(len(Q) if ans else 0));parts=[float(r[x]) for x in ('plan_ms','encode_ms','rtt_ms','client_verify_ms')];ck('timing_arithmetic',all(x>=0 and math.isfinite(x) for x in parts) and math.isclose(sum(parts),float(r['measured_total_ms']),abs_tol=1e-12))
    for s in summary:
        rr=[r for r in trial if (s['record']=='ALL' or r['record']==s['record']) and r['workload_size']==s['workload_size'] and r['method']==s['method']];u=[r for r in rr if r['repeat']=='0'];ck('summary_counts',len(rr)==int(s['timed_trials']) and len(u)==int(s['workloads']) and sum(int(r['rows']) for r in u)==int(s['rows']) and sum(int(r['application_bytes']) for r in u)==int(s['application_bytes']) and sum(int(r['application_bytes'])>0 for r in u)==int(s['requests']));v=[float(r['measured_total_ms']) for r in rr];ck('summary_time',math.isclose(statistics.median(v),float(s['median_ms']),abs_tol=1e-12) and math.isclose(np.percentile(v,95),float(s['p95_ms']),abs_tol=1e-12))
    result=dict(status='PASS',checks=dict(count),total_checks=sum(count.values()),historical_sign_matches=dict(historical),unweighted_sign_disagreements=dict(unweighted),note='Independent rational parent reconstruction, direct weighted row arithmetic, deterministic expected TCP frame lengths and recorded timing aggregation. Actual packet reception bit assertions are from service run; elapsed times are not independently physically replicated by this verifier.')
    print(json.dumps(result,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--batch-dir',type=Path,required=True);p.add_argument('--results',type=Path,default=H/'results/live');a=p.parse_args();main(a.batch_dir,a.results)
