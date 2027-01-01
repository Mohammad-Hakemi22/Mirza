# How Mirza transcribes speech

The small [launcher](../mirza) resolves its own location, so a symlink, a checkout and an installation use the same Python package. The [CLI](../src/mirza/cli.py) dispatches commands. Only graphical commands and the optional recording preview load GTK.

```mermaid
flowchart LR
    Shortcut[Desktop shortcut] --> CLI[Mirza CLI]
    CLI --> Session[Recording session]
    Mic[parec] --> Session
    Session -->|PCM| Engine[Rust and TinyASR]
    CLI --> File[FFmpeg]
    File -->|PCM| Engine
    Engine -->|JSON lines| State[Transcript]
    State --> Preview[Live preview]
    State --> Output[Final output]
    Output --> History[Optional SQLite history]
    Output --> Text[Clipboard or stdout]
```

## Recording lifecycle

[recording.py](../src/mirza/recording.py) owns the microphone and a datagram socket at `$XDG_RUNTIME_DIR/mirza.sock`. A second invocation sends a stop, cancel or language command. A switch with no active recording leaves the microphone closed.

The [segment queue](../src/mirza/speech/segments.py) separates audio capture from model changes. Each segment has a recognizer language, a starting sample offset and pending audio. While the first recognizer finishes, the microphone continues feeding the last segment. Only complete samples cross the pipe. A language change at a partial sample moves those bytes into the next segment. Unstarted empty segments can be replaced by a subsequent switch.

The [engine](../engine/main.rs) accepts mono 16 kHz, little-endian f32 PCM on stdin. In automatic mode, it buffers the opening audio for TinyLID and replays it to the selected recognizer. File mode uses full-context transcription. Live mode processes 40 ms frames. The Persian model at this revision uses Silero VAD for pause hints at about 480 ms and 1.6 s of quiet.

## Event contract

The Rust process flushes newline-delimited JSON. [Transcript](../src/mirza/speech/transcript.py) translates segment-relative times to a single recording timeline. The public `mirza --events` stream includes the following events.

| Type | How to consume it |
| --- | --- |
| `language` | Start a segment with the selected language and optional detection confidence. |
| `partial` | Replace the entire provisional suffix with the new words. |
| `commit` | Append words to committed text and clear the suffix. |
| `replace` | Replace the whole committed word list with the formatted result, including prior segments. |
| `eou` | Show a pause or end-of-utterance hint. A VAD hint has a null probability. |
| `final` | Use the completed text and timestamps. A session containing words from both languages reports `mixed`. |
| `cancel` | Discard the draft. No final result is written. Previously streamed data remains with the consumer. |

Each word has `text`, `start`, `end` and `join`. Times are in seconds. A true `join` suppresses the space before a token. Vocabulary corrections can merge several tokens into one spelling, so use the final `text` for display and the original `words` for alignment.

## Process boundaries

- The GTK application manages settings, the tray and any session-bound shortcut listener. Each [settings page](../src/mirza/ui/pages) owns its controls. The window coordinates navigation and shared preferences.
- [Preferences](../src/mirza/preferences.py) are validated on load and save. The next recording reads a fresh snapshot. History rechecks consent at completion. Vocabulary and reference text have separate files.
- [Desktop integration](../src/mirza/desktop) handles registration, startup and clipboard delivery. The recognizer has no desktop dependencies.
- [The staging script](../scripts/stage_app.py) assembles the same package, assets, license texts and models for both installers. The portable build substitutes a helper to run the engine through its private dynamic loader.
