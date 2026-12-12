"""Fixed selected configurations; no optimizer or network timing."""
import os,sys,time,json,hashlib,struct,gzip,lzma,tempfile,platform,traceback
from pathlib import Path
R=Path(os.environ.get('R79_ROOT',str(Path(__file__).resolve().parents[1])))
for v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[v]='1'
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
os.environ.update(C3_WORK=str(R),HPEZ=str(R/'hpez'),SG_TARGET=str(R/'sg_target'))
sys.path[:0]=[str(R/'c3'),str(R/'darus/code'),str(R/'r41/code')]
import numpy as np,blosc2
from fractions import Fraction as F
from extract import extract
import pair_gtr as g
from gap_bridge import exact_gap
from independent_verify import points,unpack_exact,signed_area
from r44_benchmark_frozen import Audit,enc,reconstruct,repair,pack,unpack,read_archive,plane
from run_c3 import decode_archive,decode_base,sg_call,cap_violations,call
from c3_math import sparse_restore,Q
sha=lambda b:hashlib.sha256(b).hexdigest();J=lambda v:json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
O=R/'results';O.mkdir(exist_ok=True)
def wrap(raw,b):return gzip.compress(raw,9,mtime=0) if b[:2]==b'\x1f\x8b' else lzma.compress(raw,preset=1)
def header(b,o):
 p=unpack(b);l=int.from_bytes(p[:4],'little');return json.loads(p[o:o+l])
def decode_gtr(b):
 p=unpack(b);l=int.from_bytes(p[:4],'little');h=json.loads(p[4:4+l]);p=p[4+l:];n,m=h['n'],h['m'];assert len(p)==8*n+20*m
 def undo(p,n,w):
  a=np.frombuffer(p,'u1').reshape(w,n).T.copy();return np.bitwise_xor.accumulate(a.view('<u8' if w==8 else '<u4').ravel())
 if h['layout']=='raw':t=np.frombuffer(p[:8*n],'<f8');k=np.frombuffer(p[8*n:8*n+4*m],'<u4');x=np.frombuffer(p[8*n+4*m:],'<f8').reshape(m,2)
 else:
  t=undo(p[:8*n],n,8).view('float64');k=undo(p[8*n:8*n+4*m],m,4);s=8*n+4*m;x=np.column_stack((undo(p[s:s+8*m],m,8).view('float64'),undo(p[s+8*m:],m,8).view('float64')))
 k=k.tolist();assert k[0]==0 and k[-1]==n-1 and all(a<b for a,b in zip(k,k[1:]));y=np.empty((n,2));y[k]=x
 if m<n:
  _,T=unpack_exact(t);d,X=points(x);S=1<<d
  for j,(a,b) in enumerate(zip(k,k[1:])):
   den=(T[b]-T[a])*S;ax,ay=X[j];bx,by=X[j+1]
   for i in range(a+1,b):
    u=T[b]-T[i];v=T[i]-T[a];y[i]=[(ax*u+bx*v)/den,(ay*u+by*v)/den]
 return h,t,y

def common(t,x,tt,y,E):
 assert tt.tobytes()==t.tobytes() and y.shape==x.shape and np.isfinite(y).all();dx,X=points(x);dy,Y=points(y);d=max(dx,dy);sx=1<<(d-dx);sy=1<<(d-dy);D=1<<d
 p=max(max(abs(a*sx-c*sy),abs(b*sx-e*sy)) for (a,b),(c,e) in zip(X,Y));G=[(a-b)*sx for a,b in X];H=[(a-b)*sy for a,b in Y];r=max(G)-min(G);z=max(abs(a-b) for a,b in zip(G,H));checks=[]
 for j,(a,b) in enumerate([(0,len(t)-1)]+g.deciles(len(t))):
  A=signed_area(X[a:b+1])*sx*sx;B=signed_area(Y[a:b+1])*sy*sy;checks.append(bool((j or A!=0) and 20*abs(A-B)<=abs(A) and (not A or A*B>0)))
 assert p*E.denominator<=E.numerator*D and 100*z<=r and all(checks)
 return dict(peak=True,gap=True,area=sum(checks),decoded_sha256=sha(np.ascontiguousarray(y,dtype='<f8').tobytes()))

