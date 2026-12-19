"""Which faults are errors to fix: the sample of the state fault tier read against the text in force.

  python3 -I tools/state/sample.py           write results/state/sample.json from data/state-sample.json
                                             and results/state/findings.csv
  python3 -I tools/state/sample.py --check   fail if results/state/sample.json is out of date
  python3 -I tools/state/sample.py --draw [FINDINGS.csv]
                                             draw the sample again from the findings (default
                                             results/state/findings.csv); fail if it is not the one read
  python3 -I tools/state/sample.py --tiers   how many rows of the sample sit in each tier of results/state/findings.csv now

A fault is a reference whose words name dead text. That is a fact the kernel proves; whether the
reference is an error someone should fix is another question: the citing rule may have spent its
effect (a deadline gone by, a one-off measure, a closed set of past cases), or a clause may point
the reference elsewhere. data/state-sample.json holds a stratified random sample of the fault tier,
each row read one by one by Claude (an AI, not a person) against Normattiva's text in force, with a
verdict and a reason. This tool
redraws the sample (so anyone can see the rows were not picked), counts the verdicts, and gives
each share with its Wilson 95% interval and the count it implies over the population the sample was
drawn from. docs/state.md ("Which faults are errors to fix") and the front page print these numbers.

The draw: the population is the fault tier; each result gets a share of the n rows in proportion
to its size, rounded down, and the rows left go to the largest remainders; within a result, the
rows with the smallest SHA-256 of "seed|result|id". Up to that rounding every row has the same
chance, so the shares of the sample estimate the shares of the whole tier; a result too small for a
row has none, and the estimate weighted by each result's own size is given beside it. The id moves
when the findings are generated again, so the readings name each row by its key as well, and the
draw is defined on the findings of the commit the readings name (drawn_at).

The tier the sample was drawn from shrinks when a rule sets more of its rows apart (the "expired"
tier came after the draw, and was written from these readings). "now" counts the confirmed rows still
in the fault tier of results/state/findings.csv, scales them to the population the sample was drawn
from, and sets the result against the size of the tier now; it also gives the verdicts of the rows
that left. A reading whose row the tools no longer report says so ("gone", with the reason), and is
counted on its own; a reading whose key names no row and that does not say so stops the tool, since
the row may be there under another key, and so does a reading that says so of a key that is a row
(tools/state/refkey.py, gone). Every such reading is named.
"""
import csv
import hashlib
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import refkey  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
READINGS = os.path.join(ROOT, "data", "state-sample.json")
FINDINGS = os.path.join(ROOT, "results", "state", "findings.csv")
OUT = os.path.join(ROOT, "results", "state", "sample.json")

VERDICTS = ("confirmed", "saved by a clause", "superseded", "doubtful", "false positive", "not verifiable")
# a false positive says why; a confirmed reference in a rule overtaken in practice is "obsolete"
KINDS = {"confirmed": ("", "obsolete"),
         "false positive": ("spent", "enacting formula", "descriptive", "misread", "delegation exercised",
                            "not repealed"),
         "doubtful": ("", "spent?", "cover of spending")}
PATTERNS = ("one-off", "deadline", "closed class", "past years")  # the four ways a rule is spent
# the checks of the tools, as against the judgement they do not make: whether the rule still has effect.
# Enacting formulas and descriptive references are the tools' own business (refs.historical sets aside
# recitals, lists of amending acts and the like), so a row the tools did not set aside is their miss.
MECHANICAL_MISSES = {("saved by a clause", ""), ("superseded", ""), ("not verifiable", ""),
                     ("false positive", "misread"), ("false positive", "not repealed"),
                     ("false positive", "enacting formula"), ("false positive", "descriptive")}
ERAS = (("until 1945", 0, 1945), ("1946-1969", 1946, 1969), ("1970-1989", 1970, 1989), ("from 1990", 1990, 9999))


def wilson(k: int, n: int, z: float = 1.96) -> tuple:
    """The share k/n and its Wilson score interval."""
    if n == 0:
        return 0.0, 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def allocate(population: dict, n: int) -> dict:
    """n rows shared among the results in proportion to their size, largest remainders first."""
    total = sum(population.values())
    quota = {k: n * v / total for k, v in population.items()}
    out = {k: int(q) for k, q in quota.items()}
    for k in sorted(quota, key=lambda k: (-(quota[k] - int(quota[k])), k))[: n - sum(out.values())]:
        out[k] += 1
    return out


def draw(rows: list, seed: str, n: int) -> list:
    """The sample: per result, the rows with the smallest SHA-256 of seed, result and id."""
    faults = [r for r in rows if r["tier"] == "fault"]
    pop = {}
    for r in faults:
        pop[r["result"]] = pop.get(r["result"], 0) + 1
    out = []
    for res, k in allocate(pop, n).items():
        group = [r for r in faults if r["result"] == res]
        group.sort(key=lambda r: hashlib.sha256(f"{seed}|{res}|{r['id']}".encode()).hexdigest())
        out += group[:k]
    return sorted(out, key=lambda r: r["id"])


