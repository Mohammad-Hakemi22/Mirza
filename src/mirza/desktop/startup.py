"""Start the tray at login using the selected desktop's startup mechanism."""

import json
import shlex

from mirza.desktop import shortcuts as sc
from mirza.files import write_file
from mirza.i18n import tr
from mirza.paths import CONFIG

AUTOSTART = CONFIG.parent / 'autostart/mirza-flow.desktop'


def autostart(enabled):
    # Standalone Hyprland need not run XDG Autostart. Use its own startup event.
    if sc.backend() != 'hyprland':
        if enabled:
            write_file(AUTOSTART, sc.desktop_entry(sc.APP, tray=True))
        else:
            AUTOSTART.unlink(missing_ok=True)
        return
    path = hypr_config()
    before = path.read_text(encoding='utf-8')
    lua = path.suffix == '.lua'
    marker = '--' if lua else '#'
    before_clean = sc.without_block(
        before, f'{marker} BEGIN Mirza Flow tray', f'{marker} END Mirza Flow tray'
    )
    start, end = (f'{marker} {word} Mirza tray' for word in ('BEGIN', 'END'))
    after = sc.without_block(before_clean, start, end)
    if enabled:
        cmd = shlex.join([sc.APP, '--tray'])
        line = (
            (
                'hl.on("hyprland.start", function() hl.exec_cmd('
                + json.dumps(cmd, ensure_ascii=False)
                + ') end)'
            )
            if lua
            else 'exec-once = ' + cmd
        )
        after = after.rstrip('\n') + f'\n{start}\n{line}\n{end}\n'
    if before == after:
        return
    if sc.hyprctl('configerrors'):
        raise RuntimeError(tr('ابتدا خطاهای تنظیمات Hyprland را برطرف کنید.'))
    backup = CONFIG / ('before-tray-' + path.name)
    if not backup.exists():
        write_file(backup, before)
    write_file(path, after)
    try:
        sc.hyprctl('reload')
        if sc.hyprctl('configerrors'):
            raise RuntimeError(tr('ثبت اجرای خودکار انجام نشد.'))
    except Exception:
        if path.read_text(encoding='utf-8') == after:
            write_file(path, before)
            sc.hyprctl('reload')
        raise


def hypr_config():
    folder = CONFIG.parent / 'hypr'
    lua = folder / 'hyprland.lua'
    return lua if lua.exists() else folder / 'hyprland.conf'


def starts_at_login():
    if sc.backend() != 'hyprland':
        return AUTOSTART.exists()
    path = hypr_config()
    text = path.read_text(encoding='utf-8') if path.is_file() else ''
    return 'BEGIN Mirza tray' in text or 'BEGIN Mirza Flow tray' in text
