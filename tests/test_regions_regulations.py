"""The regional regulations that a regional comma cites (tools/regions/region_index.py, region_refs.py)."""
import gzip
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tools", "state"), os.path.join(ROOT, "tools", "regions")]

import puglia  # noqa: E402
import region_index as RI  # noqa: E402
import region_refs as RR  # noqa: E402

OUT = RR.R.OUTSIDE
LAZ1, LAZ9 = "regolamento.regionale.lazio:2002-09-06;1", "legge.regionale.lazio:2002-09-06;1"
FVG = "regolamento.regionale.friuli.venezia.giulia:2005-12-29;463"
BZ4, BZ29 = "decreto.presidente.provincia.provincia.bolzano:2013-02-01;4", "regolamento.provinciale.provincia.bolzano:1992-07-21;29"
TN6, TN8 = "decreto.presidente.provincia.provincia.trento:2004-06-22;6-16/Leg", "decreto.presidente.giunta.provinciale.provincia.trento:2000-05-08;7-25/Leg."
PIE10, SIC12 = "regolamento.regionale.piemonte:2007-10-29;10", "regolamento.regionale.sicilia:1999-10-28;12"
LAZ4 = "legge.regionale.lazio:2003-05-06;4"
TWO = ("regolamento.regionale.lazio:1990-01-02;7", "regolamento.regionale.lazio:1990-11-03;7")


@pytest.fixture
def index(monkeypatch, tmp_path):
    acts = []
    for k in (LAZ1, LAZ9, LAZ4, FVG, BZ4, BZ29, TN6, TN8, PIE10, SIC12, *TWO):
        date, number = k.split(":")[1].split(";")
        acts.append({"key": k, "date": date, "number": number, "title": "T", "status": "live", "status_note": "", "source": "", "version": "",
                     "parts": [{"name": "", "articles": [{"e": f"art_{n}", "n": f"Art. {n}", "d": [n, 0, 0, 0], "h": "", "c": [{"n": "", "e": "c", "t": "Testo."}]} for n in range(1, 4)]}]})
    p = tmp_path / "lazio.jsonl.gz"
    with gzip.open(p, "wt") as f:
        f.writelines(json.dumps(a) + "\n" for a in acts)
    monkeypatch.setattr(RI.common, "models", lambda: [str(p)])
    return RI.build()


@pytest.fixture
def read(monkeypatch, index):
    for name in ("HREF_HOOK", "ACT_HOOK", "lead_in", "other_has", "historical", "TAG_COMMA_HOOK", "NAMES_ACT_HOOK", "comma_of", "check",
                 "clean", "extract", "choose_part", "CITING", "IX", "coded_links", "parsed"):
        monkeypatch.setattr(RR.R, name, getattr(RR.R, name))
    monkeypatch.setattr(RR.stix, "load", lambda: {"acts": {}})
    monkeypatch.setattr(RR.region_index, "load", lambda clauses=None: index)
    monkeypatch.setattr(RR.common, "models", lambda: [])
    monkeypatch.setattr(RR, "REG", RR.REG)
    RR.setup()
    monkeypatch.setattr(RR.R, "IX", {"acts": index["acts"], "by_dn": {}, "src": {}, "by_kyn": {}})

    def one(t, own, tags=()):
        ctx = RR.R.Ctx({"key": f"{own}:2015-01-01;1", "date": "2015-01-01", "status": ""}, 0, {"c": []}, set())
        ctx.texts = [t]
        tags = RR.R.coded_links(t, tags, ctx)
        RR.R.record_mentions(ctx, 0, t, tags)
        return [(r["key"], r["d"] and r["d"][0]) for r in RR.R.extract(ctx, 0, t, tags)]
    return one


LZ, FV, BZ, TN, PI = "legge.regionale.lazio", "legge.regionale.friuli.venezia.giulia", "legge.provinciale.provincia.bolzano", "legge.provinciale.provincia.trento", "legge.regionale.piemonte"


