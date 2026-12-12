"""R80-DEV1 batch-saturation proof and independent retained-index replay.
Full raw replay optional: --raw-dir with --download if needed. Stdlib only.
"""
import argparse, base64, csv, itertools, json, zlib, hashlib, urllib.request, urllib.parse
from collections import defaultdict, Counter
from pathlib import Path
import steel_pilot as sp
ROOT=Path(__file__).resolve().parent

def readcsv(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))
def writecsv(p,rows):
    with p.open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def read_knots():
    out={}
    for line in (ROOT/'knot_gaps_base64.txt').read_text().splitlines():
        name,n,k,c,s=line.split();b=base64.b64decode(s,validate=True)
        assert len(b)==int(k) and sum(b)+1==int(n) and all(1<=x<=128 for x in b) and f'{zlib.crc32(b):08x}'==c
        out[name]=[0,*itertools.accumulate(b)]
    assert len(out)==12 and sum(map(len,out.values()))==5391 and sum(v[-1]+1 for v in out.values())==436790
    return out

def select(U,inside):
    """The remaining unknown rows must all have one membership signature."""
    U=set(U);inside=[set(s) for s in inside]; assert all(s<=U for s in inside)
    I=set().union(*inside)
    local=set().union(*(s if len(s)<=len(U-s) else U-s for s in inside))
    classes=defaultdict(set)
    for i in U:classes[tuple(i in s for s in inside)].add(i)
    keep=min(classes,key=lambda sig:(-len(classes[sig]),sig)) if classes else ()
    joint=U-classes.get(keep,set())
    assert all(s<=joint or U-s<=joint for s in inside)
    assert len(joint)<=min(len(I),len(local))
    return I,local,joint,classes,keep

def brute(U,inside):
    U=set(U);ins=[set(s) for s in inside]
    return min(len(set().union(*(s if bit else U-s for s,bit in zip(ins,bits)))) for bits in itertools.product([0,1],repeat=len(ins)))

def exhaustive():
    """All unordered 1–3-cut multisets on 0..8 ordered unknown rows, including empty/full."""
    counts=[];witness=None
    for n in range(9):
        U=set(range(n)); intervals=[set()]+[set(range(a,b+1)) for a in range(n) for b in range(a,n)]
        for q in range(1,4):
            checked=better=0
            for A in itertools.combinations_with_replacement(intervals,q):
                I,L,J,_,_=select(U,A)
                assert len(J)==brute(U,A)
                checked+=1;better+=len(J)<len(L)
                if len(J)<len(L) and witness is None:witness=dict(U=sorted(U),inside=[sorted(s) for s in A],inside_union=sorted(I),shorter_union=sorted(L),joint_union=sorted(J))
            counts.append(dict(unknown_rows=n,cuts=q,patterns=checked,strict_improvements=better))
    return counts,witness

