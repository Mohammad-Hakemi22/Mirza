"""Download the pinned Linux/amd64 runtime from Debian, checking every package."""

import hashlib
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

base = Path(__file__).resolve().parent
cache = base.parent / 'target/portable/debs'
cache.mkdir(parents=True, exist_ok=True)


def fetch(line):
    name, checksum, path = line.split()
    output = cache / Path(path).name
    if output.is_file() and hashlib.sha256(output.read_bytes()).hexdigest() == checksum:
        return True
    for mirror in (
        'deb.debian.org/debian',
        'ftp.debian.org/debian',
        'snapshot.debian.org/archive/debian/20260712T000000Z',
    ):
        result = subprocess.run(
            [
                'curl',
                '-fsL',
                '--connect-timeout',
                '10',
                '--max-time',
                '110',
                '-o',
                output,
                'https://' + mirror + '/' + path,
            ]
        )
        if not result.returncode and hashlib.sha256(output.read_bytes()).hexdigest() == checksum:
            return True
    print('Failed:', name, flush=True)
    return False


with ThreadPoolExecutor(max_workers=10) as pool:
    results = list(pool.map(fetch, (base / 'debian.lock').read_text().splitlines()))
print('Verified', sum(results), 'of', len(results), 'packages')
raise SystemExit(0 if all(results) else 1)
