from pathlib import Path
from fractions import Fraction
import csv,json,hashlib,collections
P=Path(__file__).resolve().parent
for line in (P/'SHA256SUMS.txt').read_text().splitlines():
    h,n=line.split('  ',1);assert hashlib.sha256((P/n).read_bytes()).hexdigest()==h,n
s=json.loads((P/'results/summary.json').read_text());read=lambda n:list(csv.DictReader((P/'results'/n).open()))
a=read('admission.csv');q=read('query_ledger.csv');b=read('batch_rows.csv');p=read('paired_comparison.csv');t=read('trace_summary.csv')
assert len(a)==26 and len(q)==520 and len(b)==156 and len(p)==260 and len(t)==52
assert len({(r['file'],r['mode'],r['a'],r['b']) for r in q})==520
assert sum(int(r['force_rows']) for r in a)==286331 and sum(int(r['table_rows']) for r in a)==1145315
for r in q:
    z,h=int(r['reference']),int(r['held']);truth='P' if z==h==0 or (z*h>0 and abs(z-h)*20<=abs(z)) else 'F';assert truth==r['truth']
    for k in ['bare','conditioned','shared']:
        l,u=int(r[k+'_lower']),int(r[k+'_upper']);assert l<=z<=u
        if h==0: ans='P' if l==u==0 else 'F' if u<0 or l>0 else 'U'
        else:
            hh=h
            if hh<0:l,u,hh=-u,-l,-hh
            lo,hi=Fraction(20*hh,21),Fraction(20*hh,19)
            ans='P' if l>=lo and u<=hi else 'F' if u<lo or l>hi else 'U'
        assert ans==r[k] and ans in ('U',truth)
for mode in ['index','recorded_time']:
    r=[v for v in q if v['mode']==mode];assert len(r)==260
    for k in ['truth','bare','conditioned','shared']:assert dict(collections.Counter(v[k] for v in r))==s['modes'][mode][k]
    for o in ['D','X','D_shared']:
        rr=[v for v in b if v['mode']==mode and v['objective']==o];assert len(rr)==26
        for k in ['required','direct_missing_rows','inside_rows','shorter_rows','row_rows']:assert sum(int(v[k]) for v in rr)==s['modes'][mode]['row_comparison'][o][k]
assert sum(v['held_changed']=='True' for v in p)==258
assert dict(collections.Counter(v['error_comparison'] for v in p))=={'improved':129,'worsened':129,'tie':2}
print('PASS: release manifest, 26 identities, 520 mode-windows, 156 batch rows and 260 paired rows; saved-ledger checks only')
