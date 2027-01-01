"""Command line entry point. Load GTK only for graphical commands."""

import argparse
import subprocess as sp
import sys
from pathlib import Path

from mirza import preferences
from mirza.desktop.clipboard import notify
from mirza.i18n import tr
from mirza.paths import ENGINE
from mirza.recording import toggle
from mirza.speech.engine import transcribe_file


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description='Mirza • offline Persian and English dictation.')
    lang = parser.add_mutually_exclusive_group()
    for code, help_text in [
        ('auto', 'detect Persian or English once (initial default)'),
        ('fa', 'Persian with English terms'),
        ('en', 'English'),
    ]:
        lang.add_argument(
            '--' + code, dest='lang', action='store_const', const=code, help=help_text
        )
    parser.set_defaults(lang=None)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        '--switch-language',
        nargs='?',
        choices=('next', 'fa', 'en', 'auto'),
        const='next',
        help='switch language during dictation, keeping earlier text (default: toggle Persian/English)',
    )
    group.add_argument('--toggle', action='store_true', help='start or finish dictation')
    group.add_argument(
        '--settings',
        dest='ui_mode',
        action='store_const',
        const='general',
        help='open Mirza settings',
    )
    group.add_argument(
        '--tray',
        dest='ui_mode',
        action='store_const',
        const='tray',
        help='start the tray without recording',
    )
    group.add_argument(
        '--shortcuts',
        dest='ui_mode',
        action='store_const',
        const='shortcuts',
        help='open global shortcut settings',
    )
    group.add_argument(
        '--set-shortcut', metavar='KEYS', help='bind a global shortcut on Hyprland or GNOME'
    )
    group.add_argument(
        '--remove-shortcut',
        action='store_true',
        help='remove the native Hyprland or GNOME shortcut',
    )
    group.add_argument(
        '--shortcut-service',
        dest='ui_mode',
        action='store_const',
        const='listen',
        help=argparse.SUPPRESS,
    )
    group.add_argument(
        '--file', type=Path, help='transcribe a local file without recording or pasting'
    )
    group.add_argument('--cancel', action='store_true', help='discard the current recording')
    parser.add_argument(
        '--source', help='record from this source name instead of the system default'
    )
    parser.add_argument(
        '--live', action='store_true', help='use the live decoder for a file (always on for mic)'
    )
    parser.add_argument(
        '--copy-only', action='store_true', help='copy text without sending a paste shortcut'
    )
    parser.add_argument('--no-overlay', action='store_true', help='disable the floating preview')
    parser.add_argument('--context', default='', help='topic or technical names for this session')
    parser.add_argument(
        '--context-file', type=Path, help='UTF-8 reference text for context biasing'
    )
    parser.add_argument(
        '--timestamps', type=Path, metavar='PATH', help='write final JSON to a new file'
    )
    output = parser.add_mutually_exclusive_group()
    output.add_argument(
        '--json', action='store_true', help='print final JSON with timed words, no paste'
    )
    output.add_argument(
        '--events',
        action='store_true',
        help='stream JSON lines including live corrections, no paste',
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if not ENGINE.is_file():
        sys.exit('Run make setup first')
    try:
        if args.ui_mode:
            from mirza.ui.application import run

            sys.exit(run(args.ui_mode))
        elif args.set_shortcut is not None or args.remove_shortcut:
            from mirza.desktop import shortcuts as sc

            setting = (
                None
                if args.remove_shortcut
                else (sc.normalize(args.set_shortcut), args.lang or 'default')
            )
            sc.native(sc.backend(), setting)
            print('Mirza', sc.backend(), setting or 'off')
        elif args.file:
            preferences.configure(args)
            transcribe_file(args)
        else:
            toggle(args)
    except (OSError, RuntimeError, sp.SubprocessError, KeyError, ValueError, ImportError) as error:
        print(f'Mirza: {error}', file=sys.stderr)
        if not args.file:
            notify(
                str(error)
                if isinstance(error, RuntimeError)
                else tr('خطا در اجرای میرزا؛ خروجی ترمینال را بررسی کنید.'),
                5000,
            )
        sys.exit(1)
