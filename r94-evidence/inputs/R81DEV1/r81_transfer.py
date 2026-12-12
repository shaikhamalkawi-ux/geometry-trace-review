'''R81-DEV1 recorded-coordinate transfer; stdlib. No raw data output.
python r81_transfer.py --raw-dir PRIVATE --out RESULTS [--download]
'''
import argparse,csv,hashlib,json,sys,urllib.request,urllib.parse,itertools
from decimal import Decimal
from pathlib import Path
from collections import Counter
from functools import lru_cache
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'inherited'))
import steel_pilot as sp
import dev2_audit as prior

def write_csv(p,rows):
    if rows:
        with p.open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def i64(z):return -(1<<63)<=z<(1<<63)
def forward(verts):
    prev=verts[0];L=[0]*len(prev);H=L.copy()
    for nxt in verts[1:]:
        ds=[[sp.cross(v,w) for v in prev] for w in nxt]
        L,H=[min(v+d for v,d in zip(L,di)) for di in ds],[max(v+d for v,d in zip(H,di)) for di in ds];prev=nxt
    return min(L),max(H)
def truth(v,r):return 'P' if (v==r==0 or v*r>0 and 20*abs(v-r)<=abs(v)) else 'F'
def acquire(raw_dir,record,lock,download):
    name,size,blob=record;fn=raw_dir/name.replace('/','_');url='https://raw.githubusercontent.com/'+lock['repo']+'/'+lock['commit']+'/data/'+urllib.parse.quote(name,safe='/')
    if not fn.exists() and download:
        with urllib.request.urlopen(url,timeout=90) as r:b=r.read(size+1)
        assert len(b)==size and sp.gitsha(b)==blob;fn.write_bytes(b)
    b=fn.read_bytes();assert len(b)==size and sp.gitsha(b)==blob
    header=[];raw=[];seen_numeric=False
    for ln,l in enumerate(b.decode('ascii').splitlines(),1):
        if l.startswith('%') and not seen_numeric:header.append(l);continue
        assert l.strip() and not l.startswith('%'),(name,ln,'blank/noncontiguous header')
        seen_numeric=True;v=l.split(',');assert len(v)==10,(name,ln,len(v))
        d=tuple(Decimal(z.strip()) for z in v);assert all(z.is_finite() for z in d);raw.append(d)
    assert len(raw)>128 and len(header)==9 and 'Back-end CUI Encoder [counts]' in header[-1] and 'Back-end Futek Torque [counts]' in header[-1]
    t=[r[0] for r in raw];d=Counter(y-x for x,y in zip(t,t[1:]));assert min(d)>0
    assert len(d)==1 and next(iter(d))==Decimal('0.001'),(name,'nonuniform time; HOLD')
    assert all(r[j]==int(r[j]) for r in raw for j in (1,2))
    X=[(int(r[1]),int(r[2])) for r in raw]
    prov=dict(record=name,bytes=size,git_blob=blob,sha256=hashlib.sha256(b).hexdigest(),rows=len(X),columns=10,header_lines=len(header),invalid_rows=0,duplicate_timestamps=0,nonmonotonic_intervals=0,recorded_time_min=str(t[0]),recorded_time_max=str(t[-1]),recorded_time_step=str(next(iter(d))),nonstandard_steps=0,encoder_min=min(x[0] for x in X),encoder_max=max(x[0] for x in X),torque_min=min(x[1] for x in X),torque_max=max(x[1] for x in X),tool_label=header[1],time_unit_status='header ms conflicts with nominal 1kHz and numeric 0.001; use ordinal',calibration_status='nominal count mapping only; per-run uncertainty missing',admission='KEEP_LIMITED_RECORDED_COORDINATES',source_url=url)
    return X,prov

