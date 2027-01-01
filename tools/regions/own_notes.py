"""What a regional source's own notes say was repealed, while the source counts it as in force.

The sites of the Regions keep a repealed article in its place, without its text or with the text in square brackets, and
say so in a note: "Articolo abrogato dall'art. 2, L.R. 14 agosto 1976, n. 24". The converters mark what a site shows by a
sign of its own. The rest was read as in force: here the notes of every Region are read alike.

An article or a comma is gone when a note says that it was repealed AND the source shows it so: nothing is left of its text
but a heading, or what is left stands in square brackets. A text that the source keeps in full stays, whatever its note says.
A note on the whole law says it of what the source strikes on that article, also where the repeal leaves some of the law.

A text may be left out for another reason: "(omissis)" where a comma amends another act. The converter marks every comma
that the site of the Marche shows as dots, and the mark goes where the note says that the comma amends another act.

A law is gone when a note on the law says so ("Abrogata dall'art. 56 della L.R. 9 aprile 2009, n. 6", Liguria), or when such a
note stands on every article that keeps a text. On one article only it is not enough: l.r. Puglia 22/2019 repeals three articles
of l.r. 21/2004, whose note says "Legge abrogata". Nor is it when the note leaves something of the law ("ad esclusione
dell'articolo 20"), tells that it was brought back into force, or gives the repeal as what the editors make of it.

Basilicata puts what was repealed in square brackets, mostly without a note: there the brackets are enough.

What the notes do not tell was read in the acts that repeal, and is in data/region-repeal-reviews.json: the laws that were repealed
in full (whole), in part (partial) or from an event (conditional), those that stand whatever their note says (stands), and the
articles that were repealed while the source keeps their text (articles).

read(law, whole, articles)   the law with its repealed articles and commi marked as the converters mark them, and its status;
                             whole: {key: note}, "" for a law that stands; articles: {(number, suffix): note} of this law
struck(law)                  a law of Basilicata with the marks that its square brackets give it, or the note on its repeal
struck_words(x)              the places of the words that a source strikes within what stands of an article: they cite nothing
"""
import re

import common
from desig import LATIN_RE

# --- the text: is anything left of it? --------------------------------------------------------

STRUCK = "\ue000"  # stands for what the source strikes: a text in square brackets, a comma that is marked already
# what a source writes in the place of a text that it leaves out: "(Omissis).", "... .", "Abrogato."
_LEFT_OUT = re.compile(rf"[0o]mis+is+\b|(?:\.\s*){{2,}}|…|(?:^|(?<=[.\n)\d{STRUCK}]))\s*(?:abrogat|soppress)[oaie]\s*(?=[.\n]|$)", re.I)
_SIGN = re.compile(f"{STRUCK}|{_LEFT_OUT.pattern}", re.I)
# the words that close an old law, after the text of its last article
_CLOSING = re.compile(r"\b(?:la\s+presente\s+legge|il\s+presente\s+regolamento)\b[^.\n]{0,40}\bpubblicat[ao]\s+(?:nel|sul)\s+Bollettino\b[^.\n]*\.?"
                      r"|\b(?:è|é|e['’])\s+fatto\s+obbligo\s+a\s+chiunque\s+spetti\b[^.\n]*\.?", re.I)
_WORD = re.compile(r"[^\W\d_]{3}")
_VERB = re.compile(r"(?<!\w)(?:(?:è|é|e['’]|sono|ha|hanno|può|puo['’]|possono|deve|devono|si|viene|vengono)(?=\s)"
                   r"|(?:adott|approv|assicur|autorizz|entr|esercit|individu|partecip|present|spett)(?:a|ano)\b"
                   r"|(?:conced|concorr|esprim|promuov|provved|riconosc|svolg|trasmett)(?:e|ono)\b"
                   r"|(?:costitu|favor|garant|istitu|stabil)isc(?:e|ono)\b|(?:dispo|predispo|propo)n(?:e|gono)\b|\w{2,}r(?:à|anno)\b)", re.I)


