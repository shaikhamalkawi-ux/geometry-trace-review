"""Independent source-truth, interval and ledger aggregation audit.
Does not implement or rerun the full parent or disclosure selection algorithm.
"""
from pathlib import Path
import argparse, json,csv,hashlib,zipfile,io,itertools
from collections import Counter,defaultdict
from fractions import Fraction
import numpy as np
def audit(out,manifest,batches):
    def read(n):
        with (out/n).open() as f:return list(csv.DictReader(f))
    R,P,S,C=map(read,('comparison_ledger.csv','parent_witness.csv','source_admission.csv','summary.csv'))
    m=json.loads(manifest.read_text());plan=json.loads((out/'partition_selection_plan.json').read_text())
    n=0;truth_checks=0
    def ck(x):
        nonlocal n
        assert x
        n+=1
    def key(r):return r['record'],r['policy'],r['parent']
    def label(l,u):return 1 if l>0 else -1 if u<0 else 0 if l==u==0 else None
    ck(len(R)==8640);ck(len(P)==240);ck(len(S)==13)
    ck(len({x['pair_sha256'] for x in S})==13)
    ck([r['record'] for r in S if r['role']=='test']==plan['test_records'])
    ck(all(int(x['selected_rows'])==10001 and x['status'].startswith('PASS') for x in S))
    ck(len({(key(r),r['metric'],r['query']) for r in R})==8640)
    parent={key(r):r for r in P}; ck(len(parent)==240)
    counts=Counter(key(r) for r in R);ck(set(counts)==set(parent));ck(all(x==36 for x in counts.values()))
    for r in P:
        ck(0<=Fraction(r['max_export_error'])<=Fraction(r['tolerance']))
        ck(2<=int(r['knots'])<=int(r['rows'])==int(r['end'])-int(r['origin'])+1)
        ck(r['verified']=='PASS')
    tiles={v['original_path']:v for v in m['payload_index']}
    def load(k):
        a=[]
        for path in plan['channels']:
            v=tiles['/'+k+'/'+path]
            with zipfile.ZipFile(batches/v['batch']) as f:b=f.read(v['member'])
            ck(hashlib.sha256(b).hexdigest()==v['payload_sha256'])
            a.append(np.load(io.BytesIO(b),allow_pickle=False)[:10001])
        X=np.column_stack(a).astype('<f8')
        ck(hashlib.sha256(X.tobytes()).hexdigest()==next(s['pair_sha256'] for s in S if s['record']==k))
        return X
    for k in plan['test_records']:
        X=load(k)
        for pk,pp in parent.items():
            if pk[0]!=k:continue
            start,end=int(pp['origin']),int(pp['end'])
            rr=[r for r in R if key(r)==pk]
            ss={int(r['scale']) for r in rr};ck(len(ss)==1);scale=ss.pop()
            z=[]
            for a,b in X[start:end]:
                aa,ad=float(a).as_integer_ratio();bb,bd=float(b).as_integer_ratio()
                assert scale%ad==scale%bd==0
                z.append(abs(aa*(scale//ad)-bb*(scale//bd)))
            for metric in ('abs','square','exceedance'):
                sub=[r for r in rr if r['metric']==metric]
                if metric=='abs': v=z
                elif metric=='square':v=[a*a for a in z]
                else:
                    tau={int(r['threshold']) for r in sub};ck(len(tau)==1);t=tau.pop()
                    v=[int(a>t) for a in z]
                pref=list(itertools.accumulate(v,initial=0))
                for r in sub:
                    a,b=map(int,r['A'].split(':'));c,d=map(int,r['B'].split(':'))
                    actual=(d-c)*(pref[b]-pref[a])-(b-a)*(pref[d]-pref[c])
                    ck(actual==int(r['actual']));truth_checks+=1
                    l,u,il,iu=map(int,(r['lo'],r['hi'],r['ind_lo'],r['ind_hi']))
                    ck(il<=l<=actual<=u<=iu)
                    truth=(actual>0)-(actual<0)
                    ck(truth==int(r['truth']))
                    iv,cv=label(il,iu),label(l,u)
                    ck(int(r['ind_initial'])==int(iv is not None))
                    ck(int(r['coupled_initial'])==int(cv is not None))
                    ck(iv is None or iv==cv==truth)
                    ck(cv is None or cv==truth)
                    ck(int(r['held'])==truth or cv is None)
                    ck(0<=int(r['oracle_rows'])<=int(r['coupled_rows'])<=int(r['ind_rows']))
                    ck((int(r['ind_rows'])==0)==(int(r['ind_bytes'])==0)==(iv is not None))
                    ck((int(r['coupled_rows'])==0)==(int(r['coupled_bytes'])==0)==(cv is not None))
                    ck((int(r['direct_bytes'])==0)==(cv is not None))
                    ck(r['source']==pp['source'] and r['base']==pp['base'])
    for r in C:
        rr=[x for x in R if x['policy']==r['policy'] and r['record'] in ('ALL',x['record']) and r['metric'] in ('ALL',x['metric'])]
        ck(len(rr)==int(r['comparisons']))
        ck(sum(x['held']!=x['truth'] for x in rr)==int(r['held_errors']))
        for f in ['ind_initial','coupled_initial','ind_rows','coupled_rows','oracle_rows','ind_bytes','coupled_bytes','direct_bytes']:
            ck(sum(int(x[f]) for x in rr)==int(r[f]))
        for op,f in [(lambda a,b:a<b,'lower_byte_cases'),(lambda a,b:a>b,'higher_byte_cases'),(lambda a,b:a==b,'tie_byte_cases')]:
            ck(sum(op(int(x['coupled_bytes']),int(x['ind_bytes'])) for x in rr)==int(r[f]))
        a,b=int(r['ind_bytes']),int(r['coupled_bytes'])
        ck((a==0 and not r['saving_pct']) or (a>0 and abs(float(r['saving_pct'])-100*(1-b/a))<1e-7))
    result=dict(status='PASS',assertions=n,source_truth_contrasts=truth_checks,comparisons=len(R),parents=len(P),source_records=len(S),summary_rows=len(C),scope='Independent direct exact contrast from source prefix sums using recorded scales and held thresholds; interval and aggregation audit. Does not independently rebuild parents, thresholds, interval endpoints or transport packets.')
    (out/'independent_bridge_audit.json').write_text(json.dumps(result,indent=2)+'\n');print(result)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--output',type=Path,required=True);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--batches',type=Path,required=True)
    a=p.parse_args();audit(a.output,a.manifest,a.batches)
