"""Verdicts on the faults the further checks publish (results/checks/verdicts.json).

A verdict is keyed by what the fault is, not by its id (ids change when the
corpus grows): for a comma fault citing act|article|reference|cited act|article|
comma|kind, for a repeated word act|article|where|words. Article labels are
compared without hyphens, spaces and case ("317 bis" = "317-bis").
"""
import csv
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, "results", "checks")


def norm(key: str) -> str:
    return "|".join(re.sub(r"[\s\-]+", "", part.lower()) for part in key.split("|"))


def comma_key(r: dict) -> str:
    return norm("|".join([r["citing_act"], r["citing_article"], r["reference"], r["target_act"],
                          r["target_article"], r["comma"], r["kind"]]))


def repeat_key(r: dict) -> str:
    return norm("|".join([r["act"], r["article"], r["where"], r["words"]]))


def date_key(r: dict) -> str:
    return norm("|".join([r["act"], r["article"], r["where"], r["date_as_written"]]))


def deadline_key(r: dict) -> str:
    return norm("|".join([r["act"], r["article"], r["deadline"]]))


def published(results: str = R) -> dict:
    """The published faults of each check, as keys (one per row)."""
    def rows(name):
        return list(csv.DictReader(open(os.path.join(results, name))))
    return {
        "comma": [comma_key(r) for r in rows("comma-faults.csv")],
        "repeated_words": [repeat_key(r) for r in rows("repeated-words.csv") if r["fault"] == "yes"],
        "impossible_dates": [date_key(r) for r in rows("impossible-dates.csv")],
        "expired_deadlines": [deadline_key(r) for r in rows("deadlines.csv") if r["expired_at_publication"] == "yes"],
    }


def verdicts(results: str = R) -> dict:
    v = json.load(open(os.path.join(results, "verdicts.json")))
    return {check: {norm(x["key"]): x for x in v.get(check, [])} for check in published(results)}


def coverage(results: str = R) -> dict:
    """{check: (faults, judged, confirmed)} over the published rows."""
    pub, ver = published(results), verdicts(results)
    out = {}
    for check, keys in pub.items():
        judged = [k for k in keys if k in ver[check]]
        out[check] = (len(keys), len(judged), sum(ver[check][k]["verdict"] == "confirmed" for k in judged))
    return out
