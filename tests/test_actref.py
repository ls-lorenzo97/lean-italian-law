from actref import ActId, _ACT, _from_match, from_akn_href, parse_act


def test_dated_decreto_legislativo():
    a = parse_act("del decreto legislativo 24 febbraio 1998, n. 58; 4-bis) per i delitti")
    assert a == ActId("decreto.legislativo", 1998, 58, "1998-02-24")
    assert a.key == "decreto.legislativo:1998-02-24;58"


def test_legge_with_ordinal_day_and_no_comma():
    assert parse_act("della legge 1° aprile 1999, n. 91,si applica") == ActId("legge", 1999, 91, "1999-04-01")
    assert parse_act("della legge 22 aprile 1941 n. 633, salvo") == ActId("legge", 1941, 633, "1941-04-22")


def test_number_and_year_only():
    assert parse_act("del decreto-legge n. 132 del 2014, convertito") == ActId("decreto.legge", 2014, 132, None)
    assert parse_act("della legge n. 162 del 2014, ovvero").key == "legge:2014;162"
    assert parse_act("del d.lgs. n. 285/1992") == ActId("decreto.legislativo", 1992, 285, None)


def test_kinds():
    assert parse_act("del decreto-legge 12 settembre 2014, n. 132").kind == "decreto.legge"
    assert parse_act("del decreto del Presidente della Repubblica 9 ottobre 1990, n. 309").kind == \
        "decreto.del.presidente.della.repubblica"
    assert parse_act("del d.P.R. 9 ottobre 1990, n. 309").kind == "decreto.del.presidente.della.repubblica"
    assert parse_act("del regio decreto 16 marzo 1942, n. 267.") == ActId("regio.decreto", 1942, 267, "1942-03-16")
    assert parse_act("del regio decreto-legge 15 ottobre 1925, n. 2033").kind == "regio.decreto.legge"
    assert parse_act("del decreto legislativo luogotenenziale 14 settembre 1944, n. 288").kind == \
        "decreto.legislativo.luogotenenziale"
    assert parse_act("della legge costituzionale 9 febbraio 1948, n. 1").kind == "legge.costituzionale"


def test_cited_adjective_with_full_details():
    assert parse_act("del citato decreto legislativo n. 385 del 1993.") == \
        ActId("decreto.legislativo", 1993, 385, None)


def test_named_act_di_cui_al():
    t = ("del testo unico delle disposizioni concernenti la disciplina dell'immigrazione e norme sulla "
         "condizione dello straniero, di cui al decreto legislativo 25 luglio 1998, n. 286, per i delitti")
    assert parse_act(t) == ActId("decreto.legislativo", 1998, 286, "1998-07-25")
    assert parse_act("del testo unico di cui al regio decreto 18 giugno 1931, n. 773, e successive").key == \
        "regio.decreto:1931-06-18;773"
    assert parse_act("del codice della strada, di cui al decreto legislativo 30 aprile 1992, n. 285, o").key == \
        "decreto.legislativo:1992-04-30;285"


def test_named_act_stops_at_the_next_citation():
    # the decree belongs to the next citation, not to the code named first
    assert parse_act("del codice di procedura penale, per i reati di cui all'articolo 12 del decreto "
                     "legislativo 25 luglio 1998, n. 286") is None


def test_not_state_acts():
    assert parse_act("della direttiva (UE) 2017/1132, dalle risultanze") is None
    assert parse_act("dello statuto della Corte penale internazionale.") is None
    assert parse_act("della legge regionale 3 marzo 2000, n. 5") is None
    assert parse_act("del codice di procedura civile.") is None
    assert parse_act("della medesima legge.") is None


def test_unrelated_decree_later_in_the_clause_is_ignored():
    assert parse_act("delle disposizioni per l'attuazione del presente codice e del decreto legislativo "
                     "17 gennaio 2003, n. 5") is None


def test_akn_href():
    assert from_akn_href("/akn/it/act/decretoLegislativo/stato/1998-07-25/286/!main#art_22-com4") == \
        ActId("decreto.legislativo", 1998, 286, "1998-07-25")
    assert from_akn_href("/akn/it/act/regio.decreto/stato/1933-12-08/1740/!main").key == \
        "regio.decreto:1933-12-08;1740"
    assert from_akn_href("/akn/it/act/decretoDelPresidenteDellaRepubblica/stato/2002-01-18/54/!main").kind == \
        "decreto.del.presidente.della.repubblica"
    assert from_akn_href("/akn/it/act/codice.procedura.civile/stato/1940-10-28/1443/!main#art_395") == \
        ActId("codice.procedura.civile", 1940, 1443, "1940-10-28")
    assert from_akn_href("#art_5") is None


def test_named_act_stops_at_the_next_named_act():
    # the regolamento is a ministerial decree; the D.P.R. is the enacting decree of another regolamento
    t = ("del regolamento di cui decreto del Ministero delle infrastrutture e dei trasporti 29 luglio 2008, n. 146, "
         "e' presentata all'autorita' marittima competente, ai sensi del regolamento di cui al decreto del "
         "Presidente della Repubblica 18 aprile 2000, n. 135.")
    assert parse_act(t) is None


