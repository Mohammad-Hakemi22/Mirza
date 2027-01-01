"""Select GTK versions once, before loading any widgets."""

import subprocess as sp

import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

__all__ = ['Gdk', 'Gio', 'GLib', 'Gtk', 'Pango', 'ERRORS']
ERRORS = (OSError, ValueError, RuntimeError, ImportError, sp.SubprocessError, GLib.Error)
