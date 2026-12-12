"""Offline receiver CLI for GTR-local-1. Reads only message files, never source data.
Not a source authenticator. Run without python -O.
"""
import argparse,json,zlib
from pathlib import Path
from wire_replay import initial_receiver,final_receiver,request

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);p.add_argument('--codec',choices=['json','zlib'],default='json');a=p.parse_args()
 def get(name,optional=False):
  f=a.folder/(name+('.json' if a.codec=='json' else '.zlib'))
  if optional and not f.exists():return None
  b=f.read_bytes();return b if a.codec=='json' else zlib.decompress(b)
 req,arc,ep,ex=get('request'),get('archive'),get('endpoints'),get('completion',True);c,qs=request(req)
 init,state=initial_receiver(req,arc,ep)
 # Without requested completion data, some unresolved queries may already have enough
 # endpoint evidence; otherwise report abstention, not failure or source verification.
 if ex is None:
  try:final=final_receiver(req,state,init,None)
  except (AssertionError,KeyError):final=[(v,None) for l,u,v in init]
 else:final=final_receiver(req,state,init,ex)
 print(json.dumps(dict(scope=c['scope'],trace=c['trace'],mode=c['mode'],contract='conditional on truthful caps, knots, original disclosed rows and block totals; not source authentication',queries=[dict(a=a,b=b,held=str(r),initial=v,lower=str(l),upper=str(u),final=f,exact_reference_when_completed=None if z is None else str(z)) for (a,b,r),(l,u,v),(f,z) in zip(qs,init,final)]),indent=2))
if __name__=='__main__':main()
