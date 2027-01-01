"""Desktop shortcut registration. No microphone or keyboard listener on native desktops."""

import json
import os
import re
import shlex
import subprocess as sp
import time

from mirza.files import write_file
from mirza.i18n import tr
from mirza.paths import CONFIG, ROOT

APP = os.environ.get('MIRZA_EXECUTABLE') or str(ROOT / 'mirza')
DEFAULT = 'Super+Shift+D'
LANGUAGES = {'default': 'پیش‌فرض برنامه', 'auto': 'تشخیص خودکار', 'fa': 'فارسی', 'en': 'English'}
MODS = {'Super': 64, 'Ctrl': 4, 'Alt': 8, 'Shift': 1}
SPECIAL = {
    'space': 'Space',
    'return': 'Return',
    'enter': 'Return',
    'tab': 'Tab',
    'backspace': 'BackSpace',
    'delete': 'Delete',
    'insert': 'Insert',
    'home': 'Home',
    'end': 'End',
    'up': 'Up',
    'down': 'Down',
    'left': 'Left',
    'right': 'Right',
}
TAG = 'Mirza - Toggle dictation'
OLD_TAG = 'Mirza Flow - Toggle dictation'
AUTOSTART = CONFIG.parent / 'autostart' / 'mirza-flow-shortcut.desktop'


def launch_args(lang):
    return [APP, '--toggle'] if lang == 'default' else [APP, '--' + lang]


def normalize(value):
    *mods, key = [part.strip().title() for part in value.split('+')]
    mods = [{'Meta': 'Super', 'Control': 'Ctrl', 'Win': 'Super'}.get(m, m) for m in mods]
    if not mods or not set(mods) <= MODS.keys() or len(set(mods)) != len(mods) or mods == ['Shift']:
        raise ValueError(tr('حداقل یکی از کلیدهای Super، Ctrl یا Alt را نگه دارید.'))
    key = SPECIAL.get(key.lower(), key.upper())
    if not re.fullmatch(r'[A-Z0-9]|F(?:[1-9]|1[0-9]|2[0-4])', key) and key not in SPECIAL.values():
        raise ValueError(tr('یک حرف، عدد، کلید تابع یا Space انتخاب کنید.'))
    return '+'.join([m for m in MODS if m in mods] + [key])


def keysym(key):
    return key.lower() if len(key) == 1 or key == 'Space' else key


def accelerator(key, portal=False):
    *mods, key = normalize(key).split('+')
    if portal:
        return '+'.join(['LOGO' if m == 'Super' else m.upper() for m in mods] + [keysym(key)])
    return ''.join('<' + ('Control' if m == 'Ctrl' else m) + '>' for m in mods) + keysym(key)


def backend():
    desktops = os.getenv('XDG_CURRENT_DESKTOP', '').lower().split(':')
    if os.getenv('HYPRLAND_INSTANCE_SIGNATURE') or 'hyprland' in desktops:
        return 'hyprland'
    if 'gnome' in desktops:
        return 'gnome'
    if os.getenv('WAYLAND_DISPLAY') or os.getenv('XDG_SESSION_TYPE') == 'wayland':
        return 'portal'
    return 'x11'


def load(kind):
    path = CONFIG / f'shortcut-{kind}.json'
    if path.exists():
        setting = json.loads(path.read_text(encoding='utf-8'))
        if setting['language'] not in LANGUAGES:
            raise ValueError(tr('زبان میان‌بر نامعتبر است.'))
        return normalize(setting['key']), setting['language']
    return None


def save(kind, setting):
    path = CONFIG / f'shortcut-{kind}.json'
    if setting:
        key, lang = setting
        write_file(path, json.dumps(dict(key=key, language=lang)) + '\n')
    else:
        path.unlink(missing_ok=True)
    if kind in ('portal', 'x11'):
        if load('portal') or load('x11'):
            write_file(AUTOSTART, desktop_entry(APP, service=True))
        else:
            AUTOSTART.unlink(missing_ok=True)


def desktop_entry(executable, service=False, tray=False):
    # Desktop Entry Exec has its own quoting and field-code rules.
    escaped = re.sub(r'(["`$\\])', r'\\\1', executable).replace('\\', '\\\\').replace('%', '%%')
    mode = '--shortcut-service' if service else ('--tray' if tray else '--settings')
    return f"""[Desktop Entry]
Type=Application
Name=Mirza
Name[fa]=میرزا
Comment=Offline voice typing and settings
Exec="{escaped}" {mode}
Icon=audio-input-microphone
Categories=Utility;Accessibility;
Terminal=false
"""


def without_block(text, start, end):
    if start in text or end in text:
        if text.count(start) != 1 or text.count(end) != 1 or text.index(start) > text.index(end):
            raise ValueError(tr('بخش میان‌بر میرزا در فایل تنظیمات ناقص است.'))
        text = re.sub(
            r'(?ms)^' + re.escape(start) + r'\n.*?^' + re.escape(end) + r'(?:\n|$)', '', text
        )
        if start in text:
            raise ValueError(tr('بخش میان‌بر میرزا را بررسی کنید.'))
    return text