@pytest.mark.parametrize("own, words, act", [
    # Lazio r.r. 27/2008, r.r. 13/2022
    (LZ, "regolamento regionale 6 settembre 2002, n. 1", LAZ1), (LZ, "r.r. 1/2002", LAZ1), (LZ, "r.r. n. 1/2002", LAZ1), (LZ, "Reg. reg.6 settembre 2002, n. 1", LAZ1),
    (LZ, "regolamento regionale n. 1 del 2002", LAZ1), (LZ, "citato regolamento regionale n. 1/2002", LAZ1),
    # Puglia l.r. 7/2007, r.r. 7/2008
    (LZ, "regol. reg. 1/2002", LAZ1), (LZ, "Regol. Reg. n. 1/2002", LAZ1), (LZ, "Reg. Regionale n. 1/2002", LAZ1),
    # the law of the same day and number
    (LZ, "legge regionale 6 settembre 2002, n. 1", LAZ9), (LZ, "l.r. 1/2002", LAZ9),
    # two of the same year and number: the day tells
    (LZ, "regolamento regionale n. 7/1990", OUT), (LZ, "regolamento regionale 3 novembre 1990, n. 7", TWO[1]),
    # Friuli-Venezia Giulia: a regulation is a decree of the President of the Region, with a zero before its number
    (FV, "decreto del Presidente della Regione 29 dicembre 2005, n. 0463/Pres.", FVG), (FV, "decreto del Presidente della Regione 29 dicembre 2005, n. 463", FVG),
    (FV, "D.P.Reg. 29 dicembre 2005, n. 0463/Pres.", FVG), (FV, "decreto del Presidente della Regione n. 0463/Pres. del 29 dicembre 2005", FVG),
    (FV, "decreto del Presidente della Regione n. 463/2005", FVG), (FV, "decreto del Presidente della Regione n. 0463/Pres./2005", FVG),
    # the Provinces
    (BZ, "decreto del Presidente della Provincia 1\u00b0 febbraio 2013, n. 4", BZ4), (BZ, "decreto del Presidente della giunta provinciale 21 luglio 1992, n. 29", BZ29),
    (TN, "d.P.P. 22 giugno 2004, n. 6-16/Leg", TN6), (TN, "decreto del Presidente della Provincia 22 giugno 2004, n. 6-16/Leg.", TN6), (TN, "d.p.p. n. 6-16/Leg del 2004", TN6),
    (TN, "decreto del Presidente della Giunta provinciale 8 maggio 2000, n. 7-25/Legisl.", TN8), (TN, "d.P.P. 22 giugno 2004, n. 6-17/Leg", OUT),
    # Piemonte: the decree that gives a regulation has its number, with "/R"
    (PI, "decreto del Presidente della Giunta regionale 29 ottobre 2007, n. 10/R", PIE10), (PI, "regolamento regionale 29 ottobre 2007, n. 10/R", PIE10),
    ("legge.regionale.sicilia", "decreto del Presidente della Regione 28 ottobre 1999, n. 12", SIC12)])
def test_a_regulation_is_found_by_its_day_or_year_and_its_number(own, words, act, read):
    assert read(f"Si applica l'articolo 2 del {words}.", own) == [(act, 2)]
    assert read(f"Si applica il {words}, e successive modificazioni.", own) == [(act, None)]


@pytest.mark.parametrize("words", [
    # Friuli-Venezia Giulia l.r. 4/2008, d.P.Reg. 9/2016: the regulation by its title, and then the decree that gives it
    "regolamento per la concessione di contributi alle imprese, emanato con decreto del Presidente della Regione 29 dicembre 2005, n. 0463/Pres.",
    "Regolamento di cui al decreto del Presidente della Regione 463/2005", "regolamento approvato con D.P.Reg. 29 dicembre 2005, n. 0463/Pres."])
def test_a_regulation_named_by_its_title_is_the_one_of_the_decree_that_gives_it(words, read):
    assert read(f"Si applica l'articolo 2 del {words}.", FV) == [(FVG, 2)]


