"""R90 one-entry, immutable, process-local archive cache. NOT authentication.
Preserves R88 independent continuous-rectangle consistency and request-local checks.
"""
from dataclasses import dataclass
from types import MappingProxyType
import itertools
from wire_replay import request,decode_archive,read_response,bounds,judge,det,sha,canonical
from checked_receiver import require,audit_blocks,audit_update

@dataclass(frozen=True, slots=True)
class _Snapshot:
    packet: bytes
    digest: str
    context: bytes
    K: tuple
    known: MappingProxyType
    E: tuple
    tot: tuple
    T: tuple
    Y: tuple
    H: tuple

class VerifiedArchiveCache:
    """Single-entry, in-process, serial use. Reuse is exact-byte and context bound."""
    __slots__=('_snapshot',)
    def __init__(self): self._snapshot=None
    def _admit(self, arc, c):
        require(type(arc) is bytes,'archive must be immutable bytes')
        digest=sha(arc); context=canonical(c); old=self._snapshot
        if old is not None and old.digest==digest and old.packet==arc and old.context==context:
            return old,True,0
        K,known,E,tot,T,Y,H=decode_archive(arc,c)
        n=audit_blocks(K,tot,Y,E,known)
        # All nested leaves are immutable tuples/integers; the mapping has no exposed mutable alias.
        snap=_Snapshot(arc,digest,context,tuple(K),MappingProxyType(dict(known)),tuple(E),tuple(tot),tuple(T),tuple(Y),tuple(H))
        self._snapshot=snap
        return snap,False,n
    def receive(self,req,arc,ep,completion=None):
        require(__debug__,'optimized Python is not supported; assertions must be enabled')
        c,qs=request(req)
        s,hit,n0=self._admit(arc,c)
        K,known,E,tot,Y,H=s.K,s.known,s.E,s.tot,s.Y,s.H
        rows,_=read_response(req,ep,'endpoints')
        require(set(rows)==({i for a,b,r in qs for i in (a,b)}-known.keys()),'endpoint coverage mismatch')
        have,n1=audit_update(K,tot,Y,E,known,rows)
        # Exact R85 initial interval logic, without a redundant second archive decode.
        init=[];blocks=list(zip(K,K[1:],tot))
        for a,b,r in qs:
            require(H[b]-H[a]==r,'held integral mismatch')
            local=known|{i:rows[i] for i in (a,b) if i in rows};lo=hi=0
            for l,h,t in blocks:
                u,v=max(l,a),min(h,b)
                if u>=v:continue
                if (u,v)==(l,h):lo+=t;hi+=t;continue
                il,iu=bounds(Y,E,local,u,v);ol,ou=bounds(Y,E,local,l,u);pl,pu=bounds(Y,E,local,v,h)
                cl,cu=max(il,t-ou-pu),min(iu,t-ol-pl);require(cl<=cu,'infeasible conditional bounds');lo+=cl;hi+=cu
            p,q=local[a],local[b];end=q[0]*q[1]-p[0]*p[1];L,U=end-hi,end-lo;init.append((L,U,judge(L,U,r)))
        ex=read_response(req,completion,'completion')[0] if completion is not None else {}
        have,n2=audit_update(K,tot,Y,E,have,ex)
        out=[]
        # Original R88 completion, including abstention on insufficient evidence.
        for (a,b,r),(L,U,v) in zip(qs,init):
            if v!='U':out.append((v,None));continue
            acc=0; enough=True
            for l,h,t in blocks:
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
        return dict(scope=c['scope'],trace=c['trace'],mode=c['mode'],evidence_status='CONTINUOUS_CONSISTENCY_ONLY',block_checks=dict(archive=n0,endpoints=n1,completion=n2),archive_sha256=s.digest,cache_hit=hit,queries=[dict(a=a,b=b,held=str(r),initial=v,lower=str(L),upper=str(U),final=f,exact_reference_when_completed=None if z is None else str(z)) for (a,b,r),(L,U,v),(f,z) in zip(qs,init,out)])
