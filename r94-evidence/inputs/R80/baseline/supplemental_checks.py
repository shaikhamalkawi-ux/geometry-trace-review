"""Additional controls: standalone per-query costs, and synthetic raw-path execution."""
import batch_audit as b
import itertools,json,csv
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parent

def main():
    K=b.read_knots();q=b.readcsv(ROOT/'exact_query_ledger.csv');out=[]
    for obj in ('D','X'):
        for r in q:
            c,s,_=b.batch(K[r['name']],[r],obj)
            out.append(dict(name=r['name'],kind=r['kind'],a=r['a'],b=r['b'],objective=obj,inside_rows=s[4],shorter_rows=s[5],joint_rows=s[6],inside_cold_bytes=s[7],shorter_cold_bytes=s[8],joint_cold_bytes=s[9],inside_warm_bytes=s[10],shorter_warm_bytes=s[11],joint_warm_bytes=s[12],joint_strict_win=s[13],joint_byte_regression=s[14]))
    assert len(out)==404
    b.writecsv(ROOT/'results/single_query_diagnostic.csv',out)
    # Exhaustively find first strict improvement with neither side choice tied.
    witness=None
    for n in range(1,9):
        U=set(range(n));I=[set(range(a,c+1)) for a in range(n) for c in range(a,n) if 2*(c-a+1)!=n]
        for A in itertools.combinations(I,2):
            inside,local,joint,classes,keep=b.select(U,A)
            if len(joint)<len(local):
                witness=dict(U=sorted(U),inside=[sorted(s) for s in A],inside_union=sorted(inside),shorter_union=sorted(local),joint_union=sorted(joint),classes={''.join(str(int(x)) for x in k):sorted(v) for k,v in classes.items()});break
        if witness:break
    assert witness and len(witness['joint_union'])==3 and len(witness['shorter_union'])==4
    # Use an actual small, synthetic coordinate sequence to exercise optional raw-support branch.
    X=[(i*17,(i*i)%117) for i in range(256)];k=b.derive_knots(X);ss,dd=b.sp.compute('T1',X)
    for obj in ('D','X'):b.batch(k,dd,obj,source=X)
    (ROOT/'results/no_tie_witness.json').write_text(json.dumps(witness,indent=2)+'\n')
    status=dict(single_query_checks=404,raw_synthetic_objectives_pass=2,no_tie_counterexample=True,single_query_joint_row_wins=sum(x['joint_strict_win'] for x in out),single_query_joint_byte_regressions=sum(x['joint_byte_regression'] for x in out))
    (ROOT/'results/supplemental_status.json').write_text(json.dumps(status,indent=2)+'\n');print(json.dumps(status,indent=2))
if __name__=='__main__':main()
