"""What a Region's own later laws repealed, for the Regions whose source gives the text as published and no status.

A bulletin does not say that a law was repealed; the law that repealed it does: "Sono abrogati: a) la legge regionale 9 settembre
1999, n. 40; b) il comma 3 dell'articolo 5 della legge regionale 13 aprile 2001, n. 11". clauses() reads such words in every comma
of a law and gives what they repeal: a whole law, an article or a comma.

It reads only what it reads whole. A sentence, or an item of its list, is first written with one sign for each act, for each article
that the reading of references finds in it and for each title in brackets or quotation marks; what is left must be the words of a
repeal and nothing else. Words of a comma ("le lettere b) e c)"), a division ("il titolo VII"), an exception, a condition or a day
that the clause does not give leave it unread.

  python3 -I tools/regions/own_repeals.py      reads the laws of these Regions -> results/regions/repeal-clauses.csv

Of the Province of Bolzano, whose database gives the status of its acts and lacks some of them, all the acts are read (MIXED).

region_index.load() puts the rows over the index, so the laws that cite a repealed one are judged as they are for a Region that gives
the status. A clause is left out where a later law writes the article again or brings the law back.
"""
import argparse
import csv
import datetime as dt
import gzip
import json
import multiprocessing
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "state"), os.path.dirname(HERE)]
import region_refs  # noqa: E402
from commi import LATIN_RE  # noqa: E402
from desig import show  # noqa: E402

R = region_refs.R

ACT, ART, TITLE = "\ue000", "\ue001", "\ue002"

# --- the words of a repeal ---------------------------------------------------------------

_ORDINALS = "primo secondo terzo quarto quinto sesto settimo ottavo nono decimo".split()
_ORD = "(?:" + "|".join(_ORDINALS) + ")"
_TOO = "nonch[e\u00e9\u00e8]['\u2019]?"
_COMMA_OR_AND = r"(?:\s*,\s*(?:ed?\s+)?|\s+ed?\s+)"
_ONE = rf"(?:dal?\s+\d+\s+al?\s+\d+|\d+(?:\s*[-.]?\s*(?:{LATIN_RE})\b)?)"
_COMMI = (rf"(?:(?:(?:il|i|l['\u2019])\s*)?(?:{_ORD}(?:{_COMMA_OR_AND}{_ORD})*\s+comm[ai]|comm[ai]\s+(?:{_ORD}(?:{_COMMA_OR_AND}{_ORD})*\b|{_ONE}(?:{_COMMA_OR_AND}{_ONE})*)))")
_AND = rf"(?:\s*[,;]\s*(?:(?:ed?|{_TOO})\s+)?|\s+(?:ed?|{_TOO}|e\s+inoltre)\s+|\s+)"
_ARTICLE = r"(?:(?:(?:il|lo|la|i|gli|le|dell['\u2019]|del|degli|l['\u2019])\s*)?(?:articol[oi]|artt?\.?)\s*)"
# "l'articolo 40, commi da 3 a 5", "il comma 3 e il comma 4 dell'articolo 5"
_UNIT = rf"(?:{_COMMI}(?:{_AND}{_COMMI})*\s*,?\s*{_ARTICLE}{ART}|{_ARTICLE}?{ART}(?:\s*,?\s*{_COMMI})?)"
_NAMED = rf"(?:\s*,?\s*(?:(?:recant[ei]|concernent[ei]|intitolat[ao]|dal\s+titolo|avente\s+ad\s+oggetto)\s*:?\s*)?{TITLE}|\s+recant[ei]\s*:?\s*(?=$|[;,.]))"
# "come sostituito dall'articolo 2 della legge ...", "e successive modificazioni"
_DONE = r"(?:modificat|sostituit|integrat|aggiunt|inserit|introdott|rettificat)[oaie]"
_BY = (rf"(?:\s*,?\s*(?:ed?\s+)?(?:cos[i\u00ec]['\u2019]?\s+)?(?:(?:come|gi[a\u00e0]['\u2019]?)\s+)?(?:da\s+ultimo\s+|successivamente\s+)?{_DONE}(?:\s+ed?\s+{_DONE})?\s+"
       rf"(?:da(?:l|ll['\u2019]|lla|lle|i|gli)?\s*)?(?:{_UNIT}(?:{_AND}{_UNIT})*\s*,?\s*)?{ACT}{_NAMED}?"
       rf"(?:{_AND}(?:da(?:l|lla|lle|gli)?\s*)?{ACT}{_NAMED}?)*)")
