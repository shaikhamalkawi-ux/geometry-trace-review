"""Independent verification of persisted C2 archives; no candidate generation."""
from pathlib import Path
import os,sys,json,csv,hashlib,gzip,lzma,struct,tempfile,subprocess,zipfile
from fractions import Fraction as F
import numpy as np,blosc2
root=Path(__file__).resolve().parent;work=Path(os.environ.get('C2_WORK',str(root.parent)));core=work/'darus';hpez=Path(os.environ.get('HPEZ',str(work/'hpez')));target=Path(os.environ.get('SG_TARGET',str(work/'sg_target')))
sys.path.insert(0,str(core/'code'));from extract import extract;from independent_verify import points,signed_area
sha=lambda b:hashlib.sha256(b).hexdigest();M=json.loads((core/'results/source_admission.json').read_text())[0];b=(core/'inputs'/M['name']).read_bytes();assert sha(b)==M['sha256'];t,x,m=extract(b);assert m['time_sha256']==M['time_sha256'] and m['position_sha256']==M['position_sha256'];n=len(t);d,X=points(x);W=[(0,n-1)]+[(i*(n-1)//10,(i+1)*(n-1)//10) for i in range(10)];A=[signed_area(X[l:r+1]) for l,r in W];records=[]
for r in json.loads((root/'results/candidates.json').read_text()):
 if r.get('archive_readback')!='PASS':continue
 b=(root/'results'/r['id']/'selected.bin').read_bytes();assert sha(b)==r['sha256'] and len(b)==r['complete_bytes'];a=gzip.decompress(b) if r['wrapper']=='gzip' else lzma.decompress(b);hl,l0,l1,ml,cl=struct.unpack('<IIIII',a[:20]);h=json.loads(a[20:20+hl]);p=20+hl;tt=np.bitwise_xor.accumulate(np.frombuffer(a[p:p+8*n],'u1').reshape(8,n).T.copy().view('<u8').ravel()).view('<f8');assert tt.tobytes()==t.tobytes();p+=8*n;fs=[a[p:p+l0],a[p+l0:p+l0+l1]];p+=l0+l1;mask=a[p:p+ml];p+=ml;cb=a[p:p+cl];assert p+cl==len(a);assert h['source']['sha256']==M['sha256'] and h['peak_m']==r['policy_m'];cert=h['certificate']
 with tempfile.TemporaryDirectory() as td:
  p=Path(td)
  if h['base']=='ZFP':y=np.column_stack([blosc2.ndarray_from_cframe(f,copy=True)[:n] for f in fs]).astype('<f8')
  else:
   vv=[]
   for j,f in enumerate(fs):
    cp=p/f'{j}.qoz';dp=p/f'{j}.f32';cp.write_bytes(f);subprocess.run([str(hpez),'-f','-x',str(dp),'-s',str(cp),'-1',str(n)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.STDOUT,timeout=60);v=np.fromfile(dp,'<f4');assert len(v)==n;vv.append(v.astype('<f8'))
   y=np.column_stack(vv)
  if h['correction_mode']!='none':
   if h['correction_mode']=='dense':c=np.frombuffer(cb,'<u8').copy()
   else:
    flags=np.unpackbits(np.frombuffer(mask,'u1'),bitorder='little')[:2*n].astype(bool);c=np.zeros(2*n,dtype='<u8');c[flags]=np.frombuffer(cb,'<u8')
   c=c.view(np.dtype(h['correction_dtype'])).reshape(n,2);np.save(p/'approximation.npy',y,allow_pickle=False);np.save(p/'correction.npy',c,allow_pickle=False);code="import sys,runpy;sys.path.insert(0,sys.argv[1]);script=sys.argv[2];sys.argv=sys.argv[2:];runpy.run_path(script,run_name='__main__')";subprocess.run([sys.executable,'-I','-S','-c',code,str(target),str(root/'sg_adapter.py'),'decode',str(p)],check=True,stdout=subprocess.DEVNULL,timeout=90);y=np.load(p/'decoded.npy',allow_pickle=False)
 assert y.shape==x.shape and np.isfinite(y).all();dy,Y=points(y);scale=max(d,dy);sx=1<<(scale-d);sy=1<<(scale-dy);S=1<<scale;assert scale==cert['scale'];xx=[(p*sx,q*sx) for p,q in X];yy=[(p*sy,q*sy) for p,q in Y];dx=[max(abs(a-c),abs(b-e)) for (a,b),(c,e) in zip(xx,yy)];g=[a-b for a,b in xx];gg=[a-b for a,b in yy];gr=max(g)-min(g);ge=max(abs(a-b) for a,b in zip(g,gg));assert str(max(dx))==cert['peak'] and str(gr)==cert['gap_range'] and str(ge)==cert['gap_error'];peak=F(max(dx),S)<=F(h['peak_m']);gp=100*ge<=gr;assert peak==cert['peak_pass'] and gp==cert['gap_pass'];w=[]
 for j,(l,u) in enumerate(W):
  J=signed_area(xx[l:u+1]);K=signed_area(yy[l:u+1]);ok=20*abs(J-K)<=abs(J) and (not J or J*K>0);assert [l,u,str(J),str(K),bool(ok)]==cert['windows'][j];w.append(ok)
 a=[max(map(abs,g[l:u+1])) for l,u in W[1:]];b=[max(map(abs,gg[l:u+1])) for l,u in W[1:]];i=max(range(10),key=a.__getitem__);j=max(range(10),key=b.__getitem__);z=sorted(b,reverse=True);margin=bool(gp and 100*(z[0]-z[1])>2*gr);assert i==cert['winner'] and j==cert['restored_winner'] and margin==cert['margin'] and list(map(str,a))==cert['source_max'] and list(map(str,b))==cert['restored_max']
 if 'sufficient_pointwise_cap_violations' in cert:
  cfg=h['config'];q=1<<60;cap=cfg['gap_cap_int'];caps=[cap]*n
  if cfg.get('proxy')=='area_sufficient':
   for (l,u),v in zip(W,cfg['window_caps_int']):
    for k in range(l,u+1):caps[k]=min(caps[k],v)
  assert sum(e*q>v*S for e,v in zip(dx,caps))==cert['sufficient_pointwise_cap_violations']
 ok=bool(peak and gp and all(w));assert ok==cert['pass'] and ok==(r['status']=='PASS');records.append({'id':r['id'],'complete_bytes':len((root/'results'/r['id']/'selected.bin').read_bytes()),'archive_sha256':r['sha256'],'native_time':'PASS','exact_predicates_match':'PASS','all_11_areas_match':'PASS','admitted':ok});print(r['id'],'exact replay PASS',flush=True)
assert len(records)==10 and sum(r['admitted'] for r in records)==2
out={'archive_replays':len(records),'area_predicates_replayed':110,'admitted':2,'negative_candidates_retained':8,'source_sha256':M['sha256'],'all_pass':True,'records':records};print(json.dumps(out,indent=2));
if len(sys.argv)>1:Path(sys.argv[1]).write_text(json.dumps(out,indent=2)+'\n')
