"""R80-DEV2. Retrospective shared endpoint and byte model audit, stdlib only."""
import argparse, csv, json, itertools, hashlib, time, statistics, sys
from collections import defaultdict
from pathlib import Path

def write_csv(p, rows):
    if not rows:return
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def read_csv(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))
def runs(s):return sum(i-1 not in s for i in s)
def cost(s):return 16*len(s)+8*runs(s)
def classes(U,ins):
    d=defaultdict(set)
    for i in U:d[tuple(i in t for t in ins)].add(i)
    return d
def choose(U,ins,ep,mode):
    if mode=='inside':return set().union(*ins)
    if mode=='shorter':return set().union(*(t if len(t)<=len(U-t) else U-t for t in ins))
    d=classes(U,ins)
    if not d:return set()
    if mode=='row':s=min(d,key=lambda k:(-len(d[k]),k))
    else:s=min(d,key=lambda k:(cost(ep|(U-d[k])),len(U-d[k]),k))
    return U-d[s]
def solve_segments(K, X, q, sp):
    n=len(X);E=[max(1,(max(p[j] for p in X)-min(p[j] for p in X)+199)//200) for j in (0,1)]
    Y=[None]*n
    for l,h in zip(K,K[1:]):
        for i in range(l,h+1):Y[i]=tuple(sp.rnd(X[l][j]*(h-i)+X[h][j]*(i-l),h-l) for j in (0,1))
    assert all(abs(p[j]-Y[i][j])<=E[j] for i,p in enumerate(X) for j in (0,1))
    ep={i for r in q for i in (r['a'],r['b'])}-set(K);known=set(K)|ep
    P=[0]; W=[0]
    for a,b in zip(X,X[1:]):P.append(P[-1]+sp.cross(a,b));W.append(W[-1]+sp.work(a,b))
    blocks=list(zip(K,K[1:])); bmap={}
    def verts(i):
        if i in known:return [X[i]]
        x,y=Y[i];return [(x+a*E[0],y+b*E[1]) for a in (-1,1) for b in (-1,1)]
    def forward(a,b):
        prev=verts(a);L=[0];H=[0]
        for i in range(a+1,b+1):
            nex=verts(i);cols=[[sp.cross(v,w) for v in prev] for w in nex]
            L,H=[min(x+y for x,y in zip(L,c)) for c in cols],[max(x+y for x,y in zip(H,c)) for c in cols];prev=nex
        return min(L),max(H)
    for l,h in blocks:
        if not any(max(l,r['a'])<min(h,r['b']) and (r['a']>l or r['b']<h) for r in q):continue
        p=[l,*sorted(i for i in ep if l<i<h),h]
        parts=[(a,b,*forward(a,b)) for a,b in zip(p,p[1:])]
        assert all(lo<=P[b]-P[a]<=hi for a,b,lo,hi in parts)
        bmap[l,h]=parts
    out=[]
    for r in q:
        a,b=r['a'],r['b'];lo=hi=0
        for l,h in blocks:
            u,v=max(a,l),min(b,h)
            if u>=v:continue
            total=P[h]-P[l]
            if (u,v)==(l,h):lo+=total;hi+=total;continue
            parts=bmap[l,h];inside=[t for t in parts if u<=t[0] and t[1]<=v];outside=[t for t in parts if t not in inside]
            assert inside and inside[0][0]==u and inside[-1][1]==v
            il,ih=sum(t[2] for t in inside),sum(t[3] for t in inside);ol,oh=sum(t[2] for t in outside),sum(t[3] for t in outside)
            lo+=max(il,total-oh);hi+=min(ih,total-ol)
        corr=X[b][0]*X[b][1]-X[a][0]*X[a][1];lb,ub=corr-hi,corr-lo
        assert r['conditioned_lower']<=lb<=r['reference']<=ub<=r['conditioned_upper'];assert W[b]-W[a]==r['reference']
        verdict=sp.judge(lb,ub,r['held']);assert verdict in ('U',r['truth']);assert r['conditioned']=='U' or verdict==r['conditioned']
        out.append(dict(name=r['name'],kind=r['kind'],a=a,b=b,truth=r['truth'],old_verdict=r['conditioned'],new_verdict=verdict,old_lower=r['conditioned_lower'],old_upper=r['conditioned_upper'],new_lower=lb,new_upper=ub,old_width=r['conditioned_upper']-r['conditioned_lower'],new_width=ub-lb))
    return ep,known,blocks,P,W,out

def plan_inputs(K,q,ep,known,blocks,required):
    inp=[]
    for l,h in blocks:
        cuts=[(max(l,r['a']),min(h,r['b'])) for r in required if max(l,r['a'])<min(h,r['b']) and (max(l,r['a']),min(h,r['b']))!=(l,h)]
        if not cuts:continue
        U=set(range(l+1,h))-known;ins=[set(range(a+1,b))&U for a,b in cuts];localep={i for i in ep if l<i<h};inp.append((l,h,U,ins,localep))
    return inp

def plan(ep, inp, mode):
    S=set(ep)
    for l,h,U,ins,localep in inp:S.update(choose(U,ins,localep,mode))
    return S

def verify(S,known,blocks,P,W,X,required,sp):
    have=known|S;count=0
    for r in required:
        a,b=r['a'],r['b'];z=0
        assert a in have and b in have
        for l,h in blocks:
            u,v=max(a,l),min(b,h)
            if u>=v:continue
            def edge(i,j):
                assert set(range(i,j+1))<=have
                return sum(sp.cross(X[k],X[k+1]) for k in range(i,j))
            if (u,v)==(l,h):z+=P[h]-P[l]
            elif set(range(u,v+1))<=have:z+=edge(u,v)
            else:z+=P[h]-P[l]-edge(l,u)-edge(v,h)
        val=X[b][0]*X[b][1]-X[a][0]*X[a][1]-z
        assert val==W[b]-W[a]==r['reference'];assert sp.judge(val,val,r['held'])==r['truth'];count+=1
    return count

def finite_test():
    total=better=0; witness=None
    for n in range(7):
        A=set(range(n));intervals=[set()]+[set(range(i,j+1)) for i in range(n) for j in range(i,n)]
        for mask in range(1<<n):
            ep={i for i in A if mask>>i&1};U=A-ep;u=sorted(U)
            feasible=[{i for k,i in enumerate(u) if m>>k&1} for m in range(1<<len(u))]
            for a,b in itertools.combinations_with_replacement(intervals,2):
                ins=[a&U,b&U];byte=choose(U,ins,ep,'byte');row=choose(U,ins,ep,'row')
                brute=min(cost(ep|d) for d in feasible if all(t<=d or U-t<=d for t in ins))
                assert cost(ep|byte)==brute<=cost(ep|row);total+=1
                if brute<cost(ep|row):
                    better+=1
                    if witness is None:witness=dict(n=n,endpoints=sorted(ep),inside=[sorted(t) for t in ins],row_plan=sorted(ep|row),byte_plan=sorted(ep|byte),row_cost=cost(ep|row),byte_cost=brute)
    return dict(patterns=total,strict_byte_improvements=better,witness=witness)

def main():
    p=argparse.ArgumentParser();p.add_argument('--baseline',type=Path,required=True);p.add_argument('--raw',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();sys.path.insert(0,str(a.baseline));import batch_audit as ba;import steel_pilot as sp
    a.out.mkdir(parents=True,exist_ok=True);K=ba.read_knots();Q=ba.parse_q(ba.readcsv(a.baseline/'exact_query_ledger.csv'));rows=[];dec=[];times=[];checks=0;blockchecks=0
    for name,k in K.items():
        X,sha=ba.raw_source(name,a.raw,False);assert ba.derive_knots(X)==k
        for kind in ('fixed','return'):
            q=[r for r in Q if r['name']==name and r['kind']==kind]
            if not q:continue
            ep,known,blocks,P,W,out=solve_segments(k,X,q,sp);dec+=out
            for obj in ('D','X','D_shared'):
                req=[r for r,o in zip(q,out) if obj=='X' or (obj=='D' and r['conditioned']=='U') or (obj=='D_shared' and o['new_verdict']=='U')]
                inp=plan_inputs(k,q,ep,known,blocks,req);plans={m:plan(ep,inp,m) for m in ('inside','shorter','row','byte')}
                # Compare original D/X plans field for field to the R80 reference.
                if obj!='D_shared':
                    c,s,_=ba.batch(k,q,obj);assert [len(plans[m]) for m in ('inside','shorter','row')]==s[4:7]
                    assert [4+cost(plans[m])+62+8*len(q) for m in ('inside','shorter','row')]==s[10:13]
                for l,h,U,ins,localep in inp:
                    d=classes(U,ins);opt=choose(U,ins,localep,'byte');assert all(t<=opt or U-t<=opt for t in ins)
                    if d:assert cost(localep|opt)==min(cost(localep|(U-v)) for v in d.values())
                    blockchecks+=1
                for m,S in plans.items():checks+=verify(S,known,blocks,P,W,X,req,sp)
                assert cost(plans['byte'])<=min(cost(plans[m]) for m in ('inside','shorter','row'))
                init=20+20*len(k)+8*(len(k)-1);common=62+8*len(q);direct=set().union(*(set(range(r['a'],r['b']+1)) for r in q))
                rows.append(dict(name=name,kind=kind,objective=obj,queries=len(q),required=len(req),endpoint_rows=len(ep),direct_bytes=common+4+cost(direct),trusted_scalar_bytes=common+8*len(q),**{m+'_rows':len(S) for m,S in plans.items()},**{m+'_warm_bytes':common+4+cost(S) for m,S in plans.items()},**{m+'_cold_bytes':init+common+4+cost(S) for m,S in plans.items()}))
                if obj in ('D','X'):
                    for rep in range(5):
                        modes=['shorter','row','byte'];modes=modes[rep%3:]+modes[:rep%3]
                        for m in modes:
                            t=time.perf_counter_ns();got=plan(ep,inp,m);dt=time.perf_counter_ns()-t;assert got==plans[m];times.append(dict(name=name,kind=kind,objective=obj,mode=m,rep=rep,ns=dt))
        print(name,'PASS',flush=True)
    f=finite_test();write_csv(a.out/'shared_endpoint_query_ledger.csv',dec);write_csv(a.out/'batch_costs.csv',rows);write_csv(a.out/'planning_timing.csv',times)
    ag={}
    for o in ('D','X','D_shared'):
        rr=[r for r in rows if r['objective']==o];ag[o]={k:sum(r[k] for r in rr) for k in rr[0] if k not in ('name','kind','objective')};ag[o]['byte_wins_vs_row']=sum(r['byte_warm_bytes']<r['row_warm_bytes'] for r in rr);ag[o]['byte_wins_vs_shorter']=sum(r['byte_warm_bytes']<r['shorter_warm_bytes'] for r in rr)
    status=dict(queries=len(dec),initial_resolved=sum(r['old_verdict']!='U' for r in dec),shared_resolved=sum(r['new_verdict']!='U' for r in dec),newly_resolved=sum(r['old_verdict']=='U' and r['new_verdict']!='U' for r in dec),width_strictly_reduced=sum(r['new_width']<r['old_width'] for r in dec),false_decisions=sum(r['new_verdict'] not in ('U',r['truth']) for r in dec),exact_support_query_checks=checks,real_cut_block_cost_checks=blockchecks,finite=f,timing_runs=len(times),timing_median_ns={m:statistics.median(r['ns'] for r in times if r['mode']==m) for m in ('shorter','row','byte')},aggregate=ag)
    (a.out/'status.json').write_text(json.dumps(status,indent=2)+'\n');print(json.dumps(status,indent=2))
if __name__=='__main__':main()
