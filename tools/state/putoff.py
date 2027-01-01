"""The repeals put off to a later day, once that day has come.

  python3 -I tools/state/putoff.py       list the clauses nobody has read yet

"Dalla data di entrata in vigore del regolamento ... e' abrogata la legge ...": the act that orders such a repeal
does not say the day, and Normattiva, which writes the clause in a note under the text, goes on serving the text as
in force after the regolamento is made. A reference to it would count as sound. data/state-put-off-repeals.json keeps
each clause read, with the day it took effect and the page that gives it; marked() puts into the parsed act the line
the source writes for a repeal, with that day, and so the index, the references and the reports treat the act as they
treat any repealed one. The clauses read and left alone (the day has not come, or the clause was itself repealed
before it) are in the same file, with the reason.

The file:
  repeals   act, by (the act that orders the repeal), clause (where), words (its own), from (the first day the text was
            no longer in force), why and source (what gives that day). The whole act is repealed, unless
              except    the articles it keeps, by their number ("8", "13-bis"), or
              articles  the only ones it ends; {"article": "13", "commi": ["1", "2"]} for some commi of one; with
              annex     the number of the annex they belong to, for a code annexed to the act that approves it
  listed    the same, for an act that Normattiva puts among the repealed ones while it also serves it among the acts in
            force: the clause is plain, and the day is that of the act that orders the repeal. An act with no from was
            read too, and is in force: the repeal has not come, or nothing orders it
  left      act, by, words, why
"""
import functools
import glob
import gzip
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from desig import parse_comma, parse_desig  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
NAME = "data/state-put-off-repeals.json"
MODEL = os.path.join(ROOT, "data", "model", "state")

MONTHS = "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split()
_KINDS = {"legge": "DALLA L.", "decreto.legge": "DAL D.L.", "decreto.legislativo": "DAL D.LGS.", "decreto": "DAL DECRETO",
          "regio.decreto": "DAL REGIO DECRETO", "decreto.del.presidente.della.repubblica": "DAL D.P.R.",
          "decreto.del.presidente.del.consiglio.dei.ministri": "DAL D.P.C.M."}
_LINE = re.compile(r", DAL (\d{1,2}) (%s) (\d{4}) \[%s\]$" % ("|".join(MONTHS).upper(), re.escape(NAME)))


def read(path: str = os.path.join(ROOT, *NAME.split("/"))) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@functools.lru_cache(maxsize=None)
def repeals() -> dict:
    """The clauses that took effect, by the act they end."""
    out, data = {}, read()
    for e in data["repeals"] + [e for e in data.get("listed", ()) if "from" in e]:
        out.setdefault(e["act"], []).append(e)
    return out


def settled(data: dict = None) -> set:
    """The acts Normattiva may list as repealed that were read: what no clause has ended is in force."""
    data = read() if data is None else data
    return {e["act"] for e in [*data.get("listed", ()), *data.get("left", ())]}


def _written(day: str) -> str:
    year, month, d = day.split("-")
    return f"{int(d)} {MONTHS[int(month) - 1].upper()} {year}"


def line(clause: dict, what: str) -> str:
    """The line the source would write in the place of the text, with the day: what is PROVVEDIMENTO, ARTICOLO or COMMA."""
    kind, _, rest = clause["by"].partition(":")
    date, _, number = rest.partition(";")
    return f"{what} ABROGATO {_KINDS[kind]} {_written(date)}, N. {number}, DAL {_written(clause['from'])} [{NAME}]"


def day_of(note):
    """The first day the text was no longer in force, from a line of ours; None for any other."""
    m = _LINE.search(note or "")
    return "%s-%02d-%02d" % (m[3], MONTHS.index(m[2].lower()) + 1, int(m[1])) if m else None


def _end(article: dict, note: str) -> None:
    if not article.get("x"):  # what the source calls repealed keeps its own line
        article.update(x=True, note=note, c=[{"n": "", "e": "", "t": note}])


def _end_commi(article: dict, commi: list, note: str) -> None:
    wanted = {parse_comma(*re.fullmatch(r"(\d+)(?:-([a-z]+))?", c).groups()) for c in commi}
    import index  # it reads this module
    for c in article["c"]:
        if not c.get("note") and index.comma_desig(c) in wanted:
            wanted.discard(index.comma_desig(c))
            if not c.get("x"):
                c.update(x=True, t=note)
    if wanted:
        raise ValueError(f"{article.get('n')}: no comma {sorted(wanted)}")


