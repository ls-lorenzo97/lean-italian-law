"""A repeal put off to a later day ("dalla data di entrata in vigore del regolamento ... e' abrogata la legge ..."): Normattiva
writes it in a note and goes on serving the text as in force after that day has come. data/state-put-off-repeals.json keeps
the clauses read and the day each took effect (tools/state/putoff.py)."""
import copy
import datetime
import os
import re
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tools", "state"), os.path.join(ROOT, "tools")]
import findings as F  # noqa: E402
import index as I  # noqa: E402
import putoff as P  # noqa: E402
import refs as R  # noqa: E402
import report as REP  # noqa: E402
import vigenza as V  # noqa: E402

COOPERATION, BY = "legge:1987-02-26;49", "legge:2014-08-11;125"
WHOLE = {"act": COOPERATION, "by": BY, "from": "2016-01-01"}


def _article(n, *commi, **more):
    return {"e": f"art_{n}", "n": f"Art. {n}.", "d": [n, 0, 0, 0], "h": "",
            "c": [{"n": f"{i + 1}.", "e": "", "t": t} for i, t in enumerate(commi)], **more}


def _act(key=COOPERATION, *articles, annex=()):
    kind, rest = key.split(":")
    date, number = rest.split(";")
    return {"key": key, "kind": kind, "date": date, "number": number, "title": "",
            "parts": [{"name": "", "articles": list(articles or (_article(1, "Uno."), _article(2, "Due.", "Tre.")))},
                      *([{"name": "Allegato", "articles": list(annex)}] if annex else [])]}


@pytest.fixture
def index(monkeypatch):
    acts = {k: I.Act(k.split(":")[0], k.split(":")[1].split(";")[0], k.split(";")[1], "", "live", "", [])
            for k in (COOPERATION, BY, "decreto.legge:2006-12-28;300", "decreto.del.presidente.della.repubblica:2011-07-25;222",
                      "decreto.del.presidente.del.consiglio.dei.ministri:2013-12-05;159", "decreto:2008-01-22;37",
                      "regio.decreto:1942-03-30;327", "decreto.legislativo:2011-09-06;159", "decreto.legislativo:2017-12-07;203")}
    monkeypatch.setattr(R, "IX", {"acts": acts, "by_dn": {(a.date, a.number): [k] for k, a in acts.items()},
                                  "by_kyn": {(a.kind, a.date[:4], a.number): [k] for k, a in acts.items()}})


def test_an_act_whose_repeal_was_put_off_is_repealed_once_the_day_has_come(index):
    act = P.marked(_act(annex=[_article(1, "Tabella.")]), {COOPERATION: [WHOLE]})
    status, note = I.status_of(act, set())
    assert status == "repealed"
    assert all(a["x"] for p in act["parts"] for a in p["articles"])
    assert R.repealing_act(note) == (BY, "2014-08-11", False)  # the act that ordered it, as in the source's own stubs
    assert P.day_of(note) == "2016-01-01"


def test_an_act_with_no_clause_read_stays_as_it_is():
    act = _act("legge:1990-08-07;241")
    assert P.marked(copy.deepcopy(act), {COOPERATION: [WHOLE]}) == act


def test_the_articles_a_clause_keeps_stay_in_force(index):
    # d.l. 300/2006, art. 3, c. 1: "la legge 5 marzo 1990, n. 46, ad eccezione degli articoli 8, 14 e 16"
    key = "legge:1990-03-05;46"
    act = P.marked(_act(key, _article(7, "A."), _article(8, "B."), _article(14, "C.")),
                   {key: [{"act": key, "by": "decreto.legge:2006-12-28;300", "from": "2008-03-27", "except": ["8", "14", "16"]}]})
    assert [bool(a.get("x")) for a in act["parts"][0]["articles"]] == [True, False, False]
    assert I.status_of(act, set())[0] == "live"
    table = I.article_map(act["parts"][0]["articles"])
    assert table[(7, 0, 0, 0)][0] and table[(7, 0, 0, 0)][2].startswith("ARTICOLO ABROGATO DAL D.L. 28 DICEMBRE 2006, N. 300")
    assert table[(8, 0, 0, 0)] == (False, {(1, 1): False}, "", {})


