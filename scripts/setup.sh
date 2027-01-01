#!/usr/bin/env bash
# Fetch the pinned source and just the five model blobs Mirza uses.
set -euo pipefail
cd "$(dirname "$0")/.."

revision=$(<engine/tinyasr.rev)
upstream=https://github.com/dkaraush/tinyasr.git
if [[ ! -d .tinyasr/.git ]]; then
    git init -q .tinyasr
    git -C .tinyasr remote add origin "$upstream"
    git -C .tinyasr config remote.origin.promisor true
    git -C .tinyasr config remote.origin.partialclonefilter blob:none
fi
if ! GIT_NO_LAZY_FETCH=1 git -C .tinyasr cat-file -e "$revision^{commit}" 2>/dev/null; then
    git -C .tinyasr fetch --no-tags --filter=blob:none --depth 1 origin "$revision"
fi

archives=(models/{fa.tzf,en-ru-uk.tzf,silero_vad.onnx,tinylid.bin,tinypar.tpar}.gz)
git -C .tinyasr checkout "$revision" -- Cargo.toml LICENSE LICENSE-EXCEPTION.md src "${archives[@]}"
for archive in "${archives[@]}"; do
    dest=".tinyasr/${archive%.gz}"
    gzip -dc "$dest.gz" > "$dest.tmp"
    mv "$dest.tmp" "$dest"
done
cargo build --release --frozen --target-dir target
