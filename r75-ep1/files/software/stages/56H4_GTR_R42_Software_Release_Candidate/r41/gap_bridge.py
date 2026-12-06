from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
from fractions import Fraction
import numpy as np,csv,json,hashlib,time,sys
import pair_gtr as g
from extract import extract
from independent_verify import unpack_exact,points,signed_area,parse_archive
ROOT=Path(__file__).resolve().parents[1]; CORE=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else ROOT.parent/'core'; OUT=ROOT/'results'
OVERLAP='3257c0cf02d26393f262aa6bd814f4618dedbdb8eea38848044862b846f1f7c4'
sha=lambda b:hashlib.sha256(b).hexdigest()
def exact_gap(t,x,y,k,W,prep):
    T,dx,X,P=prep;dy,Y=g.position_int(y);e=max(dx,dy);sx=1<<(e-dx);sy=1<<(e-dy)
    a=[(p-q)*sx for p,q in X];b=[(p-q)*sy for p,q in Y];R=max(a)-min(a);maxn=0;maxd=1
    for l,r in zip(k,k[1:]):
        dt=T[r]-T[l];dg=a[r]-a[l]
        for i in range(l+1,r):
            z=abs((a[i]-a[l])*dt-dg*(T[i]-T[l]))
            if z*maxd>maxn*dt:maxn,maxd=z,dt
    z=max(abs(p-q) for p,q in zip(a,b));A=[max(map(abs,a[l:r+1])) for l,r in W];B=[max(map(abs,b[l:r+1])) for l,r in W];iw=max(range(len(A)),key=lambda i:A[i]);jw=max(range(len(B)),key=lambda i:B[i]);order=sorted(B,reverse=True);passed=100*z<=R and 100*maxn<=R*maxd;admit=passed and 100*(order[0]-order[1])>2*R
    if admit:assert iw==jw and A.count(max(A))==1
    return dict(scope='motor_minus_table',budget='1/100 of exact source range',scale_pow2=e,source_range_int=str(R),ideal_max_num=str(maxn),ideal_max_den=str(maxd),export_max_int=str(z),gap_pass=bool(passed),reference_window_maxima_int=list(map(str,A)),restored_window_maxima_int=list(map(str,B)),source_winner=iw,restored_winner=jw,correct=iw==jw,nominal_gap_margin_admitted=bool(admit),source_tie=A.count(max(A))>1)
def ratio(w,key):
    r=int(w['source_range_int']);return (int(w[key])/(r*(int(w['ideal_max_den']) if key=='ideal_max_num' else 1))) if r else (0. if int(w[key])==0 else None)
