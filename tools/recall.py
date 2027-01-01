"""How many citations the tables of who cites whom miss: a reader's list of what random pieces of the texts cite, compared
with results/citations/.

  python3 -I tools/recall.py --draw 270  print the pieces of each corpus to read, one JSON line each (needs data/model/)

A sample of rows says how many rows are right, not what is missing from them. So pieces of the commi that the tools read are
drawn at random, whatever the tools found there, and a reader writes down every article and every whole act that the words name
by its number. data/citations-recall.json has the readings: corpus, citing, article, comma (as in the tables), from (where the
piece starts in the text of the comma), cites (act, article: empty for the whole act; why: why the tables did not have it on
the day of the reading), and taught, if the tools were changed to read what the piece showed that they did not. tools/citations.py looks for each in the tables, and writes the outcome in docs/citations.md and in
results/citations/counts.json: a citation is found when its comma has a row with that act and that article.

Not written down: a comma named without its article, the act's own title and headings, acts of the European Union and treaties
(but for the articles a treaty cites of itself), ordinances, decrees without a number, and an article whose act the text does
not let the reader tell.
"""
import argparse
import glob
import gzip
import hashlib
import json
import multiprocessing as mp
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
READINGS = os.path.join(ROOT, "data", "citations-recall.json")
CORPORA = {"state": "state law", "regions": "regional law"}
SIZE = 400
SEED = 20261231
KINDS = {"article": "an article", "act": "a whole act"}
WHY = {
    "conversion": "The law that converted a decree-law, named after the decree (\"decreto-legge ..., convertito dalla legge ...\"). "
                  "The tools leave it out on purpose: the decree is what is cited",
    "form": "A whole act named in words only, in a form the tools do not read (\"legge statale sulle aree protette 6 dicembre 1991, "
            "n. 394\") or that is not in their copy (most decrees of ministers)",
    "quoted": "An article named in the words that the comma writes into another act, or in a list of amendments to it. The "
              "number is of that act, and the tools do not say which it is",
    "set aside": "A reference the tools read and set aside: the words around it did not tell them its act (\"l'articolo 2 della "
                 "legge\"), or what its link or its number names is not in their copy",
    "own": "An article of another act taken for one of the citing act",
    "left out": "An article of the citing act left out of the tables, because the comma amends another act, or is taken to",
    "repealed": "Cited by a comma that a later law of the Region repealed, as tools/regions/own_repeals.py found after the piece was "
                "read: the tables have the references of the law in force, and these do not count as missed",
}
_NAMES = re.compile(r"\b(?:art|artt|articol[oi]|legg[ei]|decret[oi]|codice|testo\s+unico|regolament[oi]|costituzione|statuto|"
                    r"ordinanza)\b|\b[ld]\.\s*(?:[a-z]{1,4}\.)?|\bT\.\s?U\.", re.I)


def pieces(text: str) -> list:
    """The pieces of SIZE characters of a comma that can hold a citation: (where it starts, the words). A citation needs a
    number and a word for an article or an act."""
    cut = ((k, text[k:k + SIZE]) for k in range(0, len(text), SIZE))
    return [(k, s) for k, s in cut if re.search(r"\d", s) and _NAMES.search(s)]


def first(pool, n: int, seed: int = SEED) -> list:
    """n pieces at random: (act, place, start, ...). The order is by the hash of the place, as in tools/citations.py."""
    return sorted(pool, key=lambda p: hashlib.sha256(f"{seed} {p[0]} {p[1]} {p[2]}".encode()).hexdigest())[:n]


def interval(counts: list) -> tuple:
    """95% interval of the share found. counts: (found, named) of each piece. The citations of one piece are found or missed
    together more often than those of two, so the pieces are the units: the share is a ratio of two sums over them."""
    n, named = len(counts), sum(c[1] for c in counts)
    share = sum(c[0] for c in counts) / named
    error = (n / (n - 1) * sum((f - share * m) ** 2 for f, m in counts)) ** 0.5 / named if n > 1 else 1
    return max(0.0, share - 1.96 * error), min(1.0, share + 1.96 * error)


def measured(read: list) -> list:
    """The pieces that say how many citations are missed: not those that showed what the tools did not read, and changed them."""
    return [p for p in read if not p.get("taught")]


def _rows(made: dict) -> set:
    return {(*r[:3], r[3].split("~")[0], r[4]) for others, own, _ in made.values() for r in others + own}


def _in(rows: set, piece: dict, cite: dict) -> bool:
    return (piece["citing"], piece["article"], piece["comma"], cite["act"], cite["article"]) in rows


def found(read: list, made: dict) -> dict:
    """For each corpus and kind of citation: found, named, and the interval of the share. made: the tables of each corpus."""
    rows, out = _rows(made), {}
    for corpus in CORPORA:
        out[corpus] = {}
        for kind in KINDS:
            counts = []
            for p in read:
                if p["corpus"] == corpus:
                    cites = [c for c in p["cites"] if bool(c["article"]) == (kind == "article") and c.get("why") != "repealed"]
                    counts.append((sum(_in(rows, p, c) for c in cites), len(cites)))
            hit, named = (sum(c[i] for c in counts) for i in (0, 1))
            out[corpus][kind] = (hit, named, *(interval(counts) if named else (0.0, 1.0)))
    return out


