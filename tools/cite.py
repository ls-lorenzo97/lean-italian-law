"""Extract and classify article citations in Italian legal text.

Plain-text citations are found by pattern ("articolo 52, secondo comma, del
codice penale", "artt. 1120, 1121 e 1136", "art. 2 c.p.", "articoli da 2 a 5")
and attached to an act only when the words between the article numbers and
the act name are comma/letter/number qualifiers. Tagged AKN <ref> hrefs are
parsed too; where a tagged ref overlaps a text citation, the tag wins.

  python3 -I tools/cite.py                     writes data/model/cites.json
  python3 -I tools/cite.py --sample 120 --seed 20261209
                                               writes results/cite-sample.csv
"""
import csv
import json
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from codes import DECREE_ARTICLES, ENACTED, PHRASES, REGISTRY, href_key  # noqa: E402
from desig import LATIN_RE, LATIN_WORDS, parse_desig  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(ROOT, "data", "model")
RESULTS = os.path.join(ROOT, "results")

CORPUS = ["cost", "preleggi", "cc", "cp"] + [c.key for c in REGISTRY]

# What "del codice", "presente decreto", ... mean inside each act. The first
# release's acts keep their old reading: "codice" is the act itself, the rest
# is vague.
_DEFAULT_SELF = {"codice": "SELF", "decreto": "UNRESOLVED", "regolamento": "UNRESOLVED",
                 "allegato": "UNRESOLVED", "testo": "UNRESOLVED"}
SELF_MEANING = {c.key: {"codice": c.codice, "decreto": c.decreto,
                        "regolamento": "SELF" if c.key.startswith("reg") else "UNRESOLVED",
                        "allegato": "SELF" if c.layout == "docs" and c.prefix.startswith("Allegato") else "UNRESOLVED",
                        "testo": "SELF" if c.key == "cpost" else "UNRESOLVED"}
                for c in REGISTRY}

NUM = rf"\d+(?:(?:[\s\-]*|\s*/\s*)(?:{LATIN_RE})\b)?(?:\.\d+(?!\d))?(?:/\d+)?"  # "36-bis", "36 bis", "36/bis"
ORD = {"primo": 1, "secondo": 2, "terzo": 3, "quarto": 4, "quinto": 5,
       "sesto": 6, "settimo": 7, "ottavo": 8, "nono": 9, "decimo": 10,
       "undicesimo": 11, "dodicesimo": 12, "ultimo": -1, "penultimo": -2}
_ORD = "|".join(ORD)
# "art. 29, 2° comma", "art. 7, 2°, 3° e 4° comma", "art. 3, 1ª parte": the ordinal of a comma, or of another
# division of the article before it, is not an article of the list
# The sign may stand after a space ("2 °") or a dot ("2.°"); without it the ordinal is "2^", or "2o", "2.o" and "2a"
# with the letter joined to the number. "c." and "co." are short for "comma" where no other abbreviation follows
# ("2° c.", not "c.p.") (#27)
_SIGN = r"(?:(?:\s*|\.)[°ºª^]|\.?[oa]\b)"
_ORDINAL = rf"\d+{_SIGN}"
_ORDINALS = rf"{_ORDINAL}(?:\s*(?:,|\be\b|\bed\b|\bo\b)\s*{_ORDINAL})*"
_COMMA_WORD = r"(?:comm[ai]\b|co?\.(?!\s*[a-z]\.))"
# "art. 10, 10 comma", "art. 39, 1 e 11 comma": a plain number is an ordinal before "comma" when nothing after it says
# which comma. "articoli 5, 7 comma 3" is article 7, and so are "7 commi da 1 a 8", "7 comma (1)", "7 comma n. 3",
# "7 comma II", "7 comma secondo", "7 comma due", "7 comma b)" and "7 comma l", a one misprinted (#27)
# but not "3 comma D.P.R. 3/57", "2 comma L. 241/1990", "2 comma c.p.": the letter begins the short name of the act
_SHORT = r"\.\s*(?:[a-z]{1,4}\.|n\b|\d)"
_SAID = (rf"[-(]?\d|dal?\s+(?:\d|(?:{_ORD})\b)|nn?\.\s*\d|(?:{_ORD}|unico|\w+esim[oi]|uno|due|tre|quattro|cinque|sei|sette|otto|nove|dieci)\b|"
         rf"(?-i:[IVX]+)\b(?!['\u2019])|[a-z]\s*\)|[b-df-hj-np-z]\b(?!['\u2019]|{_SHORT})|[ai]\s+(?:lett|e\s+[b-z]\b|del)")
_PLAIN = rf"\d+(?:\s+ed?\s+\d+)?\s*comm[ai]\b(?!\s*(?:{_SAID}))"
_NO_DIVISION = (rf"(?!{_ORDINALS}\s*(?:{_COMMA_WORD}|"
                rf"(?:capovers[oi]|cpv|period[oi]|aline[ae]|part[ei]|paragraf[oi])\b)|{_PLAIN})")
# "da 1 a 5", "dal 687 al 689", "da 2 a 2-quater", "dal primo al terzo", "da a) ad f)", "dalla lettera a) alla lettera g)",
# "da 1 fino a 5": a range of what the word before it counts, commi or letters, or of the articles of a list (#36)
_FROM = r"(?:(?:da|dal|dalla)\s+|dall['\u2019]\s*)"
_TO = r"(?:(?:fino|sino)\s+)?(?:(?:a|ad|al|alla)\s+|all['\u2019]\s*)"
_END = (r"(?:(?:comma|lettera|lett\.|numero|n\.|punto|periodo)\s*)?"
        rf"(?P<%s>\d+\s*[°ºª]|\d+(?:(?:[\s\-]*|\s*/\s*)(?:{LATIN_RE})\b)?(?!\w)|(?:{_ORD})\b|"
        rf"[a-z]{{1,2}}(?:-(?:{LATIN_RE}))?(?![\w'\u2019]))\)?")
_RANGE = rf"\b{_FROM}{_END % 'low'}\s+{_TO}{_END % 'high'}"
_RANGE_RE = re.compile(_RANGE, re.I)
_ANY_RANGE = re.sub(r"\?P<(?:low|high)>", "?:", _RANGE)
_CITE = re.compile(
    # "allart. 10", "dellart. 3": the apostrophe is lost in some sources, mostly the Apulian one
    rf"(?:\b|(?<=\ball)|(?<=\bdell)|(?<=\bdall)|(?<=\bnell)|(?<=\bsull))(?:articol[oi]|artt?\.)\s*"
    rf"(?:(?P<from>{_FROM}(?P<lo>{NUM})[°ºª]?\s+{_TO}(?P<hi>{NUM}))"
    rf"|(?P<list>{NUM}(?:\s*(?:,|\be\b|\bed\b|\bo\b)\s*{_NO_DIVISION}{NUM})*))",
    re.I)
_ONE = re.compile(NUM, re.I)

