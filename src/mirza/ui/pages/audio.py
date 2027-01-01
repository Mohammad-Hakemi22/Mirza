import math
import time

from mirza.i18n import tr
from mirza.speech import audio_input
from mirza.ui.gtk import ERRORS, GLib, Gtk, Pango
from mirza.ui.widgets import box, button, card, label, row


class AudioPage:
    def __init__(self, window, page):
        self.window = window
        self.meter = self.meter_timer = None
        self.sources = Gtk.ComboBoxText()
        renderer = self.sources.get_cells()[0]
        renderer.set_property('ellipsize', Pango.EllipsizeMode.END)
        renderer.set_property('max-width-chars', 32)
        self.sources.connect('changed', self.select_source)
        self.source_name = label('', 'detail')
        self.source_name.set_selectable(True)
        self.source_name.set_line_wrap_mode(Pango.WrapMode.CHAR)
        selection = box(True, 10)
        selection.set_border_width(10)
        selection.add(row(tr('ورودی میکروفون'), self.sources))
        selection.add(self.source_name)
        selection.add(button(tr('بازخوانی ورودی‌ها'), 'copy', self.refresh_sources))
        self.level = Gtk.ProgressBar()
        self.level.set_size_request(-1, 14)
        self.reading = label(tr('میکروفون خاموش است.'), 'detail')
        self.test_mic = button(tr('شروع تست صدا'), 'apply', self.toggle_meter)
        test = box(True, 14)
        test.set_border_width(12)
        test.add(label(tr('تست سطح صدا')))
        test.add(self.level)
        test.add(self.reading)
        test.add(self.test_mic)
        page.add(card(selection))
        page.add(card(test))
        page.add(
            label(tr('تست پس از ۱۰ ثانیه متوقف می‌شود. صدا ذخیره یا به متن تبدیل نمی‌شود.'), 'detail')
        )

    def refresh_sources(self, *_):
        self.stop_meter()
        self.sources.remove_all()
        self.sources.append('', tr('پیش‌فرض سیستم'))
        saved = self.window.options['source']
        try:
            devices = audio_input.sources()
            if not devices:
                self.window.message(
                    tr('ورودی میکروفون پیدا نشد. در تنظیمات صدا نمایهٔ ورودی و خروجی را فعال کنید.'),
                    True,
                )
            else:
                self.window.message('')
        except ERRORS:
            devices = {}
            self.window.message(
                tr('فهرست ورودی‌ها در دسترس نیست. وضعیت PipeWire یا PulseAudio را بررسی کنید.'), True
            )
        if saved and saved not in devices:
            devices[saved] = tr('ورودی قبلی (قطع شده)')
        for key, title in devices.items():
            self.sources.append(key, title)
        self.sources.set_active_id(saved)

    def select_source(self, widget):
        source = widget.get_active_id()
        if source is None:
            return
        self.stop_meter()
        if source != self.window.options['source']:
            self.window.change('source', source)
        self.source_name.set_text(
            source or tr('با تغییر میکروفون پیش‌فرض سیستم، ورودی میرزا هم تغییر می‌کند.')
        )

    def stop_meter(self, message=None):
        if self.meter:
            GLib.source_remove(self.meter_timer)
            self.meter.close()
            self.meter = None
            self.level.set_fraction(0)
            self.reading.set_text(message or tr('میکروفون خاموش است.'))
            self.test_mic.set_label(tr('شروع تست صدا'))

    def toggle_meter(self, *_):
        if self.meter:
            self.stop_meter()
            return
        try:
            self.meter = audio_input.Meter(self.window.options['source'])
        except ERRORS as error:
            self.window.message(error, True)
            return
        self.test_mic.set_label(tr('توقف تست'))
        self.reading.set_text(tr('در انتظار صدا…'))
        self.meter_timer = GLib.timeout_add(60, self.measure)

    def measure(self):
        try:
            level = self.meter.read()
            remaining = 10 - int(time.monotonic() - self.meter.started)
            if remaining <= 0:
                self.stop_meter(tr('تست تمام شد. میکروفون خاموش است.'))
                return False
            if level is not None:
                db = 20 * math.log10(max(level, 0.00001))
                self.level.set_fraction(max(0, min(1, (db + 60) / 60)))
                self.reading.set_text(
                    tr('{db:.0f} dBFS    •    {remaining} ثانیه تا پایان').format(
                        db=db, remaining=remaining
                    )
                )
            return True
        except ERRORS as error:
            self.stop_meter(str(error))
            return False
