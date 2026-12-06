"""Second arithmetic path. Reads persisted checkpoints and selected archive bytes.
No import of proposer, primary verifier or primary codec.
"""
from pathlib import Path
import json, csv, gzip, struct, hashlib, sys, os
from concurrent.futures import ProcessPoolExecutor, as_completed
import numpy as np
from fractions import Fraction
from extract import extract
ROOT=Path(__file__).resolve().parents[1]
def sha(b):return hashlib.sha256(b).hexdigest()

def unpack_exact(a):
    # IEEE 754 decode, unlike primary as_integer_ratio conversion
    raw=np.ascontiguousarray(a,dtype='<f8').view('<u8').ravel();vals=[];maxd=0
    for u in raw.tolist():
        e=(u>>52)&2047; f=u&((1<<52)-1); assert e!=2047
        m=f if not e else f+(1<<52); power=-1074 if not e else e-1075
        if not m:power=0
        else:
            while power<0 and not m&1:m>>=1;power+=1
        if u>>63:m=-m
        vals.append((m,power));maxd=max(maxd,-power)
    return maxd,[m<<(maxd+p) for m,p in vals]

def points(x):
    d,z=unpack_exact(x);return d,list(zip(z[::2],z[1::2]))

def signed_area(X):
    # trapezoidal integral of y dx around translated closed path, opposite sign
    ox,oy=X[0];a,b=0,0;out=0
    for x,y in X[1:]:
        c,d=x-ox,y-oy;out-=(c-a)*(b+d);a,b=c,d
    # closing edge to translated zero
    out+=a*b
    return out

def parse_archive(b):
    p=gzip.decompress(b);ml=int.from_bytes(p[:4],'little');h=json.loads(p[4:4+ml]);n,m=h['n'],h['m'];p=p[4+ml:];assert len(p)==8*n+20*m
    if h['layout']=='raw':
        t=np.frombuffer(p[:8*n],'<f8');k=np.frombuffer(p[8*n:8*n+4*m],'<u4');x=np.frombuffer(p[8*n+4*m:],'<f8').reshape(m,2)
    else:
        assert h['layout']=='xorplane'
        def read_planes(p,count,width):
            a=np.frombuffer(p,'u1').reshape(width,count);q=np.zeros(count,dtype='uint64')
            for i in range(width):q|=a[i].astype('uint64')<<(8*i)
            return np.bitwise_xor.accumulate(q)
        t=read_planes(p[:8*n],n,8).view('float64');k=read_planes(p[8*n:8*n+4*m],m,4);s=8*n+4*m;x=np.column_stack((read_planes(p[s:s+8*m],m,8).view('float64'),read_planes(p[s+8*m:],m,8).view('float64')))
    return h,t,k.tolist(),x