_CHANGES = r"(?:modific\w+|integrazion\w+|variazion\w+|aggiunt\w+)"
_LATER = rf"(?:\s*,?\s*(?:ed?\s+)?(?:(?:sue\s+)?(?:successive|seguenti)\s+)?{_CHANGES}(?:\s*(?:ed?|,)\s*{_CHANGES})?)"
_TAIL = rf"(?:{_NAMED}|{_BY}|{_LATER}|\s*,)*"
_OF_LAW = rf"{_UNIT}(?:{_AND}{_UNIT})*\s*,?\s*{ACT}{_TAIL}"
_KIND = r"(?:legg[ei](?:\s+(?:regional|provincial)[ei])?|regolament[oi](?:\s+regional[ei])?)"
_LAW = (rf"(?:(?:il|la|i|le|gli)\s+)?(?:(?:seguenti|precedenti)\s+)?(?:{_KIND}\s*:?\s*)?(?:{TITLE}\s*,?\s*)?"
        rf"(?:(?:emanat|approvat|adottat)[oi]\s+con\s*(?:(?:il|i)\s+)?)?{ACT}{_TAIL}")
_REST = (rf"(?:\s*,?\s*(?:ed?|{_TOO})\s+(?:tutte\s+le|ogni)(?:\s+altr[ae])?\s+(?:disposizion[ei]|norm[ae])(?:\s+(?:di\s+legge|legislativ[ae]|regional[ei]|comunque|anch[e']))*\s+"
         r"(?:in\s+contrasto|incompatibil[ei])\s+con\s+(?:la|le|il|i)\s+(?:norme\s+della\s+|disposizioni\s+della\s+)?present[ei](?:\s+(?:legge|articolo|comma|regolamento))?)")
_ITEM = re.compile(rf"[\s,]*(?:{_OF_LAW}|{_LAW})(?:{_AND}(?:{_OF_LAW}|{_LAW}))*{_REST}?\s*(?:,?\s*(?:ed?|{_TOO}))?[\s;,._]*", re.I)

_ADVERB = (r"(?:altres[i\u00ec]['\u2019]?|inoltre|quindi|pertanto|conseguentemente|espressamente|comunque|cos[i\u00ec]|anche|contestualmente|integralmente|"
           r"infine|(?:o|e)\s+restano)")
_IS = (r"(?<!\w)(?:\u00e8|\u00e9|\u00c8|\u00c9|e['\u2019`]|sono|restano|resta|vengono|viene|(?:si\s+)?intend(?:e|ono)(?:si)?|(?:\u00e8|sono)\s+da\s+intendersi)")
_VERB = re.compile(rf"{_IS}(?:\s*,?\s*{_ADVERB}\s*,?)*\s+abrogat[oaie]\b", re.I)
_TITLED = re.compile(r"\s*(?:norme\s+abrogate|abrogazion[ei](?:\s+di\s+(?:norme|leggi))?)\s*[.:-]?\s*", re.I)

_MONTH = "|".join(region_refs.common.MONTHS)
_DATE = rf"(?:1\s*[\u00b0\u00ba]|primo|\d{{1,2}})\s+(?:{_MONTH})\s+\d{{4}}"
_FROM = r"(?:a\s+(?:decorrere|far\s+(?:data|tempo)|partire)|con\s+(?:effetto|decorrenza))"
_WHEN = re.compile(
    rf"\s*(?:{_FROM}\s+(?P<bare>{_DATE})|(?:{_FROM}\s*)?(?:da(?:l|lla|ll['\u2019])?|al(?:la|l['\u2019])|con\s+l['\u2019])\s*"
    rf"(?:(?:giorno\s+|data\s+del\s+)?(?P<day>{_DATE})|(?:esercizio|anno)(?:\s+finanziario)?\s+(?P<year>\d{{4}})(?!\s*[-/\d])|"
    r"(?:(?:stessa\s+)?data\s+(?:di|dell['\u2019])\s*)?entrata\s+in\s+vigore\s+(?:della\s+presente\s+(?:legge|disposizione)|di\s+questa\s+legge|del\s+presente\s+(?:regolamento|decreto))))", re.I)

