"""Write the table of who cites whom: every reference that was judged, not only the ones that fail.

  python3 -I tools/citations.py             write the tables and docs/citations.md
  python3 -I tools/citations.py --draw 100  print the rows of each corpus to read for the sample

tools/state/refs.py and tools/regions/region_refs.py read every reference in the law in force and keep them in
data/model/, which is not committed: results/ has only the references that fail. This writes them all, one row
for each citing comma, cited provision and outcome:

  results/citations/state.csv        state acts that cite another act
  results/citations/state-own.csv    state acts that cite an article of their own
  results/citations/regions.csv      the same for regional acts
  results/citations/regions-own.csv
  results/citations/counts.json      how many rows and references they have, and how many were left out

  citing, article, comma          where the reference stands
  cited, cited_article, cited_comma   what it names; no article where the words name the whole act
  result                          as in tools/state/refs.py: ok, ok-act (the whole act), ok-range, act-repealed,
                                  article-repealed, ..., "historical:" before a result where the words name a dead
                                  text on purpose, unknown where the source does not let the tools judge
  where                           what the words around it are:
                                    rule       an ordinary provision
                                    amendment  a comma that amends or repeals, or sends one act's references to another
                                    quoted     words between quotation marks, as those written into another act
                                    recital    "Visto l'articolo ..."
                                    note       a note, of the source or of the law, or a mention between brackets
                                    title      the title of another act (regional law only)
                                    past       a saving clause, the date of an act, words on what was in force
                                    unsure     a bare number read as the act's own, where another act may be meant: one is named
                                               beside it, or the comma amends an act named elsewhere
  citing_act                      "in force", or why a regional act may not be, as it is read: "status not given" (the source
                                  does not say whether it is in force) or "original text" (the only text the source has)
  times                           how many times the comma does so

An act is its URN without "urn:nir:stato:" ("legge:1988-08-23;400"), with "~ann1" after it for the first text
annexed to it. Articles and commi are written as in the key of a finding (tools/state/refkey.py), so that a row and
a finding on the same reference can be put side by side. A reference set aside (its act is not known, or its words
and its link disagree) is no row. Neither is a bare article number that the tools count as the act's own and that stands
in words written into another act ("il divieto dell'articolo 89", which l. 151/1975 writes into the Codice civile), in a
comma that amends or repeals another act ("alla legge n. 175 ...: a) all'articolo 1"), or in the heading of the article:
docs/citations.md says how many there are.

The tables must count the references the Lean proofs count (results/state/counts.json, results/regions/counts.json,
"judged:..."), or nothing is written. tools/who_cites.py answers from them. The rows of the sample were read against
the text of the citing comma, and the readings are in data/citations-sample.json. How many citations of the texts are not in
the tables is measured by tools/recall.py.
"""
import argparse
import csv
import glob
import gzip
import hashlib
import itertools
import json
import multiprocessing as mp
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "state"))
import recall  # noqa: E402
import refkey  # noqa: E402  (tools/state/refkey.py)

ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "results", "citations")
STATE = os.path.join(ROOT, "data", "model", "state")
REGIONS = os.path.join(ROOT, "data", "model", "regions")
PAGE = os.path.join(ROOT, "docs", "citations.md")
READINGS = os.path.join(ROOT, "data", "citations-sample.json")
CORPORA = {"state": "State law", "regions": "Regional law"}
COLUMNS = ["citing", "article", "comma", "cited", "cited_article", "cited_comma", "result", "where", "citing_act", "times"]
FILES = ["state.csv", "state-own.csv", "regions.csv", "regions-own.csv"]

WHERE = {"": "rule", "quoted text": "quoted", "recital": "recital", "source note": "note", "title of another act": "title",
         "other act named": "unsure",
         **dict.fromkeys(["amending comma", "amending article", "repealing comma", "redirect clause", "list under an amending lead-in",
                          "list under a repealing lead-in", "the act that repealed it", "regional amending comma", "repeal list annex",
                          "regional redirect clause"], "amendment"),
         **dict.fromkeys(["saving clause", "list under a saving clause", "date of the act", "said to be repealed or old"], "past")}
