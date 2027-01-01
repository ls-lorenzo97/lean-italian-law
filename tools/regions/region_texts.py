"""Text checks on every live regional law: impossible dates, deadlines already passed when the law
was made, repeated words and repeated groups of words.

  python3 -I tools/regions/region_texts.py

The checks of tools/state/texts.py (the finders of tools/textchecks.py, the same Lean definitions
in ItLaw/Checks/Text.lean), run over data/model/regions/<region>.jsonl.gz. Writes
data/model/regions/texts/<region>.jsonl.gz.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "state"))
import common  # noqa: E402
import own_notes  # noqa: E402
import region_refs  # noqa: E402
import texts as T  # noqa: E402  (tools/state/texts.py)
import textchecks  # noqa: E402  (tools/textchecks.py)

OUT = os.path.join(common.MODEL, "texts")

STATE_DONE_BY = T.done_by
# participles the state forms do not list, right before "entro", after a noun: "debiti sorti entro il",
# "carte contabili ... sorte entro la data del", "mutui contratti entro il"
_REG_DONE_BY = re.compile(r"(\S+)\s+(?:gia['\u2019]\s+)?((?:sort|insort|contratt)[oaie])\s+$", re.I)
# "200 unit\u00e0 a tempo pieno ridotte ai sensi dell'articolo 7, comma 4, della legge provinciale 23 dicembre 2005, n. 13, entro il"
_REDUCED_BY = re.compile(r"(\S+)\s+(ridott[oaie])\s+ai\s+sensi\s+dell[^;:]{0,120},\s+$", re.I)
# a perfect infinitive: "spese ... che devono essere state effettuate entro e non oltre il": a condition
# on what was done by then
_PERFECT_INFINITIVE = re.compile(r"\besser(?:e)?\s+stat[oaie]\s+[a-z\u00e0-\u00f9]+[oaie]\s+(?:e\s+non\s+oltre\s+)?$", re.I)
# a window: "opere abusive realizzate dopo il 1\u00ba settembre 1967 ed entro il 29 gennaio 1977"
_WINDOW = re.compile(r"\bdopo\s+(?:il|l['\u2019])\s*\d{1,2}\s*[\u00b0\u00ba]?\s*(?:[a-z]+\s+|[./]\d{1,2}[./])\d{4}\s*,?\s+ed?\s+$", re.I)


def done_by(t: str, start: int) -> bool:
    """tools/state/texts.py done_by, and four forms found in regional laws (see the patterns)."""
    if STATE_DONE_BY(t, start):
        return True
    e = t.rfind("entro", max(0, start - 40), start)
    if e < 0:
        return False
    m = _REG_DONE_BY.search(t, max(0, e - 80), e)
    if m and not textchecks._AUX_OR_ARTICLE.fullmatch(m.group(1)):
        return True
    m = _REDUCED_BY.search(t, max(0, e - 180), e)
    if m and not textchecks._AUX_OR_ARTICLE.fullmatch(m.group(1)):
        return True
    return bool(_PERFECT_INFINITIVE.search(t, max(0, e - 80), e) or _WINDOW.search(t, max(0, e - 80), e))


STATE_SPECIES, STATE_LISTED = T.species, T.listed
_LATIN = re.compile(r"(?:us|um|ii|is|ae|a|i|es|ix|ex|ax|as|os)$")
# German words in the Italian text of a law of Bolzano: a relative pronoun and the article, "Personen, die die Pflichtschule abgeschlossen haben"
_GERMAN = re.compile(r"die|der|das|den|dem|sie", re.I)
_GENUS = re.compile(r"(\(\s*)?\b[A-Z][a-z]{2,}\s+$")


def species(t: str, r: dict) -> bool:
    """tools/state/texts.py species, and a subspecies named after its species: "Tarantola
    mauritanica (Tarentola mauritanica mauritanica)", "Podarcis sicula sicula, Podarcis sicula
    latastei" (a genus, then the epithet twice); and the words that German repeats, in a law of Bolzano."""
    if STATE_SPECIES(t, r):
        return True
    w1, w2 = r["w1"], r["w2"]
    s, e = r["span"]
    if _GERMAN.fullmatch(w1) and w1.lower() == w2.lower() and not r["sep"].strip():
        return True
    if len(w1) >= 4 and w1.lower() == w2.lower() and re.search(r"\bspecie\s+$", t[max(0, s - 12):s], re.I):
        return True  # "quaglia (preferibilmente della specie coturnix coturnix)"
    m = _GENUS.search(t, max(0, s - 40), s)
    if not m or w1 != w2 or w1 != w1.lower() or len(w1) < 4 or w1 in T._FUNCTION_WORDS or r["sep"].strip():
        return False
    return bool(_LATIN.search(w1) or (m.group(1) and t[e:e + 1] == ")"))


