import threading
from pathlib import Path

from mirza import preferences as prefs
from mirza.i18n import tr
from mirza.speech import models
from mirza.ui.gtk import ERRORS, GLib, Gtk, Pango
from mirza.ui.widgets import box, button, card, label, row


class ModelsPage:
    def __init__(self, window, page):
        self.window = window
        self.checking = False
        self.model_rows = box()
        page.add(self.model_rows)
        self.refresh_models()
        actions = box(False, 10)
        actions.pack_start(
            button(tr('بازگردانی مدل‌های اصلی'), 'copy', lambda *_: self.verify({})), False, False, 0
        )
        actions.pack_end(
            button(
                tr('بررسی سلامت مدل‌ها'),
                'apply',
                lambda *_: self.verify(self.window.options['models']),
            ),
            True,
            True,
            0,
        )
        page.add(actions)
        settings = box(False, 18)
        settings.pack_start(
            row(
                tr('رشته‌های پردازش'),
                self.window.choice('threads', {i: str(i) for i in prefs.CHOICES['threads']}),
            ),
            True,
            True,
            0,
        )
        settings.pack_end(row(tr('پاراگراف‌بندی'), self.window.switch('paragraphs')), True, True, 0)
        page.add(card(settings))

    def refresh_models(self):
        for widget in self.model_rows.get_children():
            widget.destroy()
        rows = []
        for key, (_, title) in models.FILES.items():
            path = models.location(self.window.options, key)
            controls = box(False, 8)
            controls.add(button(tr('انتخاب فایل'), 'copy', lambda _, k=key: self.pick_model(k)))
            if key in self.window.options['models']:
                controls.add(
                    button(tr('اصلی'), 'copy', lambda _, k=key: self.replace_model(k, None))
                )
            size = f'{path.stat().st_size / 1048576:.1f} MB' if path.is_file() else tr('موجود نیست')
            file = label(path.name, 'detail')
            file.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
            file.set_max_width_chars(20)
            file.set_tooltip_text(str(path))
            controls.add(file)
            controls.add(label(size, 'detail'))
            rows.append(row(tr(title), controls))
        self.model_rows.add(card(*rows))
        self.model_rows.show_all()

    def pick_model(self, key):
        chooser = Gtk.FileChooserNative.new(
            tr('انتخاب مدل محلی'),
            self.window,
            Gtk.FileChooserAction.OPEN,
            tr('بررسی و انتخاب'),
            tr('لغو'),
        )
        filter_ = Gtk.FileFilter()
        filter_.add_pattern('*' + Path(models.FILES[key][0]).suffix)
        chooser.add_filter(filter_)
        if chooser.run() == Gtk.ResponseType.ACCEPT:
            self.replace_model(key, chooser.get_filename())
        chooser.destroy()

    def replace_model(self, key, path):
        changed = self.window.options['models'].copy()
        if path:
            changed[key] = path
        else:
            changed.pop(key, None)
        self.verify(changed, [key])

    def verify(self, values, keys=None):
        if self.checking:
            return
        self.checking = True
        self.window.language_button.set_sensitive(False)
        self.window.pages['models'].set_sensitive(False)
        self.window.message(tr('در حال بارگذاری و بررسی مدل‌ها…'))
        options = dict(self.window.options, models=values)

        def complete(error):
            self.checking = False
            if self.window.app.window is not self.window:
                return
            self.window.language_button.set_sensitive(True)
            self.window.pages['models'].set_sensitive(True)
            if error:
                self.window.message(error, True)
            elif values == self.window.options['models'] or self.window.change('models', values):
                self.refresh_models()
                self.window.message(
                    tr('مدل با موفقیت بارگذاری شد.')
                    if keys
                    else tr('هر پنج مدل با موفقیت بارگذاری شدند.')
                )

        def worker():
            try:
                for key in keys or models.FILES:
                    models.check(options, key)
                GLib.idle_add(complete, None)
            except ERRORS as error:
                GLib.idle_add(complete, str(error))

        threading.Thread(target=worker, daemon=True).start()