def outside_brackets(commi: list, whole: bool = False) -> list:
    """What each comma holds outside "[ ... ]", which may open in one comma and close in another, with STRUCK in the place of
    what is inside; a comma that is marked already is struck whole. A "]" that nothing opened closes what comes before it, in
    its own comma or, where a note says that the whole article was repealed, in the article: the other may stand in the heading
    (l.r. Lazio 18/2022, art. 4). A "[" that is never closed counts only for the whole article, where it starts with it
    (l.r. Basilicata 33/1974, art. 9), and says nothing of the other commi."""
    texts, opened, inside, at = [(c.get("t") or "") + "\n" for c in commi], [], [], 0
    for t in texts:
        for m in re.finditer(r"[\[\]]", t):
            if m[0] == "[":
                opened.append(at + m.start())
            else:
                inside.append((opened.pop() if opened else 0 if whole else at, at + m.end()))
        at += len(t)
    text = "".join(texts)
    if whole and opened and not commi[0].get("x") and not re.search(r"\w", text[:opened[0]]):
        inside.append((opened[0], at))
    for start, end in inside:
        text = text[:start] + STRUCK * (end - start) + text[end:]
    out, at = [], 0
    for c, t in zip(commi, texts):
        out.append(STRUCK if c.get("x") else re.sub(f"{STRUCK}+", STRUCK, text[at:at + len(t)]).strip())
        at += len(t)
    return out


def nothing_left(texts: list) -> bool:
    """Whether what stands outside the brackets says nothing: no word, or no more than a heading, which may come before what
    is struck or left out ("Programma straordinario per la sughericoltura. ... .") or, for the next title, after it."""
    pieces = [p.strip() for p in _SIGN.split(_CLOSING.sub(" ", "\n".join(texts)))]
    for i, p in enumerate(pieces):
        if not _WORD.search(p) or re.fullmatch(r"\([^()]*\)", p):
            continue
        ends = p.rstrip(" \n\"“”«»<>(")[-1]
        if _VERB.search(p) or ends in ",;:" or ends == "." and (i or len(pieces) == 1):
            return False
    return True


def of_its_own(c: dict, t: str) -> bool:
    """Whether a comma with a number has words before what the source strikes or leaves out. They are its text, and no heading: "Il
    Revisore unico dei conti dura in carica 3 anni [e comunque ...]" (l.r. Basilicata 9/2016, art. 9)."""
    return bool(c.get("n")) and bool(_WORD.search(_SIGN.split(t)[0]))


def mostly_struck(commi: list, texts: list) -> bool:
    """Whether three letters in four of an article stand in brackets: in l.r. Calabria 10/1997 they close some words too early."""
    letters = [sum(map(str.isalpha, "".join(ts))) for ts in ([c.get("t") or "" for c in commi], texts)]
    return letters[1] <= letters[0] / 4


def all_struck(commi: list, texts: list) -> bool:
    """Whether the source strikes the whole article. A text that it leaves out may be what a comma puts into another act:
    "(Omissis).", under "Inserisce il comma 4 bis nell'art. 9 della L.R. 28 ottobre 2008, n. 39" (l.r. Liguria 16/2009, art.
    15). And a sentence without a number is a heading only before a comma 1."""
    headed, texts = any(re.fullmatch(r"\W*1\W*", c.get("n") or "") for c in commi), [_CLOSING.sub("", t).strip() for t in texts]
    return STRUCK in "".join(texts) and nothing_left(texts) and not any(
        STRUCK not in t and (c.get("n") or (t.endswith(".") and not headed if _WORD.search(t) else c.get("notes")))
        for c, t in zip(commi, texts))


