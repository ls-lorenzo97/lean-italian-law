"""tools/state/dates.py: reading Normattiva's article pages for the dates of a reference, and the findings
the dates are joined to. The pages under tests/fixtures/state/ are named as the reader's cache names them:
the eight the reader read for S038089 and for one reference whose citing article Normattiva doesn't serve,
art. 2 of l. 349/1989 on D, the two repeal notes that say a later act confirmed the repeal (art. 6 of
l. 93/1983, art. 3 of l. 537/1993), art. 52 of l. 622/1959 on D and the version before, and every page
the reader reads for S031372 and S039680."""
import csv
import datetime as dt
import gzip
import http.client
import itertools
import json
import os
import re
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
           "words": "comma 6, della legge 27 dicembre 1997, n. 449", "citing_part": None, "target_part": 0}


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


def test_a_repeal_the_note_says_a_later_act_confirmed_is_a_repeal(site):
    p = site.read("urn:nir:stato:legge:1983-03-29;93", "6", D, "t")
    assert p["state"] == "marker"
    assert p["marker"] == "IL D. LGS. 30 MARZO 2001, N. 165 HA CONFERMATO L'ABROGAZIONE DEL PRESENTE ARTICOLO"
    p = site.read("urn:nir:stato:legge:1993-12-24;537", "3", D, "t")
    assert [DT.comma_state(p, c)[0] for c in ("4", "5", "6", "7")] == ["printed", "marker", "marker", "printed"]
    assert "HA CONFERMATO L'ABROGAZIONE DEL PRESENTE COMMA" in DT.comma_state(p, "5")[1]


def test_an_article_whose_every_comma_carries_a_note_outside_the_brackets_is_repealed(site):
    p = site.read("urn:nir:stato:legge:1959-07-24;622", "52", D, "t")
    assert p["state"] == "marker" and "D.LGS. 13 DICEMBRE 2010, N. 212" in p["marker"]
    p = site.read("urn:nir:stato:legge:1959-07-24;622", "52", dt.date(2010, 12, 15), "t")
    assert (p["state"], p["to"]) == ("printed", "2010-12-15")


def test_the_words_are_the_reference_without_the_brackets_a_later_act_put_round_it(site):
    # S031372: on D the comma reads "fermo quanto previsto ((dall'articolo 10, comma 2))"; the words stand
    # since the act took effect, though the rest of the comma changed in 2004.
    context = ("L'Istituto provvede ai suoi compiti con: a) i redditi del suo patrimonio, fermo quanto previsto "
               "dall'articolo 10, comma 2; b) i contributi ordinari dello Stato, destinati alle finalita' "
               "istituzionali della Fondazione, stanziati con determin")
    words = DT.words_of(context, "10")
    assert words == "patrimonio, fermo quanto previsto dall'articolo 10, comma 2"
    assert DT.norm_words("((dall'articolo 10, comma 2))") == DT.norm_words("dall'articolo 10, comma 2")
    act = "urn:nir:stato:decreto.legislativo:1998-01-29;20"
    got = DT.date_of({"citing_urn": act, "citing_article": "8", "target_urn": act, "target_article": "10",
                      "comma": "2", "words": words, "citing_part": None, "target_part": 0}, site, D)
    assert (got["text_from"], got["words_from"], got["target_ended"]) == ("2004-02-24", "1998-02-27", "2004-02-24")
    assert (got["timing_text"], got["timing_words"]) == ("same day", "broken later")


def test_a_comma_one_version_leaves_out_between_two_that_print_it_is_the_sources_gap(site):
    # S039680: comma 25-bis is printed in the versions on either side of 2017-02-23, not in that one.
    context = ("nzioni di valutazione degli esiti delle prestazioni assistenziali e delle procedure "
               "medico-chirurgiche nell'ambito del Servizio sanitario nazionale, di cui all'articolo 15, comma "
               "25-bis, del decreto-legge 6 luglio 2012, n. 95, convertito, c")
    got = DT.date_of({"citing_urn": "urn:nir:stato:decreto:2016-12-07;262", "citing_article": "2",
                      "target_urn": "urn:nir:stato:decreto.legge:2012-07-06;95", "target_article": "15",
                      "comma": "25-bis", "words": DT.words_of(context, "15"), "citing_part": None,
                      "target_part": 0}, site, D)
    assert (got["text_from"], got["words_from"], got["target_ended"]) == ("2017-02-23", "2017-02-23", "2022-03-01")
    assert (got["timing_text"], got["timing_words"]) == (None, None)
    assert got["undated"] == "cited comma missing from Normattiva's version of that day only"


def test_the_model_and_the_published_file_give_the_same_words():
    # refs.py keeps 160 characters before the reference and 200 after, as the page has them; gen_lean.py
    # publishes them with the spaces collapsed and cut to 240
    model = ("della  presente legge.\n  Il Ministro per la marina mercantile, salvo quanto previsto\n"
             "dall'articolo 2 e dall'articolo 6 della presente legge, nonche'   dall'articolo 52 della legge\n"
             "24 luglio 1959, n. 622, puo' autorizzare la sostituzione delle navi; " + "x " * 120)
    published = re.sub(r"\s+", " ", model)[:240]
    assert DT.words_of(model, "52") == DT.words_of(published, "52")
    assert DT.words_of(model, "52") == ("della presente legge, nonche' dall'articolo 52 della legge 24 luglio 1959, "
                                        "n. 622, puo' autorizzare la sostituzione delle")


def test_the_dates_join_the_findings_by_their_key_whatever_their_tier():
    row = {"key": "legge:2000-01-01;1~art3-bis~com2->legge:1990-01-01;9~art4-bis~com1#2", "tier": "fault",
           "result": "comma-repealed", "citing": "legge:2000-01-01;1", "article": "Art. 3-bis.", "comma": "2.",
           "target": "legge:1990-01-01;9", "d": "[4, 2, 0, 0]", "target_comma": "[1, 1]", "context": ""}
    got = DT.references([row, dict(row, key="a", tier="cured"), dict(row, key="b", d=""),
                         dict(row, key="c", d="[4, 0, 1, 0]"), dict(row, key="d", result="act-lapsed")])
    # the tier says whether a reference counts as a fault, not when the text it names ended (#9)
    assert [(k, r["citing_article"], r["target_article"], r["comma"]) for k, r in got] == [
        (row["key"], "3bis", "4bis", "1"), ("a", "3bis", "4bis", "1")]


def test_only_a_fault_is_to_read(tmp_path, monkeypatch, capsys):
    # pages are asked for the faults only: a reference reported apart keeps the reading it has, and none is made
    for name in ("DATES", "DATES_PAGES"):
        monkeypatch.setattr(F, name, str(tmp_path / name))
    rows = [dict(ROW, key=t, tier=t, target_part="0") for t in ("fault", "cured", "spent", "expired", "probable", "unconfirmed")]
    monkeypatch.setattr(DT, "load_rows", lambda: rows)
    monkeypatch.setattr(sys, "argv", ["dates.py", "--list", "--on", D.isoformat()])
    DT.main()
    assert capsys.readouterr().out.splitlines() == ["0 references read, 1 to read (1 would ask pages), D " + D.isoformat(), "fault"]


def test_every_committed_reading_replays():
    if not os.path.exists(F.DATES) or not os.path.exists(DT.PUBLISHED):
        pytest.skip("no readings")
    doc, rows = DT.load(), DT.load_rows()
    refs = dict(DT.references(rows))
    assert {r["key"] for r in doc["references"]} <= {r["key"] for r in rows}, "a reading in no row of the findings"
    assert any(r["key"] in refs for r in doc["references"])
    assert DT.replay(doc, refs) == []


