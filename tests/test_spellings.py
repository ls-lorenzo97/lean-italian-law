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
    ("del decreto del Presidente della Repubblica n. 602, del 1973", DPR602), ("del decreto del Presidente della Repubblica n. 382/80", DPR382), ("del D.L.vo 502/92", D502), ("del D.L.gs. n. 502/92", D502), ("del dpr 382/80", DPR382),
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


# --- by the name alone ------------------------------------------------------------------------

RD12, RD1611, DPR156, DPR43, D14, L89 = ("regio.decreto:1941-01-30;12", "regio.decreto:1933-10-30;1611", "decreto.del.presidente.della.repubblica:1973-03-29;156",
                                         "decreto.del.presidente.della.repubblica:1973-01-23;43", "decreto.legislativo:2019-01-12;14", "legge:1913-02-16;89")
D141, D117, D10, D173, D174, D175, D33 = (f"decreto.legislativo:{x}" for x in ("2026-08-05;141", "2026-06-19;117", "2026-01-19;10", "2024-11-05;173", "2024-11-05;174", "2024-11-14;175",
                                                                              "2025-03-24;33"))
RD148, RD645, RD795 = "regio.decreto:1915-02-04;148", "regio.decreto:1936-02-27;645", "regio.decreto:1910-08-09;795"
D385, RD773, RD1265 = "decreto.legislativo:1993-09-01;385", "regio.decreto:1931-06-18;773", "regio.decreto:1934-07-27;1265"


@pytest.fixture
def named(cited, monkeypatch):
    monkeypatch.delitem(R.IX["by_dn"], ("1915-02-04", "148"))
    for k in (RD148, RD645, RD795, RD12, RD1611, DPR156, DPR43, D14, L89, D141, D117, D10, D173, D174, D175, D33, D385, RD773, RD1265):
        monkeypatch.setitem(R.IX["acts"], k, act(k))
        monkeypatch.setitem(R.IX["by_dn"], (act(k).date, act(k).number), [k])
    return cited


@pytest.mark.parametrize("words, key", [
    # d.lgs. 147/2020, art. 38; d.lgs. 385/1993, art. 39
    ("del codice della crisi e dell'insolvenza", D14), ("del codice della crisi d'impresa e dell'insolvenza", D14), ("del codice della crisi", D14),
    # l. 161/2017, art. 35; l. 392/1951, art. 8; l. 154/2001, art. 4
    ("dell'ordinamento giudiziario, di cui al regio decreto 30 gennaio 1941, n. 12", RD12), ("dell'ordinamento giudiziario approvato con regio decreto 30 gennaio 1941, n. 12", RD12),
    ("dell'Ordinamento giudiziario approvato con R. decreto 30 gennaio 1941, n. 12", RD12), ("dell'ordinamento giudiziario", RD12),
    ("dell'ordinamento penitenziario, di cui alla legge 26 luglio 1975, n. 354", R.OUTSIDE),
    ("dell'ordinamento degli ufficiali giudiziari, approvato con decreto del Presidente della Repubblica 29 marzo 1973, n. 156", DPR156),
    # d.P.R. 655/1982, art. 149; d.l. 77/2021, art. 11; d.P.R. 1096/1956, art. 7; d.m. 254/1994, art. 2
    ("del codice postale", DPR156), ("del codice postale e delle telecomunicazioni", DPR156),
    ("del testo unico delle leggi e delle norme giuridiche sulla rappresentanza e difesa in giudizio dello Stato e sull'ordinamento dell'Avvocatura dello Stato", RD1611),
    ("del testo unico delle leggi sull'istruzione superiore", RD1592), ("del testo unico sull'istruzione superiore", RD1592), ("del testo unico delle leggi sulla istruzione superiore", RD1592),
    ("del testo unico delle disposizioni legislative in materia doganale", DPR43), ("della legge notarile", L89),
    ("del t.u. bancario", D385), ("del T.U. bancario", D385), ("del t.u.l.p.s.", RD773), ("del testo unico sulle leggi sanitarie", RD1265),
    # d.lgs. 33/2025, artt. 54, 195; d.lgs. 173/2024, art. 69-quaterdecies; d.lgs. 141/2026, art. 6
    ("del testo unico delle disposizioni legislative in materia di adempimenti e accertamento", D141), ("del testo unico in materia di adempimenti e accertamento", D141),
    ("del testo unico delle disposizioni legislative in materia di imposte sui redditi", D117),
    ("del testo unico delle disposizioni legislative in materia di imposta sul valore aggiunto", D10),
    ("del testo unico delle sanzioni tributarie amministrative e penali", D173), ("del testo unico dei tributi erariali minori", D174),
    ("del testo unico della giustizia tributaria", D175), ("del testo unico in materia di versamenti e di riscossione", D33),
    # l'articolo 118 of 500 decrees that joined Communes
    ("della legge comunale e provinciale, testo unico 4 febbraio 1915, n. 148", RD148), ("della legge comunale e provinciale (testo unico 4 febbraio 1915, n. 148)", RD148)])
def test_an_act_by_its_name(words, key, named):
    assert named(words, "legge:2026-10-02;7") == key


@pytest.mark.parametrize("words, key", [
    # l. 213/1997, art. 3-ter; d.lgs. 122/2026, art. 2
    ("del regolamento di cui al decreto del Ministro delle finanze 31 maggio 1999, n. 164", DM164),
    ("del regolamento adottato con decreto del Ministro delle finanze, di concerto con il Ministro del tesoro, 31 maggio 1999, n. 164", DM164),
    ("del regolamento per i centri di assistenza, di cui al decreto ministeriale 31 maggio 1999, n. 164", DM164),
    ("del regolamento di cui al decreto del Ministro delle finanze 31 maggio 1999", R.UNRES), ("del regolamento di cui al decreto del Ministro delle finanze n. 164 del 1999", R.UNRES)])
def test_a_regulation_by_the_decree_of_the_minister(words, key, cited):
    assert cited(words) == key


@pytest.mark.parametrize("words, before, key", [
    # the act that had the name before: r.d. 645/1936 (l. 1966/218, art. 71), r.d. 795/1910; for the others it is not told
    ("del codice postale", "legge:1968-02-09;117", RD645), ("del codice postale e delle telecomunicazioni", "legge:1942-10-18;1408", RD645),
    ("del codice postale", "legge:1930-07-25;1147", R.UNRES),
    ("del testo unico delle leggi sull'istruzione superiore", "legge:1922-07-25;1147", RD795), ("del testo unico delle leggi sull'istruzione superiore", "legge:1905-07-25;1147", R.UNRES),
    ("dell'ordinamento giudiziario", "legge:1930-07-25;1147", R.UNRES),
    ("dell'ordinamento giudiziario militare", "legge:2001-02-02;7", R.UNRES), ("del codice della crisi climatica", "legge:2026-02-02;7", R.UNRES),
    ("del testo unico delle leggi sull'istruzione elementare", "legge:2001-02-02;7", R.UNRES),
    ("del testo unico delle disposizioni legislative in materia postale", "legge:2001-02-02;7", R.UNRES)])
def test_a_name_that_says_another_act(words, before, key, named):
    assert named(words, before) == key
