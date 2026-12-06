"""Frozen Hell Bridge runner. This module does not download or modify the source."""
from pathlib import Path
import hashlib,json,re,traceback
import numpy as np
import h5py
from external_transfer import evaluate_record, max_span, sha, save, js, summarize, synthetic_check, POLICIES
CAL='MVS_P2_UDS_NM_Z_01'
PAIR=('acceleration/AG01/y','acceleration/AG02/y')
N=10001
LIMIT=12

def series(s):
    return s.rsplit('_',1)[0]

def choose(h):
    names=sorted(k for k in h.keys() if isinstance(h[k],h5py.Group))
    assert CAL in names, 'Documented calibration record absent'
    eligible=[k for k in names if re.fullmatch(r'MVS_.+_[0-9]+',k) and series(k)!=series(CAL)]
    first={}
    for k in eligible:first.setdefault(series(k),k)
    chosen=[first[k] for k in sorted(first)[:LIMIT]]
    assert chosen,'No test series found'
    return names,chosen

def read_pair(h,k,n):
    ds=[h[k+'/'+path] for path in PAIR]
    vectors=[];sizes=[];types=[]
    for d in ds:
        assert isinstance(d,h5py.Dataset) and d.dtype.kind=='f' and d.dtype.itemsize<=8, (k,str(d.dtype))
        if d.ndim==1: size=d.shape[0]; v=d[:n]
        elif d.ndim==2 and d.shape[1]==1:size=d.shape[0];v=d[:n,0]
        elif d.ndim==2 and d.shape[0]==1:size=d.shape[1];v=d[0,:n]
        else:raise ValueError(f'Unexpected shape {k}: {d.shape}')
        assert size>=n and v.shape==(n,), (k,size,n)
        assert np.isfinite(v).all(), (k,'nonfinite')
        vectors.append(v.astype('<f8'));sizes.append(size);types.append(str(d.dtype))
    assert sizes[0]==sizes[1], (k,'unaligned lengths',sizes)
    X=np.column_stack(vectors).astype('<f8',copy=False)
    return X,dict(record=k,native_rows=sizes[0],selected_rows=n,channel_pair=';'.join(PAIR),source_dtypes=';'.join(types),pair_sha256=sha(X.tobytes()))

def run(path,out,source_sha,n=N):
    path=Path(path);out=Path(out);out.mkdir(parents=True,exist_ok=True)
    js(out/'synthetic.json',synthetic_check())
    admissions=[];all_d=[];all_r=[];failures=[]
    with h5py.File(path,'r') as h:
        names,chosen=choose(h)
        plan={'all_root_objects':sorted(h.keys()),'root_groups':names,'calibration':CAL,'test_records':chosen,'filename_series_exclusion':series(CAL),'rows_per_record':n,'channels':PAIR,'source_sha256':source_sha,'policies':{p:str(r) for p,r in POLICIES},'selection_rule':'Metadata-only frozen before signal read; first record per distinct noncalibration MVS filename series, first 12 series; no substitutions.'}
        js(out/'selection_plan.json',plan);print('Frozen plan:',plan['calibration'],plan['test_records'],flush=True)
        X,ad=read_pair(h,CAL,n);span=max_span(X);assert span>0
        ad.update(role='calibration',status='PASS_NUMERICAL_SCHEMA',reason='');admissions.append(ad)
        js(out/'calibration.json',{'record':CAL,'span':str(span),'policies':{p:str(span*r) for p,r in POLICIES},'pair_sha256':ad['pair_sha256']})
        seen={ad['pair_sha256']}
        for k in chosen:
            try:
                X,a=read_pair(h,k,n)
                assert a['pair_sha256'] not in seen, (k,'duplicate selected signals')
                seen.add(a['pair_sha256'])
                ref=sha(json.dumps([source_sha,k,list(PAIR),0,n-1,a['pair_sha256']],separators=(',',':')).encode())
                d,r=evaluate_record(X,k,ref,span);assert len(d)==20 and len(r)==720
                all_d.extend(d);all_r.extend(r)
                a.update(role='test',status='PASS_NUMERICAL_SCHEMA_AND_REPLAY',reason='');admissions.append(a)
                print('PASS',k,len(r),flush=True)
            except Exception as e:
                failures.append({'record':k,'error':repr(e),'traceback':traceback.format_exc()})
                admissions.append(dict(record=k,native_rows='',selected_rows='',channel_pair=';'.join(PAIR),source_dtypes='',pair_sha256='',role='test',status='HOLD',reason=repr(e)))
                print('HOLD',k,repr(e),flush=True)
    save(out/'source_admission.csv',admissions)
    if all_d:save(out/'parent_witness.csv',all_d)
    if all_r:save(out/'comparison_ledger.csv',all_r);save(out/'summary.csv',summarize(all_r))
    js(out/'failures.json',failures)
    status={'status':'COMPLETE_NUMERICAL_REPLAY_PENDING_SCIENTIFIC_REVIEW' if not failures and all_r else 'HOLD_PARTIAL_OR_FAILED','selected_test_records':len(chosen),'successful_test_records':len(all_r)//720,'failed_test_records':len(failures),'comparisons':len(all_r),'source_sha256':source_sha,'claims':'Conditional numerical portability only; no damage or safety claim. Dependent constructed queries. Not independent physical trial count.'}
    js(out/'run_status.json',status);return status