_PAIR = re.compile(r"(?<![\w'\u2019])([A-Za-z\u00c0-\u00d6\u00d8-\u00f6\u00f8-\u00ff]+)[\s.,;:/\-]{1,4}"
                   r"([A-Za-z\u00c0-\u00d6\u00d8-\u00f6\u00f8-\u00ff]+)(?![\w'\u2019])")
_AMOUNT = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?")
_NUMBER = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)*")
# what a scan read wrong: a capital inside a word ("aUre", "debilO"), stray signs, a consonant alone
_SCAN = re.compile(r"[a-z\u00e0-\u00f9][A-Z]|[!~\u00b7|^`{}\u00a6]|(?<![\w'\u2019])[b-df-hj-np-tv-z](?![\w.'\u2019)])")


def listed(t: str, r: dict) -> bool:
    """tools/state/texts.py listed, and a table the regional source ran into one line with single
    spaces: another repeated pair near ("Somme Somme ... rimaste rimaste ... Lire Lire"), a cell on
    its own ("cassa cassa - L. 1.500"), a heading among amounts ("competenza competenza 518.200.000
    cassa 518.200.000") or among many numbers, or the text of a scanned table ("aUre ... del del
    Lavoro, n. legge. bila(lciCl~")."""
    if STATE_LISTED(t, r) or r["w1"].lower() == "mano":  # "mano mano che": as "man mano"
        return True
    s, e = r["span"]
    a, b = max(0, s - 100), min(len(t), e + 100)
    for m in _PAIR.finditer(t, a, b):
        if not s <= m.start() < e and len(m.group(1)) >= 2 and m.group(1).lower() == m.group(2).lower():
            return True
    if len(t.strip()) < 60 and re.search(r"\d", t):
        return True
    w = t[a:b]
    content = len(r["w1"]) >= 4 and r["w1"].lower() not in T._FUNCTION_WORDS
    if content and (len(_AMOUNT.findall(w)) >= 2 or len(_NUMBER.findall(w)) >= 8):
        return True
    if content and t.count("\n") >= 8:
        # a table set out row by row, its cells run together: the word heads a row and its cell
        # ("SERVIZI IGIENICI\nrivestimento rivestimento del pavimento ..."), or ends one beside the
        # next cell ("appuntato forestale forestale Millerighe", "obbligatoria facoltativa facoltativa")
        ls = t.rfind("\n", 0, s) + 1
        le = t.find("\n", e)
        if s - ls <= 40 or (len(t) if le < 0 else le) - e <= 15:
            return True
    return len(_SCAN.findall(w)) >= 3


STATE_STRIP = T.strip_brackets


def strip_brackets(t: str) -> str:
    """The state cleaning, and the soft hyphens a source left inside words ("fisi\u00adche che i dati",
    "miliar\u00addo") taken out, so that a word is read whole."""
    return STATE_STRIP(t.replace("\u00ad", ""))


STATE_COMMI = T.commi_read


def commi_read(art: dict) -> list:
    """The commi in force, with a sign in the place of each letter that the source strikes with square brackets (own_notes.py)."""
    out = []
    for (c, words), places in zip(STATE_COMMI(art), own_notes.struck_words(art)):
        for start, end in places:
            words = words[:start] + own_notes.STRUCK * (end - start) + words[end:]
        out.append((c, words))
    return out


STATE_PARSED = T.parsed


def parsed(line: str) -> dict:
    """The act of a line of the model. One whose words come from the Gazzetta Ufficiale is left out: it prints them for information, and its slips
    ("UPB 7 febbraio 0 marzo 6" for the budget item 7.2.0.3.6) need not be the law's."""
    act = STATE_PARSED(line)
    return {} if act.get("gu") else act


def setup() -> None:
    region_refs.setup()
    T.IX, T.parsed = region_refs.R.IX, parsed
    T.done_by, T.species, T.listed, T.strip_brackets, T.commi_read = done_by, species, listed, strip_brackets, commi_read


def main() -> None:
    setup()
    os.makedirs(OUT, exist_ok=True)
    total = {}
    for path in common.models():
        win, stats = T.process((path, os.path.join(OUT, os.path.basename(path))))
        for k, v in stats.items():
            total[k] = total.get(k, 0) + v
        print(win, stats, flush=True)
    for k in sorted(total):
        print("  %-16s %8d" % (k, total[k]))


if __name__ == "__main__":
    main()
