"""The cited act's date (tools/state/citedates.py): a state act named by type, date and number
is looked up in the index of every state act; where no act has that date and number, the one
act the index holds under that number and year shows what is wrong."""
import collections
import csv
import glob
import gzip
import json
import os
import re
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "state"))

import citedates as C  # noqa: E402
import gen_lean as G  # noqa: E402
from index import Act  # noqa: E402

RESULTS = os.path.join(ROOT, "results", "state")


def _index(*keys):
    """An index of the given acts (kind:date;number), as tools/state/index.py writes it."""
    acts, by_dn, by_kyn = {}, collections.defaultdict(list), collections.defaultdict(list)
    for k in keys:
        kind, rest = k.split(":")
        date, number = rest.split(";")
        acts[k] = Act(kind, date, number, "", "live", "", [])
        by_dn[(date, number)].append(k)
        by_kyn[(kind, date[:4], number)].append(k)
    return {"acts": acts, "by_dn": dict(by_dn), "by_kyn": dict(by_kyn), "src": {}}


L241 = "legge:1990-08-07;241"
D165 = "decreto.legislativo:2001-03-30;165"


@pytest.fixture
def ix():
    """The acts the tests below cite, and a year (1900) in which the index holds two acts under
    ten numbers: the collection then had two series, so a number and year do not name one act."""
    keys = [L241, D165, "regio.decreto.legge:1925-10-15;2033", "decreto.legge:1985-04-03;114",
            "regio.decreto.legge:1934-07-05;1445", "decreto.legislativo:1993-02-12;39",
            "legge.costituzionale:2001-10-18;3", "legge:2001-01-10;3",
            "decreto.legge:1987-08-31;359", "legge:1987-10-29;440",
            "decreto.del.presidente.della.repubblica:1981-10-21;874", "legge:1980-12-22;874",
            "decreto.legge.luogotenenziale:1919-03-25;467", "decreto:1992-06-02;341",
            "legge:1955-01-10;7", "regio.decreto:1955-02-01;7",
            "decreto.del.presidente.del.consiglio.dei.ministri:2009-07-24;126"]
    keys += [f"regio.decreto:1900-0{1 + i % 2}-10;{100 + i // 2}" for i in range(20)]
    C.setup(_index(*keys))
    return C.IX


def _rows(text):
    return [{k: r[k] for k in ("result", "cited", "held", "hits", "mismatch", "likely")} for r in C.check_text(text)]


def test_a_wrong_day_is_found_and_the_act_under_the_number_says_which(ix):
    assert _rows("ai sensi dell'articolo 19 della legge 9 agosto 1990, n. 241, e successive modificazioni") == [
        {"result": "date", "cited": "legge:1990-08-09;241", "held": L241, "hits": 1, "mismatch": ["date"],
         "likely": ""}]


def test_a_right_citation_gives_no_row(ix):
    assert _rows("ai sensi della legge 7 agosto 1990, n. 241") == []
    assert _rows("della legge 7 agosto 1990 n.241") == []


def test_a_royal_decree_law_may_be_named_a_decree_law(ix):
    assert _rows("dal decreto-legge 15 ottobre 1925, n. 2033, convertito") == []
    assert _rows("del R.D.L. 15 ottobre 1925, n. 2033") == []


def test_a_plural_or_glued_decree_law_is_not_read_as_a_law(ix):
    # "decreti-legge 3 aprile 1985, n. 114": not "legge 3 aprile 1985, n. 114"
    for t in ("sulla base dei decreti-legge 3 aprile 1985, n. 114, e 13 luglio 1985, n. 255",
              "dall'articolo 1 dei decreti - legge 3 aprile 1985, n. 114; 16 gennaio 1995, n. 181",
              "del R. decreto­legge 3 aprile 1985, n. 114", "del R. DECRETO=LEGGE 3 APRILE 1985, N. 114"):
        assert [r for r in _rows(t) if r["cited"].startswith("legge:")] == [], t


def test_a_listed_acts_title_in_capitals_is_set_aside(ix):
    # the lists of acts to repeal quote each act's title, in capitals: the words are the old act's
    assert _rows("REGIO DECRETO 18 OTTOBRE 1935. - NORME PER L'APPLICAZIONE DEL R. DECRETO-LEGGE 6 LUGLIO 1934, "
                 "N. 1445, CONCERNENTE GLI AUTOVEICOLI") == [
        {"result": "capitals", "cited": "regio.decreto.legge:1934-07-06;1445", "held": "regio.decreto.legge:1934-07-05;1445",
         "hits": 1, "mismatch": ["date"], "likely": ""}]