def test_a_clause_may_end_some_articles_or_some_commi_only(index):
    clause = {"act": COOPERATION, "by": BY, "from": "2016-01-01", "articles": ["1", {"article": "2", "commi": ["2"]}]}
    act = P.marked(_act(COOPERATION, _article(1, "Uno."), _article(2, "Due.", "Tre."), _article(3, "Q.")), {COOPERATION: [clause]})
    table = I.article_map(act["parts"][0]["articles"])
    assert [table[(n, 0, 0, 0)][0] for n in (1, 2, 3)] == [True, False, False]
    assert table[(2, 0, 0, 0)][1] == {(1, 1): False, (2, 1): True}
    note = table[(2, 0, 0, 0)][3][(2, 1)]
    assert note.startswith("COMMA ABROGATO DALLA L. 11 AGOSTO 2014, N. 125") and P.day_of(note) == "2016-01-01"


def test_a_clause_on_the_articles_of_the_body_leaves_the_annexes_alone():
    clause = {"act": COOPERATION, "by": BY, "from": "2016-01-01", "articles": ["1"]}
    act = P.marked(_act(annex=[_article(1, "Tabella.")]), {COOPERATION: [clause]})
    assert not act["parts"][1]["articles"][0].get("x")


def test_a_clause_may_end_some_articles_of_an_annex():
    # d.lgs. 284/1999, art. 7, c. 3: "le disposizioni recate dai capi V e VI, titolo I, libro III" of the code annexed to d.P.R. 156/1973
    clause = {"act": COOPERATION, "by": BY, "from": "2016-01-01", "annex": 1, "articles": ["1"]}
    body, annex = P.marked(_act(annex=[_article(1, "Libretti."), _article(2, "Conti.")]), {COOPERATION: [clause]})["parts"]
    assert [bool(a.get("x")) for a in annex["articles"]] == [True, False]
    assert P.day_of(annex["articles"][0]["note"]) == "2016-01-01"
    assert not any(a.get("x") for a in body["articles"])


def test_a_clause_on_an_annex_the_act_lacks_stops_the_reading():
    with pytest.raises(ValueError, match="annex 1"):
        P.marked(_act(), {COOPERATION: [dict(WHOLE, annex=1, articles=["1"])]})


def test_an_article_the_source_calls_repealed_keeps_its_own_line():
    line = "ARTICOLO ABROGATO DALLA L. 29 AGOSTO 1991, N. 288"
    act = P.marked(_act(COOPERATION, _article(1, line, x=True, note=line), _article(2, "Due.")), {COOPERATION: [WHOLE]})
    assert [a["note"].partition(",")[0] for a in act["parts"][0]["articles"]] == [
        "ARTICOLO ABROGATO DALLA L. 29 AGOSTO 1991", "PROVVEDIMENTO ABROGATO DALLA L. 11 AGOSTO 2014"]


def test_a_clause_that_names_an_article_the_act_lacks_stops_the_reading():
    with pytest.raises(ValueError, match="9"):
        P.marked(_act(), {COOPERATION: [dict(WHOLE, articles=["9"])]})


@pytest.mark.parametrize("by,words", [
    ("legge:2014-08-11;125", "DALLA L. 11 AGOSTO 2014, N. 125"),
    ("decreto.legge:2006-12-28;300", "DAL D.L. 28 DICEMBRE 2006, N. 300"),
    ("decreto.del.presidente.della.repubblica:2011-07-25;222", "DAL D.P.R. 25 LUGLIO 2011, N. 222"),
    ("decreto.del.presidente.del.consiglio.dei.ministri:2013-12-05;159", "DAL D.P.C.M. 5 DICEMBRE 2013, N. 159"),
    ("decreto:2008-01-22;37", "DAL DECRETO 22 GENNAIO 2008, N. 37"),
    ("decreto.legislativo:2011-09-06;159", "DAL D.LGS. 6 SETTEMBRE 2011, N. 159"),
    ("regio.decreto:1942-03-30;327", "DAL REGIO DECRETO 30 MARZO 1942, N. 327"),
])
def test_the_line_names_the_act_as_the_source_does(index, by, words):
    note = P.line({"act": COOPERATION, "by": by, "from": "2016-01-01"}, "PROVVEDIMENTO")
    assert note.startswith(f"PROVVEDIMENTO ABROGATO {words}, ")
    assert R.repealing_act(note)[0] == by


