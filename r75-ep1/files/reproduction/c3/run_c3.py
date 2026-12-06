"""R74-C3 private: actual archived competitors, two declared external adapters."""
import os,sys,json,math,hashlib,zipfile,io,csv,gzip,lzma,struct,subprocess,traceback,time
from pathlib import Path
from fractions import Fraction as F
from concurrent.futures import ProcessPoolExecutor,as_completed
import numpy as np,blosc2
from c3_math import caps_contract,sparse_restore,math_test,Q,K
ROOT=Path(__file__).resolve().parent;WORK=Path(os.environ.get('C3_WORK',str(ROOT.parent)));CORE=WORK/'darus';OUT=ROOT/'results';OUT.mkdir(exist_ok=True)
TARGET=Path(os.environ.get('SG_TARGET','/tmp/56h4_c2/sg_target'));HPEZ=Path(os.environ.get('HPEZ','/tmp/56h4_c1_v3/qpet_build/test/hpez'));C2=Path(os.environ.get('C2_ZIP','/mnt/data/56H4_R74_C2_Actual_Comparator_Record0_Feasibility_PRIVATE.zip'));R44=Path(os.environ.get('R44_ZIP','/mnt/data/56H4_GTR_R44_Verification_EXTENSION.zip'))
sys.path.insert(0,str(CORE/'code'));from extract import extract;from independent_verify import points,signed_area
from r44_benchmark_frozen import Audit,enc,plane,unplane,wrap,unpack
sha=lambda b:hashlib.sha256(b).hexdigest();js=lambda v:json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode();write=lambda p,v:p.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n')

def cap_violations(X,D,y,cv):
 dy,Y=points(y);d=max(D,dy);sx=1<<(d-D);sy=1<<(d-dy);den=1<<d
 return sum(abs(a*sx-b*sy)*Q>int(c)*den for p,q,cc in zip(X,Y,cv) for a,b,c in zip(p,q,cc))

def call(cmd,log,timeout=120):
 with log.open('w') as f:f.write(json.dumps(list(map(str,cmd)))+'\n');f.flush();subprocess.run(list(map(str,cmd)),stdout=f,stderr=subprocess.STDOUT,check=True,timeout=timeout)
def decode_base(fs,base,n,p):
 if base=='ZFP':return np.column_stack([blosc2.ndarray_from_cframe(f,copy=True)[:n] for f in fs]).astype('<f8')
 p.mkdir(exist_ok=True,parents=True);vs=[]
 for j,f in enumerate(fs):
  cp=p/f'{j}.qoz';dp=p/f'{j}.f32';cp.write_bytes(f);call([HPEZ,'-f','-x',dp,'-s',cp,'-1',n],p/f'decode{j}.log');v=np.fromfile(dp,'<f4');assert len(v)==n and np.isfinite(v).all();vs.append(v.astype('<f8'));cp.unlink();dp.unlink()
 return np.column_stack(vs)
def sg_call(x,a,caps,p,correction=None):
 p.mkdir(exist_ok=True,parents=True);np.save(p/'approx.npy',a,allow_pickle=False);mode='decode' if correction is not None else 'encode'
 if correction is None:
  np.save(p/'source.npy',x,allow_pickle=False);d=np.asarray(caps,dtype=np.float64)/Q;assert np.array_equal((d*Q).astype('<i8'),caps);np.save(p/'caps.npy',d,allow_pickle=False)
 else:np.save(p/'correction.npy',correction,allow_pickle=False)
 code="import sys,runpy;sys.path.insert(0,sys.argv[1]);script=sys.argv[2];sys.argv=sys.argv[2:];runpy.run_path(script,run_name='__main__')";call([sys.executable,'-I','-S','-c',code,TARGET,ROOT/'sg_component.py',mode,p],p/'sg.log')
 c=np.load(p/'correction.npy',allow_pickle=False);y=np.load(p/'decoded.npy',allow_pickle=False);assert c.shape==a.shape and c.dtype.itemsize==8 and y.shape==a.shape and y.dtype==a.dtype and np.isfinite(y).all()
 for f in p.glob('*.npy'):f.unlink()
 return c,y

