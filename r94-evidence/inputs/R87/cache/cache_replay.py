"""Reproduce R87 persistent cache experiment from locked R85 inputs."""
from wire_replay import *
R85_SHA='69ceb772a811b0ccd6b097b0d859557e11e5f38a182d795df23398a139bffe85'

def write(p, rows):
 with p.open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def main(data,out):
 out.mkdir(parents=True,exist_ok=True)
 z=zipfile.ZipFile(verified(data,'56H4_R85_Exact_Serialized_Engineering_Review.zip',R85_SHA));assert z.testzip() is None
 old={(r['scope'],r['trace'],r['kind']):r for r in readcsv(z,'results/wire_batches.csv')}
 locks={(r['scope'],r['trace'],r['kind'],int(r['a']),int(r['b'])):r for r in readcsv(z,'results/receiver_queries.csv')}
 rr=[];nb=nq=0
 for c,X,T,adm,qs,prior in frames(data):
  E,K,Y=compress(X,T if T is not None else range(len(X)));assert len(K)==int(adm['knots']) and E==[int(adm['cap_x']),int(adm['cap_y'])]
  P=make_prefix(X,det);W=make_prefix(X,work);H=make_prefix(Y,work);arc=archive(c,X,K,E,T,P);K2,knots,E2,tot,T2,Y2,H2=decode_archive(arc,c);assert K2==K and E2==tuple(E) and Y2==Y and H2==H
  batches=[]
  for (kind,),qq in groups(qs,['kind']).items():
   key=(c['scope'],c['trace'],kind);v=old[key];req=qrequest(c,kind,qq);pair=[(int(r['a']),int(r['b'])) for r in qq];ep={i for a,b in pair for i in (a,b)}-knots.keys();uu=[(a,b) for a,b in pair if locks[key+(a,b)]['initial']=='U'];ex=shorter_plan(K,ep,uu);direct=set().union(*(set(range(a,b+1)) for a,b in pair))
   assert len(qq)==int(v['queries']) and len(ep)==int(v['endpoint_rows']) and len(ex)==int(v['completion_rows']) and len(direct)==int(v['direct_rows'])
   for q,(a,b) in zip(qq,pair):
    l=locks[key+(a,b)];assert int(l['reference'])==int(q['reference'])==W[b]-W[a] and int(l['held'])==int(q['held'])==H[b]-H[a] and l['initial']==q['conditioned'] and l['final']==q['truth'] and judge(W[b]-W[a],W[b]-W[a],H[b]-H[a])==l['final'];nq+=1
   em=response(req,'endpoints',encode_runs(X,ep));xm=response(req,'completion',encode_runs(X,ex)) if ex else None;cm=[req,em]+([xm] if xm else []);dm=response(req,'direct_cold',encode_runs(X,direct,T));wm=response(req,'direct_warm',encode_runs(X,direct-knots.keys()));sm=pack(dict(schema=SCHEMA,stage='trusted_scalar',request_sha256=sha(req),reference=[q['reference'] for q in qq]))
   for tag,ps in [('certificate_cold',[arc,*cm]),('certificate_warm',cm),('direct_cold',[req,dm]),('direct_warm',[req,wm]),('trusted_scalar',[req,sm])]:assert sizes(*ps)==tuple(int(v[tag+'_'+f]) for f in ('plain','zlib')),(key,tag)
   nb+=1;batches.append((kind,qq,req,ep,ex,direct,uu,sm))
  for order,bb in [('inherited',batches),('reverse',batches[::-1])]:
   for start in ('cold','common_archive'):
    ch=dict(knots);dh={} if start=='cold' else dict(knots);dtime={};totals=collections.Counter();nc=nd=0
    for pos,(kind,qq,req,ep,ex,direct,uu,sm) in enumerate(bb):
     cnew=ep-ch.keys();emp=response(req,'endpoints',encode_runs(X,cnew));rows,_=read_response(req,emp,'endpoints');assert set(rows)==cnew;ch.update(rows)
     xnew=ex-ch.keys();xmp=response(req,'completion',encode_runs(X,xnew)) if xnew else None
     if xmp:
      rows,_=read_response(req,xmp,'completion');assert set(rows)==xnew;ch.update(rows)
     assert all(ch[i]==X[i] for i in ep|ex);nc+=len(cnew)+len(xnew)
     for a,b in uu:
      acc=0
      for l,h,t in zip(K,K[1:],tot):
       u,w=max(l,a),min(h,b)
       if u>=w:continue
       def edge(i,j):return sum(det(ch[k],ch[k+1]) for k in range(i,j))
       if (u,w)==(l,h):acc+=t
       elif all(i in ch for i in range(u,w+1)):acc+=edge(u,w)
       else:
        assert all(i in ch for i in itertools.chain(range(l,u+1),range(w,h+1)));acc+=t-edge(l,u)-edge(w,h)
      p,q=ch[a],ch[b];assert q[0]*q[1]-p[0]*p[1]-acc==W[b]-W[a]
     dnew=direct-dh.keys();timed=T is not None and start=='cold';stage='direct_cold' if start=='cold' else 'direct_warm';dp=response(req,stage,encode_runs(X,dnew,T if timed else None));rows,ts=read_response(req,dp,stage,timed);assert set(rows)==dnew;dh.update(rows);nd+=len(dnew)
     if timed:dtime.update(ts);assert all(dtime[i]==T[i] for i in direct)
     for q in qq:
      a,b=int(q['a']),int(q['b']);assert integral([dh[i] for i in range(a,b+1)])==int(q['reference']);assert all(dh[i]==X[i] for i in range(a,b+1))
     cp=([arc] if start=='cold' and pos==0 else [])+[req,emp]+([xmp] if xmp else [])
     cp2=cp+([pack(dict(schema=SCHEMA,stage='completion_request',request_sha256=sha(req),unresolved=[list(v) for v in uu]))] if xmp else [])
     for tag,ps in [('cert',cp),('cert_req2',cp2),('direct',[req,dp]),('scalar',[req,sm])]:
      for f,n in zip(('plain','zlib'),sizes(*ps)):totals[tag+'_'+f]+=n
    rr.append(dict(scope=c['scope'],trace=c['trace'],order=order,start=start,batches=len(bb),queries=sum(len(b[1]) for b in bb),new_cert_rows=nc,new_direct_rows=nd,**{k:totals[k] for k in ('cert_plain','cert_zlib','cert_req2_plain','cert_req2_zlib','direct_plain','direct_zlib','scalar_plain','scalar_zlib')}))
  print(c['scope'],c['trace'],len(batches),flush=True)
 assert nb==84 and nq==1012 and len(rr)==264
 write(out/'cache_trace_results.csv',rr)
 summary=[]
 for (scope,order,start),r in groups(rr,['scope','order','start']).items():
  d=dict(scope=scope,order=order,start=start,traces=len(r),multiple_batches=sum(v['batches']>1 for v in r),batches=sum(v['batches'] for v in r),queries=sum(v['queries'] for v in r))
  for k in ('new_cert_rows','new_direct_rows','cert_plain','cert_zlib','cert_req2_plain','cert_req2_zlib','direct_plain','direct_zlib','scalar_plain','scalar_zlib'):d[k]=sum(v[k] for v in r)
  for fmt in ('plain','zlib'):
   for t in ('cert','cert_req2'):
    for cmp,fn in [('wins',lambda a,b:a<b),('ties',lambda a,b:a==b)]:d[t+'_'+cmp+'_'+fmt]=sum(fn(v[t+'_'+fmt],v['direct_'+fmt]) for v in r)
  summary.append(d)
 write(out/'cache_summary.csv',summary)
 (out/'QA.json').write_text(json.dumps(dict(verified_R85_batches=nb,verified_R85_queries=nq,trace_order_start_rows=len(rr),source_lock='R85 unchanged',original_packet_lengths='PASS',direct_receiver='PASS',completion_from_cached_evidence='PASS',zlib=zlib.ZLIB_RUNTIME_VERSION),indent=2)+'\n')
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--data',type=Path,required=True);a.add_argument('--out',type=Path,required=True);p=a.parse_args();main(p.data,p.out)
