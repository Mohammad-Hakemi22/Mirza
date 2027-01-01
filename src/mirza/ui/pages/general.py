from mirza import i18n
from mirza.desktop import shortcuts as sc
from mirza.desktop import startup as login
from mirza.i18n import tr
from mirza.ui.gtk import Gtk
from mirza.ui.widgets import box, card, label, row


class GeneralPage:
    def __init__(self, window, page):
        self.window = window
        self.tray = self.window.switch(
            'tray',
            bool(self.window.app.indicator),
            lambda on: self.window.app.start_tray() if on else self.window.app.stop_tray(),
        )

        def startup(on):
            if on:
                self.window.app.start_tray()
                self.tray.set_active(True)
            login.autostart(on)

        page.add(
            card(
                row(
                    tr('زبان پیش‌فرض گفتار'),
                    self.window.choice(
                        'language', {k: tr(v) for k, v in sc.LANGUAGES.items() if k != 'default'}
                    ),
                    tr('برای استفاده در میان‌بر، زبان آن را روی «پیش‌فرض برنامه» بگذارید.'),
                ),
                row(
                    tr('حداکثر زمان ضبط'),
                    self.window.choice(
                        'limit',
                        {
                            30: tr('۳۰ ثانیه'),
                            60: tr('۱ دقیقه'),
                            180: tr('۳ دقیقه'),
                            300: tr('۵ دقیقه'),
                            600: tr('۱۰ دقیقه'),
                        },
                    ),
                ),
                row(tr('نمایش پنجرهٔ ضبط'), self.window.switch('overlay')),
                row(
                    tr('درج خودکار در Hyprland'),
                    self.window.switch('paste'),
                    tr('در حالت خاموش، متن فقط کپی می‌شود.'),
                ),
            )
        )
        page.add(
            card(
                row(
                    tr('آیکون در سینی سیستم'),
                    self.tray,
                    tr('دسترسی سریع به ضبط و تنظیمات در این نشست'),
                ),
                row(
                    tr('اجرا هنگام ورود'),
                    self.window.switch('startup', login.starts_at_login(), startup),
                    tr('فقط آیکون میرزا اجرا می‌شود. میکروفون خاموش می‌ماند.'),
                ),
            )
        )
        story = box(False, 9)
        story.set_direction(Gtk.TextDirection.LTR if i18n.english() else Gtk.TextDirection.RTL)
        story.set_tooltip_text(tr('«میرزا» در فارسی به معنی منشی یا نویسنده هم هست.'))
        story.add(label(tr('چرا میرزا؟'), 'name-question'))
        explanation = label(
            tr('با یک مکث، «میرزابنویس» شد «میرزا، بنویس!» شما می‌گویید، میرزا می‌نویسد.'), 'detail'
        )
        explanation.set_max_width_chars(80)
        story.pack_start(explanation, True, True, 0)
        page.add(story)
