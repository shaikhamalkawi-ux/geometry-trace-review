import argparse,csv,gzip,hashlib,io,json,struct,sys,zipfile
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import numpy as np
H=struct.Struct('<4s32sI'); R=struct.Struct('<Idd'); FRAME=struct.Struct('!I')
def sha(b):return hashlib.sha256(b).hexdigest()
def rc(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))
def wc(p,rows):
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def j(p):return json.loads(p.read_text())
def js(x):return json.dumps(x,separators=(',',':'),sort_keys=True).encode()
def packet(b):
    z=gzip.compress(b,compresslevel=9,mtime=0);p=b'\1'+z if len(z)<len(b) else b'\0'+b;out=FRAME.pack(len(p))+p;assert unpack(out)==b;return out
def unpack(b):
    assert FRAME.unpack(b[:4])[0]==len(b)-4 and b[4] in (0,1);return gzip.decompress(b[5:]) if b[4] else b[5:]
def load_bridge(root,record,bd):
    ev=root/'A2/evidence';mb=(ev/'PARTITION_MANIFEST.json').read_bytes();assert sha(mb)=='fdc02ec3394d58b6aa907e7c06d3c54a3697367d24c0fc3fb962f94a6e8bb585';m=json.loads(mb);ps=[r for r in rc(ev/'results/payload_verification.csv') if r['record']==record];assert len(ps)==2 and len({r['batch'] for r in ps})==1
    b=next(r for r in rc(ev/'results/batch_verification.csv') if r['batch']==ps[0]['batch']);bb=(bd/b['batch']).read_bytes();assert len(bb)==int(b['bytes']) and sha(bb)==b['sha256'] and hashlib.md5(bb).hexdigest()==b['md5'];vs=[]
    with zipfile.ZipFile(io.BytesIO(bb)) as z:
        for chan in ('AG01/y','AG02/y'):
            v=next(x for x in m['payload_index'] if x['original_path']==f'/{record}/acceleration/{chan}');p=next(x for x in ps if x['original_path']==v['original_path']);raw=z.read(v['member']);assert sha(raw)==v['payload_sha256']==p['payload_sha256'] and len(raw)==v['payload_bytes'];a=np.load(io.BytesIO(raw),allow_pickle=False);assert list(a.shape)==v['shape'] and a.dtype.str==v['dtype'];a=a[:10001];assert sha(a.tobytes())==p['selected_native_prefix_sha256'];vs.append(a)
    X=np.column_stack(vs).astype('<f8');ad=next(r for r in rc(ev/'results/source_admission.csv') if r['record']==record);assert X.shape==(10001,2) and sha(X.tobytes())==ad['pair_sha256'];return X

def reconstruct(t,kb):
    z=list(R.iter_unpack(kb));K=[i for i,*_ in z];n=len(t);assert K==sorted(set(K)) and K[0]==0 and K[-1]==n-1;Y=np.empty((n,2),dtype='<f8')
    for (a,x1,x2),(b,y1,y2) in zip(z,z[1:]):
        Y[a]=x1,x2;Y[b]=y1,y2;d=t[b]-t[a];u=[F(x1),F(x2)];v=[F(y1),F(y2)]
        for i in range(a+1,b):Y[i]=[float(u[k]+(v[k]-u[k])*F(t[i]-t[a],d)) for k in (0,1)]
    return K,Y

