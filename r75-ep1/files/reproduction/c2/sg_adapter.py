"""Use the actual archived Safeguards core in a separate, isolated Python process."""
import sys,json
from pathlib import Path
import numpy as np
from compression_safeguards import Safeguards
from compression_safeguards.utils.bindings import Bindings
p=Path(sys.argv[2]); mode=sys.argv[1]
sg=Safeguards(safeguards=[dict(kind='eb',type='abs',eb='eb')])
a=np.load(p/'approximation.npy',allow_pickle=False)
if mode=='encode':
 x=np.load(p/'source.npy',allow_pickle=False);d=np.load(p/'caps.npy',allow_pickle=False)
 assert x.dtype==a.dtype==np.dtype('<f8') and x.shape==a.shape and d.shape==(len(x),1)
 c=np.asarray(sg.compute_correction(x,a.copy(),late_bound=Bindings(eb=d)))
 assert c.shape==a.shape and c.dtype.itemsize==8
 np.save(p/'correction.npy',c,allow_pickle=False)
else:c=np.load(p/'correction.npy',allow_pickle=False)
y=np.asarray(sg.apply_correction(a.copy(),c));assert y.shape==a.shape and y.dtype==a.dtype and np.isfinite(y).all()
np.save(p/'decoded.npy',y,allow_pickle=False)
print(json.dumps({'mode':mode,'correction_dtype':c.dtype.str,'n':len(y),'finite':True,'correction_nonzero_bits':int(np.count_nonzero(c.view('<u8'))),'config':sg.get_config()},default=str))
