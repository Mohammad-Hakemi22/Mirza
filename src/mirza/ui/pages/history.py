import sqlite3
import time

from mirza import history
from mirza.desktop import shortcuts as sc
from mirza.i18n import tr
from mirza.ui.gtk import Gdk, Gtk, Pango
from mirza.ui.widgets import box, button, card, icon, label, row


class HistoryPage:
    def __init__(self, window, page):
        self.window = window
        page.add(
            card(
                row(
                    tr('ذخیرهٔ تاریخچه'),
                    self.window.switch('history'),
                    tr('فقط ۱۰۰ متن آخر روی دستگاه می‌ماند. خاموش کردن، متن‌های قبلی را پاک نمی‌کند.'),
                )
            )
        )
        toolbar = box(False, 8)
        self.search = Gtk.SearchEntry(placeholder_text=tr('جست‌وجو در متن‌ها'))
        self.search.connect('search-changed', self.history_list)
        self.clear_history = button(tr('حذف همه'), 'remove', lambda *_: self.erase(None))
        toolbar.add(self.clear_history)
        toolbar.add(button(tr('تازه‌سازی'), 'copy', self.history_list))
        toolbar.pack_end(self.search, True, True, 0)
        page.add(toolbar)
        self.results = box(True, 10)
        page.add(self.results)

    def history_list(self, *_):
        for child in self.results.get_children():
            child.destroy()
        query = self.search.get_text()
        try:
            entries = history.entries(query)
            self.clear_history.set_sensitive(bool(entries or query))
        except (sqlite3.Error, OSError) as e:
            self.window.message(e, True)
            return
        if not entries:
            empty = box(True, 12)
            empty.set_border_width(40)
            empty.add(icon('document-open-recent', 36))
            empty.add(
                label(
                    tr('نتیجه‌ای پیدا نشد.') if query else tr('هنوز متنی ذخیره نشده است.'),
                    'detail',
                    0.5,
                )
            )
            self.results.add(empty)
        for key, created, lang, content in entries:
            section = box(True, 6)
            section.set_border_width(7)
            tools = box(False, 6)
            tools.add(button(tr('کپی'), 'copy', lambda _, t=content: self.copy_text(t)))
            tools.add(button(tr('حذف'), 'copy', lambda _, k=key: self.erase(k)))
            when = time.strftime('%Y/%m/%d    %H:%M', time.localtime(created))
            tools.pack_end(
                label(
                    when
                    + '    •    '
                    + tr('فارسی و انگلیسی' if lang == 'mixed' else sc.LANGUAGES.get(lang, lang)),
                    'detail',
                ),
                False,
                False,
                0,
            )
            section.add(tools)
            text = label(content[:220], align=1 if lang == 'fa' else 0)
            text.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
            text.set_selectable(True)
            section.add(text)
            if len(content) > 220:

                def expand(btn, widget=text, full=content):
                    widget.set_text(full)
                    btn.destroy()

                section.add(button(tr('نمایش کامل'), 'copy', expand))
            self.results.add(card(section))
        self.results.show_all()

    def copy_text(self, text):
        clip = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        clip.set_text(text, -1)
        clip.store()
        self.window.message(tr('متن کپی شد.'))

    def erase(self, key):
        question = (
            tr('تمام متن‌های تاریخچه پاک شوند؟')
            if key is None
            else tr('این متن از تاریخچه پاک شود؟')
        )
        dialog = Gtk.MessageDialog(transient_for=self.window, modal=True, text=question)
        dialog.add_button(tr('انصراف'), Gtk.ResponseType.CANCEL)
        dialog.add_button(tr('حذف'), Gtk.ResponseType.YES)
        answer = dialog.run()
        dialog.destroy()
        if answer == Gtk.ResponseType.YES:
            try:
                history.delete(key)
                self.history_list()
                self.window.message(tr('حذف شد.'))
            except (sqlite3.Error, OSError) as error:
                self.window.message(error, True)