def test_the_old_words_of_an_amendment_and_a_quoted_slip_are_not_citations(ix):
    assert _rows("All'articolo 3, comma 1, del decreto legislativo 30 marzo 2001, n. 165, le parole: \"legge 9 agosto "
                 "1990, n. 241\" sono sostituite dalle seguenti: \"legge 7 agosto 1990, n. 241\".") == []
    assert _rows("nel testo, dove e' scritto: \"legge 9 agosto 1990, n. 241\", leggasi: \"legge 7 agosto 1990, n. 241\"") == []
    # a quote closed twice (the new text ends with a quotation of its own) throws the pairing of
    # straight quotes out of step, as in the annexes of conversion laws: the words before
    # "sono sostituite" are still the old ones
    annex = ("All'articolo 9, le parole: \"le societa'\" sono sostituite dalle seguenti: \"le societa' e le "
             "\"imprese controllate\"\". All'articolo 10, comma 1, le parole: \"legge 9 agosto 1990, n. 241\" sono "
             "sostituite dalle seguenti: \"legge 7 agosto 1990, n. 241\".")
    assert _rows(annex) == []
    # new words that open with a capital or after an opening quote are the act's own: still read
    for text in ("L'art. 14 della legge 9 agosto 1990, n. 241, e' sostituito dal seguente: \"Sono abrogati i commi\".",
                 "prima delle parole: \"Sono soppressi\" si applica la legge 9 agosto 1990, n. 241, e prima delle "
                 "parole \"viene soppresso\"", "la legge 9 agosto 1990, n. 241 e le parole sono sostituite dalle "
                 "parole \"viene soppresso\""):
        assert [r["result"] for r in _rows(text)] == ["date"], text


def test_an_update_note_left_in_the_text_is_not_read(ix):
    assert _rows("Testo dell'articolo.\n---------------  AGGIORNAMENTO (1)   La legge 9 agosto 1990, n. 241 ha "
                 "disposto (con l'art. 1) che ...") == []


def test_another_type_under_the_same_date_and_number_is_set_aside(ix):
    assert _rows("di cui al decreto del Presidente della Repubblica 12 febbraio 1993, n. 39") == [
        {"result": "type", "cited": "decreto.del.presidente.della.repubblica:1993-02-12;39",
         "held": "decreto.legislativo:1993-02-12;39", "hits": 1, "mismatch": ["type"], "likely": ""}]


def test_constitutional_laws_are_numbered_apart(ix):
    assert _rows("dalla legge costituzionale 18 ottobre 2001, n. 3") == []
    assert _rows("dalla legge costituzionale 20 ottobre 2001, n. 3") == [
        {"result": "date", "cited": "legge.costituzionale:2001-10-20;3", "held": "legge.costituzionale:2001-10-18;3",
         "hits": 1, "mismatch": ["date"], "likely": ""}]


def test_where_a_number_and_year_do_not_name_one_act_the_citation_is_set_aside(ix):
    assert C.TWO_SERIES == {"1900"}
    assert [r["result"] for r in _rows("il regio decreto 5 maggio 1900, n. 100")] == ["two series"]
    assert [(r["result"], r["hits"]) for r in _rows("la legge 3 marzo 1955, n. 7")] == [("several", 2)]
    assert [(r["result"], r["hits"], r["held"]) for r in _rows("la legge 26 giugno 1990, n. 1651")] == [("none", 0, "")]


# --- an act that does not exist ---

