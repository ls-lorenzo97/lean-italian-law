"""The short name that an act gives to another act, and the act that the name means from there on.

    names = Names(); names.read(where, t, act_at, quoted)    every comma of the act, in order: the names given in it
    names.at(where, t, w)                                    the act that the words at w name, as refs.act_at gives it, or None

A name is given in two ways:
- after the act: "la legge regionale 11 agosto 2014, n. 16 (Norme regionali in materia di attivita' culturali), di seguito denominata legge";
- in a list of definitions: "a) decreto: il decreto legislativo 5 febbraio 1997, n. 22", "per \u00ablegge\u00bb si intende la legge ...".

After that "l'articolo 21 della legge" is an article of that act. The words must be the name and no more: "della legge di stabilita'",
"della legge statale" are of another law. A name holds from where it is given on, until the act gives it to another one. Words between
quotation marks are of the act they are written into, so they neither give a name nor use one.

A name whose act the words do not say for sure is kept with no act (UNRES): what stood under it before no longer does.
"""
import bisect
import re

UNRES = "@unresolved"

_HEADS = (r"legge|decreto[\s\-]+legge|decreto\s+legislativo|decreto|codice|testo\s+unico|regolamento|"
          r"d\.\s?lgs\.?|d\.\s?l\.|t\.\s?u\.|l\.\s?[rp]\.|d\.\s?p\.\s?r\.")
_LETTERS = r"(?-i:(?!(?:A[DI]|ALL[AEO]?|AL|AGLI|ARTICOLO)\b)[A-Z]{2,8})\b"  # not "IN SEGUITO ALLE ALLUVIONI"
_QUOTE, _CLOSE = "[\u00ab\u201c\"\u201d\u2018'\u2019]", "(?:[\u00bb\u201d\"]|[\u2019'](?!\\w))"
_ON = (r"(?:\b(?:di|in|nel)\s+(?:seguito|prosieguo|appresso)\b|\bd['\u2019]\s*ora\s+(?:in\s+(?:avanti|poi)|innanzi)\b|\bper\s+brevit[a\u00e0]['\u2019]?(?!\w))")
_WAY = (r"(?:(?:anche|pi[u\u00f9]|solo|soltanto|semplicemente|brevemente|per\s+brevit[a\u00e0]['\u2019]?|in\s+breve|come|"
        r"(?:nel|del)\s+(?:testo|(?:presente|seguito\s+del\s+presente)\s+\w+|corso\s+del\s+presente\s+\w+))(?!\w)\s*,?\s*)*")
_GIVEN = re.compile(
    rf"{_ON}\s*,?\s*{_WAY}(?:(?:denominat|indicat|definit|chiamat|citat|richiamat)(?P<g>[oaie])\b\s*)?{_WAY}:?\s*(?:(?:il|la)\s+)?"
    rf"(?P<q>{_QUOTE})?\s*(?P<head>(?:{_HEADS})(?!\w)|{_LETTERS})", re.I)
_LISTED = re.compile(
    r"(?:^|(?<=[;:.,])|(?<=\))|(?<=\s)(?=per\s)|(?<=[\"\u201c])(?=per\s))\s*(?:\d+\)|[a-z]{1,2}(?:[\s-]?(?:bis|ter|quater))?\))?\s*(?:per\s+)?"
    rf"(?P<q>{_QUOTE})?\s*(?P<name>(?:{_HEADS})(?!\w)(?:\s+[^\u00ab\u00bb\u201c\u201d\";:,.()\d]{{1,45}}?)?|{_LETTERS})\s*(?:{_CLOSE})?\s*"
    r"(?::|,|=|\s(?=si\s)|\s(?=s['\u2019]))\s*(?:(?:si|s['\u2019])\s*intend(?:e|ono)\s*:?\s*)?(?:(?:il|la)\s+|l['\u2019]\s*)", re.I)
