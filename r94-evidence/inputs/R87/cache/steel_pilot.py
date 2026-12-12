"""Portable exact replay for R79. Raw files are fetched from pinned author repository;
no raw data bundled. Python stdlib, no external dependencies. Original computation was
performed by two JS connector passes (forward and reverse DP). This Python version is
an equivalent portable implementation; the published aggregate lock is checked.
"""
import argparse, csv, hashlib, json, re, urllib.request, urllib.parse, itertools
from pathlib import Path
REPO='amaelkady/Steel-Columns-Test-Data';REV='1562c914b29b019bb0472eab7c1e6fb719a57a63'
LOCK=[('A1','5d4e84204936350705ee1cbe16ec00248d546f84',418899,13980),('A2','afe8075e403afe6b621e0e095ac50ee86311d619',390023,13079),('A3','94126d7cda6f06a498c8a4530f3d7c7893192acc',1266811,40986),('A4','f57ad2c0c7622b7a368b29e4a0b1ba412c3bf893',2059621,69348),('B1','088aedb146d584cce9c423a0d3ff04c952f13da5',378509,12478),('B2','730805d38ab3ad2e629cab196feba5b90c4a57f8',379165,12758),('B3','8feb2f0ff86aa9ab6917799c37f3810c3ce05262',1860789,60114),('B4','85af424db3377adec6e995ca13657dad81a2a36e',1754862,58577),('C1','511c6f112ff3a087722af57a65286007fe992a43',388398,12856),('C2','7265db8a5129a0648209a05ddff9810f23c93340',400486,13444),('C3','8169fea9392b1ea3c6c58e3d15fc2207527f4771',2063449,66565),('C4','b9ff0a469a792483dd342b530afd8addfde056dd',1944130,62605)]
def gitsha(b):return hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()
def dec(s,d):
 assert re.fullmatch(r'[+-]?\d+(?:\.\d+)?',s),s
 a,_,b=s.lstrip('+-').partition('.');assert len(b)<=d
 return (-1 if s.startswith('-') else 1)*int(a+b.ljust(d,'0'))
def rnd(a,d):
 q,r=divmod(abs(a),d);return (-1 if a<0 else 1)*(q+int(2*r>d or 2*r==d and q%2))
def cross(p,q):return p[0]*q[1]-p[1]*q[0]
def work(p,q):return (q[0]-p[0])*(p[1]+q[1])
def judge(l,u,r):
 assert l<=u
 if r==0:return 'P' if l==u==0 else 'F' if u<0 or l>0 else 'U'
 if r<0:l,u,r=-u,-l,-r
 return 'P' if 21*l>=20*r and 19*u<=20*r else 'F' if 21*u<20*r or 19*l>20*r else 'U'
def sign(l,u):return '+' if l>0 else '-' if u<0 else '0' if l==u==0 else '?'
def extrem(vertices):
 """Exact extrema by reverse DP; continuous rectangle product has connected image."""
 q=vertices[-1];L=[0]*len(q);U=L.copy()
 for p in reversed(vertices[:-1]):
  ll=[];uu=[]
  for v in p:
   ds=[cross(v,w) for w in q];ll.append(min(a+b for a,b in zip(ds,L)));uu.append(max(a+b for a,b in zip(ds,U)))
  q,L,U=p,ll,uu
 return min(L),max(U)
def run_size(s):
 a=sorted(s);return 4+16*len(a)+8*sum(i==0 or a[i]!=a[i-1]+1 for i in range(len(a)))
