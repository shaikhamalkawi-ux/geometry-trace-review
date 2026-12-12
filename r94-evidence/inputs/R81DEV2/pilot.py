"""R81-DEV2 conservative ordered-coordinate pilot; not exact P5-P8 implementation."""
from pathlib import Path
import csv, json, hashlib, itertools, statistics
from decimal import Decimal
from fractions import Fraction
from collections import Counter
import argparse
ROOT=Path(__file__).resolve().parent
SOURCES={'complex-force-displacement_1.csv':(5400,'2efdf4836be2409cb16306038a30474d468e99cc'),'simple-force-displacement_1.csv':(5381,'c299c4ec6b399c2f3b20fab2533edc9051e5d3d2')}
COMMIT='2a32b2b031d447980e0d4c281271724650963dcb'
BASE=f'https://raw.githubusercontent.com/TransformativeRoboticsLab/TRUNC/{COMMIT}/matlab/instron/force-displacement/'

def round_even(num, den):
    q,r=divmod(num,den)
    return q+(2*r>den or (2*r==den and q%2!=0))
def edge(p,q):return (p[1]+q[1])*(q[0]-p[0])
def direct(p,a,b):return sum(edge(p[i],p[i+1]) for i in range(a,b))
def determinant(p,a,b):return p[b][0]*p[b][1]-p[a][0]*p[a][1]+sum(p[i][1]*p[i+1][0]-p[i][0]*p[i+1][1] for i in range(a,b))
def corners(p,caps,exact):
    return [p] if exact else list(itertools.product(*[(v-e,v+e) for v,e in zip(p,caps)]))
def state(c,lo,hi):
    a,b=sorted((Fraction(20*c,21),Fraction(20*c,19)))
    if lo>=a and hi<=b:return 'P'
    if hi<a or lo>b:return 'F'
    return 'U'
