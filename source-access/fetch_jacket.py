"""Acquire the two exact CORA input files used by the R72-A2 service replay.

Run: python fetch_jacket.py /path/to/inputs
The files are fetched from the publisher, not mirrored. Existing verified files
are reused. A mismatch stops the workflow; no alternative dataset is substituted.
"""
import argparse
import hashlib
import os
from pathlib import Path
import tempfile
from urllib.request import urlopen, Request

FILES = (
    ("A_05_Healthy_experiment_2-1.csv", 227191, 49908678,
     "7ea6494b77dd5509c8d79f47aa716eca1d8617d211cac12b82b902be7f0e2d94"),
    ("A_05_9Nm_level_1_experiment_2-1.csv", 227580, 50176360,
     "8b8bd7b4fdabd9b41766e6ed4a571315540b268e8c64670c6bec5bba302c4a29"),
)

def verify(path, size, sha):
    if not path.is_file() or path.stat().st_size != size:
        return False
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest() == sha

def acquire(root):
    folder = root / "upc"
    folder.mkdir(parents=True, exist_ok=True)
    for name, file_id, size, sha in FILES:
        target = folder / name
        if target.exists():
            if not verify(target, size, sha):
                raise RuntimeError(f"Existing file differs; preserved: {target}")
            print("REUSE", name, sha)
            continue
        url = f"https://dataverse.csuc.cat/api/access/datafile/{file_id}?format=original"
        fd, temp = tempfile.mkstemp(prefix=name + ".", suffix=".part", dir=folder)
        temp = Path(temp)
        try:
            n = 0
            with os.fdopen(fd, "wb") as out, urlopen(Request(url, headers={"User-Agent": "GTR-reproduction/1"}), timeout=120) as inp:
                for chunk in iter(lambda: inp.read(1024 * 1024), b""):
                    n += len(chunk)
                    if n > size:
                        raise RuntimeError("Publisher response exceeds frozen byte count")
                    out.write(chunk)
            if not verify(temp, size, sha):
                raise RuntimeError(f"Source identity mismatch: {name}")
            if target.exists():
                raise RuntimeError(f"Destination appeared during download: {target}")
            os.replace(temp, target)
            print("PASS", name, sha)
        finally:
            temp.unlink(missing_ok=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    acquire(parser.parse_args().inputs)
