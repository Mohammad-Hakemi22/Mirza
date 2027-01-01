import math

from mirza import preferences as prefs
from mirza.i18n import tr
from mirza.ui.gtk import GLib, Gtk
from mirza.ui.widgets import box, button, card, icon, label, row


class AppearancePage:
    def __init__(self, window, page):
        self.window = window
        self.mock = box()
        self.mock.set_name('preview')
        self.mock.set_size_request(-1, 124)
        page.add(self.mock)
        self.preview = self.floating = None
        self.frame = 0
        self.preview_timer = GLib.timeout_add(70, self.animate)
        colors = box(False, 8)
        self.swatches = {}
        for name, pair in prefs.PALETTE.items():
            swatch = button('', name, lambda _, c=name: self.window.change('accent', c))
            swatch.set_tooltip_text(
                {
                    'mint': tr('نعنایی'),
                    'iris': tr('بنفش'),
                    'rose': tr('صورتی'),
                    'gold': tr('طلایی'),
                    'sky': tr('آبی'),
                }[name]
            )
            css = Gtk.CssProvider()
            css.load_from_data(
                f'#settings button#{name} {{ background: {pair[0]}; border: none; border-radius: 50%; padding: 0; min-width: 26px; min-height: 26px; }}'.encode()
            )
            swatch.get_style_context().add_provider(
                css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 5
            )
            colors.add(swatch)
            self.swatches[name] = swatch
        self.opacity = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 45, 100, 1)
        self.opacity.set_value(self.window.options['opacity'])
        self.opacity.set_draw_value(False)
        self.opacity.set_size_request(160, -1)
        self.percent = label('')
        slider = box(False, 8)
        slider.add(self.opacity)
        slider.add(self.percent)
        self.opacity.connect(
            'value-changed', lambda w: self.window.change('opacity', int(w.get_value()))
        )
        positions = {
            'bottom': tr('پایین وسط'),
            'bottom-left': tr('پایین چپ'),
            'bottom-right': tr('پایین راست'),
            'center': tr('وسط صفحه'),
            'top': tr('بالا وسط'),
            'top-left': tr('بالا چپ'),
            'top-right': tr('بالا راست'),
        }
        first = box(False, 12)
        first.pack_start(
            row(
                tr('اندازه'),
                self.window.choice(
                    'size', {'compact': tr('جمع‌وجور'), 'medium': tr('متوسط'), 'large': tr('بزرگ')}
                ),
            ),
            True,
            True,
            0,
        )
        first.pack_end(
            row(tr('تم'), self.window.choice('theme', {'dark': tr('تیره'), 'light': tr('روشن')})),
            True,
            True,
            0,
        )
        page.add(
            card(
                first,
                row(tr('رنگ اصلی'), colors),
                row(tr('شفافیت پنجره'), slider),
                row(tr('جای پنجره'), self.window.choice('position', positions)),
            )
        )
        page.add(button(tr('پیش‌نمایش روی صفحه'), 'apply', self.show_preview))

    def render_preview(self):
        from mirza.ui.overlay import Overlay

        for name, btn in self.swatches.items():
            selected = self.window.options['accent'] == name
            btn.set_always_show_image(True)
            btn.set_image(icon('object-select', 15) if selected else None)
        self.percent.set_text(f'{self.window.options["opacity"]}%')
        if self.preview:
            self.preview.panel.destroy()
        self.preview = Overlay(self.window.options['ui_language'], self.window.options, inline=True)
        self.preview.panel.set_halign(Gtk.Align.CENTER)
        self.preview.panel.set_valign(Gtk.Align.CENTER)
        self.mock.pack_start(self.preview.panel, True, True, 0)
        self.preview.history.extend(abs(math.sin(i * 0.37) * math.cos(i * 0.73)) for i in range(21))
        self.animate()

    def close_preview(self):
        if self.floating:
            self.floating.win.destroy()
            self.floating = None

    def show_preview(self, *_):
        from mirza.ui.overlay import Overlay

        self.close_preview()
        self.floating = Overlay(self.window.options['ui_language'], self.window.options)
        self.until = GLib.get_monotonic_time() + 5000000
        self.animate()

    def animate(self):
        if self.window.page != 'appearance' or not self.preview:
            return True
        from types import SimpleNamespace

        self.frame += 1
        for item in (self.preview, self.floating):
            if item:
                item.peak = abs(math.sin(self.frame * 0.37) * math.cos(self.frame * 0.73))
                language = item.lang if item.lang != 'auto' else self.window.options['ui_language']
                fixed, draft = (
                    ('Hello,', 'can you hear me?')
                    if language == 'en'
                    else ('سلام،', 'صدای من رو داری؟')
                )
                state = SimpleNamespace(
                    language=language, words=[], pause=None, committed=fixed, partial=draft
                )
                action = item.tick(state, 12, False, dispatch=False)
                if action in item.choices:
                    item.set_language(action)
                    self.until = GLib.get_monotonic_time() + 5000000
                    continue
                if item is self.floating and (action or GLib.get_monotonic_time() >= self.until):
                    self.close_preview()
        return True
