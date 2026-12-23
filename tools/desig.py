"""Article designations: "2645 ter", "648-ter.1", "314/2", "XVIII".

A designation is a tuple (number, latin rank, dot index, slash index):
  "1" -> (1, 0, 0, 0), "42 bis" -> (42, 2, 0, 0), "648 ter.1" -> (648, 3, 1, 0),
  "314/2" -> (314, 0, 0, 2), "XVIII" -> (18, 0, 0, 0).
Tuples sort in the order the articles appear in the codes.
"""
import re
from collections import defaultdict

Desig = tuple  # (num, suf, dot, slash)

LATIN = {
    "bis": 2, "ter": 3, "quater": 4, "quinquies": 5, "sexies": 6,
    "septies": 7, "octies": 8, "novies": 9, "nonies": 9, "decies": 10,
    "undecies": 11, "duodecies": 12, "terdecies": 13, "quaterdecies": 14, "quattuordecies": 14, "tredecies": 13, "sedecies": 16,
    "septemdecies": 17, "octodecies": 18, "novemdecies": 19,
    "quinquiesdecies": 15, "quindecies": 15, "sexiesdecies": 16,
    "sexdecies": 16, "septiesdecies": 17, "octiesdecies": 18,
    "duodevicies": 18, "noviesdecies": 19, "undevicies": 19, "vicies": 20,
    # the newer codes go past twenty (codice del consumo 67-viciessemel,
    # comunicazioni elettroniche 98-vicies-sexies, ambiente 29-viciesbis)
    "viciessemel": 21, "viciesbis": 22, "viciester": 23, "viciesquater": 24,
    "viciesquinquies": 25, "viciessexies": 26, "viciessepties": 27,
    "viciesocties": 28, "duodetricies": 28, "viciesnovies": 29,
    "undetricies": 29, "tricies": 30,
}
RANK_NAME = {2: "bis", 3: "ter", 4: "quater", 5: "quinquies", 6: "sexies",
             7: "septies", 8: "octies", 9: "novies", 10: "decies",
             11: "undecies", 12: "duodecies", 13: "terdecies",
             14: "quaterdecies", 15: "quinquiesdecies", 16: "sexiesdecies",
             17: "septiesdecies", 18: "octiesdecies", 19: "noviesdecies",
             20: "vicies", 21: "viciessemel", 22: "viciesbis", 23: "viciester",
             24: "viciesquater", 25: "viciesquinquies", 26: "viciessexies",
             27: "viciessepties", 28: "duodetricies", 29: "undetricies",
             30: "tricies"}


def _latin_rx(word: str) -> str:
    """A suffix may be written in parts: "sex-decies", "vicies semel"."""
    for tail in ("decies", "vicies", "tricies"):
        if word.endswith(tail) and len(word) > len(tail):
            return word[:-len(tail)] + r"[\s\-]?" + tail
    if word.startswith("vicies") and len(word) > 6:
        return r"vicies[\s\-]?" + word[6:]
    return word


LATIN_RE = "|".join(_latin_rx(w) for w in sorted(LATIN, key=len, reverse=True))
LATIN_WORDS = set(LATIN) | {"sex", "semel", "un", "duo", "duode", "unde"}
ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}

_DESIG = re.compile(
    rf"^(\d+)(?:(?:[\s\-]*|\s*/\s*)({LATIN_RE}))?(?:\.(\d+))?(?:/(\d+))?$", re.I)
_NUM_LABEL = re.compile(r"^\s*Art(?:icolo|\.)?\s*(.*?)[\s.]*$", re.I)


def label_of_num(num: str):
    """The designation in an AKN <num> ("Art. 3-bis.", "Articolo 1 "), or None
    for an article with no number ("Articolo unico.")."""
    m = _NUM_LABEL.match(num)
    if not m or not m.group(1) or not m.group(1)[0].isdigit():
        return None
    return re.sub(r"\s+", " ", m.group(1))


def roman(s: str) -> int | None:
    if not s or any(c not in ROMAN for c in s):
        return None
    total = 0
    for i, c in enumerate(s):
        v = ROMAN[c]
        total += -v if i + 1 < len(s) and ROMAN[s[i + 1]] > v else v
    return total


