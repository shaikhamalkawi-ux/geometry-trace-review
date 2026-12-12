'''Independent ledger verifier: reparse exact raw bytes using csv/Decimal, compute signed trapezoid directly, verify stored intervals, decisions, counts and aggregate accounting. Does not import the transfer program.''' 
import argparse,csv,json,hashlib
from pathlib import Path
from decimal import Decimal
from collections import Counter

def load(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--raw-dir',type=Path,required=True);ap.add_argument('--results',type=Path,required=True);a=ap.parse_args();R=a.results
    src=load(R/'source_manifest.csv');q=load(R/'query_ledger.csv');arc=load(R/'archive_summary.csv');bc=load(R/'batch_costs.csv');cut=load(R/'cut_block_audit.csv');s=json.loads((R/'status.json').read_text());count=0
    for r in src:
        b=(a.raw_dir/r['record'].replace('/','_')).read_bytes();assert hashlib.sha256(b).hexdigest()==r['sha256'];assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==r['git_blob'];assert len(b)==int(r['bytes'])
        data=[list(map(Decimal,row)) for row in csv.reader(l for l in b.decode('ascii').splitlines() if not l.startswith('%'))];assert len(data)==int(r['rows']);assert all(len(row)==10 for row in data);assert all(v[0]-u[0]==Decimal('0.001') for u,v in zip(data,data[1:]))
        qq=[x for x in q if x['name']==r['record']];assert len(qq)==18
        for x in qq:
            i,j=int(x['a']),int(x['b']);z=sum((v[1]-u[1])*(u[2]+v[2]) for u,v in zip(data[i:j],data[i+1:j+1]));assert z==int(x['reference']);h=Decimal(x['held']);t='P' if (z==h==0 or z*h>0 and abs(z-h)*20<=abs(z)) else 'F';assert t==x['truth'];assert all(x[m] in ('U',t) for m in ('bare','conditioned','shared'))
            limits=[int(x[k]) for k in ('bare_lower','conditioned_lower','shared_lower','shared_upper','conditioned_upper','bare_upper')];assert limits==sorted(limits);assert limits[2]<=z<=limits[3];count+=1
    assert count==144==s['queries'];assert sum(int(r['rows']) for r in src)==s['rows'];assert sum(int(r['knots']) for r in arc)==s['knots'];assert len(bc)==32;assert len(cut)==s['cut_block_checks'];assert sum(int(r['side_choices']) for r in cut)==s['exhaustive_side_choices']
    for key,v in s['aggregate'].items():
        k,o=key.split('_');bb=[r for r in bc if r['kind']==k and r['objective']==o];assert len(bb)==8
        for f in bb[0]:
            if f not in ('name','kind','objective'):assert sum(int(r[f]) for r in bb)==v[f],(key,f)
        for r in bb:
            for m in ('inside','shorter','row','byte'):assert int(r[m+'_cold_bytes'])==int(r['initial_bytes'])+int(r[m+'_warm_bytes'])
            assert int(r['row_rows'])<=int(r['shorter_rows']) and int(r['byte_warm_bytes'])<=int(r['shorter_warm_bytes'])
        assert sum(int(r['row_rows'])<int(r['shorter_rows']) for r in bb)==v['strict_row_wins_vs_shorter']
        assert sum(int(r['byte_warm_bytes'])<int(r['shorter_warm_bytes']) for r in bb)==v['strict_byte_wins_vs_shorter']
    print(json.dumps({'status':'PASS','raw_files':len(src),'exact_independent_decimal_trapezoid_queries':count,'aggregate_cells_verified':sum(len(v)-4 for v in s['aggregate'].values()),'batch_records':len(bc),'cut_records':len(cut),'source_rows':s['rows']},indent=2))
if __name__=='__main__':main()
