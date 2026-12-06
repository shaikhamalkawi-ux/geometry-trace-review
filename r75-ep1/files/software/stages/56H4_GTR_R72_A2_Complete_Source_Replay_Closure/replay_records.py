"""Private, resumable record-isolated replay of R71-A1 evidence.
The frozen computational functions run unmodified; only record selection and
corresponding final cardinality/source guards are changed. No new timings.
"""
import argparse,csv,io,json,hashlib,zipfile,subprocess,sys,os,time,concurrent.futures
from collections import defaultdict
from pathlib import Path
CAP='eba5192b6b7d870d42da3cc2f6a6bd46321463772cadf40a178cfb3d31260350'
TIM='3f950850ff67766714468218c58948aa110dd44138ccf35235e47d62baff7be8'
CODEC='169701c1369891f6dad747d1885a2233bbf93d0b3a650b48d2a3e729d975c1ff'
COLD='c70ac6d0d1a0bb79da8ae1509ed62a2bc6ac116e24a5196a67b9af9024f0a62c'
FILES=('frame_ledger.csv','workload_ledger.csv','original_replay/cold_start_workloads.csv','original_replay/parent_frames.csv','original_replay/source_checks.csv')
def sha(b):return hashlib.sha256(b).hexdigest()
def fh(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def read(b):return list(csv.DictReader(io.StringIO(b.decode(),newline='')))
def encode(rows):
    o=io.StringIO(newline='');w=csv.DictWriter(o,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows);return o.getvalue().encode()
def patch(s,old,new):
    need(s.count(old)==1,'Patch anchor mismatch: '+old);return s.replace(old,new,1)
def put(p,b):
    t=p.with_suffix(p.suffix+'.tmp');t.write_bytes(b);os.replace(t,p)
def js(p,d):put(p,(json.dumps(d,indent=2)+'\n').encode())
def member(z,suffix):
    n=[x for x in z.namelist() if x.endswith(suffix)];need(len(n)==1,suffix);return z.read(n[0])
def load(a):
    need(__debug__,'Run without -O');need(fh(a.a1)==CAP,'A1 hash mismatch')
    with zipfile.ZipFile(a.a1) as z:lock=json.loads(z.read('source_lock.json'));b=member(z,'Measured_Codec_Stage_Cost_PRIVATE.zip')
    need(sha(b)==TIM,'Timing archive hash mismatch')
    for s in lock['files']:
        p=a.inputs/s['path'];need(p.is_file() and p.stat().st_size==s['size'] and fh(p)==s['sha256'],'Source mismatch '+str(p))
    with zipfile.ZipFile(io.BytesIO(b)) as z:c=member(z,'Matched_Lossless_Codec_Audit_PRIVATE.zip')
    need(sha(c)==CODEC,'Codec archive hash mismatch')
    with zipfile.ZipFile(io.BytesIO(c)) as z:code=z.read('run.py').decode();cold=member(z,'Cold_Start_Exact_Review_Audit_PRIVATE.zip');old={n:z.read('results/'+n) for n in FILES+('summary.csv','original_replay/cold_start_summary.csv')};qa=json.loads(z.read('results/QA.json'))
    need(sha(cold)==COLD,'Cold start hash mismatch')
    with zipfile.ZipFile(io.BytesIO(cold)) as z:loader=z.read('run.py').decode()
    cp=a.work/'cold.zip';put(cp,cold);return code,loader,old,qa,read(old[FILES[-1]]),cp,lock

def one(i,r,code,loader,old,cp,a):
    rec=r['record'];folder=a.work/f'record_{i+1:02d}';folder.mkdir(exist_ok=True)
    ex={n:encode([x for x in read(old[n]) if x['record']==rec]) for n in FILES};ep=len(read(ex[FILES[3]]));ew=len(read(ex[FILES[2]]));nr=int(r['rows']);need(ew==ep*46,'Unexpected cardinality')
    ck=folder/'PASS.json'
    if ck.exists():
        d=json.loads(ck.read_text());need(d['record']==rec and d['parents']==ep and d['workloads']==ew,'Checkpoint identity mismatch')
        for n,b in ex.items():need((folder/'result'/n).read_bytes()==b and d['files'][n]['sha256']==sha(b),'Checkpoint mismatch '+n)
        print('CHECKPOINT PASS',i+1,rec,flush=True);return d
    if (folder/'result').exists() or (folder/'evidence').exists():
        back=folder/('attempt_'+str(time.time_ns()));back.mkdir()
        for n in ('result','evidence','run.log','runner.py','loader_shard.py','expected_source.csv'):
            if (folder/n).exists():(folder/n).rename(back/n)
    l=patch(loader,'for dirname,rec in recmap.items():','for dirname,rec in recmap.items():\n            if rec!='+repr(rec)+':continue')
    l=patch(l,"rec=lock['record'];T,X=pamy.load_source(a.pamy_dir,lock);", "rec=lock['record']\n        if rec!="+repr(rec)+":continue\n        T,X=pamy.load_source(a.pamy_dir,lock);")
    l=patch(l,"assert len(parents)==120 and len(rows)==5520 and sum(x['rows'] for x in sources)==237325",f"assert len(parents)=={ep} and len(rows)=={ew} and sum(x['rows'] for x in sources)=={nr} and len(sources)==1")
    lp=folder/'loader_shard.py';lp.write_text(l);sp=folder/'expected_source.csv';sp.write_bytes(ex[FILES[-1]])
    s=patch(code,"loader.write_bytes(z.read('run.py'))","loader.write_bytes(Path("+repr(str(lp))+").read_bytes())")
    s=patch(s,"assert (a.out/'original_replay/source_checks.csv').read_bytes()==old_sources","assert (a.out/'original_replay/source_checks.csv').read_bytes()==Path("+repr(str(sp))+").read_bytes()")
    s=patch(s,"assert parents==120 and len(data)==5520*len(PROFILES)",f"assert parents=={ep} and len(data)=={ew}*len(PROFILES)")
    s=patch(s,"source_records=7,source_rows=237325,parents=parents,original_query_comparisons=4320,workload_alternatives=5520",f"source_records=1,source_rows={nr},parents=parents,original_query_comparisons={ep*36},workload_alternatives={ew}")
    rp=folder/'runner.py';rp.write_text(s)
    cmd=[sys.executable,str(rp),'--a1',str(cp),'--evidence',str(folder/'evidence'),'--bridge-dir',str(a.inputs/'bridge'),'--upc-dir',str(a.inputs/'upc'),'--pamy-dir',str(a.inputs/'pamy'),'--out',str(folder/'result')]
    with (folder/'run.log').open('w') as f:p=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT)
    need(p.returncode==0,'Replay failed '+str(folder/'run.log'));checks={}
    for n,b in ex.items():
        v=(folder/'result'/n).read_bytes();need(v==b,'Ledger mismatch '+rec+' '+n);checks[n]={'rows':len(read(v)),'sha256':sha(v)}
    q=json.loads((folder/'result/QA.json').read_text());need(q['status']=='PASS' and q['parents']==ep and q['workload_alternatives']==ew,'Shard QA mismatch')
    d={'status':'PASS','index':i+1,'apparatus':r['apparatus'],'record':rec,'source_rows':nr,'parents':ep,'workloads':ew,'query_comparisons':ep*36,'frame_occurrences':q['frame_occurrences'],'unique_frames':q['unique_frames_within_parents'],'codec_roundtrips':q['codec_roundtrips'],'original_workload_fields_checked':q['original_workload_fields_checked'],'files':checks,'environment':{k:q[k] for k in ('python','numpy','lz4','libzstd','platform')},'log_sha256':fh(folder/'run.log')}
    js(ck,d);print('PASS',i+1,rec,ew,'workloads',flush=True);return d

