"""Export final results separately from live state updates."""

import json
import os
import sys


def export(state, args):
    result = state.result()
    if args.timestamps:
        fd = os.open(args.timestamps, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as output:
            print(json.dumps(result, ensure_ascii=False, indent=2), file=output)
    if args.json or args.events:
        if args.events:
            result['type'] = 'final'
        print(json.dumps(result, ensure_ascii=False), flush=True)
    if args.prefs['history']:
        import sqlite3

        from mirza import history

        try:
            history.append(result['text'], result['language'])
        except (OSError, ValueError, sqlite3.Error) as error:
            print(f'Mirza: history unavailable ({error})', file=sys.stderr)
    return result['text']
