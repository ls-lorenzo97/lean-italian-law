"""Acts of the State named in a spelling that tools/actref.py does not read. act_at(t, w, year, index, resolve) gives (key, words, end) or None.

- the text that an act approves, or a decree by its author, with the day and the number: "del testo unico 31 agosto 1933, n. 1592", "del
  regolamento 5 febbraio 1891, n. 99", "del decreto del Ministro delle finanze 31 maggio 1999, n. 164", "della legge comunale e provinciale
  4 febbraio 1915, n. 148". The index must hold one act of that day and number, of a kind that can be called so; with none the words stay
  unread. A text unico also by the year, "del testo unico n. 361 del 1957", if one act of that year and number has it in its title;
- a kind of act in letters with no dots, or a year in two figures: "del RD 29 luglio 1927, n. 1443", "della legge n. 833/78", "del decreto
  del Presidente della Repubblica n. 602 del 29 settembre 1973".
"""
import re

import actref

_MONTHS = list(actref.MONTHS)
_BACK = (r"(?:(?:sopra\s*|so[pv]ra|pre|suc|summenzionat|su)?citat[oa]|medesim[oa]|stess[oa]|predett[oa]|suddett[oa]|richiamat[oa]|(?:sum)?menzionat[oa]|ripetut[oa])\s+")
_START = rf"{actref._PREP}(?:{_BACK})?"
_NUM = r"(?:n(?:r|um)?(?:\s?[.,:;°º]{1,2})?|no|numero)\s*"
_DAY = rf"(?:(?:del|in\s+data)\s+)?(?P<d>\d{{1,2}})\s*(?:°|º|o\b)?\s*(?:(?P<m>{'|'.join(_MONTHS)})\s+|(?P<mm>[./-]\s?\d{{1,2}}\s?[./-])\s?)(?P<y>\d{{4}}|\d\d)\b{actref._ERA}"
_DAY2 = _DAY.replace("(?:(?:del|in\\s+data)\\s+)?", r"del(?:l['\u2019])?\s*", 1)
for _g in ("d", "m", "mm", "y"):
    _DAY2 = _DAY2.replace(f"(?P<{_g}>", f"(?P<{_g}2>")
_DATED = rf"(?:{_DAY}\s*[,.]?\s*{_NUM}(?P<n>\d+)|{_NUM}(?P<n2>\d+)\s*,?\s*{_DAY2})(?!\s?\d)"
_OF_YEAR = rf"(?:{_NUM})?(?P<n3>\d+)\s*(?:/\s*(?P<y3>\d{{4}}|\d\d)|,?\s*del(?:l['\u2019])?\s*(?:anno\s+)?(?P<y4>\d{{4}}))\b(?!\s*/)"

# the kinds of actref with the letters bare, or with a hyphen: the first that fits
_LETTERS = [
    (r"d\.?\s?l\.?\s?l\.?", "decreto.legislativo.luogotenenziale"),
    (r"r\.?\s?d\.?\s?l\.?|regio[\s-]+decreto[\s-]+legge", "regio.decreto.legge"),
    (r"r\.?\s?d\.?|regio[\s-]+decreto", "regio.decreto"),
    (r"d\.?\s?l\.?\s?(?:vo|gs|leg)\.?|d\.?\s?leg\.?(?:vo\.?)?", "decreto.legislativo"),
    (r"d\.?\s?p\.?\s?r\.?|decreto\s+(?:del\s+)?presidente\s+della\s+repubblica", "decreto.del.presidente.della.repubblica"),
    (r"d\.?\s?l\.?", "decreto.legge"),
    (r"legge(?:[\s-]+quadro)?(?:\s+(?:statale|nazionale|(?:dello|dallo)\s+stato))?", "legge"),
]
_KINDS = _LETTERS + actref.KINDS
_EXACT = re.compile(rf"{_START}(?:{'|'.join(rf'(?P<k{i}>(?<!\w)(?:{p})(?!\w))' for i, (p, _) in enumerate(_KINDS))})\s*,?\s*(?:{_DATED}|{_OF_YEAR})", re.I)

