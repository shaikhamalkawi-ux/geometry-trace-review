"""R61-Q1: reuse source-verified R58/R60 representations."""
import os,sys,csv,json,hashlib,itertools,traceback
from pathlib import Path
from fractions import Fraction as F
from math import lcm
from concurrent.futures import ProcessPoolExecutor,as_completed
import numpy as np
ROOT=Path(__file__).resolve().parent
R60=Path(os.environ.get('R60_WORK','/mnt/data/56H4_R60_Transfer'))
sys.path.insert(0,str(R60))
import transfer as R
import overlap as O
from sib import coord as darus_coord
from query_math import *
R57=R.ENV;R3=R57.parent/'deps/ET_R3'
R58=Path(os.environ.get('R58_WORK','/mnt/data/56H4_R58_Overlap_Committee'))
ADM={(r['app'],r['record'],r['policy'],int(r['parent'])):r for r in R.rows(R58/'source_admission.csv')}
PAM={(int(r['parent']),r['segment']):r for r in R.rows(R60/'admission.csv')}
SELECT=[min([r for r in R.SEL if int(r['parent_id'])==p],key=lambda r:r['segment_name']) for p in sorted({int(r['parent_id']) for r in R.SEL})]
assert len(SELECT)==36

def normalized(V,X,Y):
    den=1
    for v in V:
        for a in v:
            if isinstance(a,F):den=lcm(den,a.denominator)
    def f(a):
        b=a*den;assert int(b)==b;return int(b)
    return [(f(l),f(u)) for l,u in V],[f(x) for x in X],[f(y) for y in Y]

def evaluate(app,record,pol,par,joint,origin,src,base,t,X,truth,held,V,fmt):
    assert all(l<=x<=u for (l,u),x in zip(V,truth));assert len(t)==len(V)==len(truth)==len(held)
    VV,xx,yy=normalized(V,truth,held);t=exact_times([int(a) if isinstance(a,(int,np.integer)) else a for a in t]);n=len(t)
    W=O.windows(0,n-1);pairs=[(W[i],W[j],f'{i}-{j}') for i,j in itertools.combinations(range(5),2)]+[(W[0],(0,n-1),'first-full'),(W[2],(0,n-1),'middle-full')]
    out=[]
    for kind in ('abs','square','exceedance'):
        B,z,h,tau=transform(VV,xx,yy,kind)
        for A,C,name in pairs:
            c=coefficients(t,A,C);L,U=bounds(c,B);il,iu=separate(t,A,C,B);assert il<=L<=U<=iu
            j=sum(q*v for q,v in zip(c,z));yh=sum(q*v for q,v in zip(c,h));truth_j=sign(j);assert L<=j<=U
            vi=verdict(il,iu);vc=verdict(L,U);assert vi is None or vi==vc==truth_j;assert vc is None or vc==truth_j
            a,b=A;d,e=C
            Q0=[] if vi is not None else [i for i,(l,u) in enumerate(B[:-1]) if l<u and (a<=i<b or d<=i<e)]
            Q1=[] if vc is not None else [i for i,(q,(l,u)) in enumerate(zip(c,B)) if q and l<u]
            assert set(Q1)<=set(Q0)
            for Q,method in [(Q0,'independent'),(Q1,'coupled')]:
                s=set(Q);v=[(z[i],z[i]) if i in s else w for i,w in enumerate(B)]
                ans=separate(t,A,C,v) if method=='independent' else bounds(c,v)
                assert verdict(*ans)==truth_j,(app,record,par,kind,name,method,ans,truth_j)
            Qopt=oracle(c,B,z,L,U,truth_j);assert set(Qopt)<=set(Q1)
            s=set(Qopt);assert verdict(*bounds(c,[(z[i],z[i]) if i in s else w for i,w in enumerate(B)]))==truth_j
            scope=O.sha(json.dumps([base,'R61-Q1',pol,joint,origin,A,C,kind,str(tau)],separators=(',',':')).encode())
            b0=sum(O.exchanges(Q0,X,src,scope,origin,fmt,truth,joint));b1=sum(O.exchanges(Q1,X,src,scope,origin,fmt,truth,joint));hdr=O.HDR.pack(b'GAP2',bytes.fromhex(src),bytes.fromhex(scope),2,fmt,0,origin);direct=len(O.pack(hdr))+len(O.pack(hdr+bytes([truth_j+1]))) if Q1 else 0
            out.append(dict(app=app,record=record,policy=pol,parent=par,joint=joint,metric=kind,query=name,origin=origin,A=f'{A[0]}:{A[1]}',B=f'{C[0]}:{C[1]}',truth=truth_j,held=sign(yh),ind_initial=int(vi is not None),coupled_initial=int(vc is not None),ind_rows=len(Q0),coupled_rows=len(Q1),oracle_rows=len(Qopt),ind_bytes=b0,coupled_bytes=b1,direct_bytes=direct,lo=str(L),hi=str(U),ind_lo=str(il),ind_hi=str(iu),actual=str(j),threshold=str(tau),source=src,base=base))
    return out

