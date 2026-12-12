#!/usr/bin/env python3
"""Portable checks of the saved R94 numerical evidence. No original instrument data required.
These checks are not new raw-source executions, timing measurements or human validation.
"""
from pathlib import Path
from collections import Counter, defaultdict
from fractions import Fraction as Q
import hashlib, csv, json, sys
if not __debug__: raise RuntimeError('Use ordinary Python, not -O')
P=Path(__file__).resolve().parent; I=P/'inputs'
def sha(b): return hashlib.sha256(b).hexdigest()
def require(c,m):
    if not c: raise ValueError(m)
def rows(p):
    with (I/p).open(newline='') as f: return list(csv.DictReader(f))
def js(p): return json.loads((I/p).read_text())
def count(rs,key):return {k:sum(r[key]==k for r in rs) for k in 'PFU'}
def verdict(lo,hi,h):
    l,u=sorted((Q(h*20,21),Q(h*20,19)))
    return 'P' if l<=lo<=hi<=u else 'F' if hi<l or lo>u else 'U'
def key(r):return (r['scope'],r['trace'],r['kind'])
def summ(rs,k):return sum(int(r[k]) for r in rs)
def signed(lo,hi):return '+' if lo>0 else '-' if hi<0 else '0' if lo==hi==0 else '?'
reg=json.loads((P/'SOURCE_MEMBER_REGISTER.json').read_text());require(len({r['packaged_path'] for r in reg})==len(reg),'member unique')
for r in reg:
    b=(P/r['packaged_path']).read_bytes();require(len(b)==r['size'] and sha(b)==r['sha256'],r['packaged_path'])
q=rows('R85/results/receiver_queries.csv');b=rows('R85/results/wire_batches.csv');n=rows('R85/results/negotiation_sensitivity.csv');s=rows('R85/results/wire_summary.csv')
require(len(q)==1012 and len(b)==len(n)==84 and len({(r['scope'],r['trace']) for r in b})==66,'R85 frame');QK={(*key(r),int(r['a']),int(r['b'])):r for r in q};require(len(QK)==1012,'R85 unique queries')
by=defaultdict(list)
for r in q:
    z,h,lo,hi=map(int,(r['reference'],r['held'],r['lower'],r['upper']));v=verdict(lo,hi,h);t=verdict(z,z,h)
    require(lo<=z<=hi and r['initial']==v and r['final']==t and v in (t,'U'),'R85 verdict')
    require((int(r['completed_reference'])==z) if v=='U' else r['completed_reference']=='','R85 completion');by[key(r)].append(r)
require(count(q,'initial')=={'P':764,'F':160,'U':88} and count(q,'final')=={'P':820,'F':192,'U':0},'R85 total')
N={key(r):r for r in n};require(len(N)==84 and set(N)==set(by),'request keys')
for r in b:
    qq=by[key(r)];nn=N[key(r)];require(len(qq)==int(r['queries']),'batch queries')
    for c in 'PFU':require(count(qq,'initial')[c]==int(r['initial_'+c]),'batch initial')
    for c in 'PF':require(count(qq,'final')[c]==int(r['truth_'+c]),'batch final')
    for codec in ['plain','zlib']:
        for mode in ['cold','warm']:
            a=int(r[f'certificate_{mode}_{codec}']);d=int(r[f'direct_{mode}_{codec}']);c=int(nn[f'cert_{mode}_{codec}']);require(c==a+int(nn[f'request2_{codec}']) and d==int(nn[f'direct_{mode}_{codec}']) and (c<d)==(nn[f'win_{mode}_{codec}']=='True'),'request accounting')
for r in s:
    g=[x for x in b if x['scope']==r['scope']];require(len(g)==int(r['batches']),'scope batches')
    for codec in ['plain','zlib']:
        for mode in ['cold','warm']:
            a=f'certificate_{mode}_{codec}';d=f'direct_{mode}_{codec}';require(summ(g,a)==int(r[a]) and summ(g,d)==int(r[d]),'scope bytes');require(sum(int(x[a])<int(x[d]) for x in g)==int(r[f'wins_{mode}_{codec}']),'scope wins')
