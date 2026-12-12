"""R85 frozen local serialization/receiver experiment. Python standard library only.
Usage: python wire_replay.py --data /path/to/raw_and_prior_zips --out results
Never run with -O (assertions are part of verification). No network access.
"""
from pathlib import Path
import argparse,collections,csv,hashlib,io,json,itertools,zipfile,zlib,sys
from decimal import Decimal
from ucsd_replay import scaled
from epfl_audit_replay import read_sheets
import steel_pilot as sp

LOCK={
'56H4_R82_Cyclic_Rejection_and_Engineering_Evidence.zip':'9a381575c7d4832160a2187226d7a98fcb1ae0eee63ffc18fb42afa0a68b4082',
'56H4_R82_DEV1_EPFL_ETH_Admission_Development.zip':'c9ba1b60f1535c3b020acc701b13c4487fab11be167187a3b092d58402b1d843',
'56H4_R83_ETH_Native_Time_and_Processed_Trace_Verification.zip':'3bea35ecf9c6778fdde2e01a0ce9e7ef0598d3d172cf2cf788eb64a8fde4d569',
'archive.zip':'087fb4647344d07833f542475c71cb0c4d64b1f62b59cb44435cc1ad5cc99d46',
'Experimental data of a stainless steel specimen under cylic bending.xlsx':'26065e56a3923add82c988876037fa5e50991eecc5c2e8c2ad636b3e2b430673',
'ETH_selected_review_bundle.zip':'937e54e8bdb092c99355a46d30e840e47571b1dac73dc101f53bc44033e27fc9'}
SCHEMA='GTR-local-1'
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(v):return json.dumps(v,ensure_ascii=False,separators=(',',':'),sort_keys=True,allow_nan=False).encode('utf-8')
def pack(v):return canonical(v)
def unpack(b):
 v=json.loads(b);assert canonical(v)==b;return v

def ii(x):
 assert type(x)==str and str(int(x))==x
 return int(x)
def ix(x):assert type(x)==int and x>=0;return x
def xy(x):assert type(x)==list and len(x)==2;return tuple(ii(t) for t in x)
def strings(x):return [str(v) for v in x]
def rnd(a,d):
 # independent of inherited helper: Python division uses a floor quotient.
 assert d>0;q,r=divmod(a,d);return q+int(2*r>d or (2*r==d and q%2==1))
def det(p,q):return p[0]*q[1]-p[1]*q[0]
def work(p,q):return (q[0]-p[0])*(p[1]+q[1])
def integral(points):return sum(work(a,b) for a,b in zip(points,points[1:]))
def make_prefix(points,op):
 out=[0]
 for a,b in zip(points,points[1:]):out.append(out[-1]+op(a,b))
 return out