# a bracket that strikes nothing: a remark ("[ndr dell'articolo 9]", l.r. Lazio 17/2022; "[cfr. art. 53, comma 5, del testo unico]", r.r.
# Umbria 5/2002), or the title of an act after its number ("legge 20 maggio 1970, n. 300 [Norme sulla tutela ...]", l.r. Umbria 11/2015)
_REMARK = re.compile(r"\[\s*(?:n\.?\s*d\.?\s*r|cfr|vedi|recte|rectius|sic)\b", re.I)
_NUMBERED = re.compile(r"\bn\.?\s*\d+\s*$", re.I)


def struck_words(x: dict) -> list:
    """For each comma of an article that is not marked, the places (start, end) of the words that the source strikes: those in square
    brackets, which were repealed or annulled. A bracket may open in the heading, in the number of a comma ("[1.") or in an earlier
    comma; one half of a pair strikes nothing."""
    commi, h = [c for c in x["c"] if not c.get("note") and not c.get("x")], x.get("h") or ""
    out, opened = [[] for _ in commi], [(0, 0)] if h.count("[") > h.count("]") else []
    for i, c in enumerate(commi):
        n = c.get("n") or ""
        opened += [(i, 0)] if n.count("[") > n.count("]") else []
        for m in re.finditer(r"[\[\]]", c["t"]):
            if m[0] == "[":
                opened.append((i, m.start()))
            elif opened:
                first, at = opened.pop()
                if not _REMARK.match(commi[first]["t"], at) and not _NUMBERED.search(commi[first]["t"], max(0, at - 20), at):
                    for k in range(first, i + 1):
                        out[k].append((at if k == first else 0, m.end() if k == i else len(commi[k]["t"])))
    return out


# --- the notes: what do they say was repealed? ------------------------------------------------

_CHANGED = r"(?:abrogat|soppress|modificat|sostituit|aggiunt|inserit|introdott|integrat|rinumerat)"
_NUMBER = rf"\d+(?:(?:[\s\-]*|/)(?:{LATIN_RE})\b)?(?:\.\d+)?(?!\w|-[a-z])"
_LINK = r"(?:dall['’]|dal|dai|da|al|all['’]|a|ed|e|,|-|–)"
_LIST = rf"(?:(?:{_LINK}\s*)*{_NUMBER}\s*)+"
_THE = r"(?:(?:il|la|lo|i|gli|gi|le)\s+|l['’]\s*)?"
_ORDINALS = ["primo", "secondo", "terzo", "quarto", "quinto", "sesto", "settimo", "ottavo", "nono", "decimo"]
# a note holds several statements: "Legge abrogata dalla l.r. 13/99, art. 37 Comma abrogato dal terzo comma ..."
_CUT = re.compile("|".join((
    r"(?:(?<=[^\W_]{2}\.)|(?<=[\d)\]”\"»]\.)|(?<=\s\.)|(?<=[;:]))\s+(?=[\"“«(*\s]*(?-i:[A-ZÈ])[a-zà'’])",
    rf"(?<=[;.)])\s+(?={_THE}(?:presente\s+|(?:{'|'.join(_ORDINALS)})\s+)?(?:articolo|comm[ai]|legge)\s+(?:[^\s,;]+\s+){{0,3}}?{_CHANGED})",
    rf"\s+(?=(?-i:(?:Il\s+|La\s+|L['’]\s*)(?:presente\s+)?[a-z]+|Articol[oi]|Comm[ai]|Legge|Letter[ae])(?:\s+[^\s,;]+){{0,4}}?\s+{_CHANGED})",
    r"\s+(?=(?:l['’]\s*articolo|il\s+presente\s+(?:articolo|comma|regolamento|provvedimento)|la\s+presente\s+legge)\s+(?:è|risulta)\s)",
    r"(?<=\.)(?=(?-i:Il|La)\s+presente\s)|\s+(?=(?-i:Il\s+TAR|La\s+Corte\s+costituzionale)\b)",
    rf"\s+(?=\(\d+\w{{0,3}}(?:\s+(?:{LATIN_RE}))?\)\s+\w)")), re.I)
