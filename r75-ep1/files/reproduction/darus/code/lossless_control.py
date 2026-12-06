"""Post-analysis stricter storage comparator: exact full pair, implicit indices,
no geometry certificate. Kept separate from prospectively specified matched full.
"""
import csv,json,gzip,struct,hashlib,lzma,bz2
from pathlib import Path
import numpy as np
from extract import extract
ROOT=Path(__file__).resolve().parents[1]
SHA=lambda b:hashlib.sha256(b).hexdigest()

def plane(a):
    q=np.ascontiguousarray(a,dtype='<f8').view('<u8').copy();q[1:]^=q[:-1].copy();return q.view('u1').reshape(-1,8).T.copy().tobytes()

def main():
    result=[]; source=json.loads((ROOT/'results/source_admission.json').read_text())
    for m in source:
        b=(ROOT/'inputs'/m['name']).read_bytes();assert SHA(b)==m['sha256'];t,x,_=extract(b);n=len(t)
        sizes={}
        for layout in ('raw','xorplane'):
            payload=t.astype('<f8').tobytes()+x.astype('<f8').tobytes() if layout=='raw' else plane(t)+plane(x[:,0])+plane(x[:,1]);h=json.dumps(dict(format='GTR-R39-full-pair-control',source={k:m[k] for k in ('source','sha256','publisher_md5','axis_index','position_sha256','time_sha256')},scope=['x_meas_motor','x_meas_table'],units=['m','m'],n=n,layout=layout),sort_keys=True,separators=(',',':')).encode();v=struct.pack('<I',len(h))+h+payload
            for codec,pack,unpack in [('gzip',lambda b:gzip.compress(b,compresslevel=9,mtime=0),gzip.decompress),('xz',lambda b:lzma.compress(b,preset=6),lzma.decompress),('bz2',lambda b:bz2.compress(b,compresslevel=9),bz2.decompress)]:
                a=pack(v);recovered=unpack(a);assert recovered==v
                data=recovered[4+len(h):];assert len(data)==24*n
                if layout=='raw':tt=np.frombuffer(data[:8*n],'<f8');xx=np.frombuffer(data[8*n:],'<f8').reshape(n,2)
                else:
                    def inv(bb):return np.bitwise_xor.accumulate(np.frombuffer(bb,'u1').reshape(8,n).T.copy().view('<u8').ravel()).view('<f8')
                    tt=inv(data[:8*n]);xx=np.column_stack((inv(data[8*n:16*n]),inv(data[16*n:])))
                assert np.array_equal(tt.view('u8'),t.view('u8')) and np.array_equal(xx.view('u8'),x.view('u8'))
                sizes[f'{layout}_{codec}']=len(a)
        result.append(dict(record_id=m['record_id'],name=m['name'],rows=n,**sizes,best_gzip=min(sizes[k] for k in sizes if k.endswith('_gzip')),best_tested=min(sizes.values()),winner=min(sizes,key=sizes.get)))
    with (ROOT/'results/lossless_control.csv').open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(result[0]));w.writeheader();w.writerows(result)
    print('66 lossless independent round trips; sum best GZIP',sum(v['best_gzip'] for v in result),'sum best tested',sum(v['best_tested'] for v in result),flush=True)
if __name__=='__main__':main()