# Words allowed between the article numbers and the act phrase.
SPEC_WORDS = set(ORD) | {
    "comma", "commi", "lettera", "lettere", "lett", "numero", "numeri", "n",
    "nn", "periodo", "periodi", "capoverso", "alinea", "parte", "prima",
    "seconda", "terza", "frase", "punto", "punti", "secondi", "terzi",
    "quarti", "primi", "ultimi", "bis", "ter", "quater", "quinquies",
    "sexies", "septies", "octies", "e", "ed", "o", "nonche", "nonché",
    "paragrafo", "paragrafi", "par", "parr", "ss", "segg", "seguenti",  # "articolo 14 e ss.", "art. 14, par. 5"
    "co",  # "art. 47, 2° co."
} | LATIN_WORDS
# Words of a chained list: "dell'articolo 3, commi 1 e 2, dell'articolo 4, ... del regolamento".
CHAIN_WORDS = {"articolo", "articoli", "art", "artt", "dell", "all", "dall", "nell",
               "degli", "agli", "dagli", "negli"}
CONJ = {"e", "ed", "o", "nonche", "nonché"}

# Act phrases, tried in order at the start of the text after the citation.
# key None = outside the corpus; "UNRESOLVED" = vague.
GEN = r"(?:(?:del|dello|della|delle|dei|degli|di|al|allo|alla|alle|ai|agli)\s+|(?:dell|all)['\u2019]\s*)"
RD_CP = r"(?:regio\s+decreto|r\.\s?d\.)\s*(?:(?:n\.\s*)?1398\s*(?:/|del\s+)\s*1930|19\s+ottobre\s+1930,?\s*n\.\s*1398\b)"
RD_CC = r"(?:regio\s+decreto|r\.\s?d\.)\s*(?:(?:n\.\s*)?262\s*(?:/|del\s+)\s*1942|16\s+marzo\s+1942,?\s*n\.\s*262\b)"
ACT_PHRASES = [
    # the other acts of the Codici collection, by name and by kind, date and number
    *[(rf"(?:{GEN})?(?:{p})", k) for p, k in PHRASES],
    # the 2006, 2016 and 2023 codes share this name: in the corpus, but which one is not said
    (rf"{GEN}codice\s+dei\s+contratti\s+pubblici\b", "AMBIGUOUS"),
    # "presente decreto" and the like: what they mean depends on the citing act
    (rf"{GEN}presente\s+(?:decreto(?:\s+legislativo)?\b|d\.\s?lgs\b)", "@decreto"),
    (rf"{GEN}presente\s+regolamento\b", "@regolamento"),
    (rf"{GEN}presente\s+allegato\b", "@allegato"),
    (rf"{GEN}presente\s+testo\s+unico\b", "@testo"),
    # the regi decreti that enacted the two codes; R.D. 262/1942 also enacted the
    # preleggi, so its artt. 1-31 are ambiguous (resolved per article in extract)
    (rf"{GEN}{RD_CP}", "cp"),
    (rf"{GEN}{RD_CC}", "RD262"),
    (rf"{GEN}disposizioni\s+(?:di\s+attuazione|transitorie\s+e\s+di\s+attuazione|per\s+l'attuazione)", None),
    (rf"{GEN}(?:disposizioni\s+preliminari|disposizioni\s+sulla\s+legge\s+in\s+generale|preleggi)", "preleggi"),
    (rf"{GEN}(?:abrogat[oa]|previgent[ei]|precedent[ei]|vecchi[oa]|dett[oa])\s+codic[ei]\b", "UNRESOLVED"),
    (rf"{GEN}codic[ei]\s+(?:abrogat|previgent|precedent)[oei]\b", "UNRESOLVED"),  # "del codice abrogato"
    (rf"{GEN}nuovo\s+codice\b(?!\s+(?:di|della|delle|dei|del|degli))", "@codice"),
    (rf"{GEN}ordinamento\s+(?:giudiziario|penitenziario)\b", None),
    (rf"{GEN}codice\s+di\b", None),  # di procedura, di commercio, ...
    (rf"{GEN}codice\s+penale\s+militare", None),
    (rf"{GEN}codice\s+(?:della|delle|dei|del|degli|in\s+materia|per\s+la|antimafia|militare)", None),
    (rf"{GEN}codice\s+civile\b", "cc"),
    (rf"{GEN}codice\s+penale\b", "cp"),
    (rf"{GEN}(?:stesso|medesimo)\s+codice\s+(?:della|delle|dei|del|degli|di|in)\b", None),
    (rf"{GEN}(?:stesso|medesimo)\s+codice\b", "UNRESOLVED"),
    (rf"{GEN}(?:presente|questo)\s+codice\b", "@codice"),
    (rf"{GEN}codice\b(?!\s+(?:di|della|delle|dei|del|degli))", "@codice"),
    (r"c\.\s?p\.\s?p\.|c\.\s?p\.\s?c\.|cod\.\s?proc\.|cod\.\s?pen\.\s?mil|cod\.\s?nav|disp\.\s?att\.", None),
    (r"disp\.\s?prel\.?", "preleggi"),
    (r"(?-i:TUF|TUB|TUIR)\b|t\.\s?u\.\s?f\.|t\.\s?u\.\s?b\.", None),
    (r"(?:l\.|d\.\s?l\.|d\.\s?lgs\.?|d\.\s?p\.\s?r\.?|r\.\s?d\.|t\.\s?u\.)\s*(?:n\.\s*)?\d", None),
    (r"c\.\s?c\.(?!\w)|cod\.\s?civ\.", "cc"),
    (r"c\.\s?p\.(?!\w)|cod\.\s?pen\.", "cp"),
    (rf"{GEN}(?:presente\s+)?Costituzione\b|Cost\.", "cost"),
    (rf"{GEN}(?:presente|stess[oa]|medesim[oa]|citat[oa]|predett[oa]|suddett[oa]|richiamat[oa]|dett[oa])\s+"
     r"(?:decreto|legge|testo|regolamento|codice|d\.\s?lgs|d\.\s?l\.|d\.\s?p\.\s?r)", "UNRESOLVED"),
    (rf"{GEN}(?:legge|leggi|decreto|decreti|regio|d\.\s?l|d\.\s?lgs|d\.\s?p\.\s?r|l\.|r\.\s?d|"
     r"testo\s+unico|t\.\s?u|direttiva|regolamento|trattato|convenzione|accordo|protocollo|"
     r"statuto|ordinanza|tabella|allegato|norme|disposizioni|regolamenti)", None),
]
ACT_RES = [(re.compile(p, re.I), k) for p, k in ACT_PHRASES]
# "2°", "2 °", "2.o" and the "2°" of "2°comma" are one word
_WORD = re.compile(rf"{_ANY_RANGE}|\d+(?:\s*|\.)[°ºª^]|\d+\.[oa]\b|[\w°]+\)?|[,()\-]", re.I)
_QUALIFIER = re.compile(rf"\d+(?:(?:\s*|\.)[°ºª^])?|[a-z]|\d+[\-.]?[a-z]+|{_ANY_RANGE}")

