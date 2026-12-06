import numpy as np
from fractions import Fraction
from independent_verify import unpack_exact,points,signed_area,parse_archive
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
        assert (J,R,I,dd)==tuple(int(w[v]) for v in ('reference_twice_int','export_twice_int','retained_twice_int','defect_twice_int')); direct=bool((j or J!=0) and 20*abs(J-R)<=abs(J) and 20*abs(J-I)<=abs(J) and (not J or (J*R>0 and J*I>0))); assert direct==w['direct'] and bool(direct and 20*dd<=abs(J))==w['strong']
    gg=[(a-b)*sx for a,b in X];hh=[(a-b)*sy for a,b in Y];r=max(gg)-min(gg);z=max(abs(a-b) for a,b in zip(gg,hh));A=[max(map(abs,gg[a:b+1])) for a,b in W];B=[max(map(abs,hh[a:b+1])) for a,b in W];p=100*z<=r and 100*gn*sx<=r*gd
    if with_gap:
        w=c['gap_query'];assert w['scale_pow2']==e and int(w['source_range_int'])==r and int(w['export_max_int'])==z and Fraction(int(w['ideal_max_num']),int(w['ideal_max_den']))==Fraction(gn*sx,gd) and A==list(map(int,w['reference_window_maxima_int'])) and B==list(map(int,w['restored_window_maxima_int'])) and p==w['gap_pass'] and p
        iw=max(range(len(A)),key=lambda i:A[i]);jw=max(range(len(B)),key=lambda i:B[i]);bb=sorted(B,reverse=True);admit=p and 100*(bb[0]-bb[1])>2*r;assert (iw,jw,iw==jw,admit,A.count(max(A))>1)==tuple(w[v] for v in ('source_winner','restored_winner','correct','nominal_gap_margin_admitted','source_tie'))
        if admit:assert iw==jw and A.count(max(A))==1
    return p
