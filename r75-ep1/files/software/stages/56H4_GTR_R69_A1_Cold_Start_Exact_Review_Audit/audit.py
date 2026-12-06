"""Separate ledger verifier; validates archived online byte fields and recomputes pooled totals."""
import argparse,csv,json,math,hashlib,zipfile
from collections import defaultdict,Counter
from pathlib import Path
def read(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))
def main(a):
    p=a.results;e=a.evidence;rows=read(p/'cold_start_workloads.csv');parents=read(p/'parent_frames.csv');src=read(p/'source_checks.csv');s=read(p/'cold_start_summary.csv');c=Counter();seen=set();groups=defaultdict(list);pk=lambda r:(r['apparatus'],r['record'],r['policy'],r['parent']);pl={pk(r):r for r in parents};assert len(pl)==120 and len(rows)==5520 and len(src)==7 and sum(int(r['rows']) for r in src)==237325
    for a0,sub in [('Bridge','A2'),('Jacket','A3'),('Pamy2','A4')]:
        trials=[]
        for f in sorted((e/sub/'results').rglob('trials.csv')):trials.extend(read(f))
        archived={}
        for r in trials:
            if r['repeat']!='0' or r['method'] not in ('separate_prefix','coupled_prefix'):continue
            k=(a0,r['record'],r.get('policy','epsilon_0.005'),r['parent'],r['query_ids'],r['method']);assert k not in archived;archived[k]=r
        mine=[r for r in rows if r['apparatus']==a0];assert len(archived)==2*len(mine)
        for r in mine:
            key=pk(r)+(r['query_ids'],);assert key not in seen;seen.add(key);qids=[int(x) for x in r['query_ids'].split(';')];assert qids==sorted(set(qids)) and min(qids)>=0 and max(qids)<36 and len(qids)==int(r['workload_size']);c['query_key_and_scope']+=1
            i=lambda k:int(r[k]);v=pl[pk(r)];assert i('raw_rows')==int(v['rows']) and i('knots')==int(v['knots']) and i('held_payload_bytes')==int(v['held_payload_bytes']) and i('dense_payload_bytes')==int(v['dense_payload_bytes']);c['parent_frame_link']+=4
            assert 0<=i('coupled_rows')<=i('separate_rows')<=i('raw_rows')-i('knots') and i('coupled_rows')<=i('support_rows')<=i('raw_rows');c['row_containment_counts']+=1
            for m in ('separate','coupled'):
                old=archived[key+(m+'_prefix',)];assert i(m+'_rows')==int(old['rows']) and i(m+'_online_bytes')==int(old['request_bytes'])+int(old['response_bytes'])==int(old['application_bytes']);c['archive_link']+=3
                assert i(m+'_total_bytes')==i('common_bytes')+i('held_payload_bytes')+i(m+'_online_bytes');c['total_identity']+=1
            for m in ('dense','support'):
                assert i(m+'_total_bytes')==i('common_bytes')+i(m+'_payload_bytes');c['total_identity']+=1
            assert i('coupled_total_bytes')<=i('separate_total_bytes');c['observed_dominance_vs_separate']+=1;groups[(r['apparatus'],r['policy'],r['workload_size'])].append(r)
    assert len(seen)==5520 and len(groups)==len(s)==15
    for row in s:
        g=groups[(row['apparatus'],row['policy'],row['workload_size'])];assert len(g)==int(row['workloads']);c['aggregate_group_size']+=1
        for col in ('common_bytes','held_payload_bytes','dense_total_bytes','support_total_bytes','separate_total_bytes','coupled_total_bytes','coupled_online_bytes','separate_online_bytes'):
            assert sum(int(r[col]) for r in g)==int(row[col]);c['aggregate_sum']+=1
        for m in ('dense','support','separate'):
            diffs=[int(r[m+'_total_bytes'])-int(r['coupled_total_bytes']) for r in g];assert (sum(x>0 for x in diffs),sum(x==0 for x in diffs),sum(x<0 for x in diffs))==tuple(int(row[f'{v}_vs_{m}']) for v in ('wins','ties','losses'));c['aggregate_win_tie_loss']+=3
            exact=100*sum(diffs)/sum(int(r[m+'_total_bytes']) for r in g);assert math.isclose(exact,float(row['coupled_saving_pct_vs_'+m]),abs_tol=1e-12,rel_tol=1e-12);c['aggregate_saving_pct']+=1
    counts={}
    for app in ['Bridge','Jacket','Pamy2']:
        g=[r for r in rows if r['apparatus']==app];dif=[int(r['support_total_bytes'])-int(r['coupled_total_bytes']) for r in g];counts[app]={'workloads':len(g),'wins':sum(x>0 for x in dif),'ties':sum(x==0 for x in dif),'losses':sum(x<0 for x in dif)}
    result=dict(status='PASS',checks=dict(c),total_checks=sum(c.values()),cold_vs_support_counts=counts,scope='Separate ledger arithmetic and archived online match; not another live service experiment or independent human replication.')
    (p/'independent_ledger_audit.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--results',type=Path,required=True);ap.add_argument('--evidence',type=Path,required=True);main(ap.parse_args())
