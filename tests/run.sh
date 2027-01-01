#!/usr/bin/env bash
# Exercise the real ASR engine without touching the mic, clipboard or desktop.
set -euo pipefail
cd "$(dirname "$0")/.."
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
export XDG_RUNTIME_DIR="$dir" XDG_CONFIG_HOME="$dir" XDG_STATE_HOME="$dir/state" PATH="$dir:$PATH"
export HYPRLAND_INSTANCE_SIGNATURE=test WAYLAND_DISPLAY=test
mirza=${MIRZA_BIN:-./mirza}
cat > "$dir/notify-send" <<'EOF'
#!/bin/sh
echo "$@" > "$XDG_RUNTIME_DIR/notification"
EOF
cat > "$dir/hyprctl" <<'EOF'
#!/bin/sh
if [ "$1" = eval ]; then
    touch "$XDG_RUNTIME_DIR/paste"
else
    cat "$XDG_RUNTIME_DIR/window"
fi
EOF
cat > "$dir/parec" <<'EOF'
#!/bin/sh
echo "$@" > "$XDG_RUNTIME_DIR/recorder"
cat "$XDG_RUNTIME_DIR/audio"
echo ready > "$XDG_RUNTIME_DIR/ready"
if [ -p "$XDG_RUNTIME_DIR/continue" ]; then
    read -r next < "$XDG_RUNTIME_DIR/continue"
    cat "$XDG_RUNTIME_DIR/second"
    echo ready > "$XDG_RUNTIME_DIR/ready"
