import re

_cache: dict[tuple, re.Pattern] = {}


def _pattern(words: list[str]) -> re.Pattern | None:
    key = tuple(words)
    if key not in _cache:
        if not words:
            _cache[key] = None
        else:
            alts = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
            _cache[key] = re.compile(rf"(?<![\w]){'(?:' + alts + ')'}(?![\w])", re.I)
    return _cache[key]


def matches(text: str, words: list[str]) -> list[str]:
    p = _pattern(words)
    if not p or not text:
        return []
    seen, out = set(), []
    for m in p.finditer(text):
        k = m.group(0).lower()
        if k not in seen:
            seen.add(k)
            out.append(m.group(0))
    return out


def score(text: str, primary: list[str], secondary: list[str]) -> tuple[str, list[str]]:
    """Return (relevance, matched keywords). relevance: high | medium | low."""
    p = matches(text, primary)
    s = matches(text, secondary)
    if p:
        return "high", p + s
    if s:
        return "medium", s
    return "low", []
