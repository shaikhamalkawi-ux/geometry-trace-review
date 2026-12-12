"""Exact DaRUS transfer; use original MAT files or connector .mat.bin. No raw redistribution."""
import argparse, collections, csv, hashlib, json, sys
from pathlib import Path
from fractions import Fraction
import h5py
import numpy as np
import eth_time_replay as legacy
ROOT=Path(__file__).resolve().parent

def need(ok,msg):
    if not ok: raise ValueError(msg)
def sha(b): return hashlib.sha256(b).hexdigest()
def dyadic(values):
    ratios=[float(v).as_integer_ratio() for v in values]
    scale=max(d for _,d in ratios)
    need(scale>0 and scale & (scale-1)==0,'non-dyadic scale')
    out=[a*(scale//b) for a,b in ratios]
    need(all(Fraction(q,scale)==Fraction(float(v)) for q,v in zip(out,values)), 'exact scaling mismatch')
    return out,scale

def load_record(p,r):
    b=p.read_bytes()
    need(len(b)==int(r['bytes']) and sha(b)==r['sha256'] and hashlib.md5(b).hexdigest()==r['publisher_md5'], 'source identity mismatch: '+p.name)
    with h5py.File(p,'r') as f:
        roots=[k for k in f if k!='#refs#']; need(len(roots)==1,'ambiguous source root')
        g=f[roots[0]]; Y=g['Y']; X=g['X']
        def deref(k,i):return f[Y[k][i,0]][()].ravel()
        names=[''.join(map(chr,deref('Name',i))) for i in range(len(Y['Name']))]
        vals={}
        for k in ['F_nut_sum','x_meas_table','sigEnable']:
            need(names.count(k)==1,'ambiguous/missing channel '+k)
            i=names.index(k);vals[k]=(deref('Data',i),int(deref('XIndex',i).item())-1)
        force,fi=vals['F_nut_sum']; table,xi=vals['x_meas_table']; enable,ei=vals['sigEnable']
        need((fi,xi,ei)==(0,1,0),'unexpected axes')
        tf=f[X['Data'][fi,0]][()].ravel(); tx=f[X['Data'][xi,0]][()].ravel()
        need(all(v.dtype.kind=='f' and v.dtype.itemsize==8 for v in (force,table,tf,tx)), 'unexpected source dtype')
        need(len(force)==len(tf)==len(enable)==int(r['force_samples']) and len(table)==len(tx)==int(r['table_samples']), 'shape mismatch')
        need(len(tf)>=41 and all(np.isfinite(v).all() for v in (force,table,tf,tx)), 'nonfinite or short')
        need(np.all(np.diff(tf)>0) and np.all(np.diff(tx)>0),'nonmonotone grid')
        need(np.array_equal(tf,tx[::4]) and len(tf)==int(r['exact_common_timestamps']),'no exact stride4 match')
        need(np.all(enable==1),'non-enabled pair')
    return table[::4],force,tf,tx

def decision(z,h):
    return 'P' if (z==h==0 or (z*h>0 and 20*abs(z-h)<=abs(z))) else 'F'
def interval_decision(l,u,h):
    need(l<=u,'inverted interval')
    if h==0: return 'P' if l==u==0 else 'F' if (u<0 or l>0) else 'U'
    if h<0:l,u,h=-u,-l,-h
    lo,hi=Fraction(20*h,21),Fraction(20*h,19)
    return 'P' if lo<=l and u<=hi else 'F' if u<lo or l>hi else 'U'
def write_csv(path,rows):
    need(bool(rows),'empty result '+str(path))
    with path.open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def registry():
    need(not sys.flags.optimize,'optimized Python not supported')
    lock=json.loads((ROOT/'SOURCE_LOCK.json').read_text())
    for n in ['steel_pilot.py','eth_time_replay.py','source_grid_lock.csv','FROZEN_DARUS_PROTOCOL.md']:
        need(sha((ROOT/n).read_bytes())==lock[n],'inherited lock mismatch '+n)
    reg=list(csv.DictReader((ROOT/'source_grid_lock.csv').open()));need(len(reg)==26 and len({r['sha256'] for r in reg})==26,'unexpected registry')
    return reg

def run_record(src,rec):
    fn=rec['filename']; p=src/fn
    if not p.is_file():p=src/(fn+'.bin')
    x,f,t,tx=load_record(p,rec)
    xi,sx=dyadic(x);fi,sf=dyadic(f);ti,st=dyadic(t); X=list(zip(xi,fi));n=len(X)
    need(all(legacy.fits(v,128) for v in xi+fi),'128-bit coordinate overflow')
    reference={}
    for j in range(10):
        a,b=(4*j+1)*(n-1)//40,(4*j+3)*(n-1)//40
        z=sum(((Fraction(float(x[k+1]))-Fraction(float(x[k])))*(Fraction(float(f[k+1]))+Fraction(float(f[k])))) for k in range(a,b))
        q=z*sx*sf; need(q.denominator==1,'nonintegral scaled reference'); reference[a,b]=q.numerator
    modes={};knots={};caps={};queries=[];batches=[];traces=[];pairs=[]
    for mode,grid in [('index',None),('recorded_time',ti)]:
        K,E,q,bs,c,pc,ec=legacy.compute(X,[0]*n,grid)
        need(len(q)==10 and set((v['a'],v['b']) for v in q)==set(reference),'workload mismatch')
        for v in q:
            need(v['reference']==reference[v['a'],v['b']], 'Fraction direct reference mismatch')
            need(v['truth']==decision(v['reference'],v['held']), 'independent truth mismatch')
            for k in ('bare','conditioned','shared'):
                l,u=v[k+'_lower'],v[k+'_upper'];need(l<=v['reference']<=u,'independent containment failure')
                need(v[k]==interval_decision(l,u,v['held']), 'independent interval verdict mismatch')
                need(v[k] in (v['truth'],'U'),'wrong determinate decision')
            queries.append(dict(file=fn,mode=mode,**v))
        for b in bs:
            batches.append(dict(file=fn,mode=mode,**{k:v for k,v in b.items() if not k.endswith('_bytes')}))
        modes[mode]=q;knots[mode]=K;caps[mode]=E
        traces.append(dict(file=fn,mode=mode,rows=n,knots=len(K),cap_x_integer=E[0],cap_f_integer=E[1],scale_x=sx,scale_f=sf,scale_t=st,queries=10,dp_matches=c,plan_checks=pc,completion_checks=ec,**{f'{k}_{v}':sum(r[k]==v for r in q) for k in ['truth','bare','conditioned','shared'] for v in ['P','F','U']}))
    need(caps['index']==caps['recorded_time'],'caps changed')
    for a,b in zip(modes['index'],modes['recorded_time']):
        need((a['a'],a['b'],a['reference'])==(b['a'],b['b'],b['reference']),'paired reference mismatch')
        erra=abs(a['reference']-a['held']);errb=abs(b['reference']-b['held']);z=a['reference']
        pairs.append(dict(file=fn,a=a['a'],b=a['b'],reference=z,scale_product=sx*sf,index_held=a['held'],time_held=b['held'],index_truth=a['truth'],time_truth=b['truth'],index_conditioned=a['conditioned'],time_conditioned=b['conditioned'],index_shared=a['shared'],time_shared=b['shared'],held_changed=a['held']!=b['held'],error_comparison='improved' if errb<erra else 'worsened' if errb>erra else 'tie',relative_abs_error_index='' if z==0 else str(Fraction(erra,abs(z))),relative_abs_error_time='' if z==0 else str(Fraction(errb,abs(z)))))
    adm=dict(file=fn,sha256=rec['sha256'],force_rows=n,table_rows=len(tx),exact_pairs=n,enabled_pairs=n,scale_x=sx,scale_f=sf,scale_t=st,coordinate_bit_length=max(abs(v).bit_length() for v in xi+fi),time_bit_length=max(abs(v).bit_length() for v in ti),index_knots=len(knots['index']),time_knots=len(knots['recorded_time']),knots_identical=knots['index']==knots['recorded_time'],status='KEEP_LIMITED_COMMON_RECORDED_GRID')
    print(fn,n,len(knots['recorded_time']),collections.Counter(v['truth'] for v in modes['recorded_time']),flush=True)
    return dict(admission=adm,trace_summary=traces,query_ledger=queries,batch_rows=batches,paired_comparison=pairs)

def finalize(reg,parts,out):
    all_records=[]
    for i,r in enumerate(reg):
        a=json.loads((parts/f'{i:03d}.json').read_text());need(a['admission']['file']==r['filename'] and a['admission']['sha256']==r['sha256'],'checkpoint identity mismatch');all_records.append(a)
    adm=[r['admission'] for r in all_records]; traces=[x for r in all_records for x in r['trace_summary']];queries=[x for r in all_records for x in r['query_ledger']];batches=[x for r in all_records for x in r['batch_rows']];pairs=[x for r in all_records for x in r['paired_comparison']]
    X=[(i,((i%17)-8)**2) for i in range(129)]
    need(legacy.compute(X,[0]*len(X))==legacy.compute(X,[0]*len(X),[5*i+7 for i in range(len(X))]),'uniform-grid control mismatch')
    out.mkdir(exist_ok=True,parents=True)
    for name,rows in [('admission',adm),('trace_summary',traces),('query_ledger',queries),('batch_rows',batches),('paired_comparison',pairs)]:write_csv(out/(name+'.csv'),rows)
    summary={'scope':'26 exported records, paired interpolation modes; common stored grid, not physical work or independent apparatus','source_files':len(adm),'original_bytes':sum(int(r['bytes']) for r in reg),'paired_rows':sum(a['force_rows'] for a in adm),'table_rows':sum(a['table_rows'] for a in adm),'raw_exact_scaling_checked':sum(3*a['force_rows'] for a in adm),'independent_direct_reference_queries':len(pairs),'independent_interval_checks':3*len(queries),'uniform_grid_control':'PASS','modes':{},'paired':{'queries':len(pairs),'held_changed':sum(r['held_changed'] for r in pairs),'error_comparison':dict(collections.Counter(r['error_comparison'] for r in pairs)),'truth_changes':sum(r['index_truth']!=r['time_truth'] for r in pairs),'conditioned_changes':sum(r['index_conditioned']!=r['time_conditioned'] for r in pairs),'shared_changes':sum(r['index_shared']!=r['time_shared'] for r in pairs),'same_knots_files':sum(r['knots_identical'] for r in adm)}}
    for mode in ['index','recorded_time']:
        q=[r for r in queries if r['mode']==mode];tt=[r for r in traces if r['mode']==mode]
        summary['modes'][mode]={'queries':len(q),'knots':sum(r['knots'] for r in tt),**{k:dict(collections.Counter(r[k] for r in q)) for k in ['truth','bare','conditioned','shared']},'wrong_determinate':sum(r[k] not in ('U',r['truth']) for r in q for k in ['bare','conditioned','shared']),'zero_reference':sum(r['reference']==0 for r in q),'sign_change':sum(r['reference']*r['held']<0 for r in q),'dp_matches':sum(r['dp_matches'] for r in tt),'plan_checks':sum(r['plan_checks'] for r in tt),'completion_checks':sum(r['completion_checks'] for r in tt),'row_comparison':{}}
        for obj in ['D','X','D_shared']:
            b=[r for r in batches if r['mode']==mode and r['objective']==obj]
            summary['modes'][mode]['row_comparison'][obj]={**{k:sum(r[k] for r in b) for k in ['required','direct_missing_rows','inside_rows','shorter_rows','row_rows']},'joint_strict_wins':sum(r['row_rows']<r['shorter_rows'] for r in b)}
    (out/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n');print(json.dumps(summary,indent=2),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source-dir',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--parts',type=Path,required=True);p.add_argument('--start',type=int,default=0);p.add_argument('--stop',type=int,default=26);p.add_argument('--finalize',action='store_true');a=p.parse_args();reg=registry();a.parts.mkdir(exist_ok=True,parents=True)
    if a.finalize: finalize(reg,a.parts,a.out)
    else:
        need(0<=a.start<=a.stop<=len(reg),'invalid range')
        for i in range(a.start,a.stop):
            f=a.parts/f'{i:03d}.json'; tmp=f.with_suffix('.tmp');tmp.write_text(json.dumps(run_record(a.source_dir,reg[i]),sort_keys=True,separators=(',',':'))+'\n');tmp.replace(f)
        if a.start==0 and a.stop==len(reg):finalize(reg,a.parts,a.out)
