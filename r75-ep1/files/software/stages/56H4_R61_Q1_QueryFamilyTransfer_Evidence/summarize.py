"""Audit and deterministic aggregation of the R61-Q1 ledger."""
import csv,json,sys,collections
from pathlib import Path
ROOT=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parent
rows=list(csv.DictReader((ROOT/'ledger.csv').open()));adm=list(csv.DictReader((ROOT/'admission.csv').open()));assert len(rows)==35280 and len(adm)==980
counts=collections.Counter();keys=set();A={(r['app'],r['record'],r['policy'],r['parent'],r['joint']):r for r in adm};assert len(A)==980
cols=['truth','held','ind_initial','coupled_initial','ind_rows','coupled_rows','oracle_rows','ind_bytes','coupled_bytes','direct_bytes','lo','hi','ind_lo','ind_hi','actual']
for r in rows:
    for c in cols:r[c]=int(r[c])
    a=tuple(r[k] for k in ('app','record','policy','parent','joint'));k=a+(r['metric'],r['query']);assert k not in keys;keys.add(k);counts[a]+=1;ref=A[a];assert r['source']==ref['source'] and r['base']==ref['base']
    assert r['ind_lo']<=r['lo']<=r['actual']<=r['hi']<=r['ind_hi']
    v=lambda a,b: 1 if a>0 else -1 if b<0 else 0 if a==b==0 else None
    x=(r['actual']>0)-(r['actual']<0);assert r['truth']==x
    i=v(r['ind_lo'],r['ind_hi']);c=v(r['lo'],r['hi']);assert r['ind_initial']==int(i is not None) and r['coupled_initial']==int(c is not None) and (i is None or i==c==x) and (c is None or c==x)
    assert 0<=r['oracle_rows']<=r['coupled_rows']<=r['ind_rows']<=int(ref['rows'])-1
    assert (r['ind_rows']==0)==bool(r['ind_initial']);assert (r['coupled_rows']==0)==bool(r['coupled_initial']);assert (r['oracle_rows']==0)==bool(r['coupled_initial'])
    assert (r['coupled_bytes']==0)==bool(r['coupled_initial']);assert (r['ind_bytes']==0)==bool(r['ind_initial']);assert (r['direct_bytes']==0)==bool(r['coupled_initial'])
    assert r['truth']==r['held'] or not r['coupled_initial'] or c!=r['held']
assert set(counts.values())=={36} and set(counts)==set(A)

def summarize(xs):
    n=len(xs);s={c:sum(r[c] for r in xs) for c in ('ind_initial','coupled_initial','ind_rows','coupled_rows','oracle_rows','ind_bytes','coupled_bytes','direct_bytes')}
    s.update(n=n,held_wrong=sum(r['truth']!=r['held'] for r in xs),held_wrong_abstain=sum(r['truth']!=r['held'] and not r['coupled_initial'] for r in xs),held_wrong_corrected_initial=sum(r['truth']!=r['held'] and r['coupled_initial'] for r in xs),source_ties=sum(r['truth']==0 for r in xs),coupled_ties_initial=sum(r['truth']==0 and r['coupled_initial'] for r in xs),bounds_tighter=sum((r['lo'],r['hi'])!=(r['ind_lo'],r['ind_hi']) for r in xs),byte_better=sum(r['coupled_bytes']<r['ind_bytes'] for r in xs),byte_worse=sum(r['coupled_bytes']>r['ind_bytes'] for r in xs),oracle_equals_full=sum(r['coupled_rows']==r['oracle_rows'] and not r['coupled_initial'] for r in xs))
    s['added_initial']=s['coupled_initial']-s['ind_initial'];s['byte_saving_pct']=100*(1-s['coupled_bytes']/s['ind_bytes']) if s['ind_bytes'] else None;s['row_saving_pct']=100*(1-s['coupled_rows']/s['ind_rows']) if s['ind_rows'] else None
    return s

def group(key):
    d=collections.defaultdict(list)
    for r in rows:d[key(r)].append(r)
    return {k:summarize(x) for k,x in sorted(d.items())}
s={'all':summarize(rows),'app':group(lambda r:r['app']),'metric':group(lambda r:r['metric']),'app_metric':group(lambda r:r['app']+' / '+r['metric']),'query_family':group(lambda r:'nested_unequal' if 'full' in r['query'] else 'original_pairs'),'record':group(lambda r:r['app']+' / '+r['record'])}
s['record_counts']={app:sum(k.startswith(app+' / ') for k in s['record']) for app in s['app']}
s['record_benefit_counts']={app:dict(smaller=sum(v['coupled_bytes']<v['ind_bytes'] for k,v in s['record'].items() if k.startswith(app+' / ')),larger=sum(v['coupled_bytes']>v['ind_bytes'] for k,v in s['record'].items() if k.startswith(app+' / ')),tie=sum(v['coupled_bytes']==v['ind_bytes'] for k,v in s['record'].items() if k.startswith(app+' / '))) for app in s['app']}
(ROOT/'summary.json').write_text(json.dumps(s,indent=2)+'\n')
with (ROOT/'metric_summary.csv').open('w',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=['group']+list(s['all']));writer.writeheader()
    for group,v in [('Overall',s['all'])]+list(s['app_metric'].items())+list(s['query_family'].items()):writer.writerow(dict(group=group,**v))
print(json.dumps({k:v for k,v in s.items() if k!='record'},indent=2))
