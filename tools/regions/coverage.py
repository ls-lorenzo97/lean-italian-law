"""What each Region's source covers, counted on its laws.

A source that starts in 1987 says nothing of the laws before; one with no law for 2017-2019
has a hole; a year whose laws run 1, 2, 4 lacks number 3. None of this is a fault of the law:
it bounds what the findings can claim, so it is published beside them.

  from_models(paths)  the models' acts as (key, region, has text), each key once
  coverage(acts)      acts: (key, region, has text) -> {region: {laws, with_text, first, last,
                      empty_years, textless_years, missing_numbers}}
  ranges(years)       [2000, 2001, 2002, 2017] -> "2000-2002, 2017"

An act has text when at least one of its articles has a comma: a repealed law the source keeps
as a list of struck articles has none.

Laws only ("legge regionale", "legge provinciale"): regulations and decrees are numbered in
series of their own, which the sources hold in part. empty_years are the years between the first
and the last with no law at all, textless_years those that have laws, none of them with text.
missing_numbers counts, in each year that has laws, the numbers below the highest one that are
not there (a law after the last one held is not seen).
"""
import csv
import gzip
import json
import os
import re

_LAW = re.compile(r"^legge\.(?:regionale|provinciale)\.[^:]+:(\d{4})-\d\d-\d\d(?:;(.+))?$")
COLS = ["region", "laws", "with_text", "first", "last", "empty_years", "textless_years", "missing_numbers"]


def from_models(paths):
    """(key, region, has text) for every act of the model files, a key the sources give twice once."""
    seen = {}
    for path in paths:
        region = os.path.basename(path)[:-len(".jsonl.gz")]
        for line in gzip.open(path, "rt", encoding="utf-8"):
            a = json.loads(line)
            k = a.get("key")
            if not k:
                continue
            text = any(x.get("c") for p in a.get("parts", []) for x in p.get("articles", []))
            if k in seen:
                seen[k][1] = seen[k][1] or text
            else:
                seen[k] = [region, text]
    for k, (region, text) in seen.items():
        yield k, region, text


def with_text(acts) -> int:
    """How many acts come with article text (from_models: on any of the pages a source gives for them)."""
    return sum(1 for _, _, text in acts if text)


def coverage(acts) -> dict:
    by = {}
    for key, region, has_text in acts:
        m = _LAW.match(key)
        if not m:
            continue
        g = by.setdefault(region, {"laws": 0, "with_text": 0, "years": {}, "read": set()})
        g["laws"] += 1
        g["with_text"] += bool(has_text)
        if has_text:
            g["read"].add(int(m.group(1)))
        nums = g["years"].setdefault(int(m.group(1)), set())
        if (m.group(2) or "").isdigit():
            nums.add(int(m.group(2)))
    out = {}
    for region, g in by.items():
        years = g["years"]
        first, last = min(years), max(years)
        out[region] = {"laws": g["laws"], "with_text": g["with_text"], "first": first, "last": last,
                       "empty_years": [y for y in range(first, last + 1) if y not in years],
                       "textless_years": [y for y in sorted(years) if y not in g["read"]],
                       "missing_numbers": sum(max(ns) - len(ns) for ns in years.values() if ns)}
    return out


def ranges(years) -> str:
    out, run = [], []
    for y in sorted(years):
        if run and y == run[-1] + 1:
            run.append(y)
            continue
        if run:
            out.append(run)
        run = [y]
    if run:
        out.append(run)
    return ", ".join(str(r[0]) if len(r) == 1 else f"{r[0]}-{r[-1]}" for r in out)


def write(path: str, cov: dict) -> None:
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        for region in sorted(cov):
            w.writerow({**cov[region], "region": region, "empty_years": ranges(cov[region]["empty_years"]),
                        "textless_years": ranges(cov[region]["textless_years"])})


def read(path: str) -> list:
    if not os.path.exists(path):
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))