@pytest.mark.parametrize("own, words", [
    # a decree that is no regulation of the region, of another day than the regulation of the same number and year
    (PI, "decreto del Presidente della Giunta regionale 30 ottobre 2007, n. 10"), (LZ, "decreto del Presidente della Giunta regionale 7 settembre 2002, n. 1"),
    # the regulation of a region that the words do not name as one of this Province
    (TN, "regolamento regionale 6 settembre 2002, n. 1"), (LZ, "regolamento regionale 6 settembre 2003, n. 1")])
def test_another_act_of_the_same_number_is_not_the_regulation(own, words, read):
    assert read(f"Si applica l'articolo 2 del {words}.", own) == [(OUT, 2)]


@pytest.mark.parametrize("own, words, acts", [
    # Campania l.r. 6/2026, Puglia l.r. 53/2017, Friuli-Venezia Giulia d.P.Reg. 9/2016
    (LZ, "regolamenti regionali 6 settembre 2002, n. 1 e 3 novembre 1990, n. 7", [LAZ1, TWO[1]]), (LZ, "Regolamenti Regionali nn. 1/2002 e 5/2008", [LAZ1, OUT]),
    (FV, "decreti del Presidente della Regione 3 luglio 2001, n. 0244/Pres., 29 dicembre 2005, n. 0463/Pres. e 11 settembre 2002, n. 0269/Pres.", [OUT, FVG, OUT]),
    (PI, "decreti del Presidente della Giunta regionale 29 ottobre 2007, n. 10/R e 2 luglio 1975, n. 2601", [PIE10, OUT]),
    (TN, "decreti del Presidente della Provincia 22 giugno 2004, n. 6-16/Leg e 1\u00b0 ottobre 2008, n. 42-149/Leg", [TN6, OUT])])
def test_each_regulation_of_a_list_is_read(own, words, acts, read):
    assert read(f"Sono fatti salvi i {words}, e successive modificazioni.", own) == [(k, None) for k in acts]


def test_the_index_of_regulations_is_apart_from_that_of_the_laws(index):
    assert index["dn"] == {("lazio", "2002-09-06", "1"): LAZ9, ("lazio", "2003-05-06", "4"): LAZ4}
    assert index["yn"] == {("lazio", "2002", "1"): [LAZ9], ("lazio", "2003", "4"): [LAZ4]}
    assert index["rdn"]["lazio", "2002-09-06", "1"] == LAZ1 and index["ryn"]["lazio", "1990", "7"] == list(TWO)
    assert index["rdn"]["provincia.trento", "2004-06-22", "6-16"] == TN6


UMB1, PUG3, MAR2, LIG1 = (f"regolamento.regionale.{x}" for x in ("umbria:1982-02-02;1", "puglia:1974-05-06;3", "marche:1973-07-13;2", "liguria:1973-08-20;1"))
TN1 = "decreto.presidente.giunta.provinciale.provincia.trento:1987-01-26;1-41/Leg"
_TN_PAGE = "/leggi-e-archivi/codice-provinciale/archivio/Pages/"