wins={mode:sum(int(r[f'certificate_{mode}_zlib'])<int(r[f'direct_{mode}_zlib']) for r in b) for mode in ['cold','warm']};requestwins={m:sum(r[f'win_{m}_zlib']=='True' for r in n) for m in ['cold','warm']};require(wins=={'cold':48,'warm':84} and requestwins=={'cold':48,'warm':83},'wins')
# Persistent original-row transmission: reaggregate actual saved lifecycle byte lengths.
c=rows('R87/cache/cache_trace_results.csv');cs=rows('R87/cache/cache_summary.csv');require(len(c)==264,'R87 trace/order/start');require(len({(r['scope'],r['trace'],r['order'],r['start']) for r in c})==264,'R87 uniqueness')
for r in cs:
    g=[x for x in c if all(x[k]==r[k] for k in ['scope','order','start'])];require(len(g)==int(r['traces']),'R87 group traces')
    for k in ['batches','queries','new_cert_rows','new_direct_rows','cert_plain','cert_zlib','cert_req2_plain','cert_req2_zlib','direct_plain','direct_zlib','scalar_plain','scalar_zlib']:require(summ(g,k)==int(r[k]),'R87 sum '+k)
    for codec in ['plain','zlib']:
        for r2 in ['cert','cert_req2']:
            require(sum(int(x[r2+'_'+codec])<int(x['direct_'+codec]) for x in g)==int(r[f'{r2}_wins_{codec}']),'R87 wins')
life={};multi={}
for order in ['inherited','reverse']:
    for start in ['cold','common_archive']:
        g=[x for x in c if x['order']==order and x['start']==start];require(len(g)==66,'lifecycle frame');w=sum(int(x['cert_req2_zlib'])<int(x['direct_zlib']) for x in g);life[order+'/'+start]=w;require(w==(30 if start=='cold' else 65),'lifecycle wins')
        g=[x for x in g if int(x['batches'])>1];require(len(g)==18 and all(int(x['cert_req2_zlib'])<int(x['direct_zlib']) for x in g),'actual repeated traces');multi[order+'/'+start]=[summ(g,'direct_zlib'),summ(g,'cert_req2_zlib')]
require(multi['inherited/cold']==[3083282,216549],'multi totals')
# Full-scope guarded receiver and identity-bound cache; match original packet/result evidence.
e1=(I/'R90/results/pass1/evidence.json').read_bytes();e2=(I/'R90/results/pass2/evidence.json').read_bytes();require(e1==e2 and sha(e1)=='a320ff4de3304e61db51a8a49e78189f05069639dce53ee67c52346b8f353718','cache evidence');E=json.loads(e1);require(len(E)==84,'cache frame')
checks=Counter();seen=set();nq=0;nc=0;hits=0
for e in E:
    fn=f"{e['ordinal']:03d}_evidence.json";p='results/runs/pass1_all/'+fn;o=js('R89/'+p)
    a=(I/'R89'/p).read_bytes();require(a==(I/'R89/results/runs/pass2_all'/fn).read_bytes()==(I/'R90/locked_prior'/p).read_bytes(),'R89 checkpoint parity')
    require(all(e[k]==o[k] for k in ['ordinal','scope','trace','kind','packet_sha256','queries']),'packet parity');require(e['archive_sha256']==o['packet_sha256'][0],'archive hash');ident=(e['scope'],e['trace'],e['archive_sha256']);require(e['cache_hit']==(ident in seen),'actual reuse');seen.add(ident);hits+=e['cache_hit']
    for k,v in o['block_checks'].items():
        require(e['R88_checks'][k]==e['R90_cold_checks'][k]==v,'block checks');require(e['R90_persistent_checks'][k]==(0 if k=='archive' and e['cache_hit'] else v),'reuse checks');checks[k]+=v;checks['persistent_'+k]+=e['R90_persistent_checks'][k]
    require(len(e['queries_result'])==len(o['queries_result'])==e['queries'],'receiver batch size')
    for x,r in zip(e['queries_result'],o['queries_result']):
        v=QK[(e['scope'],e['trace'],e['kind'],int(r['a']),int(r['b']))]
        for k in ['held','lower','upper']:require(int(x[k])==int(r[k])==int(v[k]),'receiver exact '+k)
        for k in ['initial','final']:require(x[k]==r[k]==v[k],'receiver verdict '+k)
        require(int(r['reference'])==int(v['reference']),'reference')
        require((int(x['exact_reference_when_completed'])==int(v['reference'])) if x['initial']=='U' else x['exact_reference_when_completed'] is None,'cache completion');nq+=1;nc+=x['initial']=='U'
