from actref import ActId
from cite import cites_for_article
from cited import is_code, resolve_article


def _art(text, refs=()):
    return {"label": "1", "text": text, "heading": None, "tagged_refs": list(refs), "repealed": False}


def _rows(text, refs=(), key="cp", codes=frozenset()):
    a = _art(text, refs)
    return [(r["status"], r.get("act_key"), tuple(r["article"]))
            for r in resolve_article(a, cites_for_article(a, key), key, codes)]


def test_outside_citation_gets_its_act():
    assert _rows("ai sensi dell'articolo 16 della legge 24 novembre 1981, n. 689.") == \
        [("resolved", "legge:1981-11-24;689", (16, 0, 0, 0))]


def test_list_shares_the_act():
    assert _rows("a norma degli articoli 102 e 103 della legge 24 novembre 1981, n. 689.") == \
        [("resolved", "legge:1981-11-24;689", (102, 0, 0, 0)), ("resolved", "legge:1981-11-24;689", (103, 0, 0, 0))]


def test_named_text_with_its_decree():
    t = ("dall'articolo 116 del testo unico delle disposizioni in materia di intermediazione finanziaria, "
         "di cui al decreto legislativo 24 febbraio 1998, n. 58.")
    assert _rows(t) == [("resolved", "decreto.legislativo:1998-02-24;58", (116, 0, 0, 0))]


def test_codes_are_left_to_the_codes():
    codes = frozenset({("1940-10-28", 1443)})
    assert _rows("dall'articolo 696 del codice di procedura civile, di cui al regio decreto 28 ottobre 1940, n. 1443.",
                 codes=codes) == [("code", "regio.decreto:1940-10-28;1443", (696, 0, 0, 0))]
    assert is_code(ActId("codice.procedura.civile", 1940, 1443, "1940-10-28"), codes)


def test_unnamed_outside_act_is_set_aside():
    assert _rows("dall'articolo 22 della direttiva (UE) 2017/1132, dalle risultanze") == \
        [("set_aside", None, (22, 0, 0, 0))]


def test_citato_decreto_with_full_details_is_resolved():
    # cite.py leaves "del citato decreto" unresolved; the details make it certain
    assert _rows("all'articolo 39 del citato decreto legislativo n. 385 del 1993.") == \
        [("resolved", "decreto.legislativo:1993;385", (39, 0, 0, 0))]


def test_unknown_words_before_the_act_stay_unresolved():
    t = "di cui agli articoli 270 e 280 nonche' quelli previsti dall'articolo 2 della legge 25 gennaio 1982, n. 17"
    rows = _rows(t)
    assert ("resolved", "legge:1982-01-25;17", (270, 0, 0, 0)) not in rows
    assert ("resolved", "legge:1982-01-25;17", (2, 0, 0, 0)) in rows


def test_tagged_ref_names_the_act_when_the_text_does_not():
    t = "di cui all'articolo 22, comma 4, del citato testo"
    i = t.index("articolo 22")
    refs = [{"href": "/akn/it/act/decretoLegislativo/stato/1998-07-25/286/!main#art_22-com4",
             "start": i, "end": i + len("articolo 22"), "text": "articolo 22"}]
    assert _rows(t, refs) == [("resolved", "decreto.legislativo:1998-07-25;286", (22, 0, 0, 0))]


def test_tagged_duplicate_of_a_text_citation_is_dropped():
    t = "sospeso ai sensi dell'articolo 71, comma 5, della legge 24 novembre 1981, n. 689."
    i = t.index("comma 5")
    refs = [{"href": "/akn/it/act/legge/stato/1981-11-24/689/!main#art_71-com5",
             "start": i, "end": i + len("comma 5"), "text": "comma 5"}]
    assert _rows(t, refs) == [("resolved", "legge:1981-11-24;689", (71, 0, 0, 0))]


def test_text_wins_over_a_wrong_tag_and_the_conflict_is_kept():
    t = "nonche' agli articoli 22, commi 3 e 4, della legge 1° aprile 1999, n. 91, si applica"
    i = t.index("22")
    refs = [{"href": "/akn/it/act/decretoLegislativo/stato/1998-07-25/286/!main#art_22-com3",
             "start": i, "end": i + 10, "text": t[i:i + 10]}]
    a = _art(t, refs)
    rows = resolve_article(a, cites_for_article(a, "cp"), "cp", frozenset())
    assert [(r["status"], r["act_key"], r["tag_conflict"]) for r in rows] == \
        [("resolved", "legge:1999-04-01;91", "decreto.legislativo:1998-07-25;286")]


