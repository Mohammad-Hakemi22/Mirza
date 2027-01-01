"""Coordinate the recording socket, microphone, recognizer and optional popup."""

import os
import select
import socket
import subprocess as sp
import sys
import time
from pathlib import Path

from mirza import i18n, preferences
from mirza.desktop.clipboard import active_window, insert, notify
from mirza.i18n import tr
from mirza.paths import DATA
from mirza.speech import audio_input, models
from mirza.speech.engine import command, process
from mirza.speech.output import export
from mirza.speech.segments import SAMPLE_BYTES, Segments
from mirza.speech.transcript import Transcript
from mirza.speech.vocabulary import vocabulary

MIC_TIMEOUT = 4


def open_overlay(args):
    if (
        args.no_overlay
        or args.events
        or args.json
        or not (os.getenv('WAYLAND_DISPLAY') or os.getenv('DISPLAY'))
    ):
        return None
    try:
        from mirza.ui.overlay import Overlay

        return Overlay(args.lang, args.prefs)
    except (ImportError, ValueError, RuntimeError) as error:
        print(f'Mirza: {error}', file=sys.stderr)
        return None


def language_label(code):
    return {'auto': tr('خودکار'), 'fa': tr('فارسی'), 'en': 'English'}[code]


def switch_language(segments, action, detected, options, overlay):
    language = segments.next_language(detected) if action == 'next' else action
    if language == segments.selected:
        return
    try:
        models.require(options, language)
    except RuntimeError as error:
        notify(str(error))
        return
    segments.switch(language)
    if overlay:
        overlay.set_language(language)
    else:
        notify(tr('زبان گفتار به {language} تغییر کرد.').format(language=language_label(language)))


def pump(control, mic, engine, state, overlay, args):
    segments = Segments(args.lang)
    start = last_data = time.monotonic()
    stopping = audible = False
    if not overlay:
        notify(tr('در انتظار صدای میکروفون…'), args.limit * 1000)
    env = models.environment(args.prefs)
    while segments:
        current = segments.current
        cmd = [engine[0], current.language, *engine[2:]]
        with process(cmd, cwd=DATA, env=env, stdin=sp.PIPE, stdout=sp.PIPE) as asr:
            os.set_blocking(asr.stdin.fileno(), False)
            lines = bytearray()
            pending = current.pending
            while True:
                now = time.monotonic()
                action = overlay.tick(state, last_data - start, stopping) if overlay else None
                if action == 'cancel':
                    return False
                if not stopping and (action == 'stop' or now - start >= args.limit):
                    stopping = True
                if stopping and mic.poll() is None:
                    mic.kill()
                if (stopping or len(segments) > 1) and not pending and not asr.stdin.closed:
                    asr.stdin.close()
                readers = [control, asr.stdout]
                if not stopping:
                    readers.append(mic.stdout)
                ready, writable, _ = select.select(
                    readers,
                    [asr.stdin] if len(pending) >= SAMPLE_BYTES else [],
                    [],
                    0 if action else (0.03 if overlay else 0.2),
                )
                if control in ready:
                    action = control.recv(16).decode('ascii', errors='ignore')
                    if action == 'cancel':
                        return False
                    if action == 'stop':
                        stopping = True
                if not stopping and action in ('fa', 'en', 'auto', 'next'):
                    switch_language(segments, action, state.language, args.prefs, overlay)
                if mic.stdout in ready:
                    chunk = os.read(mic.stdout.fileno(), 8192)
                    if not chunk:
                        raise RuntimeError(tr('دریافت صدا قطع شد. ورودی میکروفون را بررسی کن.'))
                    last_data = time.monotonic()
                    segments.feed(chunk)
                    if overlay:
                        overlay.level(chunk)
                    if not audible and any(chunk):
                        audible = True
                        if not overlay:
                            notify(
                                tr('در حال ضبط • ') + language_label(segments.selected),
                                args.limit * 1000,
                            )
                elif not stopping and time.monotonic() - last_data >= MIC_TIMEOUT:
                    raise RuntimeError(
                        tr('دریافت صدا قطع شد. اتصال میکروفون یا ورودی انتخاب‌شده را بررسی کن.')
                    )
                if writable and len(pending) >= SAMPLE_BYTES:
                    size = min(65536, len(pending) // SAMPLE_BYTES * SAMPLE_BYTES)
                    written = os.write(asr.stdin.fileno(), memoryview(pending)[:size])
                    del pending[:written]
                if stopping and len(pending) < SAMPLE_BYTES:
                    pending.clear()
                if asr.stdout in ready:
                    chunk = os.read(asr.stdout.fileno(), 65536)
                    if not chunk:
                        if asr.wait() or not asr.stdin.closed or lines:
                            raise RuntimeError(tr('خطا در پردازش صدا با مدل میرزا.'))
                        break
                    lines.extend(chunk)
                    while (end := lines.find(b'\n')) >= 0:
                        state.accept(lines[:end])
                        del lines[: end + 1]
        segments.finish()
        if segments:
            state.start_segment(segments.current.offset)
    if not segments.captured:
        notify(tr('هیچ داده‌ای از میکروفون نرسید. ورودی صدا را بررسی کن.'))
    elif not audible:
        notify(tr('ورودی کاملاً ساکت بود. اتصال و بی‌صدا نبودن میکروفون را بررسی کن.'))
    elif not state.committed:
        notify(tr('گفتاری تشخیص داده نشد.'))
    return True


def record(control, args):
    terms, aliases = vocabulary()
    engine = command(args, terms)
    window = (
        active_window()
        if args.prefs['paste'] and not (args.json or args.events or args.copy_only)
        else None
    )
    state = Transcript(aliases, args.events)
    recorder = audio_input.command(args.source)
    overlay = open_overlay(args)
    state.terminal = not overlay and not args.json
    try:
        with process(recorder, stdout=sp.PIPE) as mic:
            completed = pump(control, mic, engine, state, overlay, args)
    finally:
        if overlay:
            overlay.close()
        if state.terminal and sys.stderr.isatty() and not args.events:
            print('\r\033[2K', end='', file=sys.stderr)
    if not completed:
        notify(tr('ضبط لغو شد.'))
        if args.events:
            print('{"type":"cancel"}', flush=True)
        return
    text = export(state, args)
    if text and not (args.json or args.events):
        insert(text, window)


def toggle(args):
    path = Path(os.environ['XDG_RUNTIME_DIR']) / 'mirza.sock'
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as control:
        try:
            action = args.switch_language or ('cancel' if args.cancel else 'stop')
            control.sendto(action.encode('ascii'), str(path))
            return
        except ConnectionRefusedError:
            path.unlink(missing_ok=True)
        except FileNotFoundError:
            pass
        if args.switch_language:
            i18n.use(preferences.load()['ui_language'])
            notify(tr('در حال ضبط نیستید.'))
            return
        if args.cancel:
            return
        control.bind(str(path))
        try:
            preferences.configure(args)
            i18n.use(args.prefs['ui_language'])
            record(control, args)
        finally:
            path.unlink(missing_ok=True)