def marked(act: dict, clauses: dict = None) -> dict:
    """The parsed act, with what a clause read has ended marked as the source marks a repeal."""
    for clause in (repeals() if clauses is None else clauses).get(act.get("key"), ()):
        if "articles" not in clause:
            kept = {parse_desig(a) for a in clause.get("except", ())}
            for i, part in enumerate(act["parts"]):
                for a in part["articles"]:
                    if i or a.get("d") is None or tuple(a["d"]) not in kept:
                        _end(a, line(clause, "ARTICOLO" if kept else "PROVVEDIMENTO"))
            continue
        part = clause.get("annex", 0)
        if part >= len(act["parts"]):
            raise ValueError(f"{act['key']}: {NAME} names annex {part}, which the act does not have")
        body = {tuple(a["d"]): a for a in act["parts"][part]["articles"] if a.get("d")}
        for named in clause["articles"]:
            number = named if isinstance(named, str) else named["article"]
            if parse_desig(number) not in body:
                raise ValueError(f"{act['key']}: {NAME} names article {number}, which the act does not have")
            if isinstance(named, str):
                _end(body[parse_desig(number)], line(clause, "ARTICOLO"))
            else:
                _end_commi(body[parse_desig(number)], named["commi"], line(clause, "COMMA"))
    return act


def idle(act: dict, clauses: dict = None) -> list:
    """The clauses read that change nothing in the parsed act: the source marks those repeals itself."""
    key, text = act.get("key"), json.dumps(act)
    return [e for e in (repeals() if clauses is None else clauses).get(key, ())
            if marked(json.loads(text), {key: [e]}) == json.loads(text)]


# "Il D.Lgs. 7 dicembre 2017, n. 203 ha disposto (con l'art. 13, comma 1, lettera b)) che "A decorrere dalla data di ..."
_NOTE = re.compile(r"(?:^|(?<=\s))(?=(?:Il|La|L'|Lo)\s[^\"]{0,250}?\bha\s+disposto\b)")
_LATER = re.compile(r"\b(?:dalla|alla|dalle)\s+(?:stessa\s+|medesima\s+)?(?:data|scadenza)\b|\bdal\s+(?:primo|\w+esimo)\s+giorno\b|\bcon\s+pari\s+decorrenza\b|"
                    r"\ba\s+far\s+data\b|\bin\s+vigore\s+de[il]\w*\s+(?:regolament|decret|provvediment)", re.I)

_HERE = re.compile(r"\bpresent[ei]\s+(?:articol|comm|legg|decret|provvediment|regolament|allegat|capo|titolo|testo)|\bpresent[ei]\s+\w+\s+decreto\b", re.I)
_AN_ACT = re.compile(r"\b\d{4},?\s+n\.\s*\d")
# what an act says of all that it repeals ("Le norme abrogate o modificate dal presente decreto continuano ad applicarsi ...") puts nothing off
_ALL_OF_THEM = re.compile(r"\b(?:norme|disposizioni)\s+abrogate\s+o\s+(?:modificat|sostituit)e\b", re.I)


def to_read(act: dict, seen: dict) -> list:
    """The notes of a parsed act, (key of the act that speaks, words), that put its own repeal, or that of a part of
    it, off to a day they do not give, and that seen (the clauses read, by act) does not have."""
    import refs
    year, number = act["date"][:4], re.escape(act["number"])
    own = re.compile(rf"\b{year},?\s+n\.\s*{number}\b|\bn\.\s*{number}\s*(?:/|del\s+){year}\b", re.I)
    out = []
    for part in act["parts"]:
        for article in part["articles"]:
            if article.get("x"):
                continue
            for c in article["c"]:
                for note in _NOTE.split(re.sub(r"\s+", " ", c.get("t") or "")) if c.get("note") else ():
                    who, _, words = note.partition(" ha disposto ")
                    words = _ALL_OF_THEM.sub("", words)
                    if not (re.search(r"\babrogat", words) and _LATER.search(words)):
                        continue
                    if _AN_ACT.search(words) and not own.search(words) and not _HERE.search(words):
                        continue  # of another act
                    by = refs._act_at(who, 0)[0] or who[:60]
                    if (by, note) not in out and by not in [e["by"] for e in seen.get(act["key"], ())]:
                        out.append((by, note))
    return out


def main() -> None:
    import index
    import refs
    refs.IX = index.load()
    data = read()
    seen = {}
    for e in data["repeals"] + data["left"]:
        seen.setdefault(e["act"], []).append(e)
    n = 0
    for path in sorted(glob.glob(os.path.join(MODEL, "V", "*.jsonl.gz"))):
        for row in gzip.open(path, "rt", encoding="utf-8"):
            act = json.loads(row) if "abrogat" in row or "ABROGAT" in row else {}
            for e in idle(act):
                print(act["key"], "|", e["by"], e["clause"], "| the source marks this repeal itself")
            if "ha disposto" in row and "abrogat" in row:
                if act.get("key") and refs.IX["acts"][act["key"]].status == "live":
                    for by, note in to_read(act, seen):
                        n += 1
                        print(act["key"], "|", note[:400])
    print(n, "clauses not read")


if __name__ == "__main__":
    main()