def reasons(read: list, made: dict) -> dict:
    """Why the citations that are not in the tables are not: {why: {corpus: how many}}."""
    rows, out = _rows(made), {}
    for p in read:
        for c in p["cites"]:
            if not _in(rows, p, c):
                if c.get("why") not in WHY:
                    raise SystemExit(f"data/citations-recall.json: {p['citing']} {p['article']} {p['comma']} -> {c['act']} "
                                     f"{c['article']} is not in the tables: read it and say why")
                n = out.setdefault(c["why"], dict.fromkeys(CORPORA, 0))
                n[p["corpus"]] += 1
    return out


def lines(readings: dict, made: dict) -> list:
    """The section of docs/citations.md."""
    read, taught = measured(readings["pieces"]), [p for p in readings["pieces"] if p.get("taught")]
    n = {c: sum(p["corpus"] == c for p in read) for c in CORPORA}
    out = ["## How many citations the tables miss", "",
           f"{n['state']} pieces of state law and {n['regions']} of regional law, of {SIZE} characters each, were drawn at random "
           f"(seed {readings['seed']}) among those that have a number and a word such as \"articolo\" or \"legge\", whatever the "
           f"tools had found there. Claude (an AI) read them on {readings['read']} and wrote down every article and every whole "
           "act that the words name by its number; then each was looked for in the tables. It is found when its comma has a row "
           "with that act and that article. The pieces where the two differed were read again in the whole article, and "
           f"{readings.get('corrected', 0)} readings were corrected. No lawyer has read them.", "",
           "| | named | in the tables | share (95% interval) |", "|---|---|---|---|"]
    for corpus, kinds in found(read, made).items():
        for kind, (hit, named, low, high) in kinds.items():
            share = f"{hit / named:.0%} ({low:.0%} to {high:.0%})" if named else ""
            out.append(f"| {CORPORA[corpus]}, {KINDS[kind]} | {named} | {hit} | {share} |")
    since = sum(bool(c.get("taught")) for p in read for c in p["cites"])
    if since:
        out += ["", f"{since} of the citations found {'were' if since > 1 else 'was'} missed when the pieces were read: a rule written "
                    f"since, for the form they showed, reads {'them' if since > 1 else 'it'}."]
    for corpus, kinds in found(taught, made).items():
        k = sum(p["corpus"] == corpus for p in taught)
        if k:
            (articles, of_articles, *_), (acts, of_acts, *_) = kinds["article"], kinds["act"]
            out += ["", f"{k} other piece{'s' * (k > 1)} of {CORPORA[corpus]}, drawn in the same way, had been read before. They showed "
                    "what the tools did not read, and the tools were changed to read it: so they are not in the measure. In them the "
                    f"tables now have {articles} of the {of_articles} articles and {acts} of the {of_acts} whole acts."]
    out += ["", f"Why the others are not in the tables{', in all the pieces' if taught else ''}:", ""]
    why = reasons(readings["pieces"], made)
    out += [f"- {WHY[k]}: " + ", ".join(f"{m} in {CORPORA[c]}" for c, m in why[k].items() if m) + "." for k in WHY if k in why]
    return out + ["", "Not written down: a comma named without its article, titles and headings, acts of the European Union and "
                  "treaties (but for the articles a treaty cites of itself), ordinances, decrees without a number, and an article "
                  "whose act the text does not let the reader tell. "
                  "The readings, piece by piece, are in [`data/citations-recall.json`](../data/citations-recall.json).", ""]


def _commi(act: dict, index: dict, file: str):
    """The commi tools/state/refs.py reads in an act: (their place, the article, the comma)."""
    a = index["acts"].get(act.get("key"))
    if a is None or a.status not in index["citing"] or index["src"].get(act["key"], file) != file:
        return
    conversion = re.match(r"\s*Conversione\s+in\s+legge", act.get("title") or "", re.I)
    for i, part in enumerate(act["parts"]):
        if i and (conversion or part["name"] not in [p[0] for p in a.parts]):
            continue
        for j, art in enumerate(part["articles"]):
            if not (art.get("x") or art.get("noart")):
                kept = [c for c in art["c"] if not c.get("note") and not c.get("x")]
                yield from (((i, j, k), art, c) for k, c in enumerate(kept))


def _pool(job: tuple) -> list:
    path, n, seed = job
    out = []
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for act in map(json.loads, f):
            for place, art, c in _commi(act, _INDEX, os.path.basename(path)[:-9]):
                out += [(act["key"], place, k, art.get("n"), c.get("n"), c["t"][max(0, k - 250):k], s, c["t"][k + SIZE:k + SIZE + 200])
                        for k, s in pieces(c["t"])]
    return first(out, n, seed)


def draw(corpus: str, n: int, seed: int) -> list:
    """The pieces to read, with some of the words before and after them."""
    global _INDEX
    sys.path[:0] = [os.path.join(HERE, "regions"), os.path.join(HERE, "state")]
    if corpus == "state":
        import index
        import refs
        _INDEX = {**index.load(), "citing": refs.CITING}
        files = glob.glob(os.path.join(ROOT, "data", "model", "state", "V", "*.jsonl.gz"))
    else:
        import common
        import region_index
        _INDEX = {**region_index.load(), "citing": ("live", "repeal-listed", "")}
        files = common.models()
    with mp.get_context("fork").Pool(4) as pool:
        parts = pool.map(_pool, [(f, n, seed) for f in files], chunksize=1)
    return first([p for part in parts for p in part], n, seed)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--draw", type=int, required=True)
    n = p.parse_args().draw
    for corpus in CORPORA:
        for act, place, start, article, comma, before, words, after in draw(corpus, n, SEED):
            print(json.dumps({"corpus": corpus, "citing": act, "place": place, "article": article, "comma": comma, "from": start,
                              "before": before, "words": words, "after": after}, ensure_ascii=False))


if __name__ == "__main__":
    main()
