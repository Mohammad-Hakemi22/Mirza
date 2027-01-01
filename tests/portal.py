"""Run under a private session bus and Xvfb from desktops.sh, with a dummy recorder."""

import os
import subprocess as sp
import time
from pathlib import Path

from gi.repository import Gio, GLib

tmp = Path(os.environ['XDG_RUNTIME_DIR'])
exe = tmp / 'My Mirza'
marker = tmp / 'triggered'
assert exe.exists() and (tmp / 'display').is_file()
marker.unlink(missing_ok=True)
(tmp / 'config/mirza/shortcut-portal.json').write_text('{"key":"Ctrl+Alt+K","language":"default"}')
bus = Gio.bus_get_sync(Gio.BusType.SESSION)
iface = 'org.freedesktop.portal.GlobalShortcuts'
path = '/org/freedesktop/portal/desktop'
session = path + '/session/test'
xml = f'''<node><interface name="{iface}">
<method name="CreateSession"><arg type="a{{sv}}" direction="in"/><arg type="o" direction="out"/></method>
<method name="BindShortcuts"><arg type="o" direction="in"/><arg type="a(sa{{sv}})" direction="in"/>
<arg type="s" direction="in"/><arg type="a{{sv}}" direction="in"/><arg type="o" direction="out"/></method>
</interface></node>'''
calls = []


def respond(conn, sender, obj, interface, method, params, invocation):
    calls.append(method)
    request = path + '/request/' + method
    if method == 'CreateSession':
        result = {'session_handle': GLib.Variant('s', session)}
    else:
        sid, shortcuts, _, _ = params.unpack()
        assert sid == session and shortcuts[0][0] == 'toggle'
        assert shortcuts[0][1]['preferred_trigger'] == 'CTRL+ALT+k'
        props = {'trigger_description': GLib.Variant('s', 'Ctrl+Alt+K')}
        result = {'shortcuts': GLib.Variant('a(sa{sv})', [('toggle', props)])}
    invocation.return_value(GLib.Variant('(o)', (request,)))
    conn.emit_signal(
        sender,
        request,
        'org.freedesktop.portal.Request',
        'Response',
        GLib.Variant('(ua{sv})', (0, result)),
    )
    if method == 'BindShortcuts':

        def activate():
            conn.emit_signal(
                sender,
                path,
                iface,
                'Activated',
                GLib.Variant('(osta{sv})', (session, 'toggle', 1, {})),
            )
            return False

        GLib.timeout_add(200, activate)


bus.register_object(path, Gio.DBusNodeInfo.new_for_xml(xml).interfaces[0], respond, None, None)
Gio.bus_own_name_on_connection(
    bus, 'org.freedesktop.portal.Desktop', Gio.BusNameOwnerFlags.NONE, None, None
)
env = dict(os.environ, XDG_CURRENT_DESKTOP='KDE', XDG_SESSION_TYPE='wayland', GDK_BACKEND='x11')
listener = sp.Popen([exe, '--shortcut-service'], env=env)
try:
    end = time.monotonic() + 8
    while time.monotonic() < end and listener.poll() is None and not marker.exists():
        GLib.MainContext.default().iteration(False)
        time.sleep(0.01)
    assert calls == ['CreateSession', 'BindShortcuts'] and marker.exists(), calls
    sp.run([exe, '--cancel'], env=env, check=True)
    time.sleep(0.25)
    print('GlobalShortcuts portal simulation passed')
finally:
    listener.terminate()
    listener.wait()
