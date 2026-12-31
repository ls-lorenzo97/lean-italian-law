"""The acts a regional comma names in words, with no article and no link (tools/regions/region_refs.py)."""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tools", "state"), os.path.join(ROOT, "tools", "regions")]

import region_refs as RR  # noqa: E402

L47, L241, D118 = "legge:1985-02-28;47", "legge:1990-08-07;241", "decreto.legislativo:2011-06-23;118"
LR17, LR3 = "legge.regionale.sardegna:1950-06-21;17", "legge.regionale.sardegna:2009-08-07;3"
OUT = RR.R.OUTSIDE


@pytest.fixture
def read(monkeypatch):
    """A function that reads a comma of a law of Sardegna: the acts found with no article, as (act, how, the words)."""
    for name in ("HREF_HOOK", "ACT_HOOK", "lead_in", "other_has", "historical", "TAG_COMMA_HOOK", "NAMES_ACT_HOOK", "comma_of", "check",
                 "clean", "extract", "CITING", "IX"):
        monkeypatch.setattr(RR.R, name, getattr(RR.R, name))
    monkeypatch.setattr(RR.stix, "load", lambda: {"acts": {}})
    monkeypatch.setattr(RR.region_index, "load", lambda: {
        "acts": {}, "src": {}, "dn": {("sardegna", "1950-06-21", "17"): LR17, ("sardegna", "2009-08-07", "3"): LR3},
        "yn": {("sardegna", "1950", "17"): [LR17], ("sardegna", "2009", "3"): [LR3]}})
    monkeypatch.setattr(RR.common, "models", lambda: [])
    monkeypatch.setattr(RR, "REG", RR.REG)
    RR.setup()
    known = dict.fromkeys((L47, L241, D118, LR17, LR3))
    monkeypatch.setattr(RR.R, "IX", {"acts": known, "by_dn": {}, "src": {}, "by_kyn": {
        ("legge", "1985", "47"): [L47], ("legge", "1990", "241"): [L241], ("decreto.legislativo", "2011", "118"): [D118]}})

    def one(t, links=(), every=False):
        tags = [[t.index(words), t.index(words) + len(words), href] for words, href in links]
        ctx = RR.R.Ctx({"key": "legge.regionale.sardegna:2015-01-01;1", "date": "2015-01-01", "status": ""}, 0, {"c": []}, set())
        ctx.texts = [t]
        RR.R.record_mentions(ctx, 0, t, tags)
        return [(r["key"], r["how"][0], t[r["item"][0]:r["item"][1]]) for r in RR.R.extract(ctx, 0, t, tags) if every or r["d"] is None]
    return one


@pytest.mark.parametrize("words, act", [
    ("legge 28 febbraio 1985, n. 47", L47), ("legge n. 241 del 1990", L241), ("d.lgs. 118/2011", D118),
    ("legge regionale 21 giugno 1950, n. 17", LR17), ("L.R. 21 giugno 1950, n. 17", LR17), ("l.r. n. 3/2009", LR3)])
def test_an_act_named_in_words_alone_is_a_reference_to_the_whole_act(words, act, read):
    # l.r. Puglia 14/2001, art. 32: "fatto salvo il conseguimento della sanatoria edilizia di cui alla legge 28 febbraio 1985, n. 47"
    assert read(f"Si applicano le procedure di cui alla {words} e successive modificazioni.") == [(act, "text-act", words)]


def test_the_act_an_article_belongs_to_is_not_named_a_second_time(read):
    assert read("Resta fermo l'articolo 5 della legge 28 febbraio 1985, n. 47.") == []
    assert read("Restano fermi gli articoli 5, comma 1, e 7 della l.r. n. 3/2009.") == []
    # "nonché alla": the second act is cited as a whole
    assert read("Ai sensi dell'articolo 5 della legge 28 febbraio 1985, n. 47, nonché della l.r. n. 3/2009.") == [
        (LR3, "text-act", "l.r. n. 3/2009")]


def test_an_act_named_twice_is_cited_twice(read):
    t = "Alla legge n. 241 del 1990 si rinvia. Resta ferma la legge n. 241 del 1990."
    assert [r[0] for r in read(t)] == [L241, L241]


def test_an_act_with_a_link_is_read_from_its_link_alone(read):
    to = "/it/legge/regione.sardegna/2009-08-07/3/main"
    words = "legge regionale 7 agosto 2009, n. 3"
    assert read(f"Si applica la {words}.", links=[(words, to)]) == [(LR3, "tag-act", words)]
    # a link on some of the words is a link on the act
    assert read(f"Si applica la {words}.", links=[("7 agosto 2009, n. 3", to)]) == [(LR3, "tag-act", "7 agosto 2009, n. 3")]


def test_the_law_that_converted_a_decree_is_not_cited(read):
    # as in the state laws: the decree is meant
    t = "Ai sensi del decreto-legge 1 gennaio 1985, n. 2, convertito, con modificazioni, dalla legge 28 febbraio 1985, n. 47."
    assert read(t) == [(OUT, "text-act", "decreto-legge 1 gennaio 1985, n. 2")]


def test_an_act_the_index_does_not_hold_is_set_aside_as_one_with_a_link_is(read):
    assert read("Si applica la legge regionale 1 agosto 1951, n. 99.") == [(OUT, "text-act", "legge regionale 1 agosto 1951, n. 99")]


def test_what_names_no_act_by_its_number_is_no_reference(read):
    for t in ("La medesima legge regionale disciplina i 5 casi.", "La legge regionale stabilisce 3 criteri.", "Il codice civile, 5 libri."):
        assert read(t) == [], t


def test_the_references_to_articles_stay_as_they_were(read):
    t = "Ai sensi dell'articolo 5 della legge 28 febbraio 1985, n. 47, della l.r. n. 3/2009 e dell'articolo 2."
    assert [r[1:] for r in read(t, every=True) if r[1] != "text-act"] == [("text", "5"), ("bare", "2")]
