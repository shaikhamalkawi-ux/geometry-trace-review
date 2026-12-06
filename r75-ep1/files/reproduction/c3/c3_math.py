from fractions import Fraction as F
import random
Q=1<<60; K=1024
def cross(a,b):return a[0]*b[1]-a[1]*b[0]
def sub(a,b):return (a[0]-b[0],a[1]-b[1])
def area(p):return sum(cross(a,b) for a,b in zip(p,p[1:]+p[:1]))
def poly_raw(p,l,u):
 h=[sub(a,b) for a,b in zip(u,l)];k=len(p);lin=[0,0];quad=[0,0,0]
 for i in range(k):
  j=(i+1)%k;g=sub(p[j],p[(i-1)%k]);a,b=l[i];c,d=l[j];e,f=h[i];g0,g1=h[j]
  lin[0]+=a*abs(g[1])+b*abs(g[0]);lin[1]+=e*abs(g[1])+f*abs(g[0]);quad[0]+=a*d+b*c;quad[1]+=e*d+f*c+a*g1+b*g0;quad[2]+=e*g1+f*g0
 return lin,quad
def poly_coeff(p,l,u,S):
 lin,quad=poly_raw(p,l,u);return [lin[0]*S*Q+quad[0]*S*S,lin[1]*S*Q+quad[1]*S*S,quad[2]*S*S]
def poly_at(co,j):return co[0]*K*K+co[1]*j*K+co[2]*j*j