# said of the whole comma, not of one reference
AMENDING = {"amending comma", "repealing comma", "list under an amending lead-in", "list under a repealing lead-in",
            "regional amending comma", "repeal list annex"}
KINDS = ["rule", "amendment", "quoted", "recital", "note", "title", "past", "unsure"]
STANDINGS = ["in force", "already dead", "named as it was", "not judged"]
CITING = ["in force", "status not given", "original text"]

_SIDE = re.compile(r"(?P<act>[^~]*(?:~ann\d+)?)(?:~art(?P<art>[^~]*))?(?:~com(?P<com>[^~]*))?")


def misread(ref: list, amending: bool = False) -> bool:
    """Whether a reference counted as the act's own is none: the article is one of the act whose words are quoted, or of the
    act the comma amends or repeals (amending), or the number is the heading of the article. What names the act by its date
    and number is its own there too."""
    return ref[4] == ref[0] and (ref[12] == "heading" or ref[12] == "other act named" and amending
                                 or ref[12] == "quoted text" and ref[8] in ("bare", "named", "anaphora", "lead-in"))


def row(ref: list) -> tuple | None:
    """The row of one line of refs/, without its count; None for a reference that was set aside."""
    citing, part, _, _, target, target_part, d, target_comma, how, result, article, comma, around = ref
    if target.startswith("@") or result in ("unresolved", "outside"):
        return None
    left, right = refkey.reference_key({
        "citing": citing, "part": part, "article": article, "comma": comma,
        "target": target, "target_part": target_part, "d": d, "target_comma": target_comma}).split("->")
    return tuple(x or "" for side in (left, right) for x in _SIDE.fullmatch(side).group("act", "art", "com")) + (
        result, "unsure" if target == citing and how == "bare" and WHERE[around] == "amendment" else WHERE[around])


def key_of(r: tuple) -> str:
    """The key a finding on the reference has, without the place among equal ones ("#2")."""
    return "->".join(act + ("~art" + art if art else "") + ("~com" + com if com else "")
                     for act, art, com in (r[:3], r[3:6]))


def _refs(path: str):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            ref = json.loads(line)
            if len(ref) < 13:
                raise SystemExit(f"{path}: references without the label of their article and the words around them: run "
                                 "tools/state/refs.py (or tools/regions/region_refs.py) again")
            yield ref


def _count(path: str) -> tuple:
    out, aside = {}, {}
    # the references of a comma stand together, in the order of the text
    for _, comma in itertools.groupby(_refs(path), key=lambda r: (*r[:4], *r[10:12])):
        comma = [r for r in comma if r[9] not in ("unresolved", "outside")]
        amending = any(r[12] in AMENDING for r in comma)
        for ref in comma:
            if misread(ref, amending):
                aside[ref[9]] = aside.get(ref[9], 0) + 1
                continue
            r = row(ref)
            if r:
                out[r] = out.get(r, 0) + 1
    return out, aside


def _original(path: str) -> list:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return [a["key"] for a in map(json.loads, f) if a.get("key") and str(a.get("text") or "").startswith(("original", "originale"))]


def acts_in_doubt(status: dict, models: list, jobs: int = 1) -> dict:
    """The regional acts that are read and may not be in force, or not in these words, and why: the ones whose faults
    tools/regions/region_findings.py reports apart. status: of every act, by its key; models: the files of the acts."""
    with mp.get_context("fork").Pool(jobs) as pool:
        out = {k: "original text" for part in pool.imap_unordered(_original, models) for k in part}
    return {**out, **{k: "status not given" for k, s in status.items() if s not in ("live", "repeal-listed")}}