@pytest.fixture
def full():
    """An index that holds the whole series of 1990, 1933 and 1944 (461, 2435 and 511 numbers), 1940 but for
    nine numbers, 1865 with a third of its numbers, and one act of 2026."""
    keys = [f"legge:1990-0{1 + i % 9}-10;{i}" for i in range(1, 462) if i != 165] + ["legge:1990-06-26;165"]
    keys += [f"regio.decreto:1933-0{1 + i % 9}-10;{i}" for i in range(1, 2436) if i != 1592]
    keys += ["regio.decreto:1933-08-31;1592", "legge:1997-12-30;1", "decreto.del.presidente.della.repubblica:1963-02-04;36"]
    keys += [f"decreto.legislativo.luogotenenziale:1944-0{1 + i % 9}-10;{i}" for i in range(1, 512)]
    keys += [f"regio.decreto:1940-0{1 + i % 9}-10;{i}" for i in range(10, 2074)]
    keys += [f"regio.decreto:1865-0{1 + i % 9}-10;{i}" for i in range(1500, 2300)]
    keys += ["legge:2026-08-07;148", "regio.decreto.legge:1934-07-20;1404", "legge.costituzionale:1948-02-26;4"]
    C.setup(_index(*keys))
    return C.IX


def _found(text):
    return [(r["result"], r["mismatch"], r["highest"], r["missing"]) for r in C.check_text(text)]


def test_a_number_beyond_the_last_of_its_year_is_of_no_act(full):
    # D.Lgs. 152/2006, art. 171: the law that converted D.L. 90/1990 is L. 26 giugno 1990, n. 165
    assert _rows("dalla legge 26 giugno 1990, n. 1651, non si applicano") == [
        {"result": "no act", "cited": "legge:1990-06-26;1651", "held": "", "hits": 0, "mismatch": ["number"],
         "likely": "number: legge:1990-06-26;165"}]
    assert _found("dalla legge 26 giugno 1990, n. 1651") == [("no act", ["number"], 461, 0)]
    assert _found("dalla legge 26 giugno 1990, n. 462") == [("no act", ["number"], 461, 0)]


def test_where_numbers_of_the_year_are_missing_the_number_must_be_well_beyond_the_last(full):
    # nine numbers of 1940 are not in the index, so its last may not be the year's last: "regio decreto 26
    # ottobre 1940, n. 2096" is cited by three decrees. Each missing number moves the limit ten numbers on
    assert _found("modificato con regio decreto 26 ottobre 1940, n. 2096") == [("none", [], 2073, 9)]
    assert _found("modificato con regio decreto 26 ottobre 1940, n. 2163") == [("none", [], 2073, 9)]
    assert _found("modificato con regio decreto 26 ottobre 1940, n. 2164") == [("no act", ["number"], 2073, 9)]
    # a number under the last of its year is an act the index lacks
    assert _found("modificato con regio decreto 26 ottobre 1940, n. 5") == [("none", [], 2073, 9)]
    # the last year of the index is not over: its last number may be yesterday's
    assert _found("la legge 7 agosto 2026, n. 149") == [("none", [], 148, 147)]
    assert C.lack("legge", 2026, 5000, 148, 0, 2026) == [] and C.lack("legge", 2025, 5000, 148, 0, 2026) == ["number"]
    # a year held in part says nothing
    assert _found("la legge 25 giugno 1865, n. 2959") == [("none", [], 2299, 1499)]


def test_a_year_in_which_the_type_had_no_acts_is_of_no_act(full):
    assert _rows("approvato con regio decreto 31 agosto 1033, n. 1592") == [
        {"result": "no act", "cited": "regio.decreto:1033-08-31;1592", "held": "", "hits": 0, "mismatch": ["year"],
         "likely": "year: regio.decreto:1933-08-31;1592"}]
    # after the last year of the index
    assert _found("la legge 28 dicembre 2041, n. 448") == [("no act", ["year"], 0, 0)]
    assert _found("con regio decreto 20 aprile 3939, n. 1350") == [("no act", ["year"], 0, 0)]
    # there was no President of the Republic before 1948, no decree-law before the Statuto of 1848
    assert _rows("il decreto del Presidente della Repubblica 4 febbraio 1863, n. 36") == [
        {"result": "no act", "cited": "decreto.del.presidente.della.repubblica:1863-02-04;36", "held": "", "hits": 0,
         "mismatch": ["year"], "likely": "year: decreto.del.presidente.della.repubblica:1963-02-04;36"}]
    assert _rows("dal regio decreto-legge 20 luglio 1834, n. 1404")[0]["likely"] == "year: regio.decreto.legge:1934-07-20;1404"