def make_gtr(m,t,x,E,saved,full=False):
 h=header(saved,4);prep=g.prepare(t,x);T,d,X,P=prep;W=g.deciles(len(t));K=list(range(len(t)))
 if not full:
  r=max(a-b for a,b in X)-min(a-b for a,b in X);G=F(r,100*(1<<d));rg=np.array([float(F(a-b,1<<d)) for a,b in X]);features=np.column_stack(((x-x[0])/float(E),(rg-rg[0])/float(G)));K=g.propose(t,features,X,P,W,F(1),'direct')
 c,y,_=g.audit(t,x,K,W,E,prep);c['gap_query']=exact_gap(t,x,y,K,W,prep);assert c['global_direct'] and c['local_direct'] and c['gap_query']['gap_pass'];assert c==h['certificate'] and len(K)==h['m'];hh=J(h);return wrap(struct.pack('<I',len(hh))+hh+g.serialize_arrays(t,K,x[K],h['layout']),saved)
def make_zfp(m,t,x,E,saved):
 h=header(saved,16);A=Audit(x,E);es=h['exponents'];fs=[enc(x[:,0],es[0]),enc(x[:,1] if h['layout']=='native' else x[:,1]-x[:,0],es[1])];y=reconstruct(fs,len(x),h['layout']);c,bad=A.check(y);mask=np.zeros(len(x),bool)
 if h['mode']=='repair':y,mask,c,_=repair(A,x,y,c,bad)
 assert c['pass'] and c==h['certificate'];return wrap(pack(m,t,str(h['peak_m']),h['layout'],es,fs,x,mask,c,h['mode']),saved)
def make_qpet(m,t,x,E,saved,p):
 h=header(saved,28);A=Audit(x,E);n=len(t);conf=h['config'];bounds=conf.get('bounds_exact',conf.get('pointwise_and_qoi_abs_bounds_exact'));cap=int(min(E,F(A.R,200*(1<<A.dx)))*Q);x32=x.astype('<f4');fs=[]
 for j in range(2):
  bound=F(bounds[j]);conversion=max(abs(F.from_float(float(a))-F.from_float(float(b))) for a,b in zip(x[:,j],x32[:,j]));assert conversion+bound<=F(cap,Q);arg=repr(float(bound));assert F.from_float(float(arg))==bound
  inp=p/f'{j}.f32';out=p/f'{j}.qoz';dc=p/f'{j}_combined.f32';x32[:,j].tofile(inp);call([R/'hpez','-f','-q',0,'-i',inp,'-z',out,'-o',dc,'-1',n,'-M','ABS',arg,'-a','-m','ABS','-e',arg,'-c',R/'c3/qpet_identity.config'],p/f'enc{j}.log');fs.append(out.read_bytes());inp.unlink();out.unlink();dc.unlink()
 assert list(map(sha,fs))==conf['base_sha256'];a=decode_base(fs,'QPET-original-scalar',n,p/'native');cv=np.full(x.shape,cap,dtype='<i8');c,y=sg_call(x,a,cv,p/'sg');gc=A.check(y)[0];assert gc['peak_pass'] and gc['gap_pass'] and cap_violations(A.X,A.dx,y,cv)==0
 dy,Y=points(y);d=max(A.dx,dy);sx=1<<(d-A.dx);sy=1<<(d-dy);XX=[(a*sx,b*sx) for a,b in A.X];YY=[(a*sy,b*sy) for a,b in Y];Z,patch,_=sparse_restore(XX,YY,A.Wall,[r*sx*sx for r in A.refs]);flag=np.zeros(n,bool);flag[list(patch)]=True;flag&=np.any(y.view('<u8')!=x.view('<u8'),axis=1);z=y.copy();z[flag]=x[flag];cert=A.check(z)[0];assert cert==h['certificate'] and cert['pass'] and h['correction_mode']=='none' and not c.view('<u8').any() and int(flag.sum())==h['patch_rows'];pm=np.packbits(flag,bitorder='little').tobytes() if flag.any() else b'';rb=np.ascontiguousarray(x[flag],dtype='<f8').tobytes();hh=J(h);raw=struct.pack('<7I',len(hh),len(fs[0]),len(fs[1]),0,0,len(pm),len(rb))+hh+plane(t)+b''.join(fs)+pm+rb;return wrap(raw,saved)