@pytest.mark.parametrize("href, key, frag", [
    # Umbria and Piemonte: a URN with the day or with the year alone, and the version after "@"
    ("urn:nir:regione.umbria:regolamento:1982;1#art9-com8", UMB1, "art_9-com8"), ("urn:nir:regione.umbria:regolamento:1982-02-02;1", UMB1, ""),
    ("http://arianna.consiglioregionale.piemonte.it/regolafo/dettaglioRegolamento.do?urnRegolamento=urn:nir:regione.piemonte:regolamento:2007-10-29;10@2009-08-07#art3-com1",
     PIE10, "art_3-com1"),
    # the date of the link is not that of the regulation: its year and number are of one alone
    ("urn:nir:regione.umbria:regolamento:1982-02-20;1", UMB1, ""),
    ("//bussolanormativa.consiglio.puglia.it/public/leges/azione.asp?K=1974RV3#art38", PUG3, "art_38"),
    ("https://www.consiglio.marche.it/banche_dati_e_documentazione/leggi/trova.php?info=regolamento:1973;2", MAR2, ""),
    ("https://www.consiglio.marche.it/banche_dati_e_documentazione/leggi/trova.php?info=regolamento:1973-07-13;2&art=6", MAR2, "art_6"),
    ("/it/regolamento/regione.liguria/1973-08-20/1/main#art8-com1", LIG1, "art_8-com1"),
    (_TN_PAGE + "Decreto del presidente della giunta provinciale 26 gennaio 1987, n. 1-41Legisl_1431.aspx", TN1, ""),
    (_TN_PAGE + "Decreto del presidente della provincia 22 giugno 2004, n. 6-16Leg_8046.aspx", TN6, ""),
    # not held: a regulation of the European Communities, one of the Council, one of another number
    ("urn:nir:comunita.europee:regolamento:1978;1360", OUT, ""), ("/it/regolamento.consiglio/regione.liguria/1973-08-20/1/main", OUT, ""),
    ("urn:nir:regione.umbria:regolamento:1982;7", OUT, "")])
def test_a_link_to_a_regulation(href, key, frag, monkeypatch):
    keys = (UMB1, PUG3, MAR2, LIG1, TN1, TN6, PIE10, *TWO)
    monkeypatch.setattr(RR, "REG", {"acts": dict.fromkeys(keys), "dn": {}, "yn": {}, **RI.regulations(keys)})
    monkeypatch.setattr(RR.R, "resolve_key", lambda *a: None)
    assert RR.href_hook(href)[:2] == (key, frag)


@pytest.mark.parametrize("page, key", [
    ("Decreto del presidente della repubblica 31 agosto 1972, n. 670_391.aspx", ("decreto.del.presidente.della.repubblica", "1972-08-31", "670")),
    ("Decreto legislativo 16 dicembre 1993, n. 592_470.aspx", ("decreto.legislativo", "1993-12-16", "592")),
    ("Legge 11 marzo 1972, n. 118_440.aspx", ("legge", "1972-03-11", "118"))])
def test_the_archive_of_trento_holds_acts_of_the_state(page, key, monkeypatch):
    monkeypatch.setattr(RR, "REG", {"acts": {}, "dn": {}, "yn": {}, **RI.regulations(())})
    monkeypatch.setattr(RR.R, "resolve_key", lambda kind, date, year, n: (kind, date, n))
    assert RR.href_hook(_TN_PAGE + page)[0] == key


@pytest.mark.parametrize("words, link, act", [
    # Puglia r.r. 15/2020: "art. 5, comma 6 della L.R. n. 9/2017", with a link to the regulation of that year and number; r.r. 16/2015
    ("L.R. n. 1/2002", "regolamento:2002-09-06;1", LAZ9), ("r.r. 1/2002", "legge:2002-09-06;1", LAZ1),
    ("regolamento regionale 6 settembre 2002, n. 1", "legge:2002-09-06;1", LAZ1),
    # the words say what the link says, or name no act that is held
    ("l.r. 1/2002", "legge:2002-09-06;1", LAZ9), ("r.r. 1/2002", "regolamento:2002-09-06;1", LAZ1),
    ("L.R. n. 1/2003", "regolamento:2002-09-06;1", LAZ1), ("citato provvedimento", "regolamento:2002-09-06;1", LAZ1)])
@pytest.mark.parametrize("article", [True, False])
def test_a_law_linked_as_a_regulation_is_the_law_that_the_words_say(words, link, act, article, read):
    href = f"urn:nir:regione.lazio:{link}"
    t = f"Si applica l'articolo 2 della {words}."
    at, a = t.index(words), t.index("2 della")
    tags = [[a, a + 1, href + "#art2"]] * article + [[at, at + len(words), href]]
    assert read(t, LZ, tags) == [(act, 2)]


