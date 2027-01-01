"""Desktop notifications, clipboard delivery and focus-checked Hyprland paste."""

import json
import os
import re
import shutil
import subprocess as sp
import sys

from mirza.i18n import tr


def notify(message, timeout=2500):
    try:
        sp.run(
            ['notify-send', '-a', 'Mirza', '-r', '61423', '-t', str(timeout), tr('میرزا'), message],
            check=True,
            timeout=3,
        )
    except (OSError, sp.SubprocessError):
        print(message, file=sys.stderr)


def active_window():
    if os.getenv('HYPRLAND_INSTANCE_SIGNATURE') and shutil.which('hyprctl'):
        try:
            return json.loads(sp.check_output(['hyprctl', '-j', 'activewindow'])).get('address')
        except (sp.CalledProcessError, ValueError):
            return None


def insert(text, window):
    if os.getenv('WAYLAND_DISPLAY'):
        copy = ['wl-copy', '--type', 'text/plain;charset=utf-8']
    elif os.getenv('DISPLAY'):
        copy = ['xclip', '-selection', 'clipboard']
    else:
        print(text)
        return
    sp.run(copy, input=text.encode(), check=True)
    if not window:
        notify(tr('متن کپی شد. با Ctrl+V بچسبان.'))
        return
    if not re.fullmatch('0x[0-9a-fA-F]+', window) or active_window() != window:
        notify(tr('پنجره عوض شد؛ متن فقط کپی شد.'))
        return
    # Check focus again inside the compositor so a late focus change cannot redirect paste.
    script = f'''local w = hl.get_active_window()
        if w and w.address == "{window}" then
            hl.dispatch(hl.dsp.send_shortcut({{mods="CTRL", key="V", window=w}}))
        end'''
    if sp.run(['hyprctl', 'eval', script], stdout=sp.DEVNULL).returncode:
        notify(tr('متن کپی شد. با Ctrl+V بچسبان.'))
        return
    notify(tr('متن در کلیپ‌بورد قرار گرفت.'))
