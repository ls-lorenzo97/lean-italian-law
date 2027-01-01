"""Index every state act: its status and the designations of its articles and commi.

  python3 -I tools/state/index.py

Reads data/model/state/V/*.jsonl.gz (tools/state/parse.py), data/model/cost.json (the Constitution,
which no collection of state acts holds: tools/akn.py) and, when present,
data/model/state/O3/*.jsonl.gz (original text of the acts repealed in full),
and writes data/model/state/index.pkl:

  acts[key] = Act(kind, date, number, title, status, note, parts)
    status  "live"; "repealed" (every article of the body is a repeal stub, or
            the act is known only from the export of acts repealed in full);
            "lapsed" (a decree-law that was not converted: "DECRETO DECADUTO",
            "DECRETO-LEGGE NON CONVERTITO"); or "repeal-listed" (Normattiva
            lists it as repealed in full but still serves a text in force: a
            deferred repeal or one with saved provisions; not an act someone
            read, see putoff.py)
    parts   [(name, {desig: (repealed, {comma desig: repealed}, stub note,
            {comma desig: stub note})}, n_articles, n_unreadable)]
            the body first (name ""), then each attachment with articles
  by_dn[(date, number)]           -> [key, ...]
  by_kyn[(kind, year, number)]    -> [key, ...]
  amended[key][(annex, desig)]    -> (first day, last day) of the acts that say they amend the article; the annex
                                     by its name in plain(), "" for the body

A designation is a tuple (num, latin rank, dot, slash), as tools/desig.py
reads it; comma designations are (num, latin rank), and comma 01 is (0, 1)
(desig.parse_comma). Articles whose number cannot be read are left out of the
designation map but counted in order.
"""
import glob
import gzip
import json
import os
import pickle
import re
import sys
from collections import defaultdict
from typing import NamedTuple

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from desig import COMMA_NUM, parse_comma, parse_desig  # noqa: E402
import putoff  # noqa: E402
from parse import STUB, _in_capitals  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
MODEL = os.path.join(ROOT, "data", "model", "state")
INDEX = os.path.join(MODEL, "index.pkl")
CONSTITUTION = os.path.join(ROOT, "data", "model", "cost.json")
COST = "costituzione:1947-12-27"  # its key: it has no number

LAPSED = re.compile(r"D+ECRE[TD]O\s+DECADUTO|DECRETO-LEGGE\s+DECADUTO|NON\s+CONVERTITO|DECADUT[OA]\s+PER\s+MANCATA\s+CONVERSIONE", re.I)
_COMMA = re.compile(rf"^\(*\s*({COMMA_NUM})(?:[\s\-]*([a-z]+))?\s*\.", re.I)
# the number of a comma as some Regions print it, without its point: "6", "2 ter", "(1)", "[4]"; not "1)", a point of a list
_BARE = re.compile(rf"(?P<open>[(\[])?\s*(?P<n>{COMMA_NUM})(?:[\s\-]*(?P<lat>[a-z]+))?\s*(?:\.|(?(open)[)\]]))", re.I)
_ROW = re.compile(r"^\W*(\d+(?:[ \-]*[a-z]+)?)(\.\d+)?\s*\.", re.I)  # the same before a line of a text, "13-ter.1." too

# "...;354#4 bis", "...;12#Ordinamento giudiziario-art. 46", "...;303#Codice penale militare di pace - art. 261 bis"
_AMENDED = re.compile(r"urn:nir:[^:]+:([^#]+)#(?:(.+?)\s*-\s*art\b\.?\s*)?(\d.*)$")


class Act(NamedTuple):
    kind: str
    date: str
    number: str
    title: str
    status: str
    note: str
    parts: list  # [(name, {desig: (repealed, {comma: repealed})}, n_articles, n_unreadable)]
    loose: frozenset = frozenset()  # designations seen in annexes we could not split into articles
    annexed: frozenset = frozenset()  # designations in the annexes of the original text, for an act repealed in full
    gone: tuple = ()  # (after, before, note) for the articles that a regional source leaves out, as they were repealed; before may be None


_LOOSE = re.compile(r"^[ \t(]*(?:ART(?:ICOLO)?|Art(?:icolo)?)\.?[ \t]*(\d+(?:[ \t\-]*[A-Za-z]+)?)\b", re.M)


def loose_designations(parts: list) -> frozenset:
    out = set()
    for p in parts:
        for a in p["articles"]:
            if not a.get("noart"):
                continue
            for c in a["c"]:
                for m in _LOOSE.finditer(c["t"]):
                    try:
                        out.add(tuple(parse_desig(m.group(1))))
                    except ValueError:
                        pass
    return frozenset(out)