_BACK = r"(?:(?:sopra)?citat|medesim|stess|predett|suddett|sopraddett|richiamat|menzionat)[oa]"
_PREP = r"(?:(?:del|della|dello|al|alla|allo|dal|dalla|dallo|nel|nella|nello)\s+|(?:dell|all|dall|nell)['\u2019]\s*)?"
_LEAD = re.compile(rf"\s*{_PREP}(?:{_BACK}\s+)?{_QUOTE}?\s*", re.I)
_TRAIL = re.compile(rf"(?:\s*{_CLOSE})?(?:\s+{_BACK}\b)?", re.I)
# the name ends where the clause goes on: "della legge, sono", "della legge e del regolamento", "del Codice si applicano". Another word after
# it makes it another name: "legge di stabilita'", "legge statale", "legge n. 5", "codice della strada"
_ENDS = re.compile(
    r"\s*(?:$|[,;.:)\]\u00bb\u201d\"/]|\((?!\s*(?:n\b|\d))|(?:e|ed|o|od|ovvero|oppure|nonch[e\u00e9]|come|che|con|in|nei|nel|nella|nelle|negli|al|alla|allo|ai|alle|agli|"
    r"dal|dalla|dallo|dai|dalle|dagli|da|entro|si|sono|\u00e8|ha|hanno|non|pu\u00f2|puo|possono|deve|devono|viene|vengono|qualora|anche|ove|se|il|lo|la|i|gli|le|un|una|"
    r"salv[oaie]|ferm[oaie]|sia|siano|quando|secondo|mediante|tramite|previa|previo|senza|ma|purch[e\u00e9]|nonche|\w{3,}(?:ono|ano))(?!\w)|(?:e|l|un|all|nell|dall|puo)['\u2019])", re.I)
_AMENDER = re.compile(r"(?:modificat|introdott|inserit|sostituit|aggiunt|integrat|convertit|aggiornat)[oaie]\b[^;:.]{0,40}$", re.I)
# "come modificato dal D.Lgs. 7 dicembre 1993, n. 517, e dal D.Lgs. 19 giugno 1999, n. 229": the acts are blanked
_AMENDERS = re.compile(r"(?:modificat|introdott|inserit|sostituit|aggiunt|integrat|convertit|aggiornat)[oaie]\b"
                       r"(?:[\s,]|\b(?:dal|dalla|dai|dalle|con|e|ed|nonch[e\u00e9]|poi|successivamente)\b)*$", re.I)
_PAIRS = re.compile("\\([^()]*\\)|\u00ab[^\u00ab\u00bb]*\u00bb|\u201c[^\u201c\u201d]*\u201d|\"[^\"]*\"")
_STARTS = re.compile(r"(?<![\w.])(?=(?:legge|decreto|regio|regolamento|dlgs|dpr|codice|testo)(?!\w)|[ldr]\.)", re.I)
_SPAN = 600  # how far before its name the act may be: its title stands between
_PLAIN = re.compile(r"[\s,:;\-\u2013]*(?:(?:e|ed)\s+(?:successiv|ss\.|s\.)[^,;]*|e\s*s\.\s?m\.\s?i\.?|(?:come\s+)?(?:da\s+ultimo\s+)?(?:modificat|integrat)[oa]\b[^;]*|"
                    r"(?:recante|concernente|in\s+materia\s+di)\b[^;]*)?[\s,:\-\u2013(]*", re.I)
_OF_IT = re.compile(r"\b(?:di\s+cui|sensi|previst\w+|istituit\w+|disciplinat\w+|individuat\w+|definit\w+|dispost\w+|stabilit\w+|ratificat\w+|res[ao]\s+esecutiv[ao])\s"
                    r"(?:[^;,]|,\s+(?:comm|letter|numer)){0,200}$", re.I)
_A_TEXT = re.compile(r"\b(?:codice|testo\s+unico|t\.\s?u\.|regolamento)\b[^;]*$", re.I)
_GIVES_IT = re.compile(r"\bregolamento\b[^;]*?\b(?:di\s+cui|(?:approvat|emanat|adottat|emess)[oa])\s+(?:con|dal|al)\s+(?:il\s+|proprio\s+)?$", re.I)


def _letters(name: str) -> bool:
    """Whether the name is letters alone: "CAD"."""
    return name.isalpha() and name.isupper()