_LEAD = rf"\W*(?:\d+\w{{0,3}}(?:\s+(?:{LATIN_RE}))?\)\s*)?\W*(?:(?:successivamente|inoltre|infine|poi|quindi|peraltro|pertanto),?\s+)*"
_SUBJECT = re.compile(rf"{_LEAD}{_THE}(?:intero\s+testo\s+del(?:la)?\s+)?(?:present[ei]\s+)?(?P<noun>articol[oi]|articiolo|artt?\.|comm[ai]"
                      rf"|legge|regolamento|provvedimento|cap[oi]|titol[oi]|sezion[ei])(?!\w)(?P<numbers>\s*{_LIST})?(?P<rest>.*)", re.I | re.S)
# "(prima sostituito da art. 45 ..., successivamente abrogato da art. 32 ...)": of what the note stands on
_NO_SUBJECT = re.compile(rf"{_LEAD}(?:(?:è\s+stat[oa]|già|prima|dapprima|così|\w+mente|poi)\s+)*(?={_CHANGED}(?P<ends>[oia])\b)(?P<rest>.*)", re.I | re.S)
_THIS = re.compile(r"(?<!sarà )\babrogat[oa]\s+(?:il\s+presente\s+(?P<noun>articolo|comma)|la\s+presente\s+(?P<law>legge))", re.I)
# "L'art. 2, comma 3, è stato abrogato"
_A_PART = re.compile(r"\s*(?:unic[oa]\b)?\s*,?\s*(?:(?:il|la)\s+)?(?:(?:primo|secondo|terzo|quarto|quinto|ultimo)\s+)?"
                     r"(?:comm[ai]|lett|punt|numer|alinea|period)", re.I)
# what a comma does to another act: "Il comma 2 conferma l'abrogazione della l.r. ...", "Il comma 17 sostitutisce la lett. b) ..." (l.r. Marche 13/2015)
_DOES = (r"(?:(?:aggiung|inserisc|introduc|sopprim|sostitut?isc)(?:e|ono)"
         r"|(?:abrog|apport|conferm|elev|integr|modific|ridetermin|rinumer)(?:a|ano))(?!\w)")
# "Articolo modificativo dell'art. 10 della l.p. ..., abrogato ora ...", "Articolo che ha abrogato la l.r. 7/1980"
_ITS_WORK = re.compile(rf"\s*(?:\w+iv[oi]\b|di\s+(?:modifica|abrogazione|sostituzione|integrazione)|che\s+(?:ha|hanno)\b|{_DOES})", re.I)
_OF_LAW = re.compile(r"\s*,?\s*(?:del(?:la|lo)?|dell['’]|dei|degli|delle)(?!\w)\s*(?:(?P<this>presente)|(?:legge(?:\s+regionale)?|l\.\s*r\.)\s*"
                     r"(?:n\.\s*)?(?P<number>\d+)\s*(?:/|del\s+)\s*(?P<year>\d+))?", re.I)
_REPEALED = re.compile(r"\b(?:abrogat|soppress)(?P<end>[oaie])\b", re.I)
_NOT_YET = re.compile(r"\b(?:(?:ha|hanno|aveva)|sar(?:à|a['’]|anno)|verr(?:à|a['’]|anno)|sua\s+volta)\s+(?:\w+\s+)?$", re.I)
_OBJECT = re.compile(r"\s+(?:(?:il|la|i|gli|le)\s+(?!\d)|l['’]\s*(?!\d)|(?:ultim[oi]\s+)?(?:comm[ai]|articol[oi]|letter[ae]|parol[ae]|period[oi]|punt[oi])\b)", re.I)
# Emilia-Romagna names the commi after the verb: "(modificati commi 1 e 4, abrogati commi 2 e 3 da art. 18 L.R. 30 giugno 2008, n. 10)"
_COMMI_AFTER = re.compile(rf"\b(?:abrogat|soppress)[oi]\s+comm[ai]\s+(?P<numbers>{_LIST})(?=\W*(?:da|modificat|sostituit|aggiunt|$))", re.I)
_STRAIGHT = re.compile(r"\s*(?:(?:è|sono)\s+(?:stat[oaie]\s+)?)?(?:\w+mente\s+|già\s+)?", re.I)
_LESS = re.compile(r"\blimitatament|\bparzialment|\b(?:in|(?:per|nel)\s*la)\s+parte\b|\bnelle\s+parti\b|\bnon\s+(?:è|sono)\b"
                   r"|\brichiamat\w+\s+in\s+vigore|\brivive\b", re.I)
