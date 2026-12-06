#!/usr/bin/env python3
"""Retrospective exact cardinality identification from frozen query-support counts.
Requires Python 3.10+, NumPy and SciPy. No raw payload, no network.
"""
import argparse, csv, hashlib, io, itertools, json, math, zipfile
from pathlib import Path
from fractions import Fraction as F
from collections import defaultdict
import numpy as np
from scipy.optimize import linprog, milp, Bounds, LinearConstraint
import scipy
BASE='e7518e948d6b1d6133aa86ae03f19fa93698d95534acc266062acb904684ef1f'
SOURCES={'UPC Jacket':'56H4_GTR_R64_E1_External_Pilot_PRIVATE_Evidence.zip','Hell Bridge':'56H4_GTR_R64_E2_HellBridge_Partition_Replay_PRIVATE.zip'}
METRICS=['abs','square','exceedance']
POLICIES=['primary_1pct','sensitivity_5pct']
def sha(b):return hashlib.sha256(b).hexdigest()
def verify(z):
    assert z.testzip() is None
    n=0
    for l in z.read('SHA256SUMS.txt').decode().splitlines():
        if l.strip():
            h,p=l.split('  ',1);assert sha(z.read(p))==h,p;n+=1
    return n
def read(z,n):return list(csv.DictReader(io.StringIO(z.read(n).decode('utf-8-sig'))))
def key(r):return r['record'],r['policy'],int(r['parent'])
def write(p,rows):
    with p.open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def ub(n):return 164+24*n if n else 0