def test_the_acts_of_the_states_before_1861_are_set_aside(full):
    # the kingdom of Sardinia numbered its laws and decrees, and Normattiva does not hold them
    for t in ("la legge 13 novembre 1859, n. 3725", "la legge 5 giugno 1850, n. 1037", "il regio decreto 24 giugno 1860, n. 4152",
              "col decreto luogotenenziale 25 agosto 1848, n. 777", "la legge 25 giugno 1805, n. 2359"):
        assert _found(t) == [("none", [], 0, 0)], t


def test_the_decrees_of_the_italian_social_republic_are_set_aside(full):
    # D.Lgs.C.P.S. 277/1947: "decreto legislativo 14 settembre 1944, n. 563, del Governo della sedicente
    # Repubblica sociale italiana", which had a collection of its own
    assert _found("istituite con decreto legislativo 14 settembre 1944, n. 563") == [("none", [], 511, 0)]
    assert _found("il decreto legislativo luogotenenziale 12 ottobre 1944, n. 823") == [("no act", ["number"], 511, 0)]
    assert _found("il regio decreto 17 ottobre 1944, n. 1282") == [("no act", ["number"], 511, 0)]


def test_a_royal_decree_among_numbered_decrees_of_a_minister_has_the_ministrys_number(full):
    # d.P.R. 1374/1955, art. 2, water concessions: the ministry of public works numbered them all in its register
    t = ("gli impianti costruiti col regio decreto 7 agosto 1933, n. 7451, col decreto Ministeriale 7 marzo 1934, n. 1937, col regio "
         "decreto 24 agosto 1933, n. 6066, con i decreti Ministeriali 14 giugno 1935, n. 5152 e 4 luglio 1934, n. 7905")
    assert _found(t) == [("none", [], 2435, 0)] * 2
    # not a law, which the ministry does not number, and not where the year is what is wrong
    assert _found("la legge 26 giugno 1990, n. 1651, e il decreto ministeriale 7 marzo 1991, n. 137") == [("no act", ["number"], 461, 0)]
    assert _found("il regio decreto 31 agosto 1033, n. 1592, e il decreto ministeriale 7 marzo 1991, n. 137") == [("no act", ["year"], 0, 0)]


def test_series_of_their_own_have_no_last_number(full):
    assert _found("la legge costituzionale 26 febbraio 1984, n. 4") == [("none", [], 0, 0)]
    assert _found("il DPCM 3 aprile 1990, n. 1200") == [("none", [], 0, 0)]


def test_words_set_aside_for_another_reason_stay_so(full):
    assert [r["result"] for r in C.check_text("LEGGE 26 GIUGNO 1990, N. 1651")] == ["capitals"]
    assert [r["result"] for r in C.check_text("la legge 26 giugno 1990, n. 165.1")] in ([], ["split number"])


def test_a_number_whose_digits_run_on_is_set_aside(ix):
    # "n. 4.40", "n. 4-40", "n. 4 40": the number written is not the 4 the pattern reads
    for text in ("la legge 7 agosto 1990, n. 2.41, sul procedimento", "la legge 7 agosto 1990, n. 2-41.",
                 "la legge 7 agosto 1990, n. 2 41, e", "la legge 7 agosto 1990, n. 2/41", "la legge 7 agosto 1990, n. 2,41"):
        assert [r["result"] for r in _rows(text.replace("7 agosto", "9 agosto"))] == ["split number"], text
    # "n. 2l5" for 215 (d.lgs.lgt. 416/1944, art. 9), "n. 5O" for 50: a letter in the place of a digit
    for number in ("2l1", "2l", "24O", "24I", "2l02"):
        assert [r["result"] for r in _rows(f"la legge 9 agosto 1990, n. {number}, sul procedimento")] == ["split number"], number
    assert [r["result"] for r in _rows("la legge 9 agosto 1990, n. 241e successive modificazioni")] == ["date"]
    assert [r["result"] for r in _rows("la legge 9 agosto 1990, n. 241, 6 e 7")] == ["date"]
    assert [r["result"] for r in _rows("la legge 9 agosto 1990, n. 241.\n2. Il comma")] == ["date"]


