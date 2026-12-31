"""Recognise the state act named at the start of a phrase: kind, date, number.

  parse_act("del decreto legislativo 24 febbraio 1998, n. 58; ...")
      -> ActId("decreto.legislativo", 1998, 58, "1998-02-24")
  parse_act("della legge n. 162 del 2014")    -> ActId("legge", 2014, 162, None)
  parse_act("del testo unico ..., di cui al regio decreto 18 giugno 1931, n. 773")
      -> ActId("regio.decreto", 1931, 773, "1931-06-18")
  from_akn_href("/akn/it/act/decretoLegislativo/stato/1998-07-25/286/!main#art_22")
      -> ActId("decreto.legislativo", 1998, 286, "1998-07-25")

kind is the act type as Normattiva writes it in a URN ("legge",
"decreto.legge", "decreto.legislativo", ...). date is None when the text
gives only the year. Anything that is not a fully identified Italian state act
(EU acts, treaties, regional laws, an act named only as "medesima legge")
gives None: the caller sets it aside rather than guess.
"""
import re
from typing import NamedTuple


class ActId(NamedTuple):
    kind: str
    year: int
    number: int
    date: str | None

    @property
    def key(self) -> str:
        """URN-style key: kind:yyyy-mm-dd;n, or kind:yyyy;n when only the year is known."""
        return f"{self.kind}:{self.date or self.year};{self.number}"


MONTHS = {"gennaio": 1, "febbraio": 2, "marzo": 3, "aprile": 4, "maggio": 5, "giugno": 6,
          "luglio": 7, "agosto": 8, "settembre": 9, "ottobre": 10, "novembre": 11, "dicembre": 12}

_SP = r"\s*,?\s*"
_D = r"\.?\s*"  # a dot in an abbreviation, possibly spaced: "d. lgs."
_DLEG = r"(?:decreto[\s\-]+legislativo|d" + _D + r"(?:lgs|lg|legisl)(?!(?!lgt\b)[a-z])\.?)"
_DL = r"(?:decreto[\s\-=\u2013\u00ad]*legge|d" + _D + r"l\.|d\.\s*l\b\s*\.?)"
_CPS = r"(?:del\s+)?(?:capo\s+provvisorio\s+dello\s+stato|c\.\s?p\.\s?s\.)"
# The acts of the kingdom name each other "R. decreto" and "R. decreto-legge", Normattiva's notes "REGIO D.L.". The "r" of
# "per d.l." is no abbreviation.
_R = r"(?:regio\s+|(?<!\w)r\.\s*)"
# Longest names first: "decreto legislativo luogotenenziale" before "decreto legislativo".
KINDS = [
    (_DLEG + r"\s*(?:luogotenenziale|lgt\b\.?|luog\.)|d\.\s?l\.\s?l\.", "decreto.legislativo.luogotenenziale"),
    (_DLEG + r"\s*" + _CPS, "decreto.legislativo.del.capo.provvisorio.dello.stato"),
    (_DLEG + r"\s+presidenziale", "decreto.legislativo.presidenziale"),
    (_DL + r"\s*luogoten(?:en)?ziale", "decreto.legge.luogotenenziale"),
    (_R + _DL + r"|(?<!\w)r" + _D + r"d" + _D + r"l\.", "regio.decreto.legge"),
    (_R + _DLEG, "regio.decreto.legislativo"),
    (_DLEG, "decreto.legislativo"),
    (_DL, "decreto.legge"),
    (r"decreto\s+del\s+presidente\s+della\s+repubblica|d" + _D + r"p" + _D + r"r\.?", "decreto.del.presidente.della.repubblica"),
    (r"decreto\s+del\s+presidente\s+del\s+consiglio\s+dei\s+ministri|d" + _D + r"p" + _D + r"c" + _D + r"m\.?",
     "decreto.del.presidente.del.consiglio.dei.ministri"),
    (r"decreto\s+" + _CPS, "decreto.del.capo.provvisorio.dello.stato"),
    (r"decreto\s+presidenziale", "decreto.presidenziale"),
    (r"decreto\s+reale", "decreto.reale"),
    (r"decreto\s+luogotenenziale", "decreto.luogotenenziale"),
    (_R + r"decreto|(?<!\w)r" + _D + r"d\.", "regio.decreto"),
    (r"legge\s+costituzionale|l" + _D + r"cost(?:\.|ituzionale\b)", "legge.costituzionale"),
    (r"legge(?!\s+(?:regionale|provinciale|delega|quadro\b))|(?<!\w)l\.", "legge"),
]
_KIND_RE = "|".join(f"(?P<k{i}>{p})" for i, (p, _) in enumerate(KINDS))

