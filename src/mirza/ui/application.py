"""Single-instance GTK application and system tray."""

import gi

from mirza import i18n
from mirza.desktop import shortcuts as sc
from mirza.desktop.listener import Listener
from mirza.i18n import tr
from mirza.ui.gtk import ERRORS, Gio, GLib, Gtk
from mirza.ui.window import ControlCenter


class Application(Gtk.Application):
    def __init__(self):
        super().__init__(
            application_id='io.github.mirza', flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE
        )
        from mirza import preferences

        i18n.use(preferences.load()['ui_language'])
        self.tray_items = {}
        self.listener = Listener(self)
        self.initialized = False

        self.window = self.indicator = None

    def message(self, message, error=False):
        if self.window:
            self.window.shortcuts.message(message, error)
        elif error:
            Gio.Subprocess.new(['notify-send', 'Mirza', message], Gio.SubprocessFlags.NONE)

    def open(self, page):
        if not self.window:
            self.window = ControlCenter(self)
            self.window.connect('destroy', lambda *_: setattr(self, 'window', None))
        self.window.navigate(page)
        self.window.present()

    def start_tray(self):
        if self.indicator:
            return
        try:
            gi.require_version('AyatanaAppIndicator3', '0.1')
            from gi.repository import AyatanaAppIndicator3 as indicator
        except (ImportError, ValueError):
            gi.require_version('AppIndicator3', '0.1')
            from gi.repository import AppIndicator3 as indicator
        menu = Gtk.Menu()

        def add(title, callback):
            item = Gtk.MenuItem(label=tr(title))
            self.tray_items[title] = item
            item.connect('activate', lambda *_: callback())
            menu.append(item)

        add(
            'شروع یا پایان ضبط',
            lambda: Gio.Subprocess.new(sc.launch_args('default'), Gio.SubprocessFlags.NONE),
        )
        add(
            'تغییر زبان گفتار',
            lambda: Gio.Subprocess.new([sc.APP, '--switch-language'], Gio.SubprocessFlags.NONE),
        )
        add('لغو ضبط', lambda: Gio.Subprocess.new([sc.APP, '--cancel'], Gio.SubprocessFlags.NONE))
        menu.append(Gtk.SeparatorMenuItem())
        add('تنظیمات میرزا', lambda: self.open('general'))
        add('تاریخچه', lambda: self.open('history'))
        add('بستن آیکون', self.stop_tray)
        menu.show_all()
        self.indicator = indicator.Indicator.new(
            'mirza', 'audio-input-microphone', indicator.IndicatorCategory.APPLICATION_STATUS
        )
        self.indicator.set_menu(menu)
        self.indicator.set_status(indicator.IndicatorStatus.ACTIVE)
        self.indicator_api = indicator
        self.hold()

    def stop_tray(self):
        if self.indicator:
            self.indicator.set_status(self.indicator_api.IndicatorStatus.PASSIVE)
            self.indicator = None
            self.tray_items.clear()
            self.release()
        if self.window:
            self.window.general.tray.set_active(False)

    def do_command_line(self, command):
        mode = command.get_arguments()[-1]
        saved = sc.load(self.listener.kind)
        if mode == 'tray':
            try:
                self.start_tray()
                if self.window:
                    self.window.general.tray.set_active(True)
            except ERRORS as error:
                self.message(str(error), True)
                return 1
        elif mode != 'listen':
            self.open(mode)
        if not self.initialized and saved and self.listener.kind in ('x11', 'portal'):
            self.initialized = True
            try:
                self.listener.apply(saved, restore=True)
                if self.listener.actual:
                    self.listener.changed(self.listener.actual)
            except ERRORS as error:
                self.message(str(error), True)
                return 1
        self.initialized = True
        return 0


def run(mode='general'):
    if mode == 'listen' and (sc.backend() in ('gnome', 'hyprland') or not sc.load(sc.backend())):
        return 0
    if not Gtk.init_check([])[0]:
        raise RuntimeError(tr('نمایشگر GTK در دسترس نیست.'))
    GLib.set_application_name('Mirza')
    return Application().run([sc.APP, mode])