def _plain(name: str) -> str:
    name = " ".join(name.replace("\u2019", "'").split()).strip(" ,;:.-\u2013")
    return name if _letters(name) else name.lower()


def _fits(name: str, kind: str) -> bool:
    """Whether an act of this kind can be called so."""
    n = name.lower()
    if n.startswith(("decreto legge", "decreto-legge", "d.l")) and not n.startswith("d.lgs"):
        return kind == "decreto.legge"
    if n.startswith(("decreto legislativo", "d.lgs", "d. lgs")):
        return kind.startswith("decreto.legislativo")
    if n.startswith("decreto"):
        return "decreto" in kind
    if n.startswith(("legge", "l.")):
        return kind.startswith("legge")
    return True


def _kind(key: str, how: tuple) -> str:
    said = key if ":" in key else how[-1] if isinstance(how[-1], str) else ""
    return said.split(":")[0]


def _blank(t: str) -> str:
    """t with the words between brackets or quotation marks blanked: they are the title of an act."""
    for _ in range(3):
        t = _PAIRS.sub(lambda m: " " * len(m.group(0)), t)
    return t


def _acts(t: str, start: int, end: int, act_at) -> list:
    """The acts named in t[start:end] outside brackets and quotation marks: [(start, end, key, kind)]."""
    said, out, last = " " * start + _blank(t[start:end]), [], start
    for m in _STARTS.finditer(said, start):
        if m.start() < last:
            continue
        r = act_at(t[:end], m.start())
        if r and ":" in _colon(r):
            last = r[2]
            out.append((m.start(), r[2], r[0] if _same_day(r) else UNRES, _kind(r[0], r[1])))
    return out


def _same_day(r: tuple) -> bool:
    """Whether the act has the day that the words give: "regolamento regionale 20 settembre 2011, n. 11" where number 11 is of 4 October."""
    days = [re.search(r":(\d{4}-\d\d-\d\d);", x) for x in (r[0], r[1][-1]) if isinstance(x, str)]
    return len(days) < 2 or None in days or days[0][1] == days[1][1]


def _colon(r: tuple) -> str:
    return r[0] if ":" in r[0] else r[1][-1] if isinstance(r[1][-1], str) else ""


def _antecedent(t: str, at: int, name: str, gender, act_at) -> str:
    """The act that a name given at t[at] is of, or UNRES."""
    start = max(0, at - _SPAN)
    said = " " * start + _blank(t[start:at])
    # not in the sentence or the item before
    cut = [m.end() for m in re.finditer(r";|(?<=[a-z\u00e0-\u00f9]{3})\.\s+(?=[A-Z])", said)]
    start = max([start, *cut])
    head = re.match(r"[a-z.]+", name.lower()).group(0) if not _letters(name) else ""
    loose = head in ("legge", "decreto") or name.lower().startswith(("l.", "d."))
    if gender in ("i", "e") or gender and head and (gender == "a") != head.startswith(("legge", "l.")):
        return UNRES
    acts = _acts(t, start, at, act_at)
    bare = said
    for s, e, _, _ in acts:
        bare = bare[:s] + " " * (e - s) + bare[e:]
    for s, e, key, kind in reversed(acts):
        if _AMENDER.search(said, max(start, s - 60), s) or _AMENDERS.search(bare, start, s):
            said = said[:s] + " " * (e - s) + said[e:]  # "come modificata dalla l.r. 7 maggio 2008, n. 5"
            continue
        between = said[e:at]
        if not _fits(name, kind):
            if loose:
                continue
            return UNRES
        if loose:
            return UNRES if re.search(rf"\b{head}\b", between, re.I) else key
        if not _PLAIN.fullmatch(between):
            return UNRES
        if head == "regolamento":
            return key if kind.startswith("regolamento") or kind.startswith("decreto") and (
                re.match(r"regolamento\b", said[s:e], re.I) or _GIVES_IT.search(said, start, s)) else UNRES
        if not head and gender == "a" and not kind.startswith("legge"):
            return UNRES  # "la posta certificata di cui al decreto ..., di seguito denominata PEC"
        if not head and _OF_IT.search(said, start, s) and not _A_TEXT.search(said, max(start, s - 200), s):
            return UNRES  # "il Fondo di cui alla legge ..., di seguito FUS"
        return key
    return UNRES


