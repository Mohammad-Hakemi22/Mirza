# Mirza · میرزا

**Offline Persian and English dictation for Linux.** Press a shortcut, speak, and watch the draft update as you talk. Switch languages mid-sentence and keep everything you have already said.

[راهنمای فارسی](docs/README.fa.md) · [Installation](docs/installation.md) · [Contributing](CONTRIBUTING.md) · [Portable build](portable/README.md)

<p align="center">
  <img src="docs/images/settings-quick.png" alt="Mirza transcribing Persian with the Persian language selected">
  <img src="docs/images/settings-quick-en.png" alt="The same popup after switching to English">
</p>

In Persian, *mirzā-benevis* (میرزابنویس) means a scribe. Add a pause and it becomes **«میرزا، بنویس!»** — “Mirza, write!”

## Get started

**Portable Linux x86-64 build** — If you have the executable and its checksum, keep them in a permanent folder and run these commands there.

```sh
sha256sum -c Mirza-x86_64.sha256
chmod +x Mirza-x86_64
./Mirza-x86_64
```

**From source** — Install the [build and desktop dependencies](docs/installation.md), then run these commands from the project root.

```sh
make setup
make install
~/.local/bin/mirza --settings
```

1. Open **Shortcuts**, choose a key combination such as `Super+Shift+D`, and save it. Installation leaves your key bindings alone.
2. Focus a text field and press the shortcut. Use **Auto**, **فارسی** or **EN** on the popup to change the recognizer. The interface language is a separate setting in the window header.
3. Press the shortcut again or select ✓ to finish. Paste with `Ctrl+V`. Hyprland can paste automatically while the original window still has focus. Select × to discard the recording.

<details>
<summary>See the settings panel in English and Persian</summary>

![Appearance settings with a live popup preview](docs/images/settings-appearance-en.png)
![تنظیمات ظاهری میرزا](docs/images/settings-appearance.png)

</details>

## What runs locally

- [TinyASR](https://github.com/dkaraush/tinyasr) streams provisional words and corrects them as new audio arrives. TinyLID chooses Persian or English from the opening speech in Auto mode.
- TinyPar formats the transcript into paragraphs. The Persian model uses a silence detector for pause and end-of-speech hints. Recording continues until you finish, cancel or reach the time limit.
- Add names, alternative spellings and reference text in **Vocabulary**. Check or replace each of the five model files under **Models**.
- Audio stays in memory during dictation. Optional local history is **off by default**. When enabled, it keeps up to 100 final texts in an unencrypted SQLite database. Desktop clipboard managers may retain copied text independently.

## Command line

Use `mirza` after installation, `./mirza` in a built checkout, or the path to the portable executable. Without arguments, the native command toggles recording and the portable executable opens settings.

```sh
mirza --toggle
mirza --switch-language en
mirza --toggle
mirza --file interview.ogg --json
mirza --fa --file meeting.wav --context "Rust, GTK, Wayland" --events
mirza --help
```

`--json` returns final text and word timings in seconds. `--events` streams one JSON object per line. Both modes bypass the clipboard. Use `--timestamps new-file.json` to save a result alongside normal output. [Event semantics and architecture](docs/architecture.md) explain how to handle corrections and language switches.

## Development and license

Read [CONTRIBUTING.md](CONTRIBUTING.md) for the project map, isolated tests and contribution workflow. The desktop app uses Python and GTK 3. A Rust subprocess runs recognition. After setup, both work offline.

Mirza is licensed under [GPL-3.0-or-later](LICENSE). The [TinyASR code and models](https://github.com/dkaraush/tinyasr#license) have their own [additional permission](https://github.com/dkaraush/tinyasr/blob/main/LICENSE-EXCEPTION.md). See the [distribution notes](CONTRIBUTING.md#distribution) before shipping binaries.
