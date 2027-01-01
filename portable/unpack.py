"""Extract the verified dependencies into a build-only sysroot."""

import hashlib
import subprocess as sp
from pathlib import Path

base = Path(__file__).resolve().parent
build = base.parent / 'target/portable'
root = build / 'sysroot'
root.mkdir(parents=True, exist_ok=True)
for line in (base / 'debian.lock').read_text().splitlines():
    name, digest, filename = line.split()
    source = build / 'debs' / Path(filename).name
    if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
        raise ValueError(f'Invalid download: {source}')
    if name == 'ffmpeg-source':
        continue
    payload = sp.check_output(['bsdtar', '-xOf', source, 'data.tar.*'])
    sp.run(['bsdtar', '-C', root, '-xf', '-'], input=payload, check=True)