_TEXT = r"(?:legge\s+comunale\s+e\s+provinciale\s*[,(]\s*testo\s+unico|testo\s+unico|t\.?\s?u\.?|legge\s*\(\s*testo\s+unico\s*\))(?!\w)"
# the words between the name and the day are of its matter or its author: no other act, no number, no new clause
_WORDS = (r"(?:(?!\b(?:articol|decret|regolament|codic|direttiv|convenzion|trattat|accord|sentenz|ordinanz|deliber|disegn|region[ei]\b|provinci[ae]\b|"
          r"che\b|sono\b|si\b|ha\b|dal\b|dalla\b){0})[^\d;:.()\u00ab\u00bb\"]){{0,90}}?")
_NO_LAW = r"|legg[ei]\b"
_LOOSE = [
    (_TEXT, _WORDS.format(""), lambda kind: kind != "legge.costituzionale"),
    (r"regolamento(?!\w)", _WORDS.format(_NO_LAW), lambda kind: "decreto" in kind and "legge" not in kind and "legislativo" not in kind),
    (r"decreto\s+(?:inter)?ministeriale(?!\w)|decreto\s+(?:del|dei)\s+minist(?:r[oi]|ero|eri)(?!\w)", _WORDS.format(_NO_LAW), lambda kind: kind in ("decreto", "decreto.ministeriale")),
    (r"(?:nostro\s+)?decreto(?=\s+(?:del\s+)?\d)", "", lambda kind: "decreto" in kind),
    (r"legge(?!\w)", _WORDS.format(_NO_LAW), lambda kind: kind.startswith("legge")),
]
_LOOSE = [(re.compile(rf"{_START}(?:{head}){words}[\s,]*{_DATED}", re.I), fits) for head, words, fits in _LOOSE]
_TEXT_OF_YEAR = re.compile(rf"{_START}{_TEXT}\s*{_OF_YEAR}", re.I)


def _year(y: str, by: int) -> int:
    """The year of two figures, not after the one of the act that says it."""
    if len(y) == 4:
        return int(y)
    return next(c + int(y) for c in (2000, 1900, 1800) if c + int(y) <= by or c == 1800)


def _dated(m, by: int) -> tuple:
    g = "" if m["n"] else "2"
    month = actref.MONTHS[m["m" + g].lower()] if m["m" + g] else int(re.sub(r"\D", "", m["mm" + g]))
    return f"{_year(m['y' + g], by):04d}-{month:02d}-{int(m['d' + g]):02d}", int(m["n" + g])


def act_at(t: str, w: int, by: int, index: dict, resolve):
    """The act named at t[w], in an act of the year by. resolve is refs.resolve_key: (kind, day, year, number) -> key or None."""
    m = _EXACT.match(t, w)
    if m:
        kind = next(k for i, (_, k) in enumerate(_KINDS) if m[f"k{i}"])
        if m["n3"]:
            when, n = _year(m["y3"] or m["y4"], by), int(m["n3"])
            return resolve(kind, None, when, n), f"{kind}:{when};{n}", m.end()
        day, n = _dated(m, by)
        return resolve(kind, day, None, n), f"{kind}:{day};{n}", m.end()
    for rx, fits in _LOOSE:
        m = rx.match(t, w)
        if m:
            day, n = _dated(m, by)
            held = [k for k in index["by_dn"].get((day, str(n)), []) if fits(k.split(":")[0])]
            if len(held) == 1:
                return held[0], held[0], m.end()
    m = _TEXT_OF_YEAR.match(t, w)
    if m:
        when, n = _year(m["y3"] or m["y4"], by), str(int(m["n3"]))
        kinds = ("decreto.del.presidente.della.repubblica", "decreto.legislativo", "regio.decreto", "legge")
        held = [k for kind in kinds for k in index["by_kyn"].get((kind, str(when), n), []) if re.search(r"\btesto\s+unico\b", index["acts"][k].title or "", re.I)]
        if len(held) == 1:
            return held[0], held[0], m.end()
    return None
