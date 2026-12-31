"""Every finding of the further checks points at the exact characters it was read from.

Runs on the downloaded model (data/model); skipped when it is absent.
"""
import json
import os

import pytest

from commi import extract_comma_refs
from textchecks import MONTHS, find_dates, find_deadlines, find_repeats

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(ROOT, "data", "model")
ACTS = [f for f in ("cost.json", "preleggi.json", "cc.json", "cp.json") if os.path.exists(os.path.join(MODEL, f))]

pytestmark = pytest.mark.skipif(not ACTS, reason="data/model not downloaded")


def texts():
    for f in ACTS:
        act = json.load(open(os.path.join(MODEL, f)))
        for art in act["articles"]:
            for t in (art.get("heading") or "", art["text"]):
                if t:
                    yield act["key"], t


def test_dates_point_at_their_surface():
    n = 0
    for _, t in texts():
        for d in find_dates(t):
            s, e = d["span"]
            assert t[s:e] == d["surface"]
            assert str(d["day"]) in d["surface"]
            if d["month_name"]:
                assert d["month_name"] in MONTHS and d["month_name_raw"] in d["surface"]
            if d["year"] is not None:
                assert str(d["year"]) in d["surface"] or str(d["year"])[2:] in d["surface"]
            n += 1
    assert n > 0


def test_deadlines_sit_inside_their_clause():
    for _, t in texts():
        for d in find_deadlines(t):
            s, e = d["span"]
            assert t[s:e] == d["surface"] and d["surface"] in d["clause"]


def test_repeats_are_the_two_words_and_what_separates_them():
    n = 0
    for _, t in texts():
        for r in find_repeats(t):
            s, e = r["span"]
            assert t[s:e] == r["w1"] + r["sep"] + r["w2"]
            n += 1
    assert n > 0 or ACTS == ["cost.json"]  # the Constitution alone has no repeated word


def test_comma_references_name_a_comma():
    n = 0
    for key, t in texts():
        for r in extract_comma_refs(t, key):
            s, e = r["span"]
            assert "comm" in t[s:e].lower()
            assert all(isinstance(c[0], int) and c[0] >= 1 for c in r["commi"])
            n += 1
    assert n > 0
