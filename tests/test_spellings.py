"""Acts named in a spelling of their own: "del testo unico 31 agosto 1933, n. 1592", "della LR 18 maggio 1988, n. 21", "della legge n. 833/78"
(tools/state/spellings.py, tools/state/refs.py, tools/regions/region_refs.py)."""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tools", "regions"), os.path.join(ROOT, "tools", "state"), os.path.join(ROOT, "tools")]

import index as ixm  # noqa: E402
import refs as R  # noqa: E402
import region_index as RI  # noqa: E402
import region_refs as RR  # noqa: E402

NONE = (R.UNRES, R.OUTSIDE)
RD1592, RD195, RD99, RD448 = "regio.decreto:1933-08-31;1592", "regio.decreto:1900-03-22;195", "regio.decreto:1891-02-05;99", "regio.decreto:1908-02-06;150"
RD1443, RDL1036, RD51 = "regio.decreto:1927-07-29;1443", "regio.decreto.legge:1936-05-14;1036", "regio.decreto:1904-01-31;51"
DM565, DM164, DM320 = "decreto:1992-06-18;565", "decreto:1999-05-31;164", "decreto:2000-07-31;320"
L833, L148, L588, L142 = "legge:1978-12-23;833", "legge:1915-02-04;148", "legge:1962-06-11;588", "legge:1990-06-08;142"
DPR361, DPR602, DPR382 = (f"decreto.del.presidente.della.repubblica:{x}" for x in ("1957-03-30;361", "1973-09-29;602", "1980-07-11;382"))
D502, DL663, DLL597 = "decreto.legislativo:1992-12-30;502", "decreto.legge:1979-12-30;663", "decreto.legislativo.luogotenenziale:1946-04-26;597"
LR21, LR6, RR2, ST1, LR1 = ("legge.regionale.liguria:1988-05-18;21", "legge.regionale.liguria:2002-02-18;6", "regolamento.regionale.liguria:2006-04-24;2",
                            "legge.statutaria.regionale.liguria:2005-05-03;1", "legge.regionale.liguria:2005-01-31;1")
DPREG = "regolamento.regionale.friuli.venezia.giulia:2012-01-20;18"
TITLES = {DPR361: "Approvazione del testo unico delle leggi recanti norme per la elezione della Camera dei deputati."}


def act(key):
    kind, rest = key.split(":")
    date, number = rest.split(";")
    arts = {(n, 0, 0, 0): (False, {(c, 1): (False, "") for c in range(1, 20)}, "", {}) for n in range(1, 400)}
    return ixm.Act(kind, date, number, TITLES.get(key, ""), "live", "", [("", arts, len(arts), 0)])


ACTS = {k: act(k) for k in (RD1592, RD195, RD99, RD448, RD1443, RDL1036, RD51, DM565, DM164, DM320, L833, L148, L588, L142, DPR361, DPR602, DPR382, D502, DL663,
                            DLL597, LR21, LR6, RR2, ST1, LR1, DPREG)}


@pytest.fixture
def cited(monkeypatch):
    """The act that the words after "articolo 14" name, in a law of the State or of a Region."""
    by_dn, by_kyn, dn, yn = {}, {}, {}, {}
    for k, a in ACTS.items():
        by_dn.setdefault((a.date, a.number), []).append(k)
        by_kyn.setdefault((a.kind, a.date[:4], a.number), []).append(k)
        if k.startswith("legge.regionale"):
            dn["liguria", a.date, a.number] = k
            yn.setdefault(("liguria", a.date[:4], a.number), []).append(k)
    regs = RI.regulations({k: a for k, a in ACTS.items() if k.startswith("regolamento.")})
    monkeypatch.setattr(RR, "REG", {"acts": {k: a for k, a in ACTS.items() if "regionale" in k}, "dn": dn, "yn": yn, **regs})
    monkeypatch.setattr(R, "IX", {"acts": ACTS, "by_dn": by_dn, "by_kyn": by_kyn})

    def one(words, key="legge:2001-02-02;7", link=None):
        monkeypatch.setattr(R, "ACT_HOOK", RR.act_hook if "regionale" in key else None)
        t = f"Si applica l'articolo 14 {words}, e successive modifiche."
        ctx = R.Ctx({"key": key, "date": key.split(":")[1][:10]}, 0, {}, set())
        ctx.texts = [t]
        got = [r for r in R.extract(ctx, 0, t, [[14, 25, link]] if link else []) if r["d"] == (14, 0, 0, 0)]
        assert len(got) == 1
        return got[0]["key"]
    return one


