"""R90 full replay. Serial in-memory calls; trace boundary clears cache; no cross-batch evidence carry."""
import argparse,csv,json,platform,sys,time,zlib,os,hashlib
from pathlib import Path
import wire_replay as w
from checked_receiver import checked_receive
from verified_cache import VerifiedArchiveCache

def timed(fn):
    c=time.process_time_ns();t=time.perf_counter_ns();v=fn();return v,time.process_time_ns()-c,time.perf_counter_ns()-t

def main():
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);p.add_argument('--prior',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--pass-id',type=int,choices=[1,2],required=True);p.add_argument('--staging',type=Path,required=True);p.add_argument('--stage-only',action='store_true');p.add_argument('--seconds',type=float,default=25);a=p.parse_args();assert __debug__;a.out.mkdir(parents=True,exist_ok=True)
    for x in json.loads(Path(__file__).with_name('SOURCE_LOCK.json').read_text()):
        f=a.data/x['file'];assert f.stat().st_size==x['bytes'] and w.sha(f.read_bytes())==x['sha256'],f
    prior={int(f.stem.split('_')[0]):json.loads(f.read_text()) for f in (a.prior/'results/runs/pass1_all').glob('*_evidence.json')};assert len(prior)==84
    a.staging.mkdir(parents=True,exist_ok=True)
    if a.stage_only:
        start=time.monotonic();ordinal=0;traces=0
        for ctx,X,T,adm,qs,old in w.frames(a.data):
            scope,trace=ctx['scope'],ctx['trace'];groups=w.groups(qs,['kind']);traces+=1
            if all((a.staging/f'{j:03d}.json').exists() for j in range(ordinal,ordinal+len(groups))):ordinal+=len(groups);continue
            E,K,Y=w.compress(X,T if T is not None else range(len(X)));assert len(K)==int(adm['knots']) and E==[int(adm['cap_x']),int(adm['cap_y'])]
            P=w.make_prefix(X,w.det);W=w.make_prefix(X,w.work);H=w.make_prefix(Y,w.work);arc=w.archive(ctx,X,K,E,T,P)
            for local_idx,((kind,),qq) in enumerate(groups.items()):
                j=ordinal;ordinal+=1;ref=prior[j];assert (ref['scope'],ref['trace'],ref['kind'])==(scope,trace,kind)
                expected=ref['queries_result'];pair=[(int(q['a']),int(q['b'])) for q in qq];assert len(pair)==len(expected) and pair==[(q['a'],q['b']) for q in expected];assert all(W[b]-W[i]==int(q['reference']) and H[b]-H[i]==int(q['held']) for (i,b),q in zip(pair,expected))
                req=w.qrequest(ctx,kind,qq);ep={i for u,v in pair for i in (u,v)}-set(K);e=w.response(req,'endpoints',w.encode_runs(X,ep));unresolved=[(i,k) for (i,k),q in zip(pair,expected) if q['initial']=='U'];ex=w.shorter_plan(K,ep,unresolved);c=w.response(req,'completion',w.encode_runs(X,ex)) if ex else None
                msgs=[arc,req,e]+([c] if c else []);assert [w.sha(m) for m in msgs]==ref['packet_sha256'];assert all(zlib.decompress(zlib.compress(m,6))==m for m in msgs)
                fp=a.staging/f'{j:03d}.json';tmp=fp.with_suffix('.tmp');tmp.write_text(json.dumps(dict(ordinal=j,scope=scope,trace=trace,kind=kind,multi_batch=len(groups)>1,local_idx=local_idx,archive=arc.decode(),request=req.decode(),endpoints=e.decode(),completion=c.decode() if c else None),separators=(',',':')));tmp.replace(fp)
                print('STAGED',j,scope,flush=True)
            if time.monotonic()-start>=a.seconds:print('STAGE CHECKPOINT',ordinal,flush=True);return
        assert ordinal==84 and traces==66;print('STAGING PASS',flush=True);return
    assert len(list(a.staging.glob('*.json')))==84
    out=a.out/f'pass{a.pass_id}';out.mkdir(exist_ok=True);ordinal=0;traces=0;hits=0;queries=0;comp=0;timing=[];records=[]
    persist=None
    for j in range(84):
        stage=json.loads((a.staging/f'{j:03d}.json').read_text());ref=prior[j];scope,trace,kind=stage['scope'],stage['trace'],stage['kind'];local_idx=stage['local_idx'];multi_batch=stage['multi_batch'];expected=ref['queries_result'];unresolved=[q for q in expected if q['initial']=='U'];ordinal+=1
        assert (scope,trace,kind)==(ref['scope'],ref['trace'],ref['kind']) and stage['ordinal']==j
        if local_idx==0:traces+=1;persist=VerifiedArchiveCache()
        arc,req,e=[stage[x].encode() for x in ['archive','request','endpoints']];c=stage['completion'].encode() if stage['completion'] is not None else None
        msgs=[arc,req,e]+([c] if c else []);assert [w.sha(m) for m in msgs]==ref['packet_sha256']
        fns={'R88':lambda:checked_receive(req,arc,e,c),'R90_cold':lambda:VerifiedArchiveCache().receive(req,arc,e,c),'R90_persistent':lambda:persist.receive(req,arc,e,c)}
        order=['R88','R90_cold','R90_persistent'];order=order[j%3:]+order[:j%3];order=order if a.pass_id==1 else order[::-1]
        outputs={};tdata={}
        for m in order:
            v,tc,tw=timed(fns[m]);outputs[m]=v;tdata[m+'_cpu_ns']=tc;tdata[m+'_wall_ns']=tw
        oldv=outputs['R88'];cold=outputs['R90_cold'];new=outputs['R90_persistent'];assert not cold['cache_hit'] and new['cache_hit']==(local_idx>0)
        assert all(v['queries']==oldv['queries'] for v in outputs.values());assert oldv['block_checks']==ref['block_checks']==cold['block_checks'];assert new['block_checks']==dict(ref['block_checks'],archive=0 if local_idx>0 else ref['block_checks']['archive'])
        assert cold['archive_sha256']==new['archive_sha256']==w.sha(arc)
        for z,q in zip(new['queries'],expected):
            assert (z['a'],z['b'],z['held'],z['lower'],z['upper'],z['initial'],z['final'],z['exact_reference_when_completed'])==(q['a'],q['b'],q['held'],q['lower'],q['upper'],q['initial'],q['final'],q['completed_reference'] or None)
            assert int(z['lower'])<=int(q['reference'])<=int(z['upper'])
        hits+=int(new['cache_hit']);queries+=len(expected);comp+=len(unresolved)
        rec=dict(ordinal=j,scope=scope,trace=trace,kind=kind,queries=len(expected),cache_hit=new['cache_hit'],multi_batch=multi_batch,archive_sha256=new['archive_sha256'],R88_checks=oldv['block_checks'],R90_cold_checks=cold['block_checks'],R90_persistent_checks=new['block_checks'],queries_result=new['queries'],packet_sha256=ref['packet_sha256']);records.append(rec)
        timing.append(dict(ordinal=j,scope=scope,trace=trace,kind=kind,cache_hit=new['cache_hit'],multi_batch=multi_batch,queries=len(expected),order='|'.join(order),**tdata))
        print(a.pass_id,j,scope,kind,'HIT' if new['cache_hit'] else 'MISS',flush=True)
    assert (ordinal,traces,hits,queries,comp)==(84,66,18,1012,88)
    (out/'evidence.json').write_text(json.dumps(records,sort_keys=True,indent=2)+'\n')
    with (out/'timing.csv').open('w') as f:wr=csv.DictWriter(f,fieldnames=list(timing[0]));wr.writeheader();wr.writerows(timing)
    meta=dict(pass_id=a.pass_id,batches=ordinal,traces=traces,hits=hits,queries=queries,completions=comp,python=sys.version,platform=platform.platform(),zlib=zlib.ZLIB_RUNTIME_VERSION,evidence_sha256=w.sha((out/'evidence.json').read_bytes()));(out/'RUN_QA.json').write_text(json.dumps(meta,indent=2)+'\n');print('PASS',meta,flush=True)
if __name__=='__main__':main()
