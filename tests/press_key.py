"""Only send Ctrl+Alt+K to the Xvfb server created by desktops.sh."""

import ctypes as c
import os
from pathlib import Path

tmp = Path(os.environ['XDG_RUNTIME_DIR'])
assert os.environ['DISPLAY'] == ':' + (tmp / 'display').read_text().strip()
x = c.CDLL('libX11.so.6')
test = c.CDLL('libXtst.so.6')
x.XOpenDisplay.restype = c.c_void_p
display = c.c_void_p(x.XOpenDisplay(None))
assert display
keys = [x.XKeysymToKeycode(display, x.XStringToKeysym(k)) for k in (b'Control_L', b'Alt_L', b'k')]
for key in keys:
    test.XTestFakeKeyEvent(display, key, 1, 0)
for key in reversed(keys):
    test.XTestFakeKeyEvent(display, key, 0, 0)
x.XSync(display, 0)
x.XCloseDisplay(display)