def truth(c,t):return 'P' if 20*abs(c-t)<=abs(t) else 'F'
def interp(p,a,b,i):return tuple(round_even(p[a][j]*(b-i)+p[b][j]*(i-a),b-a) for j in range(2))
def run(p,name,rep):
    n=len(p); assert n==76
    caps=tuple(max(1,(max(q[j] for q in p)-min(q[j] for q in p)+199)//200) for j in range(2))
    blocks=[]
    def split(a,b):
        if all(all(abs(p[i][j]-interp(p,a,b,i)[j])<=caps[j] for j in range(2)) for i in range(a+1,b)):
            blocks.append((a,b));return
        m=(a+b)//2; assert a<m<b;split(a,m);split(m,b)
    for a in range(0,n-1,128):split(a,min(a+128,n-1))
    knots={v for b in blocks for v in b};recon=[None]*n
    for a,b in blocks:
        for i in range(a,b+1):recon[i]=interp(p,a,b,i)
    assert all(all(abs(u-v)<=cap for u,v,cap in zip(q,r,caps)) for q,r in zip(p,recon))
    boxes=[corners(q,caps,i in knots) for i,q in enumerate(recon)]
    elo=[];ehi=[]
    for i in range(n-1):
        v=[edge(a,b) for a in boxes[i] for b in boxes[i+1]];elo.append(min(v));ehi.append(max(v));assert elo[-1]<=edge(p[i],p[i+1])<=ehi[-1]
    rows=[]
    for workload,j,a,b in [('fixed',j,(4*j+1)*(n-1)//40,(4*j+3)*(n-1)//40) for j in range(10)]+[('overlap',j,(j+1)*(n-1)//12,(j+4)*(n-1)//12) for j in range(8)]:
        t=direct(p,a,b);c=direct(recon,a,b);assert t==determinant(p,a,b)
        dt=sum((Decimal(p[i][1])+Decimal(p[i+1][1]))*(Decimal(p[i+1][0])-Decimal(p[i][0])) for i in range(a,b));assert dt==t
        lo0=sum(elo[a:b]);hi0=sum(ehi[a:b]);lo=hi=0;inside=set();short=set();v_i=v_s=0;plan_i=[];plan_s=[]
        for u,v in blocks:
            l=max(a,u);r=min(b,v)
            if l>=r:continue
            whole=direct(p,u,v)
            if (l,r)==(u,v):
                lo+=whole;hi+=whole;v_i+=whole;v_s+=whole;plan_i.append((u,v,l,r,'full',whole));plan_s.append((u,v,l,r,'full',whole));continue
            # Distinct receiver-side disclosed row sets; endpoints of complete blocks already known.
            inside_part=set(range(l,r+1))-knots
            outside_part=(set(range(u,l+1))|set(range(r,v+1)))-knots
            inside|=inside_part;plan_i.append((u,v,l,r,'inside',whole))
            vi=direct(p,l,r);vo=whole-direct(p,u,l)-direct(p,r,v);assert vi==vo
            v_i+=vi
            if len(inside_part)<=len(outside_part):
                short|=inside_part;v_s+=vi;plan_s.append((u,v,l,r,'inside',whole))
            else:
                short|=outside_part;v_s+=vo;plan_s.append((u,v,l,r,'outside',whole))
            lo+=sum(elo[l:r]);hi+=sum(ehi[l:r])
        # Replay with receiver restricted to the selected disclosure plus archive knots.
        def receiver(plan,support):
            available={i:p[i] for i in knots|support}
            def segment(l,r):return sum(edge(available[i],available[i+1]) for i in range(l,r))
            return sum(total if mode=='full' else segment(l,r) if mode=='inside' else total-segment(u,l)-segment(r,v) for u,v,l,r,mode,total in plan)
        assert receiver(plan_i,inside)==receiver(plan_s,short)==t
        assert v_i==v_s==t and lo0<=lo<=t<=hi<=hi0
        s0=state(c,lo0,hi0);s=state(c,lo,hi);actual=truth(c,t)
        assert s0=='U' or s0==actual
        assert s=='U' or s==actual
        assert s0=='U' or s==s0
        rows.append(dict(file=name,trial=rep,workload=workload,query=j,a=a,b=b,T2_scaled=t,C2_scaled=c,truth=actual,bare=s0,conditioned=s,lo=lo,hi=hi,relative_error=(abs(c-t)/abs(t) if t else None),inside_rows=len(inside),shorter_rows=len(short),direct_query_rows=b-a+1,final=actual))
    return dict(file=name,trial=rep,rows=n,knots=len(knots),x_cap=caps[0],f_cap=caps[1],nonincreasing_x_steps=sum(p[i+1][0]<=p[i][0] for i in range(n-1)),start_x=p[0][0],end_x=p[-1][0]),rows

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--download',action='store_true');ap.add_argument('--raw-dir',type=Path,default=ROOT/'raw');ap.add_argument('--out-dir',type=Path,default=ROOT/'results');args=ap.parse_args();args.raw_dir.mkdir(exist_ok=True,parents=True);args.out_dir.mkdir(exist_ok=True,parents=True)
    results=[];runs=[];sources=[]
    for name,(size,sha) in SOURCES.items():
        path=args.raw_dir/name
        if args.download:
            import urllib.request
            path.write_bytes(urllib.request.urlopen(BASE+name,timeout=60).read())
        raw=path.read_bytes();assert len(raw)==size;assert hashlib.sha1(b'blob '+str(size).encode()+b'\0'+raw).hexdigest()==sha
        rdr=csv.reader(raw.decode('ascii').splitlines());assert next(rdr)==['Displacement','Force'];p=[]
        for line in rdr:
            assert len(line)==2
            q=[Decimal(x)*10000 for x in line];assert all(x.is_finite() and x==int(x) for x in q);p.append(tuple(map(int,q)))
        assert len(p)==380
        resets=[i for i in range(1,len(p)) if p[i][0]-p[i-1][0]<-100000]
        assert resets==[76,152,228,304],resets
        sources.append(dict(file=name,bytes=size,git_blob_sha1=sha,sha256=hashlib.sha256(raw).hexdigest(),rows=len(p),reset_indices=resets))
        for rep in range(5):
            rr,qq=run(p[rep*76:(rep+1)*76],name,rep+1);runs.append(rr);results.extend(qq)
    def write_csv(name,rows):
        with (args.out_dir/name).open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    write_csv('queries.csv',results);write_csv('runs.csv',runs)
    summary=dict(status='KEEP_LIMITED_ORDERED_PUBLISHED_COORDINATES',sources=sources,records=len(runs),source_rows=sum(r['rows'] for r in runs),knots=sum(r['knots'] for r in runs),queries=len(results),truth=dict(Counter(r['truth'] for r in results)),bare=dict(Counter(r['bare'] for r in results)),conditioned=dict(Counter(r['conditioned'] for r in results)),false_determinate=sum(r['conditioned']!='U' and r['conditioned']!=r['truth'] for r in results),direct_decimal_and_determinant_checks=len(results),exact_support_checks=2*len(results),max_relative_error=max(r['relative_error'] for r in results if r['relative_error'] is not None),median_relative_error=statistics.median(r['relative_error'] for r in results if r['relative_error'] is not None),decision_inside_rows=sum(r['inside_rows'] for r in results if r['conditioned']=='U'),decision_shorter_rows=sum(r['shorter_rows'] for r in results if r['conditioned']=='U'),decision_direct_rows=sum(r['direct_query_rows'] for r in results if r['conditioned']=='U'),exact_inside_rows=sum(r['inside_rows'] for r in results),exact_shorter_rows=sum(r['shorter_rows'] for r in results),exact_direct_rows=sum(r['direct_query_rows'] for r in results),per_file={n:dict(truth=dict(Counter(r['truth'] for r in results if r['file']==n)),conditioned=dict(Counter(r['conditioned'] for r in results if r['file']==n))) for n in SOURCES})
    (args.out_dir/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
