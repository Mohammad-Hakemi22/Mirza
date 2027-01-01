"""Use the same stream format and device for the meter and real recording."""

import json
import math
import os
import subprocess as sp
import time

from mirza.i18n import tr


def command(source):
    cmd = [
        'parec',
        '--raw',
        '--format=float32le',
        '--channels=1',
        '--rate=16000',
        '--latency-msec=40',
        '--client-name=Mirza',
    ]
    if source:
        cmd.append('--device=' + source)
    return cmd


def sources():
    result = sp.run(
        ['pactl', '--format=json', 'list', 'sources'], capture_output=True, text=True, timeout=3
    )
    if not result.returncode:
        devices = [
            (d['name'], d.get('description') or d['name']) for d in json.loads(result.stdout)
        ]
    else:
        text = sp.check_output(['pactl', 'list', 'short', 'sources'], text=True, timeout=3)
        devices = [
            (line.split()[1], line.split()[1])
            for line in text.splitlines()
            if len(line.split()) >= 2
        ]
    return {key: title for key, title in devices if not key.endswith('.monitor')}


def amplitude(data):
    samples = memoryview(data)[: len(data) // 4 * 4].cast('f')
    if not samples:
        return 0.0
    return math.sqrt(sum(x * x for x in samples) / len(samples))


class Meter:
    def __init__(self, source):
        self.started = self.last = time.monotonic()
        self.mic = sp.Popen(command(source), stdout=sp.PIPE, stderr=sp.DEVNULL)
        os.set_blocking(self.mic.stdout.fileno(), False)

    def read(self):
        data = self.mic.stdout.read(16384)
        now = time.monotonic()
        if data == b'' or now - self.last > 4:
            raise RuntimeError(tr('داده‌ای دریافت نشد. اتصال یا نمایهٔ ورودی صدا را بررسی کنید.'))
        if data:
            self.last = now
        return amplitude(data) if data else None

    def close(self):
        if self.mic.poll() is None:
            self.mic.kill()
        self.mic.wait()
        self.mic.stdout.close()
