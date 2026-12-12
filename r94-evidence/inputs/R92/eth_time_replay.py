"""R81-DEV3 exact UCSD replay; requires original steel_pilot.py alongside."""
import argparse,csv,hashlib,zipfile,json,io,itertools,collections
from decimal import Decimal
from pathlib import Path
import steel_pilot as sp

def sha(b):return hashlib.sha256(b).hexdigest()
def csvout(p,rows):
 with p.open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def scaled(s):
 d=[Decimal(x) for x in s];assert all(x.is_finite() for x in d);prec=max(0,max(-x.as_tuple().exponent for x in d));out=[]
 for x in d:
  t=x.as_tuple();out.append((-1 if t.sign else 1)*int(''.join(map(str,t.digits)))*10**(t.exponent+prec))
 return out,prec

def fits(v,b):return -(1<<(b-1))<=v<(1<<(b-1))
def cost(S):return 32*len(S)+8*sum(i-1 not in S for i in S)
def truth(z,r):return 'P' if 20*abs(z-r)<=abs(z) and (z==r==0 or z*r>0) else 'F'
def forward(vs):
 prev=vs[0];L=[0]*len(prev);U=L.copy()
 for nex in vs[1:]:
  cols=[[sp.cross(v,w) for v in prev] for w in nex];L,U=[min(x+y for x,y in zip(L,c)) for c in cols],[max(x+y for x,y in zip(U,c)) for c in cols];prev=nex
 return min(L),max(U)