def main():
 methods=['GTR','ZFP','QPET+sparse','Full'];ms=json.load(open(R/'darus/results/source_admission.json'));out=O/'timing.jsonl';assert not out.exists(),'new output required';info=dict(python=sys.version,platform=platform.platform(),numpy=np.__version__,blosc2=blosc2.__version__,affinity=list(os.sched_getaffinity(0)),cpu_model=next((l.split(':',1)[1].strip() for l in open('/proc/cpuinfo') if l.startswith('model name')),''),records=[0,5,10],policies=['0.000005','0.000020'],repeats=3,scope='fixed configuration issuance incl. own exact admission and serialization; excludes parameter/layout search and full-fallback cost for selected GTR. Retrieval from in-memory complete blob, includes native codec subprocess/local temp IO. Independent common exported verification from original arrays + restored arrays. No network or source file I/O.',hpez_sha256=sha((R/'hpez').read_bytes()));(O/'timing_environment.json').write_text(json.dumps(info,indent=2))
 for i in info['records']:
  m=ms[i];raw=(R/'darus/inputs'/m['name']).read_bytes();assert sha(raw)==m['sha256'] and hashlib.md5(raw).hexdigest()==m['publisher_md5'];t,x,meta=extract(raw);assert all(meta[k]==m[k] for k in ('time_sha256','position_sha256','rows','axis_index','channel_indices'))
  for es in info['policies']:
   E=F(es);paths={k:R/'r44/results/archives'/f'{i:02d}_{es}_{s}.bin' for k,s in [('GTR','gtr'),('ZFP','best_with_full'),('Full','full')]};paths['QPET+sparse']=R/'c3/results'/f'{i:02d}/{es}_QPET-original-scalar/signed_sparse/selected.bin';saved={k:p.read_bytes() for k,p in paths.items()}
   for rep in range(3):
    for method in methods[rep:]+methods[:rep]:
     rec=dict(record=i,policy=es,repeat=rep,method=method,n=len(t),saved_bytes=len(saved[method]),saved_sha256=sha(saved[method]));
     try:
      with tempfile.TemporaryDirectory(dir=R) as d:
       p=Path(d);start=time.perf_counter_ns();b=make_gtr(m,t,x,E,saved[method],method=='Full') if method in ('GTR','Full') else make_zfp(m,t,x,E,saved[method]) if method=='ZFP' else make_qpet(m,t,x,E,saved[method],p);rec['issue_ms']=(time.perf_counter_ns()-start)/1e6;rec['issued_bytes']=len(b);rec['byte_identical']=b==saved[method];assert rec['byte_identical'],'fresh archive differs from locked product'
       start=time.perf_counter_ns();h,tt,y=decode_gtr(b) if method in ('GTR','Full') else read_archive(b)[:3] if method=='ZFP' else decode_archive(b,p/'readback')[:3];rec['retrieve_ms']=(time.perf_counter_ns()-start)/1e6;start=time.perf_counter_ns();rec.update(common(t,x,tt,y,E));rec['verify_ms']=(time.perf_counter_ns()-start)/1e6;rec['status']='PASS'
     except Exception as e:rec.update(status='HOLD',error=repr(e),trace=traceback.format_exc())
     with out.open('a') as f:f.write(json.dumps(rec)+'\n')
     print(i,es,rep,method,rec['status'],rec.get('issue_ms'),rec.get('error',''),flush=True)
if __name__=='__main__':main()
