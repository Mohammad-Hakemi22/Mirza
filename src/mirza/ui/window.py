"""Settings window, navigation and preference bindings."""

from pathlib import Path

from mirza import i18n
from mirza import preferences as prefs
from mirza.desktop import shortcuts as sc
from mirza.i18n import tr
from mirza.ui.gtk import ERRORS, Gio, GLib, Gtk
from mirza.ui.pages.appearance import AppearancePage
from mirza.ui.pages.audio import AudioPage
from mirza.ui.pages.general import GeneralPage
from mirza.ui.pages.history import HistoryPage
from mirza.ui.pages.models import ModelsPage
from mirza.ui.pages.shortcuts import ShortcutPage
from mirza.ui.pages.vocabulary import VocabularyPage
from mirza.ui.widgets import box, button, icon, label, selector

PAGES = {
    'general': ('عمومی', 'preferences-system', 'زبان، اجرای برنامه و رفتار تایپ صوتی'),
    'appearance': ('ظاهر', 'color-select', 'پیش‌نمایش زندهٔ پنجرهٔ ضبط، بدون روشن شدن میکروفون'),
    'audio': ('صدا', 'audio-input-microphone', 'ورودی ضبط را انتخاب کنید و سطح صدا را ببینید.'),
    'shortcuts': (
        'میان‌برها',
        'input-keyboard',
        'یک بار برای شروع ضبط و بار دوم برای پایان و دریافت متن.',
    ),
    'models': ('مدل‌ها', 'computer', 'مدل‌های محلی و تنظیمات پردازش گفتار'),
    'words': ('واژه‌نامه', 'user-bookmarks', 'املای نام‌ها و اصطلاحات تخصصی را به میرزا معرفی کنید.'),
    'history': ('تاریخچه', 'document-open-recent', 'متن‌های نهایی ذخیره‌شده روی این دستگاه'),
}

STYLE = Path(__file__).with_name('settings.css').read_text(encoding='utf-8')