_HEAD = re.compile(
    r"[\s,]*(?:(?:le\s+seguenti\s+(?:leggi(?:\s+(?:regionali|provinciali))?|disposizioni(?:\s+(?:legislative|normative|regionali|di\s+legge))*|norme)|"
    r"i\s+seguenti\s+(?:articoli|regolamenti(?:\s+regionali)?|provvedimenti(?:\s+legislativi)?))?\s*:|"
    r"(?:tutte\s+)?le\s+(?:norme|disposizioni)\s+(?:\w+\s+){0,4}?(?:incompatibili|in\s+contrasto)[^:\ue000\ue001]*?in\s+particolare\s*[,:]?"
    r"(?:\s+le\s+seguenti(?:\s+(?:leggi(?:\s+regionali)?|disposizioni))?\s*:)?)\s*", re.I)
_MARK = re.compile(r"\s*(?:(?:[a-z]{1,2}(?:[ -]?(?:bis|ter|quater))?|\d{1,3}(?:\.\d{1,2})?)\s*\)|[-\u2013\u2022*])\s*", re.I)
_SPLIT = re.compile(r"[;\n]")

_CHANGED = r"(?:(?:sono|vengono)\s+(?:apportate|introdotte)\s+le\s+seguenti\s+(?:modific\w+|variazioni)(?:\s+(?:e|ed)\s+integrazioni)?)\s*:\s*"
_CHANGES_ARTICLE = re.compile(rf"\s*All['\u2019]\s*(?:articolo|art\.?)\s*{ART}\s*,?\s*{ACT}{_TAIL}\s*,?\s*{_CHANGED}", re.I)
_CHANGES_LAW = re.compile(rf"\s*(?:Alla\s+)?{ACT}{_TAIL}\s*,?\s*{_CHANGED}", re.I)
_CHANGES_AT = re.compile(rf"\s*Sono\s+apportate\s+le\s+seguenti\s+modific\w+\s+all['\u2019]\s*(?:articolo|art\.?)\s*{ART}\s*,?\s*{ACT}{_TAIL}\s*:\s*", re.I)
_OF_ONE_LAW = re.compile(rf"\s*(?:le\s+)?(?:seguenti\s+)?(?:disposizioni|norme)\s*{ACT}{_TAIL}\s*:\s*", re.I)
_UNITS = re.compile(rf"\s*{_UNIT}(?:{_AND}{_UNIT})*[\s;,._]*", re.I)
_IN_ARTICLE = re.compile(rf"\s*({_COMMI}(?:{_AND}{_COMMI})*)\s+(?:\u00e8|e['\u2019]|sono)\s+abrogat[oi][\s;,._]*", re.I)
_IN_LAW = re.compile(rf"\s*{_UNIT}(?:{_AND}{_UNIT})*\s+(?:\u00e8|e['\u2019]|sono)\s+abrogat[oi][\s;,._]*", re.I)

# a title in brackets that is no title
_EXCEPT = re.compile(r".{0,20}\b(?:eccezione|eccetto|escluso|esclus[aie]|esclusione|limitatamente|salvo|salva|tranne|relativamente|parte|articol[oi]\s+\d+|art)\b", re.I | re.S)


_LEFT_OUT = re.compile(r"\b(?:eccezione|eccetto|esclus\w+|limitatamente|salv[oaie]|tranne|relativamente)\b", re.I)


# --- a comma with signs ------------------------------------------------------------------

_SHORT = {"nn", "art", "artt", "lgs", "lett", "co", "dpr", "dl", "lr", "reg", "prov", "cost"}
_PAIRS = {"(": ")", "\u201c": "\u201d", "\u00ab": "\u00bb", '"': '"', "[": "]"}


def _closed(t: str, a: int, b: int) -> tuple:
    """(spans, since): what stands in brackets or quotation marks, and where the one begins that is not closed."""
    out, stack, since = [], [], 0
    for i in range(a, b):
        if stack and t[i] == stack[-1]:
            stack.pop()
            if not stack:
                out.append((since, i + 1))
        elif t[i] in _PAIRS:
            if not stack:
                since = i
            stack.append(_PAIRS[t[i]])
    return out, since if stack else None


