"""Set paths for the bundled GTK stack before importing any GUI libraries."""

import os
import runpy
import sys
from pathlib import Path

root = Path(os.environ['MIRZA_RUNTIME'])
app = root / 'app'
sys.path.insert(0, str(app / 'src'))
os.environ.pop('PYTHONHOME', None)
os.environ.pop('PYTHONPATH', None)
for key, folder in {
    'GI_TYPELIB_PATH': 'typelibs',
    'GIO_MODULE_DIR': 'gio',
    'GTK_PATH': 'gtk',
    'GDK_PIXBUF_MODULE_FILE': 'loaders.cache',
    'GSETTINGS_SCHEMA_DIR': 'share/glib-2.0/schemas',
    'GTK_IM_MODULE_FILE': 'immodules.cache',
}.items():
    os.environ[key] = str(root / folder)
os.environ.pop('FONTCONFIG_SYSROOT', None)
os.environ['FONTCONFIG_PATH'] = str(root)
os.environ['FONTCONFIG_FILE'] = str(root / 'fonts.conf')
os.environ.pop('GTK_MODULES', None)
os.environ.pop('GIO_EXTRA_MODULES', None)
os.environ['XDG_DATA_DIRS'] = (
    str(root / 'share') + ':' + (os.getenv('XDG_DATA_DIRS') or '/usr/local/share:/usr/share')
)
# Use the same private helpers on every desktop. Hyprland itself supplies hyprctl.
os.environ['PATH'] = str(root / 'bin') + ':' + os.environ.get('PATH', os.defpath)
if __name__ == '__main__':
    if len(sys.argv) == 1:
        sys.argv.append('--settings')
    runpy.run_path(str(app / 'mirza'), run_name='__main__')
