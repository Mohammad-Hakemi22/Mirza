"""Stage the shared runtime for native and portable installations."""

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from mirza.speech.models import FILES  # noqa: E402


def install(source: Path, destination: Path, mode: int = 0o644) -> None:
    """Replace files atomically, even while the old engine is running."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as temp:
        path = Path(temp.name)
    try:
        shutil.copyfile(source, path)
        path.chmod(mode)
        path.replace(destination)
    finally:
        path.unlink(missing_ok=True)


def stage(destination: Path, engine: Path) -> None:
    package = ROOT / 'src/mirza'
    for source in sorted(package.rglob('*.py')):
        if not source.is_symlink() and not any(
            p.startswith('.') for p in source.relative_to(package).parts
        ):
            install(source, destination / source.relative_to(ROOT))
    for resource in ('src/mirza/data/vocabulary.txt', 'src/mirza/ui/settings.css', 'LICENSE'):
        install(ROOT / resource, destination / resource)
    upstream = ROOT / '.tinyasr'
    install(upstream / 'LICENSE-EXCEPTION.md', destination / 'TinyASR-LICENSE-EXCEPTION.md')
    for filename, _ in FILES.values():
        install(upstream / 'models' / filename, destination / 'models' / filename)
    install(engine, destination / 'mirza-asr', 0o755)
    install(ROOT / 'mirza', destination / 'mirza', 0o755)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--engine', type=Path, default=ROOT / 'target/release/mirza-asr')
    args = parser.parse_args()
    stage(args.destination, args.engine)
