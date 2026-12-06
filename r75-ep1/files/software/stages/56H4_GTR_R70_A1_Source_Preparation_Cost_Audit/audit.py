"""Separate exact arithmetic audit of measured ledgers and serialized-byte identity; no timing parity claim."""
import argparse,csv,io,json,zipfile,math
from collections import defaultdict,Counter
from fractions import Fraction as F
from statistics import median
from pathlib import Path

def read(p):
    with open(p,newline='') as f:return list(csv.DictReader(f))
def pk(r):return tuple(r[x] for x in ('apparatus','record','policy','parent'))
def wk(r):return pk(r)+(r['query_ids'],)
def write(p,rs):
    with open(p,'w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
def main(a):
    ct=Counter()
    def check(b,tag):
        assert b,tag;ct[tag]+=1
    with zipfile.ZipFile(a.a3) as z:old=list(csv.DictReader(io.StringIO(z.read('results/dispatch_ledger.csv').decode())))
    orig={wk(x):x for x in old};pt=read(a.results/'parent_timings.csv');wt=read(a.results/'workload_timings.csv');pw=read(a.results/'paired_workloads.csv');summary=read(a.results/'summary.csv');sources=read(a.results/'source_checks.csv')
    check(len(orig)==len(pw)==5520 and len(pt)==240 and len(wt)==11040,'dimensions');check(len(sources)==7 and sum(int(r['rows']) for r in sources)==237325,'source dimensions')
    pd={};wd={}
    for r in pt:
        k=pk(r)+(r['repeat'],);check(k not in pd,'unique parent repeat');pd[k]=r;v=[int(r[x]) for x in ('parent_build_ns','held_encode_ns','transform_ns','index_ns')];check(all(x>0 for x in v) and sum(v)==int(r['setup_ns']),'parent timing identity')
    for r in wt:
        k=wk(r)+(r['repeat'],);check(k not in wd,'unique workload repeat');wd[k]=r;o=orig[wk(r)];h,s,q=int(o['held_payload_bytes']),int(o['support_payload_bytes']),int(o['coupled_rows']);choose=int(r['coupled_chosen']);check(choose==int(h+(0 if q==0 else 90+24*q)<s),'independent gate');check(choose==int(o['plan_gate']=='COUPLED_PROVEN'),'archived gate');check(int(r['direct_bytes'])==int(o['support_total_bytes']) and int(r['selected_bytes'])==int(o['plan_bytes']),'archive byte parity');check(int(r['saving_bytes'])==int(r['direct_bytes'])-int(r['selected_bytes'])>=0,'saving identity');check(int(r['q_evaluated'])==int(h<s),'lazy planning eligibility');check((r['q_rows']=='' and h>=s) or (h<s and int(r['q_rows'])==q),'planned count');d,p,c=[int(r[x]) for x in ('direct_quote_ns','decision_ns','retrieval_encode_ns')];check(d>0 and p>0 and c>=0 and int(r['increment_ns'])==p+c,'workload time identity');check((c>0)==bool(choose),'selected encoding cost')
    for r in pw:
        k=wk(r);o=orig[k];x=[wd[k+(str(rep),)] for rep in range(2)];y=[pd[k[:4]+(str(rep),)] for rep in range(2)];prep=F(sum(int(v['setup_ns']) for v in y),2);inc=F(sum(int(v['increment_ns']) for v in x),2);dq=F(sum(int(v['direct_quote_ns']) for v in x),2)
        for f,val in [('direct_quote_ns',dq),('prepared_extra_ns',inc),('shared_extra_ns',inc+prep/46),('fresh_extra_ns',inc+prep)]:check(math.isclose(float(r[f]),float(val),rel_tol=1e-14,abs_tol=1e-6),'paired arithmetic')
        check(int(r['saving_bytes'])==int(o['support_total_bytes'])-int(o['plan_bytes']),'paired byte parity')
    gg=defaultdict(list)
    for r in pw:
        gg['all','all'].append(r);gg['apparatus',r['apparatus']].append(r);gg['policy_size','/'.join((r['apparatus'],r['policy'],r['workload_size']))].append(r)
    repeat_out=[]
    for row in summary:
        lev,g=row['level'],row['group'];rs=gg[lev,g];s=sum(int(r['saving_bytes']) for r in rs);d=sum(int(r['direct_bytes']) for r in rs)
        check((int(row['n']),int(row['direct_bytes']),int(row['selected_bytes']),int(row['saving_bytes']))==(len(rs),d,d-s,s),'aggregate bytes');check(math.isclose(float(row['saving_pct']),100*s/d,rel_tol=1e-14,abs_tol=1e-10),'aggregate percentages')
        for scen,mult in [('prepared',F(0)),('shared',F(1,46)),('fresh',F(1))]:
            inc=F(0);ts=[]
            for r in rs:
                k=wk(r);x=[wd[k+(str(j),)] for j in range(2)];y=[pd[k[:4]+(str(j),)] for j in range(2)];v=F(sum(int(v['increment_ns']) for v in x),2)+mult*F(sum(int(v['setup_ns']) for v in y),2);inc+=v;ts.append(v)
            check(math.isclose(float(row[scen+'_extra_s']),float(inc/10**9),rel_tol=1e-13),'aggregate stage seconds');check(math.isclose(float(row[scen+'_break_even_Mbit_s']),float(8000*s/inc),rel_tol=1e-13,abs_tol=1e-12),'break even formula');check(math.isclose(float(row[scen+'_median_extra_ms']),float(median(ts)/10**6),rel_tol=1e-13),'aggregate medians')
            # Repeat-specific observed diagnostic, not a confidence interval.
            for rep in range(2):
                elapsed=sum(F(int(wd[wk(r)+(str(rep),)]['increment_ns']))+mult*int(pd[pk(r)+(str(rep),)]['setup_ns']) for r in rs)
                repeat_out.append(dict(level=lev,group=g,scenario=scen,repeat=rep,n=len(rs),saving_bytes=s,extra_s=float(elapsed/10**9),break_even_Mbit_s=float(8000*s/elapsed)))
    write(a.results/'repeat_sensitivity.csv',repeat_out)
    report=dict(status='PASS',checks=dict(ct),total_checks=sum(ct.values()),scope='exact ledger checks and arithmetic; timing observations are not deterministic',repeat_sensitivity_rows=len(repeat_out));(a.results/'independent_audit.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--a3',type=Path,required=True);p.add_argument('--results',type=Path,required=True);main(p.parse_args())