def test_a_decree_of_the_presidency_numbered_in_its_own_series_is_set_aside(ix):
    # the Presidency numbers its internal decrees apart ("DPCM 6 novembre 2015, n. 5"): a DPCM
    # cited under a number the collection gives an act of another type is set aside
    assert [r["result"] for r in _rows("il DPCM 3 aprile 1990, n. 241, sull'ordinamento")] == ["own series"]
    assert [r["result"] for r in _rows("il d.P.C.M. 24 settembre 2009, n. 126")] == ["date"]
    # a "decreto presidenziale" can be of the president of a Region or of an institute
    assert [r["result"] for r in _rows("il decreto presidenziale 3 aprile 1990, n. 241")] == ["own series"]
    # but it is most often the name the 1950s gave a d.P.R., as "decreto Reale" is a regio decreto
    assert _rows("il decreto Presidenziale 21 ottobre 1981, n. 874") == _rows("il decreto Reale 1 febbraio 1955, n. 7") == []
    assert [r["result"] for r in _rows("il decreto Presidenziale 22 ottobre 1981, n. 874")] == ["date"]


def test_a_citation_of_the_supplementary_series_is_set_aside(ix):
    # before 1911 the collection had a supplementary series numbered apart; the index holds
    # it only for some years, so a citation that names it cannot be looked up by number
    text = "approvato con regio decreto 4 aprile 1987, n. 440 (serie 3ª, parte supplementare). Ordiniamo"
    assert [r["result"] for r in _rows(text)] == ["two series"]
    assert [r["result"] for r in _rows("con la legge 4 aprile 1987, n. 440, parte prima")] == ["date"]


def test_where_the_number_or_the_year_seems_wrong_the_row_says_so(ix):
    # the conversion law of D.L. 359/1987 is L. 29 ottobre 1987, n. 440; L. 874 is of 22 December 1980
    assert _rows("dal decreto-legge 31 agosto 1987, n. 359, convertito, con modificazioni, dalla legge 29 ottobre "
                 "1987, n. 359") == [
        {"result": "date", "cited": "legge:1987-10-29;359", "held": "decreto.legge:1987-08-31;359", "hits": 1,
         "mismatch": ["type", "date"], "likely": "number: legge:1987-10-29;440"}]
    assert _rows("convertito, con modificazioni, dalla legge 22 dicembre 1981, n. 874") == [
        {"result": "date", "cited": "legge:1981-12-22;874",
         "held": "decreto.del.presidente.della.repubblica:1981-10-21;874", "hits": 1, "mismatch": ["type", "date"],
         "likely": "year: legge:1980-12-22;874"}]


def test_types_compare_as_the_kernel_compares_them(ix):
    # a decreto luogotenenziale is of the royal decree's family, a decreto-legge luogotenenziale of the
    # decree-law's (ItLaw/Checks/Identity.lean, Kind.family); a type no citation names is .other
    assert [r["mismatch"] for r in _rows("istituita col decreto Luogotenenziale 25 marzo 1919, n. 467")] == [["type"]]
    assert C.lean_kind("decreto.legge.luogotenenziale") == "decretoLeggeLuogotenenziale"
    assert C.lean_kind("decreto") == "other" and C.lean_kind("decreto.del.capo.provvisorio.dello.stato") == "other"
    assert [r["mismatch"] for r in _rows("del decreto del Presidente della Repubblica 2 giugno 1992, n. 341")] == [["type"]]


def test_the_two_series_years_are_those_with_many_numbers_held_twice():
    keys = [f"regio.decreto:1910-01-01;{i}" for i in range(9)] + [f"legge:1910-02-01;{i}" for i in range(9)]
    C.setup(_index(*keys))
    assert C.TWO_SERIES == set()
    C.setup(_index(*keys, "regio.decreto:1910-01-01;9", "legge:1910-02-01;9"))
    assert C.TWO_SERIES == {"1910"}


