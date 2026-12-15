"""tools/state/dates.py: reading Normattiva's article pages for the dates of a reference, and the key the
dates are joined on. The pages under tests/fixtures/state/ are the eight the reader read for S038089 and
for one reference whose citing article Normattiva doesn't serve, and art. 2 of l. 349/1989 on D, named as
the reader's cache names them."""
import datetime as dt
import gzip
import json
import os
import shutil
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "state"))

import dates as DT  # noqa: E402
import findings as F  # noqa: E402

FIX = os.path.join(ROOT, "tests", "fixtures", "state")
D = dt.date(2026, 12, 10)
CITING = "urn:nir:stato:decreto:2010-09-10;249"
CITED = "urn:nir:stato:legge:1997-12-27;449"
S038089 = {"citing_urn": CITING, "citing_article": "15", "target_urn": CITED, "target_article": "51", "comma": "6",
           "words": "comma 6, della legge 27 dicembre 1997, n. 449"}


@pytest.fixture
def site(tmp_path, monkeypatch):
    for name in os.listdir(FIX):
        if name.endswith(".json"):
            shutil.copy(os.path.join(FIX, name), tmp_path / name)
        else:
            with gzip.open(os.path.join(FIX, name)) as i:
                (tmp_path / name[:-3]).write_bytes(i.read())
    monkeypatch.setattr(DT, "RAW", str(tmp_path))
    return DT.Site(offline=True)


def test_a_page_states_its_window(site):
    p = site.read(CITING, "15", D, "t")
    assert (p["state"], p["from"], p["to"]) == ("printed", "2013-07-19", None)
    p = site.read(CITED, "51", dt.date(2011, 1, 28), "t")
    assert (p["state"], p["from"], p["to"]) == ("printed", "2007-01-01", "2011-01-28")


def test_a_repealed_comma_carries_its_note_and_its_neighbours_dont(site):
    today = site.read(CITED, "51", D, "t")
    assert today["state"] == "printed"  # the article stands; one comma of it is a stub
    assert DT.comma_state(today, "6")[0] == "marker"
    assert "L. 30 DICEMBRE 2010, N. 240" in DT.comma_state(today, "6")[1]
    assert DT.comma_state(today, "5")[0] != "marker"
    before = site.read(CITED, "51", dt.date(2011, 1, 28), "t")
    assert DT.comma_state(before, "6") == ("printed", None)


def test_a_comma_number_quoted_in_the_notes_is_not_the_articles(site):
    # art. 2 of l. 349/1989 has one comma; its notes quote a text that opens "2."
    p = site.read("urn:nir:stato:legge:1989-10-10;349", "2", D, "t")
    assert (p["state"], p["from"]) == ("printed", "1989-11-09")
    assert DT.comma_state(p, "2")[0] == "absent"


def test_another_article_at_the_urn_is_not_read_as_the_one_asked_for(site):
    p = site.read("urn:nir:stato:regio.decreto:1908-02-06;150", "27", D, "t")
    assert p["state"] == "other_article"


def test_the_walk_back_stops_at_the_first_version_that_prints_the_comma(site):
    start = site.read(CITED, "51", D, "t")
    found, pages = DT.walk_back(site, CITED, "51", start, lambda p: DT.comma_state(p, "6")[0] in DT.PRINTED)
    assert found["to"] == "2011-01-28"
    assert [p["from"] for p in pages[-2:]] == ["2011-01-29", found["from"]]


def test_the_two_days_of_S038089_disagree(site):
    # timing says "broken later": the repealing act (2010-12-30) is younger than the citing act (2010-09-10).
    # But art. 15 took effect on 2011-02-15, after comma 6 ended on 2011-01-29.
    got = DT.date_of(S038089, site, D)
    assert (got["text_from"], got["words_from"], got["target_ended"]) == ("2013-07-19", "2011-02-15", "2011-01-29")
    assert (got["timing_text"], got["timing_words"], got["undated"]) == ("born broken", "born broken", None)


def test_an_undecided_reference_keeps_its_reason_and_no_date(site):
    ref = dict(S038089, citing_urn="urn:nir:stato:regio.decreto:1908-02-06;150", citing_article="27")
    got = DT.date_of(ref, site, D)
    assert got["undated"] == "citing article not served at its URN"
    assert not any(got[c] for c in ("text_from", "words_from", "target_ended", "timing_text", "timing_words"))


def test_the_readings_alone_give_the_same_dates(site):
    got = DT.date_of(S038089, site, D)
    pages = {u: dict({f: p[f] for f in DT.PAGE_FIELDS}, _text="", _html="") for u, p in site.pages.items()}
    assert DT.date_of(S038089, DT.Readings(pages, site.log), D) == got


def test_the_key_numbers_a_reference_only_when_it_stands_twice():
    row = {"tier": "fault", "result": "comma-repealed", "citing": "legge:2000-01-01;1", "article": "Art. 3-bis.",
           "comma": "2.", "target": "legge:1990-01-01;9", "d": "[4, 2, 0, 0]", "target_comma": "[1, 1]"}
    other = dict(row, target_comma="[2, 1]")
    keys = F.dates_keys([row, other, dict(row, tier="cured"), row, dict(row, d="")])
    base = "legge:2000-01-01;1~art3bis|2.|legge:1990-01-01;9~art4bis|1"
    assert keys == [base + "#1", "legge:2000-01-01;1~art3bis|2.|legge:1990-01-01;9~art4bis|2", None, base + "#2", None]


def test_every_committed_reading_replays():
    if not os.path.exists(F.DATES) or not os.path.exists(DT.PUBLISHED):
        pytest.skip("no readings")
    with open(F.DATES, encoding="utf-8") as f:
        doc = json.load(f)
    refs = dict(DT.references(DT.load_rows()))
    assert all(r["key"] in refs for r in doc["references"]), "a reading whose key is no longer in the findings"
    assert DT.replay(doc, refs) == []
