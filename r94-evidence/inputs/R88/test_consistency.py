"""Frozen test plan: five real scopes plus independent exhaustive synthetic vertices."""
from wire_replay import *
from checked_receiver import checked_receive,audit_blocks,EvidenceError
import random,subprocess,tempfile
from pathlib import Path

def synthetic():
    rng=random.Random(560488);ncase=500
    for _ in range(ncase):
        n=rng.randrange(3,8);Y=[(rng.randrange(-4,5),rng.randrange(-4,5)) for _ in range(n)];E=(rng.randrange(1,4),rng.randrange(1,4));known={0:Y[0],n-1:Y[-1]}
        for i in range(1,n-1):
            if rng.randrange(3)==0:known[i]=(Y[i][0]+rng.randrange(-E[0],E[0]+1),Y[i][1]+rng.randrange(-E[1],E[1]+1))
        vertices=[(known[i],) if i in known else tuple((Y[i][0]+a*E[0],Y[i][1]+b*E[1]) for a,b in itertools.product((-1,1),repeat=2)) for i in range(n)]
        vals=[sum(p[0]*q[1]-p[1]*q[0] for p,q in zip(s,s[1:])) for s in itertools.product(*vertices)];lo,hi=min(vals),max(vals)
        assert bounds(Y,E,known,0,n-1)==(lo,hi)
        for t in {lo,hi,(lo+hi)//2}:assert audit_blocks([0,n-1],[t],Y,E,known)==1
        for t in [lo-1,hi+1]:
            try:audit_blocks([0,n-1],[t],Y,E,known)
            except EvidenceError:pass
            else:raise AssertionError('infeasible total accepted')
    # one block with endpoints (0,0),(2,0), and held (1,0), cap (1,1).
    c=dict(scope='SYNTHETIC',trace='illustration',source_sha256='0'*64,n=3,x_scale=0,y_scale=0,time_scale=None,mode='index');X=[(0,0),(1,0),(2,0)];K=[0,2];E=(1,1);P=make_prefix(X,det)
    # Full block request: inherited verifier trusts total without checking it.
    req=qrequest(c,'fixed',[dict(a='0',b='2',held='0')]);ep=response(req,'endpoints',[]);arc=archive(c,X,K,E,None,P)
    bad=unpack(arc);bad['block_totals']=['999'];bad=pack(bad)
    old,_=initial_receiver(req,bad,ep);assert old==[(-999,-999,'F')]
    def reject(r,a,e,ex=None):
        try:checked_receive(r,a,e,ex)
        except (EvidenceError,AssertionError,ValueError):return
        raise AssertionError('expected rejection')
    reject(req,bad,ep)
    # A false but feasible total cannot be authenticated; retain this negative control.
    false=unpack(arc);false['block_totals']=['2'];false=pack(false)
    assert checked_receive(req,false,ep)['queries'][0]['final']=='F'
    # Known row contradicts total that was feasible with knots only.
    req2=qrequest(c,'fixed',[dict(a='0',b='1',held='0')]);ep2=response(req2,'endpoints',encode_runs(X,{1}));reject(req2,false,ep2)
    # Two individually feasible disclosed endpoints are jointly infeasible.
    c4=dict(c,n=4);X4=[(0,0),(1,0),(2,0),(3,0)];K4=[0,3];E4=(1,1);P4=make_prefix(X4,det);arc4=archive(c4,X4,K4,E4,None,P4);Y4=X4;kn4={0:X4[0],3:X4[3]};one={1:(1,1)};two={2:(2,1)}
    assert audit_blocks(K4,[0],Y4,E4,kn4|one)==audit_blocks(K4,[0],Y4,E4,kn4|two)==1
    req4=qrequest(c4,'fixed',[dict(a='0',b='1',held='0'),dict(a='2',b='3',held='0')]);bad4=X4.copy();bad4[1]=(1,1);bad4[2]=(2,1);ep4=response(req4,'endpoints',encode_runs(bad4,{1,2}));initial_receiver(req4,arc4,ep4);reject(req4,arc4,ep4)
    # Synthetic unresolved query with unprovided original rows.
    c5=dict(c,n=5);X5=[(0,0),(1,1),(2,0),(3,0),(4,0)];K5=[0,4];E5=(1,2);P5=make_prefix(X5,det);arc5=archive(c5,X5,K5,E5,None,P5)
    req5=qrequest(c5,'fixed',[dict(a='0',b='2',held='0')]);ep5=response(req5,'endpoints',encode_runs(X5,{2}));out=checked_receive(req5,arc5,ep5);assert out['queries'][0]['initial']=='U' and out['queries'][0]['final']=='U'
    # Genuine completion resolves it; malformed/duplicate completion rejected.
    ex5=response(req5,'completion',encode_runs(X5,{1}));assert checked_receive(req5,arc5,ep5,ex5)['queries'][0]['final']=='F';reject(req5,arc5,ep5,response(req5,'completion',encode_runs(X5,{2})))
    # Complete-row evidence inconsistent with total, even though row within cap.
    Xbad=X5.copy();Xbad[1]=(1,0);Xbad[3]=(3,0);reject(req5,arc5,ep5,response(req5,'completion',encode_runs(Xbad,{1,3})))
    # optimized interpreter is explicitly blocked before packet access
    with tempfile.TemporaryDirectory() as t:
        p=subprocess.run([sys.executable,'-O',str(Path(__file__).with_name('checked_receiver.py')),t],capture_output=True,text=True);assert p.returncode==2 and 'optimized Python' in p.stderr
    return dict(vertex_oracles=ncase,outside_totals_rejected=2*ncase,full_block_false_impossible_legacy_accepted=True,full_block_impossible_new_rejected=True,joint_endpoint_rejected=True,two_individually_feasible_endpoints_jointly_rejected=True,completion_inconsistent_rejected=True,duplicate_completion_rejected=True,missing_completion_abstains=True,valid_completion_resolved=True,feasible_false_total_remains_accepted=True,optimized_python_rejected=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--synthetic-only',action='store_true');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True);syn=synthetic();(a.out/'synthetic_QA.json').write_text(json.dumps(syn,indent=2)+'\n');print('SYNTHETIC PASS',syn,flush=True)
    if a.synthetic_only:return
    results=[];done=set()
    for c,X,T,adm,qs,old in frames(a.data):
        sc=c['scope']
        if sc in done:continue
        done.add(sc);kind=next(iter(groups(qs,['kind'])))[0];qq=[q for q in qs if q['kind']==kind];E,K,Y=compress(X,T if T is not None else range(len(X)));assert len(K)==int(adm['knots']) and E==[int(adm['cap_x']),int(adm['cap_y'])];P=make_prefix(X,det);arc=archive(c,X,K,E,T,P);req=qrequest(c,kind,qq);ep={int(q[k]) for q in qq for k in ('a','b')}-set(K);epmsg=response(req,'endpoints',encode_runs(X,ep));unresolved=[(int(q['a']),int(q['b'])) for q in qq if q['conditioned']=='U'];ex=shorter_plan(K,ep,unresolved);msgs={'archive':arc,'request':req,'endpoints':epmsg};
        if ex:msgs['completion']=response(req,'completion',encode_runs(X,ex))
        outs=[]
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            for k,b in msgs.items():(d/(k+'.json')).write_bytes(b);(d/(k+'.zlib')).write_bytes(zlib.compress(b,6))
            for codec in ['json','zlib']:
                r=subprocess.run([sys.executable,str(Path(__file__).with_name('checked_receiver.py')),str(d),'--codec',codec],check=True,capture_output=True,text=True);v=json.loads(r.stdout);assert len(v['queries'])==len(qq);assert all((z['initial'],z['final'],z['lower'],z['upper'])==(q['conditioned'],q['truth'],q['conditioned_lower'],q['conditioned_upper']) and (q['conditioned']!='U' or z['exact_reference_when_completed']==q['reference']) for z,q in zip(v['queries'],qq));outs.append(r.stdout)
        assert outs[0]==outs[1];res=dict(scope=sc,trace=c['trace'],kind=kind,queries=len(qq),unresolved=len(unresolved),checks=v['block_checks'],codecs=['json','zlib'],result_sha256=sha(outs[0].encode()));results.append(res);print(res,flush=True)
        (a.out/'real_QA.json').write_text(json.dumps(results,indent=2)+'\n')
        if len(done)==5:break
    assert len(done)==5
if __name__=='__main__':main()
