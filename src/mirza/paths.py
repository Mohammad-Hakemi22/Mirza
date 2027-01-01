"""Resolve the same resource layout in a checkout, an install or a portable runtime."""

import os
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
ROOT = PACKAGE.parents[1]
DEFAULT_VOCABULARY = PACKAGE / 'data/vocabulary.txt'
ENGINE = ROOT / 'mirza-asr'
DATA = ROOT
if not ENGINE.is_file():
    ENGINE = ROOT / 'target/release/mirza-asr'
    DATA = ROOT / '.tinyasr'
CONFIG = Path(os.getenv('XDG_CONFIG_HOME') or Path.home() / '.config') / 'mirza'
