"""Append independently compressed files and the cache key used by launcher.rs."""

import hashlib
from pathlib import Path
from struct import pack

from compression import zstd

project = Path(__file__).resolve().parents[1]
build = project / 'target/portable'
stage = build / 'stage'
dist = project / 'dist'
dist.mkdir(exist_ok=True)
output = dist / 'Mirza-x86_64'
temporary = output.with_suffix('.tmp')
digest = hashlib.sha256()
with temporary.open('wb') as target:
    target.write((build / 'launcher').read_bytes())
    offset = target.tell()
    for path in sorted(stage.rglob('*')):
        if not path.is_file():
            continue
        name = path.relative_to(stage).as_posix().encode()
        data = path.read_bytes()
        mode = 0o700 if path.stat().st_mode & 0o100 else 0o600
        options = {
            zstd.CompressionParameter.compression_level: 5,
            zstd.CompressionParameter.checksum_flag: 1,
        }
        frame = zstd.compress(data, options=options)
        header = pack('<IIII', len(name), len(data), len(frame), mode)
        for part in (header, name, frame):
            target.write(part)
            digest.update(part)
    target.write(pack('<II', 0, offset) + digest.digest()[:16])
temporary.chmod(0o755)
temporary.replace(output)
with output.open('rb') as f:
    checksum = hashlib.file_digest(f, 'sha256').hexdigest()
(output.with_suffix('.sha256')).write_text(f'{checksum}  {output.name}\n')
print(output, output.stat().st_size, 'bytes')