def read_c2(label,base,gap=False):
 with zipfile.ZipFile(C2) as z:
  name=f'{label}_safeguards_gap_only' if gap else (f'{label}_coarse_zfp' if base=='ZFP' else f'{label}_qpet_identity_q0');nms=[n for n in z.namelist() if n.endswith(f'results/{name}/selected.bin')];assert len(nms)==1;blob=z.read(nms[0]);a=unpack(blob);hl,l0,l1,ml,cl=struct.unpack('<IIIII',a[:20]);h=json.loads(a[20:20+hl]);n=h['n'];off=20+hl+8*n;fs=[a[off:off+l0],a[off+l0:off+l0+l1]];off+=l0+l1;mb=a[off:off+ml];off+=ml;cb=a[off:off+cl];assert off+cl==len(a)
  if gap:
   if h['correction_mode']=='dense':c=np.frombuffer(cb,'<u8').copy()
   else:
    mask=np.unpackbits(np.frombuffer(mb,'u1'),bitorder='little')[:2*n].astype(bool);c=np.zeros(n*2,dtype='<u8');c[mask]=np.frombuffer(cb,'<u8')
   return fs,h['config'],sha(blob),c.view(np.dtype(h['correction_dtype'])).reshape(n,2)
  return fs,h['config'],sha(blob)
def base_gen(m,t,x,A,es,base,p):
 E=F(es);label='5um' if E==F('0.000005') else '20um';n=len(x);idx=m['record_id'];p.mkdir(parents=True,exist_ok=True)
 if idx==0:
  fs,conf,dig=read_c2(label,base);conf=dict(conf,reused_C2_archive_sha256=dig);return fs,decode_base(fs,base,n,p),conf
 if base=='ZFP':
  b=math.floor(math.log10(float(E)));fs=[enc(x[:,j],b) for j in range(2)];return fs,decode_base(fs,base,n,p),dict(exponents=[b,b],blosc2=blosc2.__version__,codec='ZFP_ACC',chunks=1024,blocks=256,threads=1,filters='NOFILTER',padding='edge')
 cap=F(int(min(E,F(A.R,200*(1<<A.dx)))*Q),Q);x32=x.astype('<f4');conv=[max(abs(F.from_float(float(a))-F.from_float(float(b))) for a,b in zip(x[:,j],x32[:,j])) for j in range(2)];bud=[F(int((cap-e)*Q),Q) for e in conv];assert all(e>0 and e+f<=cap for e,f in zip(bud,conv)),f'HOLD_PROXY_CONVERSION {list(map(str,bud))}'
 fs=[];cfg=ROOT/'qpet_identity.config'
 for j in range(2):
  inp=p/f'{j}_in.f32';x32[:,j].tofile(inp);out=p/f'{j}.qoz';dc=p/f'{j}_combined.f32';arg=repr(float(bud[j]));assert F.from_float(float(arg))==bud[j];call([HPEZ,'-f','-q',0,'-i',inp,'-z',out,'-o',dc,'-1',n,'-M','ABS',arg,'-a','-m','ABS','-e',arg,'-c',cfg],p/f'encode{j}.log');assert out.stat().st_size>0;fs.append(out.read_bytes());inp.unlink();dc.unlink();out.unlink()
 return fs,decode_base(fs,base,n,p),dict(qpet_commit='5d17cb1647caf001bd7355c617856c72c4b6475e',level=0,qoi='x',qoi_id=14,dtype='float32',dims=[n],bounds_exact=list(map(str,bud)),conversion_exact=list(map(str,conv)))