@pytest.mark.parametrize("words, act", [
    # Puglia l.r. 42/2024: "legge regionale 11 febbraio 2002, n. 1", with a link to l.r. 1/2022; l.r. 34/2023: "l.r. 32/2022", to l.r. 3/2022
    ("legge regionale 6 maggio 2003, n. 4", LAZ4), ("l.r. 4/2003", LAZ4), ("legge regionale n. 4 del 2003", LAZ4),
    # no law of the day that the words give is held, or none of that number: the link may know better
    ("legge regionale 7 maggio 2003, n. 4", LAZ9), ("l.r. 5/2003", LAZ9), ("citata legge regionale", LAZ9),
    # Puglia l.r. 65/2017, art. 7: a blank cuts the year ("l.r. 9/20 17", linked to l.r. 9/2017)
    ("l.r. 4/03 17", LAZ9)])
@pytest.mark.parametrize("article", [True, False])
def test_a_link_to_another_law_than_the_words_say_goes_to_the_law_of_the_words(words, act, article, read):
    href = "urn:nir:regione.lazio:legge:2002-09-06;1"
    t = f"Si applica l'articolo 2 della {words}."
    at, a = t.index(words), t.index("2 della")
    tags = [[a, a + 1, href + "#art2"]] * article + [[at, at + len(words), href]]
    assert read(t, LZ, tags) == [(act, 2)]


@pytest.mark.parametrize("words, said", [
    # Umbria l.r. 11/2018 art. 17, d.P.P. Trento 8-61/Leg of 2017 art. 18: the title of the act stands between it and the word
    ("(Norme di attuazione delle disposizioni recate dal Titolo IV (Tutela della salute dei cittadini e regolamentazione degli impianti sportivi e delle attivit\u00e0 "
     "fisiche non disciplinate dal C.O.N.I.) della legge regionale 4 luglio 1997, n. 21), ancorch\u00e9 abrogato dall'articolo 29", "said to be repealed or old"),
    ("(Norme di attuazione delle disposizioni recate dal Titolo IV (Tutela della salute dei cittadini e regolamentazione degli impianti sportivi e delle attivit\u00e0 "
     "fisiche non disciplinate dal C.O.N.I.) della legge regionale 4 luglio 1997, n. 21) e la legge regionale n. 3, ancorch\u00e9 abrogata", None)])
def test_an_act_kept_though_repealed_is_said_so_after_its_title(words, said, read):
    t = f"Si applica il regolamento regionale 6 settembre 2002, n. 1 {words}."
    at = t.index("regolamento"), t.index(" (Norme")
    ctx = RR.R.Ctx({"key": f"{LZ}:2018-01-01;1", "date": "2018-01-01", "status": ""}, 0, {"c": []}, set())
    ctx.texts = [t]
    assert RR.historical({"key": LAZ1, "d": None, "item": at, "span": at}, t, {}, ctx) == said


@pytest.mark.parametrize("words, said", [
    # l.r. Liguria 3/2013, art. 28 c. 1-bis: the articles as they were before that law, and repealed in full by a later one
    ("nel testo operante prima delle intervenute abrogazioni e/o modifiche di tali disposizioni introdotte dalla presente legge", "said to be repealed or old"),
    ("e alle imprese già operanti prima dell'entrata in vigore della presente legge", None)])
def test_a_text_that_was_in_use_before_is_an_old_text(words, said, read):
    t = f"Si applicano gli articoli 37, comma 3, e 49, comma 5, della l.r. 16/2008, {words}."
    span = t.index("articoli"), t.index(", " + words[:6])
    ctx = RR.R.Ctx({"key": f"{LZ}:2018-01-01;1", "date": "2018-01-01", "status": ""}, 0, {"c": []}, set())
    ctx.texts = [t]
    for item in (t.index("37"), t.index("37") + 2), (t.index("49"), t.index("49") + 2):
        assert RR.historical({"key": LAZ1, "d": None, "item": item, "span": span}, t, {}, ctx) == said


