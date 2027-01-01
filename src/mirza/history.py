"""Opt-in, local history of completed transcripts. No raw audio or file paths."""

import os
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path

from mirza import preferences

DB = Path(os.getenv('XDG_STATE_HOME') or Path.home() / '.local/state') / 'mirza/history.sqlite3'
KEEP = 100


@contextmanager
def connection():
    DB.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(DB, os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    os.close(fd)
    with closing(sqlite3.connect(DB, timeout=2)) as db, db:
        db.execute('PRAGMA secure_delete=ON')
        db.execute(
            'CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY AUTOINCREMENT, '
            'created REAL, language TEXT, content TEXT)'
        )
        yield db


def append(text, language):
    # Check again at completion in case storage was turned off mid-recording.
    if not text.strip() or not preferences.load()['history']:
        return
    with connection() as db:
        db.execute(
            'INSERT INTO history(created,language,content) VALUES (?,?,?)',
            (time.time(), language, text),
        )
        db.execute(
            'DELETE FROM history WHERE id IN (SELECT id FROM history ORDER BY id DESC LIMIT -1 OFFSET ?)',
            (KEEP,),
        )


def entries(query=''):
    if not DB.exists():
        return []
    with connection() as db:
        return db.execute(
            'SELECT id,created,language,content FROM history '
            'WHERE instr(lower(content), lower(?)) > 0 ORDER BY id DESC LIMIT ?',
            (query.strip(), KEEP),
        ).fetchall()


def delete(entry_id=None):
    if not DB.exists():
        return
    with connection() as db:
        if entry_id is None:
            db.execute('DELETE FROM history')
        else:
            db.execute('DELETE FROM history WHERE id = ?', (entry_id,))
