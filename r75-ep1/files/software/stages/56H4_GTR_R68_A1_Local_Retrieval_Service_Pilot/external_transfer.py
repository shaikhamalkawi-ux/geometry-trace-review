"""R64-E1: frozen R61 arithmetic on independent experimental signals.
Only a coordinate-error parent is transferred; no damage classification.
"""
import argparse,csv,gzip,hashlib,itertools,json,math,struct,sys
from pathlib import Path
from fractions import Fraction as F
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from query_math import coefficients,bounds,separate,verdict,sign,transform,oracle,synth
ROOT=Path(__file__).resolve().parent
HDR=struct.Struct('<4s32s32sBBIQ');assert HDR.size==82
POLICIES=(('primary_1pct',F(1,100)),('sensitivity_5pct',F(1,20)))

def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):
    h=hashlib.sha256();m=hashlib.md5()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''):h.update(b);m.update(b)
    return h.hexdigest(),m.hexdigest()
def save(p,rows):
    assert rows
    with open(p,'w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def js(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
def scale_for(X,epsilon):return math.lcm(max(float(v).as_integer_ratio()[1] for v in X.ravel()),epsilon.denominator)
def integers(X,S):
    ans=[]
    for r in X:
        vals=[float(v).as_integer_ratio() for v in r];assert all(S%d==0 for _,d in vals)
        ans.append(tuple(n*(S//d) for n,d in vals))
    return ans

def raw_upc(path,lock):
    assert path.stat().st_size==lock['publisher_original_size']
    hs,hm=digest(path);assert (hs,hm)==(lock['acquisition_raw_sha256'],lock['acquisition_raw_md5'])
    X=np.empty((99097,2),dtype='<f8');n=0
    with path.open(newline='',encoding='utf-8-sig') as f:
        rr=csv.reader(f);header=next(rr);assert header==[f'sensor_{i}' for i in range(1,25)],header
        for row in rr:
            assert len(row)==24 and n<99097,(n,len(row))
            vals=list(map(float,row));assert all(math.isfinite(v) for v in vals),(n,'nonfinite')
            X[n]=[vals[0],vals[3]];n+=1
    assert n==99097,n
    info=dict(record=lock['local_name'],role=lock['role'],source=hs,raw_md5=hm,rows=n,columns=24,pair='sensor_1,sensor_4',pair_sha256=sha(X.tobytes()),raw_format='original CSV; parsed binary64',status='PASS')
    return X,info

def max_span(X):return max(F(float(X[:,j].max()))-F(float(X[:,j].min())) for j in range(2))

def parent_copy(X,eps):
    """Exact integer peak splitting, half-tolerance proposer, rounded export re-verification."""
    n=len(X);assert n>=9
    S=scale_for(X,eps);P=integers(X,S);e=eps*S;assert e.denominator==1;e=e.numerator
    K={0,n-1};stack=[(0,n-1)]
    while stack:
        a,b=stack.pop();d=b-a
        if d<2:continue
        u,v=P[a],P[b];dx=v[0]-u[0];dy=v[1]-u[1];err=-1;idx=-1
        for i in range(a+1,b):
            k=i-a;w=P[i];q=max(abs((w[0]-u[0])*d-dx*k),abs((w[1]-u[1])*d-dy*k))
            if q>err:err,idx=q,i
        if 2*err>e*d:K.add(idx);stack.extend(((idx,b),(a,idx)))
    K=sorted(K);Y=np.empty_like(X)
    for a,b in zip(K,K[1:]):
        Y[a]=X[a];Y[b]=X[b];d=b-a;u,v=P[a],P[b]
        for i in range(a+1,b):
            k=i-a;Y[i]=[float(F(u[j]*d+(v[j]-u[j])*k,S*d)) for j in (0,1)]
    T=math.lcm(scale_for(Y,eps),S);XX=integers(X,T);YY=integers(Y,T)
    e2=eps*T;assert e2.denominator==1;e2=e2.numerator
    max_err=max(abs(x[j]-y[j]) for x,y in zip(XX,YY) for j in (0,1));assert max_err<=e2
    assert np.array_equal(X[K].view('u8'),Y[K].view('u8'))
    V=[];truth=[];held=[];ks=set(K)
    for i,(x,y) in enumerate(zip(XX,YY)):
        z=abs(x[0]-x[1]);g=y[0]-y[1];hy=abs(g);l,u=g-2*e2,g+2*e2
        interval=(hy,hy) if i in ks else (0 if l<=0<=u else min(abs(l),abs(u)),max(abs(l),abs(u)))
        assert interval[0]<=z<=interval[1];V.append(interval);truth.append(z);held.append(hy)
    return K,Y,V,truth,held,T,F(max_err,T)

def pack(b):return min((b,gzip.compress(b,compresslevel=9,mtime=0)),key=len)
def unpack(b):return gzip.decompress(b) if b.startswith(b'\x1f\x8b') else b

def exchange(Q,X,src,scope,origin):
    if not Q:return 0
    h=HDR.pack(b'GAP2',bytes.fromhex(src),bytes.fromhex(scope),1,0,len(Q),origin)
    request=pack(h+b''.join(struct.pack('<I',i+origin) for i in Q))
    response=pack(h+b''.join(struct.pack('<Idd',i+origin,*map(float,X[i])) for i in Q))
    q,r=unpack(request),unpack(response);assert q[:82]==r[:82]==h
    assert [i-origin for i, in struct.iter_unpack('<I',q[82:])]==Q
    rec=list(struct.iter_unpack('<Idd',r[82:]));assert len(rec)==len(Q)
    for (i,a,b),j in zip(rec,Q):assert i==j+origin and struct.pack('<dd',a,b)==struct.pack('<dd',*map(float,X[j]))
    return len(request)+len(response)

def evaluate_record(X,record,source,span,policies=POLICIES):
    assert X.ndim==2 and X.shape[1]==2 and len(X)>=81 and np.isfinite(X).all()
    n=len(X);D=[];rows=[]
    for pname,ratio in policies:
        eps=span*ratio;assert eps>0
        for par in range(10):
            origin=par*(n-1)//10;end=(par+1)*(n-1)//10;raw=X[origin:end+1];p=len(raw)
            K,Y,V,xx,yy,S,maxerr=parent_copy(raw,eps)
            base=sha(json.dumps([source,pname,str(eps),origin,end],separators=(',',':')).encode()+np.asarray(K,dtype='<i8').tobytes()+Y.tobytes())
            D.append(dict(record=record,source=source,policy=pname,parent=par,origin=origin,end=end,rows=p,knots=len(K),tolerance=str(eps),max_export_error=str(maxerr),base=base,verified='PASS'))
            t=list(range(p));d=p-1;W=[(j*d//8,(j+4)*d//8) for j in range(5)]
            pairs=[(W[i],W[j],f'{i}-{j}') for i,j in itertools.combinations(range(5),2)]+[(W[0],(0,d),'first-full'),(W[2],(0,d),'middle-full')]
            for kind in ('abs','square','exceedance'):
                B,z,h,tau=transform(V,xx,yy,kind)
                for A,C,qname in pairs:
                    c=coefficients(t,A,C);L,U=bounds(c,B);il,iu=separate(t,A,C,B);assert il<=L<=U<=iu
                    j=sum(v*w for v,w in zip(c,z));held=sum(v*w for v,w in zip(c,h));label=sign(j);vi=verdict(il,iu);vc=verdict(L,U)
                    assert L<=j<=U and (vi is None or vi==vc==label) and (vc is None or vc==label)
                    a,b=A;g,e=C
                    Q0=[] if vi is not None else [i for i,(l,u) in enumerate(B[:-1]) if l<u and (a<=i<b or g<=i<e)]
                    Q1=[] if vc is not None else [i for i,(q,(l,u)) in enumerate(zip(c,B)) if q and l<u]
                    assert set(Q1)<=set(Q0)
                    for Q,method in [(Q0,'ind'),(Q1,'coupled')]:
                        ss=set(Q);v=[(z[i],z[i]) if i in ss else w for i,w in enumerate(B)]
                        ans=separate(t,A,C,v) if method=='ind' else bounds(c,v);assert verdict(*ans)==label
                    Qopt=oracle(c,B,z,L,U,label);ss=set(Qopt);assert ss<=set(Q1)
                    assert verdict(*bounds(c,[(z[i],z[i]) if i in ss else w for i,w in enumerate(B)]))==label
                    scope=sha(json.dumps([base,'R64-E1',pname,origin,A,C,kind,str(tau)],separators=(',',':')).encode())
                    b0=exchange(Q0,raw,source,scope,origin);b1=exchange(Q1,raw,source,scope,origin)
                    hd=HDR.pack(b'GAP2',bytes.fromhex(source),bytes.fromhex(scope),2,0,0,origin)
                    direct=len(pack(hd))+len(pack(hd+bytes([label+1]))) if Q1 else 0
                    rows.append(dict(record=record,source=source,policy=pname,parent=par,metric=kind,query=qname,A=f'{A[0]}:{A[1]}',B=f'{C[0]}:{C[1]}',truth=label,held=sign(held),ind_initial=int(vi is not None),coupled_initial=int(vc is not None),ind_rows=len(Q0),coupled_rows=len(Q1),oracle_rows=len(Qopt),ind_bytes=b0,coupled_bytes=b1,direct_bytes=direct,lo=str(L),hi=str(U),ind_lo=str(il),ind_hi=str(iu),actual=str(j),threshold=str(tau),scale=str(S),base=base))
    return D,rows

def summarize(rows):
    groups={}
    for r in rows:
        for record in (r['record'],'ALL'):
            for metric in (r['metric'],'ALL'):
                k=(record,r['policy'],metric)
                g=groups.setdefault(k,dict(record=record,policy=r['policy'],metric=metric,comparisons=0,held_errors=0,ind_initial=0,coupled_initial=0,ind_rows=0,coupled_rows=0,oracle_rows=0,ind_bytes=0,coupled_bytes=0,direct_bytes=0,lower_byte_cases=0,higher_byte_cases=0,tie_byte_cases=0))
                g['comparisons']+=1;g['held_errors']+=int(r['held']!=r['truth'])
                for f in ('ind_initial','coupled_initial','ind_rows','coupled_rows','oracle_rows','ind_bytes','coupled_bytes','direct_bytes'):g[f]+=int(r[f])
                g['lower_byte_cases']+=int(r['coupled_bytes']<r['ind_bytes']);g['higher_byte_cases']+=int(r['coupled_bytes']>r['ind_bytes']);g['tie_byte_cases']+=int(r['coupled_bytes']==r['ind_bytes'])
    out=[]
    for k,g in sorted(groups.items()):
        g['saving_pct']=round(100*(1-g['coupled_bytes']/g['ind_bytes']),8) if g['ind_bytes'] else None;out.append(g)
    return out

def test_one(args):
    p,lock,span=args;X,info=raw_upc(p,lock);D,R=evaluate_record(X,info['record'],info['source'],span)
    print('PASS',info['record'],len(R),flush=True);return info,D,R

def synthetic_check():
    t=np.arange(201);x=np.column_stack((np.sin(t/11),np.cos(t/13))).astype('<f8')
    D,R=evaluate_record(x,'synthetic-not-experiment',sha(x.tobytes()),F(2));assert len(D)==20 and len(R)==720
    return dict(query_math=synth(),synthetic_export_parents=len(D),synthetic_comparisons=len(R))

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--raw-dir',type=Path);ap.add_argument('--output',type=Path,required=True);ap.add_argument('--workers',type=int,default=2);ap.add_argument('--self-test',action='store_true');a=ap.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    sy=synthetic_check();js(a.output/'synthetic.json',sy);print(sy,flush=True)
    if a.self_test:return
    assert a.raw_dir and a.raw_dir.is_dir()
    lock=json.loads((ROOT/'upc_source_lock.json').read_text());cal=[r for r in lock if r['role']=='calibration'];assert len(cal)==1
    X,ci=raw_upc(a.raw_dir/cal[0]['local_name'],cal[0]);span=max_span(X);assert span>0
    js(a.output/'calibration.json',dict(source=ci,span=str(span),policies={n:str(span*r) for n,r in POLICIES},protocol_sha256=sha((ROOT/'PROTOCOL.md').read_bytes()),query_math_sha256=sha((ROOT/'query_math.py').read_bytes())))
    print('Calibration frozen',str(span),{n:str(span*r) for n,r in POLICIES},flush=True)
    args=[(a.raw_dir/r['local_name'],r,span) for r in lock if r['role']=='test']
    with ProcessPoolExecutor(max_workers=a.workers) as pool:out=list(pool.map(test_one,args))
    sources=[ci]+[i for i,_,_ in out];assert len({r['source'] for r in sources})==len({r['pair_sha256'] for r in sources})==5
    parents=[r for _,dd,_ in out for r in dd];rows=[r for _,_,rr in out for r in rr];assert len(parents)==80 and len(rows)==2880
    save(a.output/'source_admission.csv',sources);save(a.output/'parent_witness.csv',parents);save(a.output/'comparison_ledger.csv',rows);save(a.output/'summary.csv',summarize(rows))
    js(a.output/'run_status.json',dict(status='PASS',calibration_records=1,test_records=4,admitted_raw_records=5,parents=80,comparisons=len(rows),source_files_in_output=0,python=sys.version,numpy=np.__version__))
    print('COMPLETE',len(rows),flush=True)
if __name__=='__main__':main()
