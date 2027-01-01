import shlex

from mirza import i18n
from mirza.desktop import shortcuts as sc
from mirza.i18n import tr
from mirza.ui.gtk import ERRORS, Gdk, GLib, Gtk
from mirza.ui.widgets import button, label


class ShortcutPage(Gtk.Box):
    def __init__(self, win, listener, saved):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        self.listener = listener
        self.key, lang = saved or (sc.DEFAULT, 'default')
        self.capturing = False
        self.handlers = [
            win.connect('key-press-event', self.keypress),
            win.connect('focus-out-event', self.cancel_capture),
        ]
        panel = self
        self.keys = button('', 'keys', self.capture)
        self.keys.set_direction(Gtk.TextDirection.LTR)
        self.keys.get_child().set_direction(Gtk.TextDirection.LTR)
        self.keys.set_tooltip_text(tr('برای تغییر، کلیک کنید و ترکیب کلیدها را بزنید'))
        panel.add(self.keys)
        self.caption()
        row = Gtk.Box()
        self.languages = Gtk.ComboBoxText()
        for code, text in sc.LANGUAGES.items():
            self.languages.append(code, tr(text))
        self.languages.set_active_id(lang)
        if i18n.english():
            row.pack_start(label(tr('زبان ضبط')), False, False, 0)
            row.pack_end(self.languages, False, False, 0)
        else:
            row.pack_start(self.languages, False, False, 0)
            row.pack_end(label(tr('زبان ضبط')), False, False, 0)
        panel.add(row)
        panel.add(
            label(tr('زبان این ضبط را از روی نوار ضبط عوض کنید. متن قبلی حفظ می‌شود.'), 'detail')
        )
        self.status = label('', 'status')
        panel.add(self.status)
        self.message(
            tr('برای تغییر میان‌بر روی کلیدها کلیک کنید.')
            if not saved
            else tr('میان‌بر ذخیره‌شده  ') + (listener.actual or self.key)
        )
        actions = Gtk.Box(spacing=10)
        self.remove = button(tr('غیرفعال کردن'), 'remove', lambda *_: self.apply(None))
        self.remove.set_sensitive(bool(saved))
        actions.pack_start(self.remove, False, False, 0)
        self.submit = button(
            tr('ثبت میان‌بر'),
            'apply',
            lambda *_: self.apply((self.key, self.languages.get_active_id())),
        )
        actions.pack_end(self.submit, True, True, 0)
        panel.add(actions)
        extra = Gtk.Box(spacing=7)
        extra.pack_start(button(tr('کپی فرمان'), 'copy', self.copy), False, False, 0)
        self.copy_switch = button(tr('کپی فرمان تغییر زبان'), 'copy', self.copy)
        self.copy_switch.set_tooltip_text(
            tr('برای جابه‌جایی بین فارسی و انگلیسی هنگام ضبط، این فرمان را به میان‌بر دیگری بدهید.')
        )
        extra.pack_start(self.copy_switch, False, False, 0)
        if listener.kind == 'portal':
            extra.pack_end(button(tr('تنظیم در دسکتاپ'), 'copy', self.configure), False, False, 0)
        else:
            extra.pack_end(label(tr('برای تنظیم دستی در دسکتاپ'), 'help'), False, False, 0)
        panel.add(extra)
        self.show_all()

    def message(self, message, error=False):
        self.status.set_name('failure' if error else 'status')
        self.status.set_text(message)

    def caption(self):
        self.keys.set_label('  +  '.join(self.key.split('+')))

    def capture(self, *_):
        if self.capturing:
            self.cancel_capture()
            return
        self.keys.grab_focus()
        self.capturing = True
        self.submit.set_sensitive(False)
        self.keys.set_label('…')
        self.message(tr('ترکیب جدید را بزنید. برای انصراف Esc را بزنید.'))

    def cancel_capture(self, *_):
        if self.capturing:
            self.capturing = False
            self.submit.set_sensitive(True)
            self.caption()
            self.message(tr('انتخاب کلید لغو شد.'))
        return False

    def keypress(self, widget, event):
        if not self.capturing:
            return False
        if event.keyval == Gdk.KEY_Escape:
            self.cancel_capture()
            return True
        if event.is_modifier:
            return True
        mods = [name for name, mask in sc.MODS.items() if event.state & mask]
        if event.state & Gdk.ModifierType.SUPER_MASK and 'Super' not in mods:
            mods.append('Super')
        # Use the first keyboard layout even when the current layout is Persian.
        keymap = Gdk.Keymap.get_for_display(self.get_display())
        ok, keyval, *_ = keymap.translate_keyboard_state(
            event.hardware_keycode, Gdk.ModifierType(0), 0
        )
        try:
            try:
                name = Gdk.keyval_name(keyval) if ok else ''
                self.key = sc.normalize('+'.join(mods + [name or '']))
            except ValueError:
                self.key = sc.normalize('+'.join(mods + [Gdk.keyval_name(event.keyval) or '']))
        except ValueError as error:
            self.message(str(error), True)
            return True
        self.capturing = False
        self.submit.set_sensitive(True)
        self.caption()
        self.message(tr('برای اعمال تغییر، ثبت میان‌بر را بزنید.'))
        return True

    def copy(self, sender):
        self.cancel_capture()
        args = (
            [sc.APP, '--switch-language']
            if sender is self.copy_switch
            else sc.launch_args(self.languages.get_active_id())
        )
        command = shlex.join(args)
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        clipboard.set_text(command, -1)
        clipboard.store()
        self.message(tr('فرمان کپی شد. آن را در میان‌برهای سفارشی دسکتاپ قرار دهید.'))

    def configure(self, *_):
        try:
            if not self.listener.portal or not self.listener.portal.session:
                raise RuntimeError(tr('ابتدا میان‌بر را ثبت کنید.'))
            self.listener.portal.configure()
        except GLib.Error:
            self.message(tr('میان‌بر را در تنظیمات صفحه‌کلید دسکتاپ تغییر دهید.'), True)
        except RuntimeError as error:
            self.message(str(error), True)

    def apply(self, setting):
        self.cancel_capture()
        self.set_sensitive(False)
        try:
            self.listener.apply(setting)
            self.remove.set_sensitive(bool(setting))
            if setting:
                actual = self.listener.actual or self.key
                self.message(tr('میان‌بر ثبت شد  ') + actual)
            else:
                self.message(tr('میان‌بر غیرفعال شد.'))
        except ERRORS as error:
            self.message(str(error) + tr('  ·  می‌توانید فرمان را هم کپی کنید.'), True)
        finally:
            self.set_sensitive(True)