def titles(t: str, a: int, b: int):
    """The spans in brackets or quotation marks. Of a list, the line with one that is not closed is a title up to its end, or as a whole
    where more words follow. None where the first line leaves out something in what is not closed."""
    out, since = _closed(t, a, b)
    if since is None:
        return out
    out, at = [], a
    for line in t[a:b].split("\n"):
        spans, since = _closed(t, at, at + len(line))
        if since is not None:
            if at == a:  # "(Modificazioni alla legge ... (Istituzione dell'agenzia), sono abrogati": the last one closes them all
                last = max(t.rfind(c, since, at + len(line)) for c in ")\u201d\u00bb")
                if t[since] == '"' or last < 0 or _LEFT_OUT.search(t[since:last]):
                    return None
                out, at = spans + [(since, last + 1)], at + len(line) + 1
                continue
            rest = re.search(r"[^)\]\u201d\u00bb]*$", t[since:at + len(line)])[0]
            closed = len(rest) < at + len(line) - since
            spans = spans + [(since, at + len(line))] if t[since] != '"' and not (re.search(r"\w", rest) if closed else _LEFT_OUT.search(rest)) else [(at, at + len(line))]
        out += spans
        at += len(line) + 1
    return out


def sentences(t: str) -> list:
    """(start, end) of each sentence: "n. 3", "D.L." and "art. 5" end none, and no title does."""
    away, cuts = titles(t, 0, len(t)) or [], [0]
    for m in re.finditer(r"(\w*)\.\s+(?=[\"\u00ab\u201cA-Z\u00c8\u00c9])", t):
        if (m[1].isdigit() or len(m[1]) > 1 and m[1].lower() not in _SHORT) and not any(s < m.end() < e for s, e in away):
            cuts.append(m.end())
    return list(zip(cuts, cuts[1:] + [len(t)]))


_PART_OF_ACT = re.compile(r"\b(?:articol[oi]|artt?\.|comm[ai]|letter[ae]|cap[oi]|titol[oi]|sezion[ei]|part[ei]|allegat[oi]|tabell[ae])\b", re.I)
_BARE = re.compile(rf"(\d{{1,2}}|1\s*[\u00b0\u00ba])\s+({_MONTH})\s+(\d{{4}})\s*,?\s*n\.?\s*(\d+)", re.I)


def bare_acts(t: str, a: int, b: int, region: str) -> list:
    """The laws that a list names by date and number alone, after "le leggi regionali"."""
    m = re.compile(r"leggi\s+(?:regionali|provinciali)\b", re.I).search(t, a, b)
    return [(x.start(), x.end(), region_refs.REG["dn"].get((region, region_refs.common.date_it(x[1].rstrip(" \u00b0\u00ba"), x[2], x[3]), x[4]), "@absent"))
            for x in _BARE.finditer(t, m.end(), b) if not re.search(r"\w\s*$", t[max(a, x.start() - 30):x.start()]) or
            re.search(r"(?:\bregionali|\bprovinciali|\bed?|\))\s*$", t[a:x.start()], re.I)] if m else []


def signs(t: str, a: int, b: int, refs: list, said: list):
    """(words, found): a sentence with a sign for each act, article and title, and what each act or article is. None where a title
    is not closed or is no title ("(ad eccezione dell'articolo 5)"), and where the source's link to an act holds an article of it too, but
    for a link within which the words name the same act; of a list, only the line that has one is left out."""
    said = [x for x in said if not (_PART_OF_ACT.search(t[x[0]:x[1]]) and any(x[0] < y[0] < x[1] and (y[2] == x[2] or not _held(x[2])) for y in said))]
    away = titles(t, a, b)
    if away is None:
        return None
    for s in [s for s, e in away if t[s] == "(" and _EXCEPT.match(t[s + 1:e])] + [s for s, e, _ in said if a <= s < b and _PART_OF_ACT.search(t[s:e])]:
        start, end = t.rfind("\n", a, s) + 1, t.find("\n", s, b)
        if start == 0:
            return None
        end = b if end < 0 else end
        away = sorted([x for x in away if x[1] <= start or x[0] >= end] + [(start, end)])
    spans = [(s, e, None) for s, e in away]
    ranges = {}  # "da 18 a 23": one sign for the six references that it gives
    for r in refs:
        if r["d"] is not None:
            ranges.setdefault(tuple(r["item"]), []).append(r)
    spans += [(s, e, (what, x)) for s, e, what, x in [(s, e, "act", key) for s, e, key in said] + [(*at, "art", {**rs[0], "range": [r["d"] for r in rs]}) for at, rs in ranges.items()]
              if a <= s and e <= b and not any(x1 <= s < y1 for x1, y1 in away)]
    out, at, found = [], a, []
    for s, e, what in sorted(spans, key=lambda x: (x[0], -x[1])):
        if s >= at:
            out += [t[at:s], ACT if what and what[0] == "act" else ART if what else TITLE]
            found += [what] if what else []
            at = e
    return "".join(out + [t[at:b]]), found