def test_only_a_line_of_ours_gives_a_day():
    assert P.day_of("ARTICOLO ABROGATO DALLA L. 11 AGOSTO 2014, N. 125, A DECORRERE DAL 1 GENNAIO 2016") is None
    assert P.day_of("") is None and P.day_of(None) is None


def test_the_day_decides_when_a_reference_broke():
    # the clause is of August 2014 and the repeal of January 2016: an act of 2015 cited a law in force
    f = {"result": "act-repealed", "d": None, "article": None, "detail": P.line(WHOLE, "PROVVEDIMENTO"), "key": "a->b#"}
    ended = F.ended_of(f, {}, {})
    assert ended == "2016-01-01"
    late = dict(res="act-repealed", rdate="2014-08-11", confirmed=False, inserted=False, in_force=True, ended=ended)
    assert F.timing_of(citing_date="2015-06-01", **late) == "broken later"
    assert F.timing_of(citing_date="2016-01-01", **late) == "born broken"


def test_no_text_in_force_is_asked_for_where_the_clause_gives_the_day():
    # Normattiva's page at that day would still show the act as in force
    row = {"result": "act-repealed", "citing": "legge:2017-12-27;205", "citing_date": "2017-12-27", "repeal_date": "2014-08-11",
           "target": COOPERATION, "d": None, "target_comma": None}
    source, ours = dict(row, detail="PROVVEDIMENTO ABROGATO DALLA L. 11 AGOSTO 2014, N. 125"), dict(row, detail=P.line(WHOLE, "PROVVEDIMENTO"))
    assert [k is None for k in V.keys_of([source, ours])] == [False, True]


def test_the_page_says_how_many_faults_rest_on_a_clause_read():
    row = {"tier": "fault", "result": "act-repealed", "citing": "legge:2017-12-27;205", "repeal_date": "2014-08-11",
           "timing": "born broken", "detail": P.line(WHOLE, "PROVVEDIMENTO")}
    source = dict(row, detail="PROVVEDIMENTO ABROGATO DALLA L. 11 AGOSTO 2014, N. 125")
    assert REP.put_off([row, row, source, dict(row, tier="cured")]) == (
        "2 of the faults cite a text that Normattiva still serves as in force, though the day a clause put its repeal off to has "
        "come: the clause and the day are in data/state-put-off-repeals.json, read by Claude (AI).")
    assert REP.put_off([source]) == ""
    assert REP.deferred([row, source]).startswith("1 of the faults cite a text whose repeal was enacted before")


def test_the_regional_page_says_it_too(monkeypatch):
    sys.path.insert(0, os.path.join(ROOT, "tools", "regions"))
    import region_report as RREP
    row = {"tier": "fault", "result": "act-repealed", "citing": "legge.regionale.marche:2017-03-05;10", "article": "Art. 1",
           "comma": "1.", "target": "legge:1987-02-26;49", "d": "", "target_comma": "", "timing": "born broken",
           "repeal_date": "2014-08-11", "detail": P.line(WHOLE, "PROVVEDIMENTO")}
    monkeypatch.setattr(RREP.S, "load", lambda: ([row], [], {"corpus:all": 1, "corpus:marche:all": 1}, {"categories": {}}, {}))
    monkeypatch.setattr(RREP, "coverage_rows", lambda: [])
    assert REP.put_off([row]) and REP.put_off([row]) in RREP.block()


# --- the acts that Normattiva lists as repealed, with a text it still serves ---

HERITAGE, CODE = "decreto.legislativo:1999-10-29;490", "decreto.legislativo:2004-01-22;42"
LISTED = {"act": HERITAGE, "by": CODE, "from": "2004-05-01"}


def test_an_act_listed_as_repealed_ends_on_the_day_of_its_clause(monkeypatch):
    P.repeals.cache_clear()
    monkeypatch.setattr(P, "read", lambda: {"repeals": [WHOLE], "listed": [LISTED]})
    act = P.marked(_act(HERITAGE))
    P.repeals.cache_clear()
    status, note = I.status_of(act, {HERITAGE})
    assert status == "repealed" and P.day_of(note) == "2004-05-01"