HREF_ACTS = [
    (re.compile(r"/codice\.civile/stato/1942-03-16/262\b"), "cc"),
    (re.compile(r"/(?:regio\.?decreto|regioDecreto|regio_decreto)/stato/1942-03-16/262\b"), "RD262"),
    (re.compile(r"/(?:codice\.penale|regio\.?decreto|regioDecreto|regio_decreto)/stato/1930-10-19/1398\b"), "cp"),
    (re.compile(r"/costituzione/"), "cost"),
]


def from_href(href: str):
    """(target_key or None, desig) for an article-level AKN href, else None."""
    m = re.search(r"#art_([0-9]+[a-z]*(?:\.\d+)?)", href)
    if not m:
        return None
    key = href_key(href)
    for rx, k in HREF_ACTS:
        if rx.search(href):
            key = k
    try:
        d = parse_desig(m.group(1))
    except ValueError:
        return None  # a fragment like "art_12a" names no designation we know
    return _decree_low(_rd262(key, d), d), d


def _decree_low(key, d):
    """An act named by its decree: low numbers may be the decree's own articles."""
    if key and key.startswith("#"):
        key = key[1:]
        return "UNRESOLVED" if d[0] <= DECREE_ARTICLES.get(key, 0) else key
    return key


PRELEGGI_LAST = 31  # the preleggi end at art. 31; R.D. 262/1942 enacted them and the c.c.


def _rd262(key, d):
    """R.D. 262/1942 art. n is the c.c. above art. 31; below, it could be either."""
    if key != "RD262":
        return key
    return "cc" if d[0] > PRELEGGI_LAST else "UNRESOLVED"


def _gap_ok(gap: str) -> bool:
    """True when gap holds only comma/letter/number qualifiers."""
    toks = [t.rstrip(")").lower() for t in _WORD.findall(gap) if t not in ",()-"]
    for i, t in enumerate(toks):
        if t in CONJ:
            if i + 1 >= len(toks) or toks[i + 1] in CONJ:
                return False
            continue
        if t in SPEC_WORDS or t in CHAIN_WORDS or _QUALIFIER.fullmatch(t):
            continue
        return False
    return True


_ENDS_OPEN = re.compile(rf"(?:[\s,]*(?<!\w)(?:{'|'.join(sorted(CONJ, key=len, reverse=True))})['\u2019]?(?!\w))+[\s,]*$", re.I)


def _less_conj(gap: str) -> str:
    """The qualifiers without the conjunction that joins them to running words: "e 36, comma 1, e" (la relativa
    disciplina)."""
    return _ENDS_OPEN.sub("", gap)


_AND = r"\s*(?:,|\be\b|\bed\b|\bo\b)\s*"
_COMMA_WORDS = re.compile(rf"\b({_ORD})(?:(?:{_AND}|\s+al\s+)(?:{_ORD}))*\s+comm[ai]\b|\bcommi\s+(?:dal?\s+)?({_ORD})\b", re.I)
_COMMA_SIGNS = re.compile(rf"\b(?:(\d+){_SIGN}(?:(?:{_AND}|\s+al\s+){_ORDINAL})*\s*{_COMMA_WORD}|(?={_PLAIN})(\d+))", re.I)


def _plain(num: str):
    return None if num.startswith("0") else int(num)


_FROM_COMMA = r"(?:dal?\s+|dall['\u2019]\s*)?"


def _comma(gap: str):
    """The comma the qualifiers name. Of several ("commi 2 e 3", "secondo e terzo comma", "2° e 3° comma") it is
    the first, however they are written (#27). None for comma 01: a number alone cannot tell it from comma 1."""
    m = re.search(rf"\b(?:comma|commi)\s+{_FROM_COMMA}(\d+)", gap, re.I)
    if m:
        return _plain(m.group(1))
    m = _COMMA_WORDS.search(gap)
    s = _COMMA_SIGNS.search(gap)
    if s and (not m or s.start() < m.start()):
        return _plain(s.group(1) or s.group(2))
    if m:
        return ORD[(m.group(1) or m.group(2)).lower()]
    return None


_STOP = re.compile(r"[;:]|\.\s+[A-Z]|\n")
# after a semicolon, a bare article number that the list carries on with (not "3)" or "2." of a new item)
_LIST_GOES_ON = re.compile(rf";[ \t]+{NUM}(?=[ \t]*(?:,|;|e[ \t]|a[ \t]+\d|del\b|dell['\u2019]|della\b|dei\b|degli\b))", re.I)
# What an act name looks like when none of ACT_PHRASES recognised it.
_ACTISH = re.compile(
    r"(?:(?:del|dello|della|delle|dei|degli|di|al|allo|alla|alle|ai|agli|dal|dallo|dalla|dalle|dai|"
    r"dagli|nel|nello|nella|nelle|nei|negli)\s+|(?:dell|all|dall|nell)['\u2019]\s*)?"
    r"(?:citat|medesim|stess|predett|suddett|richiamat|dett[oaie]\s|abrogat|ordinament|codic|legg[ei]\b|decret|regi[oa]?\b|regolament|"
    r"testo\s+unico|statut|trattat|convenzion|direttiv|d\.\s?lgs|d\.\s?l\.|d\.\s?p\.\s?r|r\.\s?d(?:\.|ecret)|"
    r"t\.\s?u\.|cod\.|(?-i:[A-Z]{3,})\b)", re.I)


def _window(text: str, pos: int, limit: int = 240) -> str:
    """Text after a citation up to the end of its clause. A full stop after a
    single letter ("D. Lgs.", "D. P. R.") is an abbreviation, not an end."""
    window = text[pos:pos + limit]
    for st in _STOP.finditer(window):
        i = st.start()
        if window[i] == "." and i >= 1 and window[i - 1].isalpha() and (i == 1 or not window[i - 2].isalnum()):
            continue
        if window[i] == "." and re.search(r"(?<![\w.])(?:cod|str|proc|pen|civ|att|disp|prel|nav|mil|lgs|leg|legisl|ss|segg|conv)$",
                                         window[:i], re.I):
            continue  # "Cod. Str.", "cod. proc. pen.", "e ss.", "conv.": abbreviations, not the end of a sentence
        if window[i] == ";" and _LIST_GOES_ON.match(window, i):
            continue  # "articoli 430, secondo comma; 431 a 433; 438 del codice di procedura civile"
        return window[:i + 1]
    return window


def _qualifiers_end(window: str) -> int:
    """Index where the comma/letter/number qualifiers after a citation stop."""
    for t in _WORD.finditer(window):
        w = t.group(0).rstrip(")").lower()
        if w in ",()-" or w in SPEC_WORDS or w in CHAIN_WORDS or _QUALIFIER.fullmatch(w):
            continue
        return t.start()
    return len(window)