def commi_said(words: str) -> list:
    """The commi of a stretch: "commi 1, 2 bis e da 4 a 6", "secondo e terzo comma"."""
    out = [str(_ORDINALS.index(o.lower()) + 1) for o in re.findall(rf"\b{_ORD}\b", words, re.I)]
    for m in re.finditer(rf"dal?\s+(\d+)\s+al?\s+(\d+)|(\d+)(?:\s*[-.]?\s*({LATIN_RE})\b)?", words, re.I):
        out += [str(n) for n in range(int(m[1]), int(m[2]) + 1)] if m[1] else [m[3] + (f"-{m[4].lower()}" if m[4] else "")]
    return out


# the commi between two articles are of the one before, unless "dell'articolo" follows them: "l'articolo 6, i commi 4 e 6 dell'articolo 8"
_OF_THE_NEXT = rf"{_AND}(?:{_COMMI}|(?=il?\s){_COMMI}(?:{_AND}{_COMMI})+)\s*,?\s*(?:dell['\u2019]|degli|del)\s*(?:articol[oi]|artt?\.?)\s*{ART}"
_PIECE = re.compile(rf"(?P<by>{_BY})|(?P<before>{_COMMI}(?:{_AND}{_COMMI})*)\s*,?\s*{_ARTICLE}{ART}|{ART}(?:(?!{_OF_THE_NEXT})\s*,?\s*(?P<after>{_COMMI}))?|(?P<act>{ACT})", re.I)


def items_of(words: str, found: list, law=None) -> list:
    """(key, d, commi) for all that the words name; law: the act they speak of, where they do not say it."""
    out, waiting, left = [], [], list(found)
    for m in _PIECE.finditer(words):
        if m["by"]:
            del left[:sum(m["by"].count(x) for x in (ACT, ART))]
        elif m["act"]:
            key = left.pop(0)[1]
            out += [(key, d, commi) for d, commi in waiting] or [(key, None, None)]
            waiting = []
        else:
            commi = m["before"] or m["after"]
            waiting += [(d, commi_said(commi) if commi else None) for d in left.pop(0)[1]["range"]]
    return out + [(law, d, commi) for d, commi in waiting if law]


def day_of(m):
    """The day that a match of _WHEN gives; None for the law's own entry into force."""
    if m and m["year"]:
        return m["year"] + "-01-01"
    if not m or not (m["day"] or m["bare"]):
        return None
    day, month, year = re.match(r"(\d+|primo)\s*[\u00b0\u00ba]?\s+(\w+)\s+(\d{4})", m["day"] or m["bare"], re.I).groups()
    return region_refs.common.date_it(day if day.isdigit() else "1", month, year)


_ABOUT = re.compile(r"(?:le\s+)?(?:disposizioni|norme)\s+(?:di\s+cui|contenut[ei]|previst[ei]|recat[ei])\s+(?=(?:a|ne|da)(?:l|i|gli|ll[ae'\u2019])(?![a-z]))", re.I)
_LED = re.compile(r"\b(?:a|ne|da)(l|i|gli|ll['\u2019])(\s*)(?=(?:articol|art\b|artt\b|comm))", re.I)
_DESCRIBED = re.compile(rf"\b(il\s+regolamento)\b[^;:\n]*?\b((?:emanato|approvato|adottato)\s+con\s*(?:il\s+)?{ACT})", re.I)