require((nq,nc,hits)==(1012,88,18) and checks=={'archive':43599,'endpoints':1021,'completion':139,'persistent_archive':37198,'persistent_endpoints':1021,'persistent_completion':139},'cache totals')
time=[]
for p in [1,2]:
    rr=[x for x in rows('R89/results/timing_observations.csv') if int(x['pass_id'])==p];require(len(rr)==84,'guard timing');a,b2=[summ(rr,k) for k in ['legacy_cpu_ns','checked_cpu_ns']];time.append({'pass':p,'guard_ratio':b2/a})
    rr=rows(f'R90/results/pass{p}/timing.csv');require(len(rr)==84,'reuse timing')
    for x,e in zip(rr,E):require(int(x['ordinal'])==e['ordinal'] and x['scope']==e['scope'] and x['trace']==e['trace'] and (x['cache_hit']=='True')==e['cache_hit'],'timing key')
    for k,g in [('all',rr),('hit',[x for x in rr if x['cache_hit']=='True']),('miss',[x for x in rr if x['cache_hit']=='False'])]:
        a,b2,c2=[summ(g,v+'_cpu_ns') for v in ['R88','R90_cold','R90_persistent']];time.append({'pass':p,'group':k,'checked_cpu_ns':a,'no_reuse_cpu_ns':b2,'reuse_cpu_ns':c2,'reduction_pct':100*(1-c2/b2)})
# Common recorded grid: independently check reference verdicts and paired absolute errors.
a=rows('R92/results/admission.csv');l=rows('R92/source_grid_lock.csv');d=rows('R92/results/query_ledger.csv');p=rows('R92/results/paired_comparison.csv');w=rows('R92/results/batch_rows.csv');require(len(a)==len(l)==26 and len(d)==520 and len(p)==260 and len(w)==156,'R92 dimensions');L={r['filename']:r for r in l};A={r['file']:r for r in a};require(set(A)==set(L),'R92 keys')
for k,r in A.items():require(r['sha256']==L[k]['sha256'] and int(r['force_rows'])==int(L[k]['exact_common_timestamps']) and L[k]['exact_stride4']=='True','R92 clock identity saved')
require(summ(a,'force_rows')==286331 and summ(a,'table_rows')==1145315,'R92 source counts');D={}
for r in d:
    k=(r['file'],int(r['a']),int(r['b']),r['mode']);require(k not in D,'R92 duplicate');D[k]=r;z,h=map(int,(r['reference'],r['held']));t=verdict(z,z,h);require(t==r['truth'],'R92 truth')
    for c3 in ['bare','conditioned','shared']:
        lo,hi=int(r[c3+'_lower']),int(r[c3+'_upper']);v=verdict(lo,hi,h);require(lo<=z<=hi and v==r[c3] and v in (t,'U'),'R92 interval')