def tables(refs: str, jobs: int = 1, doubts: dict = {}) -> tuple:
    """The rows of one corpus, sorted, with their counts: those that cite another act, and those that cite their own;
    then how many were left out as misread, by result. refs: the folder of the references; doubts: see acts_in_doubt()."""
    work = sorted(p for p in glob.glob(os.path.join(refs, "*.jsonl.gz"))
                  if not re.search(r"\.(?:findings|redirects)\.jsonl\.gz$", p))
    total, left = {}, {}
    if jobs > 1:
        with mp.get_context("fork").Pool(jobs) as pool:
            parts = pool.map(_count, work, chunksize=1)
    else:
        parts = map(_count, work)
    for part, aside in parts:
        for r, n in part.items():
            total[r] = total.get(r, 0) + n
        for k, n in aside.items():
            left[k] = left.get(k, 0) + n
    others, own = [], []
    for r in sorted(total):
        act = r[0].split("~")[0]
        (own if act == r[3].split("~")[0] else others).append(r + (doubts.get(act, "in force"), total[r]))
    return others, own, left


def check(tables: tuple, counts: dict, name: str) -> None:
    """Stop where the tables, with what was left out of them, and the proofs do not count the same references:
    "judged:ok" and the others in the counts.json of the corpus. And where what was left out is a finding."""
    others, own, aside = tables
    for result, n in aside.items():
        if standing(result) == "already dead":
            raise SystemExit(f"{name}: {result}: {n} left out, and they are findings")
    made = dict(aside)
    for r in others + own:
        made[r[6]] = made.get(r[6], 0) + r[-1]
    for k, n in counts.items():
        result = k.partition("judged:")[2]
        if result not in ("", "all") and made.get(result, 0) != n:
            raise SystemExit(f"{name}: {result}: {made.get(result, 0)} in the table, {n} in counts.json")


def write(f, rows) -> None:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(COLUMNS)
    w.writerows(rows)


def standing(result: str) -> str:
    """What became of the provision a reference names, in the words of the page and of tools/who_cites.py."""
    return ("in force" if result.startswith("ok") else "not judged" if result == "unknown"
            else "named as it was" if result.startswith("historical:") else "already dead")


def most(rows: list, n: int, articles: bool = False) -> list:
    """The n acts, or articles, most acts cite and that are in force: (act, article, acts, references)."""
    seen = {}
    for citing, _, _, act, article, _, result, _, _, times in rows:
        if standing(result) == "in force" and (article or not articles):
            acts, count = seen.setdefault((act.split("~")[0], article if articles else ""), (set(), [0]))
            acts.add(citing.split("~")[0])
            count[0] += times
    ranked = sorted(((*k, len(acts), count[0]) for k, (acts, count) in seen.items()), key=lambda x: (-x[2], -x[3], x))
    return ranked[:n]


def counts(made: dict, read: dict) -> dict:
    """results/citations/counts.json. made: the tables of each corpus; read: the readings of tools/recall.py. tools/readme.py reads it, and a test holds the tables,
    which are too large to look at, to it and to the counts of the proofs."""
    out, named = {}, recall.found(recall.measured(read["pieces"]), made)
    for corpus, (others, own, aside) in made.items():
        n, citing = dict.fromkeys(STANDINGS, 0), dict.fromkeys(CITING, 0)
        for r in others + own:
            n[standing(r[6])] += r[-1]
            citing[r[8]] += r[-1]
        first = most(others, 1, articles=True)
        out[corpus] = {"rows": {f"{corpus}.csv": len(others), f"{corpus}-own.csv": len(own)}, "references": sum(n.values()), **n,
                       "left out": aside, "citing act": citing,
                       "named in the texts read": {k: {"named": v[1], "found": v[0]} for k, v in named[corpus].items()},
                       "most cited": dict(zip(("act", "article", "acts", "references"), first[0])) if first else None}
    return out


def draw(rows: list, n: int, seed: int) -> list:
    """n places at random among those whose provision is in force: the others are findings, which have samples of
    their own. A place that has two rows, as the words around its references differ, is drawn once. The order is by the
    hash of the row's key, so that a row that comes or goes changes one place of the sample and not all of it."""
    pool = {r[:7]: r for r in rows if standing(r[6]) == "in force"}
    return sorted(pool.values(), key=lambda r: hashlib.sha256(f"{seed} {key_of(r)} {r[6]}".encode()).digest())[:n]


