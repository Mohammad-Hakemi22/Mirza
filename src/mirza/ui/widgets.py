"""Common controls shared by the settings pages."""

from mirza import i18n
from mirza.ui.gtk import Gtk


def label(text, name='', align=None):
    if align is None:
        align = 0 if i18n.english() else 1
    item = Gtk.Label(label=text, xalign=align)
    item.set_name(name)
    item.set_line_wrap(True)
    item.set_max_width_chars(52)
    return item


def button(text, name, callback):
    item = Gtk.Button(label=text)
    item.set_name(name)
    item.connect('clicked', callback)
    return item


def box(vertical=True, spacing=0):
    return Gtk.Box(
        orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,
        spacing=spacing,
    )


def icon(name, size=17):
    image = Gtk.Image.new_from_icon_name(name + '-symbolic', Gtk.IconSize.BUTTON)
    image.set_pixel_size(size)
    return image


def card(*rows):
    group = box()
    group.set_name('card')
    for i, row in enumerate(rows):
        if i:
            group.add(Gtk.Separator())
        group.add(row)
    return group


def row(title, control, hint=None):
    line = box(False, 14)
    line.set_name('row')
    control.set_valign(Gtk.Align.CENTER)
    (line.pack_end if i18n.english() else line.pack_start)(control, False, False, 0)
    desc = box(True, 2)
    desc.set_valign(Gtk.Align.CENTER)
    desc.add(label(title))
    if hint:
        desc.add(label(hint, 'detail'))
    (line.pack_start if i18n.english() else line.pack_end)(desc, True, True, 0)
    return line


def selector(options, selected, callback):
    widget = Gtk.ComboBoxText()
    for key, text in options.items():
        widget.append(str(key), text)
    widget.set_active_id(str(selected))
    widget.connect('changed', lambda w: callback(w.get_active_id()))
    return widget
