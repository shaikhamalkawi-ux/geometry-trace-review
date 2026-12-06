import csv, hashlib, io, json, sys, zipfile
from pathlib import Path
import h5py, numpy as np
ROOT=Path(__file__).resolve().parents[1]
sha=lambda b:hashlib.sha256(b).hexdigest()

def extract(b):
    with h5py.File(io.BytesIO(b),'r') as f:
        roots=[k for k in f if k!='#refs#' and isinstance(f[k],h5py.Group) and 'X' in f[k] and 'Y' in f[k]]
        assert len(roots)==1,roots
        g=f[roots[0]]; X=g['X'];Y=g['Y']
        def read(gr,key,i):return f[gr[key][i,0]][()].ravel()
        def chars(v):return ''.join(chr(int(i)) for i in v if i)
        names=[chars(read(Y,'Name',i)) for i in range(Y['Name'].shape[0])]
        ix=[names.index(s) for s in ['x_meas_motor','x_meas_table']]
        assert all(names.count(s)==1 for s in ['x_meas_motor','x_meas_table'])
        ti=[int(read(Y,'XIndex',i)[0]) for i in ix]
        assert ti[0]==ti[1] and 1<=ti[0]<=X['Data'].shape[0]
        t=read(X,'Data',ti[0]-1);a,b=(read(Y,'Data',i) for i in ix)
        assert all(v.dtype==np.dtype('float64') for v in (t,a,b))
        assert len(t)==len(a)==len(b)>=3 and all(np.isfinite(v).all() for v in (t,a,b)) and np.all(t[1:]>t[:-1])
        x=np.column_stack((a,b));
        return t,x,dict(hdf5_root=roots[0],axis_index=ti[0],axis_ref=f[X['Data'][ti[0]-1,0]].name,channel_indices=ix,channel_refs=[f[Y['Data'][i,0]].name for i in ix],stored_time_unit=chars(read(X,'Unit',ti[0]-1)),stored_position_units=[chars(read(Y,'Unit',i)) for i in ix],raster=chars(read(X,'Raster',ti[0]-1)),rows=len(t),min_dt=float(np.diff(t).min()),max_dt=float(np.diff(t).max()),time_sha256=sha(t.astype('<f8').tobytes()),position_sha256=sha(x.astype('<f8').tobytes()))

def main():
    rawdir=Path(sys.argv[1]) if len(sys.argv)>1 else Path('/mnt/data')
    rows=list(csv.DictReader((ROOT/'results/selection.csv').open()))
    # MD5 verification uses publisher hashes recorded by recovery, not a new publisher download.
    official=list(csv.DictReader((ROOT/'meta/DARUS_OFFICIAL_MD5_CHECK.csv').open(encoding='utf-8-sig')))
    print('publisher table keys',list(official[0]),flush=True)
    # raw selected MAT members are copied, not other project artifacts
    meta=[]
    for i,r in enumerate(rows):
        path=ROOT/'inputs'/Path(r['source']).name
        if not path.exists():
            zpath=rawdir/Path(r['raw_package']).name
            with zipfile.ZipFile(zpath) as z:
                assert z.testzip() is None
                manifest={a['path']:a for a in json.loads(z.read('PACKAGE_MEMBER_MANIFEST.json'))}
                b=z.read(r['source']);assert len(b)==manifest[r['source']]['bytes'] and sha(b)==manifest[r['source']]['sha256']
            path.write_bytes(b)
        b=path.read_bytes();assert sha(b)==r['source_sha256']
        t,x,m=extract(b);assert len(t)==int(r['samples'])
        matches=[a for a in official if any(str(v).replace('\\','/').endswith('/'+path.name) or v==path.name for v in a.values())]
        assert len(matches)==1,(path,matches)
        md5=hashlib.md5(b).hexdigest(); assert md5 in matches[0].values(),(path,matches[0])
        meta.append(dict(record_id=i,source=r['source'],name=path.name,sha256=sha(b),publisher_md5=md5,raw_package=r['raw_package'],raw_package_url=r['raw_package_url'],**m))
        print(i,path.name,len(t),'PASS',flush=True)
    (ROOT/'results/source_admission.json').write_text(json.dumps(meta,indent=2)+'\n')
if __name__=='__main__':main()