def sample_lines(readings: dict) -> list:
    out = []
    for corpus, name in CORPORA.items():
        rows = [r for r in readings["rows"] if r["corpus"] == corpus]
        said = {k: sum(r["reading"] == k for r in rows) for k in ("right", "wrong", "not clear")}
        out.append(f"- {name}: {len(rows)} rows read, " + ", ".join(f"{n} {k}" for k, n in said.items() if n) + ".")
        out += [f"  - {r['reading'].capitalize()}: `{r['key']}`: {r['note']}" if "key" in r else f"  - {r['note']}"
                for r in rows if r["reading"] != "right"]
    return out


def page(made: dict, readings: dict, read: dict) -> str:
    """docs/citations.md. made: the tables of each corpus; readings: of the sample of rows; read: of tools/recall.py."""
    num, said = "{:,}".format, counts(made, read)
    out = ["# Who cites whom", "",
           "`results/citations/` has every reference the tools read in the law in force and could judge, not only the ones "
           "that fail: one row for each citing comma, cited provision and outcome. It answers the question a legislator has "
           "before touching a rule: which provisions point to it, and would point to nothing if it went.", "",
           "```sh", 'python3 -I tools/who_cites.py "legge 23 agosto 1988, n. 400" 17     # article 17',
           'python3 -I tools/who_cites.py "d.lgs. 165/2001" 1 2                  # article 1, comma 2',
           'python3 -I tools/who_cites.py "codice civile" 2043 --csv > rows.csv', "```", "",
           "The command needs Python and the repository, nothing else. An act is given by its name, by the name of a code or by "
           "its URN.", "", "| | references | in force | already dead | named as it was | not judged |", "|---|---|---|---|---|---|"]
    for corpus, name in CORPORA.items():
        out.append(f"| {name.lower()} | " + " | ".join(num(said[corpus][k]) for k in ["references"] + STANDINGS) + " |")
    out += ["", "\"Named as it was\": the words name a dead text on purpose (\"nel testo previgente\", the act that repeals it). "
            "\"Not judged\": the source does not say what became of the act, or does not serve the cited text. The rows already "
            "dead are the ones `results/state/findings.csv` and `results/regions/findings.csv` report with their words and tiers.",
            "", "What the words around the references in force are:", "", "| | " + " | ".join(KINDS) + " |", "|---" * (len(KINDS) + 1) + "|"]
    for corpus, name in CORPORA.items():
        n = dict.fromkeys(KINDS, 0)
        for r in made[corpus][0] + made[corpus][1]:
            if standing(r[6]) == "in force":
                n[r[7]] += r[-1]
        out.append(f"| {name.lower()} | " + " | ".join(num(n[k]) for k in KINDS) + " |")
    out += ["", "*Rule*: an ordinary provision, which a repeal without a redirect clause would leave pointing to nothing. *Quoted*: words "
            "between quotation marks, most of them written into another act, where they are counted again. *Recital*: \"Visto "
            "l'articolo ...\". *Amendment*: a comma that amends or repeals, or sends the references of one act to another; one such "
            "formula makes the whole comma an amendment. *Note*: a note, of the source or of the law, or a mention between "
            "brackets. *Title*: in the title of another act, told apart in regional law only. *Past*: a saving clause, the date of "
            "an act, words on what was in force. *Unsure*: a bare article number read as the act's own, where another act may be meant: one is named beside it, or the comma amends an act named elsewhere.",
            "", "## The files", "", "| file | rows |", "|---|---|"]
    for corpus in CORPORA:
        for file, what, rows in ((corpus, "references to another act", made[corpus][0]),
                                 (f"{corpus}-own", "references of an act to its own articles", made[corpus][1])):
            out.append(f"| [`{file}.csv`](../results/citations/{file}.csv): {CORPORA[corpus].lower()}, {what} | {num(len(rows))} |")
    out += ["", "Columns: `citing`, `article`, `comma` (where the reference stands), `cited`, `cited_article`, `cited_comma` (what it "
            "names; no article where the words name the whole act), `result` (as in [state.md](state.md)), `where` (above), `citing_act` (whether the act that cites is "
            "known to be in force, below), `times` (how many times the comma does so). `~ann1` after an act is the first text annexed to it. Articles and commi are written as "
            "in the key of a finding, so a row and a finding can be put side by side.", ""]
    for corpus, name in CORPORA.items():
        for title, articles in (("acts", False), ("articles", True)):
            out += [f"## The {title} {name.lower()} cites most", "",
                    "| act | " + ("article | " if articles else "") + "citing acts | references |",
                    "|---|---|---|" + ("---|" if articles else "")]
            out += [f"| `{act}` | " + (f"{article} | " if articles else "") + f"{num(acts)} | {num(refs)} |"
                    for act, article, acts, refs in most(made[corpus][0], 10, articles)] + [""]
    out += recall.lines(read, made)
    out += ["## What the tables do not say", "",
            "- They hold what the tools read, and the tools miss some citations (above): a provision with no "
            "row is not proved to be cited by nobody.",
            f"- State acts are read as citing acts only when in force. {num(said['regions']['citing act']['status not given'])} "
            "references are in regional acts whose source does not say whether they are in force, and "
            f"{num(said['regions']['citing act']['original text'])} in acts of which it has only the original text: `citing_act` "
            "tells them apart, and some of those acts may be repealed. References the tools could not tie to an act, or whose words and link "
            "disagree, are left out. So are " + " and ".join(f"{num(sum(made[c][2].values()))} in {CORPORA[c].lower()}" for c in CORPORA) +
            " that the counts of the proofs take for references of an act to its own articles and are not: the number is in words the "
            "act writes into another one (\"il divieto dell'articolo 89\", which l. 151/1975 writes into the Codice civile), in a comma "
            "that amends or repeals another act (\"alla legge 5 febbraio 1992, n. 175, ...: a) all'articolo 1\"), or is the heading of "
            "the article. No finding is among them.",
            "- A row says that a provision is named, not what a repeal would do in law: a redirect clause can save the "
            "reference, and a general repeal can end the citing rule too.",
            "- The regional texts have the gaps [regions.md](regions.md) lists.", "", "## The sample", "",
            f"Drawn at random among the references in force (seed {readings['seed']}) and read by Claude (an AI), on "
            f"{readings['read']}, against the text of the citing comma as the source prints it. A row is right when the comma "
            "names that act, article and comma. No lawyer has read them.", ""]
    return "\n".join(out + sample_lines(readings)) + "\n"


