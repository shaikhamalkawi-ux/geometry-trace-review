"""Native local determinant capability only; not trajectory/window comparison."""
import sys,json,traceback
from fractions import Fraction as F
from pathlib import Path
import numpy as np
from compression_safeguards import Safeguards
P=Path(sys.argv[1]);x=np.column_stack((np.arange(17)/16,np.array([0,1,3,5,6,4,3,2,1,2,4,5,4,2,1,0,-1])/16)).astype('<f8');a=np.round(x*4)/4
config=[dict(kind='eb',type='abs',eb=1/8),dict(kind='qoi_eb_stencil',qoi='X[0,0]*X[1,1]-X[0,1]*X[1,0]',type='abs',eb=1/128,neighbourhood=[dict(axis=0,before=0,after=1,boundary='valid'),dict(axis=1,before=0,after=1,boundary='valid')])]
(P/'stencil_config.json').write_text(json.dumps(config,indent=2)+'\n');np.save(P/'stencil_source.npy',x,allow_pickle=False);np.save(P/'stencil_base.npy',a,allow_pickle=False)
def ed(v):return [F.from_float(float(i))*F.from_float(float(l))-F.from_float(float(j))*F.from_float(float(k)) for (i,j),(k,l) in zip(v,v[1:])]
try:
 sg=Safeguards(safeguards=config);c=np.asarray(sg.compute_correction(x,a.copy()));y=np.asarray(sg.apply_correction(a.copy(),c));np.save(P/'stencil_correction.npy',c,allow_pickle=False);np.save(P/'stencil_decoded.npy',y,allow_pickle=False);before=[abs(p-q) for p,q in zip(ed(x),ed(a))];after=[abs(p-q) for p,q in zip(ed(x),ed(y))];peak=max(abs(F.from_float(float(i))-F.from_float(float(j))) for i,j in zip(x.ravel(),y.ravel()));r=dict(status='PASS' if max(before)>F(1,128) and max(after)<=F(1,128) and peak<=F(1,8) else 'FAIL',n=len(x),edges=len(after),before=str(max(before)),after=str(max(after)),peak=str(peak),edge_violations=sum(v>F(1,128) for v in after),scope='native adjacent local determinant only; no chord closure, arbitrary overlapping window sum, or compression comparison')
except Exception as e:r=dict(status='HOLD',error=repr(e),traceback=traceback.format_exc())
(P/'stencil_audit.json').write_text(json.dumps(r,indent=2)+'\n');print(r)