def given(t: str, act_at) -> list:
    """The names that t gives: [(where it holds from, name, act, where t says so)]."""
    out = []
    for m in _GIVEN.finditer(t):
        end, name = m.end("head"), m.group("head")
        if m.group("q"):
            close = re.compile(_CLOSE).search(t, end, end + 60)
            if close:
                end, name = close.end(), t[m.start("head"):close.start()]
        elif not _letters(name) and not _ENDS.match(t, end):
            more = re.compile(r"(?:\s+[^\s,;:.()\u00ab\u00bb\u201c\u201d\"]+){1,6}(?=\s*(?:[,;:.()\u00ab\u00bb\u201c\u201d\"]|$|-|\u2013))").match(t, end)
            if not more:
                continue
            end = more.end()
            name = t[m.start("head"):end]
            if re.search(r"\s\w$", name):
                continue  # "decreto legislativo n. 7", read by its number
        out.append((end, _plain(name), _antecedent(t, m.start(), _plain(name), m.group("g"), act_at), m.start()))
    for m in _LISTED.finditer(t):
        r = act_at(t, m.end())
        name = _plain(m.group("name"))
        if r and ":" in _colon(r) and _fits(name, _kind(r[0], r[1])):
            out.append((r[2], name, r[0] if _same_day(r) else UNRES, m.end()))
    return sorted(out)


def _named(name: str, t: str, s: int):
    """Where the name ends that stands at s: None if it does not stand there, 0 if more words make it another one."""
    words = r"\s+".join(map(re.escape, name.split())).replace("'", "['\u2019]") + (r"\.?" if "." in name else "") + r"(?!\w)"
    said = re.compile(words, 0 if _letters(name) else re.I).match(t, s)
    if not said:
        return None
    end = _TRAIL.match(t, said.end()).end()
    return end if _ENDS.match(t, end) else 0


_KINDS = {"legge": r"legge\b|l\.", "l": r"legge\b|l\.", "decreto": r"decreto\b|d\.", "d": r"decreto\b|d\.", "testo": r"testo\s+unico|t\.\s?u\.", "t": r"testo\s+unico|t\.\s?u\."}


def _another(name: str, t: str, w: int) -> bool:
    """Whether the last act of the same kind named before w is another one: "della legge n. 241 ... e dell'articolo 9 della legge stessa"."""
    head = re.match(r"\w+", name)[0]
    last = [m.start() for m in re.finditer(rf"(?<![\w.])(?:{_KINDS.get(head, re.escape(head))})", t[:w], re.I)]
    return bool(last) and not _named(name, t, last[-1])


class Names:
    """The names an act has given so far."""

    def __init__(self):
        self.of = {}  # name -> [(where it was given, act)]

    def read(self, where: tuple, t: str, act_at, quoted=()) -> None:
        for end, name, key, at in given(t, act_at):
            if (key != UNRES or name in self.of) and not any(a <= at < b for a, b in quoted):
                self.of.setdefault(name, []).append(((*where, end), key))

    def __bool__(self) -> bool:
        return bool(self.of)

    def at(self, where: tuple, t: str, w: int):
        """(act, how, end) of the name at w, or None."""
        s = _LEAD.match(t, w).end()
        for name in sorted(self.of, key=len, reverse=True):
            end = _named(name, t, s)
            if end is None:
                continue
            if not end or re.search(_BACK, t[w:s] + t[end - 12:end], re.I) and _another(name, t, w):
                return None
            places = self.of[name]
            i = bisect.bisect_right([p for p, _ in places], (*where, w))
            return (places[i - 1][1], ("name", name), end) if i and places[i - 1][1] != UNRES else None
        return None


# a comma that gives a name has one of these
TRIGGER = re.compile(rf"{_ON}|{_CLOSE}?\s*(?::|,|=|(?:si|s['\u2019])\s*intend\w+)\s*(?:il\s+|la\s+|l['\u2019]\s*)(?:legge|decreto|regio|regolamento|codice|testo|l\.|d\.)", re.I)
