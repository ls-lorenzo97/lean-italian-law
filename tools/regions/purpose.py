"""Regional references that name an old law on purpose: the words show that their author knew that the text was no longer
law, or say what becomes of it, so that there is nothing to correct.

Many a later law has to name an old one: for what was done under it ("per le opere realizzate ai sensi della l.r. 3/2002
e della l.r. 25/1987"), because it is gone ("alle soppresse autorità d'ambito territoriale ottimale di cui agli articoli
148 e 201"), to keep it in force for a while ("continuano ad applicarsi le norme dei regolamenti regionali"), or to say
how it is to be read ("vanno intesi nel senso che"). Other laws name a dead law as if it were alive ("riconosciute ai
sensi del decreto legislativo 18 maggio 2001, n. 228, articolo 27", ten months after that article was repealed), and the
same words can stand in both. So two rules only propose a sentence:

  the day    the text that it names was already repealed on the date of the citing law
  the words  they speak of a repeal, of a law that goes on applying, or of how a text is to be read

and each sentence is read (data/region-purpose-reviews.json). The reading decides, for each law that the sentence names:

  past       what was done under the law while it was law
  kept       the words keep the old law in force, for some cases or for a time
  gone       they say that the law, or what it asks for, is gone, or settle what its repeal leaves open
  explained  they say how it is to be read, or what stands in its place
  fault      they name it as if it were law, or can be read so: the reference stays a fault

The first four are reported apart, in the tier "named on purpose". "past" and "kept" count only where the law was gone on
the date of the citing one: before that day the same words name a law in force. A reading holds for its place (act,
article, comma), for the words it was made on and for the law it was made on: a sentence whose words change, or that
nobody has read, stays a fault. region_findings.py prints the sentences that the rules propose and nobody has read, ready
for the file.

  proposed(sentence, made, ended)  "before", "gone", "kept", "explained" or None
  load(path)                       the readings: (act, article, comma, words) -> {law: verdict}
  named(f, act, text)              the reading of a finding f whose law is named on purpose, or None
  to_read()                        the sentences that named() met and nobody has read, as lines for the file
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import expired  # noqa: E402

REVIEWS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "data", "region-purpose-reviews.json")
VERDICTS = ("past", "kept", "gone", "explained", "fault")
BY_THE_DAY = ("past", "kept")  # only where the law was gone on the date of the citing one
REPEALED = ("act-repealed", "article-repealed", "comma-repealed")
READ = {}  # load(), set by region_findings.main
UNREAD = {}  # (act, article, comma, words) -> the entry to read, as named() meets them

WORDS = (
    ("gone", re.compile(
        r"\babrog(?:at[oaie]|ar[ei]|ando|a|ano|ava|avano|azion[ei]|hino|hi)\b"
        r"|\b(?:previgent[ei]|soppress[oaie]|abolit[oaie]|pregress[oaie])\b"
        r"|\bnon\s+pi[uù]'?\s+(?:in\s+vigore|vigent)|\bcessat\w+\s+di\s+(?:avere|produrre)"
        r"|\b(?:vigente|vigenti|in\s+vigore)\s+(?:prima|fino|anteriormente|alla\s+data)", re.I)),
    ("kept", re.compile(
        r"\bcontinu\w+\s+(?:a|ad)\s+(?:applicar(?:si|e)|avere|produrre|trovare|essere|esplicare|disciplinare|regolare|valere|restare"
        r"|osservar(?:si|e))"
        r"|\b(?:resta|restano|rimane|rimangono)\s+in\s+vigore|\b(?:trova|trovano)\s+ancora\s+applicazione"
        r"|\bsi\s+applic\w+\s+ancora|\bultrattiv", re.I)),
    ("explained", re.compile(
        r"\binterpret|\bnel\s+senso\s+(?:che|di|del|della|dell|dei|degli|delle|per)\b"
        r"|\b(?:deve|devono|va|vanno|debbono|debba)\s+(?:cos[iì]\s+)?(?:intender|intes|interpret)", re.I)),
)


def proposed(sentence: str, made: str, ended):
    """Why the sentence of an act made on one day may name on purpose a text repealed on another (None: nobody knows when):
    "before", where the text was gone on that day, or what its words speak of; None where nothing proposes it."""
    if ended and made and ended <= made:
        return "before"
    return next((why for why, words in WORDS if words.search(sentence)), None)


def load(path: str = REVIEWS) -> dict:
    with open(path, encoding="utf-8") as fh:
        rows = json.load(fh)["sentences"]
    wrong = [f"{r['act']}, {r['article']}, {r['comma']}" for r in rows if not set(r["laws"].values()) <= set(VERDICTS)]
    if wrong:
        raise ValueError(f"readings with a verdict that is none of {VERDICTS}: {wrong}")
    return {(r["act"], r["article"], r["comma"], r["sentence"]): r["laws"] for r in rows}


def named(f: dict, act, text: str):
    """How the words that hold the reference of f name its law on purpose, where they were read so, or None. text: the words
    of the citing comma. Words that a rule proposes and nobody has read for that law go into UNREAD."""
    if f["result"] not in REPEALED:
        return None
    read = expired.words(text, f.get("context") or "")
    why = proposed(read, act.date, f.get("repeal_date"))
    if why is None:
        return None
    key = f["citing"], f["article"], f["comma"], read
    verdict = READ.get(key, {}).get(f["target"])
    if verdict is None:
        entry = UNREAD.setdefault(key, {"act": f["citing"], "article": f["article"], "comma": f["comma"], "laws": {}, "sentence": read})
        entry["laws"][f["target"]] = ""
    if verdict in (None, "fault") or verdict in BY_THE_DAY and why != "before":
        return None
    return verdict


def to_read() -> list:
    """The sentences in UNREAD as lines for the file, with the verdicts left open."""
    return [json.dumps(e, ensure_ascii=False) for _, e in sorted(UNREAD.items())]
