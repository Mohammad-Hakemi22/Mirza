#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(uname -m) == x86_64 ]]
# Keep the builder's checkout and Rust installation out of panic locations.
remap=("--remap-path-prefix=$PWD=/mirza" "--remap-path-prefix=$(rustc --print sysroot)=/rust")
printf -v encoded '%s\x1f' "${remap[@]}"
CARGO_ENCODED_RUSTFLAGS="${encoded%$'\x1f'}" scripts/setup.sh
python3 portable/fetch.py
python3 portable/unpack.py
portable/media.sh
cp target/portable/sysroot/usr/lib/x86_64-linux-gnu/libzstd.a target/portable/
rustc "${remap[@]}" --edition 2024 -O -C target-feature=+crt-static -C strip=symbols \
  -L native=target/portable portable/launcher.rs -o target/portable/launcher
python3 portable/stage.py
python3 portable/pack.py
