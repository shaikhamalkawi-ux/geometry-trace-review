"""Generate one first-in-frozen-order real batch per scope in temporary storage,
exercise the standalone receiver in both JSON and zlib mode; retain only QA counts.
Does not redistribute original data or packet files in the release.
"""
from wire_replay import *
import subprocess

def main():
 p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);p.add_argument('--scratch',type=Path,required=True);p.add_argument('--out',type=Path,required=True);args=p.parse_args();args.scratch.mkdir(parents=True,exist_ok=True);done=set();results=[]
 for c,X,T,adm,qs,old in frames(args.data):
  sc=c['scope']
  if sc in done:continue
  done.add(sc);kind=next(iter(groups(qs,['kind'])))[0];qq=[q for q in qs if q['kind']==kind];E,K,Y=compress(X,T if T is not None else range(len(X)));P=make_prefix(X,det);arc=archive(c,X,K,E,T,P);req=qrequest(c,kind,qq);ep={int(q[k]) for q in qq for k in ('a','b')}-set(K);epmsg=response(req,'endpoints',encode_runs(X,ep));unresolved=[(int(q['a']),int(q['b'])) for q in qq if q['conditioned']=='U'];ex=shorter_plan(K,ep,unresolved);msgs={'archive':arc,'request':req,'endpoints':epmsg};
  if ex:msgs['completion']=response(req,'completion',encode_runs(X,ex))
  d=args.scratch/sc;d.mkdir(exist_ok=True)
  for k,b in msgs.items():(d/(k+'.json')).write_bytes(b);(d/(k+'.zlib')).write_bytes(zlib.compress(b,6))
  outs=[]
  for codec in ['json','zlib']:
   r=subprocess.run([sys.executable,str(Path(__file__).with_name('receiver_cli.py')),str(d),'--codec',codec],check=True,capture_output=True,text=True);v=json.loads(r.stdout);assert len(v['queries'])==len(qq);assert all((z['initial'],z['final'],z['lower'],z['upper'])==(q['conditioned'],q['truth'],q['conditioned_lower'],q['conditioned_upper']) and (q['conditioned']!='U' or z['exact_reference_when_completed']==q['reference']) for z,q in zip(v['queries'],qq));outs.append(r.stdout)
  assert outs[0]==outs[1];results.append(dict(scope=sc,trace=c['trace'],kind=kind,queries=len(qq),codecs=['json','zlib'],status='PASS',receiver_result_sha256=sha(outs[0].encode())))
  for f in d.iterdir():f.unlink()
  d.rmdir()
 assert len(results)==5;args.out.write_text(json.dumps(results,indent=2)+'\n');print(json.dumps(results,indent=2))
if __name__=='__main__':main()
