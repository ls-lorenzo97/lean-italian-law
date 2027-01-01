"""The acts a regional comma names in words, with no article and no link (tools/regions/region_refs.py)."""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tools", "state"), os.path.join(ROOT, "tools", "regions")]

import region_refs as RR  # noqa: E402

L47, L241, D118 = "legge:1985-02-28;47", "legge:1990-08-07;241", "decreto.legislativo:2011-06-23;118"
LR17, LR3 = "legge.regionale.sardegna:1950-06-21;17", "legge.regionale.sardegna:2009-08-07;3"
LP5 = "legge.provinciale.provincia.trento:2006-08-07;5"
OUT = RR.R.OUTSIDE


@pytest.fixture
def read(monkeypatch):
    """A function that reads a comma of a law of Sardegna: the acts found with no article, as (act, how, the words)."""
    for name in ("HREF_HOOK", "ACT_HOOK", "lead_in", "other_has", "historical", "TAG_COMMA_HOOK", "NAMES_ACT_HOOK", "comma_of", "check",
                 "clean", "extract", "choose_part", "CITING", "IX", "coded_links", "parsed"):
        monkeypatch.setattr(RR.R, name, getattr(RR.R, name))
    monkeypatch.setattr(RR.stix, "load", lambda: {"acts": {}})
    monkeypatch.setattr(RR.region_index, "load", lambda clauses=None: {
        "acts": {}, "src": {}, "dn": {("sardegna", "1950-06-21", "17"): LR17, ("sardegna", "2009-08-07", "3"): LR3,
                                      ("provincia.trento", "2006-08-07", "5"): LP5},
        "yn": {("sardegna", "1950", "17"): [LR17], ("sardegna", "2009", "3"): [LR3]}, "short": {"legge provinciale sulla scuola": LP5}})
    monkeypatch.setattr(RR.common, "models", lambda: [])
    monkeypatch.setattr(RR, "REG", RR.REG)
    RR.setup()
    known = dict.fromkeys((L47, L241, D118, LR17, LR3, LP5))
    monkeypatch.setattr(RR.R, "IX", {"acts": known, "by_dn": {}, "src": {}, "by_kyn": {
        ("legge", "1985", "47"): [L47], ("legge", "1990", "241"): [L241], ("decreto.legislativo", "2011", "118"): [D118]}})

    def one(t, links=(), every=False, own="legge.regionale.sardegna"):
        tags = [[t.index(words), t.index(words) + len(words), href] for words, href in links]
        ctx = RR.R.Ctx({"key": f"{own}:2015-01-01;1", "date": "2015-01-01", "status": ""}, 0, {"c": []}, set())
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


@pytest.mark.parametrize("words, acts", [
    # l.r. Emilia-Romagna 3/1999, art. 241: "delle leggi regionali 31 gennaio 1975, n. 12, 24 marzo 1975, n. 18, ... e 13 marzo 1979, n. 7"
    ("leggi regionali 21 giugno 1950, n. 17, 1 agosto 1951, n. 99 e 7 agosto 2009, n. 3",
     [(LR17, "leggi regionali 21 giugno 1950, n. 17"), (OUT, "1 agosto 1951, n. 99"), (LR3, "7 agosto 2009, n. 3")]),
    ("leggi regionali n. 17/1950 e 3/2009", [(LR17, "leggi regionali n. 17/1950"), (LR3, "3/2009")]),
    ("LL.RR. n. 17 del 1950 e n. 3 del 2009", [(LR17, "LL.RR. n. 17 del 1950"), (LR3, "n. 3 del 2009")]),
    ("leggi 28 febbraio 1985, n. 47 (Condono edilizio, n. 5), e 7 agosto 1990, n. 241",
     [(L47, "leggi 28 febbraio 1985, n. 47"), (L241, "7 agosto 1990, n. 241")]),
    ("leggi 28 febbraio 1985, n. 47 \u00abNorme\u00bb; 7 agosto 1990, n. 241", [(L47, "leggi 28 febbraio 1985, n. 47"), (L241, "7 agosto 1990, n. 241")]),
    ("l.r. 17/1950 e 3/2009", [(LR17, "l.r. 17/1950"), (LR3, "3/2009")]),
    ("leggi 28/2/1985, n. 47 e 241/90", [(L47, "leggi 28/2/1985, n. 47"), (L241, "241/90")])])