@pytest.mark.parametrize("note, gone", [
    ("Legge abrogata dalla l.r. 32/78, art. 19", True), ("La presente legge è stata abrogata dalla l.r. 10/2014, art. 44, lettera a)", True),
    ("Regolamento abrogato dal Reg. reg. 12/2010", True), ("Legge da ritenersi implicitamente abrogata dalla l.r. 28/98, allegato A", True),
    ("Regolamento regionale 3/2011 abrogato dalla l.r. 24/2015", True),
    # r.r. Puglia 3/2011, whose record says "Abrogato: No"
    ("La legge 11/2003 è stata abrogata dalla l.r. 24/2015 “Codice del commercio”", False), ("La legge n. 11 del 2003 è stata abrogata", False)])
def test_a_note_of_puglia_that_another_act_is_repealed(note, gone):
    assert puglia.law_gone([note], "3", "2011-03-11") == ([note] if gone else [])


STATE4 = "legge:2003-02-07;4"  # the law of the State with the number and the year of LAZ4, and two articles


@pytest.fixture
def beside_the_state(read, monkeypatch):
    acts, law = RR.R.IX["acts"], RR.R.IX["acts"][LAZ4]
    of_state = law._replace(kind="legge", date="2003-02-07", parts=[("", {d: a for d, a in law.parts[0][1].items() if d[0] < 3}, 2, 0)])
    monkeypatch.setitem(RR.R.IX, "acts", {**acts, STATE4: of_state})
    monkeypatch.setitem(RR.R.IX["by_kyn"], ("legge", "2003", "4"), [STATE4])
    return read


L4 = "Si applica la legge regionale 6 maggio 2003, n. 4."


@pytest.mark.parametrize("t, refs", [
    # d.P.Reg. Friuli-Venezia Giulia 33/2020: "ai sensi dell'art. 44 della legge n. 7/2000", after "legge regionale n. 7/2000"; the law of the State has no article 44
    (f"{L4} I contributi dell'articolo 3 della legge n. 4/2003 restano.", [(LAZ4, None), (LAZ4, 3)]),
    (f"{L4} I contributi dell'articolo 3 della L. 4/03 restano.", [(LAZ4, None), (LAZ4, 3)]),
    # l.r. Lazio 22/1993: "dell'art. 24 della medesima legge n. 35 del 1992"; l.r. Friuli-Venezia Giulia 19/1992: "dalla predetta legge n. 52 del 1991"
    (f"{L4} I contributi dell'articolo 2 della medesima legge n. 4 del 2003 restano.", [(LAZ4, None), (LAZ4, 2)]),
    (f"{L4} I contributi della predetta legge n. 4 del 2003 restano.", [(LAZ4, None), (LAZ4, None)]),
    # both have the article, and nothing says which is meant
    (f"{L4} I contributi dell'articolo 2 della legge n. 4/2003 restano.", [(LAZ4, None), (STATE4, 2)]),
    # neither has it
    (f"{L4} I contributi dell'articolo 9 della legge n. 4/2003 restano.", [(LAZ4, None), (STATE4, 9)]),
    # the act names the law of the State too, or does not name the one of the Region
    (f"{L4} Vista la legge 7 febbraio 2003, n. 4, i contributi dell'articolo 3 della legge n. 4/2003 restano.", [(LAZ4, None), (STATE4, None), (STATE4, 3)]),
    ("I contributi dell'articolo 3 della legge n. 4/2003 restano.", [(STATE4, 3)])])
def test_a_law_of_the_region_called_law_alone(t, refs, beside_the_state):
    assert sorted(beside_the_state(t, LZ), key=str) == sorted(refs, key=str)


def test_a_law_of_the_region_called_law_alone_where_the_source_gives_no_status(beside_the_state, monkeypatch):
    """The index has no article of such a law: what counts is that the law of the State does not have the one cited."""
    monkeypatch.setitem(RR.R.IX["acts"], LAZ4, RR.R.IX["acts"][LAZ4]._replace(status="", parts=[]))
    for article, law in ((3, LAZ4), (2, STATE4)):
        assert set(beside_the_state(f"{L4} I contributi dell'articolo {article} della legge n. 4/2003 restano.", LZ)) == {(LAZ4, None), (law, article)}
