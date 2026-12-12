#!/usr/bin/env python3
"""Check companion file hashes and rerun archived finite synthetic tests."""
import hashlib,json,subprocess,sys
from pathlib import Path
P=Path(__file__).resolve().parent
if not __debug__: raise RuntimeError('Use ordinary Python, not -O')
listed=set()
for line in (P/'SHA256SUMS.txt').read_text().splitlines():
    h,n=line.split('  ',1)
    if n in listed or hashlib.sha256((P/n).read_bytes()).hexdigest()!=h: raise ValueError(n)
    listed.add(n)
for script,expected in [('tests/ep4_synthetic_checks.py','expected/EP4_SYNTHETIC_QA.json'),('tests/ep5_independent_math_crosscheck.py','expected/EP5_MATH_QA.json')]:
    result=subprocess.run([sys.executable,str(P/script)],cwd=P,capture_output=True,check=True)
    if json.loads(result.stdout)!=json.loads((P/expected).read_text()): raise ValueError(script)
    print('PASS',script)
print('PASS:',len(listed),'manifested files; finite synthetic checks only')
