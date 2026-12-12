"""Full locked receiver replay, unchanged R85 and R88 functions. Timing separate from deterministic evidence."""
import argparse,csv,json,platform,sys,time,zlib,os
from pathlib import Path
import wire_replay as w
from checked_receiver import checked_receive

def timed(fn):
    c=time.process_time_ns(); t=time.perf_counter_ns(); v=fn(); return v,time.process_time_ns()-c,time.perf_counter_ns()-t

def main():
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);p.add_argument('--prior',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--pass-id',type=int,choices=[1,2],required=True);p.add_argument('--scope',default='all');p.add_argument('--seconds',type=float,default=0);a=p.parse_args();assert __debug__;a.out.mkdir(parents=True,exist_ok=True);start=time.monotonic()
    for x in json.loads(Path(__file__).with_name('SOURCE_LOCK.json').read_text()):
        f=a.data/x['file']; assert f.stat().st_size==x['bytes'] and w.sha(f.read_bytes())==x['sha256'],f
    with (a.prior/'results/receiver_queries.csv').open() as f: qlock={(r['scope'],r['trace'],r['kind'],int(r['a']),int(r['b'])):r for r in csv.DictReader(f)}
    with (a.prior/'results/wire_batches.csv').open() as f: block={(r['scope'],r['trace'],r['kind']):r for r in csv.DictReader(f)}
    assert len(qlock)==1012 and len(block)==84
    out=a.out/f'pass{a.pass_id}_{a.scope}';out.mkdir(exist_ok=True)
    ordinal=0; seen=set(); traces=set()
    for ctx,X,T,adm,qs,old in w.frames(a.data):
        scope,trace=ctx['scope'],ctx['trace']; groups=w.groups(qs,['kind']); ids=list(range(ordinal,ordinal+len(groups)));ordinal+=len(groups)
        if a.scope not in ('all',scope):continue
        traces.add((scope,trace))
        todo=[]
        for j,((kind,),qq) in zip(ids,groups.items()):
            key=(scope,trace,kind)
            if all((out/f'{j:03d}_{suffix}.json').is_file() for suffix in ['evidence','timing']):
                d=json.loads((out/f'{j:03d}_evidence.json').read_text()); assert (d['scope'],d['trace'],d['kind'])==key;seen.add(key)
            else:todo.append((j,kind,qq))
        if not todo:continue
        E,K,Y=w.compress(X,T if T is not None else range(len(X))); assert len(K)==int(adm['knots']) and E==[int(adm['cap_x']),int(adm['cap_y'])]
        P=w.make_prefix(X,w.det);W=w.make_prefix(X,w.work);H=w.make_prefix(Y,w.work);arc=w.archive(ctx,X,K,E,T,P)
        for j,kind,qq in todo:
            key=(scope,trace,kind);r=block[key];assert int(r['queries'])==len(qq)
            pair=[(int(q['a']),int(q['b'])) for q in qq]; expected=[qlock[key+(i,k)] for i,k in pair]
            assert all(W[b]-W[i]==int(q['reference']) and H[b]-H[i]==int(q['held']) for (i,b),q in zip(pair,expected))
            req=w.qrequest(ctx,kind,qq);ep={i for u,v in pair for i in (u,v)}-set(K);e=w.response(req,'endpoints',w.encode_runs(X,ep));unresolved=[(i,k) for (i,k),q in zip(pair,expected) if q['initial']=='U'];ex=w.shorter_plan(K,ep,unresolved);c=w.response(req,'completion',w.encode_runs(X,ex)) if ex else None
            assert len(ep)==int(r['endpoint_rows']) and len(ex)==int(r['completion_rows']) and len(unresolved)==int(r['initial_U'])
            msgs=[arc,req,e]+([c] if c else []);assert w.sizes(*msgs)==(int(r['certificate_cold_plain']),int(r['certificate_cold_zlib'])); assert all(zlib.decompress(zlib.compress(m,6))==m for m in msgs)
            def legacy():
                ini,state=w.initial_receiver(req,arc,e);fin=w.final_receiver(req,state,ini,c);return ini,fin
            def checked():return checked_receive(req,arc,e,c)
            if (j+a.pass_id)%2:
                (ini,fin),lc,lw=timed(legacy);v,cc,cw=timed(checked);order='legacy-first'
            else:
                v,cc,cw=timed(checked);(ini,fin),lc,lw=timed(legacy);order='checked-first'
            assert len(ini)==len(fin)==len(v['queries'])==len(expected)
            rows=[]
            for (i,k),q,iv,fv,z in zip(pair,expected,ini,fin,v['queries']):
                want=(int(q['lower']),int(q['upper']),q['initial']);final=(q['final'],int(q['completed_reference']) if q['completed_reference'] else None)
                assert iv==want and fv==final
                assert (z['a'],z['b'],int(z['held']))==(i,k,int(q['held']))
                assert (int(z['lower']),int(z['upper']),z['initial'])==want
                assert (z['final'],int(z['exact_reference_when_completed']) if z['exact_reference_when_completed'] is not None else None)==final
                assert want[0]<=int(q['reference'])<=want[1]
                rows.append(dict(a=i,b=k,held=q['held'],reference=q['reference'],lower=q['lower'],upper=q['upper'],initial=q['initial'],final=q['final'],completed_reference=q['completed_reference']))
            deterministic=dict(ordinal=j,scope=scope,trace=trace,kind=kind,rows=len(X),knots=len(K),queries=len(qq),unresolved=len(unresolved),block_checks=v['block_checks'],queries_result=rows,packet_sha256=[w.sha(m) for m in msgs])
            timing=dict(ordinal=j,scope=scope,trace=trace,kind=kind,rows=len(X),queries=len(qq),order=order,legacy_cpu_ns=lc,checked_cpu_ns=cc,legacy_wall_ns=lw,checked_wall_ns=cw)
            for suffix,val in [('evidence',deterministic),('timing',timing)]:
                fp=out/f'{j:03d}_{suffix}.json';tmp=fp.with_suffix('.tmp');tmp.write_text(json.dumps(val,sort_keys=True,indent=2)+'\n');tmp.replace(fp)
            seen.add(key);print(a.pass_id,j,scope,kind,len(qq),round(lc/1e9,3),round(cc/1e9,3),flush=True)
            if a.seconds and time.monotonic()-start>=a.seconds:print('CHECKPOINT',len(seen),flush=True);return
    target={k for k in block if a.scope in ('all',k[0])};assert seen==target and ordinal==84
    meta=dict(pass_id=a.pass_id,scope=a.scope,batches=len(seen),traces=len(traces),python=sys.version,platform=platform.platform(),zlib=zlib.ZLIB_RUNTIME_VERSION,cpu_count=os.cpu_count(),timer='process_time_ns and perf_counter_ns; sequential in-memory calls',all_matches=True)
    (out/'RUN_QA.json').write_text(json.dumps(meta,indent=2)+'\n');print('PASS',meta,flush=True)
if __name__=='__main__':main()
