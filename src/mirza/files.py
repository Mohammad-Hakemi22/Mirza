"""Atomic updates to local settings and desktop configuration."""

import tempfile
from pathlib import Path


def write_file(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    # Replace atomically, following existing dotfile symlinks.
    path = path.resolve()
    with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False, encoding='utf-8') as f:
        tmp = Path(f.name)
        try:
            f.write(content)
            f.flush()
            if path.exists():
                tmp.chmod(path.stat().st_mode & 0o777)
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)