def aggregate_codec(rows):
    groups=defaultdict(list)
    for r in rows:
        for g in [('ALL','ALL','ALL'),(r['apparatus'],'ALL','ALL'),(r['apparatus'],r['policy'],r['workload_size'])]:groups[(r['profile'],)+g].append(r)
    sums=[]
    for (pr,app,pol,w),g in sorted(groups.items()):
        v={k:sum(int(r[k]) for r in g) for k in ('direct_bytes','coupled_bytes','selected_bytes','oracle_bytes','choose','saving','oracle_saving')};D=v['direct_bytes'];S=v['saving'];O=v['oracle_saving'];sums.append(dict(profile=pr,apparatus=app,policy=pol,workload_size=w,workloads=len(g),**v,saving_pct=100*S/D,coupled_saving_pct=100*(D-v['coupled_bytes'])/D,oracle_capture_pct=100*S/O if O else 'NA',wins=sum(int(r['coupled_bytes'])<int(r['direct_bytes']) for r in g),ties=sum(int(r['coupled_bytes'])==int(r['direct_bytes']) for r in g)))
    return encode(sums)
def aggregate_cold(rows):
    groups=defaultdict(list)
    for r in rows:groups[(r['apparatus'],r['policy'],int(r['workload_size']))].append(r)
    summary=[]
    for (app,pol,k),g in sorted(groups.items()):
        get=lambda f:sum(int(r[f]) for r in g)
        d=dict(apparatus=app,policy=pol,workload_size=k,workloads=len(g));d.update({f:get(f) for f in ('common_bytes','held_payload_bytes','dense_total_bytes','support_total_bytes','separate_total_bytes','coupled_total_bytes','coupled_online_bytes','separate_online_bytes')})
        for m in ('dense','support','separate'):
            b=d[m+'_total_bytes'];c=d['coupled_total_bytes'];diff=[int(r[m+'_total_bytes'])-int(r['coupled_total_bytes']) for r in g];d['coupled_saving_pct_vs_'+m]=100*(b-c)/b;d['wins_vs_'+m]=sum(x>0 for x in diff);d['ties_vs_'+m]=sum(x==0 for x in diff);d['losses_vs_'+m]=sum(x<0 for x in diff)
        summary.append(d)
    return encode(summary)
