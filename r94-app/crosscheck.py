"""Synthetic browser-port parity check against the locked, separately preserved R90/R85 Python code."""
import sys,json,random,subprocess,hashlib,os
from pathlib import Path
p=Path(__file__).resolve().parent
b=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else p/'baseline/r94-evidence'
sys.path.insert(0,str(b/'inputs/R90/code'))
import wire_replay as w
from verified_cache import VerifiedArchiveCache
rng=random.Random(20261212);cases=[];expected=[];two_cuts=0
for i in range(160):
 n=260 if i%8==0 else rng.randint(5,45)
 time=i%2==1;T=[0]
 for j in range(1,n):T.append(T[-1]+(rng.randint(1,5) if time else 1))
 # Mix linear, perturbed and reversing signed-coordinate paths; a subset has two partial blocks.
 a0,b0=rng.randint(-9,9),rng.randint(-9,9)
 X=[(a0+(j if i%3 else -j)*2+rng.randint(-1,1),b0+(j if i%5 else -j)*(i%3)+rng.randint(-1,1)) for j in range(n)]
 if i%8==0:X=[(j*100,j*20+rng.randint(-2,2)) for j in range(n)]
 if i%8==0:a,z=2,200
 else:a=rng.randrange(n-1);z=rng.randrange(a+1,n)
 E,K,Y=w.compress(X,T);P=w.make_prefix(X,w.det)
 c=dict(trace='synthetic-'+str(i),scope='synthetic',source_sha256='0'*64,n=n,x_scale=0,y_scale=0,time_scale=0 if time else None,mode='recorded_time' if time else 'index')
 held=w.integral(Y[a:z+1]);req=w.qrequest(c,'test',[dict(a=a,b=z,held=str(held))]);arc=w.archive(c,X,K,E,T,P);eps={a,z}-set(K);ep=w.response(req,'endpoints',w.encode_runs(X,eps));cache=VerifiedArchiveCache();out=cache.receive(req,arc,ep);q0=out['queries'][0];plan=w.shorter_plan(K,eps,[(a,z)]);completion=w.response(req,'completion',w.encode_runs(X,plan));out2=cache.receive(req,arc,ep,completion);q1=out2['queries'][0]
 truth=w.integral(X[a:z+1]);assert int(q0['lower'])<=truth<=int(q0['upper']);assert q1['final']==w.judge(truth,truth,held)
 if q0['initial']=='U':assert int(q1['exact_reference_when_completed'])==truth
 # The area query is an affine transform of the same determinant-sum interval.
 end=X[z][0]*X[z][1]-X[a][0]*X[a][1];chord=w.det(X[a],X[z]);area_lo=end-int(q0['upper'])-chord;area_hi=end-int(q0['lower'])-chord;area_held=sum(w.det(Y[j],Y[j+1]) for j in range(a,z))-w.det(Y[a],Y[z]);area_truth=sum(w.det(X[j],X[j+1]) for j in range(a,z))-chord
 ccount=sum(l<z and a<h and not(a<=l and h<=z) for l,h in zip(K,K[1:]));two_cuts+=ccount==2
 cases.append(dict(rows=[dict(p=str(x),q=str(y),timestamp=str(t)) for (x,y),t in zip(X,T)],mode=c['mode'],a=a,b=z))
 expected.append(dict(K=K,E=list(map(str,E)),Y=[list(map(str,x)) for x in Y],integral=dict(L=q0['lower'],U=q0['upper'],r=str(held),initial=q0['initial'],final=q1['final'],truth=str(truth)),area=dict(L=str(area_lo),U=str(area_hi),r=str(area_held),initial=w.judge(area_lo,area_hi,area_held),final=w.judge(area_truth,area_truth,area_held),truth=str(area_truth)),plan=sorted(plan)))
js="""const fs=require('fs'),C=require('./core.js'),A=JSON.parse(fs.readFileSync(0,'utf8'));(async()=>{let out=[];for(let c of A){let r=C.fromRows(c.rows,c.mode),v={K:r.K,E:r.E,Y:r.Y};for(let q of ['integral','area']){let z=C.bundleFor(r,c.a,c.b,q,'both',false),rc=new C.Receiver(),u=await rc.receive(z.bundle),z2=C.bundleFor(r,c.a,c.b,q,'both',true),f=await rc.receive(z2.bundle);if(!f.hit||f.checks!==0||f.exact!==C.truth(r.X,c.a,c.b,q))throw Error('completion/cache');v[q]={L:u.initial.L,U:u.initial.U,r:u.initial.r,initial:u.initial.verdict,final:f.final,truth:f.exact};v.plan=z.p.ids;}out.push(v)}console.log(C.serial(out))})().catch(e=>{console.error(e);process.exit(1)});"""
r=subprocess.run(['node','-e',js],cwd=p,input=json.dumps(cases),text=True,capture_output=True,check=True);got=json.loads(r.stdout);assert len(got)==len(expected)
for i,(a,z) in enumerate(zip(got,expected)):assert a==z,(i,a,z)
print(json.dumps({'status':'PASS','synthetic_records':len(cases),'query_checks':len(cases)*2,'two_partial_block_cases':two_cuts,'scope':'Browser port versus pinned R85/R90 exact arithmetic on synthetic records; includes signed area affine conversion, caps, knots, held reconstruction, bounds, shorter-side plans, exact completion and cache checks. Not a new raw-data experiment.','reference_code_sha256':{x:hashlib.sha256((b/'inputs/R90/code'/x).read_bytes()).hexdigest() for x in ['wire_replay.py','verified_cache.py']},'core_sha256':hashlib.sha256((p/'core.js').read_bytes()).hexdigest()},indent=2))
