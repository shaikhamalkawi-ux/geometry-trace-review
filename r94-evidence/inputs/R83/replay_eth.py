"""R83 exact source-bound replay, using original R82 verifier and its time-weight extension.
Usage: python replay_eth.py ETH_selected_review_bundle.zip 'Saari et al_ 2004.xlsx' output_dir
"""
import argparse, collections, csv, hashlib, json, zipfile, zlib
from pathlib import Path
from decimal import Decimal
from fractions import Fraction
import ucsd_replay as base
import eth_time_replay as timed
from epfl_audit_replay import read_sheets

def sha(b):return hashlib.sha256(b).hexdigest()
def write_csv(path,rows):
 assert rows
 cols=list(dict.fromkeys(k for r in rows for k in r))
 with path.open('w',newline='',encoding='utf-8') as f:
  w=csv.DictWriter(f,fieldnames=cols);w.writeheader();w.writerows(rows)
def counts(rows,key):return {x:sum(r[key]==x for r in rows) for x in ('P','F','U')}
def summarize(rows):
 return dict(queries=len(rows),truth=counts(rows,'truth'),bare=counts(rows,'bare'),conditioned=counts(rows,'conditioned'),shared=counts(rows,'shared'),wrong_determinate=sum(any(r[k] not in ('U',r['truth']) for k in ('bare','conditioned','shared')) for r in rows),zero_reference=sum(r['reference']==0 for r in rows),sign_change=sum(r['reference']*r['held']<0 for r in rows),**{k:sum(r[k] for r in rows) for k in ('direct_missing_rows','inside_rows','shorter_rows')})
def channels(header):return [s.strip().split(' CH=')[0] for s in header]
def nums(xs):
 d=[Decimal(x.strip()) for x in xs];assert all(v.is_finite() for v in d);return d