comp=Counter();changed=0
for r in p:
    k=(r['file'],int(r['a']),int(r['b']));u,v=D[(*k,'index')],D[(*k,'recorded_time')];z=int(u['reference']);h0,h1=int(u['held']),int(v['held']);require(z==int(v['reference']) and u['conditioned']==v['conditioned'],'R92 paired');er0,er1=abs(z-h0),abs(z-h1);c3='improved' if er1<er0 else 'worsened' if er1>er0 else 'tie';require(c3==r['error_comparison'] and (h0!=h1)==(r['held_changed']=='True'),'paired error');comp[c3]+=1;changed+=h0!=h1
require(changed==258 and comp=={'improved':129,'worsened':129,'tie':2},'R92 paired total');rc={}
for mode in ['index','recorded_time']:
    g=[x for x in d if x['mode']==mode];require(count(g,'conditioned')=={'P':237,'F':1,'U':22} and count(g,'truth')=={'P':259,'F':1,'U':0},'R92 verdicts');g=[x for x in w if x['mode']==mode and x['objective']=='D'];require(len(g)==26 and summ(g,'direct_missing_rows')==40254 and summ(g,'shorter_rows')==373,'R92 row sums');rc[mode]={'warm_wins':sum(int(r['shorter_rows'])<int(r['direct_missing_rows']) for r in g),'cold_wins':sum(int(r['knots'])+int(r['shorter_rows'])<int(r['direct_rows']) for r in g),'cold_direct':summ(g,'direct_rows'),'cold_certificate':summ(g,'knots')+summ(g,'shorter_rows')};require(rc[mode]=={'warm_wins':26,'cold_wins':0,'cold_direct':143420,'cold_certificate':210354},'R92 costs')
# Two separately reported historical numerical scopes.
r80=rows('R80/raw_ledger/exact_query_ledger.csv');require(len(r80)==202,'R80 frame')
for r in r80:
    z,h=map(int,(r['reference'],r['held']));t=verdict(z,z,h);require(t==r['truth'],'R80 truth')
    for k in ['bare','conditioned']:
        lo,hi=int(r[k+'_lower']),int(r[k+'_upper']);require(lo<=z<=hi and verdict(lo,hi,h)==r[k] and r[k] in ('U',t),'R80 interval')
require(count(r80,'conditioned')=={'P':133,'F':0,'U':69} and count(r80,'truth')=={'P':188,'F':14,'U':0},'R80 counts')
r84=rows('R84/results/contrast_ledger.csv');require(len(r84)==631,'R84 frame')
for r in r84:
    z=int(r['reference']);a0=int(r['A_lower']);a1=int(r['A_upper']);require(a0<=z<=a1 and a0==int(r['B_lower'])==int(r['C_lower']) and a1==int(r['B_upper'])==int(r['C_upper']),'R84 equal bounds');require(signed(a0,a1)==r['A_sign']==r['B_sign']==r['C_sign'],'R84 sign')
require(sum(r['relation']=='overlap' for r in r84)==334,'R84 overlaps')
print(json.dumps({'status':'PASS','selected_member_hashes':len(reg),'primary_queries':len(q),'initial':count(q,'initial'),'final':count(q,'final'),'exact_completions':88,'batches':len(b),'wire_zlib_wins':wins,'wire_request_charged_wins':requestwins,'lifecycle_records':len(c),'lifecycle_wins':life,'multibatch_bytes_direct_certificate':multi,'receiver_queries_matched':nq,'cache_hits':hits,'block_checks':dict(checks),'timing_reaggregation':time,'common_grid_mode_windows':len(d),'common_grid_underlying_windows':len(p),'common_grid_errors':dict(comp),'common_grid_costs':rc,'steel_query_ledger':len(r80),'contrast_pairs':len(r84),'scope':'Saved-ledger arithmetic and member integrity only; not full raw-source replay, timing experiment, physical calibration, or human review.'},sort_keys=True,indent=2))
