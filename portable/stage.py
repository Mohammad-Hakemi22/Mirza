"""Prepare a relocatable private userland, resolving ELF dependencies from Debian only."""

import os
import re
import shutil
import subprocess as sp
from pathlib import Path

project = Path(__file__).resolve().parents[1]
build = project / 'target/portable'
sysroot = build / 'sysroot'
usr = sysroot / 'usr'
lib = usr / 'lib/x86_64-linux-gnu'
stage = build / 'stage'
if stage.exists():
    shutil.rmtree(stage)
stage.mkdir()


def copy(src, dest, execute=False):
    target = stage / dest
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, target)
    target.chmod(0o700 if execute else 0o600)
    return target


def tree(source, dest, pattern='*'):
    for entry in source.rglob(pattern):
        if entry.is_file() and '__pycache__' not in entry.parts and not entry.is_symlink():
            copy(entry, Path(dest) / entry.relative_to(source))


copy(project / 'portable/start.py', 'start.py')
sp.run(
    [
        'python3',
        '-B',
        project / 'scripts/stage_app.py',
        stage / 'app',
        '--engine',
        project / 'portable/helper',
    ],
    check=True,
)
copy(usr / 'bin/python3.11', 'tools/python3.11', True)
tree(usr / 'lib/python3.11', 'lib/python3.11')
for name in ('gi', 'cairo'):
    tree(usr / 'lib/python3/dist-packages' / name, 'packages/' + name)
for name in ('parec', 'pactl', 'notify-send', 'wl-copy', 'xclip', 'ffmpeg', 'mirza-asr'):
    source = {
        'ffmpeg': build / 'ffmpeg/ffmpeg',
        'mirza-asr': project / 'target/release/mirza-asr',
    }.get(name, usr / 'bin' / name)
    copy(source, 'tools/' + name, True)
    if name != 'mirza-asr':
        copy(project / 'portable/helper', 'bin/' + name, True)

for folder in (usr / 'lib', lib):
    tree(folder / 'girepository-1.0', 'typelibs')
copy(lib / 'gio/modules/libdconfsettings.so', 'gio/libdconfsettings.so')
(stage / 'immodules.cache').touch()
schemas = stage / 'share/glib-2.0/schemas'
schemas.mkdir(parents=True)
sp.run(
    ['glib-compile-schemas', '--strict', '--targetdir', schemas, usr / 'share/glib-2.0/schemas'],
    check=True,
)
icons = usr / 'share/icons/Adwaita'
copy(icons / 'index.theme', 'share/icons/Adwaita/index.theme')
tree(icons / 'scalable', 'share/icons/Adwaita/scalable')
for font in ('DejaVuSans.ttf', 'DejaVuSans-Bold.ttf', 'DejaVuSansMono.ttf'):
    copy(usr / 'share/fonts/truetype/dejavu' / font, 'share/fonts/' + font)
tree(project / 'portable/fonts', 'share/fonts', '*.ttf')
tree(project / 'portable/fonts', 'licenses/Vazirmatn', '*.txt')
(stage / 'fonts.conf').write_text("""<fontconfig>
<dir prefix="relative">share/fonts</dir>
<alias><family>sans-serif</family><prefer><family>DejaVu Sans</family></prefer></alias>
<alias><family>monospace</family><prefer><family>DejaVu Sans Mono</family></prefer></alias>
<cachedir prefix="xdg">fontconfig</cachedir>
</fontconfig>""")

pixbuf = lib / 'gdk-pixbuf-2.0'
svg = copy(pixbuf / '2.10.0/loaders/libpixbufloader-svg.so', 'lib/libpixbufloader-svg.so')
# Typelibs import these dynamically, outside the normal DT_NEEDED closure.
required = set(
    """ld-linux-x86-64.so.2 libgtk-3.so.0 libgtk-layer-shell.so.0
libayatana-appindicator3.so.1 libkeybinder-3.0.so.0 libpangocairo-1.0.so.0
libgmodule-2.0.so.0 libcairo-gobject.so.2 libgthread-2.0.so.0 libgcc_s.so.1""".split()
)
locations = (lib, sysroot / 'lib/x86_64-linux-gnu', lib / 'pulseaudio')


def scan(files):
    output = sp.check_output(['objdump', '-p', *files], text=True, env=dict(os.environ, LC_ALL='C'))
    required.update(re.findall(r'^\s*NEEDED\s+(\S+)', output, re.M))


scan([*(stage / 'tools').iterdir(), *stage.rglob('*.so')])
while required:
    name = required.pop()
    if (stage / 'lib' / name).is_file():
        continue
    source = next((p / name for p in locations if (p / name).is_file()), None)
    if not source or not source.resolve().is_relative_to(sysroot):
        raise ValueError('Missing private library ' + name)
    scan([copy(source, 'lib/' + name, name.startswith('ld-linux'))])
loader = [stage / 'lib/ld-linux-x86-64.so.2', '--library-path', stage / 'lib']
index = sp.check_output([*loader, pixbuf / 'gdk-pixbuf-query-loaders', svg], text=True)
if 'image/svg+xml' not in index:
    raise ValueError('Missing SVG decoder')
(stage / 'loaders.in').write_text(index.replace(str(stage), '@RUNTIME@'))
for name in (stage / 'tools').iterdir():
    output = sp.check_output([*loader, '--list', name], text=True)
    for path in re.findall(r'=> (/.*?) \(0x', output):
        if not Path(path).is_relative_to(stage):
            raise ValueError(f'{name} links to host library {path}')

tree(usr / 'share/doc', 'licenses', 'copyright')
tree(usr / 'share/common-licenses', 'licenses/common')
copy(build / 'ffmpeg/COPYING.LGPLv2.1', 'licenses/ffmpeg/COPYING.LGPLv2.1')
copy(project / 'portable/debian.lock', 'licenses/debian.lock')
print('Staged', stage)
