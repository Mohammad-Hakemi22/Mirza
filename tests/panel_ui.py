"""Exercise all settings pages. Always launch through tests/panel.sh."""

import os
import time
import traceback
from pathlib import Path

if __name__ != '__main__' or os.getenv('GDK_BACKEND') != 'broadway':
    raise SystemExit('Use tests/panel.sh')

from mirza import history
from mirza import preferences as prefs
from mirza.speech import models
from mirza.speech.vocabulary import vocabulary
from mirza.ui.application import Application
from mirza.ui.gtk import Gdk, Gio, GLib, Gtk

# A desktop tray watcher on the private D-Bus session.
bus = Gio.bus_get_sync(Gio.BusType.SESSION)
iface = 'org.kde.StatusNotifierWatcher'
xml = """<node><interface name="org.kde.StatusNotifierWatcher">
<property name="IsStatusNotifierHostRegistered" type="b" access="read"/>
<method name="RegisterStatusNotifierItem"><arg type="s" direction="in"/></method>
</interface></node>"""
registered = []


def register(bus, sender, path, interface, method, args, call):
    registered.append(args.unpack())
    call.return_value(None)


bus.register_object(
    '/StatusNotifierWatcher',
    Gio.DBusNodeInfo.new_for_xml(xml).interfaces[0],
    register,
    lambda *_: GLib.Variant('b', True),
    None,
)
Gio.bus_own_name_on_connection(bus, iface, Gio.BusNameOwnerFlags.NONE, None, None)
app = Application()
done = False


def spin(seconds=0.25):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(0.008)


def shot(win, name):
    spin()
    print('Checked', name, flush=True)
    if os.getenv('MIRZA_SCREENSHOTS'):
        directory = Path(os.environ['MIRZA_SCREENSHOTS'])
        directory.mkdir(parents=True, exist_ok=True)
        w = win.get_window()
        pixels = Gdk.pixbuf_get_from_window(w, 0, 0, w.get_width(), w.get_height())
        pixels.savev(str(directory / f'settings-{name}.png'), 'png', [], [])


