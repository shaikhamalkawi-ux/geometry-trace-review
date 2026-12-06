"""Independent ledger and archive cross-check; not independent raw-data replay."""
import argparse,csv,hashlib,io,json,zipfile,struct,gzip,random
from pathlib import Path
from collections import Counter,defaultdict
A1='56H4_GTR_R69_A1_Cold_Start_Exact_Review_Audit_PRIVATE.zip'

def rows(z,n):return list(csv.DictReader(io.StringIO(z.read(n).decode())))
def check_manifest(z):
    assert z.testzip() is None
    n=0
    for l in z.read('SHA256SUMS.txt').decode().splitlines():
        if not l.strip():continue
        h,p=l.split(maxsplit=1);assert hashlib.sha256(z.read(p.lstrip('*').removeprefix('./'))).hexdigest()==h;n+=1
    return n

def k(r):return (r['record'],r.get('policy','epsilon_0.005'),r['parent'],r['query_ids'])
def check(evidence,out):
    trials={}; manifest={}
    with zipfile.ZipFile(evidence/A1) as a:
        originals={k(r):r for r in rows(a,'results/cold_start_workloads.csv')};parents={(r['record'],r['policy'],r['parent']):r for r in rows(a,'results/parent_frames.csv')}
        for name in a.namelist():
            if not name.startswith('service_evidence/') or not name.endswith('.zip'):continue
            with zipfile.ZipFile(io.BytesIO(a.read(name))) as z:
                manifest[Path(name).name]=check_manifest(z)
                for path in z.namelist():
                    if not path.endswith('/trials.csv'):continue
                    for r in rows(z,path):
                        if r['method']!='coupled_prefix' or r['repeat']!='0':continue
                        key=k(r);assert key not in trials;trials[key]=r
    assert len(trials)==len(originals)==5520 and set(trials)==set(originals) and len(parents)==120
    result=list(csv.DictReader((out/'dispatch_ledger.csv').open()));assert len(result)==5520 and set(map(k,result))==set(originals)
    counts=Counter();costs=defaultdict(lambda:[0,0,0,0]);check_count=0;failures=[]
    for r in result:
        key=k(r);orig=originals[key];t=trials[key];p=parents[key[:3]]
        # Verify unchanged original input columns.
        assert all(r[f]==v for f,v in orig.items());check_count+=len(orig)
        q=int(t['rows']);req=int(t['request_bytes']);reply=int(t['response_bytes']);online=req+reply
        assert q==int(orig['coupled_rows']) and online==int(t['application_bytes'])==int(orig['coupled_online_bytes']);check_count+=3
        assert (req==reply==0) if q==0 else (5<=req<=45+4*q and 5<=reply<=45+20*q);check_count+=2
        h=int(p['held_payload_bytes']);s=int(orig['support_payload_bytes']);c=int(orig['common_bytes']);m=int(orig['support_rows']);n=int(p['rows']);knots=int(p['knots'])
        assert (h,n,knots)==tuple(int(orig[f]) for f in ('held_payload_bytes','raw_rows','knots'));check_count+=3
        assert 0<=q<=min(n-knots,m);check_count+=1
        d=c+s;g=c+h+online;u=(90+24*q if q else 0);lo=10 if q else 0
        # Independently use the margin S-H and a closed online-byte interval.
        margin=s-h;want='DIRECT_PROVEN' if margin<=lo else 'COUPLED_PROVEN' if margin>u else 'HOLD_DIRECT'
        upper_count=min(n-knots,m);want_count='DIRECT_PROVEN' if margin<=0 else 'COUPLED_PROVEN' if margin>(90+24*upper_count if upper_count else 0) else 'HOLD_DIRECT'
        assert r['plan_gate']==want and r['count_gate']==want_count;check_count+=2
        assert int(r['plan_online_lower'])==lo and int(r['plan_online_upper'])==u;check_count+=2
        expected=g if want=='COUPLED_PROVEN' else d
        assert int(r['plan_bytes'])==expected and expected<=d;check_count+=2
        assert (d<=g) if want=='DIRECT_PROVEN' else (g<d) if want=='COUPLED_PROVEN' else True;check_count+=1
        assert int(r['plan_regret_bytes'])==expected-min(d,g) and int(r['plan_saving_bytes'])==d-expected;check_count+=2
        assert int(r['cheap_direct_proven'])==int(h>=45+16*m);check_count+=1
        assert int(r['plan_certified_saving_min'])==(margin-u if want=='COUPLED_PROVEN' else 0);check_count+=1
        counts[want]+=1
        for key in ['all',r['apparatus']]:
            acc=costs[key];acc[0]+=d;acc[1]+=g;acc[2]+=expected;acc[3]+=min(d,g)
    # Exercise raw-or-gzip framing on synthetic request/reply payloads, no raw source values used.
    rng=random.Random(6903);frame_cases=0
    def packet(data):
        g=gzip.compress(data,compresslevel=9,mtime=0);payload=(b'\x01'+g if len(g)<len(data) else b'\x00'+data);return struct.pack('!I',len(payload))+payload
    for q in [1,2,3,8,16,64,256,1024]:
        for mode in ['zeros','random']:
            for j in range(20):
                data=lambda n: bytes(n) if mode=='zeros' else rng.randbytes(n)
                hdr=struct.pack('<4s32sI',b'GET1',data(32),q);req=packet(hdr+data(4*q));hdr2=struct.pack('<4s32sI',b'ROW1',data(32),q);rep=packet(hdr2+data(20*q));assert 5<=len(req)<=45+4*q and 5<=len(rep)<=45+20*q and 10<=len(req)+len(rep)<=90+24*q;frame_cases+=1
    summary=next(r for r in csv.DictReader((out/'summary.csv').open()) if r['level']=='all');d,g,p,o=costs['all'];assert (d,p,o)==tuple(int(summary[f]) for f in ('direct_bytes','plan_gate_bytes','oracle_bytes'));check_count+=3
    v={'status':'PASS','source_trial_matches':len(trials),'parent_matches':len(parents),'source_archive_manifest_entries':manifest,'ledger_predicate_checks':check_count,'synthetic_frame_cases':frame_cases,'classification_counts':dict(counts),'costs_direct_coupled_gate_oracle':dict(costs),'scope':'Independent implementation of ledger checks, not independent analyst, raw replay, or prospective test.'};(out/'independent_audit.json').write_text(json.dumps(v,indent=2)+'\n');print(json.dumps(v,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--evidence',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();check(a.evidence,a.out)
