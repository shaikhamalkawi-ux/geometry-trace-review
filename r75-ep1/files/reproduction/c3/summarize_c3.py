from pathlib import Path
from collections import Counter
import json,csv,hashlib,sys
P=Path(__file__).resolve().parent/'results';rows=json.loads((P/'all_candidates.json').read_text());refs=json.loads((P/'locked_R44_refs.json').read_text());audit=json.loads((P/'independent_all.json').read_text());dep=json.loads((P/'qpet_policy_dependence.json').read_text());assert len(rows)==88 and all(r['status']=='PASS' for r in rows) and audit['replays']==audit['admitted']==88 and audit['area_predicates']==968 and all(r['replay']=='PASS' for r in audit['rows']);assert len(dep)==22 and all(d['identical_payload_excluding_header'] and d['identical_certificate'] for d in dep)
for r in rows:
 b=(P/r['path']/'selected.bin').read_bytes();assert len(b)==r['complete_bytes'] and hashlib.sha256(b).hexdigest()==r['sha256']
cols=list(dict.fromkeys(k for r in rows for k in r));f=(P/'all_candidates.csv').open('w',newline='');w=csv.DictWriter(f,fieldnames=cols);w.writeheader();w.writerows(rows);f.close()
summ=[];detail=[];base_checks=[]
for policy in ('0.000005','0.000020'):
 g={int(r['record']):int(r['bytes']) for r in refs if r['peak_m']==policy and r['selection']=='gtr'};z={int(r['record']):int(r['bytes']) for r in refs if r['peak_m']==policy and r['selection']=='any'};full={int(r['record']):int(r['bytes']) for r in refs if r['peak_m']==policy and r['selection']=='full'};assert len(g)==len(z)==len(full)==11
 for name,bb in [('GTR_locked_R44',g),('ZFP_best_locked_R44',z),('full_locked_R44',full)]:
  summ.append(dict(policy=policy,method=name,records=11,admitted=11,bytes=sum(bb.values()),smaller_than_GTR=sum(bb[i]<g[i] for i in g),equal_to_GTR=sum(bb[i]==g[i] for i in g),holdout_bytes=sum(bb[i] for i in bb if i!=0),saving_vs_GTR_pct=100*(1-sum(bb.values())/sum(g.values()))))
 for base in ['ZFP','QPET-original-scalar']:
  for ad in ['component_caps','signed_sparse']:
   q=sorted([r for r in rows if r['policy']==policy and r['base']==base and r['adapter']==ad],key=lambda r:r['record']);assert len(q)==11;bt=sum(r['complete_bytes'] for r in q);s=dict(policy=policy,method=base+'_'+ad,records=11,admitted=sum(r['status']=='PASS' for r in q),bytes=bt,smaller_than_GTR=sum(r['complete_bytes']<g[r['record']] for r in q),equal_to_GTR=sum(r['complete_bytes']==g[r['record']] for r in q),holdout_bytes=sum(r['complete_bytes'] for r in q[1:]),holdout_smaller=sum(r['complete_bytes']<g[r['record']] for r in q[1:]),saving_vs_GTR_pct=100*(1-bt/sum(g.values())),holdout_saving_vs_GTR_pct=100*(1-sum(r['complete_bytes'] for r in q[1:])/sum(g[i] for i in g if i)),patch_rows=sum(r['patch_rows'] for r in q),whole_window_fallbacks=sum(r.get('whole_window_fallbacks',0) for r in q),sg_nonzero_correction_archives=sum(r['correction_bytes']>0 for r in q),priority_winner_correct=sum(r['winner_correct'] for r in q),strict_margin=sum(r['strict_margin'] for r in q));summ.append(s)
   for r in q:detail.append(dict(record=r['record'],policy=policy,method=s['method'],bytes=r['complete_bytes'],GTR_bytes=g[r['record']],prior_best_ZFP_bytes=z[r['record']],full_bytes=full[r['record']],patch_rows=r['patch_rows'],area_pass=r['area_pass'],status=r['status'],saving_vs_GTR_pct=100*(1-r['complete_bytes']/g[r['record']])))
  for i in range(11):
   cert=json.loads((P/f'{i:02d}'/(policy+'_'+base)/'base_certificate.json').read_text());base_checks.append(dict(record=i,policy=policy,base=base,coordinate_pass=cert['peak_pass'],gap_pass=cert['gap_pass'],area_pass=sum(w[-1] for w in cert['windows']),pass_all=cert['pass']))
for fn,rs in [('aggregate.csv',summ),('record_comparison.csv',detail),('unadapted_base_predicates.csv',base_checks)]:
 keys=list(dict.fromkeys(k for r in rs for k in r));f=(P/fn).open('w',newline='');w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rs);f.close()
(P/'aggregate.json').write_text(json.dumps(summ,indent=2)+'\n');print('Aggregate rows',len(summ),'record comparisons',len(detail),'base predicates',len(base_checks));print('unadapted pass:',Counter((a['base'],a['policy'],a['pass_all']) for a in base_checks))
