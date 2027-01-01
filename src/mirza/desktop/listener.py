"""Desktop portal and X11 shortcut listeners for a running GTK application."""

import time
import uuid

import gi
from gi.repository import Gio, GLib

from mirza.desktop import shortcuts as sc
from mirza.i18n import tr

BUS = 'org.freedesktop.portal.Desktop'
PATH = '/org/freedesktop/portal/desktop'
IFACE = 'org.freedesktop.portal.GlobalShortcuts'
V = GLib.Variant


def token():
    return V('s', 'mirza_' + uuid.uuid4().hex)


class Portal:
    def __init__(self, trigger, changed):
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self.session = None
        self.trigger = trigger
        self.changed = changed
        self.bus.signal_subscribe(
            BUS, IFACE, None, PATH, None, Gio.DBusSignalFlags.NONE, self.signal
        )

    def signal(self, bus, sender, path, iface, signal, args):
        session, value, *_ = args.unpack()
        if session != self.session:
            return
        if signal == 'Activated' and value == 'toggle':
            self.trigger()
        elif signal == 'ShortcutsChanged':
            self.changed(self.description(value))

    @staticmethod
    def description(items):
        for name, props in items:
            if name == 'toggle':
                return props.get('trigger_description', '')
        return None

    def request(self, method, signature, *args):
        # Subscribe before calling. A fast portal can answer before the method returns.
        options = {'handle_token': token()}
        if method == 'CreateSession':
            options['session_handle_token'] = token()
        replies = {}
        loop = GLib.MainLoop()

        def response(bus, sender, path, iface, signal, params):
            replies[path] = params.unpack()
            if path == handle:
                loop.quit()

        subscription = self.bus.signal_subscribe(
            BUS,
            'org.freedesktop.portal.Request',
            'Response',
            None,
            None,
            Gio.DBusSignalFlags.NONE,
            response,
        )
        try:
            (handle,) = self.bus.call_sync(
                BUS,
                PATH,
                IFACE,
                method,
                V(signature, (*args, options)),
                GLib.VariantType.new('(o)'),
                Gio.DBusCallFlags.NONE,
                8000,
                None,
            ).unpack()
            timeout = GLib.timeout_source_new_seconds(120)
            timeout.set_callback(lambda *_: loop.quit())
            timeout.attach()
            if handle not in replies:
                loop.run()
            timeout.destroy()
            if handle not in replies:
                self.bus.call(
                    BUS,
                    handle,
                    'org.freedesktop.portal.Request',
                    'Close',
                    None,
                    None,
                    Gio.DBusCallFlags.NONE,
                    2000,
                    None,
                    None,
                )
                raise RuntimeError(tr('زمان تأیید دسکتاپ تمام شد.'))
            code, result = replies[handle]
            if code:
                raise RuntimeError(tr('درخواست میان‌بر لغو شد یا دسکتاپ آن را نپذیرفت.'))
            return result
        finally:
            self.bus.signal_unsubscribe(subscription)

    def close(self, session):
        if session:
            self.bus.call(
                BUS,
                session,
                'org.freedesktop.portal.Session',
                'Close',
                None,
                None,
                Gio.DBusCallFlags.NONE,
                3000,
                None,
                None,
            )

    def bind(self, key):
        new = self.request('CreateSession', '(a{sv})')['session_handle']
        try:
            props = {
                'description': V('s', sc.TAG),
                'preferred_trigger': V('s', sc.accelerator(key, portal=True)),
            }
            result = self.request(
                'BindShortcuts', '(oa(sa{sv})sa{sv})', new, [('toggle', props)], ''
            )
            actual = self.description(result.get('shortcuts', []))
            if actual is None:
                raise RuntimeError(tr('دسکتاپ هیچ میان‌بری ثبت نکرد.'))
        except Exception:
            self.close(new)
            raise
        self.close(self.session)
        self.session = new
        return actual

    def configure(self):
        self.bus.call_sync(
            BUS,
            PATH,
            IFACE,
            'ConfigureShortcuts',
            V('(osa{sv})', (self.session, '', {})),
            None,
            Gio.DBusCallFlags.NONE,
            5000,
            None,
        )


class Listener:
    def __init__(self, app):
        self.app = app
        self.kind = sc.backend()
        self.setting = None
        self.portal = self.keybinder = None
        self.actual = ''
        self.last = 0

    def trigger(self, *_):
        now = time.monotonic()
        if self.setting and now - self.last > 0.45:
            self.last = now
            Gio.Subprocess.new(sc.launch_args(self.setting[1]), Gio.SubprocessFlags.NONE)

    def changed(self, actual):
        self.actual = actual
        self.app.message(tr('کلید ثبت‌شده در دسکتاپ  ') + (actual or tr('تعیین نشده')))

    def apply(self, setting, restore=False):
        if self.kind in ('hyprland', 'gnome'):
            sc.native(self.kind, setting)
            self.setting = setting
            return
        if not setting and not self.setting:
            sc.save(self.kind, None)
            return
        if self.kind == 'portal':
            if not self.portal:
                self.portal = Portal(self.trigger, self.changed)
            if setting:
                self.actual = self.portal.bind(setting[0])
            else:
                self.portal.close(self.portal.session)
                self.portal.session = None
        else:
            if not self.keybinder:
                gi.require_version('Keybinder', '3.0')
                from gi.repository import Keybinder

                Keybinder.init()
                self.keybinder = Keybinder
            old = self.setting and sc.accelerator(self.setting[0])
            new = setting and sc.accelerator(setting[0])
            if new != old:
                if new and not self.keybinder.bind(new, self.trigger):
                    raise RuntimeError(tr('کلید قبلاً استفاده شده یا در دسترس نیست.'))
                if old:
                    self.keybinder.unbind(old)
        if not self.setting and setting:
            self.app.hold()
        if self.setting and not setting:
            self.app.release()
        self.setting = setting
        if not restore:
            sc.save(self.kind, setting)