def comma_desig(c: dict):
    """(num, rank) of a comma from its printed number "2-bis." or its eId "...__para_2-bis", None for one the
    pair cannot hold (desig.parse_comma)."""
    m = _COMMA.match(c.get("n") or "") or (None if c.get("n") else _COMMA.match(c.get("t") or ""))
    if not m:
        bare = _BARE.fullmatch((c.get("n") or "").strip())
        if bare:
            return parse_comma(bare["n"], bare["lat"])
        m2 = re.search(r"__para_(\d+)(?:-([a-z]+))?$", c.get("e") or "")
        if not m2:
            return None
        m = m2
    return parse_comma(*m.groups())


# how much of a note of the regional sources is kept: "Articolo abrogato a decorrere dalla data del 1 ottobre 2002 per il personale regionale in
# servizio presso la Giunta regionale e dalla data del 15 marzo 2003 ..., ai sensi dell'articolo 43, comma 1 della legge regionale 18 febbraio 2002,
# n.6" (l.r. Lazio 11/1997, art. 12) names its act after 270 characters
KEPT = 500


def _cut(note: str) -> str:
    """The note the index keeps: a repeal line of the source whole, for its last words may say that the act named only
    confirmed the repeal; of another note (the regional sources' own) the beginning."""
    m = STUB.match(note)
    return note if m and _in_capitals(m.group()) else note[:KEPT]


_MONTHS = {m: i + 1 for i, m in enumerate("GENNAIO FEBBRAIO MARZO APRILE MAGGIO GIUGNO LUGLIO AGOSTO SETTEMBRE OTTOBRE NOVEMBRE DICEMBRE".split())}
_DAY = re.compile(r"\b(\d{1,2})[°º]?\s+(%s),?\s+(\d{4})\b" % "|".join(_MONTHS), re.I)


# a comma's own repeal, by an act it names: "Comma abrogato con l.r. 16 gennaio 1995, n. 5", "Il secondo comma dell'articolo 9
# è stato abrogato ..."; not "Comma modificato dalla ..." or "Abrogato."
_OWN_REPEAL = re.compile(r"^\W*(?:(?:il|questo)\s+(?:\w+\s+)?)?comma\b.{0,200}?\babrogat.*?\d", re.I | re.S)
_CONFIRMS = re.compile(r"\bHA\s+(?:NUOVAMENTE\s+)?(?:RI)?CO[NM]FER[NM]ATO\b", re.I)


def _repeals(words: str) -> bool:
    """Whether a line, or the note of a regional source, starts with the words of a repeal. In the notes "Comma sostituito
    dall'art. 7 ..." gives a comma its new text; the state source writes SOSTITUITO, in capitals, of one that is gone."""
    m = STUB.match(words)
    return bool(m) and (_in_capitals(m.group()) or bool(re.search(r"abrogat|soppress", m.group(), re.I)))


def _repealed_on(line: str) -> tuple:
    """The date of the act a repeal line names (the first one: a law of conversion comes after the decree-law)."""
    m = _DAY.search(line)
    return (int(m.group(3)), _MONTHS[m.group(2).upper()], int(m.group(1))) if m else (0, 0, 0)


def repeal_lines(a: dict) -> list:
    """The repeal lines of a repealed article, [(comma or None, line)]: the comma by its number, or by its place in the one
    text of an article that numbers none. A line may be broken in the middle: a new one starts where the words of repeal do."""
    law = [c for c in a.get("c", []) if not c.get("note")]
    out = []
    for c in law:
        first = len(out)
        for row in (c.get("t") or "").split("\n"):
            m = _ROW.match(row)  # "13-quinquies.COMMA ABROGATO ...", in the text of comma 13-quater
            words = row[m.end():] if m else row
            if _repeals(words):
                out.append([comma_desig({"n": m.group(1) + "."}) if m and not m.group(2) else None if m else comma_desig(c), words])
            elif len(out) > first:
                out[-1][1] += " " + row
    if len(law) == 1 and not law[0].get("n"):
        out = [[(i + 1, 1) if len(out) > 1 else None, words] for i, (_, words) in enumerate(out)]
    return [(d, re.sub(r"\s+", " ", words.replace("((", " ").replace("))", " ")).strip(" ().")) for d, words in out]