def _act_after(text: str, pos: int, self_key: str, limit: int = 240):
    """Find the act phrase after a citation; returns (key, raw, gap)."""
    window = _window(text, pos, limit)
    for m in re.finditer(r"(?<![\w'\u2019])\S", window):  # word starts only
        for rx, key in ACT_RES:
            am = rx.match(window, m.start())
            if am:
                gap = window[:m.start()]
                if not _gap_ok(gap) and re.match(r"(?:dell|all)['\u2019]", window[m.start():], re.I):
                    continue  # "all'accordo" later in the clause is a noun, not an act name
                if not _gap_ok(gap):
                    toks = [t.lower() for t in _WORD.findall(gap) if t not in ",()-"]
                    if toks and toks[-1] in CONJ and _gap_ok(" ".join(toks[:-1])):
                        return self_key, None, gap  # "... e della legge": new phrase
                    return "UNRESOLVED", window[m.start():m.start() + 90], gap
                if key == "SELF":
                    key = self_key
                elif key and key.startswith("@"):
                    key = SELF_MEANING.get(self_key, _DEFAULT_SELF)[key[1:]]
                    key = self_key if key == "SELF" else key
                if key is not None and any(t.lower() in CHAIN_WORDS for t in _WORD.findall(gap)):
                    # "art. 1212, n. 3, e dell'art. 126 del c.p.c.": the act may
                    # belong to the last article only; enough to know it is not ours
                    key = "UNRESOLVED"
                tail = window[am.start():am.start() + 90]
                return key, tail, gap
    q = _qualifiers_end(window)
    if q == len(window) == limit and limit < 4000:
        # "articoli 416, 420, secondo comma, 421, ... del codice penale": the list
        # runs past the window; read on to its end
        return _act_after(text, pos, self_key, limit * 4)
    if _ACTISH.match(window, q):  # some act is named, but not one we know
        return "UNRESOLVED", window[q:q + 90], window[:q]
    return self_key, None, window


_ANAPHORA = re.compile(r"(?:\b(?:suddett|citat|predett|richiamat|medesim|menzionat)[oi]\s+|\bex\s+)$", re.I)
# Formulas of an amending provision: inside such a comma, a bare article number is the amended act's.
_NOVELLA = re.compile(
    r"apportat[ei]\s+le\s+seguenti\s+modific"
    r"|\b(?:e'|è|sono|restano)\s+(?:o\s+restano\s+)?(?:cosi'\s+|così\s+)?"
    r"(?:modificat|sostituit|inserit|aggiunt|abrogat|soppress)[oaie]\b\s*(?:,\s*)?(?:in\s+fine,?\s*)?"
    r"(?:come\s+segue|dal(?:la|le|lo)?\s+seguent|dai\s+seguent|(?:il|i|la|le|gli|lo|l')\s*seguent|:|gli\s+articol|i\s+commi|le\s+parole)"
    r"|\bsono\s+soppresse\s+le\s+parole|\bparole\s*:?\s*\"[^\"]{0,300}\"\s*sono\s+(?:sostituite|soppresse)"
    r"|\barticol[oi]\b[^;:]{1,150}?\b(?:e'|è|sono|risultano)\s+(?:abrogat|soppress)[oaie]\b",
    re.I)
_COMMA_HEAD = re.compile(r"^[ \t]*\d+(?:[ \t\-]*[a-z]+)?\.(?:\s|$)", re.M)


def comma_spans(text: str) -> list:
    """The commi of an article: from each numbered head ("2.", "2-bis.") to the
    next; without numbers, the blank-line blocks."""
    quoted = quoted_spans(text)
    heads = [m.start() for m in _COMMA_HEAD.finditer(text)
             if not any(a < m.start() < b for a, b in quoted)]  # commi of a quoted novella are not ours
    if heads:
        bounds = [0] + [h for h in heads if h > 0] + [len(text)]
        return list(zip(bounds, bounds[1:]))
    out, pos = [], 0
    for block in re.split(r"(\n\s*\n)", text):
        out.append((pos, pos + len(block)))
        pos += len(block)
    return out


# A comma that repeals: what it cites is what it repeals, so a repealed target is expected.
_REPEALS = re.compile(
    r"\b(?:e'|è|sono|risultano|restano)(?:\s+o\s+(?:restano|rimangono))?\s*,?\s+(?:(?:altresi'|altresì|inoltre)\s*,?\s+)?"
    r"abrogat[oaie]\b"  # "sono o restano, altresi', abrogati:" (Codice privacy art. 183)
    r"|\babrogat[oaie]\s+(?:le|i|gli)\s+seguenti\b|\bcessano\s+di\s+avere\s+(?:vigore|efficacia)", re.I)


def repeal_spans(text: str) -> list:
    """Commi that repeal other provisions ("sono abrogate le seguenti disposizioni: a) ...")."""
    return [(a, b) for a, b in comma_spans(text) if _REPEALS.search(text, a, b)]


def novella_spans(text: str) -> list:
    """Commi written as amendments to another act ("sono apportate le seguenti
    modificazioni: a) ... b) l'articolo 2-bis e' abrogato")."""
    return [(a, b) for a, b in comma_spans(text) if _NOVELLA.search(text, a, b)]


def note_spans(text: str) -> list:
    """Parenthesised source notes: before the first comma, "(art. 29 eecc; art. 98
    Codice 2003)"; anywhere, a line in brackets naming an act, "(legge 9 dicembre
    1977, n. 903, articoli 4, 9, 10, 11 e 12)"."""
    out, pos, first = [], 0, True
    for line in text.split("\n"):
        st = line.strip().rstrip(".;")
        if re.match(r"\d+(?:[\s\-]*[a-z]+)?\.\s", st):
            first = False
        if st.startswith("(") and st.endswith(")") and (first or _ACT_ID.search(st)):
            out.append((pos, pos + len(line)))
        pos += len(line) + 1
    return out


# Redirect words in the passive ("si intendono riferiti", "deve intendersi riferito"). The
# references they redirect run from the subject ("i riferimenti alla legge ...", "l'articolo 11
# della legge ...") to these words, in one sentence or list item: the old articles are gone by
# design, the new provision named after the words is a live reference. "Le facolta' previste
# dall'articolo 1389 ... si intendono riferite al Ministro" adapts a rule; it redirects nothing.
_FIRST_COMMA = re.compile(r"^\s*0?1\.\s", re.M)
_REDIRECT = re.compile(r"(?:\bsi\s+|\bs['\u2019]\s*)intend(?:e|ono)\s+(?:\w+\s+){0,2}?(?:riferit|fatt|effettuat|operat)[oaie]\b"
                       r"|\bintendersi\s+(?:\w+\s+){0,2}?(?:riferit|fatt|effettuat|operat)[oaie]\b", re.I)
