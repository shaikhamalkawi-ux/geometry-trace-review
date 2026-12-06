"""Bounded record-0 feasibility; no native global QoI or superiority claim."""
from pathlib import Path
import sys,os,json,csv,math,struct,gzip,lzma,hashlib,subprocess,zipfile,io,shutil,time,traceback
from fractions import Fraction as F
import numpy as np,blosc2
ROOT=Path(__file__).resolve().parent
# Dependencies can be pointed at separately recovered locked original artifacts.
WORK=Path(os.environ.get('C2_WORK',str(ROOT.parent)));CORE=WORK/'darus';OUT=ROOT/'results';OUT.mkdir(exist_ok=True)
SG_TARGET=Path(os.environ.get('SG_TARGET',str(WORK/'sg_target')));HPEZ=Path(os.environ.get('HPEZ','/tmp/56h4_c1_v3/qpet_build/test/hpez'));R44=Path(os.environ.get('R44_ZIP','/mnt/data/56H4_GTR_R44_Verification_EXTENSION.zip'))
sys.path.insert(0,str(CORE/'code'))
from extract import extract
from independent_verify import points,signed_area
from pair_gtr import position_int,prefix,interval
sha=lambda b:hashlib.sha256(b).hexdigest()
js=lambda v:json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
write=lambda p,v:p.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n')
M=json.loads((CORE/'results/source_admission.json').read_text())[0];raw=(CORE/'inputs'/M['name']).read_bytes();assert M['record_id']==0 and sha(raw)==M['sha256'] and hashlib.md5(raw).hexdigest()==M['publisher_md5'];t,x,meta=extract(raw);assert all(meta[k]==M[k] for k in ('time_sha256','position_sha256','rows','axis_index','channel_indices'));n=len(x);assert n==44076
D,X=points(x);S=1<<D;W=[(0,n-1)]+[(i*(n-1)//10,(i+1)*(n-1)//10) for i in range(10)];A=[signed_area(X[l:r+1]) for l,r in W];assert A[0]!=0;gaps=[a-b for a,b in X];R=max(gaps)-min(gaps);G=F(R,100*S);Q=1<<60
L=[]
for l,r in W:
 p=X[l:r+1];k=len(p);L.append(sum(abs(p[(i+1)%k][0]-p[(i-1)%k][0])+abs(p[(i+1)%k][1]-p[(i-1)%k][1]) for i in range(k)))
# second arithmetic independently checks signed area / dyadic conversion
D2,X2=position_int(x);P2=prefix(X2);assert D==D2 and X==X2 and A==[interval(X2,P2,l,r) for l,r in W]
def caps(E):
 k0=int(min(E,G/2)*Q); assert k0>=0
 cc=[]
 for (l,r),a,ll in zip(W,A,L):
  k=r-l+1;lo,hi=0,k0
  def ok(j):return 20*(j*ll*Q*S+2*k*j*j*S*S)<=abs(a)*Q*Q
  while lo<hi:
   j=(lo+hi+1)//2
   if ok(j):lo=j
   else:hi=j-1
  assert ok(lo) and (lo==k0 or not ok(lo+1));cc.append(lo)
 c=np.full(n,k0,dtype=np.int64)
 for (l,r),j in zip(W,cc):c[l:r+1]=np.minimum(c[l:r+1],j)
 return k0,cc,c

def audit(y,E,caps_int=None):
 assert y.shape==x.shape and y.dtype==np.dtype('float64') and np.isfinite(y).all()
 dy,Y=points(y);d=max(D,dy);sx=1<<(d-D);sy=1<<(d-dy);den=1<<d
 # Recompute with both original prefix shoelace and independent translated trapezoids.
 d2,Y2=position_int(y);assert dy==d2 and Y2==Y;P=prefix(Y2)
 errs=[max(abs(a*sx-c*sy),abs(b*sx-e*sy)) for (a,b),(c,e) in zip(X,Y)]
 ge=[abs((a-b)*sx-(c-e)*sy) for (a,b),(c,e) in zip(X,Y)];ga=[(a-b)*sx for a,b in X];gb=[(a-b)*sy for a,b in Y];w=[]
 for (l,r),aa in zip(W,A):
  b=signed_area(Y[l:r+1]);assert b==interval(Y2,P,l,r)
  a=aa*sx*sx;b*=sy*sy
  ok=20*abs(a-b)<=abs(a) and (not a or a*b>0)
  w.append([l,r,str(a),str(b),bool(ok)])
 ar=[max(map(abs,ga[l:r+1])) for l,r in W[1:]];br=[max(map(abs,gb[l:r+1])) for l,r in W[1:]];i=max(range(10),key=ar.__getitem__);j=max(range(10),key=br.__getitem__);order=sorted(br,reverse=True)
 pp=max(errs)*E.denominator<=E.numerator*den;gp=100*max(ge)<=R*sx;margin=bool(gp and 100*(order[0]-order[1])>2*R*sx);assert not margin or i==j
 result=dict(scale=d,peak=str(max(errs)),gap_error=str(max(ge)),gap_range=str(R*sx),peak_pass=bool(pp),gap_pass=bool(gp),windows=w,source_max=list(map(str,ar)),restored_max=list(map(str,br)),winner=i,restored_winner=j,margin=margin)
 result['pass']=bool(pp and gp and all(v[-1] for v in w));
 if caps_int is not None:result['sufficient_pointwise_cap_violations']=sum(e*Q>int(c)*den for e,c in zip(errs,caps_int))
 return result

def plane(t):
 u=np.ascontiguousarray(t,dtype='<f8').view('<u8');v=u.copy();v[1:]=u[1:]^u[:-1];return v.view('u1').reshape(-1,8).T.copy().tobytes()
def unplane(b):return np.bitwise_xor.accumulate(np.frombuffer(b,'u1').reshape(8,n).T.copy().view('<u8').ravel()).view('<f8')
def wrap(b):return {'gzip':gzip.compress(b,9,mtime=0),'xz':lzma.compress(b,preset=1)}
def unpack(b):return gzip.decompress(b) if b[:2]==b'\x1f\x8b' else lzma.decompress(b)
def zfp_enc(v,e):
 z=np.pad(np.ascontiguousarray(v),(0,(-n)%1024),mode='edge');a=blosc2.asarray(z,chunks=(1024,),blocks=(256,),cparams=dict(codec=blosc2.Codec.ZFP_ACC,codec_meta=e&255,clevel=5,nthreads=1,filters=[blosc2.Filter.NOFILTER]*6));assert a.schunk.cparams.codec==blosc2.Codec.ZFP_ACC;return a.to_cframe()
def zfp_dec(fs):return np.column_stack([blosc2.ndarray_from_cframe(f,copy=True)[:n] for f in fs]).astype('<f8')
def sg_call(mode,p):
 p.mkdir(exist_ok=True,parents=True);code="import sys,runpy;sys.path.insert(0,sys.argv[1]);script=sys.argv[2];sys.argv=sys.argv[2:];runpy.run_path(script,run_name='__main__')"
 with (p/f'sg_{mode}.log').open('w') as f:subprocess.run([sys.executable,'-I','-S','-c',code,str(SG_TARGET),str(ROOT/'sg_adapter.py'),mode,str(p)],stdout=f,stderr=subprocess.STDOUT,check=True,timeout=90)
 return np.load(p/'decoded.npy',allow_pickle=False)
def qpet_dec(fs,p):
 p.mkdir(exist_ok=True,parents=True);out=[]
 for j,f in enumerate(fs):
  c=p/f'{j}.qoz';c.write_bytes(f);d=p/f'{j}.f32';cmd=[str(HPEZ),'-f','-x',str(d),'-s',str(c),'-1',str(n)]
  with (p/f'{j}_fresh.log').open('w') as lf:lf.write(json.dumps(cmd)+'\n');lf.flush();subprocess.run(cmd,stdout=lf,stderr=subprocess.STDOUT,check=True,timeout=60)
  y=np.fromfile(d,dtype='<f4');assert y.shape==(n,) and np.isfinite(y).all();out.append(y.astype('<f8'))
 return np.column_stack(out)
# Preserve all exact artifacts. Each selected archive is decoded in a fresh process for SG/QPET.
SOURCE={k:M[k] for k in ('source','sha256','publisher_md5','axis_index','position_sha256','time_sha256')}
rows=[]
def archive(name,E,fs,y,base,conf,cert,correction=None,caps_int=None):
 p=OUT/name;p.mkdir(exist_ok=True);candidates={}
 if correction is None:modes={'none':(b'',b'')};ctype=None
 else:
  c=np.ascontiguousarray(correction);ctype=c.dtype.str;u=c.view('<u8').ravel();mask=u!=0
  modes={'dense':(b'',u.tobytes()),'sparse':(np.packbits(mask,bitorder='little').tobytes(),u[mask].tobytes())}
 for mode,(mask,cb) in modes.items():
  h=dict(format='R74-C2-dense-adapter-v1',source=SOURCE,n=n,peak_m=E,eta='0.05',absolute_twice_area='0',gap='source range/100',scope=['x_meas_motor','x_meas_table'],units=['m','m'],base=base,config=conf,correction_mode=mode,correction_dtype=ctype,certificate=cert)
  hh=js(h);payload=struct.pack('<IIIII',len(hh),len(fs[0]),len(fs[1]),len(mask),len(cb))+hh+plane(t)+b''.join(fs)+mask+cb
  for kind,b in wrap(payload).items():candidates[(mode,kind)]=b
 mode,kind=min(candidates,key=lambda k:(len(candidates[k]),k));blob=candidates[(mode,kind)];(p/'selected.bin').write_bytes(blob)
 data=unpack(blob);hl,l0,l1,ml,cl=struct.unpack('<IIIII',data[:20]);h=json.loads(data[20:20+hl]);off=20+hl;tt=unplane(data[off:off+8*n]);off+=8*n;ff=[data[off:off+l0],data[off+l0:off+l0+l1]];off+=l0+l1;mb=data[off:off+ml];off+=ml;cb=data[off:off+cl];assert off+cl==len(data) and h['certificate']==cert and np.array_equal(tt.view('<u8'),t.view('<u8'))
 if base=='ZFP':yy=zfp_dec(ff)
 else:yy=qpet_dec(ff,p/'archive_decode')
 if mode!='none':
  if mode=='dense':c=np.frombuffer(cb,'<u8').copy()
  else:
   mask=np.unpackbits(np.frombuffer(mb,'u1'),bitorder='little')[:n*2].astype(bool);c=np.zeros(n*2,dtype='<u8');c[mask]=np.frombuffer(cb,'<u8')
  c=c.view(np.dtype(h['correction_dtype'])).reshape(n,2);assert c.tobytes()==correction.tobytes();r=p/'archive_decode';r.mkdir(exist_ok=True);np.save(r/'approximation.npy',yy,allow_pickle=False);np.save(r/'correction.npy',c,allow_pickle=False);yy=sg_call('decode',r)
 assert y.tobytes()==yy.tobytes() and audit(yy,F(E),caps_int)==cert
 write(p/'certificate.json',cert)
 return dict(id=name,policy_m=E,base=base,status='PASS' if cert['pass'] else 'FAIL_EXPORT',pointwise=cert['peak_pass'],gap=cert['gap_pass'],area_pass=sum(w[-1] for w in cert['windows']),winner_correct=cert['winner']==cert['restored_winner'],strict_margin=cert['margin'],max_coordinate_m=float(F(int(cert['peak']),1<<cert['scale'])),max_gap_m=float(F(int(cert['gap_error']),1<<cert['scale'])),max_area_relative=max(float(F(abs(int(w[2])-int(w[3])),abs(int(w[2])))) if int(w[2]) else (0 if int(w[3])==0 else 1e300) for w in cert['windows']),proxy_cap_violations=cert.get('sufficient_pointwise_cap_violations'),complete_bytes=len(blob),wrapper=kind,correction_encoding=mode,correction_bytes=0 if correction is None else len(modes[mode][0])+len(modes[mode][1]),base_stream_bytes=sum(map(len,fs)),sha256=sha(blob),all_wrapper_bytes={f'{m}_{w}':len(v) for (m,w),v in candidates.items()},archive_readback='PASS')

def fail(name,E,base,err):
 rows.append(dict(id=name,policy_m=E,base=base,status='HOLD_EXECUTION',error=repr(err)));p=OUT/name;p.mkdir(exist_ok=True);(p/'error.txt').write_text(traceback.format_exc())
def flush():write(OUT/'candidates.json',rows)
# R44 frozen selected byte records, verify bytes/hashes and copy only selected rows' metadata.
r44=zipfile.ZipFile(R44);assert r44.testzip() is None
manifest={line.split(None,1)[1]:line.split(None,1)[0] for line in r44.read('SHA256SUMS.txt').decode().splitlines()};assert sha(r44.read('results/selected.csv'))==manifest['results/selected.csv'];assert sha(r44.read('results/independent_selected.csv'))==manifest['results/independent_selected.csv']
prior=[];ind={r['archive']:r for r in csv.DictReader(io.StringIO(r44.read('results/independent_selected.csv').decode()))}
for r in csv.DictReader(io.StringIO(r44.read('results/selected.csv').decode())):
 if r['record']=='0' and r['selection'] in ('gtr','any','full'):
  b=r44.read('results/archives/'+r['archive']);assert len(b)==int(r['bytes']) and sha(b)==r['sha256'] and sha(b)==manifest['results/archives/'+r['archive']] and ind[r['archive']]['status']=='PASS';prior.append(r)
write(OUT/'locked_R44_reference.json',prior)
# Source-level proxy sanity: test inequality independently on exact integer synthetic closed polygons and perturbations.
import random
rng=random.Random(7402);nt=0
for k in [2,3,5,11,41]:
 for it in range(100):
  ps=[(rng.randrange(-80,81),rng.randrange(-80,81)) for _ in range(k)];d=rng.randrange(0,9);es=[(rng.randrange(-d,d+1),rng.randrange(-d,d+1)) for _ in range(k)];qs=[(a+c,b+e) for (a,b),(c,e) in zip(ps,es)]
  cross=lambda a,b:a[0]*b[1]-a[1]*b[0]
  ll=sum(abs(ps[(i+1)%k][0]-ps[(i-1)%k][0])+abs(ps[(i+1)%k][1]-ps[(i-1)%k][1]) for i in range(k));df=signed_area(qs)-signed_area(ps);exact=sum(cross(es[i],(ps[(i+1)%k][0]-ps[(i-1)%k][0],ps[(i+1)%k][1]-ps[(i-1)%k][1]))+cross(es[i],es[(i+1)%k]) for i in range(k));assert df==exact and abs(df)<=d*ll+2*k*d*d;nt+=1
write(OUT/'mathematical_behavior.json',dict(exact_integer_cases=nt,seed=7402,passed=nt,claim='Algebraic identity and sufficient bound, not optimality or new theorem'))
config=ROOT/'qpet_identity.config';config.write_text('[QoISettings]\nqoi = 14\nqoi_string = x\nqoiRegionMode = 0\n')
x32=x.astype('<f4');conv=[max(abs(F.from_float(float(v))-F.from_float(float(w))) for v,w in zip(x[:,j],x32[:,j])) for j in range(2)]
write(OUT/'source_lock.json',dict(registry=M,source_archive='R42 replay A',gap_bound=str(G),rows=n,source_ranges=x.min(0).tolist()+x.max(0).tolist(),f32_conversion_max_exact=list(map(str,conv)),f32_conversion_max_m=list(map(float,conv)),python=sys.version,numpy=np.__version__,blosc2=blosc2.__version__,hpez_sha256=sha(HPEZ.read_bytes()),protocol_sha256=sha((ROOT/'PROTOCOL_C2.md').read_bytes())))
for E in ['0.000005','0.000020']:
 Efrac=F(E);cap,cc,c=caps(Efrac);print('POLICY',E,'cap',cap/Q,'area caps',min(cc)/Q,max(cc)/Q,flush=True);label='5um' if E=='0.000005' else '20um';C=F(cap,Q);uniform=F(min(cc),Q)
 write(OUT/f'{label}_caps.json',dict(policy=E,scale_pow2=60,gap_cap_int=cap,gap_cap_m=float(C),area_min_cap_m=float(uniform),windows=[dict(first=l,last=r,twice_area_exact=str(F(a,S*S)),L_exact=str(F(ll,S)),cap_int=j,cap_m=j/Q) for (l,r),a,ll,j in zip(W,A,L,cc)],qpet_uniform_area_proxy_admissible=all(v<uniform for v in conv),qpet_uniform_area_proxy_reason='conservative sufficient uniform cap minus max conversion error; not impossibility of a different representation'))
 # Identical base per policy, no re-tuning.
 b=math.floor(math.log10(float(Efrac)));fs=[zfp_enc(x[:,j],b) for j in range(2)];a=zfp_dec(fs);base_conf=dict(blosc2=blosc2.__version__,codec='ZFP_ACC',exponents=[b,b],chunks=1024,blocks=256,threads=1,filters='NOFILTER',padding='edge');name=f'{label}_coarse_zfp';cert=audit(a,Efrac)
 try:rows.append(archive(name,E,fs,a,'ZFP',base_conf,cert))
 except Exception as e:fail(name,E,'ZFP',e)
 flush()
 for mode,cv in [('gap_only',np.full(n,cap,dtype=np.int64)),('area_sufficient',c)]:
  name=f'{label}_safeguards_{mode}';p=OUT/name/'encode';p.mkdir(parents=True,exist_ok=True)
  try:
   d=np.asarray(cv,dtype=np.float64)/Q;assert all(F.from_float(float(v))==F(int(u),Q) for v,u in zip(d,cv));np.save(p/'source.npy',x,allow_pickle=False);np.save(p/'approximation.npy',a,allow_pickle=False);np.save(p/'caps.npy',d[:,None],allow_pickle=False);y=sg_call('encode',p);corr=np.load(p/'correction.npy',allow_pickle=False);cert=audit(y,Efrac,cv);conf=dict(**base_conf,safeguards='Zenodo:23776642',archive_release='1.0.0rc1.post1',package_version='1.0.0rc1',safeguard={'kind':'eb','type':'abs','eb':'eb'},proxy=mode,gap_cap_int=cap,cap_scale_pow2=60,window_caps_int=cc if mode=='area_sufficient' else None,windows=W);r=archive(name,E,fs,y,'ZFP',conf,cert,corr,cv);r['algorithm']='original Safeguards core + declared pointwise proxy';r['proxy']=mode;rows.append(r);print(name,r['status'],r['area_pass'],r['complete_bytes'],flush=True)
   # Source and approximation can be recovered from locked source and streams, avoid duplicating them in final package.
   (p/'source.npy').unlink();(p/'approximation.npy').unlink()
  except Exception as e:fail(name,E,'ZFP+Safeguards',e);print(name,'HOLD',repr(e),flush=True)
  flush()
 for level in [0,3]:
  name=f'{label}_qpet_identity_q{level}';p=OUT/name/'encode';p.mkdir(parents=True,exist_ok=True);qfs=[];comb=[];tt=[]
  try:
   for j in range(2):
    budget=F(int((C-conv[j])*Q),Q);assert budget>0 and budget+conv[j]<=C
    arg=repr(float(budget));assert F.from_float(float(arg))==budget;tt.append(str(budget));inp=p/f'{j}_input.f32';x32[:,j].tofile(inp);out=p/f'{j}.qoz';d=p/f'{j}_combined.f32';cmd=[str(HPEZ),'-f','-q',str(level),'-i',str(inp),'-z',str(out),'-o',str(d),'-1',str(n),'-M','ABS',arg,'-a','-m','ABS','-e',arg,'-c',str(config)]
    with (p/f'{j}_encode.log').open('w') as lf:lf.write(json.dumps(cmd)+'\n');lf.flush();subprocess.run(cmd,stdout=lf,stderr=subprocess.STDOUT,check=True,timeout=60)
    assert out.exists() and out.stat().st_size>0,'no actual compressed stream';qfs.append(out.read_bytes());v=np.fromfile(d,'<f4');assert len(v)==n and np.isfinite(v).all();comb.append(v.astype('<f8'))
   y=qpet_dec(qfs,OUT/name/'initial_decode');cert=audit(y,Efrac,np.full(n,cap,dtype=np.int64));ccomb=audit(np.column_stack(comb),Efrac,np.full(n,cap,dtype=np.int64));write(OUT/name/'combined_certificate.json',ccomb);conf=dict(qpet_commit='5d17cb1647caf001bd7355c617856c72c4b6475e',level=level,dtype='float32',dimension=[n],qoi='x',qoi_id=14,pointwise_and_qoi_abs_bounds_exact=tt,proxy='gap_only',gap_cap_int=cap,scale_pow2=60,f32_conversion_max_exact=list(map(str,conv)));r=archive(name,E,qfs,y,'QPET-original-scalar',conf,cert,caps_int=np.full(n,cap,dtype=np.int64));r['algorithm']='original scalar QPET symbolic identity';r['proxy']='gap_only';r['combined_matches_fresh']=np.column_stack(comb).tobytes()==y.tobytes();r['combined_export_pass']=ccomb['pass'];rows.append(r);print(name,r['status'],r['area_pass'],r['complete_bytes'],flush=True)
  except Exception as e:fail(name,E,'QPET-original-scalar',e);print(name,'HOLD',repr(e),flush=True)
  flush()
 # Explicit non-admission of stricter mapping if the uniform cap cannot be apportioned.
 name=f'{label}_qpet_area_sufficient_uniform';rows.append(dict(id=name,policy_m=E,base='QPET-original-scalar',status='HOLD_PROXY_CONVERSION' if not all(v<uniform for v in conv) else 'NOT_EXECUTED',reason='uniform sufficient bound less than at least one channel maximum binary32 rounding residual; not a lower bound on every possible adapter',uniform_area_cap_m=float(uniform),max_f32_conversion_m=max(map(float,conv))));flush()
fields=list(dict.fromkeys(k for r in rows for k in r));f=(OUT/'candidates.csv').open('w',newline='');w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows);f.close()
write(OUT/'QA.json',dict(source_hashes='PASS',source_rows=n,source_records=1,policies=2,mathematical_integer_cases=nt,attempted_candidates=sum(r['status']!='HOLD_PROXY_CONVERSION' for r in rows),output_verified=sum(r.get('archive_readback')=='PASS' for r in rows),passes=sum(r['status']=='PASS' for r in rows),negative_outputs=sum(r['status']=='FAIL_EXPORT' for r in rows),execution_holds=sum(r['status']=='HOLD_EXECUTION' for r in rows),proxy_holds=sum(r['status']=='HOLD_PROXY_CONVERSION' for r in rows),scope='one preselected record; declared pointwise proxies only; not native signed-area comparator, no manuscript changes'))
print('COMPLETE', (OUT/'QA.json').read_text(),flush=True)