def darus(m):
    O.coord=darus_coord
    BASE=R57/'et2';raw=(BASE/'inputs'/m['name']).read_bytes();assert O.sha(raw)==m['sha256'] and hashlib.md5(raw).hexdigest()==m['publisher_md5']
    t,x,meta=O.extract(raw);assert all(meta[k]==m[k] for k in ('rows','position_sha256','time_sha256','axis_index'))
    xx=[darus_coord(v) for v in x];g0=[a-b for a,b in xx];g=F(max(g0)-min(g0),100);assert g.denominator==1
    ledger=[z for z in csv.DictReader((R3/'results/late_query_ledger.csv').open()) if int(z['record'])==m['record_id']]
    out=[];adm=[]
    for q in ledger:
        pol=q['peak_m'];par=int(q['parent_window']);e=O.integer(pol);h0=min(2*e,g.numerator)
        packet=(R3/'results/packets'/f"{m['record_id']:02d}_{pol}_{par:02d}"/'base.etpacket').read_bytes()
        h,tt,K,Y,a,b=O.parent_from_bytes(packet);assert h['source']==m['sha256'] and h['policy']['coordinate_m']==pol and O.T.eq(t[a:b+1],tt) and O.T.eq(x[a+K],Y[K])
        Y=[darus_coord(v) for v in Y];K=set(map(int,K));X=xx[a:b+1];assert all(max(abs(u-s),abs(v-z))<=e and abs((u-v)-(s-z))<=g for (u,v),(s,z) in zip(X,Y));assert all(X[i]==Y[i] for i in K)
        truth=[abs(u-v) for u,v in X];held=[abs(u-v) for u,v in Y];V=[(held[i],held[i]) if i in K else O.absrange(u-v,h0) for i,(u,v) in enumerate(Y)]
        base=O.sha(packet);ref=ADM['DaRUS',str(m['record_id']),pol,par];assert base==ref['base'] and m['sha256']==ref['source'] and len(X)==int(ref['rows']) and len(K)==int(ref['knots'])
        out+=evaluate('DaRUS',str(m['record_id']),pol,par,0,a,m['sha256'],base,tt,x[a:b+1],truth,held,V,0)
        adm.append(dict(app='DaRUS',record=str(m['record_id']),policy=pol,parent=par,joint=0,rows=len(X),knots=len(K),source=m['sha256'],base=base))
    return out,adm

def omx(reg):
    M=O.OMX.load(reg);out=[];adm=[]
    for par,(a,b) in enumerate(M['W']):
        K=O.OMX.propose(M,a,b,'joint');A=O.OMX.verify(M,a,b,K);assert O.OMX.passes(A,'joint');Y=A['Y'];X=M['x'][a:b+1];Ks={i-a for i in K};base=O.sha(O.OMX.canon(dict(source=M['source'],window=[a,b],knots=K,cert=O.OMX.cert(A,'joint'))))
        ref=ADM['OMX',reg['file'],'4ticks_gap1pct',par];assert base==ref['base'] and M['source']==ref['source'] and len(X)==int(ref['rows']) and len(K)==int(ref['knots'])
        for j in range(4):
            h=min(2*M['ep'],F(M['rg'][j],100));gap=[u[j]-u[j+4] for u in X];yg=[u[j]-u[j+4] for u in Y];assert all(abs(g-z)<=h for g,z in zip(gap,yg));truth=list(map(abs,gap));held=list(map(abs,yg));V=[(held[i],held[i]) if i in Ks else O.absrange(v,h) for i,v in enumerate(yg)];raw=[(u[j],u[j+4]) for u in X]
            out+=evaluate('OMX',reg['file'],'4ticks_gap1pct',par,j,a,M['source'],base,M['t'][a:b+1],raw,truth,held,V,1)
            adm.append(dict(app='OMX',record=reg['file'],policy='4ticks_gap1pct',parent=par,joint=j,rows=len(X),knots=len(K),source=M['source'],base=base))
    return out,adm