_CLAUSE_END = re.compile(r"[;:\n]|\.\s+(?=[A-Z])")
_REDIRECTED = re.compile(r"\b(?:riferiment|richiam|rinvi)[oi]\b", re.I)
_ARTICLE_SUBJECT = re.compile(r"\s*(?:\d+(?:[\s\-]*[a-z]+)?\.\s+)?(?:[a-z]{1,2}\)\s*)?(?:l['\u2019]\s*|gli\s+|i\s+)articol", re.I)
# A source note starts with the article or the act ("(art. 7, d.P.R. n. 554/1999)", "(Artt. 3 e 4
# Cod. Str.)"); Normattiva prints some rubrics in brackets, "(Sospensione ... di cui agli articoli ...)".
_NOTE_HEAD = re.compile(r"\s*(?:art(?:t|icol[oi])?\b|legge\b|decreto\b|d\.\s?lgs|d\.\s?l\.|d\.\s?p\.\s?r|d\.\s?m\.|"
                        r"r\.\s?d\.|regolamento\b|direttiva\b)", re.I)


def redirect_spans(text: str) -> list:
    """The old references a redirect clause names: from its subject to the redirect words."""
    out = []
    for m in _REDIRECT.finditer(text):
        start = max((e.end() for e in _CLAUSE_END.finditer(text, 0, m.start())), default=0)
        subject = _REDIRECTED.search(text, start, m.start())
        if subject:
            out.append((subject.start(), m.start()))
        elif _ARTICLE_SUBJECT.match(text, start):
            out.append((start, m.start()))
    return out


# "lettera b)", "b-bis)", "numero 2)", "a), n. 2)", or an item of a list, "; 2)": the bracket belongs to the letter or the number, and
# closes none. After the number of an act it does: "(decreto-legge 25 gennaio 2010, n. 2)".
_LETTERED = re.compile(r"(?:(?:^|[\s,;(])[a-z]{1,2}|(?:[;:\n]\s*|\bnumer[oi]\s+|\b[a-z]{1,2}\)\s*,?\s*(?:nn?\.\s*|e\s+))\d{1,2})"
                       r"(?:[\s\-]?(?:bis|ter|quater|quinquies|sexies))?$", re.I)


def _in_note(s: str, at: int, lo: int = 0) -> bool:
    """The last bracket opened before at starts like a source note, and the text at at is still in brackets of that kind:
    "(legge n. 4/1990, art. 3)". A blank line ends a note too."""
    last = s.rfind("(", lo, at)
    if last < 0 or not _NOTE_HEAD.match(s, last + 1):
        return False
    lo, closed = max(lo, s.rfind("\n\n", 0, at)), 0
    while (i := max(s.rfind("(", lo, at), s.rfind(")", lo, at))) >= 0:
        if s[i] == ")":
            closed += not _LETTERED.search(s, max(lo, i - 20), i)
        elif closed:
            closed -= 1
        else:
            return bool(_NOTE_HEAD.match(s, i + 1))
        at = i
    return False


def historical(art: dict, c: dict, spans: dict):
    """Why a citation names a provision as it was, on purpose, or None: it is in a repealing
    or amending comma, among the old references of a redirect clause, in quoted words or in a
    source note. Status "historical", with the names and rules of the cited-laws list
    (tools/cited.py), so the two lists agree; spans caches the article's spans between calls."""
    at = (c.get("item") or c["span"])[0]
    if c["where"] == "heading":
        return "source note in the heading" if _in_note(art.get("heading") or "", at) else None
    t = art["text"] or ""
    if not spans:
        first = _FIRST_COMMA.search(t)
        spans.update({"repealing comma": repeal_spans(t), "redirect clause": redirect_spans(t),
                      "amending comma": novella_spans(t), "quoted text": quoted_spans(t),
                      "source note": [(a, b) for a, b in note_spans(t) if _NOTE_HEAD.match(t, t.index("(", a) + 1)],
                      "rubric": (0, first.start() if first else 0)})
    a, b = spans["rubric"]
    line_end = t.find("\n", at)
    line = t[t.rfind("\n", 0, at) + 1:line_end if line_end >= 0 else len(t)].strip()
    if a <= at < b and (_in_note(t, at, a) or line.endswith(")") and "(" not in line and _NOTE_HEAD.match(line)):
        return "source note after the rubric"  # "Pianificazione (Articolo 3, legge 225/1992)\n1. ..."; one line may have lost its "("
    return next((why for why, sp in spans.items() if why != "rubric" and any(a <= at < b for a, b in sp)), None)


_LIST_ITEM = re.compile(r"[ \t]*[a-z]{1,2}\)\s")
_ITEM_HEAD = re.compile(r"[ \t]*[a-z]{1,2}\)\s*(?:l['\u2019]\s*)?")


def _lead_in(text: str, pos: int, self_key: str):
    """"le seguenti disposizioni del codice:\\na) articolo 104;\\nb) ...": a
    citation in a lettered list belongs to the act named just before the
    list's colon. Returns (key, phrase), or None."""
    line = text.rfind("\n", 0, pos) + 1
    colon = text.rfind(":", 0, line)
    if colon < 0 or not _ITEM_HEAD.fullmatch(text, line, pos):
        return None  # the item must be the bare article ("a) articolo 104;"), not prose citing it
    if not all(_LIST_ITEM.match(ln) for ln in text[colon + 1:line].split("\n") if ln.strip()):
        return None
    head = text[max(0, colon - 80):colon].rstrip()
    for w in re.finditer(r"(?<![\w'’])\S", head):
        for rx, key in ACT_RES:
            am = rx.match(head, w.start())
            if am and am.end() == len(head):
                if key and key.startswith("@"):
                    key = SELF_MEANING.get(self_key, _DEFAULT_SELF)[key[1:]]
                key = self_key if key == "SELF" else "UNRESOLVED" if key == "AMBIGUOUS" else key
                return key, (None if key == self_key else head[w.start():])
    return None


_QUAL_ONE = {"comma", "numero", "n", "lettera", "lett", "punto", "periodo", "capoverso", "alinea", "paragrafo"}
_QUAL_MANY = {"commi", "numeri", "nn", "lettere", "punti", "periodi", "paragrafi"}
# after a number, the comma of the article that number is: "104, comma 1", "6, settimo comma", "8 paragrafo 2"
_OWN = re.compile(rf"\s*,?\s*(?:comm[ai]\b|paragraf[oi]\b|(?:(?:{_ORD})\b|{_ORDINAL})"
                  rf"(?:{_AND}(?:(?:{_ORD})\b|{_ORDINAL}))*\s*{_COMMA_WORD}|{_PLAIN})", re.I)
_ORD_OF = re.compile(r"\s+(?:periodo|capoverso|alinea)\b", re.I)  # after an ordinal: the division it counts
_GAP_TOK = re.compile(rf"(?P<rng>{_ANY_RANGE})|(?P<ord>{_ORDINAL}|(?={_PLAIN})\d+)|(?P<num>{NUM})|(?P<word>[^\W\d_]+)\.?\)?|(?P<sep>,)", re.I)


def range_articles(low: str, high: str) -> list:
    """The articles that "da 4 a 8" names, one by one: its two ends and the numbers between them. The articles with a
    suffix that may stand there (9-bis in "da 4 a 12", 5-ter in "da 5-bis a 5-octies") only the act knows, and where
    more than 50 numbers stand between the ends only the ends are read (#36)."""
    try:
        low, high = tuple(parse_desig(low)), tuple(parse_desig(high))
    except ValueError:
        return []
    if not (1,) <= low < high:
        return []
    between = range(low[0] + 1, high[0] + 1) if high[0] - low[0] <= 50 else ()
    return [low, *((n, 0, 0, 0) for n in between if (n, 0, 0, 0) < high), high]


