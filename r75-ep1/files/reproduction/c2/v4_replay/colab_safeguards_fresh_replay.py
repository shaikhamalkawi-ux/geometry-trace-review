from pathlib import Path
from fractions import Fraction
import sys,json
import numpy as np
from compression_safeguards import Safeguards
p=Path(sys.argv[1]);x=np.load(p/'original.npy',allow_pickle=False);a=np.load(p/'approximation.npy',allow_pickle=False);c=np.load(p/'correction.npy',allow_pickle=False);expected=np.load(p/'corrected.npy',allow_pickle=False)
sg=Safeguards(safeguards=[dict(kind='eb',type='abs',eb=0.03125)])
y=np.asarray(sg.apply_correction(a,c))
assert y.dtype==expected.dtype and y.shape==expected.shape==x.shape and np.isfinite(y).all()
errs=[abs(Fraction.from_float(float(v))-Fraction.from_float(float(w))) for v,w in zip(x,y)]
result={'fresh_process':True,'n':len(x),'after_max_exact':str(max(errs)),'violations':sum(e>Fraction(1,32) for e in errs),'bitwise_equal_to_previous_decode':y.tobytes()==expected.tobytes(),'scope':'same synthetic pointwise fixture; no geometric comparison'}
result['pass']=result['violations']==0 and result['bitwise_equal_to_previous_decode']
(p/'fresh_replay_audit.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2));assert result['pass']
