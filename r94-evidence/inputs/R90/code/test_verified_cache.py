"""Deterministic synthetic cache invalidation and request isolation checks."""
import json,subprocess,sys,operator
from pathlib import Path
import wire_replay as w
from checked_receiver import checked_receive,EvidenceError
from verified_cache import VerifiedArchiveCache
from test_consistency import synthetic

def main():
    qa={}
    def check(name,condition):
        assert condition,name
        qa[name]=True
    def reject(name,fn):
        try:fn()
        except (AssertionError,ValueError,KeyError,IndexError,TypeError,AttributeError):qa[name]=True
        else:raise AssertionError(name+' accepted')
    def packet(c,X,K,E,T=None):return w.archive(c,X,K,E,T,w.make_prefix(X,w.det))
    def req_ep(c,X,K,pairs,held=None,kind='fixed'):
        qs=[dict(a=str(a),b=str(b),held=str(0 if held is None else held[i])) for i,(a,b) in enumerate(pairs)];r=w.qrequest(c,kind,qs);ep=w.response(r,'endpoints',w.encode_runs(X,{i for a,b in pairs for i in (a,b)}-set(K)));return r,ep
    def compare(cache,r,a,e,x=None,hit=None):
        v=cache.receive(r,a,e,x);o=checked_receive(r,a,e,x)
        assert v['queries']==o['queries'] and v['evidence_status']==o['evidence_status'];assert v['block_checks']['endpoints']==o['block_checks']['endpoints'] and v['block_checks']['completion']==o['block_checks']['completion'];assert v['block_checks']['archive']==(0 if v['cache_hit'] else o['block_checks']['archive']);assert v['archive_sha256']==w.sha(a)
        if hit is not None:assert v['cache_hit']==hit
        return v
    c=dict(scope='SYNTHETIC',trace='cache',source_sha256='0'*64,n=3,x_scale=0,y_scale=0,time_scale=None,mode='index');X=[(0,0),(1,0),(2,0)];K=[0,2];E=(1,1);a=packet(c,X,K,E);r,e=req_ep(c,X,K,[(0,2)]);cache=VerifiedArchiveCache()
    check('cold_admission',compare(cache,r,a,e,hit=False)['queries'][0]['final']=='P');check('exact_bytes_hit',compare(cache,r,bytes(bytearray(a)),e,hit=True)['queries'][0]['final']=='P')
    reject('mutable_bytearray_refused',lambda:cache.receive(r,bytearray(a),e))
    bad=w.unpack(a);bad['block_totals']=['999'];bad=w.pack(bad);reject('changed_impossible_total_rejected_after_hit',lambda:cache.receive(r,bad,e));check('valid_entry_retained_after_failed_admission',compare(cache,r,a,e,hit=True)['cache_hit'])
    false=w.unpack(a);false['block_totals']=['2'];false=w.pack(false);check('feasible_false_total_revalidated_not_authenticated',compare(cache,r,false,e,hit=False)['queries'][0]['final']=='F');check('original_revalidated_after_replacement',not compare(cache,r,a,e,hit=False)['cache_hit'])
    c2=dict(c,trace='other');r2,e2=req_ep(c2,X,K,[(0,2)]);reject('request_context_mismatch_rejected',lambda:cache.receive(r2,a,e2));check('valid_changed_context_miss',not compare(cache,r2,packet(c2,X,K,E),e2,hit=False)['cache_hit'])
    a2=packet(c2,X,K,(2,2));check('caps_change_miss',not compare(cache,r2,a2,e2,hit=False)['cache_hit']);reject('wrong_request_endpoint_digest',lambda:cache.receive(r2,a2,e))
    # Time-grid changes that preserve a valid held full-window value.
    ct=dict(c,mode='recorded_time',time_scale=0);rt,et=req_ep(ct,X,K,[(0,2)]);at=packet(ct,X,K,E,[0,1,2]);at2=packet(ct,X,K,E,[0,2,4]);check('recorded_grid_change_miss',not compare(cache,rt,at,et,hit=False)['cache_hit'] and not compare(cache,rt,at2,et,hit=False)['cache_hit']);bt=w.unpack(at2);bt['timestamp_grid']=['0','0','4'];reject('invalid_recorded_grid_after_valid',lambda:cache.receive(rt,w.pack(bt),et))
    # Show no prior completion evidence is reused for a later query.
    c5=dict(c,n=5);X5=[(0,0),(1,1),(2,0),(3,0),(4,0)];K5=[0,4];a5=packet(c5,X5,K5,(1,2));r5,e5=req_ep(c5,X5,K5,[(0,2)]);ex5=w.response(r5,'completion',w.encode_runs(X5,{1}));check('unresolved_without_completion',compare(cache,r5,a5,e5,hit=False)['queries'][0]['final']=='U');check('valid_completion_resolves',compare(cache,r5,a5,e5,ex5,hit=True)['queries'][0]['final']=='F');check('previous_completion_not_cached',compare(cache,r5,a5,e5,hit=True)['queries'][0]['final']=='U')
    reject('duplicate_completion_rejected',lambda:cache.receive(r5,a5,e5,w.response(r5,'completion',w.encode_runs(X5,{2}))))
    Xbad=X5.copy();Xbad[1]=(1,0);Xbad[3]=(3,0);reject('contradictory_completion_rejected',lambda:cache.receive(r5,a5,e5,w.response(r5,'completion',w.encode_runs(Xbad,{1,3}))))
    reject('completion_from_other_request_rejected',lambda:cache.receive(r5,a5,e5,w.response(r,'completion',w.encode_runs(X5,{1}))))
    check('invalid_query_does_not_contaminate_valid',compare(cache,r5,a5,e5,ex5,hit=True)['queries'][0]['final']=='F')
    # Two individually feasible endpoint disclosures must remain jointly rejected on a hit.
    c4=dict(c,n=4);X4=[(0,0),(1,0),(2,0),(3,0)];K4=[0,3];a4=packet(c4,X4,K4,E);r4,e4=req_ep(c4,X4,K4,[(0,3)]);compare(cache,r4,a4,e4,hit=False);bad4=X4.copy();bad4[1]=(1,1);bad4[2]=(2,1);rb,eb=req_ep(c4,bad4,K4,[(0,1),(2,3)]);reject('joint_endpoint_contradiction_on_hit',lambda:cache.receive(rb,a4,eb));check('valid_archive_survives_failed_endpoint',compare(cache,r4,a4,e4,hit=True)['cache_hit'])
    # Internal data are frozen; this is not a hostile Python-process threat model.
    reject('frozen_mapping',lambda:operator.setitem(cache._snapshot.known,0,(99,99)))
    reject('frozen_snapshot_field',lambda:setattr(cache._snapshot,'tot',(999,)))
    check('immutable_sequences',all(type(getattr(cache._snapshot,k)) is tuple for k in ('K','E','tot','T','Y','H')))
    p=subprocess.run([sys.executable,'-O','-c','from verified_cache import VerifiedArchiveCache; VerifiedArchiveCache().receive(b"",b"",b"")'],cwd=Path(__file__).parent,capture_output=True,text=True);check('optimized_python_refused',p.returncode!=0 and 'optimized Python' in p.stderr)
    qa['inherited_R88_suite']=synthetic()
    print(json.dumps(qa,sort_keys=True,indent=2))
if __name__=='__main__':main()