def _more_articles(gap: str, cut: bool = False, prev=None, one: bool = False, ranged: bool = False, many: bool = False) -> list:
    """Articles named after a qualifier group in the gap, as in "articoli 22, commi
    3 e 4, e 22-bis, comma 1, della legge" or "articolo 12, commi 1 e 3, 12-bis del".
    A number is a new article only after a comma, once the qualifier list before it
    is closed: a singular keyword took its one item, a plural list took its item
    after "e", or ordinals ended with "comma" ("terzo comma e 147"). A division of
    one item of a plural list does not close the list: in "commi 1, lettere a) e b),
    2, 3 e 7" the commi go on after the letters, and in "commi 5, 6, primo periodo,
    7 e 8" after the sentence, as after "primo e secondo periodo", whose "e" joins
    the sentences (#27). A number with a comma of its own is no comma, and closes
    the list it stands in ("commi 1, 6, 7, 8 e 104, comma 1", "comma 4, 46 e 47,
    comma 2"). A list of articles may go on after it ("962, 965 e 973"). A chained
    "dell'articolo" ends the scan: that article is a citation of its own. cut: the
    gap stops at running text, so a lone number just before it ("e 25 per cento") is
    not taken; the last of two or more is. prev: the article before; a list of
    articles goes up, so a number not above it is a comma ("29-sexies, comma 9-bis,
    9-bis.1"). one: the words announce one article ("articolo 1, comma 1, 2 e 3"),
    and the first number taken must have a comma of its own. A range is an item as a
    number is: of the commi in "commi da 1 a 5", of the articles in "articoli 1, 2 e
    da 4 a 8", whose articles are returned one by one with the place of the range
    (#36). ranged: the citation is itself a range ("articoli da 1 a 17, 20 e 21"),
    which ends before the first comma. many: the words say "articoli" and one was
    read, so the number a conjunction adds to a range of its commi is the next
    ("articoli 71, commi da 1 a 5, e 72"). Returns (desig, start, end) in gap."""
    out, state, sep, conj, last = [], "article" if ranged else "start", False, False, None
    commi = False  # the item before is a range of numbers in a plural list still open
    around = 0  # plural lists still open around the one being read

    def closed() -> str:
        nonlocal around
        if around:
            around -= 1
            return "many"
        return "closed"

    for t in _GAP_TOK.finditer(gap):
        last = t
        w = (t.group("word") or "").lower()
        if t.group("sep"):
            sep = True
        elif w in CONJ:
            conj = True
        elif t.group("rng"):
            r = _RANGE_RE.fullmatch(t.group("rng"))
            ends = [r.group(x) for x in ("low", "high") if re.fullmatch(NUM, r.group(x), re.I)]
            if state == "one" or state == "many" and (conj or not re.search(r"\d", t.group("rng"))):  # letters: a number after them is none
                state = closed()
            elif state == "many":
                commi = True
            elif state in ("start", "article", "closed", "closed_ord") and (sep or conj) and len(ends) == 2:
                named = range_articles(*ends)
                if not named or prev is not None and named[0] <= tuple(prev) or one:
                    state = "closed"
                else:
                    out += [(d, t.start(), t.end()) for d in named]
                    prev, state = named[-1], "article"
        elif w in _QUAL_ONE or state == "ordinals" and w in ("c", "co"):  # "2° c.", "2° co.": the comma
            if state != "many":  # in a list still open its one item is an item of the list as any other
                state = "closed_ord" if state == "ordinals" else "one"
        elif w in _QUAL_MANY:
            around, state = around + (state == "many"), "many"
        elif (w in ORD or w in SPEC_WORDS or len(w) == 1) and w not in CHAIN_WORDS:  # ordinals, letters a), latin
            if state in ("start", "article", "closed", "closed_ord") and w in ORD:
                state = "ordinals"
            elif state == "one" or (state == "many" and conj and not (w in ORD and _ORD_OF.match(gap, t.end()))):
                state = closed()
        elif t.group("ord") or t.group("num"):
            sign = bool(t.group("ord"))  # "2° comma": an ordinal, as "secondo comma"
            own = _OWN.match(gap, t.end())
            if own and state in ("many", "closed") or many and commi and conj and not out:
                state, around, sep = "closed", 0, True
            if sign and state in ("start", "article", "closed", "closed_ord", "ordinals"):
                state = "ordinals"
            elif state == "one" or (state == "many" and conj):
                state = closed()
            elif (state in ("closed", "closed_ord") and sep or state in ("article", "closed_ord") and conj
                  or state == "article" and sep) and not sign:
                try:
                    d = parse_desig(t.group("num"))
                except ValueError:
                    return out
                if prev is not None and tuple(d) <= tuple(prev) or one and not out and not own:
                    state = "closed"  # "commi 2, lettera c), 2-bis e 7": still the commi
                else:
                    out.append((d, t.start(), t.end()))
                    prev, state = d, "article"
        else:
            return out
        if not t.group("sep") and w not in CONJ:
            sep = conj = False
            commi = commi and bool(t.group("rng"))
    if cut and out and out[0][1] == last.start():
        out = []  # a lone number before running text: "e 25 per cento", "da 25 a 75 euro"
    return out


def _is_range(text: str, pos: int) -> bool:
    """Whether an item _more_articles gave stands in a range: "da 4 a 8"."""
    return bool(_RANGE_RE.match(text, pos))


def says_articles(m) -> bool:
    """Whether a citation says "articoli" or "artt.", and not "articolo"."""
    return bool(re.search(r"(?:articoli|artt\.)\s*$", m.group(0)[:m.start("from" if m.group("from") else "list") - m.start()], re.I))


def _gap_articles(gap: str, internal: bool, prev, clause: str, ranged: bool = False, many: bool = False) -> list:
    """_more_articles over the gap before the act phrase, or, for an internal
    citation whose clause goes on in running text, over its qualifiers only, and
    only when the rest of the clause names no act ("564, da 600-bis a 600-sexies
    ... del codice penale": the list may belong to it)."""
    if _gap_ok(gap):
        return _more_articles(gap, prev=prev, ranged=ranged, many=many)
    q = _qualifiers_end(gap)
    rest = clause[q:]
    if not internal or not _gap_ok(_less_conj(gap[:q])) or _ACTISH.search(rest) or any(rx.search(rest) for rx, _ in ACT_RES):
        return []
    return _more_articles(_less_conj(gap[:q]), cut=True, prev=prev, ranged=ranged, many=many)


