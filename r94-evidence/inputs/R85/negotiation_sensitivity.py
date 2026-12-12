"""Post-primary, explicitly labeled sensitivity: charge an extra request if stage2 rows sent.
Does not alter primary frozen results; actual JSON and zlib message sizes.
"""
from wire_replay import *

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--data',type=Path,required=True);ap.add_argument('--results',type=Path,required=True);a=ap.parse_args();r=list(csv.DictReader((a.results/'wire_batches.csv').open()));ixr={(v['scope'],v['trace'],v['kind']):v for v in r};out=[]
 for c,X,T,adm,qs,old in frames(a.data):
  for (kind,),qq in groups(qs,['kind']).items():
   v=ixr[c['scope'],c['trace'],kind];req=qrequest(c,kind,qq);assert len(req)==int(v['request_plain']) and len(zlib.compress(req,6))==int(v['request_zlib']);
   if v['stage2_present']=='True':
    msg=pack(dict(schema=SCHEMA,stage='completion_request',request_sha256=sha(req),unresolved=[[int(q['a']),int(q['b'])] for q in qq if q['conditioned']=='U']));p,z=sizes(msg)
   else:p=z=0
   d=dict(scope=c['scope'],trace=c['trace'],kind=kind,request2_plain=p,request2_zlib=z)
   for fmt,added in [('plain',p),('zlib',z)]:
    for state in ['cold','warm']:
     cert=int(v[f'certificate_{state}_{fmt}'])+added;direct=int(v[f'direct_{state}_{fmt}']);d[f'cert_{state}_{fmt}']=cert;d[f'direct_{state}_{fmt}']=direct;d[f'win_{state}_{fmt}']=cert<direct
   out.append(d)
 assert len(out)==84
 with (a.results/'negotiation_sensitivity.csv').open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
 for (sc,),rr in groups(out,['scope']).items():
  print(sc, len(rr), {f'{s}_{fmt}': [sum(v[f'win_{s}_{fmt}'] for v in rr),sum(v[f'cert_{s}_{fmt}'] for v in rr),sum(v[f'direct_{s}_{fmt}'] for v in rr)] for fmt in ['plain','zlib'] for s in ['cold','warm']},'request2_zlib',sum(v['request2_zlib'] for v in rr))
if __name__=='__main__':main()
