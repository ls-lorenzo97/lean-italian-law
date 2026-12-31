"""Regional rules that have run their course by their own words, so that nobody applies the dead reference any more.

The rules of state law find the sentence that holds the reference (tools/state/apart.py, expired): a law about one case,
a term gone by, a class of past cases closed fifty years ago or more, a staff agreement for years gone by. ONE_CASE adds
what the Regions call their laws about one municipality ("Distacco della frazione di Seio dal Comune di Cavareno e sua
aggregazione al Comune di Sarnonico") or about one decree ("Convalidazione del decreto del Presidente della Giunta
regionale n. 51 del 24 febbraio 1976").

In regional law these rules only propose. A term gone by does not end every rule: "la Giunta regionale approva, entro
sessanta giorni dall'entrata in vigore della presente legge, i criteri" asks for criteria that hold after the term, and
the same goes for a plan, a committee, a register, a limit to respect from a day on. So each sentence is read
(data/region-expired-reviews.json), and the reading decides:

  ended        the sentence has nothing left to do: the reference is reported apart, in the tier "expired"
  lasts        what it orders holds after the term: the reference stays a fault
  either way   the words can be read in both ways: it stays a fault

A reading holds for its place (act, article, comma) and for the words it was made on: a sentence whose words change, or
that nobody has read, stays a fault. region_findings.py prints the sentences that the rules propose and nobody has read,
ready for the file.

  proposed(title, date, sentence, now)  "one-off", "deadline", "closed class", "past years" or None
  words(text, context)                  the words that a reading is made on
  load(path)                            the readings: (act, article, comma, words) -> verdict
  ended(f, act, text, now)              the pattern, for a finding f whose sentence was read as ended
  to_read()                             the sentences that ended() met and nobody has read, as lines for the file
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools", "state"))
import apart  # noqa: E402

REVIEWS = os.path.join(ROOT, "data", "region-expired-reviews.json")
VERDICTS = ("ended", "lasts", "either way")
BY_TITLE = ("one-off", "past years")  # the patterns that read the title of the law, not the sentence
READ = {}  # load(), set by region_findings.main
UNREAD = {}  # (act, article, comma, words) -> the entry to read, as ended() meets them

ONE_CASE = re.compile(
    r"^\W*(?:"
    # a municipality set up, put back, joined to another, with another border
    r"(?:distacco|aggregazione|fusione(?:\s+per\s+aggregazione)?|ricostituzione|ricostruzione|costituzione|istituzione)\s+"
    r"(?:d(?:el|ella|elle|ei|egli|i)|in|al)\s+(?:nuovo\s+|ex\s+)?"
    r"(?:comun[ei]|frazion[ei]|borgata|localit[aà]|porzione\s+di\s+territorio)\b"
    r"|rettifica\s+dei\s+confini\s+tra\s+i\s+comuni\b"
    r"|modific(?:a|he)\s+(?:de|a)lle\s+circoscrizioni\s+territoriali\s+dei\s+comuni\b"
    # its name
    r"|.{0,80}\bdenominazione\s+del\s+comune\b"
    # one decree of the President of the Region
    r"|convalidazione\s+del\s+(?:decreto\s+del\s+presidente\s+della\s+giunta|d\.?\s*p\.?\s*g\.?\s*r\b)"
    r")", re.I)


def proposed(title: str, date: str, sentence: str, now: int):
    """The pattern by which the rule may have run its course, or None."""
    if ONE_CASE.match(apart._squash(title)):
        return "one-off"
    return apart.expired(title, date, sentence, now)


def words(text: str, context: str) -> str:
    """The sentence of the comma (text) that holds the reference, on one line. Where it cannot be told, the words that the
    finding quotes around the reference."""
    return apart._squash(apart.reference_sentence(text, context) or context)


def load(path: str = REVIEWS) -> dict:
    with open(path, encoding="utf-8") as fh:
        return {(r["act"], r["article"], r["comma"], r["sentence"]): r["verdict"] for r in json.load(fh)["sentences"]}


def ended(f: dict, act, text: str, now: int):
    """The pattern, where the words that hold the reference of f were read as ended, or None. text: the words of the citing
    comma. Words that a rule proposes and nobody has read go into UNREAD."""
    read = words(text, f.get("context") or "")
    why = proposed(act.title, act.date, read if text else "", now)
    if why is None:
        return None
    key = f["citing"], f["article"], f["comma"], read
    if key not in READ:
        UNREAD[key] = {"act": f["citing"], "article": f["article"], "comma": f["comma"], "why": why,
                       **({"title": act.title} if why in BY_TITLE else {}), "sentence": read}
        return None
    return why if READ[key] == "ended" else None


def to_read() -> list:
    """The sentences in UNREAD as lines for the file, with the verdict left open."""
    return [json.dumps({**{k: v for k, v in e.items() if k != "sentence"}, "verdict": "", "sentence": e["sentence"]},
                       ensure_ascii=False) for _, e in sorted(UNREAD.items())]