def straight(words: str, found: list) -> tuple:
    """A sentence with "le disposizioni di cui ai commi 2 e 3" as "i commi 2 e 3", and a regulation by its decree alone ("il regolamento
    di cui all'articolo 5 della legge ..., emanato con decreto ...")."""
    if _ABOUT.search(words):
        words = _LED.sub(lambda m: {"l": "il", "i": "i", "gli": "gli"}.get(m[1].lower(), "l'") + (m[2] or ""), _ABOUT.sub("", words))
    out, at = "", 0
    left = []
    for m in _DESCRIBED.finditer(words):
        n = sum(words[:m.start()].count(x) for x in (ACT, ART))
        drop = sum(words[m.start():m.start(2)].count(x) for x in (ACT, ART))
        left += list(range(n, n + drop))
        out, at = out + words[at:m.start()] + m[1] + " " + m[2], m.end()
    return out + words[at:], [x for i, x in enumerate(found) if i not in left]


# --- what a comma repeals ----------------------------------------------------------------

def pieces_of(words: str, found: list):
    """The items of a list, each with what its signs stand for."""
    for piece in _SPLIT.split(words):
        n = piece.count(ACT) + piece.count(ART)
        yield re.sub(_MARK, "", piece, count=1) if _MARK.match(piece) else piece, found[:n]
        found = found[n:]


def changes(words: str, found: list):
    """What a law that changes another point by point repeals: "All'articolo 34 della legge ... sono apportate le seguenti modifiche:
    a) i commi 1 e 4 sono abrogati". None for any other sentence."""
    article, law = _CHANGES_ARTICLE.match(words) or _CHANGES_AT.match(words), _CHANGES_LAW.match(words)
    head = article or law
    if not head:
        return None
    n = head[0].count(ACT) + head[0].count(ART)
    key = next(x for kind, x in found if kind == "act")
    out = []
    for piece, its in pieces_of(words[head.end():], found[n:]):
        if article:
            m = _IN_ARTICLE.fullmatch(piece)
            out += [(key, found[0][1]["d"], commi_said(m[1]), None)] if m else []
        elif _IN_LAW.fullmatch(piece):
            out += [(*x, None) for x in items_of(piece, its, key)]
    return out


def repeals(words: str, found: list) -> list:
    """What a sentence whose one verb is "è abrogato" repeals."""
    verbs = list(_VERB.finditer(words))
    if len(verbs) != 1:
        return []
    before, after = _TITLED.sub("", words[:verbs[0].start()].lstrip(" .,;"), count=1), words[verbs[0].end():]
    first = _WHEN.match(before)
    subject = before[first.end():] if first else before
    if subject.strip(" ,;\n"):  # "La legge ... è abrogata"
        last = _WHEN.match(after.lstrip(" ,"))
        left = after.lstrip(" ,")[last.end():] if last else after
        ok = not left.strip(" .,;_\n") and _ITEM.fullmatch(subject)
        return [(*x, day_of(last) or day_of(first)) for x in items_of(subject, found)] if ok else []
    first, after = (first, after) if first else (_WHEN.match(after), _WHEN.sub("", after, count=1) if _WHEN.match(after) else after)
    of_one = _OF_ONE_LAW.match(after)
    if of_one:  # "le seguenti disposizioni della legge ...: a) i commi 1 e 4 dell'articolo 3"
        n = of_one[0].count(ACT) + of_one[0].count(ART)
        return [(*x, day_of(first)) for piece, its in pieces_of(after[of_one.end():], found[n:]) if _UNITS.fullmatch(piece) for x in items_of(piece, its, found[0][1])]
    head = _HEAD.match(after)
    out = []
    for piece, its in pieces_of(after[head.end():] if head else after, found):
        when = _WHEN.search(piece)
        body = piece[:when.start()] + piece[when.end():] if when else piece
        if its and _ITEM.fullmatch(body):
            out += [(*x, day_of(when) or day_of(first)) for x in items_of(body, its)]
    return out