def era(key: str) -> str:
    year = int(key.split(":", 1)[1][:4])
    return next(name for name, a, b in ERAS if a <= year <= b)


def share(k: int, n: int, population: int) -> dict:
    """A share with its Wilson interval, as computed: a page rounds it once, to the decimal it prints. Rounded
    here first, the digit printed could move, as it did for a share of the tier (now): 5,028 of 22,804 is
    22.049%, and kept as 0.2205 it was printed 22.1%."""
    p, lo, hi = wilson(k, n)
    return {"k": k, "n": n, "share": p, "low": lo, "high": hi,
            "estimate": round(p * population), "estimate_low": round(lo * population),
            "estimate_high": round(hi * population)}


def check_readings(doc: dict) -> None:
    """Every row carries a known verdict, kind and pattern."""
    for r in doc["rows"]:
        v, kind, pat = r["verdict"], r.get("kind", ""), r.get("pattern", "")
        if v not in VERDICTS:
            raise ValueError(f"{r['key']}: unknown verdict {v!r}")
        if kind not in KINDS.get(v, ("",)):
            raise ValueError(f"{r['key']}: kind {kind!r} does not go with {v!r}")
        if (kind == "spent") != bool(pat) or (pat and pat not in PATTERNS):
            raise ValueError(f"{r['key']}: pattern {pat!r} does not go with kind {kind!r}")
        if v != "confirmed" and not r.get("reason"):
            raise ValueError(f"{r['key']}: a verdict other than confirmed needs a reason")
        why = r.get("reason", "")
        if why.startswith('"') and why.endswith('"') and len(why) > 1:
            raise ValueError(f"{r['key']}: the reason is still quoted as in a CSV file")


def summarize(doc: dict, findings: list = None) -> dict:
    """The counts and shares of the readings; with the findings, the rows of the sample they no longer hold."""
    check_readings(doc)
    rows = doc["rows"]
    n = len(rows)
    pop = sum(doc["population"].values())
    count = lambda f: sum(1 for r in rows if f(r))  # noqa: E731
    out = {"seed": doc["seed"], "drawn_at": doc["drawn_at"], "read_on": doc["read_on"],
           "population": doc["population"], "population_total": pop, "n": n,
           "allocation": {k: sum(1 for r in rows if r["result"] == k) for k in sorted(doc["population"])},
           "verdicts": {v: count(lambda r, v=v: r["verdict"] == v) for v in VERDICTS},
           "kinds": {}, "patterns": {p: count(lambda r, p=p: r.get("pattern") == p) for p in PATTERNS}}
    for v, kinds in KINDS.items():
        for kind in kinds:
            c = count(lambda r, v=v, kind=kind: r["verdict"] == v and r.get("kind", "") == kind)
            if c:
                out["kinds"][f"{v}: {kind or '-'}"] = c
    out["shares"] = {
        "confirmed": share(out["verdicts"]["confirmed"], n, pop),
        "confirmed, rule still applied": share(count(lambda r: r["verdict"] == "confirmed" and not r.get("kind")),
                                               n, pop),
        "confirmed, rule overtaken in practice": share(count(lambda r: r["verdict"] == "confirmed"
                                                              and r.get("kind") == "obsolete"), n, pop),
        "false positive": share(out["verdicts"]["false positive"], n, pop),
        "false positive, spent rule": share(count(lambda r: r.get("kind") == "spent"), n, pop),
        "mechanical checks hold": share(count(lambda r: (r["verdict"], r.get("kind", "")) not in MECHANICAL_MISSES),
                                        n, pop),
    }
    # the same counts weighted by each result's own size: the allocation rounds, and a result too small
    # for a row has none (its references are left out of this estimate)
    out["weighted"] = {"left_out": {k: v for k, v in doc["population"].items() if not out["allocation"].get(k)}}
    for name, f in (("confirmed", lambda r: r["verdict"] == "confirmed"),
                    ("confirmed, rule still applied", lambda r: r["verdict"] == "confirmed" and not r.get("kind"))):
        out["weighted"][name] = round(sum(
            doc["population"][k] * count(lambda r, k=k, f=f: r["result"] == k and f(r)) / m
            for k, m in out["allocation"].items() if m))
    out["by_result"] = {k: {"read": out["allocation"][k],
                            "confirmed": count(lambda r, k=k: r["result"] == k and r["verdict"] == "confirmed")}
                        for k in out["allocation"] if out["allocation"][k]}
    out["by_era"] = {}
    for name, _, _ in ERAS:
        group = [r for r in rows if era(r["key"]) == name]
        p, lo, hi = wilson(sum(1 for r in group if r["verdict"] == "confirmed"), len(group))
        out["by_era"][name] = {"read": len(group), "confirmed": sum(1 for r in group if r["verdict"] == "confirmed"),
                               "share": p, "low": lo, "high": hi}
    if findings is not None:
        out["now"] = now(doc, findings)
    return out


