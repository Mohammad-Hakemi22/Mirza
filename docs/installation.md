# Installing Mirza on Linux

[Quick start](../README.md) · [راهنمای فارسی](README.fa.md)

## Portable executable

For Intel and AMD x86-64 systems, the [portable build](../portable/README.md) includes Python, GTK 3, the engine, all five models and a local-file decoder. Keep the executable in a stable location before registering shortcuts. Run `./Mirza-x86_64` to open settings or `./Mirza-x86_64 --toggle` to start and finish dictation. If you move the file, register shortcuts and autostart again.

The first launch extracts about 215 MB to `$XDG_CACHE_HOME/mirza/runtime` (normally `~/.cache/mirza/runtime`). This location must allow execution. You can remove the runtime cache after quitting Mirza. Older builds can leave their own cache directories.

## Native installation

Use the latest stable [Rust toolchain](https://rustup.rs/) with Cargo, Python 3.10 or newer, Git, GNU Make, Bash, gzip and a C linker. The desktop needs GTK 3, PyGObject and Cairo. The CLI can transcribe files with FFmpeg without a display.

### Ubuntu 24.04

Install stable Rust with rustup and select the stable toolchain. The distribution's original Rust compiler may be too old for the engine.

```sh
sudo apt install build-essential git gzip python3 python3-gi python3-gi-cairo \
  gir1.2-gtk-3.0 adwaita-icon-theme libnotify-bin pulseaudio-utils ffmpeg \
  wl-clipboard xclip gir1.2-keybinder-3.0 gir1.2-ayatanaappindicator3-0.1 \
  gir1.2-gtklayershell-0.1
```

### Arch Linux

```sh
sudo pacman -S --needed base-devel git gzip rust python python-gobject python-cairo \
  gtk3 adwaita-icon-theme libpulse libnotify ffmpeg wl-clipboard xclip \
  gtk-layer-shell libkeybinder3 libappindicator
```

Omit `rust` if you already use rustup. Use the system Python so the packaged GI bindings are visible.

### Build and install

Run from the root of a cloned repository or an extracted source archive.

```sh
make setup
./mirza --help
make test
make install
~/.local/bin/mirza --settings
```

Setup requires network access to fetch the [pinned TinyASR revision](../engine/tinyasr.rev). It places source and models in `.tinyasr/`. Once setup finishes, `make build` rebuilds the engine offline. You can run `./mirza --settings` directly from the checkout.

The installer defaults to `~/.local`. Use `make install PREFIX="/absolute/path"` to change it. Add the prefix's `bin` directory to your PATH. The installed launcher, models and desktop entry work independently of the checkout. To update, run setup and installation again from the new source.

### Nix

With a recent nixpkgs on NIX_PATH, run `nix-build` and then `./result/bin/mirza --settings`. The derivation fetches its own pinned inputs and runs the recording tests. For a declarative setup, use `(import /path/to/Mirza { inherit pkgs; })` in your package list.

## Audio and desktop integration

Microphone access needs PulseAudio or PipeWire with its PulseAudio compatibility service. On a graphical session with D-Bus, open **Audio** and test the input. If the stream stops, run `pactl list short sources` and select a working input with `mirza --source NAME`. A monitor source captures desktop output. A silent stream, a stalled input and unrecognized speech have separate diagnostics.

| Desktop | Global shortcut |
| --- | --- |
| Hyprland | Mirza writes a marked section in the standard Lua or legacy config, saves a backup and reloads the compositor. A reload may clear temporary binds. For read-only or custom configs, use the [manual example](../examples/hyprland.lua). |
| GNOME | Mirza registers a custom shortcut through GSettings. |
| KDE Plasma and other Wayland desktops | The GlobalShortcuts portal may ask for approval or assign another combination. Availability depends on the desktop portal backend. |
| Other X11 sessions | Keybinder 3 listens for the selected shortcut. |

For portal and X11 shortcuts, the listener starts through XDG Autostart without opening the microphone. For manual integration, bind the full path to `mirza --toggle` in your desktop. Assign a second key to `mirza --switch-language` to cycle Persian and English. The suggested main shortcut is `Super+Shift+D`. Avoid registering the same keys twice.

Hyprland's automatic paste checks the active window, but cannot detect a changed tab or input field inside it. Disable automatic paste under **General** or use `--copy-only` if needed. Other desktops use the clipboard. The floating window's position depends on layer-shell support. The tray requires AppIndicator and a compatible host.

## Remove

Disable the saved shortcut and login startup first, then quit Mirza. For a native installation remove only the following Mirza-owned paths under your prefix.

- `bin/mirza` (symlink)
- `lib/mirza/`
- `share/applications/io.github.mirza.desktop`

For the portable build, remove the executable and its runtime cache. Preferences and vocabulary live under `$XDG_CONFIG_HOME/mirza` (default `~/.config/mirza`). Optional history lives under `$XDG_STATE_HOME/mirza` (default `~/.local/state/mirza`). Turning history off keeps existing entries. Use **History** to erase them.
