import ast
import json
import tempfile
import unittest
from pathlib import Path
from string import Formatter
from types import SimpleNamespace
from unittest.mock import patch

from mirza import preferences as prefs
from mirza.desktop import startup
from mirza.files import write_file
from mirza.speech.output import export
from mirza.speech.vocabulary import terms_text


class SettingsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.config = self.root / 'mirza'
        paths = patch.multiple(
            startup, CONFIG=self.config, AUTOSTART=self.root / 'autostart/mirza-flow.desktop'
        )
        settings = patch.object(prefs, 'SETTINGS', self.config / 'settings.json')
        settings.start()
        self.addCleanup(settings.stop)
        paths.start()
        self.addCleanup(paths.stop)

    def test_interface_language(self):
        from mirza import i18n

        self.addCleanup(i18n.use, 'fa')
        write_file(prefs.SETTINGS, '{"language":"en"}')
        self.assertEqual(prefs.load()['ui_language'], 'fa')
        prefs.save(dict(prefs.load(), language='auto', ui_language='en'))
        i18n.use(prefs.load()['ui_language'])
        self.assertEqual(i18n.tr('تنظیمات'), 'Settings')
        self.assertEqual(prefs.load()['language'], 'auto')
        with self.assertRaises(ValueError):
            prefs.save({'ui_language': 'auto'})

    def test_general(self):
        self.assertEqual(prefs.load()['language'], 'auto')
        prefs.save(dict(language='fa', limit=300, paste=False, overlay=False, source='mic'))
        for lang, source, expected in [(None, None, ('fa', 'mic')), ('en', 'aux', ('en', 'aux'))]:
            args = SimpleNamespace(lang=lang, source=source, no_overlay=False)
            prefs.configure(args)
            self.assertEqual((args.lang, args.source), expected)
            self.assertEqual(args.limit, 300)
            self.assertTrue(args.no_overlay)
            self.assertFalse(args.prefs['paste'])
        with self.assertRaises(ValueError):
            prefs.save({'limit': 0})
        self.assertEqual(prefs.load()['limit'], 300)

    def test_autostart(self):
        with patch.object(startup.sc, 'backend', return_value='gnome'):
            startup.autostart(True)
            self.assertIn('--tray', startup.AUTOSTART.read_text())
            startup.autostart(False)
            self.assertFalse(startup.starts_at_login())
        path = self.root / 'hypr/hyprland.lua'
        path.parent.mkdir()
        path.write_text('-- existing\n')
        with (
            patch.object(startup.sc, 'backend', return_value='hyprland'),
            patch.object(startup.sc, 'hyprctl', return_value=''),
        ):
            startup.autostart(True)
            startup.autostart(True)
            self.assertTrue(startup.starts_at_login())
            self.assertEqual(path.read_text().count('--tray'), 1)
            startup.autostart(False)
            self.assertEqual(path.read_text(), '-- existing\n')

    def test_model_switch(self):
        import subprocess

        from mirza.paths import DATA, ENGINE
        from mirza.speech import models

        opts = prefs.load()
        opts.update(paragraphs=False, threads=2)
        opts['models']['fa'] = str(models.location(opts, 'en'))
        with self.assertRaises(ValueError):
            models.check(opts, 'fa')
        opts['models'] = {'par': str(self.root / 'missing.tpar')}
        models.require(opts, 'en')
        result = subprocess.run(
            [ENGINE, 'en', 'file'],
            cwd=DATA,
            input=bytes(64000),
            env=models.environment(opts),
            capture_output=True,
            check=True,
        )
        self.assertEqual(json.loads(result.stdout)['language'], 'en')
        opts['paragraphs'] = True
        with self.assertRaises(RuntimeError):
            models.require(opts, 'en')

    def test_vocabulary(self):
        from mirza.speech.transcript import Transcript
        from mirza.speech.vocabulary import vocabulary

        text = terms_text([('Mirza', ' میرزا |ميرزا '), ('Rust', '')])
        write_file(self.config / 'vocabulary.txt', text)
        with patch('mirza.speech.vocabulary.CONFIG', self.config):
            terms, aliases = vocabulary()
        state = Transcript(aliases)
        state.language = 'fa'
        self.assertEqual(terms, ['Mirza', 'Rust'])
        self.assertEqual(state.correct('این میرزا است'), 'این Mirza است')
        with self.assertRaises(ValueError):
            terms_text([('one', 'یک'), ('two', 'یک')])
        self.assertEqual(terms_text([]), '')

    def test_private_history(self):
        from mirza import history
        from mirza.speech.transcript import Transcript

        args = SimpleNamespace(timestamps=None, json=False, events=False, prefs=prefs.load())
        state = Transcript({})
        state.language = 'fa'
        state.accept('{"type":"commit","words":[{"text":"اول","join":false}]}')
        with (
            patch.object(history, 'DB', self.root / 'private/history.db'),
            patch.object(history, 'KEEP', 2),
        ):
            self.assertEqual(export(state, args), 'اول')
            self.assertEqual(history.entries(), [])
            self.assertFalse(history.DB.exists())
            args.prefs['history'] = True
            prefs.save(args.prefs)
            export(state, args)
            self.assertEqual(history.DB.stat().st_mode & 0o777, 0o600)
            history.append('دوم', 'fa')
            history.append("Python's %", 'en')
            self.assertEqual(len(history.entries()), 2)
            self.assertEqual(history.entries('اول'), [])
            self.assertEqual(history.entries('python')[0][-1], "Python's %")
            prefs.save({'history': False})
            export(state, args)
            self.assertFalse(history.entries('اول'))
            history.delete(history.entries('%')[0][0])
            self.assertEqual(history.entries()[0][-1], 'دوم')
            history.delete()
            self.assertEqual(history.entries(), [])


class TranslationTests(unittest.TestCase):
    def test_format_fields_match(self):
        from mirza.i18n import EN

        def fields(message):
            return sorted(name for _, name, _, _ in Formatter().parse(message) if name is not None)

        for original, translated in EN.items():
            with self.subTest(message=original):
                self.assertEqual(fields(original), fields(translated))

    def test_literal_messages_have_english_translations(self):
        from mirza.i18n import EN
        from mirza.paths import PACKAGE

        for path in PACKAGE.rglob('*.py'):
            tree = ast.parse(path.read_text(encoding='utf-8'))
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id == 'tr'
                    and isinstance(node.args[0], ast.Constant)
                ):
                    self.assertIn(node.args[0].value, EN, f'{path.name}:{node.lineno}')
