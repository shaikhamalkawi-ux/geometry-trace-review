"""Independent exact verifier of saved dense outputs. No encoder runs."""
import sys,os,json,tempfile,hashlib,struct
from pathlib import Path
from fractions import Fraction as F
import numpy as np
from run_c3 import ROOT,CORE,OUT,sha,decode_archive,decode_base,unpack,write,cap_violations
from independent_verify import extract,points,signed_area
from c3_math import caps_contract,Q
from concurrent.futures import ProcessPoolExecutor,as_completed

def check(m):
 raw=(CORE/'inputs'/m['name']).read_bytes();assert sha(raw)==m['sha256'] and hashlib.md5(raw).hexdigest()==m['publisher_md5'];t,x,meta=extract(raw);assert all(meta[k]==m[k] for k in ['time_sha256','position_sha256','rows','axis_index','channel_indices']);n=len(x);D,X=points(x);W=[(0,n-1)]+[(j*(n-1)//10,(j+1)*(n-1)//10) for j in range(10)];A=[signed_area(X[l:r+1]) for l,r in W];R=max(a-b for a,b in X)-min(a-b for a,b in X);records=[];p=OUT/f"{m['record_id']:02d}"
 for r in json.loads((p/'rows.json').read_text()):
  if r.get('decode')!='PASS':records.append(dict(record=r['record'],policy=r['policy'],base=r['base'],adapter=r['adapter'],status=r['status'],replay='NOT_EXECUTED_OR_NO_ARCHIVE'));continue
  path=OUT/r['path']/'selected.bin';b=path.read_bytes();assert sha(b)==r['sha256'] and len(b)==r['complete_bytes'];with_tmp=tempfile.TemporaryDirectory();td=Path(with_tmp.name);h,tt,y,c=decode_archive(b,td);assert h['source']['sha256']==m['sha256'] and tt.tobytes()==t.tobytes();cert=h['certificate'];dy,Y=points(y);d=max(D,dy);sx=1<<(d-D);sy=1<<(d-dy);S=1<<d;xx=[(a*sx,b*sx) for a,b in X];yy=[(a*sy,b*sy) for a,b in Y];peak=max(max(abs(a-c),abs(b-e)) for (a,b),(c,e) in zip(xx,yy));gg=[a-b for a,b in xx];hh=[a-b for a,b in yy];R2=max(gg)-min(gg);gap=max(abs(a-b) for a,b in zip(gg,hh));assert cert['scale']==d and str(peak)==cert['peak'] and str(gap)==cert['gap_error'] and str(R2)==cert['gap_range'];pp=F(peak,S)<=F(h['peak_m']);gp=100*gap<=R2;assert pp==cert['peak_pass'] and gp==cert['gap_pass'];ws=[]
  for l,u in W:
   J=signed_area(xx[l:u+1]);K=signed_area(yy[l:u+1]);ok=20*abs(J-K)<=abs(J) and (not J or J*K>0);ws.append([l,u,str(J),str(K),bool(ok)])
  assert ws==cert['windows'];a=[max(map(abs,gg[l:u+1])) for l,u in W[1:]];b0=[max(map(abs,hh[l:u+1])) for l,u in W[1:]];i=max(range(10),key=a.__getitem__);j=max(range(10),key=b0.__getitem__);z=sorted(b0,reverse=True);margin=bool(gp and 100*(z[0]-z[1])>2*R2);assert i==cert['winner'] and j==cert['restored_winner'] and margin==cert['margin'] and list(map(str,a))==cert['source_max'] and list(map(str,b0))==cert['restored_max'];ok=bool(pp and gp and all(w[-1] for w in ws));assert ok==cert['pass']
  # Audit the serialized payload itself and independently recompute cap or sparse allocation conditions.
  data=unpack(path.read_bytes());hl,l0,l1,ml,cl,pl,rl=struct.unpack('<7I',data[:28]);o=28+hl+8*n;fs=[data[o:o+l0],data[o+l0:o+l0+l1]];o+=l0+l1+ml+cl;pm=data[o:o+pl];rb=data[o+pl:];assert len(rb)==rl
  if h['adapter']=='component_caps':
   base=decode_base(fs,h['base'],n,td/'base');db,B=points(base);cap,cv,ca=caps_contract(X,D,W,A,R,F(h['peak_m']),B,db);assert sha(np.asarray(cv,dtype='<i8').tobytes())==h['cap_recipe']['cap_digest'];viol=sum(abs(a-b)*Q>int(c)*S for pp,qq,cc in zip(xx,yy,cv) for a,b,c in zip(pp,qq,cc));assert viol==r['cap_violations'];assert (r['status']=='PASS')==(ok and viol==0)
  else:
   mask=np.unpackbits(np.frombuffer(pm,'u1'),bitorder='little')[:n].astype(bool) if pm else np.zeros(n,bool);assert int(mask.sum())==h['patch_rows']==r['patch_rows'] and rb==np.ascontiguousarray(x[mask],dtype='<f8').tobytes();assert all(y[i].tobytes()==x[i].tobytes() for i in set(v for w in W[1:] for v in w));delta=[int(w[3])-int(w[2]) for w in ws];assert delta[0]==sum(delta[1:]);den=sum(abs(int(w[2])) for w in ws[1:]);assert all(abs(e)<=min(F(abs(int(w[2])),20),F(abs(int(ws[0][2]))*abs(int(w[2])),20*den)) if den else e==0 for w,e in zip(ws[1:],delta[1:]));assert (r['status']=='PASS')==ok
  records.append(dict(record=r['record'],policy=r['policy'],base=r['base'],adapter=r['adapter'],status=r['status'],replay='PASS',area_predicates=11,source_hash=m['sha256'],archive_hash=r['sha256'],native_time='PASS',byte_count=len(path.read_bytes())));with_tmp.cleanup()
 print('independent record',m['record_id'],'replays',sum(r['replay']=='PASS' for r in records),flush=True);return records
if __name__=='__main__':
 ms=json.loads((CORE/'results/source_admission.json').read_text());ms=ms[:1] if sys.argv[1]=='pilot' else ms
 with ProcessPoolExecutor(max_workers=3) as p:rows=[v for rr in p.map(check,ms) for v in rr]
 a=dict(records=len(ms),candidate_rows=len(rows),replays=sum(r['replay']=='PASS' for r in rows),area_predicates=sum(r.get('area_predicates',0) for r in rows),admitted=sum(r['status']=='PASS' for r in rows),rows=rows);write(OUT/('independent_pilot.json' if len(ms)==1 else 'independent_all.json'),a);print({k:v for k,v in a.items() if k!='rows'})