def test():
    global done
    try:
        w = app.window
        shot(w, 'general')
        w.widgets['language'].set_active_id('fa')
        w.widgets['paste'].set_active(False)
        spin()
        assert prefs.load()['language'] == 'fa' and prefs.load()['paste'] is False
        w.nav['shortcuts'].clicked()
        shot(w, 'shortcuts')
        assert w.page == 'shortcuts'
        w.shortcuts.copy_switch.clicked()
        assert (
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            .wait_for_text()
            .endswith(' --switch-language')
        )
        w.shortcuts.capture()
        w.nav['general'].clicked()
        assert not w.shortcuts.capturing
        w.general.tray.set_active(True)
        spin()
        assert app.indicator and registered
        w.language_button.clicked()
        spin()
        assert prefs.load()['ui_language'] == 'en' and prefs.load()['language'] == 'fa'
        assert w.heading.get_text() == 'General' and w.side.get_allocation().x < 100
        assert app.tray_items['تاریخچه'].get_label() == 'History'
        for page in w.pages:
            w.navigate(page)
            shot(w, page + '-en')
        w.navigate('words')
        w.words.add_word(True)
        w.words.entries[-1][0].set_text('Draft')
        w.words.context.get_buffer().set_text('Keep this')
        w.language_button.clicked()
        spin()
        assert w.page == 'words' and w.words.edited and w.words.entries[-1][0].get_text() == 'Draft'
        assert w.words.context.get_buffer().get_property('text') == 'Keep this'
        assert w.side.get_allocation().x > 300 and prefs.load()['ui_language'] == 'fa'
        w.words.populate_words(w.words.word_original)
        w.words.context.get_buffer().set_text('')
        w.general.tray.set_active(False)
        spin()
        assert not app.indicator
        w.navigate('appearance')
        shot(w, 'appearance')
        w.appearance.preview.choices['en'].clicked()
        spin()
        assert w.appearance.preview.lang == 'en' and prefs.load()['language'] == 'fa'
        w.appearance.preview.choices['auto'].clicked()
        spin()
        assert w.appearance.preview.lang == 'auto'
        w.appearance.show_preview()
        shot(w.appearance.floating.win, 'quick')
        w.appearance.floating.choices['en'].clicked()
        spin()
        assert w.appearance.floating.lang == 'en' and w.appearance.floating.win.is_visible()
        shot(w.appearance.floating.win, 'quick-en')
        w.appearance.close_preview()
        w.widgets['theme'].set_active_id('light')
        w.appearance.swatches['iris'].clicked()
        w.appearance.opacity.set_value(80)
        w.widgets['size'].set_active_id('large')
        w.widgets['position'].set_active_id('top-right')
        spin()
        assert w.appearance.floating and w.appearance.floating.width == 414
        assert prefs.load()['opacity'] == 80 and w.appearance.floating.accent == '#6541b4'
        shot(w, 'light')
        shot(w.appearance.floating.win, 'popup')
        w.navigate('general')
        assert not w.appearance.floating
        w.widgets['theme'].set_active_id('dark')
        w.appearance.swatches['mint'].clicked()
        w.navigate('audio')
        assert w.audio.sources.get_active_id() == ''
        assert len(w.audio.sources.get_model()) == 3
        w.audio.sources.set_active_id('external')
        w.audio.test_mic.clicked()
        spin()
        assert w.audio.level.get_fraction() > 0.3 and prefs.load()['source'] == 'external'
        shot(w, 'audio')
        proc = w.audio.meter.mic
        w.navigate('general')
        assert not w.audio.meter and proc.poll() is not None
        w.navigate('models')

        def checked():
            for _ in range(350):
                spin(0.07)
                if not w.models.checking:
                    break
            assert not w.models.checking

        w.models.verify({})
        checked()
        shot(w, 'models')
        assert 'پنج' in w.notice.get_text(), w.notice.get_text()
        w.models.replace_model('fa', str(models.location(w.options, 'en')))
        checked()
        assert not prefs.load()['models'] and w.notice.get_name() == 'failure'
        w.models.replace_model('fa', str(models.location(w.options, 'fa')))
        checked()
        assert prefs.load()['models']['fa']
        w.models.replace_model('fa', None)
        checked()
        assert not prefs.load()['models']
        w.navigate('words')
        shot(w, 'words')
        w.words.add_word(True)
        w.words.entries[-1][0].set_text('Mirza')
        w.words.entries[-1][1].set_text('میرزا')
        w.words.context.get_buffer().set_text('سیستم عامل لینوکس')
        assert w.words.save_words()
        assert vocabulary()[1]['میرزا'] == 'Mirza'
        w.navigate('history')
        assert not history.DB.exists()
        w.widgets['history'].set_active(True)
        assert prefs.load()['history']
        history.append('یادداشت جلسه دربارهٔ نسخهٔ جدید میرزا و تاریخ انتشار آن.', 'fa')
        history.append('The new desktop settings are ready.', 'en')
        w.history.history_list()
        shot(w, 'history')
        w.history.search.set_text('میرزا')
        spin(0.4)
        assert len(w.history.results.get_children()) == 1
        w.history.copy_text('کپی')
        assert Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text() == 'کپی'

        def confirm():
            for win in Gtk.Window.list_toplevels():
                if isinstance(win, Gtk.MessageDialog):
                    win.response(Gtk.ResponseType.YES)
                    return False
            return True

        GLib.timeout_add(100, confirm)
        w.history.erase(history.entries()[0][0])
        assert len(history.entries()) == 1
        GLib.timeout_add(100, confirm)
        w.history.erase(None)
        assert len(history.entries()) == 0
        w.widgets['history'].set_active(False)
        assert not prefs.load()['history']
        w.destroy()
        done = True
    except Exception:
        traceback.print_exc()
    app.quit()
    return False


GLib.timeout_add(420, test)
GLib.timeout_add_seconds(60, lambda: app.quit())
app.run(['mirza', 'general'])
assert done
