from mirza import i18n
from mirza.files import write_file
from mirza.i18n import tr
from mirza.paths import CONFIG, DEFAULT_VOCABULARY
from mirza.speech.vocabulary import terms_text
from mirza.ui.gtk import ERRORS, Gtk
from mirza.ui.widgets import box, button, icon, label


class VocabularyPage:
    def __init__(self, window, page):
        self.window = window
        self.edited = False
        self.word_path = CONFIG / 'vocabulary.txt'
        self.context_path = CONFIG / 'context.txt'
        default = DEFAULT_VOCABULARY
        self.word_original = (self.word_path if self.word_path.exists() else default).read_text(
            encoding='utf-8'
        )
        self.context_original = (
            self.context_path.read_text(encoding='utf-8') if self.context_path.exists() else ''
        )
        # A text view preserves multi-line reference files.
        self.context = Gtk.TextView()
        self.context.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.context.get_buffer().set_text(self.context_original)
        self.context.get_buffer().connect('changed', self.words_changed)
        actions = box(False, 8)
        actions.pack_start(button(tr('ذخیرهٔ واژه‌نامه'), 'apply', self.save_words), True, True, 0)
        actions.add(
            button(
                tr('بازنشانی'),
                'copy',
                lambda *_: self.populate_words(default.read_text(encoding='utf-8')),
            )
        )
        actions.pack_end(button(tr('افزودن واژه'), 'add', self.add_word), False, False, 0)
        page.add(actions)
        page.add(
            label(tr('املای اصلی را سمت راست بنویسید. شکل‌های جایگزین را با | جدا کنید.'), 'detail')
        )
        self.word_rows = box(True, 6)
        self.word_rows.set_border_width(5)
        self.populate_words(self.word_original)
        view = Gtk.ScrolledWindow()
        view.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        view.set_min_content_height(216)
        view.add(self.word_rows)
        page.pack_start(view, True, True, 0)
        page.add(label(tr('متن مرجع برای تشخیص اصطلاحات (اختیاری)')))
        ref = Gtk.ScrolledWindow()
        ref.set_min_content_height(75)
        ref.add(self.context)
        page.add(ref)
        self.edited = False
        self.window.message('')

    def draft(self):
        """Keep unsaved edits when rebuilding the interface in another language."""
        if not self.edited:
            return None
        buf = self.context.get_buffer()
        entries = [(term.get_text(), aliases.get_text()) for term, aliases in self.entries]
        return entries, buf.get_text(*buf.get_bounds(), True)

    def restore(self, entries, context):
        self.populate_words('')
        for term, aliases in entries:
            self.add_word(None, term, aliases)
        self.context.get_buffer().set_text(context)

    def words_changed(self, *_):
        self.edited = True
        self.window.message(tr('واژه‌نامه تغییر کرده است. برای اعمال تغییرات آن را ذخیره کنید.'))

    def populate_words(self, text):
        for child in self.word_rows.get_children():
            child.destroy()
        self.entries = []
        for line in text.splitlines():
            term, _, aliases = line.partition('|')
            if term.strip():
                self.add_word(None, term, aliases)
        self.words_changed()

    def add_word(self, clicked=None, term='', aliases=''):
        line = box(False, 8)
        main = Gtk.Entry(text=term, placeholder_text=tr('املای اصلی'))
        main.set_width_chars(14)
        extra = Gtk.Entry(text=aliases, placeholder_text=tr('شکل‌های جایگزین'))
        extra.set_width_chars(15)
        extra.set_alignment(0 if i18n.english() else 1)
        for entry in (main, extra):
            entry.connect('changed', self.words_changed)
        pair = (main, extra)
        self.entries.append(pair)

        def remove(*_):
            self.entries.remove(pair)
            line.destroy()
            self.words_changed()

        delete = button('', 'copy', remove)
        delete.set_always_show_image(True)
        delete.set_image(icon('edit-delete'))
        delete.set_tooltip_text(tr('حذف واژه'))
        if i18n.english():
            line.pack_start(main, False, False, 0)
            line.pack_start(extra, True, True, 0)
            line.pack_end(delete, False, False, 0)
        else:
            line.pack_start(delete, False, False, 0)
            line.pack_start(extra, True, True, 0)
            line.pack_end(main, False, False, 0)
        self.word_rows.add(line)
        line.show_all()
        if clicked:
            main.grab_focus()

    def save_words(self, *_):
        try:
            text = terms_text([(main.get_text(), extra.get_text()) for main, extra in self.entries])
            buf = self.context.get_buffer()
            context = buf.get_text(*buf.get_bounds(), True)
            if text != self.word_original:
                write_file(self.word_path, text)
                self.word_original = text
            if context != self.context_original:
                write_file(self.context_path, context)
                self.context_original = context
            self.edited = False
            self.window.message(tr('واژه‌نامه ذخیره شد و از ضبط بعدی استفاده می‌شود.'))
            return True
        except ERRORS as error:
            self.window.message(error, True)
            return False

    def confirm_close(self, *_):
        if not self.edited:
            return False
        dialog = Gtk.MessageDialog(
            transient_for=self.window, modal=True, text=tr('تغییرات واژه‌نامه ذخیره شوند؟')
        )
        dialog.add_button(tr('انصراف'), Gtk.ResponseType.CANCEL)
        dialog.add_button(tr('رد تغییرات'), Gtk.ResponseType.NO)
        dialog.add_button(tr('ذخیره'), Gtk.ResponseType.YES)
        answer = dialog.run()
        dialog.destroy()
        if answer == Gtk.ResponseType.YES:
            self.window.navigate('words')
            return not self.save_words()
        return answer != Gtk.ResponseType.NO
