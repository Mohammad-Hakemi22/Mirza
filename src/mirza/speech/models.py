"""Local model overrides. Only the engine interprets the binary formats."""

import os
import subprocess as sp
from pathlib import Path

from mirza.i18n import tr
from mirza.paths import DATA, ENGINE

FILES = {
    'fa': ('fa.tzf', 'گفتار فارسی'),
    'en': ('en-ru-uk.tzf', 'گفتار انگلیسی'),
    'lid': ('tinylid.bin', 'تشخیص زبان'),
    'vad': ('silero_vad.onnx', 'تشخیص گفتار و سکوت'),
    'par': ('tinypar.tpar', 'پاراگراف‌بندی'),
}


def location(options, key):
    return Path(options['models'].get(key, DATA / 'models' / FILES[key][0]))


def environment(options):
    env = os.environ.copy()
    for key in FILES:
        env['MIRZA_MODEL_' + key.upper()] = str(location(options, key))
    env['MIRZA_THREADS'] = str(options['threads'])
    env['MIRZA_PARAGRAPHS'] = str(int(options['paragraphs']))
    return env


def check(options, key):
    path = location(options, key)
    if not path.is_file():
        raise ValueError(tr('فایل {name} پیدا نشد.').format(name=path.name))
    result = sp.run(
        [ENGINE, '--check', key],
        cwd=DATA,
        env=environment(options),
        stdin=sp.DEVNULL,
        stdout=sp.DEVNULL,
        stderr=sp.PIPE,
        text=True,
        timeout=25,
    )
    if result.returncode:
        raise ValueError(
            tr('مدل {model} قابل استفاده نیست. {reason}').format(
                model=tr(FILES[key][1]), reason=result.stderr.strip()[:120]
            )
        )


def require(options, language):
    keys = ['vad'] + (['fa', 'en', 'lid'] if language == 'auto' else [language])
    if options['paragraphs']:
        keys.append('par')
    for key in keys:
        if not location(options, key).is_file():
            raise RuntimeError(
                tr(
                    'فایل مدل {model} پیدا نشد. بخش مدل‌ها در mirza --settings را بررسی کنید.'
                ).format(model=tr(FILES[key][1]))
            )
