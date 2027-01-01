"""Queue microphone audio while a previous recognizer drains its final events."""

from collections import deque
from dataclasses import dataclass, field

SAMPLE_BYTES = 4  # mono f32le


@dataclass
class Segment:
    language: str
    offset: int  # complete samples since the recording started
    pending: bytearray = field(default_factory=bytearray)


class Segments:
    """The recognizer reads the head. New microphone bytes always go to the tail."""

    def __init__(self, language: str):
        self._queue = deque([Segment(language, 0)])
        self.captured = 0

    def __len__(self) -> int:
        return len(self._queue)

    @property
    def current(self) -> Segment:
        return self._queue[0]

    @property
    def selected(self) -> str:
        return self._queue[-1].language

    def feed(self, chunk: bytes) -> None:
        self.captured += len(chunk)
        self._queue[-1].pending.extend(chunk)

    def next_language(self, detected: str | None) -> str:
        active = self.selected
        if active == 'auto' and len(self) == 1:
            active = detected
        return 'en' if active == 'fa' else 'fa'

    def switch(self, language: str) -> None:
        if language == self.selected:
            return
        offset, remainder = divmod(self.captured, SAMPLE_BYTES)
        previous = self._queue[-1]
        segment = Segment(language, offset)
        # A pipe read can end in the middle of a sample. Keep its bytes together.
        if remainder:
            segment.pending.extend(previous.pending[-remainder:])
            del previous.pending[-remainder:]
        if len(self) > 1 and previous.offset == offset:
            self._queue.pop()
        self._queue.append(segment)

    def finish(self) -> None:
        self._queue.popleft()