def decode_archive(blob,p):
 data=unpack(blob);hl,l0,l1,ml,cl,pl,rl=struct.unpack('<7I',data[:28]);h=json.loads(data[28:28+hl]);n=h['n'];o=28+hl;t=unplane(data[o:o+8*n],n);o+=8*n;fs=[data[o:o+l0],data[o+l0:o+l0+l1]];o+=l0+l1;mb=data[o:o+ml];o+=ml;cb=data[o:o+cl];o+=cl;pm=data[o:o+pl];o+=pl;rb=data[o:o+rl];assert o+rl==len(data)
 a=decode_base(fs,h['base'],n,p/'native');mode=h['correction_mode']
 if mode=='dense':c=np.frombuffer(cb,'<u8').copy()
 elif mode=='sparse':
  m=np.unpackbits(np.frombuffer(mb,'u1'),bitorder='little')[:n*2].astype(bool);c=np.zeros(n*2,dtype='<u8');c[m]=np.frombuffer(cb,'<u8')
 else:assert mode=='none' and not cb and not mb;c=np.zeros(n*2,dtype='<u8')
 c=c.view(np.dtype(h['correction_dtype'])).reshape(n,2)
 if mode=='none':y=a.copy()
 else:_,y=sg_call(None,a,None,p/'sg',c)
 if pl:
  mask=np.unpackbits(np.frombuffer(pm,'u1'),bitorder='little')[:n].astype(bool);assert len(rb)==16*int(mask.sum());y[mask]=np.frombuffer(rb,'<f8').reshape(-1,2)
 else:assert not rb
 return h,t,y,c

def pack_candidate(m,t,x,A,es,base,fs,conf,adapter,correction,y,cert,p,capinfo,patch=None):
 p.mkdir(exist_ok=True,parents=True);u=np.ascontiguousarray(correction).view('<u8').ravel();mask=u!=0;mods={'dense':(b'',u.tobytes()),'sparse':(np.packbits(mask,bitorder='little').tobytes(),u[mask].tobytes())} if mask.any() else {'none':(b'',b'')};patch=np.zeros(len(x),bool) if patch is None else patch;pm=np.packbits(patch,bitorder='little').tobytes() if patch.any() else b'';rb=np.ascontiguousarray(x[patch],dtype='<f8').tobytes();opts=[]
 for mode,(mb,cb) in mods.items():
  h=dict(format='R74-C3-dense-adapter-v1',source={k:m[k] for k in ('source','sha256','publisher_md5','axis_index','position_sha256','time_sha256')},n=len(x),peak_m=es,eta='0.05',absolute_twice_area='0',gap='source range/100',scope=['x_meas_motor','x_meas_table'],units=['m','m'],base=base,config=conf,adapter=adapter,safeguards='Zenodo:23776642/1.0.0rc1.post1',correction_mode=mode,correction_dtype=correction.dtype.str,patch_rows=int(patch.sum()),certificate=cert,cap_recipe=capinfo)
  hh=js(h);b=struct.pack('<7I',len(hh),len(fs[0]),len(fs[1]),len(mb),len(cb),len(pm),len(rb))+hh+plane(t)+b''.join(fs)+mb+cb+pm+rb
  for wrapper,blob in wrap(b):opts.append((len(blob),mode,wrapper,blob,len(mb)+len(cb)))
 size,mode,wrapper,blob,cs=min(opts,key=lambda a:a[:3]);(p/'selected.bin').write_bytes(blob);h,tt,yy,c=decode_archive(blob,p/'readback');assert tt.tobytes()==t.tobytes() and yy.tobytes()==y.tobytes() and c.tobytes()==correction.tobytes();assert A.check(yy)[0]==cert;write(p/'certificate.json',cert)
 return dict(record=m['record_id'],policy=es,base=base,adapter=adapter,status='PASS' if cert['pass'] else 'FAIL_EXPORT',complete_bytes=size,base_bytes=sum(map(len,fs)),correction_bytes=cs,patch_bytes=len(pm)+len(rb),patch_rows=int(patch.sum()),area_pass=sum(w[-1] for w in cert['windows']),peak_pass=cert['peak_pass'],gap_pass=cert['gap_pass'],winner_correct=cert['winner']==cert['restored_winner'],strict_margin=cert['margin'],sha256=sha(blob),wrapper=wrapper,encoding=mode,all_options={f'{mo}_{w}':sz for sz,mo,w,_,_ in opts},decode='PASS',path=str(p.relative_to(OUT)))