def model(p,q):
    d=int(p['rows'])-1;m=d+1-int(p['knots']);assert 0<=m<=d-1
    W=[(j*d//8,(j+4)*d//8) for j in range(5)]
    pairs={f'{i}-{j}':(W[i],W[j]) for i,j in itertools.combinations(range(5),2)}
    pairs.update({'first-full':(W[0],(0,d)),'middle-full':(W[2],(0,d))})
    ends=sorted({x for pair in pairs.values() for w in pair for x in w}|{0,d});a=ends[:-1];b=ends[1:];n=len(a);assert n==8
    # e_j: threshold-uncertain missing rows; v_j: other missing rows.
    # Last endpoint is retained; first index is retained, thus first atom has one less capacity.
    capacity=np.array([y-x-(x==0) for x,y in zip(a,b)],dtype=int)
    C=np.concatenate((np.eye(n,dtype=int),np.eye(n,dtype=int)),axis=1)
    A=[np.ones(2*n,dtype=int)];B=[m]
    unions={mth:{'all':np.zeros(n,dtype=bool),'ex':np.zeros(n,dtype=bool)} for mth in ('ind','coupled')}
    assert len(q)==36 and {(r['metric'],r['query']) for r in q}==set(itertools.product(METRICS,pairs))
    for r in q:
        assert r['base']==p['base'] and r['source']==p['source']
        X,Y=pairs[r['query']];assert r['A']==f'{X[0]}:{X[1]}' and r['B']==f'{Y[0]}:{Y[1]}'
        ia=np.array([X[0]<=i<X[1] for i in a]);ib=np.array([Y[0]<=i<Y[1] for i in a]);coef=(Y[1]-Y[0])*ia.astype(int)-(X[1]-X[0])*ib.astype(int)
        sup={'ind':ia|ib,'coupled':coef!=0}
        assert np.all(~sup['coupled']|sup['ind'])
        assert 0<=int(r['coupled_rows'])<=int(r['ind_rows'])<=m
        for method,s in sup.items():
            count=int(r[method+'_rows']);initial=int(r[method+'_initial']);cost=int(r[method+'_bytes']);assert initial in (0,1)
            assert (count==0)==(initial==1)==(cost==0);assert 0<=cost<=ub(count)
            if initial:continue
            ex=r['metric']=='exceedance';A.append(np.r_[s,np.zeros(n,dtype=bool) if ex else s].astype(int));B.append(count)
            unions[method]['ex' if ex else 'all']|=s
    A=np.array(A,dtype=int);B=np.array(B,dtype=int)
    def obj(u):return np.r_[u['all']|u['ex'],u['all']].astype(int)
    ind=obj(unions['ind']);joint=obj(unions['coupled']);assert np.all(joint<=ind)
    return A,B,C,capacity,{'coupled':joint,'ind':ind,'difference':ind-joint},ends

def solve(A,B,C,D,c):
    # For minimum c^T x. A rational dual yields a mathematically valid lower bound.
    r=linprog(c,A_ub=C,b_ub=D,A_eq=A,b_eq=B,bounds=(0,None),method='highs')
    assert r.success,r.message
    y=[F(float(v)).limit_denominator(100000) for v in r.eqlin.marginals];z=[F(float(v)).limit_denominator(100000) for v in r.ineqlin.marginals]
    assert all(v<=0 for v in z)
    assert all(sum(F(int(A[i,j]))*v for i,v in enumerate(y))+sum(F(int(C[i,j]))*v for i,v in enumerate(z))<=int(c[j]) for j in range(len(c)))
    dual=sum(int(b)*v for b,v in zip(B,y))+sum(int(d)*v for d,v in zip(D,z));lb=math.ceil(dual)
    def valid(x):return np.all(x>=0) and np.array_equal(A@x,B) and np.all(C@x<=D)
    x=np.rint(r.x).astype(int)
    if not valid(x) or int(c@x)!=lb:
        rr=milp(c,integrality=np.ones(len(c)),bounds=Bounds(0,np.inf),constraints=[LinearConstraint(A,B,B),LinearConstraint(C,-np.inf,D)],options={'mip_rel_gap':0.0});assert rr.success,rr.message;x=np.rint(rr.x).astype(int);assert valid(x)
    # Do not claim exactness from solver status alone.
    val=int(c@x);assert val>=lb
    return {'bound':lb,'witness':val,'exact':val==lb,'dual':str(dual),'y':[str(v) for v in y],'z':[str(v) for v in z],'x':x.tolist()}

def run(path,out):
    raw=path.read_bytes();assert sha(raw)==BASE
    rows=[];certs=[];checks=defaultdict(int);inputs={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        checks['manifest_R65']=verify(z)
        for source,fn in SOURCES.items():
            with zipfile.ZipFile(io.BytesIO(z.read(fn))) as e:
                checks['manifest_'+source]=verify(e)
                code=e.read('external_transfer.py').decode();mathcode=e.read('query_math.py').decode()
                for s in ['K={0,n-1}','interval=(hy,hy) if i in ks','max_err<=e2','Q1=[] if vc is not None else','Q0=[] if vi is not None else','struct.Struct(\'<4s32s32sBBIQ\')','struct.pack(\'<Idd\'','gzip.compress(b,compresslevel=9,mtime=0)']:assert s in code,s
                for s in ['[(l*l,u*u) for l,u in V]','[(int(l>tau),int(u>tau)) for l,u in V]']:assert s in mathcode,s
                for n in ['external_transfer.py','query_math.py','results/comparison_ledger.csv','results/parent_witness.csv']:inputs[f'{source}/{n}']=sha(e.read(n))
                pp={key(p):p for p in read(e,'results/parent_witness.csv')};qq=defaultdict(list)
                for r in read(e,'results/comparison_ledger.csv'):qq[key(r)].append(r)
                assert pp.keys()==qq.keys();assert len(pp)==(80 if source=='UPC Jacket' else 240)
                for k,p in sorted(pp.items()):
                    q=qq[k];assert p['verified']=='PASS' and F(p['tolerance'])>0
                    A,B,C,D,objs,ends=model(p,q);m=int(B[0]);nq=len(q);checks['comparisons']+=nq
                    r=dict(source=source,record=k[0],policy=k[1],parent=k[2],missing_rows=m,ind_query_rows=sum(int(x['ind_rows']) for x in q),coupled_query_rows=sum(int(x['coupled_rows']) for x in q),ind_no_cache_bytes=sum(int(x['ind_bytes']) for x in q),coupled_no_cache_bytes=sum(int(x['coupled_bytes']) for x in q),full_missing_upper_bytes=ub(m))
                    cdict={'source':source,'record':k[0],'policy':k[1],'parent':k[2],'atom_ends':ends,'A':A.tolist(),'B':B.tolist(),'C':C.tolist(),'D':D.tolist(),'objectives':{}}
                    for name,c in objs.items():
                        lo=solve(A,B,C,D,c);hi=solve(A,B,C,D,-c)
                        lb=lo['bound'];upper=-hi['bound'];assert 0<=lb<=lo['witness']<=upper<=m and lb<=-hi['witness']<=upper
                        r[name+'_union_lo']=lb;r[name+'_union_hi']=upper;r[name+'_min_attained']=int(lo['exact']);r[name+'_max_attained']=int(hi['exact']);checks['rational_duals']+=2;checks['certified_attained_extrema']+=int(lo['exact'])+int(hi['exact'])
                        cdict['objectives'][name]={'c':c.tolist(),'min':lo,'negated_min':hi}
                    assert r['coupled_union_lo']<=r['ind_union_lo'] and r['coupled_union_hi']<=r['ind_union_hi']
                    assert max(int(x['coupled_rows']) for x in q)<=r['coupled_union_lo']<=r['coupled_union_hi']<=min(m,r['coupled_query_rows'])
                    assert max(int(x['ind_rows']) for x in q)<=r['ind_union_lo']<=r['ind_union_hi']<=min(m,r['ind_query_rows'])
                    for method in ('coupled','ind'):
                        r[method+'_union_upper_bytes']=ub(r[method+'_union_hi'])
                        r[method+'_repeat_rows_avoided_lb']=r[method+'_query_rows']-r[method+'_union_hi']
                    rows.append(r);certs.append(cdict)
    assert len(rows)==320 and checks['comparisons']==11520
    def summarize(g):
        cols=['missing_rows','ind_query_rows','coupled_query_rows','ind_no_cache_bytes','coupled_no_cache_bytes','full_missing_upper_bytes','ind_union_lo','ind_union_hi','coupled_union_lo','coupled_union_hi','difference_union_lo','difference_union_hi','coupled_union_upper_bytes','ind_union_upper_bytes']
        r={c:sum(x[c] for x in g) for c in cols};r['parents']=len(g);r['coupled_union_identified']=sum(x['coupled_union_lo']==x['coupled_union_hi'] for x in g);r['ind_union_identified']=sum(x['ind_union_lo']==x['ind_union_hi'] for x in g);r['difference_identified']=sum(x['difference_union_lo']==x['difference_union_hi'] for x in g);r['coupled_union_full_certain']=sum(x['coupled_union_lo']==x['missing_rows'] for x in g);r['union_equal_certain']=sum(x['difference_union_hi']==0 for x in g);r['coupled_union_strict_smaller_certain']=sum(x['difference_union_lo']>0 for x in g);r['coupled_union_saving_vs_no_cache_certified_parents']=sum(x['coupled_union_upper_bytes']<x['coupled_no_cache_bytes'] for x in g);r['coupled_union_saving_vs_no_cache_lb_pct']=100*(1-r['coupled_union_upper_bytes']/r['coupled_no_cache_bytes']) if r['coupled_no_cache_bytes'] else None;r['coupled_union_vs_full_rows_saving_lb_pct']=100*(1-r['coupled_union_hi']/r['missing_rows']) if r['missing_rows'] else None;r['coupled_union_vs_ind_rows_saving_lb_pct']=100*r['difference_union_lo']/r['ind_union_hi'] if r['ind_union_hi'] else None;r['coupled_repeat_rows_avoided_lb_pct']=100*(1-r['coupled_union_hi']/r['coupled_query_rows']) if r['coupled_query_rows'] else None
        return r
    cohorts=[dict(source=s,policy=p,**summarize([x for x in rows if x['source']==s and x['policy']==p])) for s in SOURCES for p in POLICIES]
    records=[dict(source=s,policy=p,record=r,**summarize([x for x in rows if (x['source'],x['policy'],x['record'])==(s,p,r)])) for s,p,r in sorted({(x['source'],x['policy'],x['record']) for x in rows})]
    out.mkdir(parents=True,exist_ok=False);write(out/'parent_union_bounds.csv',rows);write(out/'cohort_summary.csv',cohorts);write(out/'record_summary.csv',records)
    (out/'certificates.json').write_text(json.dumps(certs,separators=(',',':'))+'\n')
    (out/'audit.json').write_text(json.dumps({'baseline_sha256':BASE,'checks':dict(checks),'input_sha256':inputs,'numpy':np.__version__,'scipy':scipy.__version__,'status':'PASS_LEDGER_IDENTIFICATION','scope':'Exact rational dual bounds and feasible integer aggregate witnesses; no recovered row identities, raw data, adaptive replay or measured batched packets. Raw packet upper bound conditional on same 82-byte headers and parent-scoped union authorization.','cohorts':cohorts},indent=2,sort_keys=True)+'\n')
    print(json.dumps({'checks':dict(checks),'cohorts':cohorts},indent=2))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('r65',type=Path);ap.add_argument('output',type=Path);a=ap.parse_args();run(a.r65,a.output)
