"""Consistency-gated receiver; conditional on truthful evidence, not authentication."""
import argparse,sys,json,zlib,itertools,bisect
from pathlib import Path
from wire_replay import request,decode_archive,read_response,bounds,check_row,initial_receiver,judge,det

class EvidenceError(ValueError): pass

def require(cond,msg):
    if not cond: raise EvidenceError(msg)

def audit_blocks(K,tot,Y,E,known,indices=None):
    indices=range(len(tot)) if indices is None else sorted(indices)
    count=0
    for j in indices:
        a,b=K[j:j+2]
        L,U=bounds(Y,E,known,a,b)
        require(L<=tot[j]<=U,f'claimed total infeasible in block {j} [{a},{b}]')
        count+=1
    return count

def audit_update(K,tot,Y,E,known,new):
    require(not (known.keys() & new.keys()),'duplicate disclosed rows')
    for i,p in new.items(): check_row(i,p,Y,E)
    updated=known|new
    touched={bisect.bisect_right(K,i)-1 for i in new}
    require(all(0<=j<len(tot) for j in touched),'row outside block interiors')
    return updated,audit_blocks(K,tot,Y,E,updated,touched)

def checked_receive(req,arc,ep,completion=None):
    require(__debug__,'optimized Python is not supported; assertions must be enabled')
    c,qs=request(req)
    K,known,E,tot,T,Y,H=decode_archive(arc,c)
    n0=audit_blocks(K,tot,Y,E,known)
    rows,_=read_response(req,ep,'endpoints')
    require(set(rows)==({i for a,b,r in qs for i in (a,b)}-known.keys()),'endpoint coverage mismatch')
    have,n1=audit_update(K,tot,Y,E,known,rows)
    init,state=initial_receiver(req,arc,ep)
    ex=read_response(req,completion,'completion')[0] if completion is not None else {}
    have,n2=audit_update(K,tot,Y,E,have,ex)
    out=[]
    # Explicitly distinguish absent/incomplete data from rejected inconsistent evidence.
    for (a,b,r),(L,U,v) in zip(qs,init):
        if v!='U':out.append((v,None));continue
        acc=0; enough=True
        for l,h,t in zip(K,K[1:],tot):
            u,w=max(l,a),min(h,b)
            if u>=w:continue
            def edge(i,j):return sum(det(have[k],have[k+1]) for k in range(i,j))
            if (u,w)==(l,h):acc+=t
            elif all(i in have for i in range(u,w+1)):acc+=edge(u,w)
            elif all(i in have for i in itertools.chain(range(l,u+1),range(w,h+1))):acc+=t-edge(l,u)-edge(w,h)
            else:enough=False;break
        if not enough:out.append(('U',None));continue
        p,q=have[a],have[b];z=q[0]*q[1]-p[0]*p[1]-acc
        require(L<=z<=U,'completion incompatible with prior conditional interval')
        out.append((judge(z,z,r),z))
    return dict(scope=c['scope'],trace=c['trace'],mode=c['mode'],evidence_status='CONTINUOUS_CONSISTENCY_ONLY',block_checks=dict(archive=n0,endpoints=n1,completion=n2),queries=[dict(a=a,b=b,held=str(r),initial=v,lower=str(L),upper=str(U),final=f,exact_reference_when_completed=None if z is None else str(z)) for (a,b,r),(L,U,v),(f,z) in zip(qs,init,out)])

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);p.add_argument('--codec',choices=['json','zlib'],default='json');a=p.parse_args()
    def read(name,optional=False):
        f=a.folder/(name+('.json' if a.codec=='json' else '.zlib'))
        if optional and not f.exists():return None
        b=f.read_bytes();return b if a.codec=='json' else zlib.decompress(b)
    try:
        require(__debug__,'optimized Python is not supported; assertions must be enabled')
        result=checked_receive(read('request'),read('archive'),read('endpoints'),read('completion',True))
    except (EvidenceError,AssertionError,ValueError,KeyError,TypeError,IndexError,OSError,zlib.error) as e:
        print(json.dumps(dict(evidence_status='REJECTED',reason=str(e) or type(e).__name__)),file=sys.stderr);return 2
    print(json.dumps(result,indent=2));return 0
if __name__=='__main__':sys.exit(main())