def article_map(articles: list, said=lambda c: c.get("t") or "") -> dict:
    """The articles of a part by designation: (repealed, commi, note, notes of its commi). said gives the words on the repeal of
    a repealed comma: here they stand in the place of its text."""
    out = {}
    for a in articles:
        d = a.get("d")
        if d is None and re.search(r"\bunic[oa]\b", a.get("n") or "", re.I):
            d = (1, 0, 0, 0)  # "Articolo unico" is cited as "articolo 1"
        if d is None:
            continue
        d = tuple(d)
        commi = {}
        cnotes = {}
        live_seen = set()
        for c in a.get("c", []):
            if c.get("note"):
                continue
            cd = comma_desig(c)
            if cd is not None:
                if not c.get("x"):
                    if cd in live_seen:
                        # two live commi with one number ("2.", "2-bis." ... "2."): the source's
                        # numbering is garbled, so no comma of this article is judged missing
                        commi[(0, 0)] = False
                    live_seen.add(cd)
                commi[cd] = commi.get(cd, True) and bool(c.get("x"))  # a live duplicate wins
                if c.get("x"):
                    cnotes[cd] = _cut(re.sub(r"\s+", " ", said(c)).strip(" ()"))
        rep, note = bool(a.get("x")), ""
        if rep:
            note, lines = _cut(a.get("note") or ""), repeal_lines(a)
            for cd, line in lines:
                if cd is not None and not _OWN_REPEAL.match(cnotes.get(cd, "")):
                    cnotes[cd] = line
            if len({_repealed_on(line) for _, line in lines}) > 1:
                # repealed in more than one step: the last one ended it (of two lines of one day, the order, not the confirmation)
                note = _cut(max((line for _, line in lines), key=lambda x: (_repealed_on(x), not _CONFIRMS.search(x))))
        if d in out:  # duplicate designation: live wins, commi merge
            prev_rep, prev_c, prev_note, prev_cn = out[d]
            for k, v in commi.items():
                prev_c[k] = prev_c.get(k, True) and v
            cn = {k: v for k, v in {**cnotes, **prev_cn}.items() if prev_c.get(k)}
            out[d] = (prev_rep and rep, prev_c, prev_note if prev_rep and rep else "", cn)
        else:
            out[d] = (rep, commi, note, cnotes)
    # of the commi of a repealed article, the lines that name an act ("Comma abrogato." does not, and the article's note may)
    return {d: (rep, commi, note, {cd: n for cd, n in cnotes.items() if _OWN_REPEAL.match(n) or _repeals(n) and re.search(r"\d", n)}
                if rep else cnotes) for d, (rep, commi, note, cnotes) in out.items()}


def parts_of(act: dict) -> list:
    """The parts of a parsed act as the index keeps them: (name, article table, articles, unread articles).
    Every part is kept, an annex without articles too (a table, a picture), so that positions here are
    positions in the parsed act (refs.py reads parts by index)."""
    parts = []
    for p in act["parts"]:
        arts = [x for x in p["articles"] if not x.get("noart")]
        bad = sum(1 for x in arts if x.get("d") is None and not re.search(r"\bunic[oa]\b", x.get("n") or "", re.I))
        parts.append((p["name"], article_map(arts), len(arts), bad))
    return parts


def annexed_designations(original: dict) -> frozenset:
    """The articles of the texts annexed to an act in its original text (O3). The stub Normattiva serves of a repealed
    act often lacks them, and the index does not keep them as a part: which text of the stub each is, is not known.
    refs.py must not take such an article for one no text of the act has (#30)."""
    return frozenset(d for p in original["parts"][1:]
                     for d in article_map([x for x in p["articles"] if not x.get("noart")]))


def status_of(act: dict, repealed_in_full: set) -> tuple:
    body = act["parts"][0]["articles"] if act["parts"] else []
    notes = [a.get("note") or "" for a in body if a.get("x")]
    if body and all(a.get("x") for a in body):
        note = notes[0] if notes else ""
        if (act.get("kind") or "").startswith("decreto.legge") and LAPSED.search(note):
            return "lapsed", note
        return "repealed", note
    if act["key"] in repealed_in_full:
        # Normattiva lists it as repealed in full, yet still serves a text in force: a repeal with a
        # deferred start (the 2024-2025 testi unici) or with saved provisions. Checked, but its
        # references are only "probable" faults.
        return "repeal-listed", "classe 3"
    return "live", ""


def plain(name: str) -> str:
    """The name of an annex without the signs and capitals that its writers use as they like."""
    return re.sub(r"\W+", " ", name).strip().lower()