def caps_contract(X,D,W,A,R,E,Y,dy):
 S=1<<D;c0=int(min(E,F(R,200*S))*Q);assert 0<=c0<2**53;c2=[c0]*len(X);c2w=[]
 for (l,r),a in zip(W,A):
  p=X[l:r+1];k=len(p);L=sum(abs(p[(i+1)%k][0]-p[(i-1)%k][0])+abs(p[(i+1)%k][1]-p[(i-1)%k][1]) for i in range(k));lo,hi=0,c0
  def ok(j):return 20*(j*L*Q*S+2*k*j*j*S*S)<=abs(a)*Q*Q
  while lo<hi:
   j=(lo+hi+1)//2
   if ok(j):lo=j
   else:hi=j-1
  assert ok(lo) and (lo==c0 or not ok(lo+1));c2w.append(lo)
  for i in range(l,r+1):c2[i]=min(c2[i],lo)
 d=max(D,dy);sx=1<<(d-D);sy=1<<(d-dy);den=1<<d;err=[(abs(a*sx-c*sy),abs(b*sx-e*sy)) for (a,b),(c,e) in zip(X,Y)]
 U=[tuple(min(c0,(e*Q+den-1)//den) for e in ee) for ee in err];L=[tuple(min(c,e) for e in uu) for c,uu in zip(c2,U)];C=U.copy();details=[]
 for (l,r),a in zip(W,A):
  co=poly_coeff(X[l:r+1],L[l:r+1],U[l:r+1],S);T=abs(a)*Q*Q*K*K;assert 20*poly_at(co,0)<=T;lo,hi=0,K
  while lo<hi:
   j=(lo+hi+1)//2
   if 20*poly_at(co,j)<=T:lo=j
   else:hi=j-1
  assert 20*poly_at(co,lo)<=T and (lo==K or 20*poly_at(co,lo+1)>T)
  for i in range(l,r+1):C[i]=tuple(min(z,b+lo*(e-b)//K) for z,b,e in zip(C[i],L[i],U[i]))
  details.append(dict(first=l,last=r,lambda_num=lo,lambda_den=K,coefficients=list(map(str,co)),max_budget=str(T)))
 for (l,r),a,row in zip(W,A,details):
  pp=X[l:r+1];cc=C[l:r+1];ln=qu=0;k=len(pp)
  for i in range(k):
   j=(i+1)%k;dx,dy=sub(pp[j],pp[(i-1)%k]);u,v=cc[i];w,z=cc[j];ln+=u*abs(dy)+v*abs(dx);qu+=u*z+v*w
  b=ln*S*Q+qu*S*S;assert 20*b<=abs(a)*Q*Q;row['final_bound_numerator']=str(b);row['denominator']=str(S*S*Q*Q)
 assert all(0<=v<=c0 for c in C for v in c)
 assert all(v>=min(c,(e*Q+den-1)//den) for ee,cc,c in zip(err,C,c2) for e,v in zip(ee,cc))
 return c0,C,dict(grid_pow2=60,interpolation_grid=K,c2_window_caps_int=c2w,base_retention_inclusion='PASS',windows=details)

def sparse_restore(X,Y,W,A):
 Z=Y.copy();ends=sorted(set(v for w in W[1:] for v in w));patch=set(ends);end_changed=sum(Z[i]!=X[i] for i in ends)
 for i in ends:Z[i]=X[i]
 total=sum(abs(a) for a in A[1:]);logs=[]
 for j,((l,r),a) in enumerate(zip(W[1:],A[1:])):
  tau=min(F(abs(a),20),F(abs(A[0])*abs(a),20*total)) if total else F(0);T=tau.numerator//tau.denominator;delta=area(Z[l:r+1])-a;initial=delta;sel=0;fallback=False
  for parity in [0,1]:
   if abs(delta)<=T:break
   direction=-1 if delta>T else 1;ops=[]
   for i in range(l+1,r):
    if i%2!=parity or Z[i]==X[i]:continue
    v=cross(sub(X[i],Z[i]),sub(Z[i+1],Z[i-1]))
    if v*direction>0:ops.append((abs(v),i,v))
   ops.sort(key=lambda z:(-z[0],z[1]))
   for _,i,v in ops:
    if abs(delta)<=T:break
    q=delta+v
    if q*direction>T:continue
    Z[i]=X[i];patch.add(i);sel+=1;delta=q
   assert delta==area(Z[l:r+1])-a
  if abs(delta)>T:
   fallback=True
   for i in range(l+1,r):Z[i]=X[i];patch.add(i)
   delta=0
  assert delta==area(Z[l:r+1])-a and abs(delta)<=T
  logs.append(dict(window=j+1,first=l,last=r,tau=str(tau),initial_residual=str(initial),final_residual=str(delta),greedy_rows=sel,whole_window_fallback=fallback))
 full=area(Z)-A[0];assert full==sum(int(a['final_residual']) for a in logs) and 20*abs(full)<=abs(A[0]);return Z,patch,dict(endpoints=len(ends),changed_endpoints=end_changed,window_logs=logs,full_residual=str(full),whole_window_fallbacks=sum(a['whole_window_fallback'] for a in logs))

def math_test():
 rng=random.Random(7403);tests=0
 for n in [3,11,21,37,101]:
  for _ in range(200):
   p=[(rng.randint(-60,60),rng.randint(-60,60)) for i in range(n)];c=[(rng.randint(0,9),rng.randint(0,9)) for _ in p];ee=[(rng.randint(-a,a),rng.randint(-b,b)) for a,b in c];q=[(a+e,b+f) for (a,b),(e,f) in zip(p,ee)];d=area(q)-area(p);ln,qu=poly_raw(p,c,c);assert abs(d)<=ln[0]+qu[0]
   hi=[(a+rng.randrange(5),b+rng.randrange(5)) for a,b in c];co=poly_coeff(p,c,hi,1);j=rng.randrange(K+1);ll=[tuple(a*K+j*(b-a) for a,b in zip(u,v)) for u,v in zip(c,hi)];l2,q2=poly_raw(p,ll,ll);assert poly_at(co,j)==l2[0]*Q*K+q2[0]
   W=[(0,n-1)]+[(i*(n-1)//min(10,n-1),(i+1)*(n-1)//min(10,n-1)) for i in range(min(10,n-1))];A=[area(p[l:r+1]) for l,r in W];z,patch,log=sparse_restore(p,q,W,A);assert all(z[i]==p[i] if i in patch else z[i]==q[i] for i in range(n));assert all(20*abs(area(z[l:r+1])-a)<=abs(a) for (l,r),a in zip(W,A));tests+=1
 return dict(seed=7403,exact_cases=tests,component_bound='PASS',polynomial_identity='PASS',sparse_additive_and_full_decomposition='PASS',scope='synthetic exact integer behavioral checks, not proof of optimality')
if __name__=='__main__':print(math_test())