def main():
 ap=argparse.ArgumentParser();ap.add_argument('bundle',type=Path);ap.add_argument('saari',type=Path);ap.add_argument('out',type=Path);a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
 z=zipfile.ZipFile(a.bundle);assert sha(a.bundle.read_bytes())=='937e54e8bdb092c99355a46d30e840e47571b1dac73dc101f53bc44033e27fc9';assert z.testzip() is None
 man=json.loads(z.read('MEMBER_MANIFEST.json'));assert len(man)==525 and len(set(r['bundle_member'] for r in man))==525
 for r in man:
  b=z.read(r['bundle_member']);assert len(b)==r['included_bytes'] and sha(b)==r['included_sha256'];
  if len(b)==r['source_member_size']:assert f'{zlib.crc32(b):08x}'==r['source_member_crc32']
 # Check both pure time weights and complete verifier invariance for a uniform synthetic grid.
 X=[(i*i%91, (i*73)%111-55) for i in range(131)];r=[0]*len(X)
 assert base.compute(X,r)==timed.compute(X,r,[19+3*i for i in range(len(X))])
 assert round(Fraction(0)+Fraction(10,10)*2)==2 and round(Fraction(10,2))==5
 # The actual time-aware implementation checks every final interpolation against Fraction.
 admission=[];qall=[];batches=[];compare=[];stats=[];krows=[]
 def run(trace,scope,X,xd,yd,meta,ts=None,td=None):
  n=len(X);r=[0]*n;cases={'index':base.compute(X,r)}
  if ts is not None:
   cases['recorded_time']=timed.compute(X,r,ts)
   it,ti=cases['index'],cases['recorded_time'];assert it[1]==ti[1];uniform=len(set(b-a for a,b in zip(ts,ts[1:])))==1
   if uniform:assert it==ti
   for p,q in zip(it[2],ti[2]):
    assert (p['a'],p['b'],p['reference'])==(q['a'],q['b'],q['reference'])
    compare.append(dict(trace=trace,a=p['a'],b=p['b'],reference=p['reference'],index_held=p['held'],time_held=q['held'],index_truth=p['truth'],time_truth=q['truth'],index_conditioned=p['conditioned'],time_conditioned=q['conditioned'],index_shorter_rows=p['shorter_rows'],time_shorter_rows=q['shorter_rows'],index_relative_error='' if p['reference']==0 else str(Fraction(abs(p['reference']-p['held']),abs(p['reference']))),time_relative_error='' if q['reference']==0 else str(Fraction(abs(q['reference']-q['held']),abs(q['reference'])))))
  for mode,(K,E,qr,br,dp,plan,completion) in cases.items():
   assert len(qr)==10 and all(r['conditioned'] in ('U',r['truth']) for r in qr)
   qall.extend(dict(trace=trace,scope=scope,mode=mode,x_scale=xd,y_scale=yd,**q) for q in qr)
   # Native-time payload requires an explicit timestamp representation; do not treat inherited byte costs as native-time bytes.
   batches.extend(dict(trace=trace,scope=scope,mode=mode,**{k:v for k,v in b.items() if scope=='processed_wall' or not k.endswith('_bytes')}) for b in br)
   stats.append(dict(trace=trace,scope=scope,mode=mode,rows=n,knots=len(K),cap_x=E[0],cap_y=E[1],dp_matches=dp,plan_checks=plan,completion_checks=completion,**summarize(qr)))
   krows.extend(dict(trace=trace,scope=scope,mode=mode,knot=i,x=X[i][0],y=X[i][1],t='' if ts is None else ts[i]) for i in K)
  print(trace,n,[(k,len(v[0]),counts(v[2],'truth'),counts(v[2],'conditioned')) for k,v in cases.items()],flush=True)
 raw=[r for r in man if r['role']=='raw_full_example']
 # Role names are checked by actual full-file path rather than guessed manifest spelling.
 raw=[r for r in man if r['bundle_member'].startswith('original_members/') and r['source_member'].lower().endswith('.dat')]
 assert len(raw)==4
 for m in sorted(raw,key=lambda r:r['source_member']):
  name=m['source_member'];trace=name.split('/')[2]+'/'+Path(name).name;b=z.read(m['bundle_member']);ls=b.decode('latin1').splitlines();assert ls[0]=='HBM_CATMAN_DATAFILE_31' and ls[4]=='CHANNELS: 132' and ls[5]=='SEPARATOR: 9';n=int(ls[6].split(':')[1]);h=channels(ls[8].split('\t'));u=ls[9].split('\t');rows=[l.split('\t') for l in ls[35:] if l.strip()];assert len(rows)==n and all(len(r)==132 for r in rows)
  ids=[h.index(k) for k in ('TIME1','ACTDISP_EW','ACTLOAD_EW')];assert all(h.count(k)==1 for k in ('TIME1','ACTDISP_EW','ACTLOAD_EW')) and [u[i] for i in ids]==['s','mm','kN'];assert n>=41
  t,x,y=[nums([r[i] for r in rows]) for i in ids];assert all(v!=Decimal(-99999) for v in t+x+y);assert all(b>a for a,b in zip(t,t[1:]))
  ts,td=base.scaled([str(v) for v in t]);xi,xd=base.scaled([str(v) for v in x]);yi,yd=base.scaled([str(v) for v in y]);dts=collections.Counter(b-a for a,b in zip(t,t[1:]));dt=ls[13].split('\t');assert len(dt)==132
  admission.append(dict(trace=trace,scope='raw_actuator',source_member=name,sha256=m['included_sha256'],rows=n,source_start=1,source_end=n,x_channel=h[ids[1]],y_channel=h[ids[2]],time_channel='TIME1',header_dt='|'.join(dt[i] for i in ids),actual_dt_min=str(min(dts)),actual_dt_max=str(max(dts)),actual_dt_mode=str(dts.most_common(1)[0][0]),dt_mode_count=dts.most_common(1)[0][1],distinct_dt=len(dts),uniform=len(dts)==1,time_scale=td,x_scale=xd,y_scale=yd,admission='KEEP_LIMITED_RECORDED_EXPORT_GRID'))
  run(trace,'raw_actuator',list(zip(xi,yi)),xd,yd,{},ts,td)
 processed=[r for r in man if r['bundle_member'].startswith('original_members/') and Path(r['source_member']).name in ('Data_TUA.txt','Data_TUB.txt')];assert len(processed)==2
 for m in sorted(processed,key=lambda r:r['source_member']):
  name=m['source_member'];spec=Path(name).stem.split('_')[1];ls=z.read(m['bundle_member']).decode('latin1').splitlines();assert ls[0]==f'{spec}, processed data, Version 1.0';n=int(ls[3].split(':')[1]);assert n=={'TUA':28497,'TUB':19809}[spec];assert int(ls[2].split(':')[1])==120
  h=channels(ls[4].split('\t'));u=ls[5].split('\t');rows=[l.split('\t') for l in ls[6:]];assert len(rows)==n and len(h)==len(u)==120 and all(len(r)==120 and int(r[0])==i+1 for i,r in enumerate(rows))
  for dx,fy in [('DISP_NS_E_IND','ACTLOAD_NS_E'),('DISP_NS_W_IND','ACTLOAD_NS_W'),('DISP_EW_N_IND','ACTLOAD_EW')]:
   assert h.count(dx)==h.count(fy)==1;ix,iy=h.index(dx),h.index(fy);assert (u[ix],u[iy])==('mm','kN');x=nums([r[ix] for r in rows]);y=nums([r[iy] for r in rows]);valid=[i for i,(v,w) in enumerate(zip(x,y)) if v!=Decimal(-99999) and w!=Decimal(-99999)];runs=[]
   for i in valid:
    if not runs or i!=runs[-1][1]+1:runs.append([i,i])
    else:runs[-1][1]=i
   assert sum(b-a+1 for a,b in runs)==len(valid)
   for l,hidx in runs:
    trace=f'{spec}/{dx}/{l+1}-{hidx+1}';nrun=hidx-l+1;keep=nrun>=41;xi,xd=base.scaled([str(v) for v in x[l:hidx+1]]);yi,yd=base.scaled([str(v) for v in y[l:hidx+1]])
    admission.append(dict(trace=trace,scope='processed_wall',source_member=name,sha256=m['included_sha256'],rows=nrun,source_start=l+1,source_end=hidx+1,x_channel=dx,y_channel=fy,missing_pair_rows=n-len(valid),x_scale=xd,y_scale=yd,admission='KEEP_LIMITED_PROCESSED_COORDINATES' if keep else 'HOLD_LT41'))
    if keep:run(trace,'processed_wall',list(zip(xi,yi)),xd,yd,{})
 sb=a.saari.read_bytes();assert len(sb)==21137 and sha(sb)=='f2827c3e6ced8605220e62027d98460d89627fdc7dab648d4f7dd33c909ff2cf' and hashlib.md5(sb).hexdigest()=='3ad8e4f7464a8f1119ac2add886a54dc';ss=list(read_sheets(a.saari));assert len(ss)==1 and ss[0][0]=='Specimen 4';s,xml,dig,rows,types,forms=ss[0];assert rows[1]=={'A':'Slip [mm]','B':'Shear [kN]'};pairs=[i for i,d in rows.items() if i>1 and 'A' in d and 'B' in d]
 admission.append(dict(trace='EPFL/Saari/Specimen 4',scope='published_table',source_member=a.saari.name,sha256=sha(sb),rows=len(pairs),source_start=min(pairs),source_end=max(pairs),x_channel='Slip [mm]',y_channel='Shear [kN]',admission='HOLD_PREVIOUS_LITERAL_LABEL_GATE',reason='Source sheet Specimen 4 versus published Table 1 label 4; acquisition verified, not relabeled or computed. Native lineage HOLD.'))
 write_csv(a.out/'admission.csv',admission);write_csv(a.out/'query_ledger.csv',qall);write_csv(a.out/'batch_costs.csv',batches);write_csv(a.out/'raw_paired_comparison.csv',compare);write_csv(a.out/'trace_summary.csv',stats);write_csv(a.out/'knots.csv',krows)
 summary={'bundle_sha256':sha(a.bundle.read_bytes()),'members_verified':len(man),'saari_sha256':sha(sb),'saari_pairs':len(pairs),'saari_status':'HOLD_PREVIOUS_LITERAL_LABEL_GATE','groups':{},'paired_comparison':{'queries':len(compare),'held_changed':sum(r['index_held']!=r['time_held'] for r in compare),'truth_changed':sum(r['index_truth']!=r['time_truth'] for r in compare),'conditioned_changed':sum(r['index_conditioned']!=r['time_conditioned'] for r in compare),'time_error_less':sum(abs(r['time_held']-r['reference'])<abs(r['index_held']-r['reference']) for r in compare),'time_error_more':sum(abs(r['time_held']-r['reference'])>abs(r['index_held']-r['reference']) for r in compare)}}
 for scope,mode in [('raw_actuator','index'),('raw_actuator','recorded_time'),('processed_wall','index')]:
  q=[r for r in qall if r['scope']==scope and r['mode']==mode];s=[r for r in stats if r['scope']==scope and r['mode']==mode];br=[r for r in batches if r['scope']==scope and r['mode']==mode and r['objective']=='D'];g={**summarize(q),'traces':len(s),**{k:sum(r[k] for r in s) for k in ('rows','knots','dp_matches','plan_checks','completion_checks')},'decision_batch':{k:sum(r[k] for r in br) for k in ('direct_rows','direct_missing_rows','inside_rows','shorter_rows','row_rows')}}
  if scope=='processed_wall':g['decision_batch'].update({k:sum(r[k] for r in br) for k in ('direct_cold_bytes','shorter_cold_bytes','direct_warm_bytes','shorter_warm_bytes','trusted_scalar_bytes')},cold_wins=sum(r['shorter_cold_bytes']<r['direct_cold_bytes'] for r in br),cold_wins_plus24=sum(r['shorter_cold_bytes']+24<r['direct_cold_bytes'] for r in br),warm_wins=sum(r['shorter_warm_bytes']<r['direct_warm_bytes'] for r in br))
  summary['groups'][scope+'_'+mode]=g
 assert summary['paired_comparison']['queries']==40
 assert all(g['wrong_determinate']==0 for g in summary['groups'].values())
 (a.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2),flush=True)
if __name__=='__main__':main()
