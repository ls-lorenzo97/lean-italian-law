"""Index every state act: its status and the designations of its articles and commi.

  python3 -I tools/state/index.py

Reads data/model/state/V/*.jsonl.gz (tools/state/parse.py) and, when present,
data/model/state/O3/*.jsonl.gz (original text of the acts repealed in full),
and writes data/model/state/index.pkl:

  acts[key] = Act(kind, date, number, title, status, note, parts)
    status  "live"; "repealed" (every article of the body is a repeal stub, or
            the act is known only from the export of acts repealed in full);
            "lapsed" (a decree-law that was not converted: "DECRETO DECADUTO",
            "DECRETO-LEGGE NON CONVERTITO"); or "repeal-listed" (Normattiva
            lists it as repealed in full but still serves a text in force: a
            deferred repeal or one with saved provisions)
    parts   [(name, {desig: (repealed, {comma desig: repealed}, stub note,
            {comma desig: stub note})}, n_articles, n_unreadable)]
            the body first (name ""), then each attachment with articles
  by_dn[(date, number)]           -> [key, ...]
  by_kyn[(kind, year, number)]    -> [key, ...]

A designation is a tuple (num, latin rank, dot, slash), as tools/desig.py
reads it; comma designations are (num, latin rank). Articles whose number
cannot be read are left out of the designation map but counted in order.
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
sys.path.insert(0, os.path.dirname(HERE))
from desig import LATIN, parse_desig  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
MODEL = os.path.join(ROOT, "data", "model", "state")
INDEX = os.path.join(MODEL, "index.pkl")

LAPSED = re.compile(r"DECRETO\s+DECADUTO|DECRETO-LEGGE\s+DECADUTO|NON\s+CONVERTITO|DECADUT[OA]\s+PER\s+MANCATA\s+CONVERSIONE", re.I)
_COMMA = re.compile(r"^\(*\s*(\d+)(?:[\s\-]*([a-z]+))?\s*\.", re.I)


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
    """(num, rank) of a comma from its printed number "2-bis." or its eId "...__para_2-bis"."""
    m = _COMMA.match(c.get("n") or "") or (None if c.get("n") else _COMMA.match(c.get("t") or ""))
    if not m:
        m2 = re.search(r"__para_(\d+)(?:-([a-z]+))?$", c.get("e") or "")
        if not m2:
            return None
        num, lat = m2.groups()
    else:
        num, lat = m.groups()
    rank = LATIN.get((lat or "").lower(), 1) if lat else 1
    if lat and (lat or "").lower() not in LATIN:
        return None
    return (int(num), rank)


def article_map(articles: list) -> dict:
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
                    cnotes[cd] = re.sub(r"\s+", " ", c.get("t") or "").strip(" ()")[:160]
        rep = bool(a.get("x"))
        note = (a.get("note") or "")[:160] if rep else ""
        if d in out:  # duplicate designation: live wins, commi merge
            prev_rep, prev_c, prev_note, prev_cn = out[d]
            for k, v in commi.items():
                prev_c[k] = prev_c.get(k, True) and v
            cn = {k: v for k, v in {**cnotes, **prev_cn}.items() if prev_c.get(k)}
            out[d] = (prev_rep and rep, prev_c, prev_note if prev_rep and rep else "", cn)
        else:
            out[d] = (rep, commi, note, cnotes)
    return out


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


def load() -> dict:
    """The index, with each act as an Act."""
    with open(INDEX, "rb") as f:
        ix = pickle.load(f)
    if any(len(a) != len(Act._fields) for a in ix["acts"].values()):
        raise SystemExit(f"{INDEX} was made by an earlier version of tools/state/index.py: run it again")
    ix["acts"] = {k: Act._make(a) for k, a in ix["acts"].items()}
    return ix


def main() -> None:
    o3 = {}
    for path in sorted(glob.glob(os.path.join(MODEL, "O3", "*.jsonl.gz"))):
        for line in gzip.open(path, "rt", encoding="utf-8"):
            a = json.loads(line)
            if a.get("key"):
                o3[a["key"]] = a
    acts, errors = {}, 0
    src = {}  # key -> the window it is read from: a yearly export first, a collection only for what it lacks
    o3_keys = set(o3)
    for path in sorted(glob.glob(os.path.join(MODEL, "V", "*.jsonl.gz"))):
        for line in gzip.open(path, "rt", encoding="utf-8"):
            a = json.loads(line)
            if not a.get("key"):
                errors += 1
                continue
            if a["key"] in src:
                continue
            src[a["key"]] = os.path.basename(path)[:-len(".jsonl.gz")]
            status, note = status_of(a, o3_keys)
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
    by_dn, by_kyn = defaultdict(list), defaultdict(list)
    for k, a in acts.items():
        by_dn[(a.date, a.number)].append(k)
        by_kyn[(a.kind, a.date[:4], a.number)].append(k)
    with open(INDEX + ".tmp", "wb") as f:
        pickle.dump({"acts": {k: tuple(a) for k, a in acts.items()}, "by_dn": dict(by_dn), "by_kyn": dict(by_kyn), "src": src,
                     "unreadable": errors},
                    f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(INDEX + ".tmp", INDEX)
    from collections import Counter
    print(len(acts), "acts", errors, "unreadable files", Counter(a.status for a in acts.values()))


if __name__ == "__main__":
    main()