def test_a_window_is_read_comma_by_comma(ix, tmp_path):
    act = {"key": "legge:2000-01-01;1", "kind": "legge", "date": "2000-01-01", "number": "1", "parts": [
        {"name": "", "articles": [
            {"e": "art_1", "n": "Art. 1.", "d": [1, 0, 0, 0], "c": [
                {"n": "1.", "e": "art_1__para_1", "t": "Si applica la legge 9 agosto 1990, n. 241, e, per quanto "
                 "non previsto, la legge 9 agosto 1990, n. 241 e la legge 7 agosto 1990, n. 241.", "r": []},
                {"n": "", "e": "", "t": "Nota: la legge 9 agosto 1990, n. 241.", "r": [], "note": True}]},
            {"e": "art_2", "n": "Art. 2.", "d": [2, 0, 0, 0], "x": True, "c": [
                {"n": "1.", "e": "", "t": "((ARTICOLO ABROGATO DALLA legge 9 agosto 1990, n. 241))", "r": []}]}]}]}
    C.IX["acts"][act["key"]] = Act("legge", "2000-01-01", "1", "", "live", "", [])
    src = tmp_path / "2000-01-01_2000-12-31.jsonl.gz"
    with gzip.open(src, "wt", encoding="utf-8") as f:
        f.write(json.dumps(act) + "\n")
    out = tmp_path / "out.jsonl.gz"
    win, stats = C.process((str(src), str(out)))
    rows = [json.loads(line) for line in gzip.open(out, "rt", encoding="utf-8")]
    assert [(r["act"], r["article"], r["comma"], r["result"], r["surface"]) for r in rows] == [
        ("legge:2000-01-01;1", "Art. 1.", "1.", "date", "legge 9 agosto 1990, n. 241")] * 2
    assert stats == {"checked": 3, "date": 2}
    # the key names the citation from one run to the next, as a finding's does (tools/state/refkey.py):
    # the same act named twice in one comma is told apart by the order of the words
    assert [r["key"] for r in rows] == ["legge:2000-01-01;1~art1~com1->legge:1990-08-09;241#1",
                                        "legge:2000-01-01;1~art1~com1->legge:1990-08-09;241#2"]


def test_an_act_held_twice_in_a_window_numbers_its_citations_once(ix, tmp_path):
    # a window can hold two records of one act (royal decrees of the two series share an identifier):
    # the count of "#N" runs over the window, so their rows do not share a key
    act = {"key": "regio.decreto:1865-01-01;1", "parts": [{"name": "", "articles": [
        {"e": "art_1", "n": "Art. 1.", "d": [1, 0, 0, 0], "c": [
            {"n": "1.", "e": "", "t": "Si applica la legge 9 agosto 1990, n. 241.", "r": []}]}]}]}
    C.IX["acts"][act["key"]] = Act("regio.decreto", "1865-01-01", "1", "", "live", "", [])
    src = tmp_path / "1865-01-01_1865-12-31.jsonl.gz"
    with gzip.open(src, "wt", encoding="utf-8") as f:
        f.write(json.dumps(act) + "\n" + json.dumps(act) + "\n")
    out = tmp_path / "out.jsonl.gz"
    C.process((str(src), str(out)))
    assert [json.loads(line)["key"][-2:] for line in gzip.open(out, "rt", encoding="utf-8")] == ["#1", "#2"]


def test_the_published_file_has_one_key_per_row_and_each_says_what_its_row_says():
    import refkey
    path = os.path.join(RESULTS, "cited-dates.csv")
    if not os.path.exists(path):
        pytest.skip("no cited dates yet")
    rows = list(csv.DictReader(open(path, newline="")))
    assert len({r["key"] for r in rows}) == len(rows) and all(r["key"] for r in rows)
    for r in rows:
        k = refkey.reference_key({"citing": r["act"], "part": int(r["part"]), "article": r["article"],
                                  "comma": r["comma"], "target": r["cited"]})
        assert re.sub(r"#\d+$", "", r["key"]) == k, r["id"]


def test_dates_are_checked_before_the_library_is_removed(tmp_path, monkeypatch):
    # a refusal must leave StateGen as it was, as for the findings' keys
    monkeypatch.setattr(G, "read_dates", lambda: (_ for _ in ()).throw(SystemExit("refused")))
    monkeypatch.setattr(G, "check_keys", lambda rows: None)
    monkeypatch.setattr(G.ixm, "load", lambda: {"acts": {}})
    monkeypatch.setattr(G, "MODEL", str(tmp_path))
    with gzip.open(tmp_path / "findings.jsonl.gz", "wt") as f:
        f.write("")
    out = tmp_path / "StateGen"
    out.mkdir()
    (out / "kept.lean").write_text("x")
    monkeypatch.setattr(G, "OUT", str(out))
    with pytest.raises(SystemExit):
        G.main()
    assert (out / "kept.lean").exists()


