"""Conditional workload accounting using measured codec stage timings; no latency claim."""
import argparse,csv,json,statistics
from pathlib import Path
from collections import defaultdict

def read(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))
def write(p,rs):
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
P=('apparatus','record','policy','parent');Q=P+('query_ids',);T=P+('raw_sha256','profile');F=Q+('frame',)
def key(r,ks):return tuple(r[k] for k in ks)
def crossing(saving,delta):return 8000*saving/delta if saving>0 and delta>0 else '' # bytes, ns -> Mbit/s

def main(root,out):
    out.mkdir(parents=True,exist_ok=False)
    fs=read(root/'replay/frame_ledger.csv');wl=read(root/'replay/workload_ledger.csv');ts=read(root/'frame_timings.csv')
    frames={key(r,F):r for r in fs};assert len(frames)==len(fs)==23688
    timings=defaultdict(dict)
    for r in ts:
        k=key(r,T);rep=r['repeat'];assert rep not in timings[k];timings[k][rep]=(int(r['encode_ns']),int(r['decode_ns']),int(r['frame_bytes']),r['codec'])
    assert len(timings)==11118*5 and all(set(v)=={'0','1','2'} for v in timings.values())
    rows=[]
    for r in wl:
        p=r['profile'];parent=key(r,P);query=key(r,Q);q=int(r['q']);choose=int(r['choose']);ff={name:frames[parent+('',name)] for name in ['held']};ff.update({name:frames[query+(name,)] for name in ['common','support']})
        if q:
            for name in ['coupled_request','coupled_response']:ff[name]=frames[query+(name,)]
        sent=['common','held']+(['coupled_request','coupled_response'] if q else []) if choose else ['common','support']
        direct=['common','support'];gate_encode=['common','held','support']+(['coupled_request','coupled_response'] if choose and q else [])
        for name,f in ff.items():
            v=timings[key(f,P+('raw_sha256',))+(p,)];assert all(x[2]==int(f[p+'_size']) and x[3]==f[p+'_selected'] for x in v.values())
        assert sum(int(ff[x][p+'_size']) for x in sent)==int(r['selected_bytes']) and sum(int(ff[x][p+'_size']) for x in direct)==int(r['direct_bytes'])
        for rep in ['median','0','1','2']:
            def time(name,i):
                v=timings[key(ff[name],P+('raw_sha256',))+(p,)];return int(statistics.median(x[i] for x in v.values())) if rep=='median' else v[rep][i]
            de=sum(time(x,0) for x in direct);dd=sum(time(x,1) for x in direct);ge=sum(time(x,0) for x in gate_encode);gd=sum(time(x,1) for x in sent);he=time('held',0)
            rows.append({k:r[k] for k in Q+('workload_size','profile','choose','direct_bytes','selected_bytes')}|dict(repeat=rep,direct_encode_ns=de,direct_decode_ns=dd,gate_encode_ns=ge,gate_decode_ns=gd,held_encode_ns=he,direct_codec_ns=de+dd,gate_cold_codec_ns=ge+gd,gate_preencoded_held_codec_ns=ge+gd-he))
    assert len(rows)==110400;write(out/'workload_codec_accounting.csv',rows)
    groups=defaultdict(list)
    for r in rows:
        for g in [('ALL','ALL'),(r['apparatus'],'ALL'),(r['apparatus'],r['workload_size'])]:groups[(r['profile'],r['repeat'])+g].append(r)
    sums=[]
    for (p,rep,app,w),rs in sorted(groups.items()):
        vals={k:sum(int(x[k]) for x in rs) for k in ('direct_bytes','selected_bytes','choose','direct_encode_ns','direct_decode_ns','gate_encode_ns','gate_decode_ns','held_encode_ns','direct_codec_ns','gate_cold_codec_ns','gate_preencoded_held_codec_ns')}
        D,G=vals['direct_bytes'],vals['selected_bytes'];S=D-G;dc=vals['gate_cold_codec_ns']-vals['direct_codec_ns'];dw=vals['gate_preencoded_held_codec_ns']-vals['direct_codec_ns'];sums.append(dict(profile=p,repeat=rep,apparatus=app,workload_size=w,workloads=len(rs),**vals,saving_bytes=S,saving_pct=100*S/D,cold_delta_ns=dc,preencoded_held_delta_ns=dw,cold_crossing_mbps=crossing(S,dc),preencoded_held_crossing_mbps=crossing(S,dw)))
    write(out/'summary.csv',sums)
    s={key(r,('profile','repeat','apparatus','workload_size')):r for r in sums};diff=[]
    for rep,app,w in sorted({key(r,('repeat','apparatus','workload_size')) for r in sums}):
        z=s['zstd3',rep,app,w];a=s['adaptive',rep,app,w]
        for mode,bfield,tfield in [('direct','direct_bytes','direct_codec_ns'),('gate_cold','selected_bytes','gate_cold_codec_ns'),('gate_preencoded_held','selected_bytes','gate_preencoded_held_codec_ns')]:
            saved=int(z[bfield])-int(a[bfield]);extra=int(a[tfield])-int(z[tfield]);diff.append(dict(repeat=rep,apparatus=app,workload_size=w,mode=mode,zstd3_bytes=z[bfield],adaptive_bytes=a[bfield],adaptive_saving_bytes=saved,adaptive_saving_pct=100*saved/int(z[bfield]),zstd3_ns=z[tfield],adaptive_ns=a[tfield],adaptive_extra_ns=extra,crossing_mbps=crossing(saved,extra)))
    write(out/'adaptive_vs_zstd3.csv',diff)
    print('ACCOUNTING PASS',len(rows),len(sums),len(diff))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);a=p.parse_args();main(a.root,a.out)
