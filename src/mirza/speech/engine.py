"""Run the Rust recognizer or decode a local media file through FFmpeg."""

import subprocess as sp
import sys
from contextlib import contextmanager

from mirza.paths import CONFIG, DATA, ENGINE
from mirza.speech import models
from mirza.speech.output import export
from mirza.speech.transcript import Transcript
from mirza.speech.vocabulary import vocabulary


def command(args, terms):
    if args.timestamps and (args.timestamps.exists() or args.timestamps.is_symlink()):
        raise FileExistsError(f'Timestamp file already exists: {args.timestamps}')
    context = args.context_file
    if context is None and (CONFIG / 'context.txt').is_file():
        context = CONFIG / 'context.txt'
    if context and not context.is_file():
        raise FileNotFoundError(f'Context file not found: {context}')
    models.require(args.prefs, args.lang)
    mode = 'live' if not args.file or args.live or args.events else 'file'
    return [ENGINE, args.lang, mode, args.context, context.resolve() if context else '', *terms]


@contextmanager
def process(cmd, **kwargs):
    child = sp.Popen(cmd, **kwargs)
    try:
        yield child
    finally:
        if child.poll() is None:
            child.kill()
        child.wait()
        for pipe in (child.stdin, child.stdout):
            if pipe:
                pipe.close()


def transcribe_file(args):
    terms, aliases = vocabulary()
    engine = command(args, terms)
    state = Transcript(aliases, args.events)
    state.terminal = args.live and not args.json
    decode = [
        'ffmpeg',
        '-nostdin',
        '-v',
        'error',
        '-protocol_whitelist',
        'file',
        '-i',
        args.file.resolve(),
        '-ar',
        '16000',
        '-ac',
        '1',
        '-f',
        'f32le',
        '-',
    ]
    with process(decode, stdout=sp.PIPE) as decoder:
        with process(
            engine,
            cwd=DATA,
            env=models.environment(args.prefs),
            stdin=decoder.stdout,
            stdout=sp.PIPE,
        ) as asr:
            decoder.stdout.close()
            for line in asr.stdout:
                state.accept(line)
            if asr.wait():
                raise RuntimeError('Speech engine failed')
        if decoder.wait():
            raise RuntimeError('Could not decode audio')
    if state.terminal and sys.stderr.isatty():
        print('\r\033[2K', end='', file=sys.stderr)
    text = export(state, args)
    if not (args.events or args.json):
        print(text)