def test_an_act_listed_as_repealed_is_in_force_for_what_its_clause_keeps():
    # d.lgs. 285/1992, art. 231: "legge 12 febbraio 1958, n. 126, ad eccezione dell'art. 14"
    act = _act("legge:1958-02-12;126", _article(13, "Uno."), _article(14, "Due."))
    clause = {"act": act["key"], "by": "decreto.legislativo:1992-04-30;285", "from": "1993-01-01", "except": ["14"]}
    assert I.status_of(copy.deepcopy(act), {act["key"]})[0] == "repeal-listed"
    ended = P.marked(act, {act["key"]: [clause]})
    assert [bool(a.get("x")) for a in ended["parts"][0]["articles"]] == [True, False]
    assert I.status_of(ended, {act["key"]} - P.settled({"listed": [clause]})) == ("live", "")


@pytest.mark.parametrize("where", ["listed", "left"])
def test_an_act_listed_by_mistake_or_too_early_is_in_force(where, monkeypatch):
    # d.P.R. 74/2013: d.lgs. 48/2020 ends it with a decree that is not made yet
    heating = {"act": "decreto.del.presidente.della.repubblica:2013-04-16;74", "by": "decreto.legislativo:2020-06-10;48", "why": "not made"}
    P.repeals.cache_clear()
    monkeypatch.setattr(P, "read", lambda: {"repeals": [], where: [heating]})
    act = _act(heating["act"])
    assert P.marked(copy.deepcopy(act)) == act
    P.repeals.cache_clear()
    assert I.status_of(act, {act["key"]} - P.settled())[0] == "live"


def test_the_page_tells_the_listed_acts_from_the_repeals_put_off(monkeypatch):
    # another clause on the same act may be left alone: that does not make it a listed one
    monkeypatch.setattr(P, "read", lambda: {"repeals": [WHOLE], "listed": [LISTED], "left": [dict(WHOLE, by="legge:2019-12-27;160")]})
    row = {"tier": "fault", "result": "act-repealed", "target": COOPERATION, "detail": P.line(WHOLE, "PROVVEDIMENTO")}
    listed = dict(row, target=HERITAGE, detail=P.line(LISTED, "PROVVEDIMENTO"))
    assert REP.put_off([row, listed, listed]) == (
        "1 of the faults cites a text that Normattiva still serves as in force, though the day a clause put its repeal off to has "
        "come: the clause and the day are in data/state-put-off-repeals.json, read by Claude (AI). 2 more cite an act that Normattiva "
        "lists as repealed and still serves as in force: the clause that ended it is in the same file.")
    assert REP.put_off([listed]) == (
        "1 of the faults cites an act that Normattiva lists as repealed and still serves as in force: the clause that ended it is in "
        "data/state-put-off-repeals.json, read by Claude (AI).")


# --- the clauses not read yet ---

def _noted(key, words, **more):
    act = _act(key)
    act["parts"][0]["articles"][0]["c"].append({"n": "", "e": "", "t": words, "note": True})
    return act


def test_a_note_that_puts_a_repeal_off_is_listed_until_someone_reads_it(index):
    key = "legge:1962-04-21;161"
    words = ('AGGIORNAMENTO (5) Il D.Lgs. 7 dicembre 2017, n. 203 ha disposto (con l\'art. 13, comma 1, lettera b)) che "A decorrere '
             'dalla data di adozione del regolamento di funzionamento della Commissione sono abrogati: [...] b) la legge 21 aprile 1962, n. 161".')
    act = _noted(key, words)
    assert [by for by, _ in P.to_read(act, {})] == ["decreto.legislativo:2017-12-07;203"]
    assert P.to_read(act, {key: [{"act": key, "by": "decreto.legislativo:2017-12-07;203"}]}) == []


@pytest.mark.parametrize("words", [
    # l. 298/1974, art. 2
    "Il D.Lgs. 21 novembre 2005, n. 284 ha disposto (con l'art. 14, comma 1, lettera a)) che il presente articolo e' abrogato a decorrere dalla "
    "data di entrata in vigore dei regolamenti di cui agli articoli 7 e 13 dello stesso decreto legislativo.",
    # d.lgs. 152/2006, art. 186
    "Il D.Lgs. 3 dicembre 2010, n. 205 ha disposto (con l'art. 39, comma 4) che \"Dalla data di entrata in vigore del decreto ministeriale di "
    "cui all'articolo 184-bis, comma 2, e' abrogato l'articolo 186\".",
    # d.lgs. 332/2000, art. 11
    "Il D.Lgs. 5 agosto 2022, n. 138 ha disposto (con l'art. 30, comma 2) che \"L'articolo 11 del decreto legislativo n. 161 del 1962, e' "
    "abrogato decorsi sei mesi dalla data di pubblicazione dell'avviso\".",
    # l. 476/1987, art. 4: the note has a day of its own for the law
    "La L. 15 dicembre 1998, n. 438 ha disposto (con l'art. 5 comma 3) che \"A decorrere dalla data di entrata in vigore del regolamento di cui "
    "al comma 2, gli articoli 2, 3, 4, 5 e 6 della legge 19 dicembre 1962, n. 161, sono abrogati.\"",
])
def test_a_note_need_not_give_the_date_of_the_act_it_stands_in(index, words):
    assert len(P.to_read(_noted("legge:1962-04-21;161", words), {})) == 1


