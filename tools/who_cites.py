"""Say which provisions of the law in force cite an act, an article or a comma.

  python3 -I tools/who_cites.py "legge 23 agosto 1988, n. 400" 17
  python3 -I tools/who_cites.py "d.lgs. 165/2001" 1 2          article 1, comma 2
  python3 -I tools/who_cites.py "codice civile" 2043 --csv > rows.csv
  python3 -I tools/who_cites.py "Costituzione" 117
  python3 -I tools/who_cites.py "Statuto speciale per la Sardegna" 33

Reads results/citations/ (tools/citations.py): nothing is downloaded and nothing else is needed. The act is given by
its name, with its date or only its year, by the name of a code, or by its URN. An article is looked for in the act and
in the texts annexed to it.

The first lines count the references by what became of the provision they name. "in force" is what a repeal of it with
no redirect clause would leave pointing to nothing; "already dead" points to nothing today; "named as it was" names the
dead text on purpose. The line after says what the words of those in force are ("rule", "amendment", "quoted", ...:
tools/citations.py). A reference to the article counts when one asks for the article, whatever comma it names; asked
for a comma, only the references that name that comma do. Some Regions do not say whether a law is in force, or publish
only its original text: a line says how many of the references are in such laws.
"""
import argparse
import csv
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "state"))
import citations  # noqa: E402
from actref import parse_act  # noqa: E402
import refs  # noqa: E402  (tools/state/refs.py: the names of the codes)


def read(folder: str):
    """The rows of the tables, as tools/citations.py made them."""
    for name in citations.FILES:
        with open(os.path.join(folder, name), encoding="utf-8", newline="") as f:
            rows = csv.reader(f)
            next(rows)
            for r in rows:
                yield (*r[:-1], int(r[-1]))


def cites(rows, act: str, article: str = "", comma: str = "") -> list:
    """The rows that cite the act, or the article or comma of it."""
    return [r for r in rows if r[3].split("~")[0] == act and article in ("", r[4]) and comma in ("", r[5])]


def summary(hits: list) -> dict:
    out = {"references": 0, "acts": len({r[0].split("~")[0] for r in hits}), "in force": 0, "already dead": 0,
           "named as it was": 0, "not judged": 0, "where": {}, "citing act": {}}
    for *_, result, where, citing_act, n in hits:
        out["references"] += n
        out["citing act"][citing_act] = out["citing act"].get(citing_act, 0) + n
        out[citations.standing(result)] += n
        if citations.standing(result) == "in force":
            out["where"][where] = out["where"].get(where, 0) + n
    return out


def find_act(words: str, acts: set) -> str:
    """The act the words name, among the acts of the table."""
    words = words.strip()
    urn = re.sub(r"^urn:nir:[^:]+:", "", words)
    if urn in acts:
        return urn
    named = parse_act(words)
    if named:
        found = sorted(a for a in acts if a == named.key or not named.date and
                       re.fullmatch(rf"{re.escape(named.kind)}:{named.year}-\d\d-\d\d;{named.number}", a))
    else:
        names = [refs.ixm.COST if k == "@cost" else k for rx, k in refs.NAMED if rx.fullmatch(re.sub(r"^la\s+", "", words))]
        found = [k for k in [refs.statutes.by_name(words), *names] if k in acts][:1]
    if len(found) != 1:
        raise SystemExit(f"{words}: " + ("two acts or more have this name: " + ", ".join(found) if found else
                                         "no act in the table has this name"))
    return found[0]


def place(article: str, comma: str, none: str = "the act") -> str:
    return " ".join(p for p in (article and f"art. {article}", comma and f"c. {comma}") if p) or none


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description="Say which provisions of the law in force cite an act, an article or a comma.")
    p.add_argument("act")
    p.add_argument("article", nargs="?", default="")
    p.add_argument("comma", nargs="?", default="")
    p.add_argument("--csv", action="store_true", help="print the rows of the table")
    p.add_argument("--table", default=citations.OUT, help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    rows = list(read(a.table))
    act = find_act(a.act, {r[3].split("~")[0] for r in rows})
    hits = cites(rows, act, a.article, a.comma)
    if a.csv:
        citations.write(sys.stdout, hits)
        return
    s = summary(hits)
    print(f"{act} {place(a.article, a.comma)}: {s.pop('references')} references in {s.pop('acts')} acts")
    where, citing_act = s.pop("where"), s.pop("citing act")
    print("  " + ", ".join(f"{k} {n}" for k, n in s.items()))
    if where:
        print("  in force, by the words around them: " + ", ".join(f"{k} {where[k]}" for k in citations.KINDS if k in where))
    for why, words in (("status not given", "does not say whether they are in force"), ("original text", "has only their original text")):
        if why in citing_act:
            print(f"  {citing_act[why]} of the references are in acts whose source {words}")
    for citing, art, com, _, cart, ccom, result, where, citing_act, n in hits:
        print(f"{citing}  {place(art, com, '(no article number)')}  -> {place(cart, ccom)}" + (f"  ({n} times)" if n > 1 else "") +
              ("" if where == "rule" else f"  ({where})") + ("" if citing_act == "in force" else f"  ({citing_act})") +
              ("" if result.startswith("ok") else f"  [{result}]"))


if __name__ == "__main__":
    try:
        main()
        sys.stdout.flush()
    except BrokenPipeError:  # "... | head": the reader has what it wanted
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