def pamy(r):
    pid=int(r['parent_id']);b=R.BATCH[pid];assert b['original_batch_sha256']==R.ORIG[pid]['sha256'];out=[];adm=[]
    for r,t,x,meta in R.load_batch(R.R36/'selected_inputs'/b['file'],b,[z for z in R.REG if int(z['parent_id'])==pid],[r]):
        name=r['segment_name'];W=R.deciles(len(t));K=R.signed_proposal(t,x,W)[1] if all(R.garea(R.ints(x)[1])) else list(range(len(t)));cert,y=R.local_audit(t,x,K,W)
        if not(cert['global_direct'] and cert['local_direct']) and len(K)<len(t):K=list(range(len(t)));cert,y=R.local_audit(t,x,K,W)
        old=json.loads((R.R36/'results/expanded'/f'parent_{pid}'/(name+'.deciles.json')).read_text());assert old['status']=='PASS' and old['source']==meta
        rr=next(z for z in old['records'] if z['method']=='signed_query');assert len(K)==rr['knots'];details=[z for z in old['details'] if z['method']=='signed_query'];assert len(details)==len(cert['windows'])==60
        for a0,b0 in zip(details,cert['windows']):assert all(a0[k]==v for k,v in b0.items())
        packet=R.pack_fixed(t,x,K,meta,W,cert);hd,k2,x2=R.verify_review(packet,t,x,meta,W,recompute=False);assert K==k2 and np.array_equal(x2.view('u8'),x[K].view('u8'));base=R.sha(packet);assert base==rr['archive_sha256']==PAM[pid,name]['base'];src=meta['npz_sha256'];assert src==r['sha256']==PAM[pid,name]['source'];ks=set(K)
        den=max(float(v).as_integer_ratio()[1].bit_length()-1 for A in (x[:,:2],y[:,:2]) for v in A.ravel());S=(1<<max(den,3))*125;e=F('0.005')*S;assert e.denominator==1;e=e.numerator
        def coord(v):
            a,b=[F(float(q))*S for q in v];assert a.denominator==b.denominator==1;return a.numerator,b.numerator
        O.coord=coord;X=[coord(v) for v in x[:,:2]];Y=[coord(v) for v in y[:,:2]];assert all(X[i]==Y[i] for i in ks) and all(max(abs(a-b) for a,b in zip(u,v))<=e for u,v in zip(X,Y))
        gap=[a-b for a,b in X];yg=[a-b for a,b in Y];truth=list(map(abs,gap));held=list(map(abs,yg));V=[(held[i],held[i]) if i in ks else O.absrange(yg[i],2*e) for i in range(len(X))]
        for par,(a,b0) in enumerate(W):
            out+=evaluate('Pamy2',f'{pid}/{name}','0.005_coordinate_only',par,0,a,src,base,t[a:b0+1],x[a:b0+1,:2],truth[a:b0+1],held[a:b0+1],V[a:b0+1],0)
            adm.append(dict(app='Pamy2',record=f'{pid}/{name}',policy='0.005_coordinate_only',parent=par,joint=0,rows=b0-a+1,knots=sum(a<=i<=b0 for i in ks),source=src,base=base))
    return out,adm

def main():
    sy=synth();print('Synthetic',sy,flush=True);(ROOT/'synthetic.json').write_text(json.dumps(sy,indent=2)+'\n')
    tasks=[(darus,m) for m in json.loads((R57/'et2/provenance/source_admission.json').read_text())]+[(omx,r) for r in R.rows(R60/'omx/results/source_registry.csv')]+[(pamy,r) for r in SELECT]
    out=[];adm=[];errors=[];ck=ROOT/'checkpoints';ck.mkdir(exist_ok=True)
    with ProcessPoolExecutor(max_workers=4) as ex:
        fs={ex.submit(f,r):(i,f.__name__) for i,(f,r) in enumerate(tasks)}
        for fut in as_completed(fs):
            i,n=fs[fut]
            try:
                rr,aa=fut.result();out+=rr;adm+=aa;R.save(ck/f'{i}_queries.csv',rr);R.save(ck/f'{i}_admission.csv',aa);print('PASS',i,n,len(rr),flush=True)
            except Exception as e:errors.append(dict(i=i,kind=n,error=repr(e),trace=traceback.format_exc()));print('HOLD',i,n,repr(e),flush=True)
    (ROOT/'errors.json').write_text(json.dumps(errors,indent=2));assert not errors,errors
    assert len(out)==35280 and len(adm)==980,(len(out),len(adm))
    R.save(ROOT/'ledger.csv',sorted(out,key=lambda r:(r['app'],r['record'],r['policy'],r['parent'],r['joint'],r['metric'],r['query'])))
    R.save(ROOT/'admission.csv',sorted(adm,key=lambda r:(r['app'],r['record'],r['policy'],r['parent'],r['joint'])))
    print('COMPLETE',len(out),len(adm),flush=True)
if __name__=='__main__':main()