def parse_desig(label: str) -> Desig:
    s = label.strip().rstrip(".")
    r = roman(s)
    if r is not None:
        return (r, 0, 0, 0)
    m = _DESIG.match(s)
    if not m:
        raise ValueError(f"unrecognised designation: {label!r}")
    num, suf, dot, slash = m.groups()
    return (int(num), LATIN[re.sub(r"[\s\-]", "", suf.lower())] if suf else 0,
            int(dot) if dot else 0, int(slash) if slash else 0)


def show(d: Desig) -> str:
    num, suf, dot, slash = d
    s = str(num)
    if suf:
        s += "-" + RANK_NAME.get(suf, str(suf))
    if dot:
        s += f".{dot}"
    if slash:
        s += f"/{slash}"
    return s


# --- commi ---------------------------------------------------------------------------------

COMMA_NUM = r"(?:0\.[1-9]\d*(?!\d|\.\d)|\d+)"  # "25", "01", and "0.1", as some sources write comma 01


def parse_comma(num: str, lat: str | None = None, plain: int = 1):
    """The designation of a comma, (number, latin rank), from its number as printed (COMMA_NUM) and its Latin
    word: "25", "bis" is (25, 2). plain is the rank of a comma with no Latin word: 1 in the state and regional
    tools, 0 in the codes (tools/commi.py) and in Lean (ItLaw.Checks.CommaD).

    A zero before the number makes another comma: an amendment puts 01, 02, ... before comma 1, or 02 before
    comma 2 (#11). Comma 01 is (0, 1) and comma 02 (0, 2) everywhere, as article 01 is (0, 0, 1, 0) in
    tools/akn_cited.py. No other comma has the number 0. None for what the pair cannot hold ("01-bis", "001"),
    for "0", and for a word that is no rank: such a comma is not read, and is not taken for another one."""
    rank = LATIN.get(lat.lower()) if lat else plain
    if rank is None:
        return None
    if not num.startswith("0"):
        return int(num), rank
    m = re.fullmatch(r"0\.?([1-9]\d*)", num)
    return (0, int(m.group(1))) if m and not lat else None


def show_comma(c) -> str:
    """"25-bis" for (25, 2), "01" for (0, 1), "1" for (1, 0) and for (1, 1)."""
    n, rank = c
    return f"0{rank}" if n == 0 else show((n, rank if rank > 1 else 0, 0, 0))


def comma_place(num: str, rank: int) -> tuple:
    """Where a comma stands in the text, for the converters that look for the next one: (number, rank, whether the
    number has a zero before it). "3", 1 is (3, 1, False) and "01", 1 is (1, 1, True)."""
    m = re.fullmatch(r"0\.?([1-9]\d*)", num)
    return int(m.group(1) if m else num), rank, bool(m)


def next_comma(a: tuple, b: tuple) -> bool:
    """b is the comma that comes right after a (comma_place): 2 or 1-bis after 1, 02 after 01. A run 01, 02, ...
    stands before comma 1, and 02 may stand before comma 2: after 02 comes 1, 2 or, where 2 is lost, 3."""
    (n, rank, zero), (m, r, z) = a, b
    if zero == z:
        return m == n + 1 and r == 1 or m == n and r == rank + 1
    return r == 1 and (1 <= m <= n + 1 if zero else m == n + 1)


def numbering_faults(articles: list) -> list:
    """Duplicates and gaps within each numbering run (context).

    gap: latin rank r > 2 without r-1 for the same number; dot k > 1 without
    k-1 for the same number and rank; slash k > 2 without k-1.
    """
    faults = []
    by_ctx = defaultdict(list)
    for a in articles:
        by_ctx[a["context"]].append(a)
    for ctx, arts in by_ctx.items():
        seen = set()
        for a in arts:
            d = tuple(a["desig"])
            if d in seen:
                faults.append({"kind": "duplicate", "context": ctx,
                               "label": a["label"], "desig": d})
            seen.add(d)
        for a in arts:
            num, suf, dot, slash = d = tuple(a["desig"])
            missing = None
            if slash > 2 and (num, suf, dot, slash - 1) not in seen:
                missing = (num, suf, dot, slash - 1)
            elif dot > 1 and (num, suf, dot - 1, 0) not in seen:
                missing = (num, suf, dot - 1, 0)
            elif suf > 2 and dot == 0 and slash == 0 and (num, suf - 1, 0, 0) not in seen:
                missing = (num, suf - 1, 0, 0)
            if missing:
                faults.append({"kind": "gap", "context": ctx, "label": a["label"],
                               "desig": d, "missing": missing})
    return faults