def test_the_published_file_carries_the_dates_of_the_readings_after_timing():
    if not os.path.exists(F.DATES) or not os.path.exists(DT.PUBLISHED):
        pytest.skip("no readings")
    with open(DT.PUBLISHED, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    cols = list(rows[0])
    after = cols.index("timing") + 1
    assert tuple(cols[after:after + len(F.DATE_COLUMNS)]) == F.DATE_COLUMNS
    want = [dict(r) for r in rows]
    F.join_dates(want, F.load_dates())
    assert [[r[c] for c in F.DATE_COLUMNS] for r in rows] == [[w[c] or "" for c in F.DATE_COLUMNS] for w in want]
    assert any(r["target_ended"] for r in rows) and any(r["undated"] == "not read" for r in rows)


def test_a_reading_in_no_row_of_the_findings_is_counted_apart_listed_and_fails_the_replay(tmp_path, monkeypatch, capsys):
    if not os.path.exists(F.DATES) or not os.path.exists(DT.PUBLISHED):
        pytest.skip("no readings")
    for name in ("DATES", "DATES_PAGES"):
        shutil.copy(getattr(F, name), tmp_path / os.path.basename(getattr(F, name)))
        monkeypatch.setattr(F, name, str(tmp_path / os.path.basename(getattr(F, name))))
    before = [open(getattr(F, n), "rb").read() for n in ("DATES", "DATES_PAGES")]
    moved = [dict(r, key=r["key"].replace("->", "=>")) for r in DT.load_rows()]
    monkeypatch.setattr(DT, "load_rows", lambda: moved)
    n = len(DT.load()["references"])
    monkeypatch.setattr(sys, "argv", ["dates.py", "--replay"])
    with pytest.raises(SystemExit) as e:
        DT.main()
    out = capsys.readouterr().out.splitlines()
    assert e.value.code == 1
    assert out[0] == f"0 references replayed, 0 not dated now, {n} in no row of the findings, 0 differ"
    assert out[1] == "in no row of the findings: " + DT.load()["references"][0]["key"]
    monkeypatch.setattr(sys, "argv", ["dates.py", "--replay", "--write"])
    with pytest.raises(SystemExit) as e:
        DT.main()
    out = capsys.readouterr().out.splitlines()
    assert e.value.code == 1 and f"{n} in no row of the findings and kept" in out[0]
    assert "in no row of the findings: " + DT.load()["references"][0]["key"] in out[1:]
    assert [open(getattr(F, n), "rb").read() for n in ("DATES", "DATES_PAGES")] == before


def test_the_replay_reports_an_address_the_readings_never_asked(monkeypatch):
    if not os.path.exists(F.DATES) or not os.path.exists(DT.PUBLISHED):
        pytest.skip("no readings")
    designation = F._designation
    monkeypatch.setattr(F, "_designation", lambda d: str(int(d[0]) + 1) if designation(d) else designation(d))
    doc = DT.load()
    refs = dict(DT.references(DT.load_rows()))
    bad = DT.replay(doc, refs)
    assert bad and all(b[1] == "page" and b[3] == "not in the readings" for b in bad if b[1] == "page")
    assert {b[0] for b in bad if b[1] == "page"} == set(DT.redecide(doc, refs)[1])


def _asked(reads: list) -> list:
    return [(x["url"], x["why"]) for x in reads]


def test_the_replay_sees_a_reading_that_does_not_list_the_addresses_its_decision_asks():
    if not os.path.exists(F.DATES) or not os.path.exists(DT.PUBLISHED):
        pytest.skip("no readings")
    # the pages are common to the readings, so a page another reference asked answers this one too: before, the
    # replay did not see that a reading never asked an address its decision takes a fact from (#26)
    doc, refs = DT.load(), dict(DT.references(DT.load_rows()))
    with_pages = [r for r in doc["references"] if r["key"] in refs and r["reads"]]
    assert len(with_pages) > 100
    # fifty readings, however many the file comes to hold: forty across it, and ten that ask an address twice
    twice = [r for r in with_pages if len({x["url"] for x in r["reads"]}) < len(r["reads"])]
    for r in with_pages[::len(with_pages) // 40][:40] + twice[:10]:
        key, reads = r["key"], r["reads"]
        own = [p for p in doc["pages"] if p["url"] in {x["url"] for x in reads}]
        whole = ({"pages": own, "references": [r]}, [])

        def one(other):
            return {"pages": own, "references": [dict(r, reads=other)]}

        assert DT.replay(one(reads), refs) == [] and DT.redecide(one(reads), refs) == whole
        for i in range(len(reads)):
            # an address dropped is seen: as an address not listed, or as a fact the readings lack. --replay
            # --write lists it again from the common pages, or says the reading needs a page
            less = reads[:i] + reads[i + 1:]
            bad = DT.replay(one(less), refs)
            assert bad and {b[1] for b in bad} <= {"page", "reads"}, (key, reads[i]["url"])
            out, need = DT.redecide(one(less), refs)
            assert need == [key] or (_asked(out["references"][0]["reads"]) == _asked(reads)
                                     and DT.replay(out, refs) == [])
            # an address asked for another reason is seen where it stands, and --replay --write gives the
            # reading back with the facts the address gave: the decision finds a fact by its address
            other = reads[:i] + [dict(reads[i], why="for another reason")] + reads[i + 1:]
            assert DT.replay(one(other), refs) == [
                (key, "reads", (reads[i]["url"], "for another reason"), _asked(reads)[i])]
            assert DT.redecide(one(other), refs) == whole
            # an address listed once more with no fact, before or after: its facts stay with the address,
            # whichever of the two entries has them
            bare = dict(url=reads[i]["url"], why=reads[i]["why"])
            for again in (reads[:i] + [bare] + reads[i:], reads[:i + 1] + [bare] + reads[i + 1:]):
                assert [b[1] for b in DT.replay(one(again), refs)] == ["reads"]
                assert DT.redecide(one(again), refs) == whole
        for i in range(len(reads) - 1):
            # two addresses in the other order
            if _asked(reads)[i] != _asked(reads)[i + 1]:
                swapped = reads[:i] + [reads[i + 1], reads[i]] + reads[i + 2:]
                assert DT.replay(one(swapped), refs) == [(key, "reads", _asked(reads)[i + 1], _asked(reads)[i])]
                assert DT.redecide(one(swapped), refs) == whole
        # an address the decision does not ask is seen as well, and --replay --write takes it away
        more = reads + [dict(url=reads[0]["url"], why="asked for nothing")]
        assert DT.replay(one(more), refs) == [(key, "reads", (reads[0]["url"], "asked for nothing"), None)]
        assert DT.redecide(one(more), refs) == whole


def test_the_replay_reports_a_fact_the_readings_lack():
    if not os.path.exists(F.DATES) or not os.path.exists(DT.PUBLISHED):
        pytest.skip("no readings")
    doc, refs = DT.load(), dict(DT.references(DT.load_rows()))
    r = next(r for r in doc["references"] if r["key"] in refs and r["words_from"])
    one = {"pages": doc["pages"], "references": [dict(r, reads=[{k: v for k, v in x.items() if k != "words"}
                                                                for x in r["reads"]])]}
    assert DT.replay(one, refs) == [(r["key"], "page", None, "not in the readings")]
    assert DT.redecide(one, refs)[1] == [r["key"]]


@pytest.mark.parametrize("error", [KeyError("comma"), StopIteration()])
def test_a_mistake_in_the_decision_is_not_taken_for_a_page_the_readings_lack(monkeypatch, error):
    # replay and redecide report an address or a fact the readings lack. Before, they caught KeyError and
    # StopIteration around the whole decision, and a mistake in date_of that raised one was reported the same (#26)
    def broken(ref):
        raise error
    monkeypatch.setattr(DT, "unasked", broken)
    doc = {"pages": [], "references": [{"key": "k", "D": D.isoformat(), "words": REF["words"], "reads": []}]}
    for decide in (DT.replay, DT.redecide):
        with pytest.raises(type(error)):
            decide(doc, {"k": REF})


@pytest.mark.parametrize("label, article", [
    ("Art. 3.", "3"), ("Art. 3", "3"), ("Articolo 3", "3"), ("Art. 3-bis.", "3bis"), ("Art. 3 bis", "3bis"),
    ("Articolo 3-quater", "3quater"), ("Articolo unico.", "1"), ("ARTICOLO UNICO", "1"),
    # no form in the URN: a dot, and (#26) anything after the Latin word. "Art. 1 bis 5" is not art. 1-bis
    ("Art. 14.1.", ""), ("Art. 54-bis.1.", ""), ("Art. 473-bis.43", ""), ("Art. 1.2", ""),
    ("Art. 1 bis 5", ""), ("Art. 1 bis 1.1", ""), ("Art. 71 octies decies", ""), ("Art. 9-vicies-bis.", ""),
    ("Art. 3 - Finalita'", ""), ("17 ter", ""), ("", ""), (None, ""),
    # a parenthesis after the article is a note or a rubric, and the article is the one before it
    ("Art. 6-ter (2)", "6ter"), ("ARTICOLO 4 (3)", "4"), ("Art. 3. (Finalita')", "3")])
def test_the_article_of_a_label_as_the_urn_writes_it(label, article):
    assert F._article(label) == article


def test_the_replay_sees_a_change_of_the_words(monkeypatch):
    if not os.path.exists(F.DATES) or not os.path.exists(DT.PUBLISHED):
        pytest.skip("no readings")
    monkeypatch.setattr(DT, "words_of", lambda context, number: "the same words for every reference")
    refs = dict(DT.references(DT.load_rows()))
    bad = DT.replay(DT.load(), refs)
    assert len({b[0] for b in bad if b[1] == "words"}) == sum(1 for r in DT.load()["references"] if r["key"] in refs)


def _html(article: str, body: str, start: str, end: str = None) -> bytes:
    to = f'<span id="artFine">{end}</span>' if end else ""
    return (f'<div class="bodyTesto"><h2 class="article-num-akn" id="art_{article}">Art. {article}</h2>{body}'
            f'</div><div class="d-flex justify-content-between"></div><span id="artInizio">{start}</span>{to}').encode()


def _put(site, urn, article, when, body, start, end=None):
    url = DT.BASE + urn + "~art" + article + "!vig=" + when.isoformat()
    site.pages[url] = dict(DT.read_page(_html(article, body, start, end), article), url=url, asked=when.isoformat(),
                           status=200, sha256="", read_on="2026-12-16")


def _page(body: str) -> dict:
    return {"state": "printed", "marker": None, "_html": body, "_text": DT._plain(body)}


def test_a_number_in_the_text_is_not_a_comma():
    # the example in the review of 00ce62b: "n. 6." and "comma 5." start no comma
    p = _page('<span class="comma-num-akn">1. </span>Si applica la legge 4 maggio 1990, n. 6. Restano ferme le '
              'altre norme. <span class="comma-num-akn">2. </span>Si veda il comma 5. Altro testo.')
    assert [DT.comma_state(p, c)[0] for c in ("5", "6", "7", "2")] == ["absent", "absent", "absent", "printed"]
    # a comma the markup misses still counts where a comma starts: after a line break, or inside "((...))"
    p = _page('<span class="comma-num-akn">1. </span>Testo. <br>\n 25-bis. Altro testo. ((3. Inserito.))')
    assert [DT.comma_state(p, c)[0] for c in ("25-bis", "3")] == ["printed", "printed"]
    assert DT.comma_state(_page("Testo senza numeri, dell'articolo 2. Nel caso"), "2")[0] == "unlocated"


CU, TU = "urn:nir:stato:legge:2000-01-01;1", "urn:nir:stato:legge:1990-01-01;9"
REF = {"citing_urn": CU, "citing_article": "3", "target_urn": TU, "target_article": "4", "comma": "2",
       "words": "l'articolo 4, comma 2, della legge 1 gennaio 1990, n. 9", "citing_part": None, "target_part": 0}


def _citing(site, words=True):
    text = "Si applica l'articolo 4, comma 2, della legge 1 gennaio 1990, n. 9." if words else "Altro testo."
    _put(site, CU, "3", D, text, "01-01-2005")
    _put(site, CU, "3", dt.date(2004, 12, 31), "Testo di prima.", "01-01-2000", "31-12-2004")


def test_a_comma_in_a_version_that_numbers_no_comma_is_not_dated(tmp_path, monkeypatch):
    monkeypatch.setattr(DT, "RAW", str(tmp_path))
    site = DT.Site(offline=True)
    _citing(site)
    _put(site, TU, "4", D, "((ARTICOLO ABROGATO DALLA L. 1 GENNAIO 2010, N. 1))", "01-01-2010")
    _put(site, TU, "4", dt.date(2009, 12, 31), "Primo testo. 2. Secondo testo.", "01-01-1990", "31-12-2009")
    got = DT.date_of(REF, site, D)
    assert got["undated"] == DT.UNLOCATED
    assert not any(got[c] for c in ("text_from", "words_from", "target_ended", "timing_text", "timing_words"))


def test_a_version_with_the_words_that_states_no_first_day_keeps_its_reason(tmp_path, monkeypatch):
    monkeypatch.setattr(DT, "RAW", str(tmp_path))
    site = DT.Site(offline=True)
    text = "Si applica l'articolo 4, comma 2, della legge 1 gennaio 1990, n. 9."
    _put(site, CU, "3", D, text, "01-01-2005")
    url = DT.BASE + CU + "~art3!vig=2004-12-31"
    page = _html("3", text, "", "31-12-2004").replace(b'<span id="artInizio"></span>', b"")
    site.pages[url] = dict(DT.read_page(page, "3"), url=url, asked="2004-12-31", status=200, sha256="",
                           read_on="2026-12-16")
    assert site.pages[url]["from"] is None
    _put(site, TU, "4", D, "((ARTICOLO ABROGATO DALLA L. 1 GENNAIO 2010, N. 1))", "01-01-2010")
    _put(site, TU, "4", dt.date(2009, 12, 31), '<span class="comma-num-akn">2. </span>Secondo testo.',
         "01-01-1990", "31-12-2009")
    got = DT.date_of(REF, site, D)
    assert (got["text_from"], got["target_ended"], got["timing_text"]) == ("2005-01-01", "2010-01-01", "broken later")
    assert (got["words_from"], got["timing_words"]) == (None, None)
    assert got["undated"] == "a version with the words states no first day"


@pytest.mark.parametrize("shown, reason", [("4", "cited article shown in the original text only, not on D"),
                                           ("5", "cited article shown neither on D nor in the original text")])
def test_the_original_text_decides_the_reason_by_what_it_shows(tmp_path, monkeypatch, shown, reason):
    monkeypatch.setattr(DT, "RAW", str(tmp_path))
    site = DT.Site(offline=True)
    _citing(site)
    url = DT.BASE + TU + "~art4!vig=" + D.isoformat()
    site.pages[url] = dict(DT.read_page(_html("5", "Altro articolo.", "01-01-1990"), "4"), url=url,
                           asked=D.isoformat(), status=200, sha256="", read_on="2026-12-16")
    url = DT.BASE + TU + "~art4@originale"
    site.pages[url] = dict(DT.read_page(_html(shown, "Testo originale.", "01-01-1990"), "4"), url=url,
                           asked="originale", status=200, sha256="", read_on="2026-12-16")
    got = DT.date_of(REF, site, D)
    assert got["undated"] == reason
    assert not any(got[c] for c in ("text_from", "words_from", "target_ended", "timing_text", "timing_words"))


def test_no_date_where_the_words_are_not_found(tmp_path, monkeypatch):
    monkeypatch.setattr(DT, "RAW", str(tmp_path))
    site = DT.Site(offline=True)
    _citing(site, words=False)
    got = DT.date_of(REF, site, D)
    assert got["undated"] == "words not found in the citing article on D"
    assert not any(got[c] for c in ("text_from", "words_from", "target_ended", "timing_text", "timing_words"))


def test_an_article_of_an_annexed_text_is_not_asked_at_the_acts_own_address(tmp_path, monkeypatch):
    monkeypatch.setattr(DT, "RAW", str(tmp_path))
    site = DT.Site(offline=True)  # offline with no page: any request would raise
    assert DT.date_of(dict(REF, citing_part=3), site, D)["undated"] == "citing article in an annexed text, not read"
    assert DT.date_of(dict(REF, target_part=2), site, D)["undated"] == "cited article in an annexed text, not read"
    assert site.log == []
    row = {"key": "d.p.r:1967-02-25;905~ann3~art4->legge:1990-01-01;9~art4", "tier": "fault",
           "result": "article-repealed", "citing": "d.p.r:1967-02-25;905", "article": "Art. 4.", "comma": "",
           "target": "legge:1990-01-01;9", "d": "[4, 0, 0, 0]", "target_comma": "", "context": ""}
    assert DT.references([row])[0][1]["citing_part"] == 3


def test_the_annexed_text_of_the_cited_article_in_the_key_is_not_taken_for_the_citing_one():
    row = {"key": "legge:2000-01-01;1~art3->legge:1990-01-01;9~ann2~art4", "tier": "fault",
           "result": "article-repealed", "citing": "legge:2000-01-01;1", "article": "Art. 3.", "comma": "",
           "target": "legge:1990-01-01;9", "target_part": "2", "d": "[4, 0, 0, 0]", "target_comma": "", "context": ""}
    assert DT.references([row])[0][1]["citing_part"] is None
    both = dict(row, key="legge:2000-01-01;1~ann3~art3->legge:1990-01-01;9~ann2~art4")
    assert DT.references([both])[0][1]["citing_part"] == 3


ROW = {"key": "legge:2000-01-01;1~art3->legge:1990-01-01;9~art4", "tier": "fault", "result": "article-repealed",
       "citing": "legge:2000-01-01;1", "article": "Art. 3.", "comma": "", "target": "legge:1990-01-01;9",
       "unplaced": "", "d": "[4, 0, 0, 0]", "target_comma": "", "context": ""}


@pytest.mark.parametrize("column, part", [
    # the model's findings carry a number or nothing, the published file its text: "0" there is the act's own
    # articles, and is not to be taken for a text annexed because it is not empty
    (0, 0), (2, 2), (None, None), ("0", 0), ("2", 2), ("", None)])
def test_the_reference_takes_the_text_of_the_cited_article_from_the_findings(column, part):
    got = DT.references([dict(ROW, target_part=column)])[0][1]
    assert got["target_part"] == part and type(got["target_part"]) is type(part)
    assert got["citing_part"] is None


def test_an_article_no_text_of_the_act_has_is_asked_at_the_acts_own_address():
    # the tools found the article in none of the act's texts ("missing"), so no article of that number they know can
    # answer in its place, and the act's own address is the only one that could show it. The result does not matter:
    # an act repealed in full is asked as one that never had the article (#30)
    for result, nothing in itertools.product(("article-missing", "act-repealed"), (None, "")):
        def ref(**over):
            return DT.references([dict(ROW, result=result, target_part=nothing, **over)])[0][1]
        assert (ref(unplaced="missing")["target_part"], DT.unasked(ref(unplaced="missing"))) == (0, None)
        for why in ("ambiguous", "annexed", "unknown", "no articles"):
            assert (ref(unplaced=why)["target_part"], ref(unplaced=why)["unplaced"]) == (None, why)
    assert DT.references([dict(ROW, result="article-missing", target_part="2", unplaced="")])[0][1]["target_part"] == 2


def test_the_published_rows_say_why_their_article_is_in_no_text():
    if not os.path.exists(DT.PUBLISHED):
        pytest.skip("no findings")
    want = {  # the decree and the regulation annexed to it have an art. 2
            "legge:1997-12-27;453~art10~com9->regio.decreto:1933-02-06;391~art2": "ambiguous",
            # "art. 83 del regolamento ... approvato con regio decreto-legge ... n. 405", which only the original text has
            "legge:1957-07-30;673~artunico->regio.decreto.legge:1925-04-07;405~art83": "annexed",
            # a law of one article that converted a decree-law: the article is most likely the decree's
            "legge:1960-07-21;739~art16->legge:1928-07-05;1760~art9": "unknown",
            # the law has six articles and nothing annexed
            "decreto.legislativo:1948-01-05;38~art2->legge:1942-06-27;851~art197": "missing"}
    assert {r["key"]: r["unplaced"] for r in DT.load_rows() if r["key"] in want} == want


@pytest.mark.parametrize("run", [["--replay"], ["--replay", "--write"], ["--list"], ["--all"], ["--sample", "1"]])
def test_findings_that_do_not_say_the_text_of_the_cited_article_stop_every_run(tmp_path, monkeypatch, run):
    # a findings file made before #14 has no target_part. Read as "placed in no text", every row of it would get
    # that reason with no request, and --all would write it for every reference
    for name in ("DATES", "DATES_PAGES"):
        monkeypatch.setattr(F, name, str(tmp_path / os.path.basename(getattr(F, name))))
    monkeypatch.setattr(DT, "Site", None)
    monkeypatch.setattr(sys, "argv", ["dates.py", *run])
    # nor has one made before #30 the reason why an article is in no text
    whole = dict(ROW, target_part="0")
    for lacks in ("target_part", "unplaced"):
        old = {k: v for k, v in whole.items() if k != lacks}
        monkeypatch.setattr(DT, "load_rows", lambda old=old: [whole, old])
        with pytest.raises(SystemExit, match="do not say in which text of the cited act the cited article stands") as e:
            DT.main()
        # the way out names the tools that make the findings again, the one that writes the published file too
        assert all("tools/state/" + t in str(e.value) for t in ("refs.py", "findings.py", "gen_lean.py"))
    assert os.listdir(tmp_path) == []


@pytest.mark.parametrize("text", ["citing_part", "target_part"])
def test_a_reference_that_does_not_say_the_text_of_an_article_is_a_mistake_and_not_a_page_to_read(text):
    # the reference says the text of both articles. One that lacks either is not an article placed in no text, and
    # in a replay it is not a page the readings lack: both would hide the mistake of the caller
    ref = {k: v for k, v in REF.items() if k != text}
    with pytest.raises(ValueError, match="the reference does not say its " + text):
        DT.date_of(ref, DT.Readings({}, []), D)
    doc = {"pages": [], "references": [{"key": "k", "D": D.isoformat(), "words": REF["words"], "reads": []}]}
    for decide in (DT.replay, DT.redecide):
        with pytest.raises(ValueError, match=text):
            decide(doc, {"k": ref})


def test_a_cited_article_the_tools_placed_in_no_text_is_not_asked_at_the_acts_own_address(tmp_path, monkeypatch):
    # the row names an article and the tools found it in none of the act's texts, or stopped at the status of the
    # act and chose none: "art. 2 del regolamento approvato con regio decreto ..." may be art. 2 of the decree or
    # of the regulation annexed to it, and the decree's own address can answer with the wrong one
    monkeypatch.setattr(DT, "RAW", str(tmp_path))
    site = DT.Site(offline=True)  # offline with no page: any request would raise
    for why, said in {"ambiguous": "cited article in more than one text of its act, not read",
                      "annexed": "cited article in an annexed text of the original act, not read",
                      "unknown": "cited article taken for one of a text the tools lack or could not read, not read",
                      "no articles": "cited act of which the tools have no article, not read"}.items():
        got = DT.date_of(dict(REF, target_part=None, unplaced=why), site, D)
        assert got["undated"] == said and site.log == []
        assert not any(got[c] for c in ("text_from", "words_from", "target_ended", "timing_text", "timing_words"))
        # the citing article in an annexed text is said first, as before
        assert DT.date_of(dict(REF, citing_part=3, target_part=None, unplaced=why), site, D)["undated"] == (
            "citing article in an annexed text, not read")
    # a reference that gives no reason, or one the reader does not know, is the caller's mistake
    for ref in (dict(REF, target_part=None), dict(REF, target_part=None, unplaced=None), dict(REF, target_part=None, unplaced="x")):
        with pytest.raises(ValueError, match="does not say why its cited article is in no text"):
            DT.date_of(ref, site, D)
    # an article of the act's own text is asked at the act's own address, once the citing page is read
    _citing(site)
    with pytest.raises(DT.Refused, match=re.escape("offline and not kept: " + DT.BASE + TU + "~art4!vig=2026-12-10")):
        DT.date_of(dict(REF, target_part=0), site, D)
    assert [x["why"] for x in site.log] == ["citing on D", "citing, walking back for the words"]


def test_replay_write_leaves_the_readings_as_they_are_and_decides_a_changed_reference_again(tmp_path, monkeypatch):
    if not os.path.exists(F.DATES) or not os.path.exists(DT.PUBLISHED):
        pytest.skip("no readings")
    for name in ("DATES", "DATES_PAGES"):
        shutil.copy(getattr(F, name), tmp_path / os.path.basename(getattr(F, name)))
        monkeypatch.setattr(F, name, str(tmp_path / os.path.basename(getattr(F, name))))
    before = [open(getattr(F, n), "rb").read() for n in ("DATES", "DATES_PAGES")]
    refs = dict(DT.references(DT.load_rows()))
    doc, need = DT.redecide(DT.load(), refs)
    DT.save(doc)
    assert need == [] and [open(getattr(F, n), "rb").read() for n in ("DATES", "DATES_PAGES")] == before
    # a row whose cited article the findings now place in an annexed text is decided again with no page read
    key = next(r["key"] for r in doc["references"] if r["key"] in refs and r["target_ended"])
    refs[key] = dict(refs[key], target_part=2)
    doc, need = DT.redecide(DT.load(), refs)
    got = next(r for r in doc["references"] if r["key"] == key)
    assert need == [] and (got["undated"], got["reads"]) == ("cited article in an annexed text, not read", [])
    assert DT.replay(doc, refs) == []


def test_a_reading_whose_row_leaves_the_dated_rows_is_passed_over_and_kept_and_decided_when_it_comes_back(
        tmp_path, monkeypatch, capsys):
    if not os.path.exists(F.DATES) or not os.path.exists(DT.PUBLISHED):
        pytest.skip("no readings")
    for name in ("DATES", "DATES_PAGES"):
        shutil.copy(getattr(F, name), tmp_path / os.path.basename(getattr(F, name)))
        monkeypatch.setattr(F, name, str(tmp_path / os.path.basename(getattr(F, name))))

    def files():
        return [open(getattr(F, n), "rb").read() for n in ("DATES", "DATES_PAGES")]
    before, doc, rows = files(), DT.load(), DT.load_rows()
    stored = {r["key"] for r in doc["references"]}
    key = next(k for k, _ in DT.references(rows) if k in stored)
    pages = {x["url"] for r in doc["references"] if r["key"] == key for x in r["reads"]}
    left = [dict(r, result="act-lapsed") if r["key"] == key else r for r in rows]
    apart = [dict(r, tier="expired") if r["key"] == key else r for r in rows]  # another tier: still decided (#9)
    for now, decided in ((left, False), (apart, True), (rows, True)):
        refs = dict(DT.references(now))
        assert (key in refs) == decided and DT.replay(doc, refs) == []
        out, need = DT.redecide(doc, refs)
        DT.save(out)
        assert need == [] and files() == before
        assert pages <= {p["url"] for p in out["pages"]}
    monkeypatch.setattr(DT, "load_rows", lambda: left)
    monkeypatch.setattr(sys, "argv", ["dates.py", "--replay"])
    with pytest.raises(SystemExit) as e:
        DT.main()
    passed = len(stored - set(dict(DT.references(left))))
    assert e.value.code == 0 and passed >= 1
    assert capsys.readouterr().out == (f"{len(doc['references']) - passed} references replayed, "
                                       f"{passed} not dated now, 0 differ\n")


def test_the_notes_with_a_hyphen_and_the_end_of_a_comma_note():
    assert re.match(DT._CONFIRMED, "IL DECRETO-LEGGE 1 GENNAIO 2000, N. 1 HA CONFERMATO L'ABROGAZIONE DEL PRESENTE ")
    note = re.search(DT._COMMA_NOTE, "COMMA ABROGATO DALLA L. 23 DICEMBRE 1975, N. 720. TABELLA A").group()
    assert note == "COMMA ABROGATO DALLA L. 23 DICEMBRE 1975, N. 720"


def test_a_broken_answer_stops_the_run_as_a_refusal(tmp_path, monkeypatch):
    monkeypatch.setattr(DT, "RAW", str(tmp_path))
    monkeypatch.setattr(DT, "GAP", 0)
    for e in (http.client.IncompleteRead(b""), http.client.BadStatusLine("")):
        def fail(*a, e=e, **k):
            raise e
        monkeypatch.setattr(DT.urllib.request, "urlopen", fail)
        with pytest.raises(DT.Refused):
            DT.Site()._get(DT.BASE + "urn:nir:stato:legge:1990-01-01;9~art4!vig=2026-12-10")


def test_a_bare_run_reads_nothing(monkeypatch):
    if not os.path.exists(DT.PUBLISHED):
        pytest.skip("no findings")
    monkeypatch.setattr(sys, "argv", ["dates.py"])
    monkeypatch.setattr(DT, "Site", None)  # a run that went on would fail here, not read
    with pytest.raises(SystemExit, match="--sample N"):
        DT.main()


@pytest.mark.parametrize("run", [["--sample", "1"], ["--sample", "3"], ["--all"]])
def test_a_new_reading_asks_a_page_only_for_an_article_of_the_acts_own_text(tmp_path, monkeypatch, capsys, run):
    # references() takes the text of the cited article from the findings (#25), so a new reading is made again:
    # an article in an annexed text and one placed in no text get their reason with no request, and for an
    # article of the act's own text the reader goes on to its pages (the first is the citing article's)
    def row(n, part):
        return dict(ROW, key=f"legge:2000-01-01;{n}~art3->legge:1990-01-01;9" + ("~ann2" if part == "2" else "") + "~art4",
                    citing=f"legge:2000-01-01;{n}", target_part=part)
    rows = [row(1, "2"), dict(row(2, ""), unplaced="unknown"), row(3, "0")]
    for name in ("DATES", "DATES_PAGES"):
        monkeypatch.setattr(F, name, str(tmp_path / os.path.basename(getattr(F, name))))
    monkeypatch.setattr(DT, "RAW", str(tmp_path / "raw"))
    monkeypatch.setattr(DT, "load_rows", lambda: rows)
    monkeypatch.setenv("DATES_OFFLINE", "1")
    monkeypatch.setattr(sys, "argv", ["dates.py", *run, "--on", "2026-12-10"])
    with pytest.raises(SystemExit) as e:
        DT.main()
    assert str(e.value) == ("stopped after 0 requests: offline and not kept: " + DT.BASE
                            + "urn:nir:stato:legge:2000-01-01;3~art3!vig=2026-12-10")
    assert capsys.readouterr().out.splitlines()[0] == "0 references read, 3 to read (1 would ask pages), D 2026-12-10"
    got = {r["key"]: (r["undated"], r["reads"]) for r in DT.load()["references"]}
    # a sample is drawn from the references that would ask pages, so that N of them are read: the others wait for
    # --all, which writes their reason (#30)
    assert got == ({} if run[0] == "--sample" else {
        rows[0]["key"]: ("cited article in an annexed text, not read", []),
        rows[1]["key"]: ("cited article taken for one of a text the tools lack or could not read, not read", [])})
    assert DT.load()["pages"] == []


def test_a_sample_is_drawn_with_the_seed_from_the_references_that_would_ask_pages(tmp_path, monkeypatch, capsys):
    for name in ("DATES", "DATES_PAGES"):
        monkeypatch.setattr(F, name, str(tmp_path / name))
    rows = [dict(ROW, key=f"{n:02}", target_part="0" if n % 2 else "2") for n in range(60)]
    monkeypatch.setattr(DT, "load_rows", lambda: rows)

    def draw(*more):
        monkeypatch.setattr(sys, "argv", ["dates.py", "--list", "--sample", "8", "--on", D.isoformat(), *more])
        DT.main()
        head, *keys = capsys.readouterr().out.splitlines()
        assert head == "0 references read, 60 to read (30 would ask pages), D " + D.isoformat()
        assert len(keys) == 8 and keys == sorted(keys) and all(int(k) % 2 for k in keys)
        return keys
    assert draw() == draw() != draw("--seed", "1")


def _kept(raw, url: str, body: bytes) -> None:
    """A page in the reader's cache, as Site._get keeps one."""
    import hashlib
    import json
    os.makedirs(raw, exist_ok=True)
    k = os.path.join(raw, hashlib.sha256(url.encode()).hexdigest()[:32])
    with open(k + ".body", "wb") as f:
        f.write(body)
    with open(k + ".json", "w") as f:
        json.dump({"url": url, "status": 200, "retrieved": "2026-12-16T00:00:00+0000",
                   "fingerprint": "sha256:" + hashlib.sha256(body).hexdigest()}, f)


def test_a_reading_that_asked_no_page_is_read_when_its_reason_no_longer_holds(tmp_path, monkeypatch, capsys):
    # a reading with no page says why none was asked. When the findings place the article in the act's own text,
    # or the reader learns an address, the reason no longer holds: the reference is to read, and does not keep
    # for good the reason it had
    held = dict(ROW, key="legge:2000-01-01;1~art3->legge:1990-01-01;9~ann2~art4", target_part="2")
    freed = dict(ROW, key="legge:2000-01-01;2~art3->legge:1990-01-01;9~art4", citing="legge:2000-01-01;2", target_part="0",
                 context="Si applica l'articolo 4 della legge 1 gennaio 1990, n. 9.")
    for name in ("DATES", "DATES_PAGES"):
        monkeypatch.setattr(F, name, str(tmp_path / os.path.basename(getattr(F, name))))
    monkeypatch.setattr(DT, "RAW", str(tmp_path / "raw"))
    monkeypatch.setattr(DT, "load_rows", lambda: [held, freed])
    monkeypatch.setenv("DATES_OFFLINE", "1")
    none = dict.fromkeys(F.DATE_COLUMNS) | {"marker": None, "undated": "cited article in an annexed text, not read"}
    was = [dict(key=r["key"], D="2026-12-10", words=DT.words_of(r["context"], "4"), **none, reads=[]) for r in (held, freed)]
    DT.save({"pages": [], "references": was})
    monkeypatch.setattr(sys, "argv", ["dates.py", "--list"])
    DT.main()
    assert capsys.readouterr().out.splitlines() == ["2 references read, 1 to read (1 would ask pages), D 2026-12-10", freed["key"]]
    # refused at its first page, it keeps the reading it had
    monkeypatch.setattr(sys, "argv", ["dates.py", "--all"])
    with pytest.raises(SystemExit, match="stopped after 0 requests: offline and not kept: .*2000-01-01;2~art3!vig=2026-12-10"):
        DT.main()
    assert DT.load()["references"] == was
    # read, the new reading takes the place of the old one
    _kept(DT.RAW, DT.BASE + "urn:nir:stato:legge:2000-01-01;2~art3!vig=2026-12-10", _html("3", "Altro testo.", "01-01-2005"))
    DT.main()
    got = {r["key"]: (r["undated"], len(r["reads"])) for r in DT.load()["references"]}
    assert got == {held["key"]: ("cited article in an annexed text, not read", 0),
                   freed["key"]: ("words not found in the citing article on D", 1)}
    assert len(DT.load()["references"]) == 2 and len(DT.load()["pages"]) == 1
    capsys.readouterr()
    monkeypatch.setattr(sys, "argv", ["dates.py", "--list"])
    DT.main()
    assert capsys.readouterr().out.splitlines() == ["2 references read, 0 to read (0 would ask pages), D 2026-12-10"]


def test_no_committed_reading_asked_the_acts_own_address_for_an_article_placed_elsewhere():
    # every page the readings keep for a cited article is the page of an article of the act's own text
    if not os.path.exists(F.DATES) or not os.path.exists(DT.PUBLISHED):
        pytest.skip("no readings")
    refs = dict(DT.references(DT.load_rows()))
    seen = 0
    for r in DT.load()["references"]:
        if r["key"] not in refs:
            continue
        ref = refs[r["key"]]
        cited = [x for x in r["reads"] if x["url"].startswith(DT.BASE + ref["target_urn"] + "~art") and "cited" in x["why"]]
        if ref["target_part"] != 0 or ref["citing_part"]:
            assert r["reads"] == [] and "not read" in r["undated"], r["key"]
        seen += bool(cited)
    assert seen


def test_a_citing_article_with_a_dot_has_no_form_in_the_urn_and_is_not_dated():
    labels = {"Art. 38-bis.1.": "", "Art. 14.1.": "", "Art. 3.": "3", "Art. 3-bis.": "3bis", "Art. 1 bis.": "1bis",
              "Articolo unico": "1", "Art. 2043.": "2043"}
    assert {a: F._article(a) for a in labels} == labels
    row = {"tier": "fault", "result": "comma-repealed", "article": "Art. 14.1.", "d": [2, 0, 0, 0]}
    assert not F.dated(row) and F.dated(dict(row, article="Art. 14."))


def test_findings_take_the_dates_of_their_key_and_only_a_fault_without_one_is_not_read():
    base = {"tier": "fault", "result": "comma-repealed", "article": "Art. 3.", "d": [4, 0, 0, 0]}
    rows = [dict(base, key="a"), dict(base, key="b"), dict(base, key="c", tier="cured"), dict(base, key="d", d=None),
            dict(base, key="e", tier="expired"), dict(base, key="f", tier="expired"),
            dict(base, key="g", result="act-lapsed")]
    dates = {k: dict.fromkeys(F.DATE_COLUMNS) | {"text_from": "1999-01-01", "target_ended": "2001-01-01"} for k in "acdeg"}
    F.join_dates(rows, dates)
    # c and e are reported apart: a reading made while they were faults still says when the text they name ended
    assert [(r["target_ended"], r["undated"]) for r in rows] == [
        ("2001-01-01", None), (None, "not read"), ("2001-01-01", None), (None, None), ("2001-01-01", None), (None, None),
        (None, None)]
    # d and g take no dates now, whatever a reading says
    assert [r["key"] for r in rows if r["text_from"]] == ["a", "c", "e"]


def test_the_findings_are_timed_by_the_day_a_reading_gives(tmp_path):
    # run() gives timing the day of the finding's own reading, in every tier: S030205 of #9 is expired today
    import types
    act = lambda date, status: types.SimpleNamespace(date=date, status=status, title="", note="")  # noqa: E731
    ix = {"acts": {"decreto.legge:1996-10-01;510": act("1996-10-01", "live"), "legge:1986-03-01;64": act("1986-03-01", "repealed"),
                   "decreto.legge:2012-06-22;83": act("2012-06-22", "live")},
          "by_dn": {}, "by_kyn": {("decreto.legge", "2012", "83"): ["decreto.legge:2012-06-22;83"]}}
    f = {"citing": "decreto.legge:1996-10-01;510", "part": 0, "article": "Art. 4.", "comma": "12.",
         "target": "legge:1986-03-01;64", "target_part": 0, "d": [7, 0, 0, 0], "target_comma": None, "result": "act-repealed",
         "detail": "PROVVEDIMENTO ABROGATO DAL D.L. 22 GIUGNO 2012, N. 83", "historical": None, "inserted": False}
    end = "->legge:1986-03-01;64~art7"
    lines = [dict(f, key="read" + end + "#1"), dict(f, key="not read->legge:1986-03-01;64~art8", d=[8, 0, 0, 0]),
             dict(f, key="undated->legge:1986-03-01;64~art9", d=[9, 0, 0, 0]), dict(f, key="same article" + end),
             dict(f, key="annexed" + end), dict(f, key="its comma" + end + "~com1", target_comma=[1, 1]), dict(f, key="in no text" + end, target_part=None),
             dict(f, key="lapsed" + end, result="act-lapsed"),
             dict(f, key="inserted->legge:1986-03-01;64~art10", d=[10, 0, 0, 0], inserted=True)]
    with gzip.open(tmp_path / "w.findings.jsonl.gz", "wt", encoding="utf-8") as o:
        o.writelines(json.dumps(x) + "\n" for x in lines)
    dates = {"read" + end + "#1": {"target_ended": "1993-05-01"}, "undated->legge:1986-03-01;64~art9": {"target_ended": None},
             "gone->legge:1986-03-01;64~art10": {"target_ended": "2012-06-26"},
             "annexed" + end: {"target_ended": None, "undated": "citing article in an annexed text, not read"}}

    def timings(tier):
        F.run(ix, str(tmp_path), str(tmp_path), {}, "S", tier_hook=lambda f, t: tier, dates=dates)
        with gzip.open(tmp_path / "findings.jsonl.gz", "rt", encoding="utf-8") as i:
            return {r["key"].partition("->")[0]: (r["timing"], r["target_ended"]) for r in map(json.loads, i)}
    for tier in ("fault", "expired"):
        # the day is the provision's: every reference to the same article of the same text takes it, and a reference
        # to a comma of the article does not
        assert timings(tier) == {
            "read": ("born broken", "1993-05-01"), "same article": ("born broken", "1993-05-01"),
            # its own reading asked no page, for a reason that is the citing article's
            "annexed": ("born broken", "1993-05-01"),
            "its comma": ("broken later", None), "in no text": ("broken later", None), "not read": ("broken later", None),
            "undated": ("broken later", None), "lapsed": ("born broken", None), "inserted": ("", "2012-06-26")}


def test_words_that_cite_a_younger_act_are_a_later_acts(tmp_path):
    # d.l. 557/1993, art. 9, cites art. 1 of l. 97/1994, repealed in 2025: a later act wrote those words, and when is not
    # known, as for the words in "((...))" (#55)
    import types
    act = lambda date, status="live": types.SimpleNamespace(date=date, status=status, title="", note="")  # noqa: E731
    young, old, same = "legge:1994-01-31;97", "legge:1990-01-01;9", "legge:1993-12-30;550"
    ix = {"acts": {"decreto.legge:1993-12-30;557": act("1993-12-30"), young: act("1994-01-31"), old: act("1990-01-01"), same: act("1993-12-30"),
                   "decreto.legislativo:2025-09-12;131": act("2025-09-12")},
          "by_dn": {}, "by_kyn": {("decreto.legislativo", "2025", "131"): ["decreto.legislativo:2025-09-12;131"]}}
    f = {"citing": "decreto.legge:1993-12-30;557", "part": 0, "article": "Art. 9.", "comma": "3.", "target_part": 0, "d": [1, 0, 0, 0],
         "target_comma": None, "result": "article-repealed", "detail": "ARTICOLO ABROGATO DAL D.LGS. 12 SETTEMBRE 2025, N. 131",
         "historical": None, "inserted": False}
    with gzip.open(tmp_path / "w.findings.jsonl.gz", "wt", encoding="utf-8") as o:
        o.writelines(json.dumps(dict(f, key=k, target=t)) + "\n" for k, t in (("young", young), ("old", old), ("same day", same)))

    def timings(**more):
        F.run(ix, str(tmp_path), str(tmp_path), {}, "S", **more)
        with gzip.open(tmp_path / "findings.jsonl.gz", "rt", encoding="utf-8") as i:
            return {r["key"]: r["timing"] for r in map(json.loads, i)}
    assert timings() == {"young": "", "old": "broken later", "same day": "broken later"}
    # a regional source says when the comma was last written: after the cited act, and the repeal came later still
    assert timings(words_date=lambda f: "2010-01-01") == dict.fromkeys(("young", "old", "same day"), "broken later")
    assert timings(words_date=lambda f: "1993-12-31")["young"] == ""


def test_the_readings_give_a_provision_one_day():
    days = F.ended_days({"a->x~art1#2": {"target_ended": "2001-01-01"}, "b->x~art1": {"target_ended": "2001-01-01"},
                         "c->x~art1~com1": {"target_ended": "2000-01-01"}, "d->x~ann1~art1": {"target_ended": None}})
    assert days == {"x~art1": "2001-01-01", "x~art1~com1": "2000-01-01"}
    with pytest.raises(ValueError, match="x~art1"):
        F.ended_days({"a->x~art1": {"target_ended": "2001-01-01"}, "b->x~art1": {"target_ended": "2002-01-01"}})
    if os.path.exists(F.DATES):
        assert len(F.ended_days(F.load_dates())) > 100


def test_the_numbers_line_counts_the_readings_of_other_rows_apart(monkeypatch):
    import report
    base = {"tier": "fault", "result": "comma-repealed", "article": "Art. 3.", "d": [4, 0, 0, 0]}
    rows = [dict(base, key="a"), dict(base, key="b"), dict(base, key="c", tier="expired"), dict(base, key="e", tier="expired", d=None)]
    monkeypatch.setattr(F, "load_dates", lambda: {"a": {"target_ended": "2001-01-01", "asked": 4},
                                                  "c": {"target_ended": "2001-01-01", "asked": 4},
                                                  "e": {"target_ended": "2001-01-01", "asked": 4},
                                                  "z": {"target_ended": None, "asked": 2}})
    head = ("Dates (tools/state/dates.py): 1 of the 2 faults whose target names an article have a reading "
            "(data/state-dates.jsonl): 1 asked Normattiva's article pages, and 1 of them have the day the cited "
            "provision ended.")
    assert report.dates_read(rows) == (head + " 1 more reading is of a reference reported apart. 1 more reading, of a "
                                       "row that takes no dates now, stays in the file. 1 reading is in no row of the "
                                       "findings.")
    monkeypatch.setattr(F, "load_dates", lambda: {"a": {"target_ended": None, "asked": 3}, "y": {}, "z": {}})
    assert report.dates_read(rows).endswith("ended. 2 readings are in no row of the findings.")
    monkeypatch.setattr(F, "load_dates", lambda: {"y": {}, "z": {}})
    assert report.dates_read(rows).endswith("0 of the 2 faults whose target names an article have a reading "
                                            "(data/state-dates.jsonl): 0 asked Normattiva's article pages, and 0 of "
                                            "them have the day the cited provision ended. 2 readings are in no row of "
                                            "the findings.")
    # the reasons why an article is in no text, of the faults that take dates (#30)
    none = [dict(base, key="f", unplaced="unknown"), dict(base, key="g", unplaced="missing"), dict(base, key="h", unplaced="unknown"),
            dict(base, key="i", unplaced="missing", tier="expired")]
    assert report.dates_read(rows + none).endswith(" 3 of the 5 name an article the tools placed in no text of its act: 2 "
                                                   "`unknown`, 1 `missing` (see \"Dates\").")
    monkeypatch.setattr(F, "load_dates", lambda: {})
    assert report.dates_read(rows) == ""
    monkeypatch.setattr(F, "load_dates", lambda: {"a": {"target_ended": None, "asked": 1}})
    assert report.dates_read(rows).endswith("and 0 of them have the day the cited provision ended.")
    # a reading that asked no page (an article in an annexed text, or one placed in no text) was not read there
    monkeypatch.setattr(F, "load_dates", lambda: {"a": {"target_ended": "2001-01-01", "asked": 4},
                                                  "b": {"target_ended": None, "asked": 0}})
    assert report.dates_read(rows) == (
        "Dates (tools/state/dates.py): 2 of the 2 faults whose target names an article have a reading "
        "(data/state-dates.jsonl): 1 asked Normattiva's article pages, and 1 of them have the day the cited provision "
        "ended; 1 asked no page, and says why.")


def test_a_reading_of_a_reference_reported_apart_that_asked_no_page_is_made_again_once_one_would_be(
        tmp_path, monkeypatch, capsys):
    # --replay decides it with the others, so a run must be able to read what its decision comes to ask
    for name in ("DATES", "DATES_PAGES"):
        monkeypatch.setattr(F, name, str(tmp_path / name))
    rows = [dict(ROW, key="read", tier="expired", target_part="0"), dict(ROW, key="held", tier="expired", target_part="2"),
            dict(ROW, key="new", tier="expired", target_part="0")]
    DT.save({"pages": [], "references": [{"key": k, "D": D.isoformat(), "words": "", "undated": "no page", "reads": []}
                                         for k in ("read", "held")]})
    monkeypatch.setattr(DT, "load_rows", lambda: rows)
    monkeypatch.setattr(sys, "argv", ["dates.py", "--list"])
    DT.main()
    assert capsys.readouterr().out.splitlines() == ["2 references read, 1 to read (1 would ask pages), D " + D.isoformat(), "read"]


def test_the_page_says_how_many_references_the_day_of_the_repeal_times_and_which_the_note_got_wrong():
    import report
    base = {"tier": "fault", "result": "act-repealed", "timing": "broken later", "citing": "legge:2000-06-01;1", "target_ended": "",
            "repeal_date": "2010-01-01"}
    rows = [dict(base), dict(base, target_ended="2010-02-01"), dict(base, target_ended="2005-01-01"),
            dict(base, target_ended="2005-01-01", repeal_date=""), dict(base, target_ended="1999-01-01", repeal_date="1998-12-01"),
            dict(base, target_ended="1999-01-01", timing="born broken"), dict(base, target_ended="2000-06-01", tier="expired"),
            dict(base, target_ended="2010-02-01", timing=""),
            # the note's date is before the citing act as well: it shows that the text may be gone
            dict(base, target_ended="1999-01-01", repeal_date="1999-06-01", timing="born broken")]
    assert report.timed_by_day(rows) == (
        "8 references are timed by the day a reading says the cited text ended, not by the date of the act today's note "
        "names: every reference to a provision takes the day a reading of one of them gives. 1 of them has no timing all "
        "the same: its words were put in by a later act, or the text has no note of a repeal. In 4 that day "
        "comes before the note's date: an earlier repeal, or one with effect from an earlier day. 2 of these were born "
        "broken, which the note's date does not show: the text was gone when the citing act was made.")
    assert report.timed_by_day(rows[1:2]) == (
        "1 reference is timed by the day a reading says the cited text ended, not by the date of the act today's note "
        "names: every reference to a provision takes the day a reading of one of them gives.")
    assert report.timed_by_day(rows[:1]) == ""


def test_the_dates_of_a_reading_say_how_many_pages_it_asked(tmp_path):
    path = tmp_path / "dates.jsonl"
    path.write_text('{"key": "a", "target_ended": "2001-01-01", "reads": [{"url": "u"}, {"url": "v"}]}\n'
                    '{"key": "b", "undated": "cited article in an annexed text, not read", "reads": []}\n')
    got = F.load_dates(str(path))
    assert (got["a"]["asked"], got["b"]["asked"]) == (2, 0)
    rows = [{"key": "a", "tier": "fault", "result": "comma-repealed", "article": "Art. 3.", "d": [4, 0, 0, 0]}]
    F.join_dates(rows, got)
    assert "asked" not in rows[0] and rows[0]["target_ended"] == "2001-01-01"


def test_the_date_columns_follow_timing_in_the_state_file_and_stay_out_of_the_regional_one(tmp_path, monkeypatch):
    import gen_lean as G
    monkeypatch.setattr(G, "RESULTS", str(tmp_path))
    row = {"id": "S000001", "key": "k", "tier": "fault", "result": "article-repealed", "timing": "", "citing": "x", "target": "y",
           "words_from": "2001-01-01"}
    G.write_results([row], [], [], {}, {})
    head = open(tmp_path / "findings.csv", encoding="utf-8").readline().strip().split(",")
    assert head[4:11] == ["timing", *F.DATE_COLUMNS]
    monkeypatch.setattr(G, "DATES", False)
    G.write_results([row], [], [], {}, {})
    head = open(tmp_path / "findings.csv", encoding="utf-8").readline().strip().split(",")
    assert not set(F.DATE_COLUMNS) & set(head)
    src = open(os.path.join(ROOT, "tools", "regions", "region_gen_lean.py"), encoding="utf-8").read()
    assert "\nG.DATES = False\n" in src