def test_the_published_rows_carry_their_key_and_no_two_share_one(tmp_path, monkeypatch):
    model, results = tmp_path / "model", tmp_path / "results"
    (model / "citedates").mkdir(parents=True)
    results.mkdir()
    (results / "counts.json").write_text("{}")
    (model / "citedates" / "summary.json").write_text(json.dumps({"counts": {"date": 1}}))
    row = {"result": "date", "act": "legge:2000-01-01;1", "part": 0, "article": "Art. 1.", "art_e": "art_1",
           "comma": "1.", "span": [0, 30], "cited": "legge:1990-08-09;241", "held": "legge:1990-08-07;241", "hits": 1,
           "mismatch": ["date"], "likely": "", "surface": "legge 9 agosto 1990, n. 241", "context": "",
           "key": "legge:2000-01-01;1~art1~com1->legge:1990-08-09;241"}
    with gzip.open(model / "citedates" / "w.jsonl.gz", "wt", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
    monkeypatch.setattr(G, "MODEL", str(model))
    monkeypatch.setattr(G, "RESULTS", str(results))
    G.write_dates(*G.read_dates())
    got = list(csv.DictReader(open(results / "cited-dates.csv")))
    assert list(got[0])[:2] == ["id", "key"] and got[0]["key"] == row["key"]
    with gzip.open(model / "citedates" / "w.jsonl.gz", "at", encoding="utf-8") as f:
        f.write(json.dumps(dict(row, span=[40, 70])) + "\n")
    with pytest.raises(SystemExit):
        G.read_dates()


def test_an_annexed_agreement_cites_the_other_partys_laws(ix, tmp_path):
    # the agreement with San Marino that a decree executes: "la legge 30 giugno 1964, n. 37" is San
    # Marino's, not the Italian law of that number. The decree's own articles are read.
    title = "Esecuzione dell'accordo amministrativo tra la Repubblica italiana e la Repubblica di San Marino"
    act = {"key": "decreto.del.presidente.della.repubblica:1980-03-22;324", "title": title, "parts": [
        {"name": "", "articles": [{"e": "art_1", "n": "Art. 1.", "d": [1, 0, 0, 0], "c": [
            {"n": "1.", "e": "", "t": "Visto l'articolo 87 della Costituzione e la legge 9 agosto 1990, n. 241.", "r": []}]}]},
        {"name": "Accordo amministrativo", "articles": [{"e": "art_36", "n": "Art. 36", "d": [36, 0, 0, 0], "c": [
            {"n": "", "e": "", "t": "il requisito di assicurazione in San Marino richiesto dalla legge 30 giugno 1964, "
                                    "n. 37, si considera soddisfatto", "r": []}]}]}]}
    C.IX["acts"][act["key"]] = Act("decreto.del.presidente.della.repubblica", "1980-03-22", "324", title, "live", "", [])
    C.IX["acts"]["decreto.del.presidente.della.repubblica:1964-01-12;37"] = Act(
        "decreto.del.presidente.della.repubblica", "1964-01-12", "37", "", "live", "", [])
    C.setup(C.IX)
    src = tmp_path / "1980-01-01_1980-12-31.jsonl.gz"
    with gzip.open(src, "wt", encoding="utf-8") as f:
        f.write(json.dumps(act) + "\n")
    out = tmp_path / "out.jsonl.gz"
    _, stats = C.process((str(src), str(out)))
    rows = [json.loads(line) for line in gzip.open(out, "rt", encoding="utf-8")]
    assert [(r["part"], r["surface"]) for r in rows] == [(0, "legge 9 agosto 1990, n. 241")]


# --- the Lean data ---

def test_the_lean_data_of_an_act_that_does_not_exist():
    row = {"id": "N000003", "cited": "legge:1990-06-26;1651", "held": "", "hits": 0, "mismatch": ["number"],
           "highest": 461, "missing": 0}
    assert G.unheld_row(row) == "⟨3, ⟨.legge, 1990, 6, 26, 1651⟩, 461, 0⟩"
    text = G.no_act_module("StateGen.NoAct.Shard000", [row, dict(row, id="N000004", cited="legge:1038-04-07;473",
                                                                 mismatch=["year"], highest=0)], 2026)
    assert "def lastYear : Nat := 2026" in text
    assert "theorem noAct : noSuchAct lastYear unheld = [(3, .number), (4, .year)] := by decide +kernel" in text


def test_every_published_citation_of_no_act_has_a_kernel_theorem():
    path = os.path.join(RESULTS, "cited-dates.csv")
    with open(path, newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["result"] == "no act"]
    proved = {}
    for p in glob.glob(os.path.join(ROOT, "StateGen", "NoAct", "*.lean")):
        m = re.search(r"theorem noAct : noSuchAct lastYear unheld = \[(.*)\] := by", open(p, encoding="utf-8").read(), re.S)
        proved.update({int(i): [w] for i, w in re.findall(r"\((\d+), \.(\w+)\)", m.group(1))})
    assert rows and {int(r["id"][1:]): json.loads(r["mismatch"]) for r in rows} == proved


def test_the_lean_data_is_the_kernels_identity():
    row = {"id": "D000007", "cited": "legge:1987-10-29;359", "held": "decreto.legge:1987-08-31;359", "hits": 1,
           "mismatch": ["type", "date"]}
    assert G.named_row(row) == "⟨7, ⟨.legge, 1987, 10, 29, 359⟩, ⟨.decretoLegge, 1987, 8, 31, 359⟩, 1⟩"
    text = G.dates_module("StateGen.Dates.Shard000", [row, dict(row, id="D000008", held="decreto:1987-10-29;359",
                                                                 mismatch=["type"])])
    assert "theorem oneActEach : named.all Named.sameSlot = true := by decide +kernel" in text
    assert "theorem wrong : wrongDetails named = [(7, [.type, .date]), (8, [.type])] := by decide +kernel" in text
    assert "⟨8, ⟨.legge, 1987, 10, 29, 359⟩, ⟨.other, 1987, 10, 29, 359⟩, 1⟩" in text


def test_every_published_wrong_date_has_a_kernel_theorem():
    path = os.path.join(RESULTS, "cited-dates.csv")
    if not os.path.exists(path) or not os.path.isdir(os.path.join(ROOT, "StateGen", "Dates")):
        pytest.skip("state results not generated")
    with open(path, newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["result"] == "date"]
    proved = {}
    for p in glob.glob(os.path.join(ROOT, "StateGen", "Dates", "*.lean")):
        m = re.search(r"theorem wrong : wrongDetails named = \[(.*)\] := by", open(p, encoding="utf-8").read(), re.S)
        for i, mm in re.findall(r"\((\d+), \[([^\]]*)\]\)", m.group(1)):
            proved[int(i)] = [x.strip().lstrip(".") for x in mm.split(",")]
    assert {int(r["id"][1:]): json.loads(r["mismatch"]) for r in rows} == proved


def test_the_state_page_names_every_result_it_sets_aside():
    import report
    counts = {"citedate:checked": 1000, "citedate:date": 1, "citedate:type": 201, "citedate:capitals": 202,
              "citedate:split number": 203, "citedate:none": 204, "citedate:several": 205,
              "citedate:two series": 206, "citedate:own series": 207, "citedate:no act": 3}
    row = {"result": "date", "act": "a", "cited": "legge:1990-08-09;241", "likely": "", "mismatch": '["date"]'}
    rows = [row, {"result": "no act", "act": "a", "cited": "legge:1990-06-26;1651", "mismatch": '["number"]',
                  "likely": "number: legge:1990-06-26;165"},
            {"result": "no act", "act": "b", "cited": "legge:1038-04-07;473", "mismatch": '["year"]',
             "likely": "year: legge:1938-04-07;473"},
            {"result": "no act", "act": "b", "cited": "legge:1038-04-07;473", "mismatch": '["year"]', "likely": ""}]
    text = "\n".join(report.cited_dates(rows, counts))
    # the second fault has a row of its own, and says what is wrong in how many
    assert "| 3 | 2 | 2 |" in text and "there is no such act" in text
    assert "1 have a number beyond the last of its year and 2 a year" in text
    assert "For 2 the index holds one act" in text
    said = {"type": "name the date and number of an act of another type", "capitals": "are written in capitals",
            "split number": "have a number whose digits run on", "none": "name a number and year under which "
            "Normattiva holds no act, which alone does not show that there is none", "several": "name a number and year under which it holds more than one",
            "two series": "name a year in which the collection had two series", "own series": "name a decree of the "
            "President of the Council"}
    for k, v in counts.items():
        if k not in ("citedate:date", "citedate:no act", "citedate:checked"):
            assert f"{v} {said[k.split(':')[1]]}" in text, k