def amendments(act: dict):
    """The articles an act says it amends, each as (key of the amended act, name of the annex, designation)."""
    for _, there in act.get("mods") or []:
        m = _AMENDED.match(there)
        try:
            if m:
                yield m[1], plain(m[2] or ""), parse_desig(m[3])
        except ValueError:
            pass  # an article whose number cannot be read


def constitution() -> Act:
    """The Constitution as a cited act: the articles 1-139. Its commi are not numbered in the source, so none is judged; the
    transitional provisions, whose numbers start again, are left out: a reference calls them by that name."""
    if not os.path.exists(CONSTITUTION):
        sys.exit(f"{CONSTITUTION} is missing: tools/fetch.py downloads the Constitution and tools/akn.py reads it")
    with open(CONSTITUTION, encoding="utf-8") as f:
        c = json.load(f)
    arts = article_map([{"n": a["label"], "d": a["desig"], "x": a["repealed"], "note": a["text"] if a["repealed"] else "", "c": []}
                        for a in c["articles"] if a["context"] == "cost"])
    return Act("costituzione", c["date"], "", c["title"], "live", "", [("", arts, len(arts), 0)])


def load() -> dict:
    """The index, with each act as an Act."""
    with open(INDEX, "rb") as f:
        ix = pickle.load(f)
    if any(len(a) != len(Act._fields) for a in ix["acts"].values()):
        raise SystemExit(f"{INDEX} was made by an earlier version of tools/state/index.py: run it again")
    ix["acts"] = {k: Act._make(a) for k, a in ix["acts"].items()}
    return ix


def main() -> None:
    cost = constitution()
    o3 = {}
    for path in sorted(glob.glob(os.path.join(MODEL, "O3", "*.jsonl.gz"))):
        for line in gzip.open(path, "rt", encoding="utf-8"):
            a = json.loads(line)
            if a.get("key"):
                o3[a["key"]] = a
    acts, errors = {}, 0
    amended = {}
    src = {}  # key -> the window it is read from: a yearly export first, a collection only for what it lacks
    o3_keys = set(o3)
    listed = o3_keys - putoff.settled()
    for path in sorted(glob.glob(os.path.join(MODEL, "V", "*.jsonl.gz"))):
        for line in gzip.open(path, "rt", encoding="utf-8"):
            a = putoff.marked(json.loads(line))
            if not a.get("key"):
                errors += 1
                continue
            if a["key"] in src:
                continue
            src[a["key"]] = os.path.basename(path)[:-len(".jsonl.gz")]
            for k, *place in amendments(a):
                first, last = amended.setdefault(k, {}).get(tuple(place), (a["date"], a["date"]))
                amended[k][tuple(place)] = min(first, a["date"]), max(last, a["date"])
            status, note = status_of(a, listed)
            parts = parts_of(a)
            if status in ("repealed", "lapsed") and a["key"] in o3:
                # the original text knows every article, also those the stub list lacks
                orig = article_map(o3[a["key"]]["parts"][0]["articles"])
                body = parts[0][1] if parts else {}
                for d, v in orig.items():
                    if d not in body:
                        body[d] = (True, {k: True for k in v[1]}, note, {})
            acts[a["key"]] = Act(a["kind"], a["date"], a["number"], a.get("title", ""), status, note, parts,
                                 loose_designations(a["parts"]),
                                 annexed_designations(o3[a["key"]]) if a["key"] in o3 else frozenset())
    # acts known only from the repealed-in-full export
    for k, a in o3.items():
        if k not in acts:
            m = article_map(a["parts"][0]["articles"]) if a["parts"] else {}
            acts[k] = Act(a["kind"], a["date"], a["number"], a.get("title", ""), "repealed", "classe 3",
                          [("", {d: (True, {c: True for c in v[1]}, "", {}) for d, v in m.items()}, len(m), 0)],
                          annexed=annexed_designations(a))
    acts[COST] = cost
    by_dn, by_kyn = defaultdict(list), defaultdict(list)
    for k, a in acts.items():
        by_dn[(a.date, a.number)].append(k)
        by_kyn[(a.kind, a.date[:4], a.number)].append(k)
    with open(INDEX + ".tmp", "wb") as f:
        pickle.dump({"acts": {k: tuple(a) for k, a in acts.items()}, "by_dn": dict(by_dn), "by_kyn": dict(by_kyn), "src": src,
                     "amended": amended, "unreadable": errors},
                    f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(INDEX + ".tmp", INDEX)
    from collections import Counter
    print(len(acts), "acts", errors, "unreadable files", Counter(a.status for a in acts.values()))


if __name__ == "__main__":
    main()
