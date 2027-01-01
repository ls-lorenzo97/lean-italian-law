"""The act that repealed a regional text, where the source's note does not tell it.

region_findings.repealer reads the act and the day of a repeal in the source's note. Some notes name no act ("Abrogato", or nothing at all), some name
several that repealed a law by parts ("dal combinato disposto dell'art. 62 della l.p. 28 marzo 2003, n. 4 e dell'art. 84 ..."), and some name one with
another day or number that no rule settles. For these the act was looked for in the texts of the Region's acts, and its clause was read
(data/region-repealing-acts.json). A reading goes before the note.

  law, articles, commi  the text: these articles of the law ([number, suffix rank], and two more for a second number: [58, 0, 12, 0] is art. 58.12), or
                        these commi of one article; without them the law, and those of its articles that no reading and no note of their own speaks of
  whole                 true: the law as a whole too, but not its other articles. It went by parts, and these articles, or what clause names, were the
                        last one
  by                    the act that repealed it; null where none was found, and why says what was looked at
  clause, words         the comma of that act that repeals it (article and comma eId) and its words, as they stand there, " ... " for what is left out;
                        clause is null where the text of the act is not held, and why says how the act is known
  from                  the day the repeal took effect, as the clause, another article of the act or a note gives it; without it, or where that day is earlier,
                        the one on which the act came into force (in_force.py)

  load(path)            the readings: (law, article, comma) -> entry
  told(f, note)         (act, day) for the text of a finding f, or None. note: the note on the repeal of a whole law, by its key
  of_the_law(f, act, day)  the day, for an article whose note names the act that repealed the whole law and not the day that the reading gives
  broken(record)        the readings whose words do not stand in their clause, taken out of READ. record: the texts of an act (refs.act_record)
  to_read(rows, note)   the texts that published findings cite, with no act and no reading
"""
import collections
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ACTS = os.path.join(ROOT, "data", "region-repealing-acts.json")
READ = {}  # load(), set by region_findings.main
WHOLE = ("whole",)  # in the place of an article
_DAY = re.compile(r":(\d{4}-\d\d-\d\d);")
_REGIONAL = re.compile(r"[^:]*\.(?:regionale|provinciale|provincia)[.:]")


def load(path: str = ACTS) -> dict:
    with open(path, encoding="utf-8") as fh:
        return {(e["law"], a and tuple(a), c and tuple(c)): e for e in json.load(fh)["acts"]
                for a in [*e.get("articles", ()), *([WHOLE] if e.get("whole") else ())] or [None] for c in e.get("commi") or [None]}


def article_of(f: dict):
    """The article a finding cites, as the readings write it. Art. 58.12 is another article than art. 58."""
    d = f["d"]
    return d and tuple(d if any(d[2:]) else d[:2])


def date_of(act: str):
    """The date of an act, as its key writes it."""
    m = _DAY.search(act)
    return m and m[1]


def told(f: dict, note):
    article = article_of(f)
    comma = tuple(f["target_comma"][:2]) if f.get("target_comma") else None
    e = article and (READ.get((f["target"], article, comma)) or READ.get((f["target"], article, None)))
    if not e and f["result"] == "act-repealed":
        e = READ.get((f["target"], None, None)) or not article and READ.get((f["target"], WHOLE, None))
        e = e if e and f["detail"] == note(f["target"]) else None
    return (e["by"], e.get("from") or e["by"] and date_of(e["by"])) if e else None


def of_the_law(f: dict, act: str, day: str) -> str:
    """The day of the reading on the whole law, where the note on an article tells the same repeal in other words, and no day: "Legge abrogata dalla
    l.r. 28/2001, art. 115" (each article of l.r. Puglia 17/1977)."""
    e = READ.get((f["target"], None, None))
    return e["from"] if e and "from" in e and e["by"] == act and day == date_of(act) else day


def _in_order(pieces, text: str) -> bool:
    at = 0
    for piece in pieces:
        at = text.find(piece, at)
        if at < 0:
            return False
        at += len(piece)
    return True


def _stands(e: dict, record) -> bool:
    """Whether the words stand in the clause: in one row of it, where the source gives the same id to several."""
    if not e["by"] or not e["clause"]:
        return True
    texts = (record(e["by"]) or {"texts": ()})["texts"]
    return any([a, c] == e["clause"] and _in_order(e["words"].split(" ... "), re.sub(r"\s+", " ", t)) for a, c, t in texts)


def broken(record) -> list:
    out = {id(e): e for e in READ.values() if not _stands(e, record)}
    for key in [k for k, e in READ.items() if id(e) in out]:
        del READ[key]
    return list(out.values())


def to_read(rows, note) -> list:
    """[(law, article or None, its note, the number of findings)]"""
    out = collections.Counter()
    for f in rows:
        if f["tier"] == "fault" and f["result"].endswith("-repealed") and not f["repealer"] and _REGIONAL.match(f["target"]) and not told(f, note):
            out[f["target"], article_of(f), f["detail"]] += 1
    return [(*key, n) for key, n in sorted(out.items(), key=lambda x: (x[0][0], x[0][1] or ()))]
