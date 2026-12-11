"""Text-level checks: dates, deadlines and repeated words.

Each finder returns every candidate it sees, with the exact text it read; the
Lean kernel then decides which candidates are faults, with the definitions in
ItLaw/Checks/Text.lean, mirrored here so the generator can state the expected
lists (the build passes only if Python and the kernel agree).

  dates      "31 aprile 1990", "1° gennaio 2000", "30 febbraio", "31/04/2001"
             fault: the day does not exist in that month (29 February only
             in leap years; with no year, 29 February is allowed)
  deadlines  "entro il 31 dicembre 2005" in a clause that sets an obligation
             ("adotta", "devono essere presentate", "e' autorizzato") and does
             not describe past events ("sia stata richiesta entro ...")
             fault: the deadline is before the act's own date, so it had
             passed when the text was published (any later amendment that
             inserted it was published later still)
  repeats    the same word twice, separated by at most a few spaces,
             punctuation marks or a line break
             fault: only spaces in between, a word of two letters or more,
             and not an Italian reduplication ("via via") or a repeated
             fraction ordinal ("il terzo terzo")
"""
import re

MONTHS = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
          "settembre", "ottobre", "novembre", "dicembre"]
_DAYS = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

_NAMED = re.compile(
    r"(?<![\w.,/])(\d{1,2})\s*(?:°|º)?\s*(" + "|".join(MONTHS) + r")\b(?:\s+(\d{4})\b)?", re.I)
_NUMERIC = re.compile(r"(?<![\w.,/])(\d{1,2})([./])(\d{1,2})\2((?:1[89]|20)\d\d)(?![\w.,/]?\d)")


def leap(y: int) -> bool:
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


def date_valid(day: int, month: int, year) -> bool:
    """Mirror of ItLaw.Checks.dateValid (year None: any year)."""
    if not 1 <= month <= 12 or day < 1:
        return False
    lim = _DAYS[month - 1]
    if month == 2 and year is not None and not leap(year):
        lim = 28
    return day <= lim


def find_dates(text: str) -> list:
    out = []
    for m in _NAMED.finditer(text):
        out.append({"day": int(m.group(1)), "month": MONTHS.index(m.group(2).lower()) + 1,
                    "month_name": m.group(2).lower(), "month_name_raw": m.group(2),
                    "year": int(m.group(3)) if m.group(3) else None,
                    "span": [m.start(), m.end()], "surface": m.group(0)})
    for m in _NUMERIC.finditer(text):
        mo = int(m.group(3))
        if 1 <= mo <= 12:
            out.append({"day": int(m.group(1)), "month": mo, "month_name": None, "month_name_raw": m.group(3),
                        "year": int(m.group(4)),
                        "span": [m.start(), m.end()], "surface": m.group(0)})
    out.sort(key=lambda d: d["span"][0])
    return out


# --- deadlines ---------------------------------------------------------------

_ENTRO = re.compile(r"\b(?:entro\s+(?:e\s+non\s+oltre\s+)?(?:il|la\s+data\s+del)|non\s+oltre\s+il)\s+$", re.I)
_CLAUSE_END = re.compile(r"[;:]|\.(?:\s+|$)(?=[A-Z(]|$)|\n")
_OBLIGATION = re.compile(
    r"\b(?:dev[eo]no|deve|dovr[aà]|dovranno|(?:e'|è)\s+tenut[oa]|sono\s+tenut[ie]|provvedon?o|provvede|"
    r"(?:e'|è|sono)\s+(?:autorizzat|adottat|emanat|definit|stabilit|approvat|predispost|presentat|trasmess|"
    r"comunicat|effettuat|istituit|individuat|nominat|redatt|aggiornat|pubblicat|rideterminat|"
    r"disciplinat|determinat|fissat|avviat|completat|conclus|attivat|costituit|esercitat)[oaie]\b|"
    r"adottan?o|adotta|emanan?o|emana|presentan?o|presenta|trasmett(?:e|ono)|comunican?o|comunica|"
    r"approvan?o|approva|predispon(?:e|gono)|definiscon?o|definisce|stabilisc(?:e|ono)|"
    r"provvedere|si\s+provvede|ha\s+facolt[aà])\b", re.I)
