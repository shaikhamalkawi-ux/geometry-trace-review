from pathlib import Path
from collections import Counter, defaultdict
from fractions import Fraction
import csv,json,sys

def audit_external(d):
    fields=['ind_initial','coupled_initial','ind_rows','coupled_rows','oracle_rows','ind_bytes','coupled_bytes','direct_bytes']
    ledger=list(csv.DictReader((d/'results/comparison_ledger.csv').open()))
    parents=list(csv.DictReader((d/'results/parent_witness.csv').open()))
    admissions=list(csv.DictReader((d/'results/source_admission.csv').open()))
    key=lambda x: (x['record'],x['policy'],x['parent'])
    par={key(x):x for x in parents}
    assert len(par)==len(parents)
    assert len({x['pair_sha256'] for x in admissions})==len(admissions)
    assert sum(x['role']=='calibration' for x in admissions)==1
    assert {x['record'] for x in admissions if x['role']=='test'}=={x['record'] for x in parents}
    assert all(x['verified']=='PASS' and 2<=int(x['knots'])<=int(x['rows']) and 0<=Fraction(x['max_export_error'])<=Fraction(x['tolerance']) for x in parents)
    assert len({(*key(x),x['metric'],x['query']) for x in ledger})==len(ledger)
    g=defaultdict(Counter); counts=Counter()
    def sgn(z):return (z>0)-(z<0)
    def verdict(l,u):return 1 if l>0 else -1 if u<0 else 0 if l==u==0 else None
    for r in ledger:
        q=par[key(r)]
        assert q['source']==r['source'] and q['base']==r['base']
        z,L,U,il,iu=map(int,[r['actual'],r['lo'],r['hi'],r['ind_lo'],r['ind_hi']])
        a,c=verdict(il,iu),verdict(L,U);truth=int(r['truth'])
        checks=[
            il<=L<=z<=U<=iu,sgn(z)==truth,
            int(r['ind_initial'])==int(a is not None),int(r['coupled_initial'])==int(c is not None),
            a is None or a==c==truth,c is None or c==truth,
            int(r['held'])==truth or c is None,
            0<=int(r['oracle_rows'])<=int(r['coupled_rows'])<=int(r['ind_rows'])<=int(q['rows']),
            (int(r['coupled_rows'])==0)==bool(r['coupled_initial']=='1'),
            (int(r['ind_rows'])==0)==bool(r['ind_initial']=='1'),
            int(r['ind_bytes'])>=int(r['coupled_bytes'])>=0,
            int(r['direct_bytes'])==165*(c is None)
        ]
        assert all(checks), (d.name,r,checks)
        counts['row_predicates']+=len(checks)
        for record in [r['record'],'ALL']:
            for metric in [r['metric'],'ALL']:
                k=(record,r['policy'],metric)
                h=g[k];h['comparisons']+=1;h['held_errors']+=int(int(r['held'])!=truth)
                for f in fields:h[f]+=int(r[f])
                ib,cb=int(r['ind_bytes']),int(r['coupled_bytes'])
                h['lower_byte_cases']+=int(cb<ib);h['higher_byte_cases']+=int(cb>ib);h['tie_byte_cases']+=int(cb==ib)
    summ=list(csv.DictReader((d/'results/summary.csv').open()))
    assert len(summ)==len(g)
    for r in summ:
        h=g[(r['record'],r['policy'],r['metric'])]
        for k,v in h.items():
            assert int(r[k])==v;counts['aggregate_fields']+=1
        if h['ind_bytes']:
            assert abs(float(r['saving_pct'])-100*(1-h['coupled_bytes']/h['ind_bytes']))<1e-7
        else:assert not r['saving_pct']
        counts['aggregate_fields']+=1
    return ledger,parents,admissions,dict(counts),g

if __name__=='__main__':
    for path in sys.argv[1:]:
        d=Path(path)
        r,p,a,c,g=audit_external(d)
        print(json.dumps({'source':d.name,'comparisons':len(r),'parents':len(p),'admissions':len(a),**c},sort_keys=True))
