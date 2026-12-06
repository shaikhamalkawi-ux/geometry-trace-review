import csv,gzip,hashlib,json,lzma,math,struct,sys
from pathlib import Path
from fractions import Fraction
from concurrent.futures import ProcessPoolExecutor,as_completed
import numpy as np,blosc2
ROOT=Path(__file__).resolve().parents[1]; CORE=ROOT/'base/darus'; BR=ROOT/'base/r40/bridge/results/archives'; OUT=ROOT/'results';sys.path.insert(0,str(CORE/'code'))
from extract import extract
from pair_gtr import position_int,prefix,interval,deciles
sha=lambda b:hashlib.sha256(b).hexdigest()
def jd(a):return json.dumps(a,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def wrap(p):return [('gzip',gzip.compress(p,9,mtime=0)),('xz',lzma.compress(p,preset=1))]
def unpack(b):return gzip.decompress(b) if b[:2]==b'\x1f\x8b' else lzma.decompress(b)
def plane(t):
 u=np.ascontiguousarray(t,dtype='<f8').view('<u8');v=u.copy();v[1:]=u[1:]^u[:-1];return v.view('u1').reshape(-1,8).T.copy().tobytes()
def unplane(b,n):return np.bitwise_xor.accumulate(np.frombuffer(b,'u1').reshape(8,n).T.copy().view('<u8').ravel()).view('<f8')
def enc(x,e):
 z=np.pad(np.ascontiguousarray(x),(0,(-len(x))%1024),mode='edge');a=blosc2.asarray(z,chunks=(1024,),blocks=(256,),cparams=dict(codec=blosc2.Codec.ZFP_ACC,codec_meta=e&255,clevel=5,nthreads=1,filters=[blosc2.Filter.NOFILTER]*6));assert a.schunk.cparams.codec==blosc2.Codec.ZFP_ACC;return a.to_cframe()
def reconstruct(fs,n,layout):
 v,w=[blosc2.ndarray_from_cframe(f,copy=True)[:n] for f in fs];return np.column_stack((v,w if layout=='native' else v+w))
class Audit:
 def __init__(self,x,E):
  self.dx,self.X=position_int(x);self.P=prefix(self.X);self.W=deciles(len(x));self.Wall=[(0,len(x)-1)]+self.W;self.refs=[interval(self.X,self.P,a,b) for a,b in self.Wall];self.gaps=[a-b for a,b in self.X];self.R=max(self.gaps)-min(self.gaps);self.E=Fraction(E);assert self.R>0 and self.refs[0]!=0
 def check(self,y):
  dy,Y=position_int(y);d=max(self.dx,dy);sx=1<<(d-self.dx);sy=1<<(d-dy);S=1<<d;Z=prefix(Y);R=self.R*sx;pmax=gmax=0;bad=[];gg=[];en=self.E.numerator*S;ed=self.E.denominator
  for i,((a,b),(c,e)) in enumerate(zip(self.X,Y)):
   p=max(abs(a*sx-c*sy),abs(b*sx-e*sy));h=(c-e)*sy;g=abs((a-b)*sx-h);pmax=max(pmax,p);gmax=max(gmax,g);gg.append(h)
   if p*ed>en or 100*g>R:bad.append(i)
  rec=[]
  for j,(a,b) in enumerate(self.Wall):
   A=self.refs[j]*sx*sx;B=interval(Y,Z,a,b)*sy*sy;ok=20*abs(A-B)<=abs(A) and (not A or A*B>0) and (j>0 or A!=0);rec.append([a,b,str(A),str(B),bool(ok)])
  A=[max(map(abs,self.gaps[a:b+1]))*sx for a,b in self.W];B=[max(map(abs,gg[a:b+1])) for a,b in self.W];i=max(range(10),key=lambda i:A[i]);j=max(range(10),key=lambda i:B[i]);order=sorted(B,reverse=True);pp=pmax*ed<=en;gp=100*gmax<=R;cert=dict(scale=d,peak=str(pmax),gap_error=str(gmax),gap_range=str(R),peak_pass=bool(pp),gap_pass=bool(gp),windows=rec,source_max=list(map(str,A)),restored_max=list(map(str,B)),winner=i,restored_winner=j,margin=bool(gp and 100*(order[0]-order[1])>2*R));cert['pass']=bool(pp and gp and all(r[-1] for r in rec));assert not cert['margin'] or i==j;return cert,np.asarray(bad,dtype='int64')
def repair(a,x,y,c,bad):
 z=y.copy();mask=np.zeros(len(x),bool);rounds=0
 while not c['pass']:
  old=int(mask.sum());mask[bad]=True
  for l,r,_,_,ok in c['windows'][1:]:
   if not ok:mask[l:r+1]=True
  if int(mask.sum())==old:mask[:]=True
  z[mask]=x[mask];c,bad=a.check(z);rounds+=1;assert rounds<=13
 return z,mask,c,rounds
def pack(m,t,E,layout,es,fs,x,mask,c,mode):
 h=jd(dict(format='R44-dense-ZFP-QoI-control',source={k:m[k] for k in ('source','sha256','publisher_md5','axis_index','position_sha256','time_sha256')},n=len(t),peak_m=E,eta='0.05',absolute_twice_area='0',gap='source range/100',scope=['x_meas_motor','x_meas_table'],units=['m','m'],layout=layout,exponents=es,mode=mode,blosc2=blosc2.__version__,mask_rows=int(mask.sum()),certificate=c));mb=np.packbits(mask,bitorder='little').tobytes() if mask.any() else b''
 return struct.pack('<IIII',len(h),len(fs[0]),len(fs[1]),len(mb))+h+plane(t)+b''.join(fs)+mb+np.ascontiguousarray(x[mask],dtype='<f8').tobytes()
def read_archive(b):
 p=unpack(b);hl,l0,l1,ml=struct.unpack('<IIII',p[:16]);h=json.loads(p[16:16+hl]);n=h['n'];off=16+hl;t=unplane(p[off:off+8*n],n);off+=8*n;fs=[p[off:off+l0],p[off+l0:off+l0+l1]];off+=l0+l1;y=reconstruct(fs,n,h['layout']);mask=np.zeros(n,bool)
 if ml:mask=np.unpackbits(np.frombuffer(p[off:off+ml],'u1'),bitorder='little')[:n].astype(bool)
 off+=ml;assert int(mask.sum())==h['mask_rows'] and len(p)-off==16*int(mask.sum());y[mask]=np.frombuffer(p[off:],'<f8').reshape(-1,2);return h,t,y,mask
def work(m):
 i=m['record_id'];raw=(CORE/'inputs'/m['name']).read_bytes();assert sha(raw)==m['sha256'];t,x,meta=extract(raw);assert meta['position_sha256']==m['position_sha256'] and meta['time_sha256']==m['time_sha256'];rows=[];selected=[];n=len(t)
 for E in ('0.000005','0.000020'):
  a=Audit(x,E);G=float(Fraction(a.R,100*(1<<a.dx)));b=math.floor(math.log10(float(a.E)));g=min(b,math.floor(math.log10(G/2)));best={};archives={}
  def update(kind,r,blob):
   if kind not in best or (r['bytes'],r['id'])<(best[kind]['bytes'],best[kind]['id']):best[kind]=r;archives[kind]=blob
  for layout in ('native','motor_gap'):
   pairs=[(e,e) for e in (b,b-2,g,g-2,g-4)] if layout=='native' else [(b-1,g),(b-1,g-2),(b-3,g-2),(g-2,g-2),(g-4,g-4)]
   for e0,e1 in sorted(set(pairs),reverse=True):
    fs=[enc(x[:,0],e0),enc(x[:,1] if layout=='native' else x[:,1]-x[:,0],e1)];y=reconstruct(fs,n,layout);assert np.isfinite(y).all();c,bad=a.check(y)
    for mode in ('raw','repair'):
     if mode=='raw':z=y;mask=np.zeros(n,bool);cc=c;rounds=0
     else:z,mask,cc,rounds=repair(a,x,y,c,bad)
     opts=wrap(pack(m,t,E,layout,[e0,e1],fs,x,mask,cc,mode));codec,blob=min(opts,key=lambda x:len(x[1]));h,tt,zz,mm=read_archive(blob);assert np.array_equal(tt.view('u8'),t.view('u8')) and np.array_equal(zz.view('u8'),z.view('u8')) and np.array_equal(mm,mask) and h['certificate']==cc
     r=dict(id=f'{i:02d}_{E}_{layout}_{e0}_{e1}_{mode}',record=i,peak_m=E,layout=layout,e0=e0,e1=e1,mode=mode,bytes=len(blob),gzip_bytes=len(opts[0][1]),xz_bytes=len(opts[1][1]),wrapper=codec,patched_rows=int(mask.sum()),rounds=rounds,local_area=sum(w[-1] for w in cc['windows'][1:]),global_area=cc['windows'][0][-1],peak_pass=cc['peak_pass'],gap_pass=cc['gap_pass'],pass_all=cc['pass'],winner_correct=cc['winner']==cc['restored_winner'],margin=cc['margin'],sha256=sha(blob));rows.append(r)
     if cc['pass']:update(mode,r,blob);update('any',r,blob)
  for key,suffix in [('gtr','gap_direct'),('full','gap_full')]:
   p=(BR/f'{i:02d}_{E}_{suffix}.gtr.gz').read_bytes();opts=[('gzip',p),('xz',lzma.compress(gzip.decompress(p),preset=1))];codec,bb=min(opts,key=lambda z:len(z[1]));r=dict(id=f'{i:02d}_{E}_{key}',record=i,peak_m=E,layout=key,mode=key,bytes=len(bb),gzip_bytes=len(p),xz_bytes=len(opts[1][1]),wrapper=codec,pass_all=True,sha256=sha(bb));best[key]=r;archives[key]=bb
  k='full' if 'any' not in best or best['full']['bytes']<=best['any']['bytes'] else 'any';best['best_with_full']=best[k];archives['best_with_full']=archives[k]
  for k in best:
   p=OUT/'archives'/f'{i:02d}_{E}_{k}.bin';p.write_bytes(archives[k]);best[k]=dict(best[k],selection=k,archive=p.name)
  selected+=list(best.values());print(i,E,'GTR',best['gtr']['bytes'],'raw',best.get('raw',{}).get('bytes'),'repaired',best.get('repair',{}).get('bytes'),'best',best['best_with_full']['bytes'],flush=True)
 (OUT/'checkpoints'/f'{i:02d}.json').write_text(json.dumps(dict(rows=rows,selected=selected),indent=2));return i
if __name__=='__main__':
 for d in ('archives','checkpoints'):(OUT/d).mkdir(exist_ok=True,parents=True)
 ms=json.loads((CORE/'results/source_admission.json').read_text())
 with ProcessPoolExecutor(max_workers=4) as p:
  for f in as_completed([p.submit(work,m) for m in ms if not (OUT/'checkpoints'/f"{m['record_id']:02d}.json").exists()]):print('DONE',f.result(),flush=True)
 rows=[];sels=[]
 for m in ms:
  z=json.loads((OUT/'checkpoints'/f"{m['record_id']:02d}.json").read_text());rows+=z['rows'];sels+=z['selected']
 for name,data in [('candidates',rows),('selected',sels)]:
  keys=list(dict.fromkeys(k for row in data for k in row));f=(OUT/(name+'.csv')).open('w',newline='');w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(data);f.close()
 print('COMPLETE',len(rows),len(sels),flush=True)