# "salvo quanto previsto dall'art. 32 della stessa L.R. 33/2006" is a rule on what was done before, and leaves nothing of the law
_BUT = re.compile(r"\beccezion|\beccett|\btranne\b|\besclus|\bancora\s+vigent|\bsalv[oaie]\b(?!\s+(?:quanto|(?:la\s+)?norma\s+transitoria|gli\s+effetti)\b)", re.I)
# a note on a law that the source keeps in full: the repeal was undone, waits, or is what the editors make of it
_STANDS = re.compile(r"\bripristin|\breviviscen|\blegge\s+resta\s+in\s+vigore|\bimplicit|\bnon\s+espressamente", re.I)


def statements(note: str) -> list:
    return [s.strip() for s in _CUT.split(re.sub(r"\s+", " ", note)) if s.strip()]


def _runs(words: str) -> list:
    """"dal 4 al 7", "5, 5 bis e 8": the first and the last number of each run."""
    out, to = [], False
    for t in re.findall(rf"{_NUMBER}|[a-z]+['’]?|[,\-–]", words, re.I):
        if t[0].isdigit():
            n = common.desig(t)
            if to and out:
                out[-1] = (out[-1][0], n)
            else:
                out.append((n, n))
        to = t.lower() in ("a", "al", "all'", "all’", "-", "–")
    return out


def _was_repealed(words: str, ends: str) -> bool:
    """Whether the words after a subject say that it was repealed: a participle that agrees with it, or that follows it
    at once ("Legge abrogato dall'art. 89 ..."), and has no object of its own ("soppressi commi 2, 3 e 4")."""
    for m in _REPEALED.finditer(words):
        before = words[:m.start()]
        if (m["end"].lower() in ends or _STRAIGHT.fullmatch(before)) and not _NOT_YET.search(before) and not _OBJECT.match(words[m.end():]):
            return True
    return False


