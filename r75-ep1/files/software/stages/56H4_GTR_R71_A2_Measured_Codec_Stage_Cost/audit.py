"""Independent ledger arithmetic check, using pandas joins and vectorized identities."""
import argparse,json
from pathlib import Path
import numpy as np,pandas as pd

def main(root,out):
    fr=pd.read_csv(root/'replay/frame_ledger.csv',keep_default_na=False,dtype={'query_ids':str})
    tm=pd.read_csv(root/'frame_timings.csv',dtype={'repeat':str});w=pd.read_csv(root/'replay/workload_ledger.csv',dtype={'query_ids':str});a=pd.read_csv(out/'workload_codec_accounting.csv',dtype={'query_ids':str,'repeat':str});s=pd.read_csv(out/'summary.csv',keep_default_na=False,dtype={'repeat':str,'workload_size':str});d=pd.read_csv(out/'adaptive_vs_zstd3.csv',keep_default_na=False,dtype={'repeat':str,'workload_size':str})
    count=0
    def check(x,msg):
        nonlocal count
        y=np.asarray(x,dtype=bool);assert y.all(),(msg,int((~y).sum()));count+=y.size
    P=['apparatus','record','policy','parent'];Q=P+['query_ids'];H=P+['raw_sha256'];K=Q+['profile'];Z=K+['repeat']
    check(len(tm)==166770,'timings size');check(~tm.duplicated(H+['profile','repeat']),'unique timing observations');check(tm[['encode_ns','decode_ns']].to_numpy()>0,'positive times');check(tm.groupby(H+['profile']).size().to_numpy()==3,'three repetitions')
    # Long-format frame ledger, verify bytes and codec IDs before merging timings.
    long=pd.concat([fr[Q+['frame','raw_sha256',p+'_selected',p+'_size']].rename(columns={p+'_selected':'codec',p+'_size':'frame_bytes'}).assign(profile=p) for p in ['gzip9','zstd3','zstd9','lz4','adaptive']],ignore_index=True)
    u=long.drop_duplicates(H+['profile']);j=tm.merge(u[H+['profile','codec','frame_bytes']],on=H+['profile'],validate='many_to_one',suffixes=('_t','_f'));check(len(j)==len(tm),'join all');check(j.codec_t==j.codec_f,'codec identity');check(j.frame_bytes_t==j.frame_bytes_f,'size identity')
    med=tm.groupby(H+['profile'],as_index=False)[['encode_ns','decode_ns']].median().astype({'encode_ns':'int64','decode_ns':'int64'}).assign(repeat='median');times=pd.concat([tm[H+['profile','repeat','encode_ns','decode_ns']],med],ignore_index=True)
    # Expand held frames by query; select all frames belonging to each workload and repeat.
    cols=Z+['choose','q','direct_bytes','selected_bytes'];q=w[K+['choose','q','direct_bytes','selected_bytes']]
    h=long[long.frame=='held'].drop(columns='query_ids').merge(q[K],on=P+['profile'],validate='one_to_many')
    qframes=long[long.frame.isin(['common','support','coupled_request','coupled_response'])]
    l=pd.concat([qframes,h],ignore_index=True).merge(times,on=H+['profile'],validate='many_to_many').merge(q,on=K,validate='many_to_one')
    enc=l.encode_ns;dec=l.decode_ns;frame=l.frame;direct=frame.isin(['common','support']);sel=(frame=='common')|((l.choose==0)&(frame=='support'))|((l.choose==1)&frame.isin(['held','coupled_request','coupled_response']));ge=frame.isin(['common','held','support'])|((l.choose==1)&frame.isin(['coupled_request','coupled_response']))
    l=l.assign(direct_encode_ns=enc*direct,direct_decode_ns=dec*direct,gate_encode_ns=enc*ge,gate_decode_ns=dec*sel,held_encode_ns=enc*(frame=='held'),direct_bytes_check=l.frame_bytes*direct,selected_bytes_check=l.frame_bytes*sel)
    fields=['direct_encode_ns','direct_decode_ns','gate_encode_ns','gate_decode_ns','held_encode_ns','direct_bytes_check','selected_bytes_check'];b=l.groupby(Z,as_index=False)[fields].sum();v=a.merge(b,on=Z,validate='one_to_one',suffixes=('_a','_b'));check(len(v)==110400,'all workload profiles repeats')
    for f in fields[:5]:check(v[f+'_a']==v[f+'_b'],f)
    check(v.direct_bytes==v.direct_bytes_check,'direct byte sums');check(v.selected_bytes==v.selected_bytes_check,'selected byte sums');check(v.direct_codec_ns==v.direct_encode_ns_b+v.direct_decode_ns_b,'direct ns');check(v.gate_cold_codec_ns==v.gate_encode_ns_b+v.gate_decode_ns_b,'cold ns');check(v.gate_preencoded_held_codec_ns==v.gate_cold_codec_ns-v.held_encode_ns_b,'cached ns');check(v.selected_bytes<=v.direct_bytes,'byte gate')
    # Aggregate using groupby rather than original Python grouping.
    f=['direct_bytes','selected_bytes','choose','direct_encode_ns','direct_decode_ns','gate_encode_ns','gate_decode_ns','held_encode_ns','direct_codec_ns','gate_cold_codec_ns','gate_preencoded_held_codec_ns'];a=a.assign(workload_size=a.workload_size.astype(str));gcols=['profile','repeat','apparatus','workload_size'];parts=[a,a.assign(workload_size='ALL'),a.assign(workload_size='ALL',apparatus='ALL')];agg=pd.concat([p.groupby(gcols,as_index=False)[f].sum() for p in parts],ignore_index=True);c=s.merge(agg,on=gcols,validate='one_to_one',suffixes=('_a','_b'));check(len(c)==len(s)==len(agg),'all summary groups');
    for x in f:check(c[x+'_a']==c[x+'_b'],x+' group')
    check(c.saving_bytes==c.direct_bytes_b-c.selected_bytes_b,'summary saving');check(c.cold_delta_ns==c.gate_cold_codec_ns_b-c.direct_codec_ns_b,'summary cold delta');check(c.preencoded_held_delta_ns==c.gate_preencoded_held_codec_ns_b-c.direct_codec_ns_b,'summary cached delta');
    for delta,rate in [('cold_delta_ns','cold_crossing_mbps'),('preencoded_held_delta_ns','preencoded_held_crossing_mbps')]:
        ok=(c.saving_bytes>0)&(c[delta]>0);check(c.loc[~ok,rate]=='','undefined crossing');check(np.isclose(c.loc[ok,rate].astype(float),8000*c.loc[ok,'saving_bytes']/c.loc[ok,delta],rtol=1e-12,atol=0),'crossing')
    for mode,bf,tf in [('direct','direct_bytes','direct_codec_ns'),('gate_cold','selected_bytes','gate_cold_codec_ns'),('gate_preencoded_held','selected_bytes','gate_preencoded_held_codec_ns')]:
        g=gcols[1:];aa=s[s.profile=='adaptive'][g+[bf,tf]].rename(columns={bf:'aB',tf:'aT'});zz=s[s.profile=='zstd3'][g+[bf,tf]].rename(columns={bf:'zB',tf:'zT'});u=d[d['mode']==mode].merge(aa,on=g,validate='one_to_one').merge(zz,on=g,validate='one_to_one');check(len(u)==len(aa),'comparison group');check(u.adaptive_saving_bytes==u.zB-u.aB,'adaptive bytes');check(u.adaptive_extra_ns==u.aT-u.zT,'adaptive ns');ok=(u.adaptive_saving_bytes>0)&(u.adaptive_extra_ns>0);check(u.loc[~ok,'crossing_mbps']=='','comparison undefined');check(np.isclose(u.loc[ok,'crossing_mbps'].astype(float),8000*u.loc[ok,'adaptive_saving_bytes']/u.loc[ok,'adaptive_extra_ns'],rtol=1e-12,atol=0),'adaptive crossing')
    z=dict(status='PASS',checks=int(count),timing_observations=len(tm),workload_rows=len(a),summary_groups=len(s),adaptive_comparison_groups=len(d),scope='Separate pandas join/groupby arithmetic audit; timings are not deterministic and were not independently remeasured.')
    (out/'independent_audit.json').write_text(json.dumps(z,indent=2)+'\n');print(z)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);a=p.parse_args();main(a.root,a.out)
