#!/usr/bin/env bash
# No desktop or host Python, FFmpeg, models, ASR engine, GTK libraries, or network.
set -euo pipefail
cd "$(dirname "$0")/.."
args=(--unshare-all --die-with-parent --clearenv --setenv HOME /home --setenv LANG C.UTF-8
      --dir /home --proc /proc --dev /dev --tmpfs /tmp --ro-bind /bin/sh /bin/sh
      --ro-bind dist/Mirza-x86_64 /Mirza --ro-bind "$1" /sample.ogg)
while read -r lib; do args+=(--ro-bind "$lib" "$lib"); done < <(ldd /bin/sh | awk '/=> \//{print $3} /^[[:space:]]*\//{print $1}')
bwrap "${args[@]}" /Mirza --file /sample.ogg --json | python3 -c '
import json, sys
result = json.load(sys.stdin)
assert result["language"] in ("fa", "en"), result
assert result["text"].strip() and result["words"], result
assert all(0 <= word["start"] <= word["end"] for word in result["words"]), result
print("Isolated transcription passed:", result["text"])
'