def extract(text: str, self_key: str) -> list:
    out = []
    for m in _CITE.finditer(text):
        if m.group("from"):
            items = [(d, m.start("from"), m.end("from")) for d in range_articles(m.group("lo"), m.group("hi"))]
            if not items:
                continue
        else:
            items = []
            for n in _ONE.finditer(m.group("list")):
                try:
                    d = parse_desig(n.group(0))
                except ValueError:
                    continue
                s0 = m.start("list") + n.start()
                items.append((d, s0, s0 + len(n.group(0))))
        key, raw, gap = _act_after(text, m.end(), self_key)
        ambiguous = key == "AMBIGUOUS"  # an act of the corpus, but not which one: a tag may not choose
        if ambiguous:
            key = "UNRESOLVED"
        if key == self_key and _ANAPHORA.search(text, max(0, m.start() - 20), m.start()):
            key = "UNRESOLVED"  # "il suddetto articolo 14": an article named before; "ex art. 87": old numbering
        elif key == self_key and raw is None and _ACT_BEFORE.search(text, max(0, m.start() - 140), m.start()):
            key = "UNRESOLVED"  # "legge 9 dicembre 1977, n. 903, articoli 4 e 9": the act comes first
        elif key == self_key and raw is None:
            key, raw = _lead_in(text, m.start(), self_key) or (key, raw)
        more = [] if not items else _gap_articles(
            gap or "", key == self_key and raw is None, items[-1][0], _window(text, m.end(), 4000), bool(m.group("from")),
            many=len(items) == 1 and says_articles(m))
        # the comma the qualifiers before the next article name: "articoli 1, da 4 a 5, comma 2" is not art. 1, comma 2
        commas = [None if m.group("from") else _comma((gap or "")[:more[0][1]] if more else gap or "")] * len(items)
        ends = [s for _, s, _ in more] + [_qualifiers_end(gap or "")]
        for (d, s, e), nxt in zip(more, ends[1:]):  # "articoli 22, commi 3 e 4, e 22-bis": 22-bis too
            items.append((d, m.end() + s, m.end() + e))
            commas.append(_comma(gap[e:nxt]) if not _is_range(gap, s) else None)
        for (d, s0, e0), cm in zip(items, commas):
            out.append({"span": [m.start(), m.end()], "item": [s0, e0],
                        "via_range": _is_range(text, s0),
                        "target_key": _decree_low(_rd262(key, d), d), "target_raw": raw, "article": list(d),
                        "comma": cm,
                        "text": text[max(0, s0 - 60):e0 + 60], **({"ambiguous": True} if ambiguous else {})})
    return out


def classify(cite: dict, self_key: str) -> str:
    k = cite["target_key"]
    if k is None:
        return "outsideCorpus"
    if k == "UNRESOLVED":
        return "unresolved"
    return "internal" if k == self_key else "corpus"


def _tag_names(text: str, d) -> bool:
    """Whether a tag's text holds the article it links to (or no number at all)."""
    nums = []
    for n in _ONE.finditer(text):
        try:
            nums.append(parse_desig(n.group(0)))
        except ValueError:
            pass
    return not nums or any(tuple(x) == tuple(d) for x in nums)


_LINKED_NUMBER = re.compile(r"\s*(?:art(?:icol[oi]|t)?\.?\s*)?\d+(?:[\s\-]*(?:bis|ter|quater|[a-z]+ies)\b)?", re.I)


def _words_name_other(text: str, start: int, self_key: str, key) -> bool:
    """The act the words name right after a link's article number (a link may cover the
    act's name too) is a known act other than the link's, or a name shared by several
    codes, which a link cannot choose among."""
    m = _LINKED_NUMBER.match(text, start)
    wk, raw, _ = _act_after(text, m.end() if m else start, self_key)
    if raw is None or wk == "UNRESOLVED":
        return False  # no act named, or one we cannot read: the link may stand
    if wk == "AMBIGUOUS":
        return True
    return (wk[1:] if wk and wk.startswith("#") else wk) != key  # "#": named by its decree


def cites_for_article(art: dict, self_key: str, known: dict = None) -> list:
    """Citations in one article. known maps act keys to the set of their
    designations; with it, a bare number the act lacks is read against the
    code an implementing act serves, or set aside when the comma is about
    another act."""
    cs = extract(art["text"], self_key)
    for c in cs:
        c["where"] = "text"
    for r in art.get("tagged_refs", []):
        h = from_href(r["href"])
        if h is None:
            continue
        key, d = h
        if not _tag_names(r.get("text") or "", d):
            continue  # Normattiva tagged the wrong words ("3, la costituzione" -> Cost. 181)
        hit = [c for c in cs if c["span"][0] < r["end"] and r["start"] < c["span"][1]
               and tuple(c["article"]) == d]
        # Normattiva's links are made by a program too ("cc) combustibile" -> c.c.):
        # a link the words do not confirm must at least land on an existing article
        lands = key in (None, "UNRESOLVED") or not known or key not in known or tuple(d) in known[key]
        if hit:
            for c in hit:
                named = c["target_raw"] is not None and c["target_key"] != "UNRESOLVED" or c.get("ambiguous", False)
                bare = c["target_raw"] is None and c["target_key"] == self_key
                own = bare and known and self_key in known and tuple(d) in known[self_key]
                if key == c["target_key"] or key == "UNRESOLVED" and named:
                    pass  # the tag agrees with the words
                elif named or own:
                    # the words (or the drafting convention) name one act, the tag another
                    c["tag_conflict"] = key
                    c["target_key"] = "UNRESOLVED"
                elif lands:
                    c["target_key"] = key
                else:
                    c["tag_unverified"] = key
                    c["target_key"] = "UNRESOLVED"
                c["extraction"] = "tagged"
        elif not lands:
            cs.append({"span": [r["start"], r["end"]], "target_key": "UNRESOLVED", "tag_unverified": key,
                       "target_raw": r["href"], "article": list(d), "comma": None,
                       "via_range": False, "text": r["text"], "extraction": "tagged"})
        elif _words_name_other(art["text"], r["start"], self_key, key):
            # "214, comma 6 del codice dei contratti pubblici, di cui al decreto legislativo
            # 18 aprile 2016, n. 50", linked to D.Lgs. 163/2006: the words win
            cs.append({"span": [r["start"], r["end"]], "target_key": "UNRESOLVED", "tag_conflict": key,
                       "target_raw": r["href"], "article": list(d), "comma": None,
                       "via_range": False, "text": r["text"], "extraction": "tagged"})
        else:
            cs.append({"span": [r["start"], r["end"]], "target_key": key,
                       "target_raw": r["href"], "article": list(d), "comma": None,
                       "via_range": False,
                       "text": r["text"], "extraction": "tagged"})
    for c in extract(art.get("heading") or "", self_key):
        c["where"] = "heading"  # the rubric is part of the official text
        cs.append(c)
    amended = art.get("amended") or []
    quoted = quoted_spans(art["text"])
    novella = novella_spans(art["text"])
    notes = note_spans(art["text"])
    commi = comma_spans(art["text"])
    for c in cs:
        c.setdefault("extraction", "pattern")
        c.setdefault("where", "text")
        c["_at"] = (c.get("item") or c["span"])[0]
        # the words (or a tag) name an act other than this one
        c["_other"] = c["target_key"] != self_key and (c["target_raw"] is not None or c["extraction"] == "tagged")
    for c in cs:
        at = c["_at"]
        c["amended"] = c["where"] == "text" and any(a <= at < b for a, b in amended)
        _older_text(c, self_key)
        bare = c["target_key"] == self_key and c["extraction"] == "pattern" and c["where"] == "text"
        if bare:
            for why, spans in (("quoted", quoted), ("novella", novella), ("note", notes)):
                if any(a <= at < b for a, b in spans):
                    c["target_key"] = "UNRESOLVED"  # quoted text, an amendment of another act, a source note
                    c[why] = True
                    break
        if c["target_key"] == self_key and bare and c["target_raw"] is None and known and self_key in known:
            _bare_number(c, self_key, known, cs, commi, art["text"])
        c["class"] = classify(c, self_key)
    spans: dict = {}
    for c in cs:
        why = c["class"] in ("internal", "corpus") and historical(art, c, spans)
        if why:
            c["class"], c["historical"] = "historical", why  # not checked; listed in results/historical.csv
        del c["_at"], c["_other"]
    return cs


