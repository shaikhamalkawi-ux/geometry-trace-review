"""Independent bit-level arithmetic for selected R44 archives. No primary Audit."""
import csv,gzip,json,sys,hashlib
from pathlib import Path
from fractions import Fraction
import numpy as np
from benchmark import CORE,OUT,read_archive,unpack,sha
sys.path.insert(0,str(CORE/'code'))
from extract import extract
from independent_verify import points,unpack_exact,signed_area,parse_archive

def exact_output(x,y,W,E):
 dx,X=points(x);dy,Y=points(y);d=max(dx,dy);sx=1<<(d-dx);sy=1<<(d-dy);D=1<<d
 A=[(p-q)*sx for p,q in X];B=[(p-q)*sy for p,q in Y];R=max(A)-min(A);g=max(abs(a-b) for a,b in zip(A,B));p=max(max(abs(a*sx-c*sy),abs(b*sx-e*sy)) for (a,b),(c,e) in zip(X,Y));records=[]
 for j,(l,r) in enumerate([(0,len(x)-1)]+W):
  J=signed_area(X[l:r+1])*sx*sx;K=signed_area(Y[l:r+1])*sy*sy;ok=(j>0 or J!=0) and (J==0 or J*K>0) and 20*abs(J-K)<=abs(J);assert ok;records.append([l,r,str(J),str(K),bool(ok)])
 aa=[max(map(abs,A[l:r+1])) for l,r in W];bb=[max(map(abs,B[l:r+1])) for l,r in W];i=max(range(10),key=lambda k:aa[k]);j=max(range(10),key=lambda k:bb[k]);o=sorted(bb,reverse=True);margin=100*(o[0]-o[1])>2*R
 assert Fraction(p,D)<=E and 100*g<=R and (not margin or i==j)
 return dict(scale=d,peak=str(p),gap_error=str(g),gap_range=str(R),peak_pass=True,gap_pass=True,windows=records,source_max=list(map(str,aa)),restored_max=list(map(str,bb)),winner=i,restored_winner=j,margin=bool(margin),**{'pass':True})

def run():
 ms=json.loads((CORE/'results/source_admission.json').read_text());selected=list(csv.DictReader((OUT/'selected.csv').open()));rows=[];cache={}
 for m in ms:
  raw=(CORE/'inputs'/m['name']).read_bytes();assert sha(raw)==m['sha256'];t,x,meta=extract(raw);assert meta['time_sha256']==m['time_sha256'] and meta['position_sha256']==m['position_sha256'];n=len(t);W=[(j*(n-1)//10,(j+1)*(n-1)//10) for j in range(10)];_,T=unpack_exact(t);dx,X=points(x);D=1<<dx
  for r in selected:
   if int(r['record'])!=m['record_id']:continue
   b=(OUT/'archives'/r['archive']).read_bytes();assert sha(b)==r['sha256'] and len(b)==int(r['bytes']);key=sha(b)
   if key not in cache:
    if r['layout'] in ('gtr','full'):
     h,tt,k,xk=parse_archive(gzip.compress(unpack(b),mtime=0));assert h['source']['sha256']==m['sha256'];assert np.array_equal(tt.view('u8'),t.view('u8')) and np.array_equal(xk.view('u8'),x[k].view('u8'));assert k[0]==0 and k[-1]==n-1 and all(a<b for a,b in zip(k,k[1:]));assert all(a in set(k) and c in set(k) for a,c in W);y=np.empty_like(x);y[k]=x[k]
     for a,c in zip(k,k[1:]):
      dt=T[c]-T[a];den=D*dt
      for j in range(a+1,c):
       u=T[c]-T[j];v=T[j]-T[a];y[j]=[(X[a][q]*u+X[c][q]*v)/den for q in range(2)]
     cert=exact_output(x,y,W,Fraction(r['peak_m']));c=h['certificate'];assert Fraction(int(cert['peak']),1<<cert['scale'])==Fraction(int(c['export_peak_num']),int(c['export_peak_den']));g=c['gap_query'];assert Fraction(int(cert['gap_error']),1<<cert['scale'])==Fraction(int(g['export_max_int']),1<<g['scale_pow2']);assert Fraction(int(cert['gap_range']),1<<cert['scale'])==Fraction(int(g['source_range_int']),1<<g['scale_pow2']);assert all(Fraction(int(v[2]),1<<(2*cert['scale']))==Fraction(int(z['reference_twice_int']),1<<(2*c['scale_pow2'])) and Fraction(int(v[3]),1<<(2*cert['scale']))==Fraction(int(z['export_twice_int']),1<<(2*c['scale_pow2'])) for v,z in zip(cert['windows'],c['windows']))
    else:
     h,tt,y,mask=read_archive(b);assert h['source']['sha256']==m['sha256'] and h['peak_m']==r['peak_m'];assert np.array_equal(tt.view('u8'),t.view('u8')) and np.array_equal(y[mask].view('u8'),x[mask].view('u8'));cert=exact_output(x,y,W,Fraction(r['peak_m']));assert cert==h['certificate']
    cache[key]=cert
   cert=cache[key];rows.append(dict(record=r['record'],peak_m=r['peak_m'],selection=r['selection'],archive=r['archive'],sha256=key,status='PASS',area_checks=11,pointwise='PASS',gap='PASS',winner_correct=cert['winner']==cert['restored_winner'],margin=cert['margin']))
  print(m['record_id'],'PASS',flush=True)
 assert len(rows)==len(selected)==132
 with (OUT/'independent_selected.csv').open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 (OUT/'QA.json').write_text(json.dumps(dict(status='PASS',selected_entries=len(rows),unique_archives=len(cache),area_checks=11*len(rows),source_files=len(ms),source_rows=sum(m['rows'] for m in ms),candidate_rows=len(list(csv.DictReader((OUT/'candidates.csv').open()))),scope='Independent exact decoded-output verification of selected entries; not independent proposer, not an execution of QPET or Compression Safeguards'),indent=2)+'\n');print('PASS',len(rows),'unique',len(cache),flush=True)
if __name__=='__main__':run()