def compress(X,T):
 n=len(X);E=[max(1,(max(p[j] for p in X)-min(p[j] for p in X)+199)//200) for j in range(2)];K=[0];Y=[None]*n
 def fill(a,b):
  d=T[b]-T[a];ys=[tuple(sp.rnd(X[a][j]*(T[b]-T[i])+X[b][j]*(T[i]-T[a]),d) for j in range(2)) for i in range(a,b+1)]
  if any(abs(v-X[i][j])>E[j] for i,p in enumerate(ys,a) for j,v in enumerate(p)):
   m=(a+b)//2;fill(a,m);fill(m,b)
  else:Y[a:b+1]=ys;K.append(b)
 for a in range(0,n-1,128):fill(a,min(a+128,n-1))
 assert all(abs(v-Y[i][j])<=E[j] for i,p in enumerate(X) for j,v in enumerate(p));return E,K,Y

def encode_runs(X,S,T=None):
 runs=[];prev=-2
 for i in sorted(S):
  if i!=prev+1:runs.append([i,[]])
  runs[-1][1].append(strings(X[i] if T is None else (*X[i],T[i])));prev=i
 return runs

def decode_runs(runs,n,timed=False):
 assert isinstance(runs,list);out={};prev=-2;times={}
 for start,values in runs:
  ix(start);assert start>prev+1 and values and start+len(values)<=n
  for i,v in enumerate(values,start):
   assert len(v)==(3 if timed else 2);out[i]=xy(v[:2]);
   if timed:times[i]=ii(v[2])
  prev=start+len(values)-1
 return out,times

def qrequest(context,kind,qs):
 return pack(dict(schema=SCHEMA,stage='request',context=context,kind=kind,tolerance='same-sign-and-5-percent-relative-to-reference',queries=[[int(q['a']),int(q['b']),q['held']] for q in qs]))
def request(b):
 d=unpack(b);assert set(d)=={'schema','stage','context','kind','tolerance','queries'} and d['schema']==SCHEMA and d['stage']=='request' and d['tolerance']=='same-sign-and-5-percent-relative-to-reference';c=d['context'];assert set(c)=={'trace','scope','source_sha256','n','x_scale','y_scale','time_scale','mode'};n=ix(c['n']);assert n>=2 and len(c['source_sha256'])==64 and all(ch in '0123456789abcdef' for ch in c['source_sha256']);assert c['mode'] in ('recorded_time','index');ix(c['x_scale']);ix(c['y_scale']);assert (c['time_scale'] is None)==(c['mode']=='index');
 if c['time_scale'] is not None:ix(c['time_scale'])
 qs=[]
 for a,b,r in d['queries']:assert ix(a)<ix(b)<n;qs.append((a,b,ii(r)))
 assert qs and len(set((a,b) for a,b,r in qs))==len(qs);return c,qs

def response(req,stage,runs):return pack(dict(schema=SCHEMA,stage=stage,request_sha256=sha(req),runs=runs))
def read_response(req,b,stage,timed=False):
 c,_=request(req);d=unpack(b);assert set(d)=={'schema','stage','request_sha256','runs'} and d['schema']==SCHEMA and d['stage']==stage and d['request_sha256']==sha(req);return decode_runs(d['runs'],c['n'],timed)

def archive(context,X,K,E,T,P):
 return pack(dict(schema=SCHEMA,stage='archive',context=context,caps=strings(E),knots=[[i,*strings(X[i])] for i in K],block_totals=[str(P[b]-P[a]) for a,b in zip(K,K[1:])],timestamp_grid=strings(T) if context['mode']=='recorded_time' else None))

def decode_archive(packet,context):
 d=unpack(packet);assert set(d)=={'schema','stage','context','caps','knots','block_totals','timestamp_grid'} and d['schema']==SCHEMA and d['stage']=='archive' and d['context']==context
 n=context['n'];E=xy(d['caps']);assert min(E)>0
 K=[];known={}
 for i,x,y in d['knots']:
  ix(i);assert 0<=i<n and (not K or K[-1]<i);K.append(i);known[i]=xy([x,y])
 assert len(K)>=2 and K[0]==0 and K[-1]==n-1 and all(b-a<=128 for a,b in zip(K,K[1:]))
 assert all(i in known for i in range(0,n-1,128));tot=[ii(v) for v in d['block_totals']];assert len(tot)==len(K)-1
 if context['mode']=='recorded_time':
  T=[ii(t) for t in d['timestamp_grid']];assert len(T)==n and all(b>a for a,b in zip(T,T[1:]))
 else:assert d['timestamp_grid'] is None;T=range(n)
 Y=[None]*n
 for a,b in zip(K,K[1:]):
  den=T[b]-T[a];p,q=known[a],known[b]
  for i in range(a,b+1):Y[i]=tuple(rnd(p[j]*(T[b]-T[i])+q[j]*(T[i]-T[a]),den) for j in range(2))
 return K,known,E,tot,T,Y,make_prefix(Y,work)

# Receiver never gets raw X. Independent forward DP, not inherited reverse DP.
def bounds(Y,E,known,a,b):
 if a==b:return 0,0
 def corners(i):
  if i in known:return [known[i]]
  x,y=Y[i];return [(x+u*E[0],y+v*E[1]) for u,v in itertools.product((-1,1),repeat=2)]
 prev=corners(a);L=[0]*len(prev);U=L.copy()
 for i in range(a+1,b+1):
  nxt=corners(i);newL=[];newU=[]
  for w in nxt:
   terms=[det(v,w) for v in prev];newL.append(min(a+t for a,t in zip(L,terms)));newU.append(max(a+t for a,t in zip(U,terms)))
  prev,L,U=nxt,newL,newU
 return min(L),max(U)
def judge(lo,hi,r):
 # monotone admissible reference interval: [20r/21,20r/19] for r>0.
 assert lo<=hi
 if r==0:return 'P' if lo==hi==0 else ('F' if hi<0 or lo>0 else 'U')
 if r<0:lo,hi,r=-hi,-lo,-r
 return 'P' if lo*21>=r*20 and hi*19<=r*20 else ('F' if hi*21<r*20 or lo*19>r*20 else 'U')
def check_row(i,p,Y,E):assert all(abs(p[j]-Y[i][j])<=E[j] for j in range(2))
def initial_receiver(req,arc,ep):
 c,qs=request(req);K,known,E,tot,T,Y,H=decode_archive(arc,c);rows,_=read_response(req,ep,'endpoints');assert set(rows)==({i for a,b,r in qs for i in (a,b)}-known.keys());
 for i,p in rows.items():check_row(i,p,Y,E)
 results=[];blocks=list(zip(K,K[1:],tot));
 for a,b,r in qs:
  assert H[b]-H[a]==r;local=known|{i:rows[i] for i in (a,b) if i in rows};lo=hi=0
  for l,h,t in blocks:
   u,v=max(l,a),min(h,b)
   if u>=v:continue
   if (u,v)==(l,h):lo+=t;hi+=t;continue
   il,iu=bounds(Y,E,local,u,v);ol,ou=bounds(Y,E,local,l,u);pl,pu=bounds(Y,E,local,v,h)
   cl,cu=max(il,t-ou-pu),min(iu,t-ol-pl);assert cl<=cu;lo+=cl;hi+=cu
  p,q=local[a],local[b];end=q[0]*q[1]-p[0]*p[1];L,U=end-hi,end-lo;results.append((L,U,judge(L,U,r)))
 return results,(K,known,E,tot,T,Y,rows)

def final_receiver(req,state,init,extra):
 c,qs=request(req);K,known,E,tot,T,Y,rows=state
 ex=read_response(req,extra,'completion')[0] if extra else {};assert not (ex.keys() & (known.keys()|rows.keys()))
 for i,p in ex.items():check_row(i,p,Y,E)
 have=known|rows|ex;out=[]
 for (a,b,r),(L,U,v) in zip(qs,init):
  if v!='U':out.append((v,None));continue
  acc=0
  for l,h,t in zip(K,K[1:],tot):
   u,w=max(l,a),min(h,b)
   if u>=w:continue
   def edge(i,j):return sum(det(have[k],have[k+1]) for k in range(i,j))
   if (u,w)==(l,h):acc+=t
   elif all(i in have for i in range(u,w+1)):acc+=edge(u,w)
   else:
    assert all(i in have for i in itertools.chain(range(l,u+1),range(w,h+1)))
    acc+=t-edge(l,u)-edge(w,h)
  p,q=have[a],have[b];z=q[0]*q[1]-p[0]*p[1]-acc;assert L<=z<=U;out.append((judge(z,z,r),z))
 return out

def direct_receiver(req,packet,stage,cached=None,timed=False):
 c,qs=request(req);rows,T=read_response(req,packet,stage,timed);known={} if cached is None else cached;assert not rows.keys()&known.keys();allrows=set().union(*(set(range(a,b+1)) for a,b,r in qs));assert rows.keys()==allrows-known.keys();have=known|rows
 if timed:
  assert T.keys()==rows.keys();ts=[T[i] for i in sorted(T)];assert all(b>a for a,b in zip(ts,ts[1:]))
 return [(judge(z,z,r),z) for a,b,r in qs for z in [integral([have[i] for i in range(a,b+1)])]]

def sizes(*msgs):
 plain=sum(map(len,msgs));comp=0
 for p in msgs:
  z=zlib.compress(p,6);assert zlib.decompress(z)==p;comp+=len(z)
 return plain,comp

def shorter_plan(K,ep,qs):
 known=set(K);S=set()
 for l,h in zip(K,K[1:]):
  U=set(range(l+1,h))-known-ep
  for a,b in qs:
   u,v=max(l,a),min(h,b)
   if u>=v or (u,v)==(l,h):continue
   inside=set(range(u+1,v))&U;outside=U-inside;S.update(inside if len(inside)<=len(outside) else outside)
 return S

def readcsv(z,n):return list(csv.DictReader(io.StringIO(z.read(n).decode())))
def groups(rows,keys):
 out=collections.defaultdict(list)
 for r in rows:out[tuple(r[k] for k in keys)].append(r)
 return out

def verified(data,name,expected=None):
 p=data/name;digest=sha(p.read_bytes());assert digest==(expected or LOCK[name]);return p

def frames(data):
 # Frozen admissions and query lists, not reselected on outcomes.
 p=verified(data,'56H4_R82_Cyclic_Rejection_and_Engineering_Evidence.zip');z=zipfile.ZipFile(p);assert z.testzip() is None
 ledger=groups(readcsv(z,'query_ledger.csv'),['specimen']);costs=groups([r for r in readcsv(z,'batch_costs.csv') if r['objective']=='D'],['specimen']);adm=[r for r in readcsv(z,'admission.csv') if r['status'].startswith('KEEP')];assert len(adm)==23
 raw=zipfile.ZipFile(verified(data,'archive.zip'));assert raw.testzip() is None
 def ctx(scope,trace,digest,n,xd,yd,td=None):return dict(scope=scope,trace=trace,source_sha256=digest,n=n,x_scale=xd,y_scale=yd,time_scale=td,mode='index' if td is None else 'recorded_time')
 for r in adm:
  name=r['specimen'];b=raw.read(name);assert sha(b)==r['sha256'];rows=list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))));dc,fc=('disp(inch)','force(kips)') if r['category']=='BB' else ('disp(in)','force(kip)');x,xd=scaled([a[dc] for a in rows]);y,yd=scaled([a[fc] for a in rows]);assert len(x)==int(r['rows']) and (xd,yd)==(int(r['x_scale']),int(r['y_scale']));yield ctx('UCSD',name,r['sha256'],len(x),xd,yd),list(zip(x,y)),None,r,ledger[(name,)],costs[(name,)]
 up=verified(data,'Experimental data of a stainless steel specimen under cylic bending.xlsx');s=[v for v in read_sheets(up) if v[0]=='S1_L1'][0];rows=s[3];v=[rows[i] for i in range(4,125161)];assert all(set(r)=={'B','C'} for r in v);x,xd=scaled([r['B'] for r in v]);y,yd=scaled([r['C'] for r in v]);r=json.loads(z.read('upc_summary.json'));assert (len(x),xd,yd)==(r['rows'],r['x_scale'],r['y_scale']);yield ctx('UPC','S1_L1',LOCK[up.name],len(x),xd,yd),list(zip(x,y)),None,r,readcsv(z,'upc_query_ledger.csv'),[a for a in readcsv(z,'upc_batch_costs.csv') if a['objective']=='D']
 z=zipfile.ZipFile(verified(data,'56H4_R82_DEV1_EPFL_ETH_Admission_Development.zip'));assert z.testzip() is None;ledger=groups(readcsv(z,'results/query_ledger.csv'),['file','sheet']);costs=groups([r for r in readcsv(z,'results/batch_costs.csv') if r['objective']=='D'],['file','sheet']);adm=[r for r in readcsv(z,'results/sheet_admission.csv') if r['table_status'].startswith('KEEP')];assert len(adm)==32
 for (fn,),rs in groups(adm,['file']).items():
  source={r['file']:r for r in readcsv(z,'results/source_lock.csv')}[fn];p=verified(data,fn,source['sha256']);sheets={s[0]:s for s in read_sheets(p)}
  for r in rs:
   name=r['sheet'];s=sheets[name];assert s[2]==r['xml_sha256'];rows=s[3];v=[rows[i] for i in range(2,int(r['pairs'])+2)];assert all(set(a)=={'A','B'} for a in v);x,xd=scaled([a['A'] for a in v]);y,yd=scaled([a['B'] for a in v]);assert (xd,yd)==(int(r['x_scale']),int(r['y_scale']));yield ctx('EPFL',fn+'/'+name,r['xml_sha256'],len(x),xd,yd),list(zip(x,y)),None,r,ledger[(fn,name)],costs[(fn,name)]
 z=zipfile.ZipFile(verified(data,'56H4_R83_ETH_Native_Time_and_Processed_Trace_Verification.zip'));assert z.testzip() is None;raw=zipfile.ZipFile(verified(data,'ETH_selected_review_bundle.zip'));assert raw.testzip() is None;man={r['source_member']:r for r in json.loads(raw.read('MEMBER_MANIFEST.json')) if r['bundle_member'].startswith('original_members/')}
 eligible=lambda r:r['scope']=='raw_actuator' and r['mode']=='recorded_time' or r['scope']=='processed_wall' and r['mode']=='index'
 ledger=groups([r for r in readcsv(z,'results/query_ledger.csv') if eligible(r)],['trace']);costs=groups([r for r in readcsv(z,'results/batch_costs.csv') if eligible(r) and r['objective']=='D'],['trace']);stats={r['trace']:r for r in readcsv(z,'results/trace_summary.csv') if eligible(r)}
 adm=[r for r in readcsv(z,'results/admission.csv') if r['admission'].startswith('KEEP')];assert len(adm)==10
 for (src,),rs in groups(adm,['source_member']).items():
  m=man[src];b=raw.read(m['bundle_member']);assert sha(b)==m['included_sha256'];ls=b.decode('latin1').splitlines();rawmode=rs[0]['scope']=='raw_actuator';h=[s.strip().split(' CH=')[0] for s in ls[8 if rawmode else 4].split('\t')];rows=[l.split('\t') for l in ls[35 if rawmode else 6:] if l.strip()]
  for r in rs:
   assert r['sha256']==sha(b);trace=r['trace'];v=rows[int(r['source_start'])-1:int(r['source_end'])];assert len(v)==int(r['rows']);xi,yi=h.index(r['x_channel']),h.index(r['y_channel']);x,xd=scaled([str(Decimal(a[xi].strip())) for a in v]);y,yd=scaled([str(Decimal(a[yi].strip())) for a in v]);assert (xd,yd)==(int(r['x_scale']),int(r['y_scale']));T=td=None
   if rawmode:
    ti=h.index(r['time_channel']);T,td=scaled([str(Decimal(a[ti].strip())) for a in v]);assert td==int(r['time_scale']) and all(b>a for a,b in zip(T,T[1:]))
   yield ctx('ETH_raw_time' if rawmode else 'ETH_processed',trace,r['sha256'],len(x),xd,yd,td),list(zip(x,y)),T,stats[trace],ledger[(trace,)],costs[(trace,)]

