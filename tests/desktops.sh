#!/usr/bin/env bash
# X11 hotkey on a private X server, GNOME with a temporary GSettings store.
set -euo pipefail
cd "$(dirname "$0")/.."
base=$PWD/target/portable
tmp=$(mktemp -d)
export XDG_RUNTIME_DIR=$tmp XDG_CACHE_HOME=$tmp/cache XDG_CONFIG_HOME=$tmp/config XDG_STATE_HOME=$tmp/state
unset WAYLAND_DISPLAY HYPRLAND_INSTANCE_SIGNATURE
export GSETTINGS_BACKEND=keyfile XDG_CURRENT_DESKTOP=GNOME
cp dist/Mirza-x86_64 "$tmp/My Mirza"
"$tmp/My Mirza" --set-shortcut 'Ctrl+Alt+B'
grep -r -- '--toggle' "$tmp/config/glib-2.0" || exit 2
"$tmp/My Mirza" --remove-shortcut
export XDG_CURRENT_DESKTOP=XFCE XDG_SESSION_TYPE=x11
mkdir -p "$tmp/lib"
cp -L "$base/sysroot/lib/x86_64-linux-gnu/libselinux.so.1" "$tmp/lib/"
LD_LIBRARY_PATH="$tmp/lib" "$base/sysroot/usr/bin/Xvfb" -nolisten tcp -displayfd 1 -screen 0 1280x800x24 > "$tmp/display" &
server=$!
trap 'kill "$server" 2>/dev/null || true; rm -rf "$tmp"' EXIT
for _ in {1..50}; do [[ -s "$tmp/display" ]] && break; sleep .1; done
export DISPLAY=:$(cat "$tmp/display")
[[ $DISPLAY != : ]]
mkdir -p "$tmp/config/mirza"
# Substitute the recorder inside the test cache before sending any key.
helpers=("$tmp"/cache/mirza/runtime/*/bin)
cat > "${helpers[0]}/parec" <<'MOCK'
#!/bin/sh
touch "$XDG_RUNTIME_DIR/triggered"
exec sleep 6
MOCK
# Do not start a notification daemon on the temporary test bus.
printf '#!/bin/sh\nexit 0\n' > "${helpers[0]}/notify-send"
echo '{"key":"Ctrl+Alt+K","language":"default"}' > "$tmp/config/mirza/shortcut-x11.json"
dbus-run-session -- bash -ec '
"$XDG_RUNTIME_DIR/My Mirza" > "$XDG_RUNTIME_DIR/log" 2>&1 &
app=$!
trap '\''kill "$app" 2>/dev/null || true; grep -v "^Fontconfig" "$XDG_RUNTIME_DIR/log" || true'\'' EXIT
sleep 1.6
kill -0 "$app"
timeout 4 "$XDG_RUNTIME_DIR/My Mirza" --shortcuts
gdbus call --session --dest org.freedesktop.DBus --object-path /org/freedesktop/DBus --method org.freedesktop.DBus.NameHasOwner io.github.mirza |grep true
grep -q libkeybinder /proc/$app/maps
echo X11-keybinder-loaded
python3 tests/press_key.py
for _ in {1..50}; do [[ -f "$XDG_RUNTIME_DIR/triggered" ]] && break; sleep .05; done
test -f "$XDG_RUNTIME_DIR/triggered"
"$XDG_RUNTIME_DIR/My Mirza" --cancel
echo X11-trigger-passed
sleep .25
'
dbus-run-session -- python3 -B tests/portal.py