def test_a_formula_on_all_that_an_act_repeals_is_not_listed(index):
    """l. 689/1981 and hundreds more."""
    words = ("Il D.Lgs. 1 settembre 2011, n. 150 ha disposto (con l'art. 36, comma 2) che \"Le norme abrogate o modificate dal presente decreto "
             "continuano ad applicarsi alle controversie pendenti alla data di entrata in vigore dello stesso.\"")
    assert P.to_read(_noted("legge:1962-04-21;161", words), {}) == []


def test_a_note_on_another_act_or_with_no_repeal_put_off_is_not_listed(index):
    key = "legge:1962-04-21;161"
    for words in ('Il D.Lgs. 7 dicembre 2017, n. 203 ha disposto (con l\'art. 13, comma 1) che "A decorrere dalla data di adozione del '
                  'regolamento e\' abrogata la legge 21 aprile 1961, n. 162".',
                  'Il D.Lgs. 7 dicembre 2017, n. 203 ha disposto (con l\'art. 13, comma 1) che "A decorrere dal 1 gennaio 2018 la legge 21 '
                  'aprile 1962, n. 161, si applica anche ai cortometraggi".'):
        assert P.to_read(_noted(key, words), {}) == []


# --- the file ---

DATA = P.read()


def test_every_clause_says_what_was_read():
    today = datetime.date.fromisoformat(DATA["read_on"])
    key = re.compile(r"[a-z.]+:\d{4}-\d\d-\d\d;\d+$")
    for e in DATA["repeals"]:
        assert key.match(e["act"]) and key.match(e["by"]), e
        assert e["clause"] and e["words"] and e["why"], e
        assert e["source"].startswith("https://"), e
        assert datetime.date.fromisoformat(e["by"].split(":")[1].split(";")[0]) < datetime.date.fromisoformat(e["from"]) <= today, e
        assert not ("except" in e and "articles" in e), e
    for e in DATA["listed"]:
        assert key.match(e["act"]) and e["why"] and e["source"].startswith("https://"), e
        if "from" in e:
            assert key.match(e["by"]) and e["clause"] and e["words"] and not ("except" in e and "articles" in e), e
            assert datetime.date.fromisoformat(e["by"].split(":")[1].split(";")[0]) < datetime.date.fromisoformat(e["from"]) <= today, e
    for e in DATA["left"]:
        assert key.match(e["act"]) and key.match(e["by"]) and e["words"] and e["why"] and "from" not in e, e


def test_every_clause_can_be_written_as_the_source_writes_a_repeal():
    for e in P.repeals().values():
        for clause in e:
            assert P.day_of(P.line(clause, "PROVVEDIMENTO")) == clause["from"], clause


def test_no_clause_is_there_twice():
    seen = [(e["act"], e.get("by"), str(e.get("articles"))) for e in DATA["repeals"] + DATA["listed"] + DATA["left"]]
    assert len(seen) == len(set(seen))


def test_a_clause_that_changes_nothing_is_told():
    gone = _article(2, "ARTICOLO ABROGATO DALLA L. 11 AGOSTO 2014, N. 125", x=True, note="ARTICOLO ABROGATO DALLA L. 11 AGOSTO 2014, N. 125")
    act = _act(COOPERATION, _article(1, "Uno."), gone)
    idle, useful = dict(WHOLE, articles=["2"]), dict(WHOLE, articles=["1"])
    assert P.idle(act, {COOPERATION: [idle, useful]}) == [idle]
    assert not act["parts"][0]["articles"][0].get("x")
