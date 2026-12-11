"""Amendments printed in the current text before they take effect.

  python3 -I tools/deferred.py      lists, per act, the articles whose printed text
                                    is not yet all in force

Normattiva prints an amendment as soon as it is published, between "((" and "))",
followed by a note mark "((N))". The update note "AGGIORNAMENTO (N)" after the
article quotes the act that set its start ("hanno effetto ... a decorrere dal
1° gennaio 2027"). When that start is after the day the text was downloaded,
the article as printed is not yet in force: a reference to it may work only
later, and one it makes may not work yet. The further checks read the printed
text, so tests/test_checks_verdicts.py requires that no published comma fault
sits in such an article, and that the verdict on a repeated word or a date there
says whether the passage is in force ("in_force").

A start is a date after "a decorrere dal", "decorre dal", "a partire dal",
"entra in vigore il", "ha effetto dal", "si applica dal", "aventi inizio il". A
date after "fino al" ends a rule and is not a start.
"""
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import akn  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(ROOT, "data", "model")
AKN = akn.AKN

_MONTHS = ("gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre "
           "novembre dicembre").split()
_DATE = re.compile(r"\b(\d{1,2})\s*(?:°|º|o)?\s+(" + "|".join(_MONTHS) + r")\s+(\d{4})\b", re.I)
_START = re.compile(r"(?:decorr\w*|partire|effetto|applica\w*|vigore|inizio)\s+"
                    r"(?:il\s+|dal\s+|dall['’]\s*|dalla\s+data\s+del\s+)$", re.I)
_NOTE = re.compile(r"AGGIORNAMENTO\s*\((\d+[a-z]?)\)")
_MARK = re.compile(r"\(\((\d+[a-z]?)\)\)")


def note_starts(note: str) -> list:
    """(year, month, day) of each date the note gives as a start."""
    out = []
    for m in _DATE.finditer(note):
        if _START.search(note[max(0, m.start() - 40):m.start()]):
            out.append((int(m.group(3)), _MONTHS.index(m.group(2).lower()) + 1, int(m.group(1))))
    return out


def split_notes(text: str):
    """(body, {note number: note text}) of an article's text with its update notes."""
    first = _NOTE.search(text)
    if not first:
        return text, {}
    body, notes = text[:first.start()], {}
    found = list(_NOTE.finditer(text))
    for m, nxt in zip(found, found[1:] + [None]):
        end = nxt.start() if nxt else len(text)
        notes[m.group(1)] = text[m.end():end].strip(" -\n")
    return body, notes


def deferred_marks(text: str, as_of: str) -> dict:
    """{note number: start date} for the amendments marked in the article's body
    whose note starts them after as_of (ISO dates)."""
    body, notes = split_notes(text)
    out = {}
    for num in sorted(set(_MARK.findall(body)) & set(notes)):
        starts = note_starts(notes[num])
        if starts:
            start = "%04d-%02d-%02d" % max(starts)
            if start > as_of:
                out[num] = start
    return out


def _text(el) -> str:
    return " ".join(" ".join(el.itertext()).split())


def raw_units(xml: bytes) -> dict:
    """{id: text with notes} of every article in an AKN file: a <doc>'s FRBRthis in
    the one-document-per-article layout, an <article>'s eId in the body layout."""
    root = ET.fromstring(xml)
    out = {}
    for doc in root.iter(AKN + "doc"):
        this = doc.find(f"{AKN}meta/{AKN}identification/{AKN}FRBRWork/{AKN}FRBRthis")
        body = doc.find(AKN + "mainBody")
        if this is not None and body is not None:
            out[this.get("value")] = _text(body)
    for art in root.iter(AKN + "article"):
        if art.get("eId"):
            out.setdefault(art.get("eId"), _text(art))
    return out


def act_deferred(articles: list, xml: bytes, as_of: str) -> dict:
    """{article label: {note: start}} for the model's articles (matched by their
    AKN id) whose printed text is not yet all in force."""
    units = raw_units(xml)
    out = {}
    for a in articles:
        uid = a.get("akn") or a.get("eId")
        if uid in units:
            marks = deferred_marks(units[uid], as_of)
            if marks:
                out[a["label"]] = marks
    return out


def corpus() -> dict:
    """{act: {article label: {note: start}}} for the corpus and the cited acts, as of
    the day each was downloaded, keyed like the further checks' results (the model
    key; the short name for a cited act)."""
    out = {}
    sources = json.load(open(os.path.join(ROOT, "data", "sources.json")))["sources"]
    as_of = next(s["retrieved"][:10] for s in sources if s["id"] == "codici")
    for key, info in akn.ACTS.items():
        path = os.path.join(MODEL, key + ".json")
        if not info.get("folder") or not os.path.exists(path):
            continue
        model = json.load(open(path))
        f = akn.source_file(os.path.join(akn.RAW, "codici", info["folder"]))
        out[key] = act_deferred(model["articles"], akn.load_xml(f), as_of)
    try:
        import generate_cited as GC
        cacts, _, _ = GC.load()
    except FileNotFoundError:
        cacts = []
    for a in cacts:
        f = os.path.join(ROOT, a["source"]["file"])
        out[a["short"]] = act_deferred(a["articles"], akn.load_xml(f), a["source"]["retrieved"][:10])
    return {k: v for k, v in out.items() if v}


def main() -> None:
    found = corpus()
    total = 0
    for act, arts in sorted(found.items()):
        starts = sorted({d for marks in arts.values() for d in marks.values()})
        total += len(arts)
        print(f"{act}: {len(arts)} articles, starting {', '.join(starts)}: {', '.join(arts)}")
    print(f"{total} articles in {len(found)} acts")


if __name__ == "__main__":
    main()
