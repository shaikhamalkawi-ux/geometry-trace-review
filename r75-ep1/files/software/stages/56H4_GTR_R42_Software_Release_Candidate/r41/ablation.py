from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
from fractions import Fraction as F
import numpy as np,csv,json,hashlib,gzip,struct,sys
import pair_gtr as g
from extract import extract
from gap_bridge import exact_gap
from independent_ablation import independent
ROOT=Path(__file__).resolve().parents[1];CORE=Path(sys.argv[1]);BRIDGE=Path(sys.argv[2]);OUT=ROOT/'results'
sha=lambda b:hashlib.sha256(b).hexdigest()
def frontier(i,Et,method,c):
    rows=[];S=1<<(2*c['scale_pow2'])
    for j,w in enumerate(c['windows'][1:],1):
        assert w['anchored'];J,I,R=[int(w[k]) for k in ('reference_twice_int','retained_twice_int','export_twice_int')];sg=not J or (J*I>0 and J*R>0);a=F(max(0,20*abs(J-I)-abs(J),20*abs(J-R)-abs(J)),20*S) if sg else None;q=F(J,S)
        rows.append(dict(record_id=i,peak_m=Et,method=method,window=j,reference_twice_area_m2=float(q),reference_area_m2=float(q/2),reference_twice_num=q.numerator,reference_twice_den=q.denominator,sign_compatible=bool(sg),pointwise_pass=c['peak_pass'],direct_zero_alpha=w['direct'],alpha_min_twice_num='' if a is None else a.numerator,alpha_min_twice_den='' if a is None else a.denominator,alpha_min_twice_m2='' if a is None else float(a),global_direct=c['global_direct']))
    return rows
def minimal(b):
    r=gzip.decompress(b);L=int.from_bytes(r[:4],'little');h=json.loads(r[4:4+L]);c=h['certificate'];h['format']='GTR-R41-gap-only-v1';h['policy']={'peak_m':h['policy']['peak_m'],'gap':'1/100 exact source range','area':'not certified'};h['certificate']={k:c[k] for k in ('scale_pow2','reference_scale_pow2','export_scale_pow2','ideal_peak_num','ideal_peak_den','export_peak_num','export_peak_den','peak_pass','gap_query')};hb=g.JDATA(h);b2=gzip.compress(struct.pack('<I',len(hb))+hb+r[4+L:],compresslevel=9,mtime=0);r2=gzip.decompress(b2);l2=int.from_bytes(r2[:4],'little');assert r2[4+l2:]==r[4+L:] and json.loads(r2[4:4+l2])==h;return b2
def one(m):
    i=m['record_id'];raw=(CORE/'inputs'/m['name']).read_bytes();assert sha(raw)==m['sha256'];t,x,z=extract(raw);assert z['time_sha256']==m['time_sha256'] and z['position_sha256']==m['position_sha256'];n=len(t);prep=g.prepare(t,x);T,dx,X,P=prep;W=g.deciles(n);src={k:m[k] for k in ('source','sha256','publisher_md5','axis_index','position_sha256','time_sha256')};raw_gap=np.array([float(F(a-b,1<<dx)) for a,b in X]);G=F(max(a-b for a,b in X)-min(a-b for a,b in X),100*(1<<dx));rows=[];fr=[]
    for Et in g.POLICIES:
        E=F(Et);features=np.column_stack(((x-x[0])/float(E),(raw_gap-raw_gap[0])/float(G))) if G else None;k=g.propose(t,features,X,P,W,F(1),'peak') if G else list(range(n));c,y,d=g.audit(t,x,k,W,E,prep);w=exact_gap(t,x,y,k,W,prep);c['gap_query']=w;b,_,_=g.archive(t,k,x,src,W,Et,c);clen,ck=len(b),len(k);reason='';full=(BRIDGE/'results/archives'/f'{i:02d}_{Et}_gap_full.gtr.gz').read_bytes();joint=(BRIDGE/'results/archives'/f'{i:02d}_{Et}_gap_direct.gtr.gz').read_bytes()
        if not c['peak_pass'] or not w['gap_pass'] or len(k)==n or len(b)>=len(full):reason='PREDICATE_FAIL' if not(c['peak_pass'] and w['gap_pass']) else 'FULL_KNOTS' if len(k)==n else 'NO_BYTE_SAVING';b=full
        h,_,k,_=g.decode(b);c=h['certificate'];w=c['gap_query'];assert independent(b,t,x,src,W,Et,True);hj,_,kj,_=g.decode(joint);cj=hj['certificate'];wj=cj['gap_query'];assert independent(joint,t,x,src,W,Et,True) and cj['local_direct'] and cj['global_direct'];mini=minimal(b)
        (OUT/'archives'/f'{i:02d}_{Et}_gap_only.gtr.gz').write_bytes(b);(OUT/'archives'/f'{i:02d}_{Et}_gap_only_minimal.gtr.gz').write_bytes(mini)
        rows.append(dict(record_id=i,name=m['name'],rows=n,peak_m=Et,candidate_knots=ck,candidate_bytes=clen,gap_only_knots=len(k),gap_only_bytes=len(b),gap_only_minimal_bytes=len(mini),joint_knots=len(kj),joint_bytes=len(joint),gap_only_pass=w['gap_pass'],gap_only_global_direct=c['global_direct'],gap_only_local_direct=sum(v['direct'] for v in c['windows'][1:]),gap_only_local_strong=sum(v['strong'] for v in c['windows'][1:]),gap_only_winner_correct=w['correct'],gap_only_margin=w['nominal_gap_margin_admitted'],joint_winner_correct=wj['correct'],joint_margin=wj['nominal_gap_margin_admitted'],fallback=bool(reason),fallback_reason=reason,gap_only_sha256=sha(b),minimal_sha256=sha(mini),joint_sha256=sha(joint)))
        fr+=frontier(i,Et,'gap_only',c);cp=json.loads((CORE/'results/checkpoints'/f'{i:02d}.json').read_text());old=next(v for v in cp['certificates'] if v['peak_m']==Et and v['method']=='anchored_peak');fr+=frontier(i,Et,'R39_anchored_peak',old['certificate']);print(i,Et,rows[-1]['gap_only_local_direct'],len(b),len(joint),flush=True)
    (OUT/'checkpoints'/f'{i:02d}.json').write_text(json.dumps({'rows':rows,'frontiers':fr},indent=2));return i
def write(p,rows):
    with p.open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
if __name__=='__main__':
    ms=json.loads((CORE/'results/source_admission.json').read_text());todo=[m for m in ms if not (OUT/'checkpoints'/f"{m['record_id']:02d}.json").exists()]
    with ProcessPoolExecutor(max_workers=4) as p:
        for f in as_completed([p.submit(one,m) for m in todo]):print('DONE',f.result(),flush=True)
    cp=[json.loads((OUT/'checkpoints'/f"{m['record_id']:02d}.json").read_text()) for m in ms];rows=[r for v in cp for r in v['rows']];fr=[r for v in cp for r in v['frontiers']];assert len(rows)==22 and len(fr)==440;write(OUT/'ablation.csv',rows);write(OUT/'alpha_frontier.csv',fr)
