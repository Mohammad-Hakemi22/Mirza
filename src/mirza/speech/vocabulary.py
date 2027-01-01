"""Read preferred terms and validate edits to their alternative spellings."""

from mirza.i18n import tr
from mirza.paths import CONFIG, DEFAULT_VOCABULARY


def vocabulary():
    path = CONFIG / 'vocabulary.txt'
    if not path.is_file():
        path = DEFAULT_VOCABULARY
    terms, aliases = [], {}
    for line in path.read_text(encoding='utf-8').splitlines():
        term, *spellings = (part.strip() for part in line.split('|'))
        if term:
            terms.append(term)
            aliases.update({s: term for s in spellings if s})
    return terms, aliases


def terms_text(entries):
    lines, seen, replacements = [], set(), set()
    for preferred, variants in entries:
        term = preferred.strip()
        aliases = [s.strip() for s in variants.split('|') if s.strip()]
        if not term and not aliases:
            continue
        if not term or '|' in term or any(c in preferred + variants for c in '\n\r\0'):
            raise ValueError(tr('برای هر ردیف یک املای اصلی بدون علامت | وارد کنید.'))
        if term in seen:
            raise ValueError(tr('واژهٔ «{term}» تکراری است.').format(term=term))
        seen.add(term)
        for alias in aliases:
            if alias in replacements:
                raise ValueError(tr('املای جایگزین «{alias}» تکراری است.').format(alias=alias))
            replacements.add(alias)
        lines.append('|'.join([term, *aliases]) + '\n')
    return ''.join(lines)
