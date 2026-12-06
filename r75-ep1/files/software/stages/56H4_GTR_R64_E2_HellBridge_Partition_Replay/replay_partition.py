"""R64-E2: replay frozen bridge_runner on source-linked, hash-verified HDF5 array tiles.
Only a temporary sparse HDF5 view is built, not a reconstruction of the original HDF5 bytes.
Selection and numerical code are unchanged. Original source hash is inherited from partition audit.
"""
import argparse, csv, json, re, hashlib, io, tempfile, zipfile, sys
from pathlib import Path
import numpy as np
import h5py
import bridge_runner as br
from external_transfer import js,save
MANIFEST_SHA='fdc02ec3394d58b6aa907e7c06d3c54a3697367d24c0fc3fb962f94a6e8bb585'
LOCK=json.loads(Path(__file__).with_name('bridge_source_lock.json').read_text())
def filehash(p,alg='sha256'):
    with p.open('rb') as f:return hashlib.file_digest(f,alg).hexdigest()
def run(manifest,batches,out):
    assert not out.exists(), "use a new output directory"
    out.mkdir(parents=True)
    assert filehash(manifest)==MANIFEST_SHA
    m=json.loads(manifest.read_text())
    assert (m['source_drive_id'],m['source_sha256'],m['source_bytes'],m['source_drive_md5'])==(LOCK['source_file_id'],LOCK['sha256'],LOCK['bytes'],LOCK['md5'])
    assert m['detail']['mode']=='HDF5_ARRAY_TILES'
    obj={o['path']:o for o in m['detail']['objects']}
    names=sorted(k[1:] for k,o in obj.items() if k.count('/')==1 and k!='/' and o['type']=='group')
    assert br.CAL in names
    first={}
    for k in names:
        if re.fullmatch(r'MVS_.+_[0-9]+',k) and br.series(k)!=br.series(br.CAL):first.setdefault(br.series(k),k)
    chosen=[first[k] for k in sorted(first)[:br.LIMIT]]
    assert len(chosen)==12
    selected=[br.CAL]+chosen
    # Metadata selection frozen before reading signal tiles.
    js(out/'partition_selection_plan.json',{'root_groups':names,'calibration':br.CAL,'test_records':chosen,'manifest_sha256':MANIFEST_SHA,'source_sha256_from_partition_audit':LOCK['sha256'],'full_original_bytes_rehashed_here':False,'rows_per_record':br.N,'channels':br.PAIR,'selection_rule':'R64-E2 unchanged; selected from manifest root-group metadata before signal loading'})
    paths=['/'+r+'/'+c for r in selected for c in br.PAIR]
    tiles=[v for v in m['payload_index'] if v['original_path'] in paths]
    assert len(tiles)==len(paths)==26 and len(set(v['original_path'] for v in tiles))==26
    part={q['name']:q for q in m['parts']}
    selected_parts=sorted(set(v['batch'] for v in tiles))
    assert len(selected_parts)==12
    batch_log=[];payload_log=[];record_meta=[]
    for k in selected:
        a=obj['/'+k]['attributes']
        assert a['name']==k and a['sample_rate']==100
        record_meta.append(dict(record=k,role='calibration' if k==br.CAL else 'test',damage_state=a.get('damage_state'),date=a.get('date'),sample_rate=a['sample_rate'],mvs_direction=a.get('mvs_direction'),mvs_mode=a.get('mvs_mode'),mvs_position=a.get('mvs_position'),duration=a.get('duration'),temperature=a.get('temperature'),train_passing=a.get('train_passing'),wind_range=a.get('wind_range')))
    save(out/'record_metadata.csv',record_meta)
    with tempfile.TemporaryDirectory(prefix='bridge_selected_') as td:
        hp=Path(td)/'selected_arrays_only.h5'
        with h5py.File(hp,'w') as h:
            for k in names:h.require_group(k)
            for bn in selected_parts:
                q=part[bn];bp=batches/bn
                assert bp.stat().st_size==q['bytes']
                assert filehash(bp)==q['sha256'] and filehash(bp,'md5')==q['md5']
                batch_log.append(dict(batch=bn,drive_id=q['id'],bytes=q['bytes'],sha256=q['sha256'],md5=q['md5'],status='PASS_FULL_BATCH_HASH'))
                with zipfile.ZipFile(bp) as z:
                    for t in [v for v in tiles if v['batch']==bn]:
                        path=t['original_path'];o=obj[path];assert t['batch_drive_id']==q['id'] and t['batch_sha256']==q['sha256']
                        b=z.read(t['member']);assert len(b)==t['payload_bytes'] and hashlib.sha256(b).hexdigest()==t['payload_sha256']
                        a=np.load(io.BytesIO(b),allow_pickle=False)
                        assert o['type']=='dataset' and a.dtype.str==t['dtype']==o['dtype_descr'] and list(a.shape)==t['shape']==o['shape']
                        assert a.ndim==1 and a.dtype.kind=='f' and a.dtype.itemsize<=8 and t['slice']==[[0,len(a)]] and len(a)>=br.N
                        # Preserve complete source-channel shape; only first N rows are evaluated.
                        h.create_dataset(path,data=a)
                        payload_log.append(dict(record=path.split('/')[1],original_path=path,member=t['member'],batch=bn,batch_drive_id=q['id'],shape=str(a.shape),dtype=a.dtype.str,bytes=len(b),payload_sha256=t['payload_sha256'],selected_native_prefix_sha256=hashlib.sha256(a[:br.N].astype('<f8').tobytes()).hexdigest(),status='PASS'))
                print('Verified batch',bn,flush=True)
            assert br.choose(h)==(names,chosen)
        save(out/'batch_verification.csv',batch_log);save(out/'payload_verification.csv',payload_log)
        status=br.run(hp,out,LOCK['sha256'])
    status.update(source_route='manifest-pinned selected array tiles, sparse temporary HDF5 view; original full HDF5 not rehashed in this run',batch_hashes_verified=len(batch_log),payload_hashes_verified=len(payload_log),source_manifest_sha256=MANIFEST_SHA,selected_batch_bytes=sum(q['bytes'] for q in batch_log),unique_test_native_prefix_rows=br.N*status['successful_test_records'],full_original_hash_verified_in_prior_partition_audit=True,full_original_rehashed_here=False)
    js(out/'run_status.json',status)
    print(json.dumps(status),flush=True)
    return status
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--manifest',type=Path,required=True);ap.add_argument('--batches',type=Path,required=True);ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args();run(a.manifest,a.batches,a.output)
