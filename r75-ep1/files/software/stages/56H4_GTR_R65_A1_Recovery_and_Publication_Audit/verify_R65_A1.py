"""Verify preserved R65 and interrupted notebook evidence without raw-data downloads.
Usage: python verify_R65_A1.py /path/to/56H4_GTR_R65_Research_and_Transfer_PRIVATE.zip
Run with normal Python (assertions enabled). No new raw-data replay is claimed.
"""
import sys, tempfile, zipfile, hashlib, json, csv, collections
from pathlib import Path
from audit_external_ledgers import audit_external
assert sys.flags.optimize == 0
BASE='e7518e948d6b1d6133aa86ae03f19fa93698d95534acc266062acb904684ef1f'
ROOT=Path(__file__).resolve().parent

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def unpack(src,d):
    d.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(src) as z:
        assert z.testzip() is None
        for member in z.infolist():
            target=(d/member.filename).resolve(); assert target.is_relative_to(d.resolve()),member.filename
        z.extractall(d)
def manifest(d):
    entries=(d/'SHA256SUMS.txt').read_text().splitlines()
    for line in entries:
        h,n=line.split('  ',1); assert sha(d/n)==h,n
    return len(entries)

def main():
    base=Path(sys.argv[1]); assert sha(base)==BASE
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp); r=p/'R65'; unpack(base,r); counts={'R65':manifest(r)}
        e1,e2,st,old,src=[p/n for n in ('E1','E2','stopped','R62','source')]
        for d,z in [(e1,r/'56H4_GTR_R64_E1_External_Pilot_PRIVATE_Evidence.zip'),(e2,r/'56H4_GTR_R64_E2_HellBridge_Partition_Replay_PRIVATE.zip'),(st,ROOT/'Interrupted_Colab_Original_Evidence.zip'),(old,r/'56H4_GTR_R62_NewChat_Transfer.zip'),(src,r/'56H4_GTR_R65_Overleaf_Source_AUTHOR_REVIEW.zip')]:
            unpack(z,d);counts[d.name]=manifest(d)
        identity=json.loads((st/'results/source_identity.json').read_text()); meta=json.loads((st/'results/drive_source_metadata.json').read_text()); lock=json.loads((e2/'bridge_source_lock.json').read_text()); status=json.loads((st/'results/final_status.json').read_text())
        assert json.loads((st/'source/source_lock.json').read_text())==lock
        assert identity['status']=='PASS' and identity['sha256']==meta['sha256Checksum']==lock['sha256'] and identity['md5']==meta['md5Checksum']==lock['md5'] and identity['bytes']==int(meta['size'])==lock['bytes'] and meta['id']==lock['source_file_id']
        assert status['status']=='HOLD_NOT_STARTED'
        assert not (st/'results/comparison_ledger.csv').exists()
        match=[]
        for name in ['calibration.json','selection_plan.json','synthetic.json']:
            assert sha(st/'results'/name)==sha(e2/'results'/name);match.append(name)
        for name in ['query_math.py','external_transfer.py','bridge_runner.py','BRIDGE_PROTOCOL.md']:
            assert sha(st/'source'/name)==sha(e2/name);match.append(name)
        total=collections.Counter(); cohorts={}
        for d in (e1,e2):
            l,parents,admissions,c,_=audit_external(d)
            tests=[a for a in admissions if a['role']=='test']; policies={}
            x=collections.Counter(c); x.update({'comparisons':len(l),'recordings':len(tests),'rows':sum(int(a.get('selected_rows',a.get('rows'))) for a in tests),'wrong_held':sum(a['held']!=a['truth'] for a in l),'lower_bytes':sum(int(a['coupled_bytes'])<int(a['ind_bytes']) for a in l),'equal_bytes':sum(int(a['coupled_bytes'])==int(a['ind_bytes']) for a in l)})
            for policy in sorted({a['policy'] for a in l}):
                rows=[a for a in l if a['policy']==policy]; par=[a for a in parents if a['policy']==policy]; ib=sum(int(a['ind_bytes']) for a in rows); cb=sum(int(a['coupled_bytes']) for a in rows)
                policies[policy]={'comparisons':len(rows),'separate_bytes':ib,'coupled_bytes':cb,'saving_pct':100*(ib-cb)/ib,'retention_pct':100*sum(int(a['knots']) for a in par)/sum(int(a['rows']) for a in par)}
            total.update(x);cohorts[d.name]={'counts':dict(x),'policies':policies}
        assert dict(total)=={'row_predicates':138240,'aggregate_fields':2016,'comparisons':11520,'recordings':16,'rows':516400,'wrong_held':502,'lower_bytes':6643,'equal_bytes':4877},total
        print(json.dumps({'status':'PASS_LEDGER_AND_RECOVERY_AUDIT','baseline_sha256':BASE,'manifest_entries':counts,'interrupted_run_status':status['status'],'recorded_original_source_identity':identity,'identical_stopped_vs_completed':match,'external_totals':dict(total),'cohorts':cohorts,'limits':'No raw data rehash or full raw replay performed by this script. Completed partition replay and original-source identity log are separate evidence.'},indent=2))
if __name__=='__main__':main()