def hypr_block(text, setting, lua=True):
    marker = '--' if lua else '#'
    text = without_block(
        text, f'{marker} BEGIN Mirza Flow shortcut', f'{marker} END Mirza Flow shortcut'
    )
    start = f'{marker} BEGIN Mirza shortcut'
    end = f'{marker} END Mirza shortcut'
    text = without_block(text, start, end)
    if not setting:
        return text
    key, lang = setting
    *mods, key = normalize(key).split('+')
    command = shlex.join(launch_args(lang))
    if lua:
        combo = ' + '.join([m.upper() for m in mods] + [keysym(key)])
        line = (
            f'hl.bind("{combo}", hl.dsp.exec_cmd({json.dumps(command, ensure_ascii=False)}), '
            f'{{ release = true, description = "{TAG}" }})'
        )
    else:
        if any(c in command for c in '#$\n,'):
            raise ValueError(tr('مسیر برنامه با فایل hyprland.conf سازگار نیست.'))
        line = f'bindrd = {" ".join(mods).upper()}, {keysym(key)}, {TAG}, exec, {command}'
    return text + ('' if text.endswith('\n') else '\n') + f'{start}\n{line}\n{end}\n'


def hyprctl(*args):
    result = sp.run(['hyprctl', *args], capture_output=True, text=True, timeout=5)
    if result.returncode:
        raise RuntimeError(
            result.stderr.strip() or result.stdout.strip() or tr('Hyprland در دسترس نیست.')
        )
    return result.stdout.strip()


def matches(binding, key):
    *mods, key = key.split('+')
    return (
        binding['modmask'] == sum(MODS[m] for m in mods)
        and binding['key'].lower() == key.lower()
        and not binding.get('submap')
    )


def hyprland(setting):
    folder = CONFIG.parent / 'hypr'
    path = folder / 'hyprland.lua'
    if not path.is_file():
        path = folder / 'hyprland.conf'
    if not path.is_file():
        raise RuntimeError(tr('فایل تنظیمات پیش‌فرض Hyprland پیدا نشد.'))
    if hyprctl('configerrors'):
        raise RuntimeError(tr('ابتدا خطاهای تنظیمات Hyprland را برطرف کنید.'))
    binds = json.loads(hyprctl('-j', 'binds'))
    if setting and any(
        matches(b, setting[0]) and b.get('description') not in (TAG, OLD_TAG) for b in binds
    ):
        raise RuntimeError(tr('این میان‌بر قبلاً در Hyprland استفاده شده است.'))
    before = path.read_text(encoding='utf-8')
    after = hypr_block(before, setting, path.suffix == '.lua')
    if before == after and not setting:
        return
    backup = CONFIG / ('before-shortcuts-' + path.name)
    if not backup.exists():
        write_file(backup, before)
    write_file(path, after)
    try:
        hyprctl('reload')
        for _ in range(20):
            time.sleep(0.1)
            active = [
                b
                for b in json.loads(hyprctl('-j', 'binds'))
                if b.get('description') in (TAG, OLD_TAG)
            ]
            if (not active and not setting) or (
                setting and len(active) == 1 and matches(active[0], setting[0])
            ):
                if not hyprctl('configerrors'):
                    return
        raise RuntimeError(tr('Hyprland تغییر را نپذیرفت. تنظیمات قبلی بازیابی شد.'))
    except Exception:
        if path.read_text(encoding='utf-8') == after:
            write_file(path, before)
            hyprctl('reload')
        raise


def gnome(setting):
    from gi.repository import Gio

    schema = 'org.gnome.settings-daemon.plugins.media-keys'
    store = Gio.SettingsSchemaSource.get_default()
    custom = schema + '.custom-keybinding'
    if not store or not all(store.lookup(name, True) for name in (schema, custom)):
        raise RuntimeError(tr('تنظیمات کلیدهای GNOME در دسترس نیست.'))
    base = Gio.Settings.new(schema)
    entry = '/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/mirza-flow/'
    item = Gio.Settings.new_with_path(custom, entry)
    paths = base.get_strv('custom-keybindings')
    if item.get_string('name') not in ('', TAG, OLD_TAG):
        raise RuntimeError(tr('این مسیر میان‌بر قبلاً استفاده شده است.'))
    if setting:
        key, lang = setting
        binding = accelerator(key)
        for path in paths:
            if (
                path != entry
                and Gio.Settings.new_with_path(custom, path).get_string('binding') == binding
            ):
                raise RuntimeError(tr('این میان‌بر قبلاً استفاده شده است.'))
        item.delay()
        for field, value in [
            ('name', TAG),
            ('command', shlex.join(launch_args(lang))),
            ('binding', binding),
        ]:
            if not item.set_string(field, value):
                item.revert()
                raise RuntimeError(tr('GNOME اجازهٔ ثبت میان‌بر را نداد.'))
        item.apply()
        if entry not in paths:
            paths.append(entry)
    else:
        paths = [path for path in paths if path != entry]
    if not base.set_strv('custom-keybindings', paths):
        raise RuntimeError(tr('فهرست میان‌برهای GNOME فقط خواندنی است.'))
    if not setting:
        for field in ('name', 'command', 'binding'):
            item.reset(field)
    Gio.Settings.sync()


def native(kind, setting):
    if kind not in ('hyprland', 'gnome'):
        raise RuntimeError(tr('برای تأیید دسکتاپ از mirza --shortcuts استفاده کنید.'))
    (hyprland if kind == 'hyprland' else gnome)(setting)
    save(kind, setting)
