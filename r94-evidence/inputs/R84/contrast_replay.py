"""R84 exact shared-endpoint contrast. Standard library only; inputs from source lock.
Usage: python contrast_replay.py --ucsd archive.zip --eth ETH_selected_review_bundle.zip --r82 R82.zip --r83 R83.zip --out replay_dir
"""
import argparse,csv,io,zipfile,hashlib,collections,itertools,json,random,math
from pathlib import Path
from functools import lru_cache
from fractions import Fraction
from decimal import Decimal
import steel_pilot as sp
import ucsd_replay as old

def sha(b):return hashlib.sha256(b).hexdigest()
def read_csv(b):return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def csvout(p,rows):
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def greed(lo,hi,w,T):
    if not len(lo)==len(hi)==len(w) or any(l>h for l,h in zip(lo,hi)) or not sum(lo)<=T<=sum(hi):raise ValueError('infeasible box-total')
    def opt(reverse):
        x=list(lo);r=T-sum(lo)
        for i in sorted(range(len(w)),key=lambda i:w[i],reverse=reverse):
            d=min(r,hi[i]-lo[i]);x[i]+=d;r-=d
        assert r==0 and sum(x)==T and all(l<=y<=h for l,y,h in zip(lo,x,hi))
        return sum(c*y for c,y in zip(w,x))
    return opt(False),opt(True)
def vertex_oracle(lo,hi,w,T):
    if not sum(lo)<=T<=sum(hi):raise ValueError('infeasible')
    if not lo:return (0,0)
    values=[]
    for j in range(len(lo)):
        ids=[i for i in range(len(lo)) if i!=j]
        for edge in itertools.product(*(set((lo[i],hi[i])) for i in ids)):
            xj=T-sum(edge)
            if lo[j]<=xj<=hi[j]:values.append(w[j]*xj+sum(w[i]*x for i,x in zip(ids,edge)))
    assert values
    return min(values),max(values)
def clipped(lo,hi,T,ind):
    L=sum(lo[i] for i in ind);U=sum(hi[i] for i in ind)
    ol=sum(lo[i] for i in range(len(lo)) if i not in ind);ou=sum(hi[i] for i in range(len(lo)) if i not in ind)
    a,b=max(L,T-ou),min(U,T-ol);assert a<=b
    return a,b

def inflation(lo,hi,T,m1,m2):
    # Exact post-hoc analytic diagnostic, not a new workload or threshold.
    cap={(0,0):0,(1,0):0,(0,1):0,(1,1):0}
    for l,h,i,j in zip(lo,hi,m1,m2):cap[i,j]+=h-l
    N,P,M,S=(cap[k] for k in ((0,0),(1,0),(0,1),(1,1)))
    R=T-sum(lo)
    def f(t):return min(S,max(t,0))-min(S,max(t-N,0))
    gl,gu=f(R-M),f(R-P)
    assert gl>=0 and gu>=0
    assert (gl>0)==(S>0 and N>0 and 0<R-M<S+N)
    assert (gu>0)==(S>0 and N>0 and 0<R-P<S+N)
    return gl,gu,S,N