def claims(note: str, on: str, number: str, year: str) -> list:
    """What a note says was repealed: (unit, numbers, statement). The unit is "article", "comma", "law", or "part": the law but
    for some of it. The numbers are None for the one that the note stands on, or in. on: the unit it stands on, or "law";
    number, year: of its law."""
    out, told = [], statements(note) if _REPEALED.search(note) else []
    for i, s in enumerate(told):
        rest = " ".join(told[i:])
        if _LESS.search(s) or on == "law" and _STANDS.search(rest):
            continue
        law = "part" if _BUT.search(rest) else "law"
        if m := _THIS.search(s):
            out.append((law if m["law"] else "comma" if m["noun"].lower() == "comma" else "article", None, s))
            continue
        m = _SUBJECT.match(s)
        if not m:
            out += [("comma", _runs(after["numbers"]), s) for after in _COMMI_AFTER.finditer(s)]
            m = _NO_SUBJECT.match(s)
            if m and _was_repealed("," + m["rest"], "oi" if m["ends"] in "oi" else "a") and (m["ends"] in "oi" or on != "comma"):
                out.append((law if m["ends"] == "a" or on == "law" else on, None, s))  # "Abrogata dalla l.r. 4/2013 ...": the law
            continue
        noun, rest, runs = m["noun"].lower(), m["rest"], _runs(m["numbers"] or "") or None
        if _A_PART.match(rest) or _ITS_WORK.match(rest):
            continue
        of = _OF_LAW.match(rest)
        if of and not of["this"] and (of["number"], (of["year"] or "")[-2:]) != (number, year[-2:]):
            continue  # "L'articolo 5 della l.r. 7/1980 è stato abrogato ...", of another law
        if noun in ("legge", "regolamento", "provvedimento"):
            if not runs and not re.match(r"\s*(?:regionale|provinciale)?\s*(?:n\.\s*)?\d", rest) and _was_repealed(rest, "a" if noun == "legge" else "o"):
                out.append((law, None, s))
        elif noun.startswith(("cap", "titol", "sezion")):  # "Capo III e articoli da 38 a 41 abrogati ..."
            if _was_repealed(rest, "aei" if noun.startswith("sezion") else "oi"):
                named = re.match(rf"[^,;]*?\be\s+(?:gli\s+)?articol[oi]\s+({_LIST})", rest, re.I)
                out.append(("article", _runs(named[1]) if named else None, s))
        elif _was_repealed(rest, "i" if noun in ("articoli", "artt.", "commi") else "oi" if runs and len(runs) > 1 else "o"):
            out.append(("comma" if noun.startswith("comm") else "article", runs, s))
    return out


# --- the law ----------------------------------------------------------------------------------

def _within(n, runs: list) -> bool:
    return n is not None and any(lo and hi and lo <= n <= hi for lo, hi in runs)


def _number(c: dict):
    return common.desig(re.sub(r"\W+$", "", c.get("n") or ""))


def _on_all(said: list, c: dict, t: str) -> list:
    """What the notes of a comma say of it. The source may run the next commi together with it: comma 36 of l.r. Trentino-Alto
    Adige 10/1998, art. 19, is "(omissis) 37.", where one note says what comma 36 does to another act and the next "Comma
    abrogato". So a note counts only where there is one for each, or one on "Commi"."""
    numbers = re.findall(rf"(?:^|(?<=[\s.;]))({_NUMBER})\s*\.(?=[\s.(\[{STRUCK}]|$)", t, re.I)
    held = {tuple(n) for n in (_number(c), *map(common.desig, numbers)) if n}
    return said if len(said) >= len(held) or any(re.search(r"\bcommi\b", s, re.I) for s in said) else []


# "Il comma 5 sostituisce il secondo comma dell'art. 1, l.r. 14 marzo 1994, n. 8.", "Il comma 2, modificato dall'art. 1, l.r. 15 ottobre
# 1996, n. 43, sostituisce l'allegato ..."; without its verb: "Il comma 3 il comma 2 dell'art. 2, l.r. 29 agosto 1994, n. 36."
_AMENDS = re.compile(rf"\b(?:comm[ai]\s+(?P<numbers>{_LIST})|(?P<ordinal>{'|'.join(_ORDINALS)})\s+comma\s+)"
                     rf"(?:,(?:(?!\bil\s+comma|\bi\s+commi|abrogat|soppress)[^;]){{0,110}}?[,:]\s*(?:-\s*)?)?(?:{_DOES}|il\s+comma\s+\d)", re.I)


def _amending(x: dict, notes: list, told: list) -> dict:
    """The article without the marks of the commi that the source leaves out because they amend another act, as its note says:
    the converter marks each comma that the site of the Marche shows as dots. The site has a note on every article that another act
    has changed, so where there is none nothing was repealed."""
    said = [m for n in notes for m in _AMENDS.finditer(n)]
    if notes and not said:
        return x
    numbers, places = [r for m in said for r in _runs(m["numbers"] or "")], [_ORDINALS.index(m["ordinal"].lower()) for m in said if m["ordinal"]]
    repealed = [r for _, unit, runs, _ in told if unit == "comma" for r in runs or []]
    commi = [{k: v for k, v in c.items() if k != "x"} if c.get("x") and re.fullmatch(r"[\s.…]+", c["t"]) and not c.get("notes")
             and (not notes or i in places or _within(_number(c), numbers)) and not _within(_number(c), repealed) else c for i, c in enumerate(x["c"])]
    return {**x, "c": commi}


