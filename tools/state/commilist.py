"""The commi that the words name next to an article: a list of them ("commi 1, 4-bis e 5", "secondo e terzo comma"), and the ones told
before it ("la lettera b) del comma 12 dell'articolo 106")."""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import cite  # noqa: E402
from desig import COMMA_NUM, LATIN, parse_comma, parse_desig  # noqa: E402

_LAT = "|".join(sorted(LATIN, key=len, reverse=True))
_NUM = rf"{COMMA_NUM}(?:(?:[\s\-]*|\s*/\s*)(?:{_LAT})\b)?"
_WORDS = "|".join(w for w, n in cite.ORD.items() if n > 0)  # "ultimo comma" does not say which it is
_CIRCLED = "\u2460\u2461\u2462\u2463\u2464\u2465\u2466\u2467\u2468\u2469"  # what digits() makes of the Roman numbers I to X
_ORD = rf"(?:\b(?:{_WORDS})\b|\d+\s*[°ºª]|[{_CIRCLED}]\s*[°ºª]?)"
# "commi 1 e 2, 30 giorni prima": what a number counts that is no comma
_COUNTED = (r"(?:\s*(?:%|per\s+cento|giorn|mes[ei]\b|ann[oi]\b|or[ae]\b|euro|lire|milion|miliard|unit|metri|kg|gennaio|febbraio|marzo|aprile|maggio|giugno|"
         r"luglio|agosto|settembre|ottobre|novembre|dicembre))")
_AND = r"(?:\s*,\s*(?:ed?\s+)?|\s+(?:ed?|o)\s+)"
# the "e" closes a list of numbers: in "commi 1, 3 e 3-ter, 12-bis" the last is an article
_RANGE = rf"(?:da(?:l|ll['\u2019])?\s*(?:{_NUM}|{_ORD})\s+a(?:l|ll['\u2019])?\s*(?:{_NUM}|{_ORD}))"
_COMMI = (rf"(?:\bcomm[ai]\s+(?:{_RANGE}|{_ORD}(?:{_AND}{_ORD})*|{_NUM}(?:\s*,\s*{_NUM}(?!{_COUNTED}))*(?:\s*,?\s*\b(?:ed?|o)\s+{_NUM}(?!{_COUNTED}))?(?![\w\u00b0\u00ba]))"
          rf"|(?:{_RANGE}|{_ORD}(?:{_AND}(?:(?:il|al|del|dal|nel)\s+)?{_ORD})*|(?<![.\d])\b\d{{1,2}})\s*\bcomma\b)")
_LETTER = rf"(?:[a-z]{{1,2}}\b(?:[\s\-]*(?:{_LAT})\b)?\s*\)?)"
_QUALIFIERS = (rf"(?:\s*,?\s*(?:lett(?:er[ae]|\.)\s*{_LETTER}(?:{_AND}(?!e\b(?!\s*\))){_LETTER})*|\b(?:{_WORDS}|ultimo|penultimo)\s+(?:periodo|capoverso|alinea)"
               r"|\b(?:numer[oi]|nn?\.)\s*\d+\s*\)?))*")
_LISTED = re.compile(rf"(?P<commi>{_COMMI})", re.I)
_GOES_ON = re.compile(rf"{_QUALIFIERS}{_AND}(?P<commi>{_COMMI})", re.I)
# "dell'articolo", "del medesimo articolo", "dellart." where the source lost the apostrophe
_OF_ARTICLE = (r"(?:\s*,?\s*(?:dell\s*['\u2019]?\s*|del['\u2019]\s*|del(?:lo)?\s+(?:(?:citat|medesim|predett|suddett|stess|richiamat|precedent|successiv|present)[oe]\s+)?)|[ \xa0]*,?[ \xa0]*(?P<bare>))\Z")
_BEFORE = re.compile(rf"(?P<commi>{_COMMI}(?:{_QUALIFIERS}{_AND}{_COMMI})*){_QUALIFIERS}{_OF_ARTICLE}", re.I)
# "dell'articolo 3, comma 2, dell'articolo 4": the comma is of the article that it follows
_AFTER_ARTICLE = re.compile(rf"\b(?:articol[oi]|artt?\b\.?)\s*{_NUM}(?:{_AND}{_NUM})*[\s,(]*\Z", re.I)
_ITS_COMMI = re.compile(r"[\s,]*comm[ai]\s+\d", re.I)
_NUMBERS = re.compile(rf"[\s,]*commi\s+(?P<list>{_NUM}(?:{_AND}{_NUM}(?!{_COUNTED}))*)(?![\w\u00b0\u00ba])", re.I)
_LAST_NUMBER = re.compile(rf"{_AND}\d+\s*\Z", re.I)
_THINGS = re.compile(_COUNTED, re.I)
_ROMAN = re.compile(r"\b(?P<n>VIII|VII|III|IV|VI|IX|II|I|V|X)(?=[ \xa0]*[\u00b0\u00ba]?(?:\s*(?:,|\b(?:ed?|il|al|del|dal|nel|[IVX]{1,4})\b))*\s+(?i:comma)\b)")
_VALUE = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10}
_EACH = re.compile(rf"(?P<num>{COMMA_NUM})(?![\s]*[°ºª])(?:(?:[\s\-]*|\s*/\s*)(?P<lat>{_LAT})\b)?|(?P<sign>\d+)\s*[°ºª]|(?P<roman>[{_CIRCLED}])|\b(?P<word>{_WORDS})\b", re.I)