def test_bad(req,arc,ep):
 tests=0
 def reject(f):
  nonlocal tests
  try:f()
  except (AssertionError,ValueError,KeyError,TypeError,IndexError):tests+=1;return
  raise RuntimeError('accepted malformed data')
 c,_=request(req);d=unpack(arc);a=dict(d);a['context']=dict(c,source_sha256='0'*64);reject(lambda:decode_archive(pack(a),c));a=dict(d);a['caps']=['0','1'];reject(lambda:decode_archive(pack(a),c));a=dict(d);a['knots']=d['knots'][:-1];reject(lambda:decode_archive(pack(a),c));a=dict(d);a['block_totals']=d['block_totals'][:-1];reject(lambda:decode_archive(pack(a),c));a=dict(unpack(ep));a['request_sha256']='f'*64;reject(lambda:read_response(req,pack(a),'endpoints'));a=dict(unpack(ep));a['runs']=[[c['n'],[['0','0']]]];reject(lambda:read_response(req,pack(a),'endpoints'));reject(lambda:unpack(ep+b' '));return tests

def main():
 p=argparse.ArgumentParser();p.add_argument('--data',required=True,type=Path);p.add_argument('--out',required=True,type=Path);args=p.parse_args();args.out.mkdir(parents=True,exist_ok=True);out=[];query=[];bad=0;traces=0
 for c,X,T,adm,qs,old in frames(args.data):
  n=len(X);traces+=1;E,K,Y=compress(X,T if T is not None else range(n));assert len(K)==int(adm['knots']) and E==[int(adm['cap_x']),int(adm['cap_y'])];P=make_prefix(X,det);W=make_prefix(X,work);H=make_prefix(Y,work);arc=archive(c,X,K,E,T,P);known={i:X[i] for i in K}
  for (kind,),qq in groups(qs,['kind']).items():
   prior=next(r for r in old if r['kind']==kind);assert len(qq)==int(prior['queries']);req=qrequest(c,kind,qq);pair=[(int(r['a']),int(r['b'])) for r in qq];assert all(W[b]-W[a]==int(q['reference']) and H[b]-H[a]==int(q['held']) for (a,b),q in zip(pair,qq))
   ep={i for a,b in pair for i in (a,b)}-known.keys();epmsg=response(req,'endpoints',encode_runs(X,ep));init,state=initial_receiver(req,arc,epmsg);assert all((L,U,v)==(int(q['conditioned_lower']),int(q['conditioned_upper']),q['conditioned']) for (L,U,v),q in zip(init,qq));unresolved=[(a,b) for (a,b),(L,U,v) in zip(pair,init) if v=='U'];assert len(unresolved)==int(prior['required']);ex=shorter_plan(K,ep,unresolved);assert len(ep|ex)==int(prior['shorter_rows']);exmsg=response(req,'completion',encode_runs(X,ex)) if ex else None;final=final_receiver(req,state,init,exmsg);assert all(v==q['truth'] and (z is None if q['conditioned']!='U' else z==int(q['reference'])) for (v,z),q in zip(final,qq));
   direct=set().union(*(set(range(a,b+1)) for a,b in pair));missing=direct-known.keys();assert len(direct)==int(prior['direct_rows']) and len(missing)==int(prior['direct_missing_rows']);cold=response(req,'direct_cold',encode_runs(X,direct,T));lower=response(req,'direct_coordinates',encode_runs(X,direct));warm=response(req,'direct_warm',encode_runs(X,missing));ref=[(q['truth'],int(q['reference'])) for q in qq];assert direct_receiver(req,cold,'direct_cold',timed=T is not None)==ref;assert direct_receiver(req,lower,'direct_coordinates')==ref;assert direct_receiver(req,warm,'direct_warm',cached=state[1])==ref
   scalar=pack(dict(schema=SCHEMA,stage='trusted_scalar',request_sha256=sha(req),reference=[q['reference'] for q in qq]));sv=unpack(scalar);assert sv['request_sha256']==sha(req);assert [(judge(ii(z),ii(z),int(q['held'])),ii(z)) for z,q in zip(sv['reference'],qq)]==ref
   msgs=[req,epmsg]+([exmsg] if exmsg else []);r=dict(scope=c['scope'],trace=c['trace'],kind=kind,queries=len(qq),truth_P=sum(q['truth']=='P' for q in qq),truth_F=sum(q['truth']=='F' for q in qq),initial_P=sum(v=='P' for L,U,v in init),initial_F=sum(v=='F' for L,U,v in init),initial_U=len(unresolved),n=n,knots=len(K),endpoint_rows=len(ep),completion_rows=len(ex),shorter_rows=len(ep|ex),direct_rows=len(direct),direct_missing_rows=len(missing),archive_plain=len(arc),archive_zlib=len(zlib.compress(arc,6)),request_plain=len(req),request_zlib=len(zlib.compress(req,6)),stage2_present=bool(exmsg))
   for tag,pp in [('certificate_cold',[arc,*msgs]),('certificate_warm',msgs),('direct_cold',[req,cold]),('direct_coordinates_cold',[req,lower]),('direct_warm',[req,warm]),('trusted_scalar',[req,scalar])]:
    r[tag+'_plain'],r[tag+'_zlib']=sizes(*pp)
   out.append(r)
   for (a,b),q,(L,U,v),(f,z) in zip(pair,qq,init,final):query.append(dict(scope=c['scope'],trace=c['trace'],kind=kind,a=a,b=b,reference=q['reference'],held=q['held'],lower=L,upper=U,initial=v,final=f,completed_reference='' if z is None else z))
   if len(out)==1:bad+=test_bad(req,arc,epmsg)
   # Exercise a complete real receiver packet fixture, without saving raw data in release.
   print(c['scope'],c['trace'],kind,len(qq),'done',flush=True)
 assert traces==66 and len(out)==84 and len(query)==1012,(traces,len(out),len(query))
 def write(name,rows):
  with (args.out/name).open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 write('wire_batches.csv',out);write('receiver_queries.csv',query)
 summary=[]
 for (scope,),rr in groups(out,['scope']).items():
  d=dict(scope=scope,traces=len(set(r['trace'] for r in rr)),batches=len(rr),queries=sum(r['queries'] for r in rr),initial_P=sum(r['initial_P'] for r in rr),initial_F=sum(r['initial_F'] for r in rr),initial_U=sum(r['initial_U'] for r in rr),wrong_determinate=0)
  for fmt in ['plain','zlib']:
   for state in ['cold','warm']:
    ca='certificate_'+state+'_'+fmt;di='direct_'+state+'_'+fmt;d[ca]=sum(r[ca] for r in rr);d[di]=sum(r[di] for r in rr);d['wins_'+state+'_'+fmt]=sum(r[ca]<r[di] for r in rr);d['ties_'+state+'_'+fmt]=sum(r[ca]==r[di] for r in rr)
   d['trusted_scalar_'+fmt]=sum(r['trusted_scalar_'+fmt] for r in rr);d['direct_coordinates_cold_'+fmt]=sum(r['direct_coordinates_cold_'+fmt] for r in rr);d['wins_cold_vs_coordinates_'+fmt]=sum(r['certificate_cold_'+fmt]<r['direct_coordinates_cold_'+fmt] for r in rr)
  summary.append(d)
 write('wire_summary.csv',summary);(args.out/'QA.json').write_text(json.dumps(dict(traces=traces,batches=len(out),queries=len(query),malformed_packet_rejections=bad,all_inherited_intervals_match=True,all_direct_references_match=True,all_receiver_final_decisions_match=True,all_shorter_row_counts_match=True,source_integrity='PASS',zlib_version=zlib.ZLIB_RUNTIME_VERSION),indent=2)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