def now(doc: dict, findings: list) -> dict:
    """The fault tier as the findings hold it now. A rule that sets more rows apart (tools/state/apart.py) takes
    rows out of the tier the sample was drawn from. When the rule was written from this sample's own readings,
    the rows it takes out are not independent of the sample, and the share among the rows left would flatter
    the result. So the counts are estimated over the population the sample was drawn from, from the rows still
    in the fault tier (a row that left counts as not confirmed), and set against the size of the tier now.
    A row the tools no longer report at all was not set apart by a rule: it is counted on its own, with the
    reading it got (no_longer_found, gone). Its reading says that it is gone (refkey.gone): a key that names no
    row is not taken for one, since the row may be there under another key."""
    tier = {r["key"]: r["tier"] for r in findings}
    rows, n, pop = doc["rows"], len(doc["rows"]), sum(doc["population"].values())
    lost = refkey.gone_rows(rows, tier)
    still = lambda r: tier.get(r["key"]) == "fault"  # noqa: E731
    size = {}
    for r in findings:
        if r["tier"] == "fault" and r["result"] in doc["population"]:
            size[r["result"]] = size.get(r["result"], 0) + 1
    total = sum(size.values())
    count = lambda f: sum(1 for r in rows if f(r))  # noqa: E731
    confirmed = lambda r: r["verdict"] == "confirmed"  # noqa: E731
    applied = lambda r: r["verdict"] == "confirmed" and not r.get("kind")  # noqa: E731

    def against(k):
        b = share(k, n, pop)
        b.update(of_tier=b["estimate"] / total if total else 0.0,
                 of_tier_low=b["estimate_low"] / total if total else 0.0,
                 of_tier_high=b["estimate_high"] / total if total else 0.0)
        return b
    in_tier, moved, gone = {}, {}, {}
    for r in rows:
        t = tier.get(r["key"])
        k = f"{r['verdict']}: {r.get('kind') or '-'}"
        if t:
            in_tier[t] = in_tier.get(t, 0) + 1
        if t and t != "fault":
            moved[k] = moved.get(k, 0) + 1
        if r["key"] in lost:
            gone[k] = gone.get(k, 0) + 1
    alloc = {k: count(lambda r, k=k: r["result"] == k) for k in doc["population"]}
    out = {"fault_total": total, "n": n, "rows_in_tier": count(still), "in_tier": dict(sorted(in_tier.items())),
           "no_longer_found": sorted(lost), "gone": dict(sorted(gone.items())),
           "shares": {"confirmed": against(count(lambda r: still(r) and confirmed(r))),
                      "confirmed, rule still applied": against(count(lambda r: still(r) and applied(r)))},
           "confirmed_moved": count(lambda r: confirmed(r) and r["key"] in tier and not still(r)),
           "weighted": {"left_out": {k: v for k, v in sorted(doc["population"].items()) if not alloc[k]}},
           "moved": dict(sorted(moved.items()))}
    for name, f in (("confirmed", confirmed), ("confirmed, rule still applied", applied)):
        out["weighted"][name] = round(sum(
            doc["population"][k] * count(lambda r, k=k, f=f: r["result"] == k and still(r) and f(r)) / m
            for k, m in alloc.items() if m))
    return out


def load_findings(path: str = FINDINGS) -> list:
    csv.field_size_limit(1 << 30)
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def summary() -> dict:
    """The summary of the committed readings against the committed findings. A reading the tools cannot take
    (check_readings, refkey.gone) stops the run, and every such reading is named."""
    doc = json.load(open(READINGS, encoding="utf-8"))
    try:
        return summarize(doc, load_findings())
    except ValueError as e:
        sys.exit("\n".join(f"data/state-sample.json: {line}" for line in str(e).splitlines()))


def render() -> str:
    """results/state/sample.json: the readings, and where their rows sit in results/state/findings.csv now
    (so it is written again after the findings, before the report)."""
    return json.dumps(summary(), ensure_ascii=False, indent=1) + "\n"


def main() -> None:
    args = sys.argv[1:]
    if "--tiers" in args:
        got = summary()["now"]
        print(json.dumps({k: got[k] for k in ("in_tier", "no_longer_found")}, ensure_ascii=False, indent=1))
        return
    if "--draw" in args:
        doc = json.load(open(READINGS, encoding="utf-8"))
        rest = args[args.index("--draw") + 1:]
        path = rest[0] if rest and not rest[0].startswith("--") else FINDINGS
        rows = draw(load_findings(path), doc["seed"], len(doc["rows"]))
        for r in rows:
            print(r["id"], r.get("key", ""), sep="\t")
        same = [r["id"] for r in rows] == sorted(r["id"] for r in doc["rows"])
        print(f"{len(rows)} rows; {'the same' if same else 'not the same'} as data/state-sample.json "
              f"(drawn at {doc['drawn_at']})", file=sys.stderr)
        if not same:
            sys.exit(1)
        return
    text = render()
    old = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else None
    if "--check" in args:
        if old != text:
            sys.exit("results/state/sample.json is out of date: run python3 -I tools/state/sample.py")
        return
    if old != text:
        with open(OUT, "w", encoding="utf-8") as f:
            f.write(text)


if __name__ == "__main__":
    main()
