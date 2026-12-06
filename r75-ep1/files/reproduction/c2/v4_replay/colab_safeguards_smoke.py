from pathlib import Path
from fractions import Fraction
import importlib.metadata as md,json,sys
import numpy as np
from compression_safeguards import Safeguards
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
x=np.arange(65,dtype=np.float64)/32-1
approx=np.round(x*4)/4
sg=Safeguards(safeguards=[dict(kind='eb',type='abs',eb=0.03125)])
correction=sg.compute_correction(x,approx.copy())
np.save(out/'correction.npy',correction,allow_pickle=False)
np.save(out/'approximation.npy',approx,allow_pickle=False)
np.save(out/'original.npy',x,allow_pickle=False)
# Replay from persisted correction and approximation, not transient corrected data.
y=np.asarray(sg.apply_correction(np.load(out/'approximation.npy',allow_pickle=False),np.load(out/'correction.npy',allow_pickle=False)))
assert y.shape==x.shape and np.isfinite(y).all()
np.save(out/'corrected.npy',y,allow_pickle=False)
err=lambda a,b:max(abs(Fraction.from_float(float(p))-Fraction.from_float(float(q))) for p,q in zip(a,b))
before=err(x,approx);after=err(x,y)
audit={'scope':'synthetic absolute pointwise correction only; no signed-area comparator or compression benchmark','package_version':md.version('compression-safeguards'),'archive_release':'1.0.0rc1.post1','n':len(x),'pointwise_tolerance':'1/32','before_max_exact':str(before),'after_max_exact':str(after),'before_violation':before>Fraction(1,32),'corrected_values_changed':int(np.count_nonzero(y!=approx)),'correction_nonzero':int(np.count_nonzero(correction)),'pass':before>Fraction(1,32) and after<=Fraction(1,32)}
(out/'audit.json').write_text(json.dumps(audit,indent=2)+'\n')
print(json.dumps(audit,indent=2));assert audit['pass']