def support_cost(S):return sp.run_size(S)
def parse_q(q):return [{**r,**{k:int(r[k]) for k in ('a','b','reference','held','conditioned_lower','conditioned_upper','endpoint_rows','extra_rows')}} for r in q]
def batch(K,q,obj,source=None):
    known=set(K);q=parse_q(q);ep={i for r in q for i in (r['a'],r['b'])}-known;base=known|ep
    req=[r for r in q if obj=='X' or r['conditioned']=='U'];blocks=list(zip(K,K[1:]));by=defaultdict(list)
    for r in req:
        for l,h in blocks:
            a,b=max(l,r['a']),min(h,r['b'])
            if a<b and (a,b)!=(l,h):by[l,h].append((a,b))
    plans=[ep.copy(),ep.copy(),ep.copy()];bd=[]
    for (l,h),cs in by.items():
        U=set(range(l+1,h))-base;inside=[set(range(a+1,b))&U for a,b in cs]
        I,L,J,classes,keep=select(U,inside)
        assert len(J)==brute(U,inside)
        for S,add in zip(plans,[I,L,J]):S.update(add)
        bd.append(dict(block_start=l,block_end=h,cuts=len(cs),unknown=len(U),inside_union=len(I),shorter_union=len(L),joint_union=len(J),kept_class=len(classes.get(keep,set())),signature=''.join(map(lambda x:str(int(x)),keep)),signature_sizes=json.dumps({''.join(str(int(x)) for x in s):len(v) for s,v in classes.items()},sort_keys=True)))
    # Verify the plan using source-blind availability rules for every requested cut.
    for S in plans:
        have=known|S
        for r in req:
            assert {r['a'],r['b']}<=have
            for l,h in blocks:
                a,b=max(l,r['a']),min(h,r['b'])
                if a<b and (a,b)!=(l,h):assert set(range(a,b+1))<=have or (set(range(l,a+1))|set(range(b,h+1)))<=have
    # Optional raw replay: only read disclosed rows, or use trusted source block totals.
    if source is not None:
        P=[0]; V=[0]
        for p,s in zip(source,source[1:]):P.append(P[-1]+sp.cross(p,s));V.append(V[-1]+sp.work(p,s))
        totals={(l,h):P[h]-P[l] for l,h in blocks}
        for S in plans:
            have=known|S
            def edge(a,b):
                assert set(range(a,b+1))<=have
                return sum(sp.cross(source[i],source[i+1]) for i in range(a,b))
            for r in req:
                a,b=r['a'],r['b'];total=0
                for l,h in blocks:
                    u,v=max(l,a),min(h,b)
                    if u>=v:continue
                    if (u,v)==(l,h):total+=totals[l,h]
                    elif set(range(u,v+1))<=have:total+=edge(u,v)
                    else:total+=totals[l,h]-edge(l,u)-edge(v,h)
                z=source[b][0]*source[b][1]-source[a][0]*source[a][1]-total
                assert z==V[b]-V[a]==r['reference'] and sp.judge(z,z,r['held'])==r['truth']
            for r in q:
                if r not in req:assert r['conditioned']==r['truth']!='U'
    init=20+20*len(K)+8*(len(K)-1);common=62+8*len(q);allrows=set().union(*(set(range(r['a'],r['b']+1)) for r in q))
    assert all(-(1<<63)<=r['reference']<(1<<63) for r in q)
    warm=[common+support_cost(S) for S in plans];cold=[init+v for v in warm]
    stats=[len(req),len(by),sum(b['cuts']>1 for b in bd),sum(b['joint_union']<b['shorter_union'] for b in bd),*map(len,plans),*cold,*warm,int(len(plans[2])<len(plans[1])),int(warm[2]>warm[1])]
    commonstats=[len(q),len(ep),len(allrows),common+support_cost(allrows),common+8*len(q),init]
    return commonstats,stats,bd

def raw_source(name,rawdir,download):
    _,sha,size,n=next(x for x in sp.LOCK if x[0]==name);p=rawdir/(name+'.txt')
    if not p.exists() and download:
        url=f'https://raw.githubusercontent.com/{sp.REPO}/{sp.REV}/'+urllib.parse.quote('Cravero et al (2020)/'+name+'.txt',safe='/')
        with urllib.request.urlopen(url,timeout=90) as f:b=f.read(size+1)
        assert len(b)==size and sp.gitsha(b)==sha;p.write_bytes(b)
    b=p.read_bytes();assert len(b)==size and sp.gitsha(b)==sha;lines=b.decode('ascii').splitlines();assert lines.pop(0)=='Rotation\tBase moment [kN.m]\tAxial Disp. [mm]' and len(lines)==n
    X=[(sp.dec(l.split('\t')[0],8),sp.dec(l.split('\t')[1],4)) for l in lines]
    return X,hashlib.sha256(b).hexdigest()