_PREP = (r"(?:(?:del|dello|della|delle|dei|degli|di|al|allo|alla|alle|ai|agli|dal|dallo|dalla|dalle|dai|"
         r"dagli|nel|nello|nella|nelle|nei|negli|con\s+(?:il|lo|la)?|il|lo|la)\s+|(?:dell|all|dall|nell)['’]\s*)?")
_ADJ = r"(?:(?:citat[oa]|predett[oa]|suddett[oa]|richiamat[oa])\s+)?"
# After a date the number is sure to follow, so a slip of the pen between the two is no bar: "1977, n 952", "1977. n. 952",
# "1977, ((n. 952". Not over an empty line: in a list of acts whose names are cut short ("LEGGE 5 LUGLIO 1908, N") the
# number after it is the one of the next row.
_NUM = r"(?:\(\(\s*)?(?:n(?:r|um)?(?:\s?[.,:;°º]{1,2})?|numero)(?!\s*?\n[^\S\n]*\n)\s*(?P<n>\d+)"
# the year of the fascist era: "1941-XIX", also with another sign, in brackets or with a "1" for an "I"
_ERA = r"(?:\s*[\-=.\u2013\u00ad]?\s*\(?(?:anno\s+)?[ivx][ivx1]{0,5}\b\)?(?:\s*\-)?)?"
_DATE = (r"(?:(?:del|in\s+data)\s+|n\.\s*)?(?P<d>\d{1,2})\s*(?:°|º|o\b)?\s+(?P<m>" + "|".join(MONTHS) + r")\s+(?P<y>\d{4})"
         + _ERA + r"\s*[,.]?\s*" + _NUM)
_NUM_YEAR = r"(?:n\.|n°|numero)\s*(?P<n2>\d+)\s+del(?:l')?\s*(?:anno\s+)?(?P<y2>\d{4})\b"
_SLASH = r"(?:(?:n\.|n°)\s*)?(?P<n3>\d+)\s*/\s*(?P<y3>\d{4})\b"
_ACT = re.compile(rf"{_PREP}{_ADJ}(?:{_KIND_RE}){_SP}(?:{_DATE}|{_NUM_YEAR}|{_SLASH})", re.I)

# An act named by its title, whose enacting decree follows: "testo unico ..., di cui al decreto ...".
_NAMED = re.compile(rf"{_PREP}(?:testo\s+unico|t\.\s?u\.|codice|regolamento(?!\s*\()|disciplina|norme)\b", re.I)
_LINK = re.compile(r",?\s*(?:di\s+cui\s+(?:al|alla|all['’])|approvat[oa]\s+(?:con|dal|dalla)|emanat[oa]\s+con|"
                   r"adottat[oa]\s+con|recat[oa]\s+(?:dal|dalla)|contenut[oa]\s+nel(?:la)?)\s*", re.I)
_LINK_SPAN = 320  # how far the title of a named act may run before its decree
_STOP = re.compile(r";|\barticol[oi]\b|\bartt?\.|\n", re.I)


def _from_match(m) -> ActId | None:
    kind = next(KINDS[i][1] for i in range(len(KINDS)) if m.group(f"k{i}"))
    if m.group("n"):
        y, n = int(m.group("y")), int(m.group("n"))
        return ActId(kind, y, n, f"{y:04d}-{MONTHS[m.group('m').lower()]:02d}-{int(m.group('d')):02d}")
    if m.group("n2"):
        return ActId(kind, int(m.group("y2")), int(m.group("n2")), None)
    return ActId(kind, int(m.group("y3")), int(m.group("n3")), None)


def parse_act(text: str) -> ActId | None:
    """The act named at the very start of text, or None."""
    m = _ACT.match(text)
    if m:
        return _from_match(m)
    m = _NAMED.match(text)
    if not m:
        return None
    stop = _STOP.search(text, m.end())
    limit = min(stop.start() if stop else len(text), m.end() + _LINK_SPAN)
    for link in _LINK.finditer(text, m.end(), limit):
        if re.search(r"\bdecret[oi]\b", text[m.end():link.start()], re.I):
            return None  # the title's decree is another one (a ministerial decree, unread)
        a = _ACT.match(text, link.end())
        if a and a.start() < limit:
            return _from_match(a)
    return None


_HREF = re.compile(r"/akn/it/act/([A-Za-z.]+)/[A-Za-z.]+/(\d{4})-(\d{2})-(\d{2})/(\d+)\b")


def akn_kind(name: str) -> str:
    """decretoLegislativo -> decreto.legislativo; regio.decreto stays."""
    return re.sub(r"(?<=[a-z])([A-Z])", lambda m: "." + m.group(1).lower(), name).lower()


def from_akn_href(href: str) -> ActId | None:
    m = _HREF.search(href)
    if not m:
        return None
    kind, y, mo, d, n = m.groups()
    return ActId(akn_kind(kind), int(y), int(n), f"{y}-{mo}-{d}")
