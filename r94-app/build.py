from pathlib import Path
import csv,json,base64,hashlib,sys
p=Path(__file__).resolve().parent
b=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else p/'baseline/r94-evidence'
def read_csv(f):
    with open(f,newline='',encoding='utf-8') as f:return list(csv.DictReader(f))
ledger=read_csv(b/'inputs/R85/results/receiver_queries.csv')
examples=[next(r for r in ledger if r['trace'].endswith('BB/4x4x14-NHT/spec03.csv') and r['a']==str(a) and r['b']==str(z)) for a,z in [(5821,8150),(56,273),(1164,3492)]]
assert [x['initial'] for x in examples]==['P','F','U']
assert len(ledger)==1012
D=dict(ledger=ledger,examples=examples,qa=json.loads((b/'expected/LEDGER_QA.json').read_text()),scope=read_csv(b/'inputs/R85/results/wire_summary.csv'),grid=json.loads((b/'inputs/R92/results/summary.json').read_text()),xlsx=base64.b64encode((p/'R94_Example_Trace.xlsx').read_bytes()).decode())
s=(p/'shell.html').read_text()
for k,v in {'CORE':(p/'core.js').read_text(),'IMPORT':(p/'import.js').read_text(),'DATA':json.dumps(D,ensure_ascii=True,separators=(',',':')).replace('</','<\\/'),'UI':(p/'ui.js').read_text()}.items():
    assert s.count('/*__'+k+'__*/')==1
    s=s.replace('/*__'+k+'__*/',v)
assert not any('\u0600'<=c<='\u06ff' for c in s)
(p/'Integral_Review_Studio_R94.html').write_text(s)
print('Built standalone HTML',len(s.encode()),'bytes')
