"""Small non-focusable GTK preview, driven by the microphone event loop."""

import math
import time
from collections import deque

import gi

from mirza import preferences as prefs
from mirza.i18n import english, tr
from mirza.speech.audio_input import amplitude
from mirza.ui.gtk import Gdk, GLib, Gtk, Pango

gi.require_foreign('cairo')

SIZES = {'compact': (296, 16, 32), 'medium': (352, 18, 36), 'large': (414, 20, 40)}
TEXT_INSET = 9


def style_for(opts):
    light = opts['theme'] == 'light'
    accent = prefs.PALETTE[opts['accent']][int(light)]
    _, font, diameter = SIZES[opts['size']]
    base, end, border, ink, control, on = (
        ('#ffffff', '#ecf1f7', '#b6c5cf', '#132535', '#dbe4ee', '#ffffff')
        if light
        else ('#1b2b32', '#141b25', '#405158', '#f2f7fa', '#2d3c47', '#102128')
    )
    return f"""
#recording {{ background: transparent; }}
#panel {{
  background: linear-gradient(115deg, {base}, {end} 72%);
  border: 1px solid {border}; border-radius: {diameter // 2 + 9}px; padding: 8px;
}}
#panel label {{ font-family: Vazirmatn, sans-serif; color: {ink}; }}
#panel #timer {{ font-family: monospace; font-size: 12px; color: alpha({ink}, .86); }}
#panel #speech-status {{ font-size: 11px; color: {accent}; }}
#panel #languages {{ background: alpha({ink}, .065); border-radius: 14px; padding: 2px; }}
#panel #languages button {{
  background: transparent; border: 0; padding: 1px 6px; min-height: 23px; min-width: 18px;
  border-radius: 12px; box-shadow: none;
}}
#panel #languages label {{ font-size: 12px; font-weight: bold; color: alpha({ink}, .79); }}
#panel #languages button:hover {{ background: alpha({accent}, .17); }}
#panel #languages button.active {{ background: {accent}; }}
#panel #languages button.active label {{ color: {on}; }}
#panel #languages button.detected label {{ color: {accent}; }}
#panel #text {{ font-size: {font}px; }}
#panel button {{ border: none; box-shadow: none; background: {control}; color: {ink};
  border-radius: 50%; padding: 0; min-height: {diameter}px; min-width: {diameter}px; }}
#panel button:hover {{ background: {border}; }}
#panel button#stop {{ background: {accent}; color: {on}; }}
#panel button#stop:hover {{ background: shade({accent}, 1.1); }}
#panel button:disabled {{ opacity: 0.5; }}
""".encode()


def label(name):
    widget = Gtk.Label()
    widget.set_name(name)
    widget.set_single_line_mode(True)
    return widget


def bars(widget, cr, values, color):
    width, height = widget.get_allocated_width(), widget.get_allocated_height()
    step = width / len(values)
    cr.set_line_cap(1)
    cr.set_line_width(min(3.5, step * 0.58))
    for index, value in enumerate(values):
        x = step * (index + 0.5)
        h = max(0.15, value * (height - 5) * 0.5)
        progress = (index + 1) / len(values)
        cr.set_source_rgba(
            color.red, color.green, color.blue, (0.38 + 0.62 * value) * (0.5 + 0.5 * progress)
        )
        cr.move_to(x, height / 2 - h)
        cr.line_to(x, height / 2 + h)
        cr.stroke()