def compute(name,X):
 n=len(X);E=[max(1,(max(x[j] for x in X)-min(x[j] for x in X)+199)//200) for j in range(2)];Y=[None]*n;K=[0]
 def fill(a,b):
  d=b-a;ys=[tuple(rnd(X[a][j]*(b-i)+X[b][j]*(i-a),d) for j in range(2)) for i in range(a,b+1)]
  if any(abs(v-X[i][j])>E[j] for i,p in enumerate(ys,a) for j,v in enumerate(p)):
   m=(a+b)//2;fill(a,m);fill(m,b)
  else:Y[a:b+1]=ys;K.append(b)
 for a in range(0,n-1,128):fill(a,min(a+128,n-1))
 known=set(K);assert all(abs(v-Y[i][j])<=E[j] for i,p in enumerate(X) for j,v in enumerate(p));P=[0];V=[0];R=[0]
 for i in range(n-1):P.append(P[-1]+cross(X[i],X[i+1]));V.append(V[-1]+work(X[i],X[i+1]));R.append(R[-1]+work(Y[i],Y[i+1]))
 def box(i,end=False):
  if end or i in known:return [X[i]]
  x,y=Y[i];return [(x+a*E[0],y+b*E[1]) for a in (-1,1) for b in (-1,1)]
 def bounds(a,b):return (0,0) if a==b else extrem([box(i,i in (a,b)) for i in range(a,b+1)])
 blocks=list(zip(K,K[1:]));B=[bounds(a,b) for a,b in blocks];assert all(l<=P[b]-P[a]<=u for (a,b),(l,u) in zip(blocks,B));assert all(-(1<<63)<=v<(1<<63) for v in itertools.chain.from_iterable(X)) and all(0<=v<(1<<63) for v in E) and all(-(1<<63)<=P[b]-P[a]<(1<<63) for a,b in blocks)
 queries=[('fixed',(4*j+1)*(n-1)//40,(4*j+3)*(n-1)//40) for j in range(10)]
 if name.endswith(('3','4')):
  neg=pos=False;last=None
  for i,(v,_) in enumerate(X):
   if v>=200000:pos=True
   if v<=-200000:neg=True
   if neg and v>=0:
    if last is not None and pos and i>last:queries.append(('return',last,i))
    last=i;pos=v>=200000;neg=False
 recs=[]
 for kind,a,b in queries:
  assert a<b;L=U=C=D=0;cut=set();missing=set(range(a,b+1))-known;ep={a,b}-known
  for (l,h),(blo,bhi) in zip(blocks,B):
   u,v=max(a,l),min(b,h)
   if u>=v:continue
   total=P[h]-P[l]
   if (u,v)==(l,h):L+=blo;U+=bhi;C+=total;D+=total
   else:
    il,iu=bounds(u,v);ol,ou=bounds(l,u);pl,pu=bounds(v,h);cl=max(il,total-ou-pu);cu=min(iu,total-ol-pl);assert cl<=cu;L+=il;U+=iu;C+=cl;D+=cu;cut.update(set(range(u,v+1))-known)
  e=X[b][0]*X[b][1]-X[a][0]*X[a][1];z=V[b]-V[a];r=R[b]-R[a];bl,bh,cl,ch=e-U,e-L,e-D,e-C;assert z==e-(P[b]-P[a]) and bl<=cl<=z<=ch<=bh
  t,v0,v1=judge(z,z,r),judge(bl,bh,r),judge(cl,ch,r);assert t!='U' and v0 in (t,'U') and v1 in (t,'U') and (v0=='U' or v0==v1)
  extra=ep|(cut if v1=='U' else set());assert extra<=missing
  # After completion only exact full block totals and inside cut rows are used.
  if v1=='U':
   ss=0
   for l,h in blocks:
    u,v=max(a,l),min(b,h)
    if u>=v:continue
    if (u,v)==(l,h):ss+=P[h]-P[l]
    else:
     assert set(range(u,v+1))<=known|extra
     ss+=sum(cross(X[i],X[i+1]) for i in range(u,v))
   assert e-ss==z
  close=(X[b][0]-X[a][0])*(X[b][1]+X[a][1]);J=P[b]-P[a]-cross(X[a],X[b]);assert close-J==z
  recs.append(dict(kind=kind,a=a,b=b,reference=z,held=r,bare_lower=bl,bare_upper=bh,conditioned_lower=cl,conditioned_upper=ch,truth=t,bare=v0,conditioned=v1,sign_bare=sign(bl,bh),sign_conditioned=sign(cl,ch),missing=missing,ep=ep,extra=extra,closure=close,J=J))
 init=20+20*len(K)+8*(len(K)-1)
 def cost(q):
  allrows=set().union(*(set(range(r['a'],r['b']+1)) for r in q));miss=set().union(*(r['missing'] for r in q));ex=set().union(*(r['extra'] for r in q));common=62+8*len(q)
  return [common+run_size(allrows),common+init+run_size(ex),common+run_size(miss),common+run_size(ex)]
 sums=[];detail=[]
 for kind in ('fixed','return'):
  q=[r for r in recs if r['kind']==kind]
  if not q:continue
  sm=lambda fn:sum(fn(r) for r in q);c=[cost([r]) for r in q];d=cost(q)
  sums.append(dict(name=name,n=n,knots=len(K),cap_rotation_scaled=E[0],cap_moment_scaled=E[1],initial_bytes=init,kind=kind,queries=len(q),truth_fail=sm(lambda r:r['truth']=='F'),bare_resolved=sm(lambda r:r['bare']!='U'),conditioned_resolved=sm(lambda r:r['conditioned']!='U'),conditioned_fail=sm(lambda r:r['conditioned']=='F'),sign_bare=sm(lambda r:r['sign_bare']!='?'),sign_conditioned=sm(lambda r:r['sign_conditioned']!='?'),direct_missing_rows=sm(lambda r:len(r['missing'])),extra_rows=sm(lambda r:len(r['extra'])),endpoint_rows=sm(lambda r:len(r['ep'])),single_direct_bytes=sum(x[0] for x in c),single_cold_bytes=sum(x[1] for x in c),single_cold_wins=sum(x[1]<x[0] for x in c),batch_direct_bytes=d[0],batch_cold_bytes=d[1],batch_warm_direct_bytes=d[2],batch_warm_extra_bytes=d[3],width_before_sum=sm(lambda r:r['bare_upper']-r['bare_lower']),width_after_sum=sm(lambda r:r['conditioned_upper']-r['conditioned_lower']),closure_dominates=sm(lambda r:abs(r['closure'])>abs(r['reference']))))
  for r in q:detail.append(dict(name=name,**{k:v for k,v in r.items() if k not in ('missing','ep','extra')},direct_missing_rows=len(r['missing']),endpoint_rows=len(r['ep']),extra_rows=len(r['extra'])))
 return sums,detail

def csvout(p,rows):
 with p.open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def main():
 a=argparse.ArgumentParser();a.add_argument('--source-dir',type=Path,default=Path('steel_private_sources'));a.add_argument('--out',type=Path,default=Path('steel_replay'));a.add_argument('--expected',type=Path);a.add_argument('--test',action='store_true');v=a.parse_args()
 if v.test:
  import random
  rng=random.Random(79)
  for _ in range(100):
   vs=[[(rng.randint(-3,3),rng.randint(-3,3)) for _ in range(4)] for j in range(4)];zz=[sum(cross(p,q) for p,q in zip(x,x[1:])) for x in itertools.product(*vs)];assert extrem(vs)==(min(zz),max(zz))
  for r in range(-5,6):
   for l in range(-9,10):
    for u in range(l,10):
     d=judge(l,u,r)
     for x in range(l,u+1):
      truth=20*abs(x-r)<=abs(x) and (x==r==0 or x*r>0)
      assert d=='U' or (d=='P')==truth
  ss,dd=compute('T1',[(i*17,(i*i)%117) for i in range(256)]);assert len(dd)==10
  print('100 brute-force DP comparisons, interval-decision exhaustive integer checks, synthetic pipeline PASS');return
 assert not v.out.exists();v.out.mkdir(parents=True);v.source_dir.mkdir(parents=True,exist_ok=True);sums=[];details=[];sources=[]
 for name,sha,size,n in LOCK:
  p=v.source_dir/(name+'.txt');url=f'https://raw.githubusercontent.com/{REPO}/{REV}/'+urllib.parse.quote('Cravero et al (2020)/'+name+'.txt',safe='/')
  if not p.exists():
   with urllib.request.urlopen(url,timeout=90) as f:b=f.read(size+1)
   assert len(b)==size and gitsha(b)==sha;p.write_bytes(b)
  b=p.read_bytes();assert len(b)==size and gitsha(b)==sha;lines=b.decode('ascii').splitlines();assert lines.pop(0)=='Rotation\tBase moment [kN.m]\tAxial Disp. [mm]' and len(lines)==n;X=[]
  for l in lines:
   x,y,z=l.split('\t');assert re.fullmatch(r'[+-]?\d+(?:\.\d+)?',z);X.append((dec(x,8),dec(y,4)))
  ss,dd=compute(name,X);sums+=ss;details+=dd;sources.append(dict(name=name,bytes=size,git_blob=sha,sha256=hashlib.sha256(b).hexdigest(),rows=n,url=url));print(name,len(dd),'PASS',flush=True)
  csvout(v.out/'specimen_summary.csv',sums);csvout(v.out/'exact_query_ledger.csv',details);(v.out/'source_lock.json').write_text(json.dumps(sources,indent=2))
 if v.expected:
  expected=list(csv.DictReader(v.expected.open()));assert [{k:str(z) for k,z in r.items()} for r in sums]==expected,'summary mismatch';print('Locked connector aggregate match PASS')
if __name__=='__main__':main()