_PAST = re.compile(
    r"\b(?:sia|siano|fosse|fossero|sia\s+stat[oaie]|siano\s+stat[ie]|(?:e'|è)\s+stat[oa]|sono\s+stat[ie]|"
    r"abbia|abbiano|avesse|avessero|hanno|avvenut[oaie]|intervenut[oaie]|maturat[oaie])\b", re.I)


# a past participle, as it ends a word ("adottati", "redatta", "scaduti", "trasmessa")
_PARTICIPLE = r"(?:[a-zà-ù]{2,}(?:at|ut|it)|redatt|conclus|predispost|trasmess|mess|pres|scadut)[oaie]"
_AUX_OR_ARTICLE = re.compile(
    r"(?:e'|è|sono|sia|siano|viene|vengono|venga|vengano|essere|stat[oaie]|fosse|fossero|sar[aà]|saranno|"
    r"il|lo|la|l['’]|i|gli|le|un|una|uno|del|dello|della|dei|degli|delle|al|allo|alla|ai|agli|alle|"
    r"dal|dallo|dalla|dai|dagli|dalle|nel|nello|nella|nei|negli|nelle|sul|sullo|sulla|sui|sugli|sulle)",
    re.I)
_QUALIFIED = re.compile(
    rf"(\S+)\s+({_PARTICIPLE})(?:,|\s+(?:da|dal|dallo|dalla|dai|dagli|dalle|a|ad|al|allo|alla|ai|agli|alle|in|nel|"
    rf"nello|nella|nei|negli|nelle|per|con|su|sul|sullo|sulla|sui|sugli|sulle)\s[^,;.]{{1,60}}?)?\s*$", re.I)
_WITH_TERM = re.compile(r"\bcon\s+termine\b[^,;.]{0,60}$", re.I)


def reference_date(before: str) -> bool:
    """True when the date qualifies what comes before "entro" instead of setting a
    term: "provvedimenti adottati entro il ...", "progettazione redatta dalle imprese
    entro il ...", "lavoratori autorizzati alla prosecuzione ... entro il ...", "somme
    gia' versate, entro il ...", "termini ... scaduti entro il ...", "offerte, con
    termine di presentazione entro il ...". A participle after an auxiliary is a passive that
    sets the term ("e' trasmessa ... entro il", "sono adottati entro il"), and a word
    after an article is a noun ("sentito il Comitato entro il")."""
    if _WITH_TERM.search(before):
        return True
    m = _QUALIFIED.search(before)
    while m and m.group(1).lower() in ("e", "ed", "o", "od"):
        # "sono predisposti ed approvati entro il": the first participle has the auxiliary
        m = _QUALIFIED.search(before[:m.start()]) or m
        if m.group(1).lower() in ("e", "ed", "o", "od"):
            break
    if not m:
        return False
    if re.fullmatch(r"scadut[oaie]", m.group(2), re.I):
        return True
    return not _AUX_OR_ARTICLE.fullmatch(m.group(1))


def _clause(text: str, pos: int, end: int):
    start = 0
    for c in _CLAUSE_END.finditer(text, 0, pos):
        start = c.end()
    m = _CLAUSE_END.search(text, end)
    return start, (m.start() if m else len(text))


_QUOTE = re.compile(r"[«\"“]([^«»\"“”]{1,400})[»\"”]")
_REPLACED_AFTER = re.compile(r"\s*,?\s*(?:ovunque\s+ricorr\w+\s*,)?\s*(?:sono|è|e'|vengono|viene)\s+"
                             r"(?:sostituit|soppress|abrogat)", re.I)
_ANCHOR_BEFORE = re.compile(r"\b(?:dopo|prima\s+del(?:le|la)?)\s+(?:le\s+parole|la\s+parola)\s*:?\s*$", re.I)


def blank_old_words(text: str) -> str:
    """An amending provision with the words it replaces or removes ("le parole
    «entro il 31 marzo 1990» sono sostituite ...") and the words an insertion
    follows ("dopo le parole «...» sono inserite") blanked, same length: they are
    the amended act's old text, not new text. The new text stays."""
    out = list(text)
    for m in _QUOTE.finditer(text):
        if _REPLACED_AFTER.match(text, m.end()) or _ANCHOR_BEFORE.search(text, max(0, m.start() - 40), m.start()):
            out[m.start():m.end()] = " " * (m.end() - m.start())
    return "".join(out)


