#!/usr/bin/env python3
"""Restore the public evidence tree into a NEW directory; never overwrite evidence."""
from pathlib import Path, PurePosixPath
import argparse, hashlib, json, shutil, zipfile, io
ROOT=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('destination',type=Path);a=ap.parse_args();dest=a.destination.resolve()
    if dest.exists():raise ValueError('Choose a new destination')
    if ROOT==dest or ROOT in dest.parents:raise ValueError('Use a destination outside the release tree')
    manifest={p:h for h,p in (line.split('  ',1) for line in (ROOT/'files/SHA256SUMS.txt').read_text().splitlines())}
    parts=json.loads((ROOT/'PAYLOADS.json').read_text())
    shutil.copytree(ROOT/'files',dest,ignore=shutil.ignore_patterns('__pycache__'))
    splits={r['path']:r for r in json.loads((ROOT/'BINARY_PARTS.json').read_text())}
    def load_binary(rel):
        if rel not in splits:return (ROOT/rel).read_bytes()
        r=splits[rel];data=[]
        for q in r['parts']:
            p=ROOT/q['path'];b=p.read_bytes()
            if len(b)!=q['bytes'] or hashlib.sha256(b).hexdigest()!=q['sha256']:raise ValueError('Part hash '+q['path'])
            data.append(b)
        b=b''.join(data)
        if len(b)!=r['bytes'] or hashlib.sha256(b).hexdigest()!=r['sha256']:raise ValueError('Reassembled hash '+rel)
        return b
    for rel in splits:
        if rel.startswith('files/'):
            key=rel[len('files/'):];f=PurePosixPath(key)
            if key not in manifest or f.is_absolute() or '..' in f.parts:raise ValueError('Invalid split file '+rel)
            out=dest/f
            if out.exists():raise ValueError('Duplicate split file '+rel)
            out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(load_binary(rel))
    for q in parts:
        b=load_binary(q['path'])
        if len(b)!=q['bytes'] or hashlib.sha256(b).hexdigest()!=q['sha256']:raise ValueError('Payload hash '+q['path'])
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            if z.testzip() is not None or len(z.infolist())!=q['members']:raise ValueError('ZIP integrity')
            for i in z.infolist():
                f=PurePosixPath(i.filename)
                if f.is_absolute() or '..' in f.parts or i.is_dir() or i.filename not in manifest:raise ValueError('Invalid member '+i.filename)
                out=dest/f
                if out.exists():raise ValueError('Duplicate member '+i.filename)
                out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(z.read(i))
    actual={p.relative_to(dest).as_posix() for p in dest.rglob('*') if p.is_file() and p!=dest/'SHA256SUMS.txt'}
    if actual!=set(manifest):raise ValueError('Incomplete evidence tree')
    for p,h in manifest.items():
        if sha(dest/p)!=h:raise ValueError('File hash '+p)
    print(f'PASS: {len(manifest)} verified files. Run python {dest}/verify_release.py')
if __name__=='__main__':main()
