#!/usr/bin/env bash
# Run the GTK test on an isolated display, session bus and simulated microphone.
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
export XDG_RUNTIME_DIR=$tmp XDG_CONFIG_HOME=$tmp/config XDG_STATE_HOME=$tmp/state XDG_CACHE_HOME=$tmp/cache
export XDG_CURRENT_DESKTOP=Hyprland GDK_BACKEND=broadway BROADWAY_DISPLAY=:59
unset WAYLAND_DISPLAY DISPLAY HYPRLAND_INSTANCE_SIGNATURE
export PYTHONPATH="${MIRZA_ROOT:-$PWD}/src" PATH="$tmp:$PATH"
cat > "$tmp/pactl" <<'MOCK'
#!/bin/sh
echo '[{"name":"internal","description":"Built-in Microphone"},{"name":"external","description":"USB Headset"},{"name":"speakers.monitor","description":"Monitor"}]'
MOCK
cat > "$tmp/parec" <<'MOCK'
#!/usr/bin/env python3
import os, struct, sys, time
assert '--device=external' in sys.argv
for _ in range(275):
    os.write(1, struct.pack('f', 0.13) * 640)
    time.sleep(.04)
MOCK
chmod +x "$tmp/parec" "$tmp/pactl"
broadwayd --unixsocket="$tmp/display.sock" :59 &
server=$!
trap 'kill "$server" 2>/dev/null || true; wait "$server" || true; rm -rf "$tmp"' EXIT
for i in {1..50}; do [[ -S $tmp/broadway60.socket ]] && break; sleep .05; done
if [[ -n ${MIRZA_PORTABLE:-} ]]; then
    export MIRZA_EXECUTABLE="$PWD/dist/Mirza-x86_64"
    "$MIRZA_EXECUTABLE" --help >/dev/null
    runtime=("$tmp"/cache/mirza/runtime/*)
    export MIRZA_RUNTIME="${runtime[0]}" PYTHONHOME="${runtime[0]}"
    export PYTHONPATH="$MIRZA_RUNTIME:$MIRZA_RUNTIME/packages"
    cp "$tmp"/{parec,pactl} "$MIRZA_RUNTIME/bin/"
    dbus-run-session -- "$MIRZA_RUNTIME/lib/ld-linux-x86-64.so.2" --library-path "$MIRZA_RUNTIME/lib" \
        "$MIRZA_RUNTIME/tools/python3.11" -s -B -c "import start,runpy;runpy.run_path('tests/panel_ui.py',run_name='__main__')"
else
    dbus-run-session -- python3 -B tests/panel_ui.py
fi