def test_each_act_of_a_list_is_named_by_its_own_number(words, acts, read):
    assert read(f"Sono fatte salve le {words}, nonch\u00e9 5 regolamenti.") == [(act, "text-act", said) for act, said in acts]


@pytest.mark.parametrize("words, act", [
    # l.r. Calabria 31/1975, art. 19: "di cui all'art. 112 del decreto legislativo 25/2/1995, n. 77"
    ("legge 28/2/1985, n. 47", L47), ("L. 28-2-85, n. 47", L47), ("legge 28. 02. 1985 n. 47", L47), ("legge n. 47 del 28/2/1985", L47),
    ("legge n. 47 del 28 febbraio 1985", L47), ("legge 47/85", L47), ("L. n. 241/90", L241), ("legge 241 del 1990", L241),
    ("d.lgs. 23.6.2011, n. 118", D118), ("legge n. n. 241/1990", L241),
    ("L.R. 21/ 6/ 1950, n. 17", LR17), ("l.r. n. 17 del 21.6.1950", LR17), ("legge regionale 3 del 2009", LR3)])
def test_a_date_in_figures_and_a_short_year_name_an_act_too(words, act, read):
    assert read(f"Si applicano le procedure di cui alla {words} e successive modificazioni.") == [(act, "text-act", words)]
    assert read(f"Resta fermo l'articolo 5 della {words}.", every=True) == [(act, "text", "5")]


def test_figures_that_are_no_date_name_no_act(read):
    for words in ("L. 241.90", "legge 12/47/85", "L. 47 del bilancio", "legge n. 47/8"):
        assert read(f"Si applicano le procedure di cui alla {words} e successive modificazioni.") in ([], [(OUT, "text-act", words)]), words


def test_a_number_after_a_list_that_names_no_act_ends_it(read):
    t = "Sono fatte salve le leggi regionali 21 giugno 1950, n. 17, e 3 deliberazioni; entro il 7 agosto 2009 si provvede."
    assert read(t) == [(LR17, "text-act", "leggi regionali 21 giugno 1950, n. 17")]
    # the numbers of the capitoli of a budget are not those of laws
    assert read("Le leggi regionali 3/2009 e i capitoli 17/1950.") == [(LR3, "text-act", "leggi regionali 3/2009")]
    # one law, and a date that is not of a law
    assert read("La legge regionale 7 agosto 2009, n. 3, e la deliberazione 21 giugno 1950, n. 17.") == [
        (LR3, "text-act", "legge regionale 7 agosto 2009, n. 3")]


def test_an_act_of_a_list_with_a_link_is_read_from_its_link(read):
    t = "Sono fatte salve le leggi regionali 21 giugno 1950, n. 17 e 7 agosto 2009, n. 3."
    assert sorted(read(t, links=[("7 agosto 2009, n. 3", "/it/legge/regione.sardegna/2009-08-07/3/main")])) == sorted([
        (LR17, "text-act", "leggi regionali 21 giugno 1950, n. 17"), (LR3, "tag-act", "7 agosto 2009, n. 3")])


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


def test_a_law_of_trento_named_by_its_short_title_alone_is_a_reference_to_the_whole_law(read):
    # l.p. Trento 7/1997: "Resta fermo quanto disposto dalla legge provinciale sulla scuola 2006 per il reclutamento dei dirigenti"
    t, own = "nel rispetto della legge provinciale sulla scuola 2006 e della legge provinciale sulla scuola.", "legge.provinciale.provincia.trento"
    assert read(t, own=own) == [(LP5, "text-act", "legge provinciale sulla scuola 2006"), (LP5, "text-act", "legge provinciale sulla scuola")]
    assert read(t) == []
    assert read("l'articolo 5 della legge provinciale sulla scuola", own=own) == []


def test_the_short_title_after_the_law_is_not_named_a_second_time(read):
    # l.p. Trento 5/2007: "dalla legge provinciale 27 giugno 2005, n. 8 (legge provinciale sulla polizia locale 2005), dalla legge ..."
    own = "legge.provinciale.provincia.trento"
    law = "legge provinciale 7 agosto 2006, n. 5"
    assert read(f"previsti dalla {law} (legge provinciale sulla scuola 2006), e", own=own) == [(LP5, "text-act", law)]
    assert read(f"dall'articolo 5 della {law} (legge provinciale sulla scuola 2006), e", own=own) == []
    assert read(f"dalla {law}, e (legge provinciale sulla scuola 2006)", own=own) == [
        (LP5, "text-act", law), (LP5, "text-act", "legge provinciale sulla scuola 2006")]