def independent(blob,t,x,meta,W,Etext,with_gap):
    h,tt,k,xk=parse_archive(blob);assert h['source']==meta and h['windows']==[list(w) for w in W] and h['policy']=={'peak_m':Etext,'eta':'0.05','absolute_twice_area':'0'}
    assert np.array_equal(tt.view('u8'),t.view('u8')) and np.array_equal(xk.view('u8'),x[k].view('u8')) and k[0]==0 and k[-1]==len(t)-1 and all(a<b for a,b in zip(k,k[1:]));assert h['mode']==('FULL' if len(k)==len(t) else 'CANDIDATE')
    _,T=unpack_exact(t);dx,X=points(x);S=1<<dx; y=np.empty_like(x);y[k]=x[k];pn=gn=0;pd=gd=1; D=[]
    for a,b in zip(k,k[1:]):
        dt=T[b]-T[a];ax,ay=X[a];bx,by=X[b];D.append(abs(signed_area(X[a:b+1])))
        for i in range(a+1,b):
            u=T[b]-T[i];v=T[i]-T[a];q0=ax*u+bx*v;q1=ay*u+by*v;err=max(abs(q0-X[i][0]*dt),abs(q1-X[i][1]*dt));ge=abs((q0-q1)-(X[i][0]-X[i][1])*dt)
            if err*pd>pn*dt:pn,pd=err,dt
            if ge*gd>gn*dt:gn,gd=ge,dt
            y[i]=[q0/(dt*S),q1/(dt*S)]
    dy,Y=points(y);e=max(dx,dy);sx=1<<(e-dx);sy=1<<(e-dy);den=1<<e;E=Fraction(Etext);pe=max(max(abs(a*sx-c*sy),abs(b*sx-d*sy)) for (a,b),(c,d) in zip(X,Y));c=h['certificate'];assert c['scale_pow2']==e and Fraction(pn,pd*S)==Fraction(int(c['ideal_peak_num']),int(c['ideal_peak_den'])) and Fraction(pe,den)==Fraction(int(c['export_peak_num']),int(c['export_peak_den'])) and Fraction(pn,pd*S)<=E and Fraction(pe,den)<=E
    km={v:i for i,v in enumerate(k)}
    for j,((a,b),w) in enumerate(zip([(0,len(t)-1)]+W,c['windows'])):
        J=signed_area(X[a:b+1])*sx*sx;R=signed_area(Y[a:b+1])*sy*sy;assert a in km and b in km
        I=signed_area([X[i] for i in k[km[a]:km[b]+1]])*sx*sx;dd=sum(D[km[a]:km[b]])*sx*sx
        assert (J,R,I,dd)==tuple(int(w[v]) for v in ('reference_twice_int','export_twice_int','retained_twice_int','defect_twice_int')) and (j or J!=0) and 20*abs(J-R)<=abs(J) and 20*abs(J-I)<=abs(J) and (not J or (J*R>0 and J*I>0)) and w['direct']
    gg=[(a-b)*sx for a,b in X];hh=[(a-b)*sy for a,b in Y];r=max(gg)-min(gg);z=max(abs(a-b) for a,b in zip(gg,hh));A=[max(map(abs,gg[a:b+1])) for a,b in W];B=[max(map(abs,hh[a:b+1])) for a,b in W];p=100*z<=r and 100*gn*sx<=r*gd
    if with_gap:
        w=c['gap_query'];assert w['scale_pow2']==e and int(w['source_range_int'])==r and int(w['export_max_int'])==z and Fraction(int(w['ideal_max_num']),int(w['ideal_max_den']))==Fraction(gn*sx,gd) and A==list(map(int,w['reference_window_maxima_int'])) and B==list(map(int,w['restored_window_maxima_int'])) and p==w['gap_pass'] and p
        iw=max(range(len(A)),key=lambda i:A[i]);jw=max(range(len(B)),key=lambda i:B[i]);bb=sorted(B,reverse=True);admit=p and 100*(bb[0]-bb[1])>2*r;assert (iw,jw,iw==jw,admit,A.count(max(A))>1)==tuple(w[v] for v in ('source_winner','restored_winner','correct','nominal_gap_margin_admitted','source_tie'))
        if admit:assert iw==jw and A.count(max(A))==1
    return p