class ControlCenter(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title='Mirza')
        self.app = app
        self.set_name('settings')
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_default_size(830, 620)
        self.options = prefs.load()
        i18n.use(self.options['ui_language'])
        self.set_direction(Gtk.TextDirection.LTR)
        self.style = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(
            self.get_screen(), self.style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        self.restyle()
        header = Gtk.HeaderBar()
        header.set_show_close_button(True)
        header.set_decoration_layout(':close')
        header.pack_start(icon('audio-input-microphone', 19))
        header.pack_start(label('Mirza', 'brand'))
        self.title_label = label('', 'muted')
        header.set_custom_title(self.title_label)
        self.language_button = button('', 'interface', self.switch_interface)
        self.language_button.set_image(icon('web-browser', 15))
        self.language_button.set_always_show_image(True)
        header.pack_end(self.language_button)
        self.set_titlebar(header)
        self.connect('destroy', self.cleanup)
        self.connect('delete-event', lambda *_: self.words.confirm_close())
        self.build()

    def build(self):
        self.widgets, self.nav, self.page = {}, {}, ''
        self.title_label.set_text(tr('تنظیمات'))
        self.language_button.set_label('فارسی' if i18n.english() else 'English')
        self.language_button.set_tooltip_text(tr('زبان رابط کاربری'))
        style = self.get_style_context()
        if i18n.english():
            style.add_class('english')
        else:
            style.remove_class('english')
        body = box(False)
        body.set_direction(Gtk.TextDirection.LTR)
        self.add(body)
        side = box(True, 5)
        side.set_name('sidebar')
        side.set_size_request(194, -1)
        (body.pack_start if i18n.english() else body.pack_end)(side, False, False, 0)
        self.side = side
        for name, (title, symbol, _) in PAGES.items():
            btn = self.nav[name] = Gtk.ToggleButton()
            btn.set_name('nav')
            line = box(False, 12)
            pack = line.pack_start if i18n.english() else line.pack_end
            pack(icon(symbol, 18), False, False, 0)
            pack(label(tr(title)), True, True, 0)
            btn.add(line)
            btn.nav_handler = btn.connect('clicked', lambda w, key=name: self.navigate(key))
            side.add(btn)
        side.pack_end(label(tr('پردازش آفلاین  •  میرزا'), 'detail', 0.5), False, False, 6)
        self.record = button(tr('شروع / پایان ضبط'), 'apply', self.toggle_recording)
        self.record.set_tooltip_text(tr('متن ضبط‌شده از پنل در کلیپ‌بورد قرار می‌گیرد.'))
        side.pack_end(self.record, False, False, 8)
        main = box(True, 12)
        main.set_border_width(26)
        body.pack_start(main, True, True, 0)
        self.heading = label('', 'heading')
        self.subtitle = label('', 'detail')
        main.add(self.heading)
        main.add(self.subtitle)
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(120)
        main.pack_start(self.stack, True, True, 3)
        self.notice = label('', 'status')
        main.add(self.notice)
        self.shortcuts = ShortcutPage(self, self.app.listener, sc.load(self.app.listener.kind))
        self.pages = {}
        for name in PAGES:
            page = box(True, 14)
            self.pages[name] = page
            view = Gtk.ScrolledWindow()
            view.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            view.add(page)
            self.stack.add_named(view, name)
        self.pages['shortcuts'].add(self.shortcuts)
        self.general = GeneralPage(self, self.pages['general'])
        self.appearance = AppearancePage(self, self.pages['appearance'])
        self.audio = AudioPage(self, self.pages['audio'])
        self.models = ModelsPage(self, self.pages['models'])
        self.words = VocabularyPage(self, self.pages['words'])
        self.history = HistoryPage(self, self.pages['history'])
        self.show_all()

    def switch_interface(self, *_):
        language = 'fa' if i18n.english() else 'en'
        if self.models.checking or not self.change('ui_language', language):
            return
        page, query = self.page, self.history.search.get_text()
        key, speech = self.shortcuts.key, self.shortcuts.languages.get_active_id()
        draft = self.words.draft()
        self.audio.stop_meter()
        self.appearance.close_preview()
        GLib.source_remove(self.appearance.preview_timer)
        for handler in self.shortcuts.handlers:
            self.disconnect(handler)
        self.get_child().destroy()
        i18n.use(language)
        for title, item in self.app.tray_items.items():
            item.set_label(tr(title))
        self.build()
        if draft:
            self.words.restore(*draft)
        self.shortcuts.key = key
        self.shortcuts.caption()
        self.shortcuts.languages.set_active_id(speech)
        self.history.search.set_text(query)
        self.navigate(page)

    def toggle_recording(self, *_):
        self.audio.stop_meter()
        self.appearance.close_preview()
        try:
            Gio.Subprocess.new([sc.APP, '--toggle', '--copy-only'], Gio.SubprocessFlags.NONE)
            self.message(tr('متن نهایی در کلیپ‌بورد قرار می‌گیرد.'))
        except ERRORS as error:
            self.message(error, True)

    def restyle(self):
        light = self.options['theme'] == 'light'
        accent = prefs.PALETTE[self.options['accent']][int(light)]
        colors = (
            [
                '#f5f7fa',
                '#edf1f5',
                '#ffffff',
                '#e1e6ed',
                '#152431',
                '#516478',
                '#eff3f7',
                '#dce6ee',
                '#aa3355',
                '#ffffff',
            ]
            if light
            else [
                '#10171f',
                '#151e28',
                '#192430',
                '#2c3a48',
                '#eff6fa',
                '#a6bacb',
                '#223140',
                '#2d4051',
                '#ffaca1',
                '#102128',
            ]
        )
        palette = dict(
            zip('ground side card stroke ink muted control hover bad on'.split(), colors),
            accent=accent,
        )
        css = ''.join(f'@define-color {k} {v};' for k, v in palette.items()) + STYLE
        self.style.load_from_data(css.encode())

    def cleanup(self, *_):
        self.audio.stop_meter()
        GLib.source_remove(self.appearance.preview_timer)
        self.appearance.close_preview()
        Gtk.StyleContext.remove_provider_for_screen(self.get_screen(), self.style)

    def navigate(self, name):
        if self.page == name:
            if name == 'history':
                self.history.history_list()
            if not self.nav[name].get_active():
                self.nav[name].set_active(True)
            return
        self.appearance.close_preview()
        self.audio.stop_meter()
        self.page = name

        if name == 'appearance':
            self.appearance.render_preview()
        self.shortcuts.cancel_capture()
        for key, btn in self.nav.items():
            btn.handler_block(btn.nav_handler)
            btn.set_active(key == name)
            btn.handler_unblock(btn.nav_handler)
        self.heading.set_text(tr(PAGES[name][0]))
        self.subtitle.set_text(tr(PAGES[name][2]))
        self.stack.set_visible_child_name(name)
        self.message('')
        if name == 'audio':
            self.audio.refresh_sources()
        elif name == 'history':
            self.history.history_list()
        elif name == 'words' and self.words.edited:
            self.words.words_changed()

    def message(self, text, error=False):
        self.notice.set_name('failure' if error else 'status')
        self.notice.set_text(str(text))

    def change(self, name, value):
        try:
            updated = dict(self.options, **{name: value})
            prefs.save(updated)
            self.options = updated
            self.message(tr('تغییرات ذخیره شد.'))
            if name in ('theme', 'accent'):
                self.restyle()
            if self.page == 'appearance' and name in (
                'opacity',
                'theme',
                'size',
                'position',
                'accent',
            ):
                if name == 'opacity':
                    self.appearance.preview.panel.set_opacity(value / 100)
                    self.appearance.percent.set_text(f'{value}%')
                else:
                    self.appearance.render_preview()
                if self.appearance.floating or name == 'position':
                    self.appearance.show_preview()
            return True
        except ERRORS as e:
            self.message(e, True)
            return False

    def choice(self, name, options):
        convert = type(self.options[name])
        widget = selector(
            options,
            self.options[name],
            lambda value: self.change(name, convert(value)) if value is not None else None,
        )
        self.widgets[name] = widget
        return widget

    def switch(self, name, value=None, apply=None):
        widget = Gtk.Switch()
        widget.set_active(self.options[name] if value is None else value)

        def update(w, enabled):
            try:
                if apply:
                    apply(enabled)
                    self.message(tr('تغییرات اعمال شد.'))
                    return False
                return not self.change(name, enabled)
            except ERRORS as error:
                self.message(error, True)
                return True

        widget.connect('state-set', update)
        self.widgets[name] = widget
        return widget
