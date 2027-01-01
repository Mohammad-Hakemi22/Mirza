#!/usr/bin/env bash
# Verify the staged package independently of the checkout and user's environment.
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export PREFIX="$tmp/My Apps" XDG_CONFIG_HOME="$tmp/config" XDG_STATE_HOME="$tmp/state"
mkdir -p "$PREFIX/bin"
echo sentinel > "$PREFIX/bin/mirza"
if ./scripts/install.sh 2>/dev/null; then
    echo 'Installer overwrote another program' >&2
    exit 1
fi
grep -qx sentinel "$PREFIX/bin/mirza"
mv "$PREFIX/bin/mirza" "$tmp/sentinel"
./scripts/install.sh
./scripts/install.sh
grep -Fx "Exec=\"$PREFIX/bin/mirza\" --settings" "$PREFIX/share/applications/io.github.mirza.desktop"
if command -v desktop-file-validate >/dev/null; then
    desktop-file-validate "$PREFIX/share/applications/io.github.mirza.desktop"
fi
unset PYTHONPATH
cd "$tmp"
"$PREFIX/bin/mirza" --help > /dev/null
python3 - <<'PY'
import json
import os
from pathlib import Path
import subprocess
import wave

prefix = Path(os.environ['PREFIX'])
with wave.open('silence.wav', 'wb') as sample:
    sample.setparams((1, 2, 16000, 0, 'NONE', ''))
    sample.writeframes(bytes(32000))
out = subprocess.check_output([prefix / 'bin/mirza', '--en', '--file', 'silence.wav', '--json'])
result = json.loads(out)
assert result['language'] == 'en' and result['words'] == [], result
assert not list(prefix.rglob('__pycache__'))
PY
echo 'Installed CLI passed'