@pytest.mark.parametrize("words, key", [
    # the text that a decree approves, by the day and number of the decree: r.d. 453/1913, art. 219; d.P.R. 1739/1961, art. 1
    ("del testo unico 31 agosto 1933, n. 1592", RD1592), ("del T. U. 31 agosto 1933, n. 1592", RD1592), ("del TU 31 agosto 1933, n. 1592", RD1592),
    ("del testo unico delle leggi sull'istruzione superiore 31 agosto 1933, n. 1592", RD1592), ("del testo unico del 31 agosto 1933, n. 1592", RD1592),
    ("del testo unico della legge 22 marzo 1900, n. 195", RD195), ("della legge (testo unico) 31 gennaio 1904, n. 51", RD51),
    ("del regolamento 5 febbraio 1891, n. 99", RD99), ("del regolamento generale 5 febbraio 1891, n. 99", RD99),
    # l. 53/1990, art. 1: the year and the number, and a title that says so
    ("del testo unico n. 361 del 1957", DPR361),
    # a decree of a minister, in the series of the Gazzetta: d.m. 219/2001, art. 1
    ("del decreto ministeriale 18 giugno 1992, n. 565", DM565), ("del decreto del Ministro delle finanze 31 maggio 1999, n. 164", DM164),
    ("del decreto 31 luglio 2000, n. 320", DM320), ("del decreto interministeriale 31 luglio 2000, n. 320", DM320),
    # a law with words of its matter: r.d. 718/1926, art. 5
    ("della legge comunale e provinciale 4 febbraio 1915, n. 148", L148), ("della legge statale 8 giugno 1990, n. 142", L142),
    # the number before the day, the year in two figures, "numero"
    ("del decreto del Presidente della Repubblica n. 602 del 29 settembre 1973", DPR602), ("della legge n. 833/78", L833), ("della legge n. 833 del 1978", L833),
    ("del decreto del Presidente della Repubblica n. 382/80", DPR382), ("del D.L.vo 502/92", D502), ("del D.L.gs. n. 502/92", D502), ("del dpr 382/80", DPR382),
    ("legge numero 588/1962", L588), ("della precitata legge 8 giugno 1990, n. 142", L142),
    # letters with no dots: l.r. Sicilia 54/1956, art. 80
    ("del RD 29 luglio 1927, n. 1443", RD1443), ("del regio-decreto 29 luglio 1927, n. 1443", RD1443), ("del RDL 14 maggio 1936, n. 1036", RDL1036),
    ("del DL 30 dicembre 1979, n. 663", DL663), ("del DLL 26 aprile 1946, n. 597", DLL597)])
def test_an_act_named_in_another_spelling(words, key, cited):
    assert cited(words) == key


@pytest.mark.parametrize("words, key", [
    ("della LR 18 maggio 1988, n. 21", LR21), ("della lr n. 21/1988", LR21), ("della legge-regionale n. 21/1988", LR21), ("della legge, regionale 18 maggio 1988, n. 21", LR21),
    # l.r. Lazio 4/2025, art. 35; r.r. Umbria 12/2015, art. 1
    ("della medesima l.r. 6/2002", LR6), ("della stessa L.R. n. 6/2002", LR6), ("della sopracitata legge regionale 18 febbraio 2002, n. 6", LR6),
    ("del regolamento 24 aprile 2006, n. 2/R", RR2),
    ("della legge statutaria 1/2005", ST1), ("della legge statutaria 3 maggio 2005, n. 1", ST1), ("della l.r. 1/2005", LR1),
    ("del RD 29 luglio 1927, n. 1443", RD1443), ("della stessa l. 833/1978", L833)])
def test_the_law_of_a_region_does_too(words, key, cited):
    assert cited(words, "legge.regionale.liguria:2015-02-02;7") == key


@pytest.mark.parametrize("words", [
    "del regolamento emanato con DPReg. 018/2012", "del decreto del Presidente della Regione n. 20 gennaio 2012, n. 018/Pres.", "del DPReg 20 gennaio 2012, n. 018/Pres.",
    "del decreto Presidente della Regione n. 18/2012"])
def test_a_decree_of_the_president_of_the_region(words, cited):
    assert cited(words, "legge.regionale.friuli.venezia.giulia:2015-02-02;7") == DPREG


@pytest.mark.parametrize("words", [
    # the act named is not the one of the day and number
    "del regolamento di attuazione della legge 8 giugno 1990, n. 142", "del decreto di recepimento della direttiva 8 giugno 1990, n. 142",
    "del decreto ministeriale adottato ai sensi dell'articolo 3 della legge 8 giugno 1990, n. 142", "della legge della Regione Liguria 18 maggio 1988, n. 21",
    # no act of that day and number, a day alone, another kind of act
    "del testo unico 31 agosto 1934, n. 1592", "del decreto ministeriale 18 giugno 1992", "del decreto ministeriale 8 giugno 1990, n. 142",
    "del regolamento (CE) n. 833/78", "del regolamento 2017/625/UE", "del testo unico n. 602 del 1973", "del decreto n. 833/78", "del decreto 22/4/2022"])
def test_what_is_not_told_for_sure_is_left(words, cited):
    assert cited(words) in NONE


def test_a_link_names_the_act_where_the_words_do_not_find_it(cited):
    # l.r. Umbria 57/1980: "art. 27 del RD 29 luglio 1927, n. 14 43"; l.r. Puglia 14/2001, art. 22: "medesima l. 10/1999", a law of the Region
    for words in ("del RD 29 luglio 1927, n. 14 43", "della medesima l. 10/1999"):
        assert cited(words, link="/akn/it/act/regioDecreto/stato/1927-07-29/1443/!main#art_14") == RD1443
        assert cited(words) == R.UNRES
    assert cited("D.L.vo 999/92") == R.UNRES  # not an article of the act that speaks


def test_the_year_in_two_figures_is_before_the_act_that_says_it(cited):
    assert cited("della legge n. 148/15", "regio.decreto:1926-04-15;718") == L148
    assert cited("della legge n. 148/15", "legge:2020-04-15;18") in NONE  # l. 148/2015


def test_after_and_the_act_is_a_second_thing(cited):
    # "ai sensi dell'articolo 14 e del testo unico 31 agosto 1933, n. 1592"
    assert cited("e del testo unico 31 agosto 1933, n. 1592") in (*NONE, R.SELF)