# An act named by kind and number: "legge 9 novembre 1988, n. 475", "d.lgs. n. 50/2016".
_ACT_ID = re.compile(
    r"\b(?:legge|decreto(?:[\s\-]+(?:legge|legislativo))?|d\.\s?lgs\.?|d\.\s?l\.|d\.\s?p\.\s?r\.?|r\.\s?d\.|"
    r"regolamento|direttiva)\b[^;:]{0,60}?\bn\.\s*\d+"
    r"|\bcodice\s+(?:penale|civile|di\s+procedura|della|delle|dei|del|degli|in)\b|\bc\.\s?[pc]\.(?!\w)"
    r"|\b(?:disposizioni\s+di\s+attuazione|Costituzione|Trattato|trattato)\b", re.I)


def _state(known: dict, key: str, d) -> str:
    """"missing", "live" or "repealed"; known[key] is a set (all live) or a dict d -> repealed."""
    ds = known.get(key, ())
    if d not in ds:
        return "missing"
    return "repealed" if isinstance(ds, dict) and ds[d] else "live"


_ACT_BEFORE = re.compile(rf"(?:{_ACT_ID.pattern})(?:/\d+)?\s*,\s*$", re.I)


def _bare_number(c: dict, self_key: str, known: dict, cs: list, commi: list, text: str) -> None:
    """A bare "articolo N" this act lacks: a finding only if nothing else in
    the comma could be meant. (A repealed article of its own stays its own, by
    drafting convention: the first release hand-checked every such finding.)"""
    d = tuple(c["article"])
    st = _state(known, self_key, d)
    if st != "missing":
        return
    parent = SELF_MEANING.get(self_key, _DEFAULT_SELF)["codice"]
    if parent not in ("SELF", "UNRESOLVED") and _state(known, parent, d) != "missing":
        c["target_key"] = parent  # implementing rules citing their code's article
        c["parent_code"] = True
        return
    comma = next(((a, b) for a, b in commi if a <= c["_at"] < b), None)
    if comma and (any(e["_other"] and e["where"] == "text" and comma[0] <= e["_at"] < comma[1] and e is not c for e in cs)
                  or _ACT_ID.search(text, comma[0], comma[1])):
        # "... della legge n. 241, salvo l'articolo 14-quinquies": the comma
        # names another act, which the number may belong to
        c["target_key"] = "UNRESOLVED"
        c["elliptical"] = True


def quoted_spans(text: str) -> list:
    """Spans between quotation marks: "...", \u201c...\u201d, \u00ab...\u00bb. A
    straight quote after a space, a colon or a bracket opens, any other closes:
    pairing them in turn goes wrong after one stray mark."""
    spans = []
    start = None
    for i, ch in enumerate(text):
        if ch != '"':
            continue
        before = text[i - 1] if i else " "
        if before.isspace() or before in "(:[\u00ab\u201c":
            if start is None:
                start = i
        elif start is not None:
            spans.append((start, i + 1))
            start = None
    if start is not None:
        spans.append((start, len(text)))
    for open_, close in (("\u201c", "\u201d"), ("\u00ab", "\u00bb")):
        i = 0
        while True:
            a = text.find(open_, i)
            if a < 0:
                break
            b = text.find(close, a + 1)
            if b < 0:
                spans.append((a, len(text)))
                break
            spans.append((a, b + 1))
            i = b + 1
    return spans


def _older_text(c: dict, self_key: str) -> None:
    """Text written before the cited code was enacted meant an older code of
    the same name (or, for the c.c., the books enacted before 1942 with their own
    numbering), unless an amendment wrote it later."""
    k = c["target_key"]
    if k in ENACTED and self_key in ENACTED and ENACTED[k] > ENACTED[self_key] and not c["amended"]:
        c["target_key"] = "UNRESOLVED"
        c["older_text"] = k


def known_designations(acts: dict) -> dict:
    """Every designation each act has, mapped to whether it is repealed."""
    out = {}
    for key, act in acts.items():
        ds = {}
        for a in act["articles"]:
            try:
                d = tuple(parse_desig(a["label"]))
            except ValueError:
                continue
            ds[d] = ds.get(d, True) and a["repealed"]  # a live duplicate wins
        out[key] = ds
    return out


def all_cites() -> list:
    rows = []
    acts = {key: json.load(open(os.path.join(MODEL, f"{key}.json"))) for key in CORPUS}
    known = known_designations(acts)
    for key in CORPUS:
        act = acts[key]
        for i, a in enumerate(act["articles"]):
            if a["repealed"]:
                continue  # a repeal stub cites the repealing law, not a rule
            for c in cites_for_article(a, key, known):
                c.update(citing_act=key, citing_pos=i, citing_label=a["label"],
                         citing_urn=a["urn"])
                rows.append(c)
    return rows


def main(argv: list) -> None:
    rows = all_cites()
    with open(os.path.join(MODEL, "cites.json"), "w") as f:
        json.dump(rows, f, ensure_ascii=False)
    from collections import Counter
    print(Counter(r["class"] for r in rows), Counter(r["extraction"] for r in rows))
    if "--sample" in argv:
        n = int(argv[argv.index("--sample") + 1])
        seed = int(argv[argv.index("--seed") + 1]) if "--seed" in argv else 0
        pool = [r for r in rows if r["class"] in ("internal", "corpus")]
        pick = random.Random(seed).sample(pool, min(n, len(pool)))
        os.makedirs(RESULTS, exist_ok=True)
        with open(os.path.join(RESULTS, "cite-sample.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["n", "citing_act", "citing_article", "target_act", "target_article",
                        "extraction", "context"])
            for i, r in enumerate(pick, 1):
                w.writerow([i, r["citing_act"], r["citing_label"], r["target_key"],
                            "-".join(map(str, r["article"])), r["extraction"],
                            re.sub(r"\s+", " ", r["text"])])


if __name__ == "__main__":
    main(sys.argv[1:])