def archive(X):
    n=len(X);E=tuple(max(1,(max(x[j] for x in X)-min(x[j] for x in X)+199)//200) for j in (0,1));Y=[None]*n;K=[0]
    def visit(a,b):
        d=b-a;v=[tuple(sp.rnd(X[a][j]*(b-i)+X[b][j]*(i-a),d) for j in (0,1)) for i in range(a,b+1)]
        assert all(v[i-a][j]==round((X[a][j]*(b-i)+X[b][j]*(i-a))/d) for i in range(a,b+1) for j in (0,1))
        if any(abs(v[i-a][j]-X[i][j])>E[j] for i in range(a,b+1) for j in (0,1)):
            m=(a+b)//2;visit(a,m);visit(m,b)
        else:Y[a:b+1]=v;K.append(b)
    for a in range(0,n-1,128):visit(a,min(a+128,n-1))
    assert all(abs(x[j]-y[j])<=E[j] for x,y in zip(X,Y) for j in (0,1));assert all(X[k]==Y[k] for k in K);assert len(K)==len(set(K)) and K[0]==0 and K[-1]==n-1
    return E,K,Y

def analyze(name,X):
    n=len(X);E,K,Y=archive(X);known0=set(K);blocks=list(zip(K,K[1:]));P=[0];W=[0];R=[0]
    for i in range(n-1):P.append(P[-1]+sp.cross(X[i],X[i+1]));W.append(W[-1]+sp.work(X[i],X[i+1]));R.append(R[-1]+sp.work(Y[i],Y[i+1]))
    assert all(i64(v) for v in (*E,*[P[h]-P[l] for l,h in blocks]))
    checks=0
    @lru_cache(None)
    def bound(a,b):
        nonlocal checks
        if a==b:return (0,0)
        vs=[]
        for i in range(a,b+1):
            if i in (a,b) or i in known0:vs.append([X[i]])
            else:
                x,y=Y[i];vs.append([(x+s*E[0],y+t*E[1]) for s,t in itertools.product((-1,1),repeat=2)])
        z=forward(vs);assert z==sp.extrem(vs) and z[0]<=P[b]-P[a]<=z[1];checks+=1;return z
    for bl in blocks:bound(*bl)
    batches={'fixed':[((4*j+1)*(n-1)//40,(4*j+3)*(n-1)//40) for j in range(10)],'overlap':[((j+1)*(n-1)//12,(j+4)*(n-1)//12) for j in range(8)]}
    qrows=[];batchrows=[];cutrows=[];exact_checks=0
    for kind,qq in batches.items():
        q=[];endpts={i for a,b in qq for i in (a,b)}-known0;known=known0|endpts
        for idx,(a,b) in enumerate(qq):
            barelo=barehi=condlo=condhi=sharedlo=sharedhi=0
            for l,h in blocks:
                u,v=max(l,a),min(h,b)
                if u>=v:continue
                tot=P[h]-P[l];il,ih=bound(u,v);barelo+=il;barehi+=ih
                if (u,v)==(l,h):condlo+=tot;condhi+=tot;sharedlo+=tot;sharedhi+=tot;continue
                ol,oh=bound(l,u);pl,ph=bound(v,h);lo,hi=max(il,tot-oh-ph),min(ih,tot-ol-pl);assert lo<=P[v]-P[u]<=hi;condlo+=lo;condhi+=hi
                parts=[l,*sorted(i for i in endpts if l<i<h),h];il2=ih2=ol2=oh2=0
                for p,r in zip(parts,parts[1:]):
                    x,y=bound(p,r)
                    if u<=p and r<=v:il2+=x;ih2+=y
                    else:ol2+=x;oh2+=y
                lo2,hi2=max(il2,tot-oh2),min(ih2,tot-ol2);assert lo<=lo2<=P[v]-P[u]<=hi2<=hi;sharedlo+=lo2;sharedhi+=hi2
            corr=X[b][0]*X[b][1]-X[a][0]*X[a][1];z=sum((X[i+1][0]-X[i][0])*(X[i][1]+X[i+1][1]) for i in range(a,b));held=R[b]-R[a];assert z==W[b]-W[a]==corr-(P[b]-P[a]);assert i64(z)
            blo,bhi,clo,chi,slo,shi=corr-barehi,corr-barelo,corr-condhi,corr-condlo,corr-sharedhi,corr-sharedlo;assert blo<=clo<=slo<=z<=shi<=chi<=bhi
            tv=truth(z,held);assert tv==sp.judge(z,z,held);v0,v1,v2=(sp.judge(lo,hi,held) for lo,hi in ((blo,bhi),(clo,chi),(slo,shi)));assert all(v in (tv,'U') for v in (v0,v1,v2));assert v0=='U' or v0==v1;assert v1=='U' or v1==v2
            row=dict(name=name,kind=kind,query=idx,a=a,b=b,reference=z,held=held,bare_lower=blo,bare_upper=bhi,conditioned_lower=clo,conditioned_upper=chi,shared_lower=slo,shared_upper=shi,truth=tv,bare=v0,conditioned=v1,shared=v2,relative_error='' if z==0 else abs(held-z)/abs(z),direct_missing_rows=len(set(range(a,b+1))-known0),endpoint_rows=len({a,b}-known0));q.append(row);qrows.append(row)
        for obj in ('D','X'):
            req=[r for r in q if obj=='X' or r['conditioned']=='U'];modes=('inside','shorter','row','byte');inp=prior.plan_inputs(K,q,endpts,known,blocks,req);plans={m:prior.plan(endpts,inp,m) for m in modes}
            for l,h,U,ins,ep in inp:
                local={m:prior.choose(U,ins,ep,m) for m in modes};assert all(a<=v or U-a<=v for v in local.values() for a in ins)
                opts=[set().union(*(a if bit else U-a for a,bit in zip(ins,bits))) for bits in itertools.product((0,1),repeat=len(ins))];assert len(local['row'])==min(map(len,opts));assert prior.cost(ep|local['byte'])==min(prior.cost(ep|d) for d in opts)
                cutrows.append(dict(name=name,kind=kind,objective=obj,block_start=l,block_end=h,cuts=len(ins),unknown=len(U),side_choices=len(opts),**{m+'_rows':len(v) for m,v in local.items()},**{m+'_local_cost':prior.cost(ep|v) for m,v in local.items()}))
            for m,S in plans.items():exact_checks+=prior.verify(S,known,blocks,P,W,X,req,sp)
            assert len(plans['row'])<=min(len(plans[m]) for m in ('inside','shorter','byte'));assert prior.cost(plans['byte'])<=min(prior.cost(plans[m]) for m in ('inside','shorter','row'))
            init=20+20*len(K)+8*(len(K)-1);common=62+8*len(q);direct=set().union(*(set(range(r['a'],r['b']+1)) for r in q));missing=direct-known0
            batchrows.append(dict(name=name,kind=kind,objective=obj,queries=len(q),required=len(req),endpoint_rows=len(endpts),initial_bytes=init,direct_rows=len(direct),warm_direct_rows=len(missing),direct_bytes=common+4+prior.cost(direct),warm_direct_bytes=common+4+prior.cost(missing),trusted_scalar_bytes=common+8*len(q),**{m+'_rows':len(v) for m,v in plans.items()},**{m+'_warm_bytes':common+4+prior.cost(v) for m,v in plans.items()},**{m+'_cold_bytes':init+common+4+prior.cost(v) for m,v in plans.items()}))
    arc=dict(name=name,rows=n,knots=len(K),blocks=len(blocks),encoder_cap=E[0],torque_cap=E[1],max_encoder_error=max(abs(x[0]-y[0]) for x,y in zip(X,Y)),max_torque_error=max(abs(x[1]-y[1]) for x,y in zip(X,Y)),initial_bytes=20+20*len(K)+8*(len(K)-1),dp_reverse_forward_checks=checks,exact_support_query_checks=exact_checks)
    return arc,qrows,batchrows,cutrows

def main():
    p=argparse.ArgumentParser();p.add_argument('--raw-dir',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--download',action='store_true');a=p.parse_args();a.raw_dir.mkdir(parents=True,exist_ok=True);a.out.mkdir(parents=True,exist_ok=True);lock=json.loads((ROOT/'source_lock.json').read_text());sources=[];arc=[];q=[];batch=[];cut=[];fails=[]
    for record in lock['records']:
        try:X,prov=acquire(a.raw_dir,record,lock,a.download)
        except Exception as e:fails.append({'record':record[0],'reason':repr(e)});print('HOLD',record[0],repr(e),flush=True);continue
        sources.append(prov);r,qq,bb,cc=analyze(record[0],X);arc.append(r);q+=qq;batch+=bb;cut+=cc;print(record[0],r,'queries',len(qq),'PASS',flush=True)
    for name,rows in [('source_manifest',sources),('archive_summary',arc),('query_ledger',q),('batch_costs',batch),('cut_block_audit',cut),('rejected_records',fails)]:write_csv(a.out/(name+'.csv'),rows)
    assert len(q)==18*len(sources);assert len(batch)==4*len(sources)
    def aggregate(rr):
        return {k:sum(r[k] for r in rr) for k in rr[0] if k not in ('name','kind','objective')}|{'strict_row_wins_vs_shorter':sum(r['row_rows']<r['shorter_rows'] for r in rr),'strict_byte_wins_vs_shorter':sum(r['byte_warm_bytes']<r['shorter_warm_bytes'] for r in rr),'cold_shorter_wins_vs_direct':sum(r['shorter_cold_bytes']<r['direct_bytes'] for r in rr),'warm_shorter_wins_vs_direct':sum(r['shorter_warm_bytes']<r['warm_direct_bytes'] for r in rr)} if rr else {}
    status=dict(status='PASS_LIMITED' if len(sources)==8 else 'PARTIAL_HOLD',selected=8,admitted=len(sources),rejected=fails,rows=sum(r['rows'] for r in arc),knots=sum(r['knots'] for r in arc),dp_forward_reverse_checks=sum(r['dp_reverse_forward_checks'] for r in arc),exact_support_query_checks=sum(r['exact_support_query_checks'] for r in arc),cut_block_checks=len(cut),exhaustive_side_choices=sum(r['side_choices'] for r in cut),queries=len(q),batches=len(batch)//2,truth=dict(Counter(r['truth'] for r in q)),bare=dict(Counter(r['bare'] for r in q)),conditioned=dict(Counter(r['conditioned'] for r in q)),shared=dict(Counter(r['shared'] for r in q)),false_determinate=sum(r[m] not in (r['truth'],'U') for r in q for m in ('bare','conditioned','shared')),shared_new_resolutions=sum(r['conditioned']=='U' and r['shared']!='U' for r in q),shared_narrowed=sum(r['shared_upper']-r['shared_lower']<r['conditioned_upper']-r['conditioned_lower'] for r in q),zero_reference=sum(r['reference']==0 for r in q),aggregate={kind+'_'+obj:aggregate([r for r in batch if r['kind']==kind and r['objective']==obj]) for kind in ('fixed','overlap') for obj in ('D','X')})
    (a.out/'status.json').write_text(json.dumps(status,indent=2)+'\n');print(json.dumps(status,indent=2),flush=True)
if __name__=='__main__':main()