def _read_article(x: dict, told: list, elsewhere: list) -> dict:
    """An article with its marks. told: what its notes say, with the comma each stands on (None: on the article);
    elsewhere: the numbers of articles that the notes of the whole law name."""
    commi, texts, d = x["c"], outside_brackets(x["c"], True), x.get("d")
    said = [s for _, unit, runs, s in told if unit == "article" and (runs is None or _within(d, runs))]
    of_law = [s for on, unit, _, s in told if unit in ("law", "part") and on is None]
    if nothing_left(texts):
        said += [s for runs, s in elsewhere if _within(d, runs)] + (of_law if all_struck(commi, texts) else [])
    elif not mostly_struck(commi, texts):
        said = []
    if said:
        return {**x, "x": True, "note": said[0]}
    marked, texts = [], outside_brackets(commi)
    for i, c in enumerate(commi):
        said = _on_all([s for on, unit, runs, s in told if unit == "comma" and on == i and runs is None], c, texts[i])
        said += [s for _, unit, runs, s in told if unit == "comma" and runs and _within(_number(c), runs)]
        said += of_law if all_struck([c], [texts[i]]) else []
        if not c.get("x") and said and nothing_left([texts[i]]):
            notes = c.get("notes") or []
            c = {**c, "x": True, "notes": notes if any(map(_REPEALED.search, notes)) else [*notes, said[0]]}
        marked.append(c)
    x = {**x, "c": marked} if marked != commi else x
    if any(c.get("x") for c in marked) and all_struck(marked, outside_brackets(marked)):
        note = x.get("note") or next((n for c in marked for n in c.get("notes") or [] if _REPEALED.search(n)), "")
        x = {**x, "x": True, **({"note": note} if note else {})}
    return x


def _with_its_repeal(x: dict, told: list) -> dict:
    """An article that its converter marked, with the words on its repeal: they may stand on one of its commi, while the article's
    own note tells how a comma was changed before."""
    said = [s for _, unit, runs, s in told if unit == "article" and (runs is None or _within(x.get("d"), runs))]
    return x if not said or any(on is None and unit != "comma" for on, unit, _, _ in told) else {**x, "note": said[0]}


def _as_read(x: dict, articles: dict) -> dict:
    """An article with the repeals that were read in the acts: its own, or those of its commi, and its own again where no comma is left."""
    d = tuple((x.get("d") or ())[:2])
    if d in articles:
        return {**x, "x": True, "note": articles[d]}
    notes = [n and articles.get((*d, n[0], n[1] or 1)) for n in map(_number, x["c"])]
    commi = [{**c, "x": True, "notes": [note, *(n for n in c.get("notes") or [] if n != note)]} if note else c for c, note in zip(x["c"], notes)]
    gone = any(notes) and all(c.get("x") for c in commi)
    return {**x, "c": commi, **({"x": True, "note": next(filter(None, notes))} if gone else {})}