def process(app,rec,pol,p,t,X,K,Y,V,xx,yy,S,eps,base,source,origin,rs,tr,setup,rows,parents):
    from query_math import coefficients,bounds,separate,verdict,sign,transform
    n=len(t);key=bytes.fromhex(base);assert len(rs)==36 and len(X)==n
    kb=b''.join(R.pack(i,*X[i]) for i in K);kp=packet(H.pack(b'KNT1',key,len(K))+kb);kk,yr=reconstruct(t,unpack(kp)[H.size:]);assert kk==K and yr.tobytes()==Y.tobytes()
    dp=packet(H.pack(b'DEN1',key,n)+X.tobytes());assert unpack(dp)[H.size:]==X.tobytes();tau=sorted(yy)[(n-1)//2];defs=[];qs=[];missing=set(range(n))-set(K);trans={k:transform(V,xx,yy,k) for k in ('abs','square','exceedance')}
    for q,r in enumerate(rs):
        if 'query_id' in r:assert int(r['query_id'])==q
        kind=r['metric'];A,C=[tuple(map(int,r[k].split(':'))) for k in ('A','B')];c=coefficients(t,A,C);B,z,_,_=trans[kind];L,U=bounds(c,B);il,iu=separate(t,A,C,B);actual=sum(w*y for w,y in zip(c,z));assert (str(L),str(U),str(il),str(iu),str(actual))==tuple(r[k] for k in ('lo','hi','ind_lo','ind_hi','actual')) and sign(actual)==int(r['truth']) and il<=L<=actual<=U<=iu
        vi,vc=verdict(il,iu),verdict(L,U);a,b=A;g,e=C;Q0=set() if vi is not None else {i for i,(l,u) in enumerate(B[:-1]) if l<u and (a<=i<b or g<=i<e)};Q1=set() if vc is not None else {i for i,(w,(l,u)) in enumerate(zip(c,B)) if w and l<u};support={i for i,w in enumerate(c) if w};assert Q1<=Q0<=missing and Q1<=support and len(Q0)==int(r.get('ind_rows',r.get('separate_rows'))) and len(Q1)==int(r['coupled_rows']);assert sign(sum(c[i]*z[i] for i in support))==int(r['truth'])
        assert (vc if vc is not None else verdict(*bounds(c,[(z[i],z[i]) if i in Q1 else v for i,v in enumerate(B)])))==sign(actual);assert (vi if vi is not None else verdict(*separate(t,A,C,[(z[i],z[i]) if i in Q0 else v for i,v in enumerate(B)])))==sign(actual)
        defs.append([kind,list(A),list(C)]);qs.append((Q0,Q1,support))
    uniform=t==list(range(n));common={'source_sha256':source,'base_sha256':base,'n':n,'origin':origin,'policy':pol,'epsilon':str(eps),'scale':str(S),'threshold':str(tau),'queries':defs,'time_encoding':'implicit_index' if uniform else 'explicit_int64_le'};tb=b'' if uniform else np.asarray(t,dtype='<i8').tobytes();assert uniform or list(np.frombuffer(tb,dtype='<i8'))==t
    lookup={(r['query_ids'],r['method']):r for r in tr if r['repeat']=='0' and r['method'] in ('coupled_prefix','separate_prefix')};assert len(lookup)==92
    for ids in [[i] for i in range(36)]+[list(range(i,i+4)) for i in range(0,36,4)]+[list(range(36))]:
        qid=';'.join(map(str,ids));m=js(dict(common,requested_ids=ids));cm=len(packet(struct.pack('<I',len(m))+m+tb));Q0,Q1,sup=[sorted(set().union(*(qs[i][k] for i in ids))) for k in range(3)];sp=packet(H.pack(b'SUP1',key,len(sup))+X[sup].tobytes());assert unpack(sp)[H.size:]==X[sup].tobytes();online=[]
        for method,Q in [('separate_prefix',Q0),('coupled_prefix',Q1)]:
            req=packet(H.pack(b'GET1',key,len(Q))+b''.join(struct.pack('<I',i) for i in Q)) if Q else b'';resp=packet(H.pack(b'ROW1',key,len(Q))+b''.join(R.pack(i,*X[i]) for i in Q)) if Q else b'';r=lookup[qid,method];assert (len(Q),len(req),len(resp),len(req)+len(resp))==tuple(int(r[k]) for k in ('rows','request_bytes','response_bytes','application_bytes'));online.append(len(req)+len(resp))
        sb,cb=online;rows.append(dict(apparatus=app,record=rec,policy=pol,parent=p,query_ids=qid,workload_size=len(ids),raw_rows=n,knots=len(K),support_rows=len(sup),coupled_rows=len(Q1),separate_rows=len(Q0),common_bytes=cm,dense_payload_bytes=len(dp),support_payload_bytes=len(sp),held_payload_bytes=len(kp),coupled_online_bytes=cb,separate_online_bytes=sb,dense_total_bytes=cm+len(dp),support_total_bytes=cm+len(sp),coupled_total_bytes=cm+len(kp)+cb,separate_total_bytes=cm+len(kp)+sb))
    parents.append(dict(apparatus=app,record=rec,policy=pol,parent=p,source_sha256=source,base_sha256=base,rows=n,knots=len(K),dense_payload_bytes=len(dp),held_payload_bytes=len(kp),parent_build_ms=setup['parent_build_ms'],interval_prefix_setup_ms=setup['interval_prefix_setup_ms'],query_plan_ms=setup['query_plan_ms']))

def summarize(rows,out):
    groups=defaultdict(list)
    for r in rows:groups[(r['apparatus'],r['policy'],int(r['workload_size']))].append(r)
    summary=[]
    for (app,pol,k),g in sorted(groups.items()):
        get=lambda field:sum(int(r[field]) for r in g)
        d=dict(apparatus=app,policy=pol,workload_size=k,workloads=len(g));d.update({f:get(f) for f in ('common_bytes','held_payload_bytes','dense_total_bytes','support_total_bytes','separate_total_bytes','coupled_total_bytes','coupled_online_bytes','separate_online_bytes')})
        for m in ('dense','support','separate'):
            b=d[m+'_total_bytes'];c=d['coupled_total_bytes'];diff=[int(r[m+'_total_bytes'])-int(r['coupled_total_bytes']) for r in g];d['coupled_saving_pct_vs_'+m]=100*(b-c)/b;d['wins_vs_'+m]=sum(x>0 for x in diff);d['ties_vs_'+m]=sum(x==0 for x in diff);d['losses_vs_'+m]=sum(x<0 for x in diff)
        summary.append(d)
    wc(out/'cold_start_summary.csv',summary)

def main(a):
    root=a.evidence;sys.path.insert(0,str(root/'A2/code'));import external_transfer as ext;sys.path.insert(0,str(root/'A4/code'));import service_pamy as pamy
    rows=[];parents=[];sources=[]
    for app,sub in [('Bridge','A2'),('Jacket','A3')]:
        rr=root/sub;ev=rr/'evidence';witness=rc(ev/'results/parent_witness.csv');ledger=rc(ev/'results/comparison_ledger.csv');span=F(j(ev/'results/calibration.json')['span']);recmap={p.name:p.name for p in sorted((rr/'results').iterdir()) if p.is_dir()} if app=='Bridge' else {'healthy':'A_05_Healthy_experiment_2-1.csv','level1':'A_05_9Nm_level_1_experiment_2-1.csv'}
        for dirname,rec in recmap.items():
            if app=='Bridge':X=load_bridge(root,rec,a.bridge_dir)
            else:
                lock=next(r for r in j(ev/'upc_source_lock.json') if r['local_name']==rec and r['role']=='test');X,info=ext.raw_upc(a.upc_dir/rec,lock);adm=next(r for r in rc(ev/'results/source_admission.csv') if r['record']==rec);assert info['pair_sha256']==adm['pair_sha256']
            sources.append(dict(apparatus=app,record=rec,rows=len(X),pair_sha256=sha(X.tobytes())));tr=rc(rr/'results'/dirname/'trials.csv');setup=rc(rr/'results'/dirname/'parent_build.csv')
            for w in [r for r in witness if r['record']==rec]:
                pol=w['policy'];p=int(w['parent']);o=int(w['origin']);end=int(w['end']);raw=X[o:end+1];eps=span*dict(ext.POLICIES)[pol];K,Y,V,xx,yy,S,err=ext.parent_copy(raw,eps);base=sha(json.dumps([w['source'],pol,str(eps),o,end],separators=(',',':')).encode()+np.asarray(K,dtype='<i8').tobytes()+Y.tobytes());assert base==w['base'] and len(K)==int(w['knots']) and err==F(w['max_export_error']);rs=[r for r in ledger if r['record']==rec and r['policy']==pol and int(r['parent'])==p];ts=[r for r in tr if r['record']==rec and r['policy']==pol and int(r['parent'])==p];s=next(r for r in setup if r['record']==rec and r['policy']==pol and int(r['parent'])==p);assert s['parent_base']==base;process(app,rec,pol,p,list(range(len(raw))),raw,K,Y,V,xx,yy,S,eps,base,w['source'],o,rs,ts,s,rows,parents)
            print('PASS',app,rec,len(parents),len(rows),flush=True)
    rr=root/'A4';ev=rr/'evidence';ledger=rc(rr/'results/live/query_ledger.csv');setup=rc(rr/'results/live/parent_build.csv');tr=rc(rr/'results/live/trials.csv')
    for lock in j(ev/'source_lock.json')['sources']:
        rec=lock['record'];T,X=pamy.load_source(a.pamy_dir,lock);sources.append(dict(apparatus='Pamy2',record=rec,rows=len(X),pair_sha256=sha(X.tobytes())))
        for s in [x for x in setup if x['record']==rec]:
            p=int(s['parent']);o=int(s['origin']);n=int(s['rows']);raw=X[o:o+n];t=T[o:o+n];K,Y,V,xx,yy,S,err=pamy.make_parent(t,raw);base=sha(json.dumps([lock['npz_sha256'],'R68-A4-fresh-native-coordinate-only',str(pamy.EPS),o,n],separators=(',',':')).encode()+np.asarray(t,dtype='<i8').tobytes()+np.asarray(K,dtype='<i8').tobytes()+Y.tobytes());assert base==s['new_base'] and len(K)==int(s['knots']) and err==F(s['max_error_exact']);rs=[r for r in ledger if r['record']==rec and int(r['parent'])==p];ts=[r for r in tr if r['record']==rec and int(r['parent'])==p];process('Pamy2',rec,'epsilon_0.005',p,t,raw,K,Y,V,xx,yy,S,pamy.EPS,base,lock['npz_sha256'],o,rs,ts,s,rows,parents)
        print('PASS Pamy2',rec,len(parents),len(rows),flush=True)
    assert len(parents)==120 and len(rows)==5520 and sum(x['rows'] for x in sources)==237325;a.out.mkdir(parents=True,exist_ok=True);wc(a.out/'cold_start_workloads.csv',rows);wc(a.out/'parent_frames.csv',parents);wc(a.out/'source_checks.csv',sources);summarize(rows,a.out);(a.out/'verification.json').write_text(json.dumps(dict(status='PASS',source_records=len(sources),source_rows=sum(x['rows'] for x in sources),parent_policy_instances=len(parents),distinct_query_comparisons=len(parents)*36,workloads=len(rows),archived_online_request_reply_pairs_checked=2*len(rows),decoded_parent_products_checked=2*len(parents),scope='Serialized frame accounting and exact source-bound replay; not new live timing or physical wire measurement.'),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--evidence',type=Path,required=True);p.add_argument('--bridge-dir',type=Path,required=True);p.add_argument('--upc-dir',type=Path,required=True);p.add_argument('--pamy-dir',type=Path,required=True);p.add_argument('--out',type=Path,required=True);main(p.parse_args())