def finish(a,old,qa,recs,lock,done):
    done=sorted(done,key=lambda d:d['index']);need(len(done)==len(recs)==7,'Incomplete replay');out=a.work/'merged';out.mkdir(exist_ok=True);ledger={}
    for n in FILES:
        data=encode([r for d in done for r in read((a.work/f"record_{d['index']:02d}"/'result'/n).read_bytes())]);need(data==old[n],'Merged mismatch '+n);p=out/n;p.parent.mkdir(parents=True,exist_ok=True);put(p,data);ledger[n]={'rows':len(read(data)),'sha256':sha(data)}
    for n,data in [('summary.csv',aggregate_codec(read((out/'workload_ledger.csv').read_bytes()))),('original_replay/cold_start_summary.csv',aggregate_cold(read((out/'original_replay/cold_start_workloads.csv').read_bytes())))]:
        need(data==old[n],'Summary mismatch '+n);put(out/n,data);ledger[n]={'rows':len(read(data)),'sha256':sha(data)}
    sums={k:sum(d[k] for d in done) for k in ('source_rows','parents','workloads','query_comparisons','frame_occurrences','unique_frames','codec_roundtrips','original_workload_fields_checked')}
    for k,v in [('source_rows','source_rows'),('parents','parents'),('workloads','workload_alternatives'),('query_comparisons','original_query_comparisons'),('frame_occurrences','frame_occurrences'),('unique_frames','unique_frames_within_parents'),('codec_roundtrips','codec_roundtrips'),('original_workload_fields_checked','original_workload_fields_checked')]:need(sums[k]==qa[v],'Total mismatch '+k)
    js(a.work/'QA.json',{'status':'PASS','scope':'Seven admitted service records, exact source-bound codec replay. Frozen timing data not remeasured; no new live TCP or historical R60/R63 recovery.','records':7,'source_files_verified':[s['path'] for s in lock['files']],**sums,'identical_merged_files':ledger,'record_checks':done,'prior_a1_sha256':CAP,'frozen_codec_sha256':CODEC});print('FULL PASS',sums,flush=True)
def main():
    p=argparse.ArgumentParser();p.add_argument('--a1',type=Path,required=True);p.add_argument('--inputs',type=Path,required=True);p.add_argument('--work',type=Path,required=True);p.add_argument('--workers',type=int,default=2);p.add_argument('--records',type=int,nargs='*');a=p.parse_args();need(1<=a.workers<=7,'Invalid workers');a.work=a.work.resolve();a.work.mkdir(parents=True,exist_ok=True);a.inputs=a.inputs.resolve();code,loader,old,qa,recs,cp,lock=load(a);indices=[i-1 for i in a.records] if a.records else list(range(len(recs)));need(len(set(indices))==len(indices) and all(0<=i<7 for i in indices),'Invalid indices');done=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
        fs=[pool.submit(one,i,recs[i],code,loader,old,cp,a) for i in indices]
        for f in concurrent.futures.as_completed(fs):done.append(f.result())
    if len(done)==7:finish(a,old,qa,recs,lock,done)
    else:print('PARTIAL PASS',len(done),'records; rerun all to merge',flush=True)
if __name__=='__main__':main()
