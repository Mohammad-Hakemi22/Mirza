"""Local preferences shared by the GUI and the short-lived dictation processes."""

import json
from pathlib import Path

from mirza.files import write_file
from mirza.i18n import tr
from mirza.paths import CONFIG

SETTINGS = CONFIG / 'settings.json'

DEFAULTS = {
    'ui_language': 'fa',
    'language': 'auto',
    'limit': 180,
    'overlay': True,
    'paste': True,
    'theme': 'dark',
    'accent': 'mint',
    'opacity': 100,
    'size': 'compact',
    'position': 'bottom',
    'source': '',
    'history': False,
    'paragraphs': True,
    'threads': 4,
    'models': {},
}
CHOICES = {
    'ui_language': ('fa', 'en'),
    'language': ('auto', 'fa', 'en'),
    'theme': ('dark', 'light'),
    'accent': ('mint', 'sky', 'iris', 'rose', 'gold'),
    'size': ('compact', 'medium', 'large'),
    'position': ('bottom', 'bottom-left', 'bottom-right', 'center', 'top', 'top-left', 'top-right'),
    'threads': (1, 2, 4, 8),
    'limit': (30, 60, 180, 300, 600),
}
PALETTE = {
    'mint': ('#72ebcc', '#007761'),
    'sky': ('#77caff', '#005fa3'),
    'iris': ('#bba2ff', '#6541b4'),
    'rose': ('#ff93b3', '#b1215a'),
    'gold': ('#ffc26a', '#985400'),
}


def validated(values):
    if not isinstance(values, dict):
        raise ValueError(tr('ساختار فایل تنظیمات نادرست است.'))
    result = {}
    for name, default in DEFAULTS.items():
        value = values.get(name, default)
        if type(value) is not type(default) or (name in CHOICES and value not in CHOICES[name]):
            raise ValueError(tr('گزینهٔ نامعتبر در تنظیمات میرزا ({name})').format(name=name))
        if name == 'opacity' and not 45 <= value <= 100:
            raise ValueError(tr('شفافیت خارج از محدوده است.'))
        if name == 'models':
            value = {k: v for k, v in value.items() if isinstance(v, str) and Path(v).is_absolute()}
        result[name] = value
    return result


def load():
    return validated(json.loads(SETTINGS.read_text(encoding='utf-8')) if SETTINGS.exists() else {})


def save(values):
    write_file(SETTINGS, json.dumps(validated(values), ensure_ascii=False, indent=2) + '\n')


def configure(args):
    opts = args.prefs = load()
    args.lang = args.lang or opts['language']
    args.no_overlay = args.no_overlay or not opts['overlay']
    if args.source is None:
        args.source = opts['source'] or None
    args.limit = opts['limit']