class Overlay:
    def __init__(self, language, options=None, inline=False):
        if not Gtk.init_check([])[0]:
            raise RuntimeError('GTK display unavailable')
        self.action = None
        self.lang = language
        self.history = deque([0.0] * 15, maxlen=15)
        self.last_level = self.status_until = 0
        self.peak = 0.0
        self.pause = self.preview = self.last_word = None
        opts = options or prefs.load()
        self.width = SIZES[opts['size']][0]
        self.accent = prefs.PALETTE[opts['accent']][int(opts['theme'] == 'light')]
        self.win = None
        if not inline:
            self.window(opts['position'])
        screen = Gdk.Screen.get_default()
        style = Gtk.CssProvider()
        style.load_from_data(style_for(opts))
        Gtk.StyleContext.add_provider_for_screen(
            screen, style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 10
        )
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        panel.set_name('panel')
        panel.set_direction(Gtk.TextDirection.LTR)
        self.panel = panel
        panel.set_opacity(opts['opacity'] / 100)
        panel.connect(
            'destroy', lambda *_: Gtk.StyleContext.remove_provider_for_screen(screen, style)
        )
        if self.win:
            self.win.add(panel)
        # Only the control strip is visible until the first words arrive.
        self.text = label('text')
        self.text.set_no_show_all(True)
        self.text.set_single_line_mode(False)
        self.text.set_margin_start(TEXT_INSET)
        self.text.set_margin_end(TEXT_INSET)
        self.text.set_margin_top(3)
        self.text.set_line_wrap(True)
        self.text.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self.text.set_lines(2)
        self.text.set_ellipsize(Pango.EllipsizeMode.START)
        self.text.set_max_width_chars(1)
        panel.add(self.text)

        bottom = Gtk.Box(spacing=7)
        bottom.set_direction(Gtk.TextDirection.LTR)
        bottom.set_size_request(self.width, -1)
        self.wave = Gtk.DrawingArea()
        self.wave.set_size_request(48 + (self.width - 296) // 2, 26)
        color = Gdk.RGBA()
        color.parse(self.accent)
        self.wave.connect('draw', bars, self.history, color)
        self.timer = label('timer')
        self.status = label('speech-status')
        self.level_display = Gtk.Stack()
        self.level_display.set_hhomogeneous(False)
        self.level_display.add_named(self.wave, 'wave')
        self.level_display.add_named(self.status, 'status')
        self.languages = Gtk.Box(spacing=1)
        self.languages.set_name('languages')
        self.languages.set_valign(Gtk.Align.CENTER)
        self.choices = {}
        self.detected = None
        for code, title, name in [
            ('auto', tr('خودکار'), tr('تشخیص خودکار')),
            ('fa', 'FA' if english() else 'فارسی', tr('فارسی')),
            ('en', 'EN', 'English'),
        ]:
            option = Gtk.Button(label=title)
            option.set_can_focus(False)
            option.set_focus_on_click(False)
            option.get_accessible().set_name(name)
            option.set_tooltip_text(name + ' • ' + tr('فقط برای ادامهٔ این ضبط'))
            option.connect('clicked', lambda _, lang=code: self.select(lang))
            self.choices[code] = option
            self.languages.add(option)
        self.set_language(language)
        bottom.pack_start(
            self.button('cancel', 'window-close-symbolic', tr('لغو ضبط')), False, False, 0
        )
        bottom.pack_start(self.level_display, True, True, 0)
        bottom.pack_start(self.timer, False, False, 0)
        bottom.pack_start(self.languages, False, False, 0)
        self.finish = self.button('stop', 'object-select-symbolic', tr('پایان ضبط و تأیید متن'))
        bottom.pack_end(self.finish, False, False, 0)
        panel.add(bottom)
        if self.win:
            self.win.show_all()
        else:
            panel.show_all()

    def window(self, position):
        win = self.win = Gtk.Window(title='Mirza')
        win.set_name('recording')
        win.set_decorated(False)
        win.set_resizable(False)
        win.set_accept_focus(False)
        win.set_focus_on_map(False)
        win.set_skip_taskbar_hint(True)
        win.set_skip_pager_hint(True)
        win.set_keep_above(True)
        win.set_position(Gtk.WindowPosition.CENTER)
        win.connect('delete-event', lambda *_: self.select('cancel'))
        screen = win.get_screen()
        visual = screen.get_rgba_visual()
        if visual:
            win.set_visual(visual)
        positioned = False
        try:
            gi.require_version('GtkLayerShell', '0.1')
            from gi.repository import GtkLayerShell as layer

            if layer.is_supported():
                layer.init_for_window(win)
                layer.set_namespace(win, 'mirza')
                layer.set_layer(win, layer.Layer.OVERLAY)
                layer.set_keyboard_mode(win, layer.KeyboardMode.NONE)
                for side in position.split('-'):
                    if side != 'center':
                        edge = getattr(layer.Edge, side.upper())
                        layer.set_anchor(win, edge, True)
                        layer.set_margin(win, edge, 32)
                positioned = True
        except (ImportError, ValueError):
            pass  # Non-layer-shell desktops use a standard utility window.

        if not positioned and position != 'center':
            win.set_position(Gtk.WindowPosition.NONE)

            def move(widget, allocation):
                if not widget.get_window():
                    return
                monitor = widget.get_display().get_monitor_at_window(widget.get_window())
                if monitor:
                    bounds = monitor.get_workarea()
                    x = (bounds.width - allocation.width) // 2
                    if 'left' in position:
                        x = 32
                    elif 'right' in position:
                        x = bounds.width - allocation.width - 32
                    y = 32 if 'top' in position else bounds.height - allocation.height - 32
                    widget.move(bounds.x + x, bounds.y + y)

            win.connect('size-allocate', move)

    def set_language(self, language, detected=None):
        self.lang = language
        self.detected = detected
        for code, button in self.choices.items():
            style = button.get_style_context()
            style.remove_class('active')
            style.remove_class('detected')
            if code == language:
                style.add_class('active')
            elif language == 'auto' and code == detected:
                style.add_class('detected')

    def select(self, action):
        self.action = action
        return True

    def button(self, action, icon, tooltip):
        button = Gtk.Button()
        button.set_name(action)
        button.set_can_focus(False)
        button.set_tooltip_text(tooltip)
        button.add(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.BUTTON))
        button.connect('clicked', lambda *_: self.select(action))
        return button

    def level(self, data):
        self.peak = max(self.peak, min(1.0, 3 * math.sqrt(amplitude(data))))

    def visible_text(self, fixed, draft):
        # Keep the latest two wrapped lines. Pango indexes the UTF-8 bytes,
        # not the characters of a mixed Persian / English string.
        fixed = fixed.replace('\n', ' ') + (' ' if fixed and draft else '')
        draft = draft.replace('\n', ' ')
        layout = self.text.create_pango_layout(fixed + draft)
        layout.set_width((self.width - 2 * TEXT_INSET) * Pango.SCALE)
        layout.set_wrap(Pango.WrapMode.WORD_CHAR)
        if layout.get_line_count() > 2:
            start = layout.get_line_readonly(layout.get_line_count() - 2).start_index
            skip = len((fixed + draft).encode()[:start].decode())
            fixed, draft = fixed[skip:], draft[max(0, skip - len(fixed)) :]
        return GLib.markup_escape_text(fixed), GLib.markup_escape_text(draft)

    def tick(self, state, elapsed, stopping, dispatch=True):
        now = time.monotonic()
        if now - self.last_level >= 0.045:
            self.history.append(self.peak)
            self.peak = 0.0
            self.last_level = now
            self.wave.queue_draw()
        if state.pause is not self.pause:
            self.pause = state.pause
            self.status_until = now + 1.2 if state.pause else 0
        lang = state.language or self.lang
        if self.lang == 'auto' and self.detected != state.language:
            self.set_language('auto', state.language)
        status = ''
        if stopping:
            self.finish.set_sensitive(False)
            self.languages.set_sensitive(False)
            status = tr('پردازش…')
        elif self.pause and now < self.status_until:
            status = tr('پایان جمله') if self.pause['ended'] else tr('مکث کوتاه')
        if self.status.get_text() != status:
            self.status.set_text(status)
            self.level_display.set_visible_child_name('status' if status else 'wave')
        self.timer.set_text('%02d:%02d' % divmod(int(elapsed), 60))
        if state.words and self.last_word is not state.words[-1]:
            self.last_word = state.words[-1]
            recent = [
                f'{w["start"]:.2f} – {w["end"]:.2f} s    {w["text"]}'
                for w in state.words[-6:]
                if w['text'].strip()
            ]
            self.timer.set_tooltip_text('\n'.join(recent))
        preview = (state.committed[-180:], state.partial[-180:], lang)
        if self.preview != preview:
            self.preview = preview
            fixed, draft = self.visible_text(*preview[:2])
            self.text.set_visible(bool(fixed or draft))
            if fixed or draft:
                self.text.set_xalign(0 if lang == 'en' else 1)
                self.text.set_markup(f'{fixed}<span foreground="{self.accent}">{draft}</span>')
        if dispatch:
            while Gtk.events_pending():
                Gtk.main_iteration_do(False)
        action, self.action = self.action, None
        return action

    def close(self):
        self.win.destroy()
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