def tests():
    ntest=0;rand=random.Random(58484)
    # Complete enumeration of a bounded, small integer class. Feasible vertices
    # integral for unit equality; enumeration is independent of greedy sorting.
    for n in range(1,4):
        for hi in itertools.product(range(3),repeat=n):
            lo=(0,)*n
            for w in itertools.product((-2,0,1),repeat=n):
                for T in range(sum(hi)+1):
                    vals=[sum(c*x for c,x in zip(w,p)) for p in itertools.product(*(range(h+1) for h in hi)) if sum(p)==T]
                    g=greed(lo,hi,w,T);assert g==(min(vals),max(vals))==vertex_oracle(lo,hi,w,T);ntest+=1
    for _ in range(2500):
        n=rand.randrange(1,7);lo=[rand.randrange(-8,9) for _ in range(n)];hi=[l+rand.randrange(7) for l in lo];T=rand.randrange(sum(lo),sum(hi)+1);w=[rand.randrange(-4,5) for _ in range(n)]
        g=greed(lo,hi,w,T);assert g==vertex_oracle(lo,hi,w,T);ntest+=1
        # Binary and signed disjoint-group extrema; both opposite-side
        # marginal extrema can be attained by the same greedy allocation.
        c=[rand.choice((-1,0,1)) for _ in range(n)];p=clipped(lo,hi,T,{i for i,v in enumerate(c) if v==1});m=clipped(lo,hi,T,{i for i,v in enumerate(c) if v==-1});assert greed(lo,hi,c,T)==(p[0]-m[1],p[1]-m[0])
    # Test the analytic gap against independently optimized pair marginals.
    for _ in range(5000):
        n=rand.randrange(1,8);lo=[rand.randrange(-8,9) for _ in range(n)];hi=[l+rand.randrange(7) for l in lo];T=rand.randrange(sum(lo),sum(hi)+1)
        m1=[rand.randrange(2) for _ in lo];m2=[rand.randrange(2) for _ in lo]
        A=greed(lo,hi,m1,T);B=greed(lo,hi,m2,T);C=vertex_oracle(lo,hi,[i-j for i,j in zip(m1,m2)],T)
        L,U,S,N=inflation(lo,hi,T,m1,m2);assert (L,U)==(C[0]-(A[0]-B[1]),A[1]-B[0]-C[1]);ntest+=1
    # Strict gap witness: one shared uncertain segment and one exterior
    # uncertain segment, with total fixed at 1, Q1=Q2=shared.
    # Each marginal [0,1], independent difference [-1,1], joint exactly 0.
    assert inflation([0,0],[1,1],1,[1,0],[1,0])[:2]==(1,1)
    for lo,hi,w,T in [([0],[1],[1],2),([0],[1],[-1],-1),([2],[1],[0],1)]:
        try:greed(lo,hi,w,T);raise AssertionError('invalid accepted')
        except ValueError:pass
    # strict synthetic nested contrast: total across three independent
    # segments = 1, each [0,1]. Positive outer components separated by
    # negative/zero center: individual outer marginals [0,1] each, sum [0,2],
    # exact joint [0,1]. Realizable geometry: each segment has fixed endpoints
    # (i,0),(i+1,0), middle row (i+1/2,y), y in [-1,0]; open sum=-y.
    lo=[0]*3;hi=[1]*3;T=1;w=[1,0,1];assert greed(lo,hi,w,T)==(0,1) and clipped(lo,hi,T,{0})==clipped(lo,hi,T,{2})==(0,1)
    # actual doubled coordinate fixture with three segments fixed (0,0),(2,0),(4,0),(6,0)
    # middle x odd, y in [-1,0]; determinant sum=-2*y. T=2.
    bs=[sp.extrem([[(2*i,0)],[(2*i+1,-1),(2*i+1,0)],[(2*i+2,0)]]) for i in range(3)];assert bs==[(0,2)]*3
    assert greed([0]*3,[2]*3,w,2)==(0,2)
    return ntest

