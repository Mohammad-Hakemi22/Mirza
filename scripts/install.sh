#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
prefix=${PREFIX:-"$HOME/.local"}
dest="$prefix/lib/mirza"
bin="$prefix/bin/mirza"
if [[ -e $bin || -L $bin ]] && [[ $(readlink "$bin" || true) != ../lib/mirza/mirza ]]; then
    echo "Refusing to overwrite $bin" >&2
    exit 1
fi
if [[ ! -x target/release/mirza-asr ]]; then
    echo 'Run make setup first' >&2
    exit 1
fi
install -d "$prefix/bin" "$prefix/share/applications"
python3 -B scripts/stage_app.py "$dest"
ln -sfn ../lib/mirza/mirza "$bin"
PYTHONPATH=src python3 -B -c 'from mirza.desktop.shortcuts import desktop_entry; import os,sys; print(desktop_entry(os.path.abspath(sys.argv[1])),end="")' "$bin" > "$prefix/share/applications/io.github.mirza.desktop"
old="$prefix/share/applications/io.github.mirza.Flow.desktop"
if [[ -f $old ]] && grep -qx 'Name=Mirza Flow\( Shortcuts\)\?' "$old" && grep -Fq "Exec=\"$bin\" " "$old"; then
    rm -- "$old"
fi
echo "Installed $bin"