def one(m):
    i=m['record_id'];raw=(CORE/'inputs'/m['name']).read_bytes();assert sha(raw)==m['sha256'];t,x,m2=extract(raw);assert m2['position_sha256']==m['position_sha256'] and m2['time_sha256']==m['time_sha256'];n=len(t);prep=g.prepare(t,x);T,dx,X,P=prep;W=g.deciles(n);src={k:m[k] for k in ('source','sha256','publisher_md5','axis_index','position_sha256','time_sha256')};group='PILOT_OVERLAP' if m['sha256']==OVERLAP else 'NEW_TO_GAP_QUERY';rows=[];R=max(a-b for a,b in X)-min(a-b for a,b in X);G=Fraction(R,100*(1<<dx));raw_gap=np.array([float(Fraction(a-b,1<<dx)) for a,b in X]);best=int(next(r['best_tested'] for r in csv.DictReader((CORE/'results/lossless_control.csv').open()) if int(r['record_id'])==i))
    for Et in g.POLICIES:
        E=Fraction(Et);start=time.perf_counter();old=(CORE/'results/archives'/f'{i:02d}_{Et}_direct_query.gtr.gz').read_bytes();c,y,d,k=g.verify(old,t,x,src,W,Et,prep);assert c['global_direct'] and c['local_direct'];old_gap=exact_gap(t,x,y,k,W,prep);assert independent(old,t,x,src,W,Et,False)==old_gap['gap_pass'];oldknots=len(k)
        full=list(range(n));cf,yf,df=g.audit(t,x,full,W,E,prep);wf=exact_gap(t,x,yf,full,W,prep);cf['gap_query']=wf;bf,_,_=g.archive(t,full,x,src,W,Et,cf);assert wf['gap_pass']
        if G:
            features=np.column_stack(((x-x[0])/float(E),(raw_gap-raw_gap[0])/float(G)));k=g.propose(t,features,X,P,W,Fraction(1),'direct')
        else:k=full
        c,y,d=g.audit(t,x,k,W,E,prep);w=exact_gap(t,x,y,k,W,prep);c['gap_query']=w;b,_,_=g.archive(t,k,x,src,W,Et,c);candidate_bytes=len(b);candidate_knots=len(k);reason='';candidate_pass=c['global_direct'] and c['local_direct'] and w['gap_pass'];
        if not candidate_pass or len(k)==n or len(b)>=len(bf):
            reason='PREDICATE_FAIL' if not candidate_pass else 'FULL_KNOTS' if len(k)==n else 'NO_BYTE_SAVING';b,k,w=bf,full,wf
        assert independent(b,t,x,src,W,Et,True);h,tt,kk,xx=g.decode(b);cc,yy,dd=g.audit(t,x,kk,W,E,prep);ww=exact_gap(t,x,yy,kk,W,prep);cc['gap_query']=ww;assert h['certificate']==cc and ww==w and kk==k and np.array_equal(tt.view('u8'),t.view('u8')) and np.array_equal(xx.view('u8'),x[k].view('u8'))
        (OUT/'archives'/f'{i:02d}_{Et}_gap_direct.gtr.gz').write_bytes(b)
        (OUT/'archives'/f'{i:02d}_{Et}_gap_full.gtr.gz').write_bytes(bf);assert independent(bf,t,x,src,W,Et,True)
        row=dict(record_id=i,name=m['name'],group=group,rows=n,peak_m=Et,gap_budget_m=float(G),old_direct_knots=oldknots,old_direct_bytes=len(old),old_gap_pass=old_gap['gap_pass'],old_gap_export_fraction=ratio(old_gap,'export_max_int'),old_gap_ideal_fraction=ratio(old_gap,'ideal_max_num'),old_winner_correct=old_gap['correct'],old_gap_margin_admitted=old_gap['nominal_gap_margin_admitted'],gap_knots=len(k),gap_bytes=len(b),gap_full_bytes=len(bf),bare_best_bytes=best,gap_export_fraction=ratio(w,'export_max_int'),gap_ideal_fraction=ratio(w,'ideal_max_num'),gap_pass=w['gap_pass'],gap_winner_correct=w['correct'],gap_margin_admitted=w['nominal_gap_margin_admitted'],fallback=bool(reason),fallback_reason=reason,candidate_pass=candidate_pass,candidate_knots=candidate_knots,candidate_bytes=candidate_bytes,archive_sha256=sha(b),full_sha256=sha(bf),elapsed_s=time.perf_counter()-start)
        rows.append(row);print(i,Et,group,'old',old_gap['gap_pass'],'new',w['gap_pass'],'bytes',len(b),'fallback',reason,flush=True)
    (OUT/'checkpoints'/f'{i:02d}.json').write_text(json.dumps(rows,indent=2));return i
if __name__=='__main__':
    ms=json.loads((CORE/'results/source_admission.json').read_text());todo=[m for m in ms if not (OUT/'checkpoints'/f"{m['record_id']:02d}.json").exists()]
    with ProcessPoolExecutor(max_workers=4) as pool:
        for f in as_completed([pool.submit(one,m) for m in todo]):print('DONE',f.result(),flush=True)
    rows=[r for m in ms for r in json.loads((OUT/'checkpoints'/f"{m['record_id']:02d}.json").read_text())];assert len(rows)==22
    with (OUT/'gap_bridge.csv').open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