def reconstruction(X,times):
    n=len(X);times=range(n) if times is None else times
    assert len(times)==n and all(b>a for a,b in zip(times,times[1:]))
    E=[max(1,(max(p[j] for p in X)-min(p[j] for p in X)+199)//200) for j in (0,1)];K=[0];Y=[None]*n
    def fill(a,b):
        d=times[b]-times[a];ys=[tuple(sp.rnd(X[a][j]*(times[b]-times[i])+X[b][j]*(times[i]-times[a]),d) for j in (0,1)) for i in range(a,b+1)]
        if any(abs(v-X[i][j])>E[j] for i,p in enumerate(ys,a) for j,v in enumerate(p)):
            m=(a+b)//2;fill(a,m);fill(m,b)
        else:Y[a:b+1]=ys;K.append(b)
    for a in range(0,n-1,128):fill(a,min(a+128,n-1))
    assert all(abs(v-Y[i][j])<=E[j] for i,p in enumerate(X) for j,v in enumerate(p))
    for a,b in zip(K,K[1:]):
        for i in range(a,b+1):
            if times is not None:
                assert Y[i]==tuple(round(Fraction(X[a][j])+Fraction(X[b][j]-X[a][j],times[b]-times[a])*(times[i]-times[a])) for j in (0,1))
    return K,E,Y

def paired(trace,group,X,times,qs,expected_knots,expected_caps,scales,locked_knots=None):
    n=len(X);K,E,Y=reconstruction(X,times);assert len(K)==expected_knots and E==expected_caps
    if locked_knots is not None:assert K==[int(r['knot']) for r in locked_knots] and all(X[i]==(int(r['x']),int(r['y'])) for i,r in zip(K,locked_knots))
    P=[0];W=[0];H=[0]
    for i in range(n-1):P.append(P[-1]+sp.cross(X[i],X[i+1]));W.append(W[-1]+sp.work(X[i],X[i+1]));H.append(H[-1]+sp.work(Y[i],Y[i+1]))
    checks=collections.Counter();result=[]
    for r in qs:
        a,b=int(r['a']),int(r['b']);assert W[b]-W[a]==int(r['reference']) and H[b]-H[a]==int(r['held']);checks['locked_single_queries']+=1
    @lru_cache(maxsize=None)
    def bounds(a,b):
        if a==b:return (0,0)
        vs=[[X[i]] if i in (a,b) else [(Y[i][0]+s*E[0],Y[i][1]+t*E[1]) for s in (-1,1) for t in (-1,1)] for i in range(a,b+1)]
        # Segment is entirely within one retained block. No interior knot.
        g=sp.extrem(vs);assert g==old.forward(vs);assert g[0]<=P[b]-P[a]<=g[1];checks['segment_dp']+=1;return g
    def f(i):return X[i][0]*X[i][1]
    by=collections.defaultdict(list)
    for r in qs:by[r['kind']].append(r)
    for kind,qq in by.items():
        for j,(r1,r2) in enumerate(zip(qq,qq[1:])):
            a,b,c,d=[int(r[k]) for r,k in [(r1,'a'),(r1,'b'),(r2,'a'),(r2,'b')]]
            endpoints=sorted({a,b,c,d});constant=f(d)-f(c)-f(b)+f(a)
            # Component signs are signs of determinant coefficients in D;
            # constant is accounted for once. Every edge in Q1 only +1,
            # Q2 only -1; shared edges zero. Merge adjacent equal nonzero.
            comp=[]
            for l,h in zip(endpoints,endpoints[1:]):
                w=int(a<=l and h<=b)-int(c<=l and h<=d)
                if not w:continue
                if comp and comp[-1][1]==l and comp[-1][2]==w:comp[-1]=(comp[-1][0],h,w)
                else:comp.append((l,h,w))
            m1=[0,0];m2=[0,0];B=[0,0];C=[0,0];blocks=0
            for l,h in zip(K,K[1:]):
                if not (max(l,a)<min(h,b) or max(l,c)<min(h,d)):continue
                cuts=[l]+[p for p in endpoints if l<p<h]+[h];seg=list(zip(cuts,cuts[1:]));T=P[h]-P[l]
                mask1=[int(a<=s and t<=b) for s,t in seg];mask2=[int(c<=s and t<=d) for s,t in seg];coef=[x-y for x,y in zip(mask1,mask2)]
                if len(seg)==1:lo=hi=[T]
                else:
                    assert len(seg)<=5
                    vals=[bounds(s,t) for s,t in seg];lo=[v[0] for v in vals];hi=[v[1] for v in vals];assert sum(lo)<=T<=sum(hi);blocks+=1
                p1=clipped(lo,hi,T,{i for i,w in enumerate(mask1) if w});p2=clipped(lo,hi,T,{i for i,w in enumerate(mask2) if w})
                assert p1==greed(lo,hi,mask1,T) and p2==greed(lo,hi,mask2,T);checks['marginal_clip']+=2
                for k in (0,1):m1[k]+=p1[k];m2[k]+=p2[k]
                for s,t,w in comp:
                    v=clipped(lo,hi,T,{i for i,(u,v) in enumerate(seg) if s<=u and v<=t});B[0]+=min(w*v[0],w*v[1]);B[1]+=max(w*v[0],w*v[1])
                v=greed(lo,hi,coef,T);assert v==vertex_oracle(lo,hi,coef,T);checks['block_vertex_oracle']+=1
                gl,gu,sc,nc=inflation(lo,hi,T,mask1,mask2)
                assert (gl,gu)==(v[0]-(p1[0]-p2[1]),p1[1]-p2[0]-v[1]);checks['inflation_identity']+=1
                checks['positive_shared_and_outside_capacity']+=int(sc>0 and nc>0);checks['positive_gap_lower']+=int(gl>0);checks['positive_gap_upper']+=int(gu>0)
                for k in (0,1):C[k]+=v[k]
            A=(constant+m1[0]-m2[1],constant+m1[1]-m2[0]);B=tuple(constant+x for x in B);C=tuple(constant+x for x in C)
            ref=(W[d]-W[c])-(W[b]-W[a]);assert ref==int(r2['reference'])-int(r1['reference'])
            for interval in (A,B,C):assert interval[0]<=ref<=interval[1]
            assert A[0]<=C[0]<=C[1]<=A[1] and B[0]<=C[0]<=C[1]<=B[1]
            # Under the original single-query info, all shared endpoints
            # can only strengthen the old margins.
            for r,l,h in [(r1,f(b)-f(a)-m1[1],f(b)-f(a)-m1[0]),(r2,f(d)-f(c)-m2[1],f(d)-f(c)-m2[0])]:
                assert int(r['conditioned_lower'])<=l<=int(r['reference'])<=h<=int(r['conditioned_upper'])
            truth=sp.sign(ref,ref);sA,sB,sC=[sp.sign(*v) for v in (A,B,C)];assert all(v in (truth,'?') for v in (sA,sB,sC))
            relation='overlap' if max(a,c)<min(b,d) else ('touch' if max(a,c)==min(b,d) else 'disjoint')
            result.append(dict(group=group,trace=trace,kind=kind,pair_index=j,a=a,b=b,c=c,d=d,relation=relation,components=len(comp),mixed_blocks=blocks,x_scale=scales[0],y_scale=scales[1],reference=ref,held=int(r2['held'])-int(r1['held']),A_lower=A[0],A_upper=A[1],B_lower=B[0],B_upper=B[1],C_lower=C[0],C_upper=C[1],A_width=A[1]-A[0],B_width=B[1]-B[0],C_width=C[1]-C[0],A_sign=sA,B_sign=sB,C_sign=sC,truth_sign=truth,B_nested_in_A=int(A[0]<=B[0]<=B[1]<=A[1])))
    return result,checks

def digest_zip(p,expected):
    assert sha(p.read_bytes())==expected;z=zipfile.ZipFile(p);assert z.testzip() is None;return z

def main():
    ap=argparse.ArgumentParser()
    for k in ('ucsd','eth','r82','r83','out'):ap.add_argument('--'+k,type=Path,required=True)
    a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    r82=digest_zip(a.r82,'9a381575c7d4832160a2187226d7a98fcb1ae0eee63ffc18fb42afa0a68b4082');r83=digest_zip(a.r83,'3bea35ecf9c6778fdde2e01a0ce9e7ef0598d3d172cf2cf788eb64a8fde4d569')
    zu=digest_zip(a.ucsd,'087fb4647344d07833f542475c71cb0c4d64b1f62b59cb44435cc1ad5cc99d46');ze=digest_zip(a.eth,'937e54e8bdb092c99355a46d30e840e47571b1dac73dc101f53bc44033e27fc9')
    t=tests();tot=collections.Counter();allrows=[]
    uadm=read_csv(r82.read('admission.csv'));uq=read_csv(r82.read('query_ledger.csv'));eq=read_csv(r83.read('results/query_ledger.csv'));eadm=read_csv(r83.read('results/admission.csv'));stats=read_csv(r83.read('results/trace_summary.csv'));knots=read_csv(r83.read('results/knots.csv'))
    for m in uadm:
        if m['status']!='KEEP_LIMITED_RECORDED_COORDINATES':continue
        name=m['specimen'];b=zu.read(name);assert sha(b)==m['sha256'];rs=read_csv(b);dc,fc=('disp(inch)','force(kips)') if m['category']=='BB' else ('disp(in)','force(kip)')
        x,xd=old.scaled([r[dc] for r in rs]);y,yd=old.scaled([r[fc] for r in rs]);assert (xd,yd)==(int(m['x_scale']),int(m['y_scale'])) and len(x)==int(m['rows']);q=[r for r in uq if r['specimen']==name]
        rows,checks=paired(name,'UCSD_'+m['category'],list(zip(x,y)),None,q,int(m['knots']),[int(m['cap_x']),int(m['cap_y'])],(xd,yd));tot.update(checks);allrows.extend(rows);print(name,len(rows),flush=True)
    man={m['source_member']:m for m in json.loads(ze.read('MEMBER_MANIFEST.json')) if m['bundle_member'].startswith('original_members/')}
    for m in eadm:
        if not m['admission'].startswith('KEEP_LIMITED'):continue
        trace=m['trace'];scope=m['scope'];mem=man[m['source_member']];b=ze.read(mem['bundle_member']);assert sha(b)==m['sha256'];lines=b.decode('latin1').splitlines()
        if scope=='raw_actuator':
            h=[s.strip().split(' CH=')[0] for s in lines[8].split('\t')];raw=[l.split('\t') for l in lines[35:] if l.strip()];ts,td=old.scaled([r[h.index('TIME1')].strip() for r in raw]);mode='recorded_time'
        else:
            h=[s.strip().split(' CH=')[0] for s in lines[4].split('\t')];raw=[l.split('\t') for l in lines[6:]][int(m['source_start'])-1:int(m['source_end'])];ts=None;mode='index'
        x,xd=old.scaled([r[h.index(m['x_channel'])].strip() for r in raw]);y,yd=old.scaled([r[h.index(m['y_channel'])].strip() for r in raw]);assert len(x)==int(m['rows']) and (xd,yd)==(int(m['x_scale']),int(m['y_scale']))
        st=next(r for r in stats if r['trace']==trace and r['mode']==mode);q=[r for r in eq if r['trace']==trace and r['mode']==mode];kk=[r for r in knots if r['trace']==trace and r['mode']==mode];rows,checks=paired(trace,'ETH_'+scope,list(zip(x,y)),ts,q,int(st['knots']),[int(st['cap_x']),int(st['cap_y'])],(xd,yd),kk);tot.update(checks);allrows.extend(rows);print(trace,len(rows),flush=True)
    csvout(a.out/'contrast_ledger.csv',allrows)
    def summarize(g):
        return dict(pairs=len(g),overlap=sum(r['relation']=='overlap' for r in g),touch=sum(r['relation']=='touch' for r in g),disjoint=sum(r['relation']=='disjoint' for r in g),A_resolved=sum(r['A_sign']!='?' for r in g),B_resolved=sum(r['B_sign']!='?' for r in g),C_resolved=sum(r['C_sign']!='?' for r in g),C_strict_vs_A=sum(r['C_width']<r['A_width'] for r in g),C_strict_vs_B=sum(r['C_width']<r['B_width'] for r in g),B_not_nested_A=sum(not r['B_nested_in_A'] for r in g),C_new_sign_vs_A=sum(r['A_sign']=='?' and r['C_sign']!='?' for r in g),C_new_sign_vs_B=sum(r['B_sign']=='?' and r['C_sign']!='?' for r in g),truth_zero=sum(r['truth_sign']=='0' for r in g),wrong_determinate=sum(r[p+'_sign'] not in (r['truth_sign'],'?') for r in g for p in 'ABC'))
    groups=collections.defaultdict(list)
    for r in allrows:groups[(r['group'],r['kind'])].append(r)
    summary={'synthetic_oracle_checks':t,**dict(tot),'groups':{'/'.join(k):summarize(v) for k,v in sorted(groups.items())},'all_descriptive':summarize(allrows)}
    (a.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2),flush=True)
if __name__=='__main__':main()
