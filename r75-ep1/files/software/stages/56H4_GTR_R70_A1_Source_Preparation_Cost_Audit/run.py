import argparse,csv,gzip,hashlib,importlib.util,io,json,platform,struct,sys,time,zipfile
from pathlib import Path
from collections import defaultdict
from statistics import median
from fractions import Fraction as F
import numpy as np
H=struct.Struct('<4s32sI');R=struct.Struct('<Idd');FRAME=struct.Struct('!I');clock=time.perf_counter_ns
KINDS=('abs','square','exceedance')
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):
    with open(p,newline='') as f:return list(csv.DictReader(f))
def write(p,rows):
    with open(p,'w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def verify(z):
    assert z.testzip() is None
    lines=z.read('SHA256SUMS.txt').decode().splitlines()
    for l in lines:
        h,n=l.split(maxsplit=1);assert sha(z.read(n.lstrip('*').removeprefix('./')))==h,n
    return len(lines)
def packet(b):
    g=gzip.compress(b,compresslevel=9,mtime=0);p=b'\x01'+g if len(g)<len(b) else b'\x00'+b
    return FRAME.pack(len(p))+p
def timed(f):
    t=clock();v=f();return v,clock()-t
def key(r):return tuple(str(r[f]) for f in ('apparatus','record','policy','parent'))
def main(a):
    a.evidence.mkdir(exist_ok=False,parents=True);a.out.mkdir(exist_ok=False,parents=True)
    with zipfile.ZipFile(a.a1) as z:
        n1=verify(z);(a.evidence/'loader.py').write_bytes(z.read('run.py'));old=list(csv.DictReader(io.StringIO(z.read('results/cold_start_workloads.csv').decode())))
        for sub in ('A2','A3','A4'):
            n=next(n for n in z.namelist() if n.startswith('service_evidence/') and 'R68_'+sub+'_' in n)
            with zipfile.ZipFile(io.BytesIO(z.read(n))) as zz:verify(zz);zz.extractall(a.evidence/sub)
    with zipfile.ZipFile(a.a3) as z:
        n3=verify(z);ledger=list(csv.DictReader(io.StringIO(z.read('results/dispatch_ledger.csv').decode())))
    assert len(old)==len(ledger)==5520;om={key(r)+(r['query_ids'],):r for r in old};groups=defaultdict(dict)
    for r in ledger:
        assert all(r[k]==v for k,v in om[key(r)+(r['query_ids'],)].items());groups[key(r)][r['query_ids']]=r
    sys.path.insert(0,str(a.evidence/'A2/code'));sys.path.insert(0,str(a.evidence/'A4/code'))
    assert (a.evidence/'A2/code/query_math.py').read_bytes()==(a.evidence/'A4/code/query_math.py').read_bytes()
    import external_transfer as ext,service_pamy as pamy
    from weighted_prefix import WeightedRanges
    from query_math import transform,verdict,coefficients,bounds
    spec=importlib.util.spec_from_file_location('loader',a.evidence/'loader.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    parents=[];work=[];sources=[];qchecks=0
    def parent(app,rec,pol,p,t,X,build,keyfn,refbase,rs):
        nonlocal qchecks
        pr=groups[app,rec,pol,str(p)];assert len(rs)==36 and len(pr)==46
        defs=[(r['metric'],tuple(map(int,r['A'].split(':'))),tuple(map(int,r['B'].split(':')))) for r in rs]
        def geometry():
            ans=[]
            for _,(u,v),(w,z) in defs:
                da=t[v]-t[u];db=t[z]-t[w];ans.append({i for i in range(min(u,w),max(v,z)) if db*(u<=i<v)-da*(w<=i<z)})
            return ans
        sup,geom_ns=timed(geometry);tasks=[[i] for i in range(36)]+[list(range(i,i+4)) for i in range(0,36,4)]+[list(range(36))]
        for rep in range(2):
            (K,Y,V,xx,yy,S,err),bns=timed(build);base=keyfn(K,Y);assert base==refbase;kb=bytes.fromhex(base)
            held,hns=timed(lambda:packet(H.pack(b'KNT1',kb,len(K))+b''.join(R.pack(i,*X[i]) for i in K)))
            trans,tns=timed(lambda:{k:transform(V,xx,yy,k) for k in KINDS});ranges,ins=timed(lambda:{k:WeightedRanges(t,trans[k][0][:-1]) for k in KINDS})
            hr=len(held);assert len(K)==int(next(iter(pr.values()))['knots']) and hr==int(next(iter(pr.values()))['held_payload_bytes'])
            # independently confirm every initial interval and actual contrast once per parent.
            if rep==0:
                for (k,A,C),r in zip(defs,rs):
                    c=coefficients(t,A,C);B,z,_,_=trans[k];L,U=bounds(c,B);actual=sum(v*w for v,w in zip(c,z));assert ranges[k].calc(A,C)==(L,U) and (str(L),str(U),str(actual))==(r['lo'],r['hi'],r['actual']);qchecks+=1
            parents.append(dict(apparatus=app,record=rec,policy=pol,parent=p,repeat=rep,rows=len(t),knots=len(K),parent_build_ns=bns,held_encode_ns=hns,transform_ns=tns,index_ns=ins,common_geometry_ns=geom_ns,setup_ns=bns+hns+tns+ins))
            def direct(ids):
                s=sorted(set().union(*(sup[i] for i in ids)));return len(s),packet(H.pack(b'SUP1',kb,len(s))+X[s].tobytes())
            def plan(ids,sr):
                if hr>=sr:return None,False
                q=set()
                for i in ids:
                    k,A,C=defs[i];rg=ranges[k]
                    if verdict(*rg.calc(A,C)) is None:q.update(j for j in sup[i] if rg.B[j][0]<rg.B[j][1])
                q=sorted(q);return q,hr+(90+24*len(q) if q else 0)<sr
            def retrieval(q):
                if not q:return b'',b''
                return packet(H.pack(b'GET1',kb,len(q))+b''.join(struct.pack('<I',i) for i in q)),packet(H.pack(b'ROW1',kb,len(q))+b''.join(R.pack(i,*X[i]) for i in q))
            for ids in (tasks if rep==0 else reversed(tasks)):
                qid=';'.join(map(str,ids));r=pr[qid];(sn,sp),dns=timed(lambda:direct(ids));sr=len(sp);(q,choose),pns=timed(lambda:plan(ids,sr))
                assert (sn,sr)==(int(r['support_rows']),int(r['support_payload_bytes'])) and choose==(r['plan_gate']=='COUPLED_PROVEN')
                if q is not None:assert len(q)==int(r['coupled_rows'])
                if choose:
                    (req,resp),rns=timed(lambda:retrieval(q));assert len(req)+len(resp)==int(r['coupled_online_bytes'])
                else:req=resp=b'';rns=0
                cm=int(r['common_bytes']);d=cm+sr;selected=cm+(hr+len(req)+len(resp) if choose else sr)
                assert (d,selected)==(int(r['support_total_bytes']),int(r['plan_bytes'])) and selected<=d
                work.append(dict(apparatus=app,record=rec,policy=pol,parent=p,repeat=rep,query_ids=qid,workload_size=len(ids),q_evaluated=int(q is not None),q_rows='' if q is None else len(q),coupled_chosen=int(choose),direct_quote_ns=dns,decision_ns=pns,retrieval_encode_ns=rns,increment_ns=pns+rns,direct_bytes=d,selected_bytes=selected,saving_bytes=d-selected))
        print('PASS',app,rec,pol,p,flush=True)
    for app,sub in [('Bridge','A2'),('Jacket','A3')]:
        root=a.evidence/sub;ev=root/'evidence';witness=read(ev/'results/parent_witness.csv');led=read(ev/'results/comparison_ledger.csv');span=F(json.loads((ev/'results/calibration.json').read_text())['span'])
        for rec in sorted({r['record'] for r in ledger if r['apparatus']==app}):
            if app=='Bridge':X=m.load_bridge(a.evidence,rec,a.bridge_dir)
            else:
                sl=next(r for r in json.loads((ev/'upc_source_lock.json').read_text()) if r['local_name']==rec and r['role']=='test');X,info=ext.raw_upc(a.upc_dir/rec,sl);assert info['pair_sha256']==next(r for r in read(ev/'results/source_admission.csv') if r['record']==rec)['pair_sha256']
            sources.append(dict(apparatus=app,record=rec,rows=len(X),pair_sha256=sha(X.tobytes())))
            for w in (r for r in witness if r['record']==rec):
                pol=w['policy'];p=int(w['parent']);o=int(w['origin']);end=int(w['end']);raw=X[o:end+1];eps=span*dict(ext.POLICIES)[pol];t=list(range(len(raw)));rs=[r for r in led if r['record']==rec and r['policy']==pol and int(r['parent'])==p]
                def keyfn(K,Y):return sha(json.dumps([w['source'],pol,str(eps),o,end],separators=(',',':')).encode()+np.asarray(K,dtype='<i8').tobytes()+Y.tobytes())
                parent(app,rec,pol,p,t,raw,lambda:ext.parent_copy(raw,eps),keyfn,w['base'],rs)
    root=a.evidence/'A4';ev=root/'evidence';led=read(root/'results/live/query_ledger.csv');setup=read(root/'results/live/parent_build.csv')
    for sl in json.loads((ev/'source_lock.json').read_text())['sources']:
        rec=sl['record'];T,X=pamy.load_source(a.pamy_dir,sl);sources.append(dict(apparatus='Pamy2',record=rec,rows=len(X),pair_sha256=sha(X.tobytes())))
        for w in (r for r in setup if r['record']==rec):
            p=int(w['parent']);o=int(w['origin']);n=int(w['rows']);t=T[o:o+n];raw=X[o:o+n];rs=[r for r in led if r['record']==rec and int(r['parent'])==p]
            def keyfn(K,Y):return sha(json.dumps([sl['npz_sha256'],'R68-A4-fresh-native-coordinate-only',str(pamy.EPS),o,n],separators=(',',':')).encode()+np.asarray(t,dtype='<i8').tobytes()+np.asarray(K,dtype='<i8').tobytes()+Y.tobytes())
            parent('Pamy2',rec,'epsilon_0.005',p,t,raw,lambda:pamy.make_parent(t,raw),keyfn,w['new_base'],rs)
    assert len(parents)==240 and len(work)==11040 and sum(r['rows'] for r in sources)==237325 and qchecks==4320
    write(a.out/'parent_timings.csv',parents);write(a.out/'workload_timings.csv',work);write(a.out/'source_checks.csv',sources)
    pg=defaultdict(list);wg=defaultdict(list)
    for r in parents:pg[key(r)].append(r)
    for r in work:wg[key(r)+(r['query_ids'],)].append(r)
    pp={k:median(r['setup_ns'] for r in v) for k,v in pg.items()};paired=[]
    for k,g in wg.items():
        r=g[0];assert len(g)==2 and len({(x['direct_bytes'],x['selected_bytes'],x['coupled_chosen']) for x in g})==1;inc=median(x['increment_ns'] for x in g);prep=pp[k[:4]]
        paired.append(dict(**{f:r[f] for f in ('apparatus','record','policy','parent','query_ids','workload_size','coupled_chosen','direct_bytes','selected_bytes','saving_bytes')},direct_quote_ns=median(x['direct_quote_ns'] for x in g),prepared_extra_ns=inc,shared_extra_ns=inc+prep/46,fresh_extra_ns=inc+prep))
    write(a.out/'paired_workloads.csv',paired);gg=defaultdict(list)
    for r in paired:
        gg['all','all'].append(r);gg['apparatus',r['apparatus']].append(r);gg['policy_size','/'.join((r['apparatus'],r['policy'],str(r['workload_size'])))].append(r)
    summary=[]
    for (lev,g),rr in sorted(gg.items()):
        d=sum(r['direct_bytes'] for r in rr);s=sum(r['saving_bytes'] for r in rr);o=dict(level=lev,group=g,n=len(rr),direct_bytes=d,selected_bytes=d-s,saving_bytes=s,saving_pct=100*s/d,coupled_choices=sum(r['coupled_chosen'] for r in rr),direct_quote_median_ms=median(r['direct_quote_ns'] for r in rr)/1e6)
        for scen in ('prepared','shared','fresh'):
            inc=sum(r[scen+'_extra_ns'] for r in rr)/1e9;o[scen+'_extra_s']=inc;o[scen+'_median_extra_ms']=median(r[scen+'_extra_ns'] for r in rr)/1e6;o[scen+'_break_even_Mbit_s']=8*s/(1e6*inc)
        summary.append(o)
    write(a.out/'summary.csv',summary);tot=next(r for r in summary if r['level']=='all');assert (tot['direct_bytes'],tot['selected_bytes'],tot['coupled_choices'])==(94432041,90303323,1131)
    (a.out/'QA.json').write_text(json.dumps(dict(status='PASS',A1_manifest=n1,A3_manifest=n3,records=7,parent_instances=120,initial_exact_query_checks=qchecks,parent_timing_rows=240,workload_timing_rows=11040,python=sys.version,numpy=np.__version__,platform=platform.platform(),totals=tot),indent=2)+'\n');print(json.dumps(tot,indent=2),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('a1','a3','evidence','bridge-dir','upc-dir','pamy-dir','out'):p.add_argument('--'+k,type=Path,required=True)
    main(p.parse_args())