def check_record(m):
    b=(ROOT/'inputs'/m['name']).read_bytes();assert sha(b)==m['sha256'];t,x,_=extract(b);_,T=unpack_exact(t);dx,X=points(x);S=1<<dx;n=len(t);cp=json.loads((ROOT/'results/checkpoints'/f"{m['record_id']:02d}.json").read_text());out=[]
    for rec,d in zip(cp['certificates'],cp['decisions']):
        k=rec['retained_indices'];cert=rec['certificate'];E=Fraction(rec['peak_m']);method=rec['method'];W=[(a['first'],a['last']) for a in cert['windows']];assert W==[(0,n-1)]+[(j*(n-1)//10,(j+1)*(n-1)//10) for j in range(10)]; assert k[0]==0 and k[-1]==n-1 and all(a<b for a,b in zip(k,k[1:])); y=np.empty_like(x);y[k]=x[k]
        max_num=0;max_den=1;ds=[]
        for a,b in zip(k,k[1:]):
            dt=T[b]-T[a];ds.append(abs(signed_area(X[a:b+1])));ax,ay=X[a];bx,by=X[b]
            for i in range(a+1,b):
                u=T[b]-T[i];v=T[i]-T[a];q0=ax*u+bx*v;q1=ay*u+by*v;den=dt*S
                err=max(abs(q0-X[i][0]*dt),abs(q1-X[i][1]*dt))
                if err*max_den>max_num*dt:max_num,max_den=err,dt
                # CPython int true division, independently assembled barycentric numerator
                y[i]=[q0/den,q1/den]
        assert Fraction(max_num,max_den*S)==Fraction(int(cert['ideal_peak_num']),int(cert['ideal_peak_den']))
        dy,Y=points(y);dd=max(dx,dy);assert dd==cert['scale_pow2'];sx=1<<(dd-dx);sy=1<<(dd-dy);den=1<<dd
        max_pe=max(max(abs(a*sx-c*sy),abs(b*sx-d*sy)) for (a,b),(c,d) in zip(X,Y));assert Fraction(max_pe,den)==Fraction(int(cert['export_peak_num']),int(cert['export_peak_den']))
        peak=Fraction(max_pe,den)<=E and Fraction(max_num,max_den*S)<=E;assert peak==cert['peak_pass']
        km={v:i for i,v in enumerate(k)};ref=[];rest=[];rr=[]
        for j,((a,b),w) in enumerate(zip(W,cert['windows'])):
            J=signed_area(X[a:b+1])*sx*sx;R=signed_area(Y[a:b+1])*sy*sy;assert J==int(w['reference_twice_int']) and R==int(w['export_twice_int']);anc=a in km and b in km;assert anc==w['anchored'];sign=None if J==0 else J*R>0;assert sign==w['sign'];direct=peak and (j>0 or J!=0) and 20*abs(J-R)<=abs(J) and sign is not False;strong=False
            if anc:
                u,v=km[a],km[b];I=signed_area([X[i] for i in k[u:v+1]])*sx*sx;D=sum(ds[u:v])*sx*sx;assert I==int(w['retained_twice_int']) and D==int(w['defect_twice_int']);direct=direct and 20*abs(J-I)<=abs(J) and (J==0 or J*I>0);strong=direct and 20*D<=abs(J)
            assert bool(direct)==w['direct'] and bool(strong)==w['strong'];rr.append((bool(direct),bool(strong),anc))
            if j:
                ref.append(max(abs(p-q) for p,q in X[a:b+1])*sx);rest.append(max(abs(p-q) for p,q in Y[a:b+1])*sy)
        assert cert['global_direct']==rr[0][0] and cert['global_strong']==rr[0][1] and cert['local_direct']==all(a and c for a,b,c in rr[1:]) and cert['local_strong']==all(b for a,b,c in rr[1:]);assert [int(z) for z in d['reference_max_gap_int']]==ref and [int(z) for z in d['restored_max_gap_int']]==rest
        if method in ('full','direct_query','strong_query'):
            b=(ROOT/'results/archives'/f"{m['record_id']:02d}_{rec['peak_m']}_{method}.gtr.gz").read_bytes();assert sha(b)==rec['archive_sha256'];h,tt,kk,xx=parse_archive(b);assert h['certificate']==cert and h['source']['sha256']==m['sha256'] and kk==k and np.array_equal(tt.view('u8'),t.view('u8')) and np.array_equal(xx.view('u8'),x[k].view('u8'))
        out.append({'record_id':m['record_id'],'peak_m':rec['peak_m'],'method':method,'position_peaks':'PASS','geometry_11':'PASS','gap_10':'PASS','archive_readback':'PASS' if method in ('full','direct_query','strong_query') else 'not persisted; primary decode/recheck recorded'})
    return out

def main():
    rows=[];ms=json.loads((ROOT/'results/source_admission.json').read_text())
    with ProcessPoolExecutor(max_workers=4) as pool:
        for f in as_completed([pool.submit(check_record,m) for m in ms]):
            r=f.result();rows+=r;print(r[0]['record_id'],'independent PASS',flush=True)
    rows.sort(key=lambda x:(x['record_id'],x['peak_m'],x['method']));assert len(rows)==132
    with (ROOT/'results/independent_verification.csv').open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print('132 exact peak/geometry/priority cases; 66 independent archive readbacks; 1452 geometry records; 1320 window gaps')
if __name__=='__main__':main()