def find_deadlines(text: str) -> list:
    """Full dates introduced by "entro il" in a clause that imposes an obligation."""
    out = []
    for d in find_dates(text):
        w0 = max(0, d["span"][0] - 40)
        m = _ENTRO.search(text[w0:d["span"][0]]) if d["year"] is not None else None
        if not m:
            continue
        s, e = _clause(text, d["span"][0], d["span"][1])
        clause = text[s:e]
        if not _OBLIGATION.search(clause) or _PAST.search(clause):
            continue
        if reference_date(text[max(s, w0 + m.start() - 120):w0 + m.start()]):
            continue
        out.append(dict(d, clause=clause.strip()))
    return out


# --- repeated words ----------------------------------------------------------

_WORD = r"[A-Za-zÀ-ÖØ-öø-ÿ]+"
_REPEAT = re.compile(rf"(?<![\w'’\-])({_WORD})([\s,;:.()]{{1,4}})({_WORD})(?![\w'’\-])")
# dot leaders, rules, or words broken at a column edge ("termi- nali"): a table, whose columns repeat words
_TABLE = re.compile(r"(?:\.\s){3,}|-{3,}|[a-zà-ù]-\s+[a-zà-ù]")
# Italian reduplications that are correct ("via via", "man mano" is not a repeat)
REDUPLICATIONS = {"via", "piano", "passo", "così", "cosi", "quasi", "appena", "poco", "bene", "pian"}
# fraction ordinals: "il primo, il secondo e il terzo terzo" (the third third)
FRACTIONS = {"terzo", "terzi", "quarto", "quarti", "quinto", "quinti", "sesto", "sesti", "settimo",
             "settimi", "ottavo", "ottavi", "nono", "noni", "decimo", "decimi"}
# a feminine adjective that is also a verb in the third person: "la funzione pubblica pubblica l'elenco"
ADJECTIVE_VERBS = {"pubblica", "specifica"}
SPACES = {" ", "\t", "\xa0"}


def lower_word(w: str) -> str:
    """Mirror of ItLaw.Checks.lower: A-Z and À-Þ (but ×) to lower case, nothing else."""
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" or ("\xc0" <= c <= "\xde" and c != "\xd7") else c for c in w)


def is_upper(c: str) -> bool:
    """Mirror of ItLaw.Checks.isUpper."""
    return "A" <= c <= "Z" or ("\xc0" <= c <= "\xde" and c != "\xd7")


def repeat_is_fault(w1: str, sep: str, w2: str) -> bool:
    """Mirror of ItLaw.Checks.Repeat.fault. A capital after a lower-case word
    starts something new (a rubric whose full stop is missing)."""
    if w2[:1] and is_upper(w2[0]) and not (w1[:1] and is_upper(w1[0])):
        return False
    w = lower_word(w1)
    return (w == lower_word(w2) and len(w) >= 2 and all(c in SPACES for c in sep)
            and w not in REDUPLICATIONS and w not in FRACTIONS and w not in ADJECTIVE_VERBS)


def _binomial(text: str, m) -> bool:
    """A capital word and the same word in lower case inside a sentence: a Latin
    species name whose epithet repeats the genus ("Vulpes vulpes"). At the start of
    a sentence the pair is a slip ("Il il")."""
    w1, w2 = m.group(1), m.group(3)
    if len(w1) < 2 or m.group(2).strip() or not (is_upper(w1[0]) and w2 == w2.lower() and w1[1:] == w1[1:].lower()):
        return False
    before = text[:m.start()].rstrip()
    return bool(before) and before[-1] not in ".;:!?\n"


def find_repeats(text: str) -> list:
    out = []
    pos = 0
    while True:
        m = _REPEAT.search(text, pos)
        if not m:
            break
        if (lower_word(m.group(1)) == lower_word(m.group(3))
                and not _TABLE.search(text, max(0, m.start() - 80), m.end() + 80)
                and not _binomial(text, m)):
            out.append({"w1": m.group(1), "sep": m.group(2), "w2": m.group(3),
                        "span": [m.start(), m.end()], "text": text[max(0, m.start() - 60):m.end() + 60]})
        pos = m.start(3)  # the second word can start the next pair
    return out
