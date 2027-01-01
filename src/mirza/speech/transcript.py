"""Reduce engine events into a transcript on a single timeline."""

import json
import re
import sys


def render(words):
    return ''.join(('' if word['join'] else ' ') + word['text'] for word in words).strip()


class Transcript:
    def __init__(self, aliases, events=False):
        self.aliases = aliases
        choices = '|'.join(map(re.escape, sorted(aliases, key=len, reverse=True)))
        self.pattern = re.compile(rf'(?<!\w)({choices})(?!\w)') if aliases else None
        self.events = events
        self.language = self.confidence = None
        self.words = []
        self.segment_start = 0
        self.time_offset = 0
        self.previous = ''
        self.languages = set()
        self._committed = self.partial = ''
        self.terminal = False
        self.pause = None

    @property
    def committed(self):
        # File decoding may produce thousands of pieces. Render once at EOF
        # unless a live preview actually requested the intermediate text.
        if self._committed is None:
            current = self.correct(render(self.words[self.segment_start :]))
            self._committed = ' '.join(filter(None, (self.previous, current)))
        return self._committed

    def start_segment(self, sample_offset):
        # Freeze spelling and paragraph corrections made by the previous model.
        self.previous = self.committed
        if self.previous and len(self.words) > self.segment_start:
            self.languages.add(self.language)
        self.segment_start = len(self.words)
        self.time_offset = sample_offset / 16000
        self.language = self.confidence = self.pause = None
        self.partial = ''

    def correct(self, text):
        if self.language == 'fa' and self.pattern:
            return self.pattern.sub(lambda m: self.aliases[m[0]], text)
        return text

    def accept(self, line):
        event = json.loads(line)
        kind = event['type']
        if self.time_offset:
            for word in event.get('words', ()):
                for field in ('start', 'end'):
                    word[field] = round(word[field] + self.time_offset, 6)
            if kind == 'eou':
                event['at'] = round(event['at'] + self.time_offset, 6)
        if kind == 'language':
            self.language = event['language']
            self.confidence = event['confidence']
        elif kind == 'eou':
            self.pause = event
        elif kind == 'partial':
            # Every partial replaces the entire provisional suffix.
            self.partial = self.correct(render(event['words']))
        elif kind in ('commit', 'replace'):
            if kind == 'replace':
                # TinyPar re-emits the whole formatted transcript at finish.
                del self.words[self.segment_start :]
            if self.segment_start and len(self.words) == self.segment_start and event['words']:
                event['words'][0]['join'] = False
            self.words.extend(event['words'])
            if kind == 'replace' and self.segment_start:
                event['words'] = self.words
            self._committed = None
            self.partial = ''
        if self.events:
            print(json.dumps(event, ensure_ascii=False), flush=True)
        elif self.terminal and sys.stderr.isatty() and kind in ('partial', 'commit', 'replace'):
            preview = (self.committed + ' ' + self.partial).strip().replace('\n', ' ')
            print('\r\033[2K' + preview[-64:], end='', file=sys.stderr, flush=True)

    def result(self):
        if not self.language:
            raise RuntimeError('No response from Mirza engine')
        # Preserve the acoustic tokens, even when e.g. two words map to GitHub.
        words = [word for word in self.words if word['text'].strip()]
        languages = self.languages.copy()
        if len(self.words) > self.segment_start:
            languages.add(self.language)
        language = 'mixed' if len(languages) > 1 else next(iter(languages), self.language)
        return dict(
            language=language,
            confidence=None if self.time_offset else self.confidence,
            text=self.committed,
            words=words,
        )
