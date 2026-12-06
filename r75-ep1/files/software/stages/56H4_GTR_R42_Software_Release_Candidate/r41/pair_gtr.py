"""R39: independent exact 2-coordinate, binary64-native-time research replay.
No changes to R38. Floating proposer; exact prefix-defect refinement and verifier.
"""
import numpy as np, heapq, json, struct, gzip, hashlib
from fractions import Fraction
from decimal import Decimal

SHA=lambda b: hashlib.sha256(b).hexdigest()
JDATA=lambda v: json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
ETA=Fraction(1,20)
POLICIES=('0.000005','0.000020')
FORMAT='GTR-R39-pair-v1'

def dyadic(a):
    v=[float(z).as_integer_ratio() for z in np.asarray(a).ravel()]
    d=max(b.bit_length()-1 for _,b in v)
    return d,[n<<(d-(b.bit_length()-1)) for n,b in v]
def position_int(x):
    d,v=dyadic(x);return d,list(zip(v[::2],v[1::2]))
def cross(a,b):return a[0]*b[1]-a[1]*b[0]
def prefix(X):
    P=[0];p=0
    for a,b in zip(X,X[1:]):p+=cross(a,b);P.append(p)
    return P
def interval(X,P,a,b):return P[b]-P[a]-cross(X[a],X[b])
def polygon(X):return sum(cross(a,b) for a,b in zip(X,X[1:]))+cross(X[-1],X[0])
def deciles(n):return [(j*(n-1)//10,(j+1)*(n-1)//10) for j in range(10)]

def prepare(t,x):
    assert t.dtype==x.dtype==np.dtype('float64') and x.shape==(len(t),2) and len(t)>=3 and np.isfinite(t).all() and np.isfinite(x).all() and np.all(t[1:]>t[:-1])
    d,T=dyadic(t);assert all(a<b for a,b in zip(T,T[1:]));dx,X=position_int(x)
    return T,dx,X,prefix(X)

def rdp(t,x,a,b,E):
    stack=[(a,b)];keep={a,b}
    while stack:
        i,j=stack.pop()
        if j<=i+1:continue
        w=(t[i+1:j]-t[i])/(t[j]-t[i]);z=x[i+1:j]-x[i]-w[:,None]*(x[j]-x[i]);e=np.max(np.abs(z),axis=1);h=int(e.argmax())
        if e[h]>E:
            m=i+1+h;keep.add(m);stack.extend(((i,m),(m,j)))
    return sorted(keep)

def propose(t,x,X,P,windows,E,mode):
    n=len(t);W=[(0,n-1)]+list(windows);anchors=sorted({q for w in W for q in w});ep=float(E)*.98
    tt=t-t[0];zz=x-x[0]
    if mode=='peak':
        out=set(anchors)
        for a,b in zip(anchors,anchors[1:]):out.update(rdp(tt,zz,a,b,ep))
        return sorted(out)
    refs=[interval(X,P,a,b) for a,b in W]
    if refs[0]==0:return list(range(n))
    # exact 0.98*eta budget, one source-defined scalar projection
    B=[49*abs(v)//1000 for v in refs];tot=[0]*len(W);active={};heaps=[[[],[]] for _ in W]
    def insert(a,b):
        de=interval(X,P,a,b);ms=[j for j,(u,v) in enumerate(W) if u<=a<b<=v]
        val=abs(de) if mode=='strong' else de
        active[a]=(b,de,ms)
        for j in ms:
            tot[j]+=val
            if b>a+1 and de:
                bucket=0 if mode=='strong' or de>0 else 1
                heapq.heappush(heaps[j][bucket],(-abs(de),a,b))
    def seed(a,b):
        k=rdp(tt,zz,a,b,ep)
        for u,v in zip(k,k[1:]):insert(u,v)
    for a,b in zip(anchors,anchors[1:]):seed(a,b)
    while True:
        j=next((j for j,v in enumerate(tot) if abs(v)>B[j]),None)
        if j is None:break
        q=heaps[j][0 if mode=='strong' or tot[j]>0 else 1]
        while q:
            _,a,b=heapq.heappop(q)
            if a in active and active[a][0]==b:break
        else:raise AssertionError('Violated exact budget with no contributing shortcut')
        _,de,ms=active.pop(a)
        for i in ms:tot[i]-=abs(de) if mode=='strong' else de
        m=(a+b)//2;seed(a,m);seed(m,b)
    return sorted(active)+[n-1]

def audit(t,x,k,windows,E,prepared=None):
    T,dx,X,P=prepared or prepare(t,x);n=len(t);assert len(k)>=2 and k[0]==0 and k[-1]==n-1 and all(a<b for a,b in zip(k,k[1:]))
    y=np.empty_like(x);y[k]=x[k];S=1<<dx;pn=0;pd=1;D=[];sD=[]
    for a,b in zip(k,k[1:]):
        ta=T[a];dt=T[b]-ta;u=X[a];v=X[b];du=v[0]-u[0];dv=v[1]-u[1]
        d=interval(X,P,a,b);sD.append(d);D.append(abs(d))
        if b<=a+1:continue
        den=S*dt
        for i in range(a+1,b):
            w=T[i]-ta;z0=u[0]*dt+du*w;z1=u[1]*dt+dv*w
            err=max(abs(X[i][0]*dt-z0),abs(X[i][1]*dt-z1))
            if err*pd>pn*dt:pn,pd=err,dt
            y[i,0]=float(Fraction(z0,den));y[i,1]=float(Fraction(z1,den))
    dy,Y=position_int(y);PY=prefix(Y);sc=max(dx,dy);u=1<<(sc-dx);v=1<<(sc-dy);scale=1<<sc
    pe=max(max(abs(a[0]*u-b[0]*v),abs(a[1]*u-b[1]*v)) for a,b in zip(X,Y))
    peak=pn*E.denominator<=S*pd*E.numerator and pe*E.denominator<=scale*E.numerator
    K={a:i for i,a in enumerate(k)};dP=[0];sP=[0]
    for d,s in zip(D,sD):dP.append(dP[-1]+d);sP.append(sP[-1]+s)
    records=[];gaps=[]
    for w,(a,b) in enumerate([(0,n-1)]+list(windows)):
        J=interval(X,P,a,b)*u*u;R=interval(Y,PY,a,b)*v*v;anc=a in K and b in K
        I=None;DD=None
        if anc:
            aa,bb=K[a],K[b];I=polygon([X[i] for i in k[aa:bb+1]])*u*u
            DD=(dP[bb]-dP[aa])*u*u
            assert J-I==(sP[bb]-sP[aa])*u*u and abs(J-I)<=DD
        sign=None if J==0 else J*R>0;strict=bool(w or J!=0)
        direct=bool(strict and 20*abs(J-R)<=abs(J) and sign is not False)
        if anc:direct=direct and 20*abs(J-I)<=abs(J) and (not J or J*I>0)
        strong=bool(direct and anc and 20*DD<=abs(J))
        if w:
            orig_gap=max(abs(p[0]-p[1]) for p in X[a:b+1])*u
            restored_gap=max(abs(p[0]-p[1]) for p in Y[a:b+1])*v
            if peak:assert abs(orig_gap-restored_gap)*E.denominator<=2*scale*E.numerator
            gaps.append((orig_gap,restored_gap))
        records.append(dict(first=a,last=b,anchored=anc,reference_twice_int=str(J),retained_twice_int=str(I) if anc else None,export_twice_int=str(R),defect_twice_int=str(DD) if anc else None,sign=sign,direct=bool(direct and peak),strong=bool(strong and peak)))
    ref=[a for a,b in gaps];rec=[b for a,b in gaps];winner=max(range(len(ref)),key=lambda j:ref[j]);rw=max(range(len(rec)),key=lambda j:rec[j]);ranks=sorted(rec,reverse=True)
    margin=ranks[0]-ranks[1];admitted=bool(peak and margin*E.denominator>4*scale*E.numerator)
    if admitted:assert winner==rw and ref.count(max(ref))==1
    cert=dict(scale_pow2=sc,reference_scale_pow2=dx,export_scale_pow2=dy,ideal_peak_num=str(pn),ideal_peak_den=str(S*pd),export_peak_num=str(pe),export_peak_den=str(scale),peak_pass=bool(peak),global_direct=records[0]['direct'],global_strong=records[0]['strong'],local_direct=all(r['direct'] and r['anchored'] for r in records[1:]),local_strong=all(r['strong'] for r in records[1:]),windows=records)
    decision=dict(reference_max_gap_int=list(map(str,ref)),restored_max_gap_int=list(map(str,rec)),scale_pow2=sc,reference_window=winner,restored_window=rw,correct=winner==rw,nominal_admitted=admitted,nominal_margin_int=str(margin),source_tie=ref.count(max(ref))>1,max_gap_error_m=max(abs(a-b) for a,b in gaps)/scale)
    return cert,y,decision

def serialize_arrays(t,k,x,layout):
    t=np.asarray(t,dtype='<f8');k=np.asarray(k,dtype='<u4');x=np.asarray(x,dtype='<f8')
    if layout=='raw':return t.tobytes()+k.tobytes()+x.tobytes()
    def plane(a):
        v=np.ascontiguousarray(a);q=v.view('u8' if v.itemsize==8 else 'u4').copy();q[1:]=q[1:]^q[:-1].copy()
        return q.view('u1').reshape(-1,v.itemsize).T.copy().tobytes()
    return plane(t)+plane(k)+plane(x[:,0])+plane(x[:,1])

def archive(t,k,x,meta,windows,Etext,c):
    a={};n=len(t);m=len(k)
    for layout in ('raw','xorplane'):
        h=JDATA(dict(format=FORMAT,layout=layout,source=meta,scope=['x_meas_motor','x_meas_table'],units=['m','m'],n=n,m=m,policy={'peak_m':Etext,'eta':'0.05','absolute_twice_area':'0'},windows=windows,certificate=c,mode='FULL' if n==m else 'CANDIDATE'))
        a[layout]=gzip.compress(struct.pack('<I',len(h))+h+serialize_arrays(t,k,x[k],layout),compresslevel=9,mtime=0)
    layout=min(a,key=lambda v:(len(a[v]),v));return a[layout],layout,{i:len(v) for i,v in a.items()}

def decode(b):
    raw=gzip.decompress(b);ln=struct.unpack('<I',raw[:4])[0];h=json.loads(raw[4:4+ln]);assert h['format']==FORMAT;body=raw[4+ln:];n,m=h['n'],h['m'];assert 2<=m<=n and len(body)==8*n+20*m
    t0=8*n;k0=t0+4*m
    if h['layout']=='raw':
        t=np.frombuffer(body[:t0],'<f8').copy();k=np.frombuffer(body[t0:k0],'<u4').copy();x=np.frombuffer(body[k0:],'<f8').reshape(m,2).copy()
    else:
        assert h['layout']=='xorplane'
        def undo(bb,n,w,dtype):
            q=np.frombuffer(bb,'u1').reshape(w,n).T.copy().view('u8' if w==8 else 'u4').ravel();q=np.bitwise_xor.accumulate(q);return q.view(dtype)
        t=undo(body[:t0],n,8,'<f8');k=undo(body[t0:k0],m,4,'<u4');x=np.column_stack((undo(body[k0:k0+8*m],m,8,'<f8'),undo(body[k0+8*m:],m,8,'<f8')))
    return h,t,k.tolist(),x

def verify(b,t,x,meta,W,Etext,prep):
    h,tt,k,xk=decode(b);assert h['source']==meta and h['policy']=={'peak_m':Etext,'eta':'0.05','absolute_twice_area':'0'} and h['windows']==[list(w) for w in W] and h['scope']==['x_meas_motor','x_meas_table'] and h['units']==['m','m'];assert np.array_equal(tt.view('u8'),t.view('u8')) and np.array_equal(xk.view('u8'),x[k].view('u8'))
    assert h['mode']==('FULL' if len(k)==len(t) else 'CANDIDATE')
    c,y,d=audit(t,x,k,W,Fraction(Decimal(Etext)),prep);assert c==h['certificate'];return c,y,d,k
