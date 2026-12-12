#!/usr/bin/env python3
"""Verify the published extract without original measurements or network access."""
import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
P=Path(__file__).resolve().parent
if not __debug__: raise RuntimeError("Run ordinary Python, not -O")
def need(c,m):
    if not c: raise RuntimeError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
listed=set()
for line in (P/'SHA256SUMS.txt').read_text().splitlines():
    h,n=line.split('  ',1);need(n not in listed,'duplicate path '+n);listed.add(n)
    need(sha((P/n).read_bytes())==h,'hash mismatch '+n)
checks=[('verify_capsule.py','expected/LEDGER_QA.json'),('inputs/R90/code/test_verified_cache.py','expected/CACHE_QA.json'),('tests/independent_proof_logic_checks.py','expected/PROOF_LOGIC_QA.json')]
for cmd,expected in checks:
    p=subprocess.run([sys.executable,str(P/cmd)],cwd=P,check=True,capture_output=True)
    need(json.loads(p.stdout)==json.loads((P/expected).read_bytes()),'result mismatch '+cmd)
    print('PASS',cmd)
with tempfile.TemporaryDirectory() as d:
    out=Path(d)/'figure_data.json'
    subprocess.run([sys.executable,str(P/'figures/prepare_visual_data.py'),str(P),str(out)],cwd=P,check=True,capture_output=True)
    need(out.read_bytes()==(P/'figures/figure_data.json').read_bytes(),'figure data mismatch')
print('PASS: figure inputs,',len(listed),'manifested files; saved-ledger and synthetic tests only')
