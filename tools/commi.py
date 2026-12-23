"""Comma-level references and the comma table of each article.

A comma reference names one or more commi of an article:
  post-article  "articolo 1136, secondo comma"   "art. 12, commi 2 e 3"
  pre-article   "dal quinto comma dell'art. 1136" "comma 3 dell'articolo 7"
  self          "dal terzo comma"   "comma 4 del presente articolo"
The article and the act come from cite.py, so a comma reference is attached to
an act exactly when the article citation is. A citation of several articles
("artt. 5 e 6, secondo comma") is skipped: which article the comma belongs to
is not certain. A bare comma is taken as a reference to the citing article
only when no other article is cited earlier in the same sentence, and when no
other act follows it ("comma 2 della legge ..."). "ultimo", "penultimo",
"precedente" and "successivo" are not resolved.

The comma table of an article lists its commi in order: the designation from
the AKN <num> when the model has one ("1-bis." -> (1, 2), "01." -> (0, 1)),
else the position (1, 2, 3, ...), and whether the comma is a repeal stub
("COMMA ABROGATO ...").
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cite  # noqa: E402
from desig import LATIN, parse_comma  # noqa: E402

ORDINALS = ["primo", "secondo", "terzo", "quarto", "quinto", "sesto", "settimo", "ottavo", "nono",
            "decimo", "undicesimo", "dodicesimo", "tredicesimo", "quattordicesimo", "quindicesimo",
            "sedicesimo", "diciassettesimo", "diciottesimo", "diciannovesimo", "ventesimo"]
ORD = {w: i + 1 for i, w in enumerate(ORDINALS)}
UNRESOLVED_ORD = {"ultimo", "penultimo"}
LATIN_RE = "|".join(sorted(LATIN, key=len, reverse=True))

_NUM = rf"\d+\s*[°º]?(?:[\s\-]*(?:{LATIN_RE})\b)?"
_ORDW = "|".join(sorted(list(ORD) + list(UNRESOLVED_ORD), key=len, reverse=True))
_ITEM = rf"(?:{_NUM}|(?:{_ORDW})\b)"
_CONJ = r"\s*(?:\be\b|\bed\b|\bo\b)\s*"
_LIST = rf"{_ITEM}(?:\s*,\s*{_ITEM})*(?:{_CONJ}{_ITEM})?"
# "commi 2, 3 e 4", "commi da 1 a 3", "comma 2-bis" ("comma" names exactly one comma)
_AFTER = (rf"\bcommi\s+(?:da\s+(?P<lo>\d+)\s+a\s+(?P<hi>\d+)\b|(?P<list>{_LIST}))"
          rf"|\bcomma\s+(?P<one>{_ITEM})")
# "primo e secondo comma", "1° comma" (a bare number never precedes "comma")
_BITEM = rf"(?:\d+\s*[°º]|(?:{_ORDW})\b)"
_BEFORE = rf"(?<![\w'’])(?P<blist>{_BITEM}(?:\s*,\s*{_BITEM})*(?:{_CONJ}{_BITEM})?)\s+comm[ai]\b"
COMMA_RE = re.compile(rf"{_AFTER}|{_BEFORE}", re.I)
_ITEM_RE = re.compile(_ITEM, re.I)
_RELATIVE = re.compile(r"\s*(?:precedent[ei]|successiv[oi]|seguent[ei]|stesso|medesimo)\b", re.I)
_PRE_LINK = re.compile(r"\s*(?:,\s*)?(?:dell['’]\s*|del\s+|dello\s+)$", re.I)
_STRONG_PRE = re.compile(r"\s*(?:dell['’]\s*|del\s+|dello\s+)$", re.I)  # no comma: "i commi 2 e 3 dell'articolo 233"
# an act named later in the sentence ("articoli 430, secondo comma; 431 a 433; 438 del codice di procedura civile")
_LATER_ACT = re.compile(r"\b(?:del|della|dello|dei|delle|dell['’])\s*(?!presente\b)(?:codice|legge|decreto|regio|"
                        r"testo\s+unico|d\.\s?lgs|d\.\s?l\.|d\.\s?p\.\s?r|costituzione|trattato|regolamento)\b", re.I)
_REPEALED_CODE = re.compile(r"^(?:\S+\s+)?codice\s+(?:abrogato|previgente)\b", re.I)
_OTHER_ACT_AFTER = re.compile(r"\s*,?\s*(?:del|della|dello|dell['’]|dei|degli|delle)\b", re.I)
_PRESENTE_ART = re.compile(r"\s*,?\s*del\s+presente\s+articolo\b", re.I)
_ART_WORD = re.compile(r"\b(?:articol[oi]|artt?\.)", re.I)
_NUMBER_BEFORE = re.compile(rf"\d+(?:[\s\-]*(?:{LATIN_RE}))?(?:\.\d+)?\s*,?\s*$", re.I)
_ANAPHORA_BEFORE = re.compile(
    r"(?:citat|predett|suddett|medesim|stess|richiamat|indicat|menzionat|anzidett)[oaie]\s*$", re.I)
_ACT_BEFORE = re.compile(
    r"\bn\.\s*\d+\s*[:,]\s*(?:(?:a|ad)\s+(?:esclusione|eccezione)\s+(?:dell['’]\s*|del\s+|degli\s+|dei\s+))?$", re.I)
_QUALIFIERS = re.compile(
    r"(?:\s*,?\s*(?:lettera|lettere|lett\.|numero|numeri|n\.|periodo|periodi)\s+[\w\-]+\)?"
    r"|\s*,?\s*(?:primo|secondo|terzo|quarto|ultimo)\s+periodo)*", re.I)
_AFTER_OTHER = re.compile(
    r"\s*,?\s*(?:del|della|dello|dell['’]|dei|degli|delle|di\s+(?:detto|tale|quell|quest|esso))", re.I)
_BARE_NUMBER = re.compile(r"(?<!numero )(?<!numeri )(?<!n\. )\b\d+", re.I)
_SENTENCE_END = re.compile(r"\.\s+(?=[A-Z])|\n")  # a semicolon does not end it: "...dell'articolo 47; del comma 8"
_STUB = re.compile(
    r"^\(*\s*(?:COMMA|COMMI|PERIODO|CAPOVERSO)\s+(?:\w+\s+)?(?:ABROGAT|SOPPRESS|SOSTITUIT)[^a-z]*$")


def comma_desig(s: str):
    """(number, latin rank) of a comma designation, None for 'ultimo'/'penultimo'; comma 01 is (0, 1), and what
    the pair cannot hold ("01-bis") is None (desig.parse_comma)."""
    s = s.strip().lower()
    if s in ORD:
        return (ORD[s], 0)
    if s in UNRESOLVED_ORD:
        return None
    m = re.fullmatch(rf"(\d+)\s*[°º]?(?:[\s\-]*({LATIN_RE}))?\.?", s, re.I)
    if not m:
        return None
    return parse_comma(m.group(1), m.group(2), plain=0)


def is_stub(comma_text: str) -> bool:
    """True when the whole comma says it was repealed or replaced."""
    t = comma_text.strip().rstrip(".").strip()
    return bool(_STUB.match(t)) and len(t) < 300


_LIST_LABEL = re.compile(r"^(?:\(*[A-Za-z0-9]{1,4}(?:-(?:bis|ter|quater))?[\).°]|[-•–])\s")
_CAPITAL = re.compile(r"^\(*\s*[A-ZÀ-Ý]")


def split_old(comma_text: str):
    """Split a blank-line comma of the doc-per-article layout further.

    Amended passages often separate commi by a single line break. A line that
    starts with a capital after a line ending in a full stop starts a new
    comma, unless a list item came first in the same block: then it may be a
    paragraph of that item (c.c. 2652), and the block is marked uncertain, as
    is any other line that starts with a capital. Returns (parts, uncertain).
    """
    lines = comma_text.split("\n")
    parts = [[lines[0]]]
    uncertain = False
    in_list = bool(_LIST_LABEL.match(lines[0].strip()))
    for line in lines[1:]:
        s = line.strip()
        if _LIST_LABEL.match(s):
            in_list = True
        elif _CAPITAL.match(s):
            if parts[-1][-1].rstrip(" )").rstrip().endswith(".") and not in_list:
                parts.append([line])
                continue
            uncertain = True
        parts[-1].append(line)
    return ["\n".join(p) for p in parts], uncertain


def _numbered(article: dict) -> bool:
    nums = article.get("commi_nums")
    return bool(nums) and len(nums) == len(article.get("commi") or []) and any(n.strip() for n in nums)


_INLINE_LABEL = re.compile(
    rf"(?:^|\n)[ \t]*\(*[ \t]*(\d+(?:[ \t]*-[ \t]*(?:{LATIN_RE}))?)\.(?=[ \t]*[(«\"]*[ \t]*(?-i:[A-ZÀ-Ý]))", re.I)


def _numbered_commi(article: dict):
    """(designation, text) of each comma of the paragraph layout. A paragraph
    without <num> whose text starts with "1-bis. " is the comma 1-bis (commi
    added by amendment often come that way); one without any label continues
    the comma before it. A label at the start of a line inside a paragraph
    starts a comma too."""
    out = []
    for num, text in zip(article["commi_nums"], article["commi"]):
        cuts = [(m.start(), comma_desig(m.group(1))) for m in _INLINE_LABEL.finditer(text)]
        segs = []
        first_end = cuts[0][0] if cuts else len(text)
        lead = comma_desig(num) if num.strip() else None
        if text[:first_end].strip() or lead:
            segs.append((lead, text[:first_end]))
        for k, (pos, d) in enumerate(cuts):
            end = cuts[k + 1][0] if k + 1 < len(cuts) else len(text)
            if lead and k == 0 and not text[:first_end].strip() and d == lead:
                segs[-1] = (lead, text[pos:end])  # "<num>1.</num> 1. Testo"
                continue
            segs.append((d, text[pos:end]))
        for d, t in segs:
            if d is None and out:
                out[-1] = (out[-1][0], out[-1][1] + "\n" + t)
            else:
                out.append((d, t))
    return out


_FIRST = ((1, 0), (0, 1))  # what an article's commi start with: comma 1, or a comma 01 put before it


def _labelled(commi: list):
    """Paragraphs without <num> whose commi carry their own labels at line starts:
    "(Rubrica)\n1. Testo\n2. Testo" (Normattiva often gives a whole article as one
    paragraph). Applies when the first label is "1." or "01." and what precedes it is a
    rubric (text not ending like a sentence); returns (rows, certain) or None."""
    if not commi:
        return None
    first = commi[0]
    m = _INLINE_LABEL.search(first)
    if not m or comma_desig(m.group(1)) not in _FIRST:
        return None
    lead = first[:m.start()].strip()
    if lead and lead[-1] in ".;:,":
        return None  # a sentence before "1.": not a rubric
    rows = _numbered_commi({"commi_nums": [""] * len(commi), "commi": [first[m.start():].lstrip("\n")] + commi[1:]})
    return rows, _steady([d for d, _ in rows]) and not any(_ODD_LABEL.search(c) for c in commi)


_ODD_LABEL = re.compile(  # "2 Le parti", "2-bis) Le utenze": a comma label Normattiva wrote wrongly
    rf"(?:^|\n)[ \t]*\(*[ \t]*\d+(?:[ \t]*-[ \t]*(?:{LATIN_RE}))?(?:\)|[ \t])[ \t]*(?-i:[A-ZÀ-Ý])", re.I)
_ITEM_BLOCK = re.compile(rf"^\s*\(*\s*(?:(?:\d+|[a-z]{{1,2}})(?:[\s\-]*(?:{LATIN_RE}))?\)|(?:NUMER[OI]|LETTER[AE])\s)", re.I)
_INNER_BOUNDARY = re.compile(r"\.[ \t]+\(*[ \t]*(?-i:[A-ZÀ-Ý])")


def _steady(ds: list) -> bool:
    """Designations start at 1, or at 01 with 1 after the last of 01, 02, ...; they strictly increase and skip no
    number: a gap may hide a comma."""
    zeros = [d for d in ds if d and d[0] == 0]
    rest = ds[len(zeros):]
    return (bool(rest) and all(rest) and ds == [(0, i + 1) for i in range(len(zeros))] + rest and rest[0][0] == 1
            and all(a < b and b[0] - a[0] in (0, 1) for a, b in zip(rest, rest[1:])))


def _hidden_comma(article: dict) -> bool:
    """In the doc-per-article layout Normattiva sometimes joins commi of an amended
    passage on one line ("... procedimento. La parte che non eccepisce ..."): a
    sentence break inside an amended span may hide a comma."""
    text = article.get("text") or ""
    spans = article.get("amended") or []
    return any(a <= b.start() < e for b in _INNER_BOUNDARY.finditer(text) for a, e in spans)


def comma_texts(article: dict):
    """(commi, certain): [(designation or None, text)] in order, and whether
    the table can be trusted: in the paragraph layout every comma has a
    designation and they strictly increase; paragraphs without <num> that
    carry labels "1.", "2." are read by them (see _labelled); in the
    doc-per-article layout no block was marked uncertain by split_old and no
    line starts with a comma label."""
    commi = article.get("commi") or []
    if not commi:
        return [], False  # no comma text in the model: nothing to count
    if _numbered(article):
        rows = _numbered_commi(article)
        certain = (article.get("commi_reliable", True) and _steady([d for d, _ in rows])
                   and not any(_ODD_LABEL.search(c) for c in commi))
        return rows, certain
    lab = _labelled(commi)
    if lab is not None:
        return lab
    out, certain = [], not _hidden_comma(article)
    for i, c in enumerate(commi):
        parts, unc = split_old(c)
        out += [(None, p) for p in parts]
        certain = (certain and not unc and not _INLINE_LABEL.search(c) and not _ODD_LABEL.search(c)
                   and not (i and _ITEM_BLOCK.match(c)))  # "3) per le cause ...": a list item, not a comma
    return [((i + 1, 0), t) for i, (_, t) in enumerate(out)], certain


def table_certain(article: dict) -> bool:
    return comma_texts(article)[1]


def comma_table(article: dict) -> list:
    """[((number, rank), repealed)] for each comma of the article, in order."""
    rows, _ = comma_texts(article)
    return [(d if d else (i + 1, 0), is_stub(t)) for i, (d, t) in enumerate(rows)]


def _items(m) -> list:
    """Comma designations of a phrase, in order; a list must increase."""
    if m.group("lo"):
        lo, hi = int(m.group("lo")), int(m.group("hi"))
        if m.group("lo").startswith("0") or m.group("hi").startswith("0"):
            return []  # "commi da 01 a 3": which commi 0N the article has, the words do not say
        return [(n, 0) for n in range(lo, hi + 1)] if 0 < lo < hi <= lo + 30 else []
    raw = m.group("list") or m.group("one") or m.group("blist")
    out = [comma_desig(x.group(0)) for x in _ITEM_RE.finditer(raw)]
    if any(d is None for d in out) or any(b <= a for a, b in zip(out, out[1:])):
        return [None]  # "ultimo", or not a list of commi: not resolved
    return out


def _sentence_start(text: str, pos: int) -> int:
    start = 0
    for s in _SENTENCE_END.finditer(text, 0, pos):
        start = s.end()
    return start


_NOVELLA = re.compile(
    r"seguent[ei]\s+modificazioni|\b(?:e'|è|sono|restano|rimangono)(?:\s+o\s+(?:restano|rimangono))?\s+"
    r"(?:sostituit|inserit|aggiunt|soppress|abrogat)[oaie]\b"
    r"[^.;]{0,40}?(?:dal|dalla|dai|dalle|il|la|i|le|gli|seguent)|\ble\s+parole\s*[:«\"<]", re.I)

# An act that implements or executes a code ("Regolamento per l'esecuzione del Codice della
# navigazione", "Norme di attuazione ... del codice di procedura penale"): there "del codice"
# names the parent code, not the act itself.
_SUBSIDIARY = re.compile(r"\b(?:attuazione|esecuzione|transitori[ea]|coordinamento)\b[^.]{0,40}?"
                         r"\b(?:del|al)\s+(?:nuovo\s+)?codice\b", re.I)
_CODE_PHRASE = re.compile(r"(?:(?:del|dello|al|allo|nel|dal)\s+)?(?:presente\s+)?codice\b", re.I)


def predates_target(citing_date: tuple, target_date: tuple, span: list, amended: list) -> bool:
    """True when the citing act is older than the act it cites and the citation is
    not in a passage amended later: it was written for an earlier act of that name."""
    return citing_date < target_date and not any(a <= span[0] < e for a, e in amended)


def subsidiary_act(title) -> bool:
    return bool(title and _SUBSIDIARY.search(title))
_QUOTED = re.compile(r"«[^»]*»|<<.*?>>|“[^”]*”", re.S)


def amends_other_text(text: str) -> bool:
    """True for a provision that rewrites another text ("sono apportate le
    seguenti modificazioni", "il comma 3 e' sostituito dal seguente", "le
    parole «...»"): its article numbers belong to the act being amended,
    which is named earlier, so none of its references is taken."""
    return bool(_NOVELLA.search(text))


def _blank_rubric(text: str) -> str:
    """Blank a rubric printed before "1." (Normattiva sometimes puts the heading,
    with its source notes, in the article text): its citations are notes."""
    m = _INLINE_LABEL.search(text)
    if not m or comma_desig(m.group(1)) not in _FIRST:
        return text
    lead = text[:m.start()].strip()
    if not lead or lead[-1] in ".;:,":
        return text
    return " " * m.start() + text[m.start():]


def _sentence_end(text: str, pos: int, limit: int = 300) -> int:
    e = _SENTENCE_END.search(text, pos, min(len(text), pos + limit))
    return e.start() if e else min(len(text), pos + limit)


def extract_comma_refs(text: str, self_key: str, subsidiary: bool = False) -> list:
    """Comma references in one article text (see the module docstring). In a
    subsidiary act (see subsidiary_act) a citation followed by "del codice" is
    set aside: it names the parent code."""
    if amends_other_text(text):
        return []
    text = _QUOTED.sub(lambda q: " " * len(q.group(0)), text)  # quoted text belongs to another act
    text = _blank_rubric(text)
    out = []
    used = []  # spans of comma phrases already attached to an article
    cites = list(cite._CITE.finditer(text))
    phrases = list(COMMA_RE.finditer(text))

    def prelinked(p, rx=_PRE_LINK):
        return any(p.end() <= c.start() and rx.fullmatch(text, p.end(), c.start()) for c in cites)

    post_of = {}  # comma phrases right after each article citation: "articolo 5, commi 2 e 3"
    for m in cites:
        qual_end = m.end() + cite._qualifiers_end(cite._window(text, m.end()))
        post, last = [], m.end()
        for p in phrases:
            if last <= p.start() and p.end() <= qual_end and not _BARE_NUMBER.search(text, last, p.start()):
                if prelinked(p, _STRONG_PRE):
                    break  # "il comma 1 dell'articolo 232, i commi 2 e 3 dell'articolo 233": 2 and 3 are 233's
                post.append(p)  # contiguous after the article: no other article number in between
                last = p.end()
        post_of[m.start()] = post
    posted = {p.start() for ps in post_of.values() for p in ps}
    for m in cites:
        if m.group("from") or len(list(cite._ONE.finditer(m.group("list")))) != 1:
            continue
        try:
            d = cite.parse_desig(m.group("list").strip())
        except ValueError:
            continue
        before = text[max(0, m.start() - 80):m.start()]
        if _ANAPHORA_BEFORE.search(before) or _ACT_BEFORE.search(before):
            continue  # "citato articolo 5", "legge ..., n. 559: articolo 5"
        key, raw, _gap = cite._act_after(text, m.end(), self_key)
        if raw and _REPEALED_CODE.match(raw.strip()):
            continue  # "dell'articolo 292 del codice abrogato": the 1930 code
        if subsidiary and key == self_key and raw and _CODE_PHRASE.match(raw.strip()):
            continue  # "articolo 13, comma 2 del Codice" in its regolamento: the parent code
        if key == self_key and raw is None and _LATER_ACT.search(text, m.end(), _sentence_end(text, m.end())):
            continue  # an act named later in the sentence may be this article's
        key = cite._rd262(key, d)
        attached = [p for p in phrases if p.end() <= m.start() and (
            _STRONG_PRE.fullmatch(text, p.end(), m.start())
            or (_PRE_LINK.fullmatch(text, p.end(), m.start()) and p.start() not in posted))]
        attached += post_of[m.start()]
        if not attached:
            continue
        commi = [c for p in attached for c in _items(p)]
        ranged = any(p.group("lo") for p in attached)
        used += [(p.start(), p.end()) for p in attached]
        if any(c is None for c in commi) or not commi:
            continue
        s0 = min([m.start()] + [p.start() for p in attached])
        e0 = max([m.end()] + [p.end() for p in attached])
        out.append({"kind": "article", "target_key": key, "article": list(d), "commi": [list(c) for c in commi],
                    "via_range": ranged,
                    "span": [s0, e0], "text": text[max(0, s0 - 60):e0 + 60]})
    for i, p in enumerate(phrases):
        if any(s <= p.start() < e for s, e in used) or p.start() in posted or prelinked(p):
            continue
        if _RELATIVE.match(text, p.end()):
            continue
        if _ANAPHORA_BEFORE.search(text[max(0, p.start() - 40):p.start()]):
            continue  # "citato comma 2-sexies", "sopra indicato comma 11"
        q_end = _QUALIFIERS.match(text, p.end()).end()
        explicit = _PRESENTE_ART.match(text, q_end)
        if not explicit:
            if _AFTER_OTHER.match(text, q_end):
                continue  # "comma 2 della legge ...", "comma 2-bis, lettera b) del medesimo articolo 679"
            start = _sentence_start(text, p.start())
            if any(start <= c.start() < p.start() for c in cites) or _ART_WORD.search(text, start, p.start()):
                continue  # the comma may belong to the article cited before it
            if _NUMBER_BEFORE.search(text[max(0, p.start() - 40):p.start()]):
                continue  # "615, secondo comma": an article number the citation pattern missed
            nxt = phrases[i + 1] if i + 1 < len(phrases) else None
            if nxt and nxt.start() - p.end() <= 60 and nxt.start() <= _sentence_end(text, p.end()) and prelinked(nxt):
                continue  # "dal comma 4 ovvero quella prevista dal comma 6 dell'articolo 292"
        commi = _items(p)
        if not commi or any(c is None for c in commi):
            continue
        out.append({"kind": "self", "target_key": self_key, "article": None, "commi": [list(c) for c in commi],
                    "via_range": bool(p.group("lo")),
                    "span": [p.start(), p.end()], "text": text[max(0, p.start() - 60):p.end() + 60]})
    out.sort(key=lambda r: r["span"][0])
    return out