def test_code_named_by_title_is_left_to_the_codes():
    assert _rows("a norma dell'articolo 444 del codice di procedura penale, e' disposta") == \
        [("code", None, (444, 0, 0, 0))]
    assert _rows("ai sensi dell'articolo 53-bis del medesimo codice della nautica da diporto, cagioni") == \
        [("code", None, (53, 2, 0, 0))]


def test_medesima_legge_takes_the_nearest_law_before_it():
    t = ("per i delitti previsti dalla sezione II del titolo III della legge 22 aprile 1941 n. 633, salvo che "
         "per i delitti di cui all'articolo 171 della medesima legge.")
    assert _rows(t) == [("resolved", "legge:1941-04-22;633", (171, 0, 0, 0))]


def test_medesima_legge_with_no_law_before_it_stays_unresolved():
    assert _rows("di cui all'articolo 171 della medesima legge.") == [("unresolved", None, (171, 0, 0, 0))]


def test_wrong_tag_on_a_comma_does_not_add_a_citation():
    # cp 416: the words cite art. 22, commi 3 e 4, of L. 91/1999; Normattiva's tag on "4" points to D.Lgs. 286/1998
    t = "nonche' agli articoli 22, commi 3 e 4, e 22-bis, comma 1, della legge 1° aprile 1999, n. 91,si applica"
    i = t.index("4,")
    refs = [{"href": "/akn/it/act/decretoLegislativo/stato/1998-07-25/286/!main#art_22-com4",
             "start": i, "end": i + 1, "text": "4"}]
    assert [(s, k, d) for s, k, d in _rows(t, refs) if d == (22, 0, 0, 0)] == \
        [("resolved", "legge:1999-04-01;91", (22, 0, 0, 0))]


def test_repealing_comma_names_what_it_repeals():
    t = "1. Sono abrogati gli articoli 15 e 16 del decreto del Presidente della Repubblica 26 ottobre 1972, n. 636."
    assert {s for s, _, _ in _rows(t, key="ptrib")} == {"historical"}


def test_redirect_clause_names_the_old_article():
    t = ("1. Tutti i riferimenti alla legge 24 febbraio 1992, n. 225, contenuti in altre disposizioni, si intendono "
         "riferiti al presente decreto. In particolare:\n\na) l'articolo 11 della legge n. 225 del 1992 deve "
         "intendersi riferito all'articolo 13 del presente decreto;\n\n"
         "2. Si applica l'articolo 5 della legge 24 febbraio 1992, n. 225.")
    assert _rows(t, key="protciv") == [("historical", "legge:1992;225", (11, 0, 0, 0)),
                                       ("resolved", "legge:1992-02-24;225", (5, 0, 0, 0))]


def test_source_note_in_the_heading():
    a = dict(_art("1. Il responsabile del procedimento e' nominato."),
             heading="Responsabile del procedimento (art. 7, d.P.R. n. 554/1999)")
    assert {r["status"] for r in resolve_article(a, cites_for_article(a, "regcontratti"), "regcontratti",
                                                 frozenset())} == {"historical"}


def test_heading_that_cites_without_a_note_is_checked():
    a = dict(_art("1. Testo."), heading="Attuazione dell'articolo 7 della legge 24 febbraio 1992, n. 225")
    assert [r["status"] for r in resolve_article(a, cites_for_article(a, "protciv"), "protciv",
                                                 frozenset())] == ["resolved"]


def test_source_note_after_the_rubric_in_the_text():
    t = ("Pianificazione di protezione civile (Articolo 3, commi 3 e 6, legge 225/1992)\n"
         "1. Si applica l'articolo 5 della legge 24 febbraio 1992, n. 225.")
    assert [s for s, _, _ in _rows(t, key="protciv")] == ["historical", "resolved"]
    # an article that starts with a comma 01
    assert [s for s, _, _ in _rows(t.replace("\n1. ", "\n01. "), key="protciv")] == ["historical", "resolved"]


def test_source_note_with_a_lettered_point_inside():
    t = ("Attivita' (Articolo 18, comma 3, lettera b) legge 225/1992; Articolo 108 decreto legislativo 112/1998)\n"
         "1. Testo.")
    assert {s for s, _, _ in _rows(t, key="protciv")} == {"historical"}


def test_article_phrase_between_leaves_the_earlier_list_unresolved():
    t = ("1. Per i delitti di cui agli articoli 600 e 602, nonche' all'articolo 12, comma 3-bis, del decreto "
         "legislativo 25 luglio 1998, n. 286, si applica la pena.")
    assert _rows(t, key="cp") == [("unresolved", None, (600, 0, 0, 0)), ("unresolved", None, (602, 0, 0, 0)),
                                  ("resolved", "decreto.legislativo:1998-07-25;286", (12, 0, 0, 0))]