def test_the_king_s_acts_are_read_under_their_old_abbreviations():
    # the kingdom's acts name each other "R. decreto" and "R. decreto-legge", Normattiva's notes "REGIO D.L."
    for said in ("R. decreto-legge", "R. decreto legge", "R. decreto - legge", "R. DECRETO=LEGGE", "REGIO D.L.", "R.D.L.",
                 "R. D. L.", "Regio decreto\u00adlegge"):
        assert parse_act("del " + said + " 6 ottobre 1930, n. 1379") == \
            ActId("regio.decreto.legge", 1930, 1379, "1930-10-06"), said
    for said in ("R. decreto", "R.decreto", "R. D.", "regio decreto"):
        assert parse_act("del " + said + " 18 novembre 1923, n. 2440") == \
            ActId("regio.decreto", 1923, 2440, "1923-11-18"), said
    assert parse_act("del Regio D.Lgs. 17 maggio 1946, n. 473").kind == "regio.decreto.legislativo"
    assert parse_act("del decreto Reale 26 febbraio 1920, n. 241").kind == "decreto.reale"


def test_the_acts_of_1944_to_1948_are_read_under_their_short_names():
    for said, kind in (("D.Lgs. luogotenenziale 24 maggio 1945, n. 336", "decreto.legislativo.luogotenenziale"),
                       ("D.L.L. 7 gennaio 1946, n. 1", "decreto.legislativo.luogotenenziale"),
                       ("D.L. luogotenenziale 4 gennaio 1917, n. 59", "decreto.legge.luogotenenziale"),
                       ("D.Lgs. del Capo provvisorio dello Stato 13 settembre 1946, n. 240",
                        "decreto.legislativo.del.capo.provvisorio.dello.stato"),
                       ("d.lgs. C.P.S. 13 settembre 1946, n. 240", "decreto.legislativo.del.capo.provvisorio.dello.stato"),
                       ("decreto del Capo provvisorio dello Stato 5 agosto 1947, n. 878", "decreto.del.capo.provvisorio.dello.stato"),
                       ("decreto legislativo presidenziale 27 giugno 1946, n. 38", "decreto.legislativo.presidenziale"),
                       ("decreto presidenziale 12 novembre 1952, n. 4471", "decreto.presidenziale"),
                       ("L. costituzionale 18 maggio 2026, n. 2", "legge.costituzionale")):
        assert parse_act("del " + said).kind == kind, said


def test_the_year_of_the_fascist_era_is_not_a_bar():
    want = ActId("regio.decreto.legge", 1941, 40, "1941-01-30")
    for year in ("1941-XIX", "1941 - XIX", "1941=XIX", "1941\u00adXIX", "1941 XIX", "1941-X1X", "1941 (XIX)", "1941-Anno XIX", "1941.XIX"):
        for sep in (", n. ", ". n. ", " n. "):
            assert parse_act("del Regio decreto-legge 30 gennaio " + year + sep + "40") == want, year + sep


def test_slips_between_the_year_and_the_number():
    for said in ("legge 23 dicembre 1977, n 952", "legge 23 dicembre 1977, n, 952", "legge 23 dicembre 1977. n. 952",
                 "legge 23 dicembre 1977,n . 952", "legge 23 dicembre 1977, n.\u00b0 952", "legge 23 dicembre 1977, num. 952",
                 "legge 23 dicembre 1977, ((n. 952", "legge, 23 dicembre 1977, n. 952", "legge in data 23 dicembre 1977, n. 952"):
        assert parse_act("della " + said) == ActId("legge", 1977, 952, "1977-12-23"), said
    assert parse_act("del D.L 25 giugno 2008, n. 112") == parse_act("del D.L . 25 giugno 2008, n. 112") == \
        ActId("decreto.legge", 2008, 112, "2008-06-25")


def test_the_signs_between_the_words_of_a_name():
    for said, kind in (("decreto-legislativo 25 giugno 2008, n. 112", "decreto.legislativo"),
                       ("decreto\u2013legge 25 giugno 2008, n. 112", "decreto.legge"),
                       ("DLGSLGT 25 GIUGNO 1945, N. 112", "decreto.legislativo.luogotenenziale"),
                       ("decreto-legge luogotenziale 25 giugno 1918, n. 112", "decreto.legge.luogotenenziale")):
        a = parse_act("del " + said)
        assert (a.kind, a.number) == (kind, 112), said
    for said in ("legge 25 giugno 1935-XIII -, n. 112", "legge 25 giugno 1935, n: 112", "legge 25 giugno 1935, n; 112"):
        assert parse_act("della " + said) == ActId("legge", 1935, 112, "1935-06-25"), said


def test_the_number_of_the_next_row_is_not_the_act_s():
    # the lists of d.lgs. 212/2010 cut the names: "28846 - LEGGE 5 LUGLIO 1908, N", and the next row is number 28847
    assert _ACT.search("LEGGE 5 LUGLIO 1908, N\n\n28847 - REGIO DECRETO") is None
    assert parse_act("della legge 5 luglio 1908, n.\n417").number == 417


def test_the_end_of_a_word_is_not_an_abbreviation():
    # "REG.PROV.COLL., n. 06970/2014", the register of a court
    assert _ACT.search("REG.PROV.COLL., n. 06970/2014") is None
    assert _ACT.search("dlgsx 25 giugno 2008, n. 112") is None
    # "per d.l." was read from the "r" on, as "r d.l."
    for said, at in (("per d.l. 25 giugno 2008, n. 112", "d.l."), ("per decreto-legge 25 giugno 2008, n. 112", "decreto")):
        m = _ACT.search(said)
        assert _from_match(m).kind == "decreto.legge" and m.start() == said.index(at), said
