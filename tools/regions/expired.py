"""Regional rules that have run their course, so that nobody applies the dead reference any more.

The rules of state law find the sentence that holds the reference (tools/state/apart.py, expired): a law about one case,
a term gone by, a class of past cases closed fifty years ago or more, a staff agreement for years gone by. ONE_CASE adds
what the Regions call their laws about one municipality ("Distacco della frazione di Seio dal Comune di Cavareno e sua
aggregazione al Comune di Sarnonico") or about one decree ("Convalidazione del decreto del Presidente della Giunta
regionale n. 51 del 24 febbraio 1976"). apart.years_gone_by finds the sentences that set a rule for named years, the last of
them over ("Per l'anno 1998 le scadenze di cui agli articoli 3 e 4 della l.r. 20 gennaio 1997, n. 11 sono prorogate di
sessanta giorni"). for_a_time adds those that set a time to themselves: until something comes ("fino all'entrata in vigore
del regolamento"), until a day or a year gone by, for the meantime ("nelle more") or for the first application of a law.

In regional law these rules only propose. A term gone by does not end every rule: "la Giunta regionale approva, entro
sessanta giorni dall'entrata in vigore della presente legge, i criteri" asks for criteria that hold after the term, and
the same goes for a plan, a committee, a register, a limit to respect from a day on. And "until the regulation" does not
tell whether the regulation came. So each sentence is read (data/region-expired-reviews.json), and the reading decides:

  ended        the sentence has nothing left to do: the reference is reported apart, in the tier "expired". A rule for a
               time has ended when what it waited for came or its day is gone, when it only kept an old rule going and the
               Region did away with that, when the matter was ordered anew, or when what it speaks of is past; a note says
               what shows it
  lasts        what it orders holds after the term, its time begins again with every case, only an aside in it is for a
               time, or the words that look like a time give an amount, a place or a condition: the reference stays a
               fault
  either way   the words can be read in both ways, or nothing shows that their time is over (so it is where what it waits
               for can no longer come, and what it orders until then can still be applied): it stays a fault

A reading holds for its place (act, article, comma) and for the words it was made on: a sentence whose words change, or
that nobody has read, stays a fault. region_findings.py prints the sentences that the rules propose and nobody has read,
ready for the file.

  proposed(title, date, sentence, now)  "one-off", "deadline", "closed class", "past years", "years gone by" or None
  sets_a_time(sentence, now)            whether the sentence sets a time to itself
  words(text, context)                  the words that a reading is made on
  load(path)                            the readings: (act, article, comma, words) -> verdict
  ended(f, act, text, now)              the pattern, for a finding f whose sentence was read as ended
  for_a_time(f, act, text, now)         "until", for a finding whose sentence set a time to itself and was read as ended
  to_read()                             the sentences that these two met and nobody has read, as lines for the file
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools", "state"))
import apart  # noqa: E402

REVIEWS = os.path.join(ROOT, "data", "region-expired-reviews.json")
BY_TITLE = ("one-off", "past years")  # the patterns that read the title of the law, not the sentence
READ = {}  # load(), set by region_findings.main
UNREAD = {}  # (act, article, comma, words) -> the entry to read, as ended() and for_a_time() meet them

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

# "fino a", up to the words that say until when
_UNTIL = re.compile(
    r"\b(?:fin|sin)(?:o\s+(?:a(?:d|i|gli|l(?:l[aeo])?)?\b|all(?:['’´]|\s|(?=[aeiouh]))|quando\b)|ch[eé]\b"
    r"|\s*tanto\s+che\b)\s*"
    r"(?:(?:stessa\s+)?data\s+del\s*|tutto\s+(?:il\s+)?|anno\s+)?", re.I)
# a day of the calendar, or a year
_DAY = re.compile(r"(?:\d{1,2}[°º]?\s*(?:(?:%s)\s|[./-]\s*\d{1,2}\s*[./-])\s*)?(?P<year>(?:19|20)\d\d)\b"
                  % "|".join(apart._MONTHS.split()), re.I)
# what sets no time: an amount, how long a loan runs, an age, a place
_AMOUNT = re.compile(
    r"(?:una?\s+)?(?:(?:euro|l\.|mq)(?!\w)"
    r"|(?:\d[\d.]*(?![\d°º])|(?:due|tre|quattro|cinque|sei|sette|otto|nove|dieci"
    r"|(?!\w*esim)(?:(?:quindic|vent|trent|quarant|cinquant|sessant|settant|ottant|novant|cent)\w+|\w+cento))\b)"
    r"(?!\s+(?:giorni|mesi|anni)\s+d(?:al|op|ec))"
    r"|(?:massimo|limit[ei]|importo|misur[ae]|ammontare|concorrenza|livello|tensione|raggiungimento|recapito|comune)\b"
    r"|compimento\s+del\s+\w+\s+anno\b)", re.I)
_MEANWHILE = re.compile(
    r"\bin\s+(?:attesa\b|pendenza\s+d)|\bnelle\s+more\b|\bnel\s+frattempo\b"
    r"|\b(?:in|nel(?:la)?)\s+(?:via|fase|periodo|regime)\s+(?:transitori|di\s+transizione)"
    r"|\b(?:in|nella)\s+(?:(?:fase|via)\s+di\s+)?prima\s+(?:applicazion|attuazion)|\bin\s+sede\s+di\s+prim[ao]\b"
    r"|\b(?:nella|alla)\s+prima\s+(?:fase|formazion)", re.I)


def proposed(title: str, date: str, sentence: str, now: int):
    """The pattern by which the rule may have run its course, or None."""
    if ONE_CASE.match(apart._squash(title)):
        return "one-off"
    return apart.expired(title, date, sentence, now) or ("years gone by" if apart.years_gone_by(sentence, now) else None)


def sets_a_time(sentence: str, now: int) -> bool:
    """The sentence holds until something comes, until a day or a year gone by, for the meantime or for the first
    application of a law."""
    if _MEANWHILE.search(sentence):
        return True
    for m in _UNTIL.finditer(sentence):
        day = _DAY.match(sentence, m.end())
        if day and int(day["year"]) < now or not day and not _AMOUNT.match(sentence, m.end()):
            return True
    return False


def words(text: str, context: str) -> str:
    """The sentence of the comma (text) that holds the reference, on one line. Where it cannot be told, the words that the
    finding quotes around the reference."""
    return apart._squash(apart.reference_sentence(text, context) or context)


def load(path: str = REVIEWS) -> dict:
    return apart.load_expired(path)


def _read(f: dict, act, sentence: str, why: str):
    """why, where this sentence of the place of f was read as ended, or None. One that nobody has read goes into UNREAD."""
    key = f["citing"], f["article"], f["comma"], sentence
    if key not in READ:
        UNREAD.setdefault(key, {"act": f["citing"], "article": f["article"], "comma": f["comma"], "why": why,
                                **({"title": act.title} if why in BY_TITLE else {}), "sentence": sentence})
        return None
    return why if READ[key] == "ended" else None


def ended(f: dict, act, text: str, now: int):
    """The pattern, where the words that hold the reference of f were read as ended, or None. text: the words of the citing
    comma. Words that a rule proposes and nobody has read go into UNREAD."""
    sentence = words(text, f.get("context") or "")
    why = proposed(act.title, act.date, sentence if text else "", now)
    return why and _read(f, act, sentence, why)


def for_a_time(f: dict, act, text: str, now: int):
    """"until", where the words that hold the reference of f set a time that was read as over, or None. Asked last: such words
    often name an old law on purpose, to keep it in force (purpose.py), and then there is nothing to ask."""
    sentence = words(text, f.get("context") or "")
    return _read(f, act, sentence, "until") if text and sets_a_time(sentence, now) else None


def to_read() -> list:
    """The sentences in UNREAD as lines for the file, with the verdict left open."""
    return apart.to_read(UNREAD)