def read(law: dict, whole: dict, articles: dict = None) -> dict:
    """The law with the marks that its notes give it. whole: {key: note} of the laws whose repeal was read in the act that repeals
    them, with "" for one that stands whatever its note says; articles: {(number, suffix): note} of the articles of this law whose
    repeal was read so, while the source keeps their text, and {(number, suffix, number of the comma, rank): note} of the commi."""
    if law.get("status") != "live":
        return law  # repealed as a whole, or a text of a bulletin, which tells nothing of what came after it
    number, year = str(law["number"]), law["date"][:4]
    parts, said, stand = [], [], []
    for p in law["parts"]:
        notes = [[x["note"]] if x.get("note") else x.get("notes") or [] for x in p["articles"]]
        told = [[(None, *claim) for n in ns for claim in claims(n, "article", number, year)]
                + [(i, *claim) for i, c in enumerate(x["c"]) for n in c.get("notes") or [] for claim in claims(n, "comma", number, year)]
                for x, ns in zip(p["articles"], notes)]
        elsewhere = [(runs, s) for t in told for _, unit, runs, s in t if unit == "article" and runs]
        marked = [_with_its_repeal(x, t) if x.get("x") else _read_article(_amending(x, ns, t), t, elsewhere) for x, ns, t in zip(p["articles"], notes, told)]
        if articles and not p.get("name"):
            marked = [_as_read(x, articles) for x in marked]
        parts.append({**p, "articles": marked})
        for x, t in zip(marked, told):
            of_law = [s for _, unit, _, s in t if unit == "law"]
            said += of_law
            stand += [x] if x.get("d") and not x.get("x") and not of_law else []
    if not all(nothing_left(outside_brackets(x["c"], True)) for x in stand):
        said = []
    of_law = [n for n in [*(law.get("notes") or []), law.get("status_note") or ""] if any(u == "law" for u, _, _ in claims(n, "law", number, year))]
    law, note = {**law, "parts": parts}, whole.get(law["key"], next(iter(of_law + said), ""))
    return {**law, "status": "repealed", "status_note": note} if note else law


# --- a source that strikes what was repealed, and mostly says no more -------------------------

_NOTE_SIGN = re.compile(rf"\[\s*\d+(?:\s*(?:{LATIN_RE}))?\s*\]", re.I)
_COURT = re.compile(r"\billegittimit|\bcorte\s+costituzionale", re.I)


def _on_its_repeal(law: dict) -> str:
    """The words on the repeal of a law that the Council lists as repealed. The converter keeps the first of its page with "abrogat",
    which may tell of one article or comma, or of another act: a note on the law goes before them."""
    number, year, note = str(law["number"]), law["date"][:4], law.get("status_note") or ""
    on_law = [n for n in (note, *(law.get("notes") or [])) if any(u in ("law", "part") for u, _, _ in claims(n, "law", number, year))]
    return on_law[0] if on_law else "" if claims(note, "law", number, year) else note


def struck(law: dict) -> dict:
    """A law of Basilicata as its square brackets say. They hold the text that was repealed, and what the Constitutional Court
    annulled, which has a note and is left as it is. A law with every article in brackets was repealed."""
    if law.get("status") == "repealed":
        return {**law, "status_note": _on_its_repeal(law)}
    if law.get("status") != "live":
        return law
    parts, repealed, stands = [], False, False
    for p in law["parts"]:
        articles = []
        for x in p["articles"]:
            commi = [{**c, "t": _NOTE_SIGN.sub("", c["t"])} for c in x["c"]]
            annulled = [any(map(_COURT.search, z.get("notes") or [])) for z in (x, *commi)]
            texts = outside_brackets(commi, True)
            gone = bool(x.get("x")) or STRUCK in "".join(texts) and nothing_left(texts) and not any(map(of_its_own, commi, texts))
            if gone and not x.get("x") and not any(annulled):
                x = {**x, "x": True}
            elif not gone:
                texts = outside_brackets(commi)
                marks = [not c.get("x") and STRUCK in t and nothing_left([t]) and not of_its_own(c, t) and not annulled[0] and not a
                         for c, t, a in zip(commi, texts, annulled[1:])]
                x = {**x, "c": [{**c, "x": True} if m else c for c, m in zip(x["c"], marks)]} if any(marks) else x
            articles.append(x)
            repealed, stands = repealed or bool(x.get("x")), stands or not gone
        parts.append({**p, "articles": articles})
    return {**law, "parts": parts, **({"status": "repealed"} if repealed and not stands else {})}