# an article that the comma writes into another law, and where a line or a comma of it begins; not the items of a list
_NEW_ARTICLE = re.compile(r"\W{0,3}\s*(?:articolo|art\.?)\s*\d", re.I)
_NEW_LINE = re.compile(rf"(?:\n|(?:[-\u2013)]|(?<!\bn)(?<!art)(?<!artt)\.)\s)\s*\d+(?:\s*[-.]?\s*(?:{LATIN_RE}))?\s*[.)]\s+|\n(?!\s*(?:[a-z]{{1,2}}\)|[-\u2013\u2022]))", re.I)


def written(t: str, quoted: list) -> list:
    """(start, end) of each sentence of the articles that a comma writes into another law: what they repeal goes with this one."""
    out = []
    for s, e in quoted:
        if _NEW_ARTICLE.match(t, s):
            e -= t[e - 1] in "\u00bb\u201d\""
            cuts = list(_NEW_LINE.finditer(t, s, e))
            out += [(a + p, a + q) for a, b in zip([s, *(m.end() for m in cuts)], [*(m.start() + 1 for m in cuts), e]) for p, q in sentences(t[a:b])]
    return out


def read(t: str, quoted: list, refs: list, said: list) -> list:
    """What a comma repeals: (key, d, commi, day)."""
    out = []
    for a, b in [x for x in sentences(t) if not any(s <= x[0] < e for s, e in quoted)] + written(t, quoted):
        if re.search(r"abrogat", t[a:b], re.I):
            words, found = straight(*(signs(t, a, b, refs, said) or ("", [])))
            got = changes(words, found)
            out += repeals(words, found) if got is None else got
    return out


# --- the laws of a Region -----------------------------------------------------------------

_WORTH = re.compile(r"abrogat|sostituit|aggiunt|inserit|introdott|premess|riformulat|riviv|ripristin|riacquist|nuovamente|torna|in\s+vigore", re.I)
_WRITTEN = re.compile(r"\b(?:sostituit|aggiunt|inserit|introdott|premess|riformulat|ripristin|riviv)", re.I)
_BACK = re.compile(r"\brivivono\b|\brivive\b|\bripristinat\w+|\briacquist\w+\s+(?:efficacia|vigore|validit)|\b(?:vige|vigono)\s+nuovamente|\btorna(?:no)?\s+(?:in\s+vigore|ad\s+applicarsi)"
                   r"|\b(?:richiamat|rimess)\w+\s+in\s+vigore", re.I)


def commi_read(act: dict):
    """Every comma of a law that may repeal or write again: (article, comma, words, quoted spans, references, acts said)."""
    region = region_refs.region_index.region_of(act["key"])
    for pi, part in enumerate(act["parts"]):
        for ai, art in enumerate(part["articles"]):
            commi = [c for c in art["c"] if not c.get("note") and not c.get("x")]
            if not any(_WORTH.search(c.get("t") or "") for c in commi):
                continue
            ctx = R.Ctx(act, pi, art, set())
            texts = ctx.clean([c["t"] for c in commi])
            quoted, carried = R.quotations(texts, [c.get("n") for c in commi])
            ctx.texts, ctx.names, ctx.place = texts, R.short_names(act), (pi, ai)
            ctx.quoted = {ci: quoted[ci] + carried[ci] for ci in range(len(texts))}
            links = [R.coded_links(texts[ci], c["r"], ctx) for ci, c in enumerate(commi)]
            for ci, c in enumerate(commi):
                R.record_mentions(ctx, ci, texts[ci], links[ci])
            for ci, c in enumerate(commi):
                t = texts[ci]
                refs = [r for r in R.extract(ctx, ci, t, links[ci]) if not r.get("also")] if t else []
                if not _WORTH.search(t or ""):
                    continue
                said = [(m[1], ctx.said[ci, m[1]][0], m[2]) for m in ctx.mentions if m[0] == ci and (ci, m[1]) in ctx.said]
                said += [x for x in bare_acts(t, 0, len(t), region) if not any(s < x[1] and x[0] < e for s, e, _ in said)]
                yield art, c, t, ctx.quoted[ci], refs, said


def _held(key) -> bool:
    return bool(key) and not key.startswith("@")  # an act that the index has


def clauses(act: dict, commi=None) -> list:
    """The clauses of a law that repeal a whole law, an article or a comma of another."""
    return [{"by": act["key"], "article": art.get("n"), "comma": c.get("n"), "target": key, "d": d, "commi": which, "when": day}
            for art, c, t, quoted, refs, said in commi or commi_read(act) for key, d, which, day in read(t, quoted, refs, said)
            if _held(key) and key != act["key"]]


