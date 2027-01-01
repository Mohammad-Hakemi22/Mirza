# Contributing to Mirza

A useful first change can be a corrected Persian translation, a desktop compatibility fix or a regression test. Issues and pull requests in Persian or English are welcome.

## Run a checkout

Follow the [native dependency list](docs/installation.md). Use the system Python for GTK bindings. From the project root, run the following commands.

```sh
make setup
./mirza --settings
./mirza --file sample.wav --events
```

A checkout uses your normal Mirza preferences. Use the isolated tests below for experiments with shortcuts, audio devices and history. To test changes to Python files, relaunch the app. For engine changes, run `make build`. Re-run setup when the pinned upstream revision changes.

## Where to start

| Area | Entry points |
| --- | --- |
| Commands and live recording | [CLI](src/mirza/cli.py), [recording coordinator](src/mirza/recording.py) |
| Audio, models, vocabulary and transcript state | [Speech package](src/mirza/speech) |
| Shortcut registration, startup and pasting | [Desktop package](src/mirza/desktop) |
| Window, popup and settings pages | [GTK interface](src/mirza/ui), [translations](src/mirza/i18n.py) |
| Native recognition and event encoding | [Rust engine](engine) |
| Native installation and packaging | [Scripts](scripts), [portable build](portable), [Nix](default.nix) |

Read the [recording lifecycle and JSON contract](docs/architecture.md) before changing stream behavior. Keep GTK imports out of file transcription. For new UI strings, check both text directions and preserve format placeholders.

## Test changes

`make help` lists targets. Install Ruff 0.14.10 with `pipx install ruff==0.14.10` and add rustfmt and Clippy with `rustup component add rustfmt clippy` when using rustup. GTK tests use `broadwayd`, `dbus-run-session` and an AppIndicator typelib. On Ubuntu, add `libgtk-3-bin dbus-daemon sound-theme-freedesktop` to the runtime packages. The [Linux workflow](.github/workflows/ci.yml) shows the full CI setup.

```sh
make check
```

- `make lint` checks formatting, imports, Clippy and shell syntax. Format changes with `ruff format .`, `cargo fmt` and `rustfmt --edition 2024 portable/launcher.rs`.
- `make test` exercises the real models with a simulated microphone, clipboard and compositor. The freedesktop speech samples enable extra recognition checks. Set `MIRZA_FA_SAMPLE` to a short Persian recording to test a Persian-to-English switch.
- `make test-ui` visits every page in both languages on a private display and D-Bus session. Set `MIRZA_SCREENSHOTS` to an output directory under `target/` to capture the test windows.
- `make test-install` installs twice in a temporary prefix, checks the desktop entry and transcribes a generated file outside the checkout.

For a quick test of audio boundaries without downloading weights, run `PYTHONPATH=src python3 -B -m unittest discover -s tests -p 'test_segments.py'`.

## Send a change

Explain what the user experiences, how to reproduce it and which checks you ran. For desktop issues, include the distribution, desktop version, Wayland or X11, and whether you used a native or portable build. Use synthetic examples or recordings you have permission to share. Remove transcripts, personal paths and device identifiers from logs and screenshots.

## Distribution

- Use `make portable` and `make test-portable` on Linux x86-64. See the [build notes](portable/README.md) for additional tools. The portable checks include a simulated portal and a minimal bubblewrap environment.
- Keep models, downloaded dependencies, caches and executables out of Git. Publish the executable and checksum as release assets alongside the source for the same revision.
- Provide corresponding source for the covered components you redistribute, including the exact TinyASR code and models, FFmpeg and applicable runtime libraries. A Mirza source archive alone omits these inputs. Preserve the [GPL](LICENSE), TinyASR permission and dependency notices. The [Debian lock file](portable/debian.lock) identifies the packages and the FFmpeg source. Vazirmatn is distributed under the [SIL Open Font License](portable/fonts/OFL.txt).