def test_act_not_in_the_genitive_is_not_the_articles_act():
    t = ("1. Le organizzazioni di cui agli articoli 221 e 223, al decreto legislativo 20 novembre 2008, n. 188, "
         "e al decreto legislativo 14 marzo 2014, n. 49, sono tenute.")
    assert {s for s, _, _ in _rows(t, key="tua")} == {"unresolved"}


def test_amending_comma_names_the_provision_it_amended():
    t = ("1. All'articolo 5 della legge 24 febbraio 1992, n. 225, dopo il comma 6 e' aggiunto il seguente: "
         "\"6-bis. Testo.\".\n2. Si applica l'articolo 5 della legge 24 febbraio 1992, n. 225.")
    assert [s for s, _, _ in _rows(t, key="cpacoord")] == ["historical", "resolved"]


def test_citation_inside_quoted_words_is_not_the_codes_own():
    t = ("1. Nel testo resta la formula: \"ai sensi dell'articolo 30 del decreto legislativo 17 marzo 1995, "
         "n. 174\".")
    assert {s for s, _, _ in _rows(t, key="cap")} == {"historical"}


def test_link_contradicted_by_the_words_after_it_is_not_used():
    t = ("previsti dal decreto del Presidente della Repubblica 23 gennaio 1973, n. 43 e dall'articolo "
         "452-quaterdieces del codice penale, in quanto riconducibili")
    i = t.index("decreto del")
    j = t.index("452-quater") + len("452-quater")
    refs = [{"href": "/akn/it/act/decretoDelPresidenteDellaRepubblica/stato/1973-01-23/43/!main#art_452quater",
             "start": i, "end": j, "text": t[i:j]}]
    assert {s for s, _, a in _rows(t, refs, key="contratti23") if a[0] == 452} == {"unresolved"}


def test_source_note_that_lost_its_opening_bracket():
    t = ("Schema di contratto e capitolato speciale d'appalto\n\nartt. 45 e 42, comma 4, d.P.R. n. 554/1999)\n\n"
         "1. Lo schema di contratto contiene le clausole.")
    assert {s for s, _, _ in _rows(t, key="regcontratti")} == {"historical"}


def test_ministerial_decree_is_set_aside():
    # Normattiva links "del decreto ministeriale 22 gennaio 2008, n. 37" as /act/decreto/ministero...;
    # a ministerial decree is not one of the laws and decrees this check downloads
    t = "di cui all'articolo 7 del decreto ministeriale 22 gennaio 2008, n. 37;"
    i = t.index("articolo 7")
    refs = [{"href": "/akn/it/act/decreto/ministero./2008-01-22/37/!main#art_7",
             "start": i, "end": i + len("articolo 7"), "text": "articolo 7"}]
    assert [(s, a) for s, _, a in _rows(t, refs, key="tua")] == [("set_aside", (7, 0, 0, 0))]


def test_article_with_a_leading_zero_is_the_article_inserted_before_article_1():
    # "articolo 03" was inserted before art. 1 by the conversion law; art. 3 is another article
    t = "nel rispetto di quanto disposto all'articolo 03, comma 5, del decreto-legge 4 dicembre 1993, n. 496, convertito"
    assert _rows(t) == [("resolved", "decreto.legge:1993-12-04;496", (0, 0, 3, 0))]


def test_act_coordinated_with_the_article_is_not_its_act():
    # "dall'articolo 193-bis e dal decreto legislativo ...": the article is the code's own
    # (Normattiva's own link makes the same mistake)
    t = "Fermo restando quanto previsto dall'articolo 193-bis e dal decreto legislativo 8 novembre 2021, n. 197, al fine"
    i = t.index("articolo 193-bis")
    refs = [{"href": "/akn/it/act/decretoLegislativo/stato/2021-11-08/197/!main#art_193bis",
             "start": i, "end": i + len("articolo 193-bis"), "text": "articolo 193-bis"}]
    assert [s for s, _, a in _rows(t, refs, key="tua") if a[0] == 193] == ["unresolved"]


def test_citation_of_the_repeal_of_an_article_is_historical():
    # "dall'abrogazione dell'articolo 3": the text names the repeal itself
    t = ("mediante utilizzo delle risorse rinvenienti dall'abrogazione dell'articolo 3 del decreto-legge "
         "24 agosto 2021, n. 118, convertito")
    assert [s for s, _, _ in _rows(t, key="cci")] == ["historical"]


def test_comma_that_repeals_or_confirms_a_repeal_names_what_it_repeals():
    # Codice privacy art. 183, comma 3
    t = ("3. Dalla data di entrata in vigore del presente codice sono o restano, altresi', abrogati:\n\n"
         "f) l'articolo 2, comma 5-quater 1, secondo e terzo periodo, del decreto-legge 28 marzo 2000, n. 70;")
    assert {s for s, _, _ in _rows(t, key="privacy")} == {"historical"}