def again(act: dict, commi=None) -> list:
    """(key, d, day) of the articles that a law writes again, or next to which it writes, and of the acts that it brings back (d None)."""
    out = []
    for art, c, t, quoted, refs, said in commi or commi_read(act):
        out += [(r["key"], tuple(r["d"]), act["date"]) for r in refs if _WRITTEN.search(t) and r["d"] and _held(r["key"]) and not any(s <= r["item"][0] < e for s, e in quoted)]
        out += [(key, None, act["date"]) for a, b in sentences(t) if _BACK.search(t[a:b]) for s, e, key in said if a <= s < b and _held(key)]
    return [x for x in out if x[0] != act["key"]]


def settle(found: list, written: list, acts: dict, today: str) -> list:
    """The rows of repeal-clauses.csv: of the clauses read, those on a law whose source gives no status that hold today, the first for
    each law, article and comma."""
    latest = {}
    for key, d, day in written:
        latest[key, d] = max(latest.get((key, d), ""), day)
    first, region_of = {}, region_refs.region_index.region_of
    day_of_act = lambda key: key.split(":")[1].split(";")[0]  # noqa: E731
    for c in found:
        a, came = acts.get(c["target"]), day_of_act(c["by"])
        d = c["d"] and tuple(c["d"])
        since = max(came, c["when"] or "")
        if a is None or a.status or region_of(c["target"]) != region_of(c["by"]) or c["target"].startswith("legge") > c["by"].startswith("legge") or day_of_act(c["target"]) > came or since > today or latest.get((c["target"], d), "") > came or latest.get((c["target"], None), "") > came:
            continue
        for comma in c["commi"] or [None]:
            row = {"target": c["target"], "article": show(d) if d else "", "comma": comma or "", "by": c["by"], "by_article": (c["article"] or "").strip(),
                   "by_comma": (c["comma"] or "").strip(), "from": c["when"] or ""}
            k = (c["target"], d, comma)
            if k not in first or since < first[k][0]:
                first[k] = since, row
    def covered(k):  # by the repeal of the whole article or law
        return any(w in first and w != k and first[w][0] <= first[k][0] for w in ((k[0], None, None), (k[0], k[1], None)))
    order = lambda k: (k[0], k[1] or (), k[2] is not None, [int(x) if x.isdigit() else x for x in re.findall(r"\d+|\D+", k[2] or "")])  # noqa: E731
    return [first[k][1] for k in sorted(first, key=order) if not covered(k)]


def read_law(line: str) -> tuple:
    act = json.loads(line)
    commi = list(commi_read(act))
    return clauses(act, commi), again(act, commi)


# sources that give the status of their acts and lack some: what the acts in force repeal is read too, for the acts without a status
MIXED = ("provincia.bolzano",)


def laws():
    """The laws to read, as the lines of their models: those whose source gives no status, and all those of a Region in MIXED."""
    for path in region_refs.common.models():
        region = os.path.basename(path)[:-len(".jsonl.gz")]
        for line in gzip.open(path, "rt", encoding="utf-8"):
            key = json.loads(line).get("key")
            a = R.IX["acts"].get(key)
            if a is not None and (not a.status or region in MIXED) and R.IX["src"].get(key, region) == region:
                yield line


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--jobs", type=int, default=4)
    jobs = ap.parse_args().jobs
    region_refs.setup(clauses=None)  # not on what this tool wrote before
    acts, found, written = R.IX["acts"], [], []
    with multiprocessing.get_context("fork").Pool(jobs) as pool:
        for clauses_read, again_read in pool.imap(read_law, laws(), chunksize=20):
            found += clauses_read
            written += again_read
    rows = settle(found, written, acts, dt.date.today().isoformat())
    with open(region_refs.region_index.CLAUSES, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "repeals:", sum(1 for r in rows if not r["article"]), "laws,", sum(1 for r in rows if r["article"] and not r["comma"]), "articles,",
          sum(1 for r in rows if r["comma"]), "commi ->", region_refs.region_index.CLAUSES)


if __name__ == "__main__":
    main()