def digits(words: str, circled: bool = False) -> str:
    """The words with the Roman number of a comma in digits, as long as they were: "II comma" is "2° comma". circled: in one sign that is
    nothing else, so that "I e II comma" are two commi and "art. 5, e dal secondo comma" is one."""
    def said(m):
        n = _VALUE[m["n"]]
        return (_CIRCLED[n - 1] if circled else f"{n}\u00b0" if n < 10 else "10").ljust(len(m["n"]))[:len(m["n"])]
    return _ROMAN.sub(said, words) if "omma" in words else words


def _each(words: str) -> list:
    """The commi of "commi 1, 4-bis e 5" one by one; of a range the first alone."""
    if re.search(_RANGE, words, re.I):
        return []
    return [(cite.ORD[m["word"].lower()], 1) if m["word"] else (_CIRCLED.index(m["roman"]) + 1, 1) if m["roman"] else parse_comma(m["sign"] or m["num"], m["lat"]) for m in _EACH.finditer(words)]


def listed(words: str, before: bool = False) -> list:
    """The commi that a list names, as they go up: none for a range. "comma 1, 2 e 3" after an article may go on with articles: only its
    first is taken, unless the words stand before the article (before)."""
    words = digits(words, True)
    m, out = _LISTED.search(words), []
    while m:
        said = m["commi"]
        each = _each(said)
        if not each:
            break
        for comma in each[:1] if not before and re.match(r"comma\s+\d", said, re.I) else each:
            if comma is None or out and comma <= out[-1]:
                return out
            out.append(comma)
        m = _GOES_ON.match(words, m.end("commi"))
    return out


def told_before(t: str, pos: int) -> str:
    """The words of the commi told right before the article that stands at pos; "" where there are none, or they are of another one."""
    low = max(0, pos - 200)
    if "omm" not in t[low:pos].lower():
        return ""
    words = digits(t[low:pos], True)
    m = _BEFORE.search(words)
    if not m or _AFTER_ARTICLE.search(words, 0, m.start()) or m["bare"] is not None and (
            re.search(r"\bart", words[max(0, m.start() - 60):m.start()], re.I) or re.match(r"art\w*\.?[^.;:]{0,20}?\bcomm[ai]\b", t[pos:pos + 40], re.I)):
        return ""
    return m["commi"]


def articles_after(gap: str, article: tuple) -> list:
    """The articles that stand among the commi of one that the words "articoli" announce as the first of a list: [(designation, start, end)]
    in gap. A number with commi of its own is an article (6 in "gli articoli 9, commi 28 e 29, e 6, commi 7 e 11"). Where there is none, the
    articles are the numbers from the first that comes after the article, when the commi before it do not (40-bis, 43 and 49 in "gli articoli
    40, commi 3-ter e 3-sexies, 40-bis, 43 e 49")."""
    out, m = [], _NUMBERS.match(gap)
    while m:
        said = [(parse_desig(n[0]), n.start(), n.end()) for n in _EACH.finditer(gap, m.start("list"), m.end())]
        its = _ITS_COMMI.match(gap, m.end()) if len(said) > 1 else None
        if not its:
            if not out and said[0][0] <= article:
                for d in said:
                    if d[0] > (out[-1][0] if out else article):
                        out.append(d)
                    elif out:
                        break
            return out
        out.append(said[-1])
        m = _NUMBERS.match(gap, m.end())
    return out


def without_count(t: str, pos: int, gap: str) -> str:
    """The words after the article that ends at pos, without a last number that counts something: "commi 1 e 2, 30 | giorni prima"."""
    return _LAST_NUMBER.sub("", gap) if _THINGS.match(t, pos + len(gap)) else gap


def without_next(gap: str) -> str:
    """The words after an article up to the next one, without the commi told before that one: ", i commi 2 e 4 dell'articolo 233"."""
    stop = re.search(r"\barticol[oi]\b|\bartt?\.|;", gap, re.I)  # ";": "articolo 247; 210; 211, comma 2": the next item's
    if not stop:
        return gap
    m = _BEFORE.search(gap, 0, stop.start())
    return gap[:m.start() if m and m["bare"] is None and gap[:m.start()].strip(" ,(\n\xa0") else stop.start()]
