"""Verify a staged R75-EP1 tree using only the Python standard library.
Checks stored bytes and exact recorded witnesses; not a codec decoder.
Run without -O. Does not modify any evidence.
"""
import csv, gzip, hashlib, json, lzma, struct, sys
from pathlib import Path
from fractions import Fraction
from collections import Counter
ROOT = Path(__file__).resolve().parent
sha = lambda b: hashlib.sha256(b).hexdigest()
def load(path): return json.loads(path.read_text(encoding='utf-8'))
def check(condition, message):
    if not condition: raise ValueError(message)
def main():
    expected = {}
    for line in (ROOT/'SHA256SUMS.txt').read_text().splitlines():
        h, p = line.split('  ', 1)
        check(p not in expected and len(h) == 64, 'invalid manifest '+p)
        expected[p] = h
    actual = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file() and '.git' not in p.relative_to(ROOT).parts and '__pycache__' not in p.parts and p!=ROOT/'SHA256SUMS.txt'}
    check(actual == set(expected), 'tree mismatch: '+str(sorted(actual ^ set(expected))[:20]))
    for p,h in expected.items(): check(sha((ROOT/p).read_bytes()) == h, 'hash: '+p)
    D=ROOT/'reproduction/darus'; C=ROOT/'reproduction/c3/results'; R=ROOT/'reproduction/r44/results'
    src=load(ROOT/'source_manifest.json')['darus']; admit=load(C/'source_admission.json')
    check(len(src)==len(admit)==11 and sum(s['rows'] for s in src)==554226, 'source count')
    for i,s in enumerate(src):
        b=(D/'inputs'/s['name']).read_bytes()
        check(sha(b)==s['sha256'] and hashlib.md5(b).hexdigest()==s['publisher_md5'], 'publisher file '+s['name'])
        check(all(s[k]==admit[i][k] for k in s), 'source ledger mismatch')
    refs=load(C/'locked_R44_refs.json'); rows=load(C/'all_candidates.json')
    for r in refs:
        b=(R/'archives'/r['archive']).read_bytes()
        check(sha(b)==r['sha256'] and len(b)==int(r['bytes']), 'R44 selected archive '+r['archive'])
    check(len(rows)==88 and len({(r['record'],r['policy'],r['base'],r['adapter']) for r in rows})==88, 'candidate grid')
    areas=0
    for r in rows:
        b=(C/r['path']/'selected.bin').read_bytes()
        check(sha(b)==r['sha256'] and len(b)==r['complete_bytes'], 'C3 archive '+r['path'])
        data=gzip.decompress(b) if b.startswith(b'\x1f\x8b') else lzma.decompress(b)
        hl,l0,l1,ml,cl,pl,rl=struct.unpack('<7I',data[:28]); h=json.loads(data[28:28+hl]); cert=h['certificate']
        check(28+hl+8*h['n']+l0+l1+ml+cl+pl+rl==len(data),'serialization length')
        s=admit[r['record']]
        check(h['source']['sha256']==s['sha256'] and h['source']['time_sha256']==s['time_sha256'] and h['n']==s['rows'],'native source identity')
        check(cert['pass'] and r['status']=='PASS' and len(cert['windows'])==11,'record admission')
        check(Fraction(int(cert['peak']),1<<cert['scale'])<=Fraction(h['peak_m']),'peak inequality')
        check(100*int(cert['gap_error'])<=int(cert['gap_range']) and cert['winner']==cert['restored_winner'],'gap/winner inequality')
        for l,u,a,d,ok in cert['windows']:
            a,d=int(a),int(d)
            check(ok and 20*abs(d-a)<=abs(a) and (not a or a*d>0),'area predicate');areas+=1
    check(areas==968,'area count')
    base=list(csv.DictReader((C/'unadapted_base_predicates.csv').open()))
    check(len(base)==44 and all(r['pass_all']=='False' for r in base),'unadapted cases')
    reported={(r['policy'],r['method']):r for r in load(C/'aggregate.json')}
    influence={(r['policy'],int(r['excluded_record'])):r for r in csv.DictReader((ROOT/'results/leave_one_record_out.csv').open())}
    check(len(influence)==22,'influence grid'); summary=[]
    for pol in ('0.000005','0.000020'):
        g={int(r['record']):int(r['bytes']) for r in refs if r['selection']=='gtr' and r['peak_m']==pol}
        check(len(g)==11,'GTR grid'); check(sum(g.values())==reported[pol,'GTR_locked_R44']['bytes'],'GTR total')
        for b in ('ZFP','QPET-original-scalar'):
            for a in ('component_caps','signed_sparse'):
                subset=[r for r in rows if (r['policy'],r['base'],r['adapter'])==(pol,b,a)]; z=reported[pol,b+'_'+a]
                check(len(subset)==z['admitted']==11,'group admission'); check(sum(r['complete_bytes'] for r in subset)==z['bytes'],'aggregate bytes')
                check(sum(r['complete_bytes']<g[r['record']] for r in subset)==z['smaller_than_GTR'],'paired count')
                check(sum(r['patch_rows'] for r in subset)==z['patch_rows'],'patch rows')
                if (b,a)==('QPET-original-scalar','signed_sparse'):
                    q={r['record']:r['complete_bytes'] for r in subset}; savings=[]
                    for i in g:
                        gg=sum(g.values())-g[i]; qq=sum(q.values())-q[i]; v=Fraction(100*(gg-qq),gg); old=influence[pol,i]
                        check(int(old['GTR_bytes'])==gg and int(old['QPET_sparse_bytes'])==qq and abs(float(old['saving_vs_GTR_percent'])-float(v))<1e-12 and (old['QPET_smaller']=='True')==(v>0),'influence ledger')
                        savings.append(float(v))
                    summary.append(dict(policy=pol,GTR_bytes=sum(g.values()),QPET_sparse_bytes=sum(q.values()),leave_one_out_range=[min(savings),max(savings)],positive_exclusions=sum(v>0 for v in savings)))
    print(json.dumps(dict(status='PASS',manifest_files=len(expected),source_files=len(src),source_rows=554226,R44_archives=len(refs),C3_archives=len(rows),area_predicates=areas,unadapted_joint_failures=len(base),influence=summary,scope='hash/ledger/exact saved witness checks; not fresh native decode'),indent=2))
if __name__=='__main__':main()