def regional_doubts() -> dict:
    sys.path.insert(0, os.path.join(HERE, "regions"))
    import common
    import region_index
    return acts_in_doubt({k: a.status for k, a in region_index.load()["acts"].items()}, common.models(), 4)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--draw", type=int, default=0)
    n = p.parse_args().draw
    with open(READINGS, encoding="utf-8") as f:
        readings = json.load(f)
    with open(recall.READINGS, encoding="utf-8") as f:
        read = json.load(f)
    made = {}
    for name, model in (("state", STATE), ("regions", REGIONS)):
        made[name] = tables(os.path.join(model, "refs"), 4, regional_doubts() if name == "regions" else {})
        with open(os.path.join(ROOT, "results", name, "counts.json"), encoding="utf-8") as f:
            check(made[name], json.load(f), name)
    if n:
        for name, (others, own, _) in made.items():
            for r in draw(others + own, n, readings["seed"]):
                print(json.dumps({"corpus": name, "key": key_of(r), "result": r[6]}))
        return
    os.makedirs(OUT, exist_ok=True)
    for name, both in made.items():
        for file, rows in zip((f"{name}.csv", f"{name}-own.csv"), both):
            with open(os.path.join(OUT, file), "w", encoding="utf-8", newline="") as f:
                write(f, rows)
            print(file, len(rows), "rows", sum(r[-1] for r in rows), "references")
    with open(os.path.join(OUT, "counts.json"), "w", encoding="utf-8") as f:
        json.dump(counts(made, read), f, indent=1, sort_keys=True)
        f.write("\n")
    with open(PAGE, "w", encoding="utf-8") as f:
        f.write(page(made, readings, read))


if __name__ == "__main__":
    main()