fi
exec sleep 10
EOF
cat > "$dir/wl-copy" <<'EOF'
#!/bin/sh
cat > "$XDG_RUNTIME_DIR/clipboard"
EOF
chmod +x "$dir"/{hyprctl,parec,wl-copy,notify-send}
ln -s wl-copy "$dir/xclip"
if [[ -n ${MIRZA_PORTABLE:-} ]]; then
    export XDG_CACHE_HOME="$dir/cache"
    "$mirza" --help >/dev/null
    helpers=("$dir"/cache/mirza/runtime/*/bin)
    cp "$dir"/{parec,wl-copy,xclip,notify-send} "${helpers[0]}/"
fi
mkfifo "$dir/ready"
head -c 64000 /dev/zero > "$dir/audio"
echo '{"address":"0x123"}' > "$dir/window"

start() {
    "$mirza" --no-overlay "$@" &
    pid=$!
    timeout 10 cat "$dir/ready" > /dev/null
}

start --source test-mic
"$mirza" --toggle
wait "$pid"
grep -q -- '--device=test-mic' "$dir/recorder"
grep -q 'کاملاً ساکت' "$dir/notification"
[[ ! -e $dir/clipboard && ! -e $dir/paste && ! -e $dir/mirza.sock ]]
start
"$mirza" --cancel
wait "$pid"
[[ ! -e $dir/clipboard && ! -e $dir/paste && ! -e $dir/mirza.sock ]]

# A single quiet sample passes the silence guard and loads each real model.
printf '\x00\x00\x80\x30' > "$dir/audio"
head -c 64000 /dev/zero >> "$dir/audio"
for lang in fa en; do
    start "--$lang"
    "$mirza" --toggle
    wait "$pid"
    grep -q 'گفتاری تشخیص داده نشد' "$dir/notification"
done

# The headset sent 560 ms of zeroes, then stalled without closing stdout.
head -c 35840 /dev/zero > "$dir/audio"
start 2> "$dir/error"
if wait "$pid"; then exit 1; fi
grep -q 'دریافت صدا قطع شد' "$dir/notification"
[[ ! -e $dir/clipboard && ! -e $dir/paste && ! -e $dir/mirza.sock ]]

PYTHONPATH=src python3 -B -m unittest discover -s tests

english=/usr/share/sounds/freedesktop/stereo/audio-channel-front-center.oga
if [[ -f $english ]] && command -v ffmpeg >/dev/null; then
    # Send two clips to the same recorder, with no silence required at the switch.
    first=${MIRZA_FA_SAMPLE:-/usr/share/sounds/freedesktop/stereo/audio-channel-front-left.oga}
    ffmpeg -v error -i "$first" -ar 16000 -ac 1 -f f32le - > "$dir/audio"
    ffmpeg -v error -i "$english" -ar 16000 -ac 1 -f f32le - > "$dir/second"
    mkfifo "$dir/continue"
    start --fa --events --timestamps "$dir/session.json" > "$dir/live"
    "$mirza" --switch-language
    for _ in {1..100}; do
        grep -q 'English' "$dir/notification" && break
        sleep .02
    done
    grep -q 'English' "$dir/notification"
    timeout 5 sh -c 'echo next > "$XDG_RUNTIME_DIR/continue"'
    timeout 5 cat "$dir/ready" >/dev/null
    "$mirza" --toggle
    wait "$pid"
    python3 - "$dir" <<'PY'
import json, sys
from pathlib import Path
root = Path(sys.argv[1])
events = list(map(json.loads, (root/'live').read_text().splitlines()))
assert [e['language'] for e in events if e['type']=='language'] == ['fa', 'en']
final = json.loads((root/'session.json').read_text())
assert events[-1] == dict(final, type='final')
assert final['language'] == 'mixed', final
boundary = (root/'audio').stat().st_size / 64000
assert final['words'][0]['start'] < boundary <= final['words'][-1]['start']
assert 'front' in final['text'].lower()
print('Language switch passed:', final['text'])
PY
    rm "$dir/continue"
fi

if [[ $# == 1 ]]; then
    # Compare file vs stream decoding with identical PCM, even when the
    # private and host versions of FFmpeg use different resamplers.
    if [[ -n ${MIRZA_PORTABLE:-} ]]; then
        MIRZA_RUNTIME="${helpers[0]%/bin}" "${helpers[0]}/ffmpeg" -v error -i "$1" -ac 1 -ar 16000 -f f32le - > "$dir/audio"
    else
        ffmpeg -v error -i "$1" -ac 1 -ar 16000 -f f32le - > "$dir/audio"
    fi
    "$mirza" --fa --live --file "$1" > "$dir/expected"
    grep -q '[a-zA-Z]' "$dir/expected"
    python3 -c 'import re, sys; assert re.search("[آ-ی]", sys.stdin.read())' < "$dir/expected"
    # A non-empty draft must arrive while the recorder is still open.
    start --fa --events --timestamps "$dir/cancelled.json" > "$dir/live"
    for _ in {1..60}; do
        if grep -q '"type": "partial".*"text":' "$dir/live"; then break; fi
        sleep 0.05
    done
    grep -q '"type": "partial".*"text":' "$dir/live"
    "$mirza" --cancel
    wait "$pid"
    grep -q '"type":"cancel"' "$dir/live"
    [[ ! -e $dir/cancelled.json && ! -e $dir/clipboard && ! -e $dir/paste ]]
    start --fa
    "$mirza" --toggle
    wait "$pid"
    [[ -f $dir/paste && $(cat "$dir/clipboard") == "$(cat "$dir/expected")" ]]
    rm "$dir/paste" "$dir/clipboard"
    start --fa
    echo '{"address":"0x456"}' > "$dir/window"
    "$mirza" --toggle
    wait "$pid"
    [[ -f $dir/clipboard && ! -e $dir/paste ]]
    unset HYPRLAND_INSTANCE_SIGNATURE WAYLAND_DISPLAY
    export DISPLAY=:42
    rm "$dir/clipboard"
    start --fa
    "$mirza" --toggle
    wait "$pid"
    [[ ! -e $dir/paste && $(cat "$dir/clipboard") == "$(cat "$dir/expected")" ]]
fi
echo 'Mirza checks passed'
