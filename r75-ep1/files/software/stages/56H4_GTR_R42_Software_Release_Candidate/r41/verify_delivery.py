"""Verify exact archive hashes, all saved rows and absolute-allowance ledgers.
Usage: python code/verify_delivery.py PATH_TO_R39_VERIFICATION PATH_TO_R40_BRIDGE
Both directories are the extracted, hash-verified dependencies; no network.
"""
from pathlib import Path
from fractions import Fraction as F
import csv,json,hashlib,gzip,sys
ROOT=Path(__file__).resolve().parents[1];core=Path(sys.argv[1]);bridge=Path(sys.argv[2]);res=ROOT/'results'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def readh(p):
 b=gzip.decompress(p.read_bytes());n=int.from_bytes(b[:4],'little');return json.loads(b[4:4+n]),b[4+n:]
rows=list(csv.DictReader((res/'ablation.csv').open()));front=list(csv.DictReader((res/'alpha_frontier.csv').open()));assert len(rows)==22 and len(front)==440
assert len({(r['record_id'],r['peak_m']) for r in rows})==22
summary={}
for r in rows:
 i=int(r['record_id']);e=r['peak_m'];p=res/'archives'/f'{i:02d}_{e}_gap_only.gtr.gz';q=res/'archives'/f'{i:02d}_{e}_gap_only_minimal.gtr.gz';j=bridge/'results/archives'/f'{i:02d}_{e}_gap_direct.gtr.gz'
 assert [sha(p),sha(q),sha(j)]==[r['gap_only_sha256'],r['minimal_sha256'],r['joint_sha256']];assert [p.stat().st_size,q.stat().st_size,j.stat().st_size]==[int(r['gap_only_bytes']),int(r['gap_only_minimal_bytes']),int(r['joint_bytes'])]
 h,b=readh(p);hm,bm=readh(q);hj,bj=readh(j);assert b==bm and h['source']==hm['source']==hj['source'] and hm['policy']['area']=='not certified'
 for key in hm['certificate']:assert hm['certificate'][key]==h['certificate'][key]
 for x in [h,hj]:
  assert x['certificate']['peak_pass'] and x['certificate']['gap_query']['gap_pass'] and x['mode']=='CANDIDATE';assert x['certificate']['gap_query']['correct'];assert x['certificate']['global_direct']
 assert hj['certificate']['local_direct'] and int(r['gap_only_local_direct'])==sum(w['direct'] for w in h['certificate']['windows'][1:]);assert int(r['gap_only_knots'])==h['m'] and int(r['joint_knots'])==hj['m'];assert r['fallback']=='False'
 cp=json.loads((core/'results/checkpoints'/f'{i:02d}.json').read_text());oc=next(v['certificate'] for v in cp['certificates'] if v['peak_m']==e and v['method']=='anchored_peak')
 for method,c in [('gap_only',h['certificate']),('R39_anchored_peak',oc)]:
  fs=[v for v in front if v['record_id']==str(i) and v['peak_m']==e and v['method']==method];assert len(fs)==10
  for fr,w in zip(fs,c['windows'][1:]):
   S=1<<(2*c['scale_pow2']);J,I,R=(F(int(w[k]),S) for k in ['reference_twice_int','retained_twice_int','export_twice_int']);sg=J==0 or J*I>0 and J*R>0
   assert J==F(int(fr['reference_twice_num']),int(fr['reference_twice_den']));assert sg==(fr['sign_compatible']=='True');assert w['direct']==(fr['direct_zero_alpha']=='True')
   if sg:
    a=F(int(fr['alpha_min_twice_num']),int(fr['alpha_min_twice_den']));assert a==max(F(0),abs(J-I)-abs(J)/20,abs(J-R)-abs(J)/20);assert max(abs(J-I),abs(J-R))<=abs(J)/20+a
    if a>0:assert max(abs(J-I),abs(J-R))>abs(J)/20+a/2
   else:assert fr['alpha_min_twice_num']=='' and fr['alpha_min_twice_den']==''
for e in sorted({r['peak_m'] for r in rows}):
 a=[r for r in rows if r['peak_m']==e];s={k:sum(int(r[k]) for r in a) for k in ['gap_only_bytes','gap_only_minimal_bytes','joint_bytes','gap_only_knots','joint_knots','gap_only_local_direct','gap_only_local_strong']};s.update({k:sum(r[k]=='True' for r in a) for k in ['gap_only_pass','gap_only_global_direct','gap_only_winner_correct','gap_only_margin','joint_winner_correct','joint_margin','fallback']});s['joint_surcharge_matched_pct']=100*(s['joint_bytes']/s['gap_only_bytes']-1);s['joint_surcharge_minimal_pct']=100*(s['joint_bytes']/s['gap_only_minimal_bytes']-1);s['joint_saving_bare_lossless_pct']=100*(1-s['joint_bytes']/5188564);s['joint_local_direct']=110;s['alpha_frontiers']={}
 for method in ['gap_only','R39_anchored_peak']:
  f=[v for v in front if v['peak_m']==e and v['method']==method];s['alpha_frontiers'][method]={'original_pass':sum(v['direct_zero_alpha']=='True' for v in f),'positive_finite':sum(v['alpha_min_twice_num']!='' and int(v['alpha_min_twice_num'])>0 for v in f),'sign_blocked':sum(v['sign_compatible']=='False' for v in f),'max_finite_twice_area_m2':max(float(F(int(v['alpha_min_twice_num']),int(v['alpha_min_twice_den']))) for v in f if v['alpha_min_twice_num']!='')};assert sum(s['alpha_frontiers'][method][k] for k in ['original_pass','positive_finite','sign_blocked'])==110
 assert s['gap_only_pass']==s['gap_only_winner_correct']==s['joint_winner_correct']==11 and s['gap_only_local_direct']==82 and s['gap_only_margin']==s['joint_margin']==9 and s['fallback']==0
 summary[e]=s
print(json.dumps({'status':'PASS','matched_cases':22,'persisted_archive_hashes':66,'minimal_payload_witness_matches':22,'exact_alpha_rows':440,'by_policy':summary},indent=2))