def compute(X,ramps,times=None):
 n=len(X);
 if times is None:times=list(range(n))
 assert len(times)==n and all(b>a for a,b in zip(times,times[1:]));
 E=[max(1,(max(p[j] for p in X)-min(p[j] for p in X)+199)//200) for j in (0,1)];K=[0];Y=[None]*n
 def fill(a,b):
  d=times[b]-times[a];ys=[tuple(sp.rnd(X[a][j]*(times[b]-times[i])+X[b][j]*(times[i]-times[a]),d) for j in (0,1)) for i in range(a,b+1)]
  if any(abs(v-X[i][j])>E[j] for i,p in enumerate(ys,a) for j,v in enumerate(p)):
   m=(a+b)//2;fill(a,m);fill(m,b)
  else:Y[a:b+1]=ys;K.append(b)
 for a in range(0,n-1,128):fill(a,min(a+128,n-1))
 assert all(abs(v-Y[i][j])<=E[j] for i,p in enumerate(X) for j,v in enumerate(p));assert all(fits(v,128) for v in itertools.chain.from_iterable(X)) and all(fits(v,128) for v in E)
 # Independent rational reconstruction of every final stored-grid value.
 from fractions import Fraction
 for a,b in zip(K,K[1:]):
  for i in range(a,b+1):
   for j in (0,1):
    ref=round(Fraction(X[a][j]) + Fraction(X[b][j]-X[a][j],times[b]-times[a])*(times[i]-times[a]));assert Y[i][j]==ref
 known=set(K);blocks=list(zip(K,K[1:]));P=[0];W=[0];H=[0]
 for i in range(n-1):P.append(P[-1]+sp.cross(X[i],X[i+1]));W.append(W[-1]+sp.work(X[i],X[i+1]));H.append(H[-1]+sp.work(Y[i],Y[i+1]))
 assert all(fits(P[b]-P[a],256) for a,b in blocks);checks=0
 def bounds(a,b,extra=frozenset()):
  nonlocal checks
  if a==b:return (0,0)
  vs=[]
  for i in range(a,b+1):
   if i in known or i in extra or i in (a,b):vs.append([X[i]])
   else:
    x,y=Y[i];vs.append([(x+s*E[0],y+t*E[1]) for s in (-1,1) for t in (-1,1)])
  result=sp.extrem(vs);assert result==forward(vs);assert result[0]<=P[b]-P[a]<=result[1];checks+=1;return result
 B=[bounds(a,b) for a,b in blocks];starts={r:i for i,r in reversed(list(enumerate(ramps)))};qs={'fixed':[((4*j+1)*(n-1)//40,(4*j+3)*(n-1)//40) for j in range(10)],'ramp_pair':[(starts[r],starts[r+2]) for r in range(1,max(ramps)-1)]};ledger=[];batch=[];planchecks=exactchecks=0
 for kind,pairs in qs.items():
  if not pairs:continue
  assert len(pairs)==len(set(pairs));q=[]
  for a,b in pairs:
   assert a<b;L=U=C=D=0
   for (l,h),(blo,bhi) in zip(blocks,B):
    u,v=max(a,l),min(b,h)
    if u>=v:continue
    tot=P[h]-P[l]
    if (u,v)==(l,h):L+=blo;U+=bhi;C+=tot;D+=tot;continue
    il,ih=bounds(u,v);ol,oh=bounds(l,u);pl,ph=bounds(v,h);L+=il;U+=ih;C+=max(il,tot-oh-ph);D+=min(ih,tot-ol-pl)
   e=X[b][0]*X[b][1]-X[a][0]*X[a][1];z=W[b]-W[a];r=H[b]-H[a];assert fits(z,256) and fits(r,256)
   assert z==sum((X[i+1][0]-X[i][0])*(X[i+1][1]+X[i][1]) for i in range(a,b))==e-(P[b]-P[a]);assert r==sum((Y[i+1][0]-Y[i][0])*(Y[i+1][1]+Y[i][1]) for i in range(a,b))
   lo,hi,cl,ch=e-U,e-L,e-D,e-C;assert lo<=cl<=z<=ch<=hi;t=truth(z,r);assert sp.judge(z,z,r)==t;bare,cond=sp.judge(lo,hi,r),sp.judge(cl,ch,r);assert bare in (t,'U') and cond in (t,'U') and (bare=='U' or cond==bare)
   q.append(dict(kind=kind,a=a,b=b,reference=z,held=r,truth=t,bare=bare,conditioned=cond,bare_lower=lo,bare_upper=hi,conditioned_lower=cl,conditioned_upper=ch,sign_bare=sp.sign(lo,hi),sign_conditioned=sp.sign(cl,ch)))
  ep={i for a,b in pairs for i in (a,b)}-known;bmap={}
  for l,h in blocks:
   if not any(max(l,a)<min(h,b) and (max(l,a),min(h,b))!=(l,h) for a,b in pairs):continue
   ps=[l,*sorted(i for i in ep if l<i<h),h];bmap[l,h]=[(a,b,*bounds(a,b,ep)) for a,b in zip(ps,ps[1:])]
  for row in q:
   a,b=row['a'],row['b'];lo=hi=0
   for l,h in blocks:
    u,v=max(a,l),min(h,b)
    if u>=v:continue
    total=P[h]-P[l]
    if (u,v)==(l,h):lo+=total;hi+=total;continue
    parts=bmap[l,h];ins=[p for p in parts if u<=p[0] and p[1]<=v];outs=[p for p in parts if p not in ins];assert ins and ins[0][0]==u and ins[-1][1]==v
    lo+=max(sum(p[2] for p in ins),total-sum(p[3] for p in outs));hi+=min(sum(p[3] for p in ins),total-sum(p[2] for p in outs))
   e=X[b][0]*X[b][1]-X[a][0]*X[a][1];lb,ub=e-hi,e-lo;assert row['conditioned_lower']<=lb<=row['reference']<=ub<=row['conditioned_upper'];v=sp.judge(lb,ub,row['held']);assert v in ('U',row['truth']) and (row['conditioned']=='U' or v==row['conditioned']);row.update(shared=v,shared_lower=lb,shared_upper=ub)
  ledger+=q
  def plan(req,base_ep,mode):
   nonlocal planchecks
   S=set(base_ep)
   for l,h in blocks:
    cuts=[(max(l,r['a']),min(h,r['b'])) for r in req if max(l,r['a'])<min(h,r['b']) and (max(l,r['a']),min(h,r['b']))!=(l,h)]
    if not cuts:continue
    U=set(range(l+1,h))-known-base_ep;ins=[set(range(a+1,b))&U for a,b in cuts];localep={i for i in base_ep if l<i<h};groups=collections.defaultdict(set)
    for i in U:groups[tuple(i in t for t in ins)].add(i)
    if mode=='inside':D=set().union(*ins)
    elif mode=='shorter':D=set().union(*(t if len(t)<=len(U-t) else U-t for t in ins))
    elif not U:D=set()
    elif mode=='row':D=U-groups[min(groups,key=lambda k:(-len(groups[k]),k))]
    else:D=U-groups[min(groups,key=lambda k:(cost(localep|(U-groups[k])),len(U-groups[k]),k))]
    assert all(t<=D or U-t<=D for t in ins)
    if groups and mode=='row':assert len(D)==min(len(U-v) for v in groups.values())
    if groups and mode=='byte':assert cost(localep|D)==min(cost(localep|(U-v)) for v in groups.values())
    S.update(D);planchecks+=1
   return S
  def verify(S,req):
   nonlocal exactchecks
   have=known|S
   for r in req:
    a,b=r['a'],r['b'];assert a in have and b in have;total=0
    for l,h in blocks:
     u,v=max(l,a),min(h,b)
     if u>=v:continue
     def edge(i,j):
      assert set(range(i,j+1))<=have;return sum(sp.cross(X[k],X[k+1]) for k in range(i,j))
     if (u,v)==(l,h):total+=P[h]-P[l]
     elif set(range(u,v+1))<=have:total+=edge(u,v)
     else:total+=P[h]-P[l]-edge(l,u)-edge(v,h)
    z=X[b][0]*X[b][1]-X[a][0]*X[a][1]-total;assert z==r['reference'] and truth(z,r['held'])==r['truth'];exactchecks+=1
  direct=set().union(*(set(range(a,b+1)) for a,b in pairs));init=20+36*len(K)+32*(len(K)-1);common=62+8*len(q)
  for obj,req in [('D',[r for r in q if r['conditioned']=='U']),('X',q),('D_shared',[r for r in q if r['shared']=='U'])]:
   plans={mode:plan(req,ep,mode) for mode in ('inside','shorter','row','byte')};assert len(plans['row'])<=min(len(plans[m]) for m in ('inside','shorter','byte'));assert cost(plans['byte'])<=min(cost(plans[m]) for m in ('inside','shorter','row'))
   for S in plans.values():verify(S,req)
   batch.append(dict(kind=kind,objective=obj,queries=len(q),required=len(req),knots=len(K),endpoint_rows=len(ep),direct_rows=len(direct),direct_missing_rows=len(direct-known),direct_cold_bytes=common+4+cost(direct),direct_warm_bytes=common+4+cost(direct-known),trusted_scalar_bytes=common+32*len(q),**{m+'_rows':len(S) for m,S in plans.items()},**{m+'_warm_bytes':common+4+cost(S) for m,S in plans.items()},**{m+'_cold_bytes':init+common+4+cost(S) for m,S in plans.items()}))
  for row in q:
   a,b=row['a'],row['b'];ep1={a,b}-known;req=[row] if row['conditioned']=='U' else [];i=plan(req,ep1,'inside');s=plan(req,ep1,'shorter');verify(i,req);verify(s,req);row.update(direct_missing_rows=len(set(range(a,b+1))-known),inside_rows=len(i),shorter_rows=len(s),endpoints=len(ep1))
 return K,E,ledger,batch,checks,planchecks,exactchecks

def main():
 p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('out',type=Path);a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True);raw=a.archive.read_bytes();assert sha(raw)=='087fb4647344d07833f542475c71cb0c4d64b1f62b59cb44435cc1ad5cc99d46';z=zipfile.ZipFile(a.archive);assert z.testzip() is None
 names=sorted(n for n in z.namelist() if n.startswith('experimental/data/') and n.endswith('.csv'));assert collections.Counter(n.split('/')[2] for n in names)=={'BB':4,'CNS':14,'GP':5,'MC-W':24,'MC-C':8};adm=[];allq=[];allb=[];checks=planchecks=exactchecks=0
 for name in names:
  kind=name.split('/')[2];b=z.read(name);reader=csv.DictReader(io.StringIO(b.decode('utf-8-sig')));h=reader.fieldnames;rows=list(reader);rec=dict(specimen=name,category=kind,sha256=sha(b),rows=len(rows),columns='|'.join(h),status='HOLD_OUT_OF_SCOPE_STRESS_STRAIN',x_scale='',y_scale='',time_semantics='',ramp_count='',x_zero='',y_zero='',repeat_x='',knots='',cap_x='',cap_y='',query_count='')
  if kind in ('MC-W','MC-C'):adm.append(rec);continue
  assert len(rows)>=41;dc,fc=('disp(inch)','force(kips)') if kind=='BB' else ('disp(in)','force(kip)');assert h==(['t(s)'] if kind=='GP' else [])+[dc,fc,'r'];x,xd=scaled([r[dc] for r in rows]);y,yd=scaled([r[fc] for r in rows]);ramps,rd=scaled([r['r'] for r in rows]);assert rd==0 and ramps[0]==0 and all(0<=b-a<=1 for a,b in zip(ramps,ramps[1:]))
  if kind=='GP':
   t,td=scaled([r['t(s)'] for r in rows]);assert all(b>a for a,b in zip(t,t[1:]))
  X=list(zip(x,y));K,E,q,bs,c,pc,ec=compute(X,ramps);checks+=c;planchecks+=pc;exactchecks+=ec;rec.update(status='KEEP_LIMITED_RECORDED_COORDINATES',x_scale=xd,y_scale=yd,time_semantics='elapsed seconds documented; index interpolation' if kind=='GP' else 'no time column; ordered samples only',ramp_count=max(ramps)+1,x_zero=x.count(0),y_zero=y.count(0),repeat_x=sum(a==b for a,b in zip(x,x[1:])),knots=len(K),cap_x=E[0],cap_y=E[1],query_count=len(q));adm.append(rec);allq.extend(dict(specimen=name,category=kind,**r) for r in q);allb.extend(dict(specimen=name,category=kind,**r) for r in bs);print(name,len(X),len(q),collections.Counter(r['truth'] for r in q),flush=True)
 csvout(a.out/'admission.csv',adm);csvout(a.out/'query_ledger.csv',allq);csvout(a.out/'batch_costs.csv',allb);ag={}
 for k in ('fixed','ramp_pair','all'):
  q=[r for r in allq if k=='all' or r['kind']==k];ag[k]={'queries':len(q),'truth':dict(collections.Counter(r['truth'] for r in q)),'bare':dict(collections.Counter(r['bare'] for r in q)),'conditioned':dict(collections.Counter(r['conditioned'] for r in q)),'shared':dict(collections.Counter(r['shared'] for r in q)),'cross_truth_conditioned':{t:{v:sum(r['truth']==t and r['conditioned']==v for r in q) for v in ('P','F','U')} for t in ('P','F')},'cross_truth_shared':{t:{v:sum(r['truth']==t and r['shared']==v for r in q) for v in ('P','F','U')} for t in ('P','F')},'false_decisions':sum(r['conditioned'] not in ('U',r['truth']) or r['shared'] not in ('U',r['truth']) for r in q),'zero_truth':sum(r['reference']==0 for r in q),'zero_held':sum(r['held']==0 for r in q),'sign_change':sum(r['reference']*r['held']<0 for r in q),**{x:sum(r[x] for r in q) for x in ('direct_missing_rows','inside_rows','shorter_rows')}}
 stats={'archive_sha256':sha(raw),'n_sources':len(adm),'admitted':sum(r['status'].startswith('KEEP') for r in adm),'admitted_rows':sum(r['rows'] for r in adm if r['status'].startswith('KEEP')),'knots':sum(r['knots'] for r in adm if r['status'].startswith('KEEP')),'forward_reverse_dp_matches':checks,'plan_block_checks':planchecks,'exact_completion_checks':exactchecks,'query_groups':ag,'batch':{}}
 for o in ('D','X','D_shared'):
  rs=[r for r in allb if r['objective']==o];stats['batch'][o]={**{k:sum(r[k] for r in rs) for k in rs[0] if isinstance(rs[0][k],int)},'batches':len(rs),'joint_row_strict_wins':sum(r['row_rows']<r['shorter_rows'] for r in rs),'joint_byte_strict_wins':sum(r['byte_warm_bytes']<r['shorter_warm_bytes'] for r in rs)}
 (a.out/'summary.json').write_text(json.dumps(stats,indent=2)+'\n');print(json.dumps(stats,indent=2),flush=True)
if __name__=='__main__':main()
