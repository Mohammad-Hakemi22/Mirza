"""Isolate shortcut registration from the user's active desktop."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mirza.desktop import shortcuts as sc


def binding(mask=65, key='D', tag=sc.TAG):
    return dict(modmask=mask, key=key, submap='', description=tag)


class ShortcutTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.config = self.root / 'hypr/hyprland.lua'
        self.config.parent.mkdir()
        self.content = '-- existing\nhl.bind("SUPER + F", test)\n'
        self.config.write_text(self.content)
        self.paths = patch.multiple(
            sc, CONFIG=self.root / 'mirza', AUTOSTART=self.root / 'auto/shortcut.desktop'
        )
        self.paths.start()
        self.addCleanup(self.paths.stop)

    def test_formats(self):
        self.assertEqual(sc.normalize(' shift + Win + d '), 'Super+Shift+D')
        self.assertEqual(sc.accelerator('Ctrl+Alt+Space'), '<Control><Alt>space')
        self.assertEqual(sc.accelerator(sc.DEFAULT, True), 'LOGO+SHIFT+d')
        for key in ('D', 'Shift+D', 'Super+Ctrl', 'Ctrl+Ctrl+A', 'Alt+x; echo bad', 'Alt+F27'):
            with self.assertRaises(ValueError):
                sc.normalize(key)

    def test_select_desktop(self):
        for desktop, display, expected in [
            ('Hyprland', 'wayland-1', 'hyprland'),
            ('ubuntu:GNOME', '', 'gnome'),
            ('KDE', 'wayland-1', 'portal'),
            ('KDE', '', 'x11'),
            ('XFCE', '', 'x11'),
        ]:
            with patch.dict(
                os.environ, {'XDG_CURRENT_DESKTOP': desktop, 'WAYLAND_DISPLAY': display}, clear=True
            ):
                self.assertEqual(sc.backend(), expected)

    def test_change_and_remove(self):
        for lua in (True, False):
            before = self.content if lua else 'monitor=,preferred,auto,1\n'
            text = sc.hypr_block(before, (sc.DEFAULT, 'auto'), lua)
            self.assertEqual(sc.hypr_block(text, (sc.DEFAULT, 'auto'), lua), text)
            changed = sc.hypr_block(text, ('Ctrl+Alt+Space', 'fa'), lua)
            self.assertIn('--fa', changed)
            self.assertNotIn('--auto', changed)
            inherited = sc.hypr_block(text, (sc.DEFAULT, 'default'), lua)
            self.assertIn(sc.APP, inherited)
            self.assertNotIn('--auto', inherited)
            self.assertNotIn('--default', inherited)
            self.assertEqual(changed.count(sc.TAG), 1)
            self.assertEqual(sc.hypr_block(changed, None, lua), before)
        with self.assertRaises(ValueError):
            sc.hypr_block('-- BEGIN Mirza Flow shortcut\n', None)

    def test_legacy_shortcut(self):
        old = sc.hypr_block(self.content, (sc.DEFAULT, 'auto')).replace('Mirza ', 'Mirza Flow ')
        updated = sc.hypr_block(old, (sc.DEFAULT, 'default'))
        self.assertEqual(updated.count('hl.bind('), 2)
        self.assertIn('--toggle', updated)
        self.assertNotIn('Mirza Flow', updated)
        self.assertEqual(sc.hypr_block(old, None), self.content)
        self.assertIn('Name=Mirza\n', sc.desktop_entry(sc.APP))

    def test_conflict_preserved(self):
        with patch.object(sc, 'hyprctl', side_effect=['', json.dumps([binding(tag='Other')])]):
            with self.assertRaises(RuntimeError):
                sc.native('hyprland', (sc.DEFAULT, 'auto'))
        self.assertEqual(self.config.read_text(), self.content)
        self.assertIsNone(sc.load('hyprland'))

    def test_verify_or_rollback(self):
        for success in (False, True):

            def ctl(*args):
                if args[-1] == 'binds':
                    return json.dumps(
                        [binding()] if sc.TAG in self.config.read_text() and success else []
                    )
                return ''

            with patch.object(sc, 'hyprctl', ctl), patch.object(sc.time, 'sleep'):
                if not success:
                    with self.assertRaises(RuntimeError):
                        sc.native('hyprland', (sc.DEFAULT, 'auto'))
                    self.assertEqual(self.config.read_text(), self.content)
                else:
                    sc.native('hyprland', (sc.DEFAULT, 'auto'))
                    self.assertEqual(sc.load('hyprland'), (sc.DEFAULT, 'auto'))
                    sc.native('hyprland', None)
                    self.assertIsNone(sc.load('hyprland'))
                    self.assertEqual(self.config.read_text(), self.content)
                self.assertEqual(
                    (sc.CONFIG / 'before-shortcuts-hyprland.lua').read_text(), self.content
                )

    def test_autostart(self):
        sc.save('portal', ('Ctrl+Alt+D', 'en'))
        self.assertIn('--shortcut-service', sc.AUTOSTART.read_text())
        sc.save('x11', ('Super+Space', 'fa'))
        sc.save('portal', None)
        self.assertTrue(sc.AUTOSTART.exists())
        sc.save('x11', None)
        self.assertFalse(sc.AUTOSTART.exists())


if __name__ == '__main__':
    unittest.main()