def work(m):
 raw=(CORE/'inputs'/m['name']).read_bytes();assert sha(raw)==m['sha256'] and hashlib.md5(raw).hexdigest()==m['publisher_md5'];t,x,meta=extract(raw);assert all(meta[k]==m[k] for k in ['time_sha256','position_sha256','rows','axis_index','channel_indices']);D,X=points(x);idx=m['record_id'];rows=[];P=OUT/f'{idx:02d}';P.mkdir(exist_ok=True);cache={}
 for es in ['0.000005','0.000020']:
  E=F(es);A=Audit(x,es);assert D==A.dx and X==A.X and [signed_area(X[l:r+1]) for l,r in A.Wall]==A.refs;cap=int(min(E,F(A.R,200*(1<<D)))*Q);label='5um' if E==F('0.000005') else '20um'
  for base in ['ZFP','QPET-original-scalar']:
   parent=P/(es+'_'+base);parent.mkdir(exist_ok=True);key=(base,cap if base!='ZFP' else es)
   try:
    if key not in cache:cache[key]=base_gen(m,t,x,A,es,base,parent/'base')
    fs,a,conf=cache[key];basecert=A.check(a)[0];write(parent/'base_certificate.json',basecert);conf=dict(conf,base_sha256=list(map(sha,fs)))
   except Exception as e:
    (parent/'base_error.txt').write_text(traceback.format_exc());print(idx,es,base,'HOLD',repr(e),flush=True)
    for adapter in ['component_caps','signed_sparse']:rows.append(dict(record=idx,policy=es,base=base,adapter=adapter,status='HOLD_BASE',error=repr(e)))
    write(P/'rows.json',rows);continue
   try:
    dy,Y=points(a);c0,cv,ca=caps_contract(X,D,A.Wall,A.refs,A.R,E,Y,dy);assert c0==cap;cv=np.asarray(cv,dtype='<i8');ca.update(caps_sha256=sha(cv.tobytes()),min_cap_int=int(cv.min()),max_cap_int=int(cv.max()));pp=parent/'component_caps';pp.mkdir(exist_ok=True);write(pp/'cap_audit.json',ca);c,y=sg_call(x,a,cv,pp/'encode');cert=A.check(y)[0];v=cap_violations(X,D,y,cv);r=pack_candidate(m,t,x,A,es,base,fs,conf,'component_caps',c,y,cert,pp,dict(grid_pow2=60,lambda_grid=K,cap_digest=ca['caps_sha256'],c0_int=cap));r['cap_violations']=v;r['changed_values']=int(np.count_nonzero(y!=a));r['status']='FAIL_CAP' if v else r['status'];rows.append(r);print(idx,es,base,'caps',r['status'],r['complete_bytes'],flush=True)
   except Exception as e:
    (parent/'component_error.txt').write_text(traceback.format_exc());rows.append(dict(record=idx,policy=es,base=base,adapter='component_caps',status='HOLD_EXECUTION',error=repr(e)));print(idx,es,base,'caps HOLD',repr(e),flush=True)
   try:
    pp=parent/'signed_sparse';pp.mkdir(exist_ok=True);cv=np.full(x.shape,cap,dtype='<i8');gc_src=None
    if idx==0 and base=='ZFP':
     gs,_,gc_src,cc=read_c2(label,base,gap=True);assert gs==fs;c,y=sg_call(None,a,None,pp/'gap_reuse',cc)
    else:c,y=sg_call(x,a,cv,pp/'gap_encode')
    gc=A.check(y)[0];write(pp/'gap_only_certificate.json',gc);assert gc['peak_pass'] and gc['gap_pass'] and cap_violations(X,D,y,cv)==0,'gap-only precondition failed';dy,Y=points(y);dd=max(D,dy);sx=1<<(dd-D);sy=1<<(dd-dy);XX=[(a*sx,b*sx) for a,b in X];YY=[(a*sy,b*sy) for a,b in Y];refs=[a*sx*sx for a in A.refs];Z,patch,log=sparse_restore(XX,YY,A.Wall,refs);flag=np.zeros(len(x),bool);flag[list(patch)]=True;flag&=np.any(y.view('<u8')!=x.view('<u8'),axis=1);z=y.copy();z[flag]=x[flag];dz,ZZ=points(z);d=max(dd,dz);assert [(a<<(d-dd),b<<(d-dd)) for a,b in Z]==[(a<<(d-dz),b<<(d-dz)) for a,b in ZZ];cert=A.check(z)[0];write(pp/'repair_audit.json',dict(log,scale=dd,selected_rows=len(patch),transmitted_changed_rows=int(flag.sum()),reused_C2_gap_archive=gc_src));r=pack_candidate(m,t,x,A,es,base,fs,conf,'signed_sparse',c,z,cert,pp,dict(grid_pow2=60,c0_int=cap,local_budget='proportional_global_abs_area_and_local',algorithm='two parity passes descending signed influence; full window restore fallback'),flag);r['whole_window_fallbacks']=log['whole_window_fallbacks'];r['changed_values']=int(np.count_nonzero(z!=a));rows.append(r);print(idx,es,base,'sparse',r['status'],r['complete_bytes'],r['patch_rows'],flush=True)
   except Exception as e:
    (parent/'sparse_error.txt').write_text(traceback.format_exc());rows.append(dict(record=idx,policy=es,base=base,adapter='signed_sparse',status='HOLD_EXECUTION',error=repr(e)));print(idx,es,base,'sparse HOLD',repr(e),flush=True)
   write(P/'rows.json',rows)
 return rows

