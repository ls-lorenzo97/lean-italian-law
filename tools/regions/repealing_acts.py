"""The act that repealed a regional text, where the source's note does not tell it.

region_findings.repealer reads the act and the day of a repeal in the source's note. Some notes name no act ("Abrogato", or nothing at all), some name
several that repealed a law by parts ("dal combinato disposto dell'art. 62 della l.p. 28 marzo 2003, n. 4 e dell'art. 84 ..."), and some name one with
another day or number that no rule settles. For these the act was looked for in the texts of the Region's acts, and its clause was read
(data/region-repealing-acts.json). A reading goes before the note.

  law, articles, commi  the text: these articles of the law ([number, suffix rank]), or these commi of one article; without them the law, and those of
                        its articles that no reading and no note of their own speaks of
  by                    the act that repealed it; null where none was found, and why says what was looked at
  clause, words         the comma of that act that repeals it (article and comma eId) and its words, as they stand there, " ... " for what is left out;
                        clause is null where the text of the act is not held, and why says how the act is known
  from                  the day the repeal took effect, where it is not the day of the act

  load(path)            the readings: (law, article, comma) -> entry
  told(f, note)         (act, day) for the text of a finding f, or None. note: the note on the repeal of a whole law, by its key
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
_DAY = re.compile(r":(\d{4}-\d\d-\d\d);")
_REGIONAL = re.compile(r"[^:]*\.(?:regionale|provinciale|provincia)[.:]")


def load(path: str = ACTS) -> dict:
    with open(path, encoding="utf-8") as fh:
        return {(e["law"], a and tuple(a), c and tuple(c)): e for e in json.load(fh)["acts"] for a in e.get("articles") or [None] for c in e.get("commi") or [None]}


def told(f: dict, note):
    article = tuple(f["d"][:2]) if f["d"] else None
    comma = tuple(f["target_comma"][:2]) if f.get("target_comma") else None
    e = article and (READ.get((f["target"], article, comma)) or READ.get((f["target"], article, None)))
    if not e and f["result"] == "act-repealed" and (f["target"], None, None) in READ and f["detail"] == note(f["target"]):
        e = READ[f["target"], None, None]
    return (e["by"], e.get("from") or (_DAY.search(e["by"])[1] if e["by"] else None)) if e else None


def _stands(e: dict, record) -> bool:
    if not e["by"] or not e["clause"]:
        return True
    text = next((re.sub(r"\s+", " ", t) for a, c, t in (record(e["by"]) or {"texts": ()})["texts"] if [a, c] == e["clause"]), None)
    at = 0
    for piece in e["words"].split(" ... "):
        at = text.find(piece, at) if text is not None else -1
        if at < 0:
            return False
        at += len(piece)
    return True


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
            out[f["target"], tuple(f["d"][:2]) if f["d"] else None, f["detail"]] += 1
    return [(*key, n) for key, n in sorted(out.items(), key=lambda x: (x[0][0], x[0][1] or ()))]
