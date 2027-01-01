import json
import os
import shutil
import subprocess as sp
import tempfile
import unittest
import wave
from pathlib import Path

from mirza.speech.transcript import Transcript

BIN = os.environ.get('MIRZA_BIN', './mirza')
SAMPLE = Path('/usr/share/sounds/freedesktop/stereo/audio-channel-front-center.oga')


class TranscriptTests(unittest.TestCase):
    def setUp(self):
        self.state = Transcript({'گیت هاب': 'GitHub'})
        self.state.accept('{"type":"language","language":"fa","confidence":0.92}')

    def send(self, kind, *texts):
        words = [
            dict(
                text=t,
                start=i,
                end=i + 0.5,
                join=t.startswith('\n') or (i > 0 and texts[i - 1].startswith('\n')),
            )
            for i, t in enumerate(texts)
        ]
        self.state.accept(json.dumps(dict(type=kind, words=words)))

    def test_draft_does_not_leak(self):
        self.send('commit', 'سلام')
        self.send('partial', 'این', 'اشتباه')
        self.send('partial', 'گیت', 'هاب')
        self.assertEqual(self.state.partial, 'GitHub')
        self.assertEqual(self.state.result()['text'], 'سلام')
        self.send('commit', 'گیت', 'هاب')
        self.assertEqual(self.state.partial, '')
        self.assertEqual(self.state.result()['text'], 'سلام GitHub')
        self.assertEqual(len(self.state.result()['words']), 3)

    def test_paragraph_replacement(self):
        self.send('commit', 'یک', 'دو')
        self.send('replace', 'یک', '\n\n', 'دو')
        result = self.state.result()
        self.assertEqual(result['text'], 'یک\n\nدو')
        self.assertEqual([w['text'] for w in result['words']], ['یک', 'دو'])

    def test_switch_preserves_finalized_text_and_absolute_times(self):
        self.send('commit', 'گیت', 'هاب')
        self.state.start_segment(40000)
        self.state.accept('{"type":"language","language":"en","confidence":null}')
        self.send('partial', 'draft')
        self.assertEqual(self.state.committed, 'GitHub')
        self.send('commit', 'early')
        self.send('replace', 'hello', 'world')
        self.state.accept('{"type":"eou","ended":true,"at":2.0}')
        self.assertEqual(self.state.pause['at'], 4.5)
        self.state.start_segment(80000)
        self.state.accept('{"type":"language","language":"fa","confidence":null}')
        self.send('commit', 'سلام')
        result = self.state.result()
        self.assertEqual(result['text'], 'GitHub hello world سلام')
        self.assertEqual(result['language'], 'mixed')
        self.assertEqual([w['start'] for w in result['words']], [0, 1, 2.5, 3.5, 5])
        self.assertIsNone(result['confidence'])

    def test_empty_last_segment(self):
        self.send('commit', 'سلام')
        self.state.start_segment(32000)
        self.state.accept('{"type":"language","language":"en","confidence":null}')
        self.assertEqual(self.state.result()['language'], 'fa')
        self.assertEqual(self.state.result()['text'], 'سلام')

    def test_pause_keeps_draft(self):
        self.send('partial', 'صدا')
        self.state.accept('{"type":"eou","ended":false,"at":1.2,"probability":0.2}')
        self.assertEqual(self.state.partial, 'صدا')
        self.assertFalse(self.state.pause['ended'])


@unittest.skipUnless(shutil.which('ffmpeg'), 'file tests need ffmpeg')
class FileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = dict(os.environ, XDG_CONFIG_HOME=tmp.name)

    def run_file(self, path, *args):
        return sp.check_output([BIN, '--file', path, *args], env=self.env, timeout=30)

    def test_silent_file_and_context(self):
        sample = self.root / 'silent.wav'
        with wave.open(str(sample), 'wb') as f:
            f.setparams((1, 2, 16000, 0, 'NONE', ''))
            f.writeframes(bytes(32000))
        context = self.root / 'topic.txt'
        context.write_text('PostgreSQL Python فارسی', encoding='utf-8')
        timestamps = self.root / 'times.json'
        result = json.loads(
            self.run_file(
                sample,
                '--context',
                'Rust',
                '--context-file',
                context,
                '--timestamps',
                timestamps,
                '--json',
            )
        )
        self.assertEqual(result, json.loads(timestamps.read_bytes()))
        self.assertEqual(result, dict(text='', language='fa', confidence=None, words=[]))

    @unittest.skipUnless(SAMPLE.is_file(), 'optional freedesktop speech sample')
    def test_auto_live(self):
        events = list(map(json.loads, self.run_file(SAMPLE, '--events').splitlines()))
        self.assertEqual(events[0]['language'], 'en')
        self.assertTrue(any(e['type'] == 'partial' and e['words'] for e in events))
        self.assertTrue(any(e['type'] == 'eou' and e['source'] == 'model' for e in events))
        final = events[-1]
        self.assertEqual(final['type'], 'final')
        self.assertIn('front', final['text'].lower())
        for w in final['words']:
            self.assertTrue(0 <= w['start'] <= w['end'])

    @unittest.skipUnless(SAMPLE.is_file(), 'optional freedesktop speech sample')
    def test_persian_silence_fallback(self):
        padded = self.root / 'padded.wav'
        sp.run(['ffmpeg', '-v', 'error', '-i', SAMPLE, '-af', 'apad=pad_dur=2', padded], check=True)
        events = list(map(json.loads, self.run_file(padded, '--fa', '--events').splitlines()))
        pauses = [e for e in events if e['type'] == 'eou' and e['source'] == 'vad']
        self.assertEqual([e['ended'] for e in pauses[-2:]], [False, True])
        self.assertIsNone(pauses[-1]['probability'])


if __name__ == '__main__':
    unittest.main()