def derive_knots(X):
    n=len(X);E=[max(1,(max(x[j] for x in X)-min(x[j] for x in X)+199)//200) for j in range(2)];K=[0]
    def visit(a,b):
        if any(abs(sp.rnd(X[a][j]*(b-i)+X[b][j]*(i-a),b-a)-X[i][j])>E[j] for i in range(a,b+1) for j in (0,1)):
            m=(a+b)//2;visit(a,m);visit(m,b)
        else:K.append(b)
    for a in range(0,n-1,128):visit(a,min(a+128,n-1))
    return K

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--raw-dir',type=Path);ap.add_argument('--download',action='store_true');ap.add_argument('--out',type=Path,default=ROOT/'results');a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    K=read_knots();queries=readcsv(ROOT/'exact_query_ledger.csv');old=readcsv(ROOT/'steel_specimen_summary.csv');lock=json.loads((ROOT/'connector_batch_lock.json').read_text());assert len(queries)==202 and len(old)==len(lock)==18
    raw_hashes=[];batch_rows=[];block_rows=[];checks=0
    for name,k in K.items():
        raw=None
        if a.raw_dir:
            a.raw_dir.mkdir(parents=True,exist_ok=True);raw,sha=raw_source(name,a.raw_dir,a.download);assert derive_knots(raw)==k
            ss,dd=sp.compute(name,raw)
            assert [{k:str(v) for k,v in r.items()} for r in ss]==[r for r in old if r['name']==name]
            assert [{k:str(v) for k,v in r.items()} for r in dd]==[r for r in queries if r['name']==name]
            raw_hashes.append(dict(name=name,sha256=sha))
        for kind in ('fixed','return'):
            q=[r for r in queries if r['name']==name and r['kind']==kind]
            if not q:continue
            oldrow=next(r for r in old if r['name']==name and r['kind']==kind);expect=lock[name+'/'+kind]
            for obj,idx in [('D',6),('X',7)]:
                common,stats,bd=batch(k,q,obj,source=raw);assert common==expect[:6] and stats==expect[idx],(name,kind,obj,common,stats,expect);checks+=len(common)+len(stats)
                assert common[3]==int(oldrow['batch_direct_bytes']) and common[5]==int(oldrow['initial_bytes'])
                if obj=='D':assert stats[7]==int(oldrow['batch_cold_bytes']) and stats[10]==int(oldrow['batch_warm_extra_bytes'])
                keys=['queries','endpoint_rows','direct_rows','direct_cold_bytes','trusted_scalar_bytes','initial_bytes','required_queries','cut_blocks','multi_cut_blocks','strict_joint_block_wins','inside_rows','shorter_rows','joint_rows','inside_cold_bytes','shorter_cold_bytes','joint_cold_bytes','inside_warm_bytes','shorter_warm_bytes','joint_warm_bytes','strict_joint_batch_win','joint_byte_regression']
                batch_rows.append(dict(name=name,kind=kind,objective=obj,**dict(zip(keys,common+stats))))
                block_rows.extend(dict(name=name,kind=kind,objective=obj,**b) for b in bd)
    c,w=exhaustive();assert w is not None
    writecsv(a.out/'batch_results.csv',batch_rows);writecsv(a.out/'cut_block_witnesses.csv',block_rows);writecsv(a.out/'exhaustive_patterns.csv',c)
    ag={}
    for obj in ('D','X'):
        for kind in ('fixed','return','all'):
            rows=[r for r in batch_rows if r['objective']==obj and (kind=='all' or r['kind']==kind)]
            ag[obj+'/'+kind]={k:sum(r[k] for r in rows) for k in rows[0] if k not in ('name','kind','objective')}
    (a.out/'aggregate.json').write_text(json.dumps(ag,indent=2)+'\n');(a.out/'synthetic_witness.json').write_text(json.dumps(w,indent=2)+'\n')
    report=dict(status='PASS_RAW_PYTHON' if a.raw_dir else 'PASS_RETAINED_INDEX_REPLAY_ONLY',knot_crc32_checks=12,queries=202,batches=18,objectives=2,connector_fields_matched=checks,real_cut_block_bruteforce_checks=len(block_rows),synthetic_patterns=sum(r['patterns'] for r in c),synthetic_strict_improvements=sum(r['strict_improvements'] for r in c),raw_sources=raw_hashes,raw_python_replay='PASS' if a.raw_dir else 'HOLD: raw bytes unavailable locally')
    (a.out/'audit_status.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2));print(json.dumps(ag,indent=2))
if __name__=='__main__':main()