def prior_ref():
 with zipfile.ZipFile(R44) as z:
  assert sha(R44.read_bytes())=='051cbdc08ca66020e1e9bc0e0a940e070632a03f09c7c34167012abc54e1a2f7' and z.testzip() is None;manifest={l.split(None,1)[1]:l.split(None,1)[0] for l in z.read('SHA256SUMS.txt').decode().splitlines()};assert all(sha(z.read(p))==s for p,s in manifest.items());ind={r['archive']:r for r in csv.DictReader(io.StringIO(z.read('results/independent_selected.csv').decode()))};rows=[]
  for r in csv.DictReader(io.StringIO(z.read('results/selected.csv').decode())):
   if r['selection'] in ['gtr','any','full']:
    b=z.read('results/archives/'+r['archive']);assert len(b)==int(r['bytes']) and sha(b)==r['sha256'] and ind[r['archive']]['status']=='PASS';rows.append(r)
  assert len(rows)==66;write(OUT/'locked_R44_refs.json',rows)

if __name__=='__main__':
 ms=json.loads((CORE/'results/source_admission.json').read_text());assert len(ms)==11 and sum(m['rows'] for m in ms)==554226
 if sys.argv[1]=='pilot':
  write(OUT/'math_audit.json',math_test());prior_ref();r=work(ms[0]);print('PILOT',[(x['base'],x['adapter'],x['status']) for x in r],flush=True)
 elif sys.argv[1]=='expand':
  r=json.loads((OUT/'00/rows.json').read_text());assert all(any(v['adapter']==a and v['status']=='PASS' for v in r) for a in ['component_caps','signed_sparse']);assert json.loads((OUT/'math_audit.json').read_text())['exact_cases']==1000
  with ProcessPoolExecutor(max_workers=3) as pool:
   for f in as_completed([pool.submit(work,m) for m in ms[1:] if not (OUT/f"{m['record_id']:02d}/rows.json").exists()]):print('COMPLETE RECORD',f.result()[0]['record'],flush=True)
  rows=[v for m in ms for v in json.loads((OUT/f"{m['record_id']:02d}/rows.json").read_text())];assert len(rows)==88;write(OUT/'all_candidates.json',rows)
 else:raise SystemExit('pilot or expand')
