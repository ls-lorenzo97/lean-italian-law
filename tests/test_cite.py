from cite import cites_for_article, classify, extract, from_href


def _targets(text, self_key):
    return [(c["target_key"], tuple(c["article"])) for c in extract(text, self_key)]


def test_commi_list_then_other_code():
    t = "Nei casi di cui all'articolo 52, commi secondo, terzo e quarto, del codice penale"
    cs = extract(t, "cc")
    assert [(c["target_key"], tuple(c["article"]), c["comma"]) for c in cs] == [("cp", (52, 0, 0, 0), 2)]


def test_list_of_articles_each_becomes_a_cite():
    t = "di cui agli articoli 1120, 1121 e 1136, quinto comma, del codice civile"
    assert _targets(t, "cp") == [("cc", (1120, 0, 0, 0)), ("cc", (1121, 0, 0, 0)), ("cc", (1136, 0, 0, 0))]


def test_abbreviated_code():
    assert _targets("si applica l'art. 2 c.p.", "cc") == [("cp", (2, 0, 0, 0))]
    assert _targets("ai sensi dell'art. 2043 cod. civ.", "cp") == [("cc", (2043, 0, 0, 0))]


def test_bare_article_is_internal():
    cs = extract("ai sensi dell'articolo 2645 ter", "cc")
    assert [(c["target_key"], tuple(c["article"])) for c in cs] == [("cc", (2645, 3, 0, 0))]
    assert classify(cs[0], "cc") == "internal"


def test_hyphen_dot_designation():
    assert _targets("previsto dall'articolo 648-ter.1", "cp") == [("cp", (648, 3, 1, 0))]


def test_other_law_is_outside_corpus():
    cs = extract("l'articolo 3 della legge 31 maggio 1995, n. 218", "preleggi")
    assert len(cs) == 1 and cs[0]["target_key"] is None
    assert classify(cs[0], "preleggi") == "outsideCorpus"


def test_spec_words_before_other_law():
    cs = extract("articolo 186-bis, comma 1, lettere b) e c), del decreto legislativo 30 aprile 1992, n. 285", "cp")
    assert [c["target_key"] for c in cs] == ["cds"]  # the codice della strada
    cs = extract("articolo 3, comma 1, lettere b) e c), del decreto legislativo 30 marzo 2001, n. 165", "cp")
    assert [c["target_key"] for c in cs] == [None]


def test_range():
    assert _targets("gli articoli da 2 a 5", "cc") == [("cc", (n, 0, 0, 0)) for n in (2, 3, 4, 5)]


def test_conjunction_does_not_carry_the_act_over():
    assert _targets("dell'articolo 5 e della legge 3 maggio 2004, n. 112", "cc") == [("cc", (5, 0, 0, 0))]


def test_presente_codice_and_attuazione():
    assert _targets("l'articolo 12 del presente codice", "cp") == [("cp", (12, 0, 0, 0))]
    assert [c["target_key"] for c in extract("l'articolo 2 delle disposizioni di attuazione del presente codice", "cc")] == [None]


def test_constitution_and_preleggi():
    assert _targets("l'articolo 27 della Costituzione", "cp") == [("cost", (27, 0, 0, 0))]
    assert _targets("l'articolo 12 delle disposizioni preliminari al codice civile", "cp") == [("preleggi", (12, 0, 0, 0))]
    assert _targets("l'articolo 12 delle disposizioni sulla legge in generale", "cc") == [("preleggi", (12, 0, 0, 0))]


def test_procedure_codes_are_in_the_corpus():
    assert [c["target_key"] for c in extract("l'articolo 2 del codice di procedura penale", "cp")] == ["cpp"]
    assert [c["target_key"] for c in extract("articolo 700 del codice di procedura civile", "cc")] == ["cpc"]


def test_vague_reference_is_unresolved():
    cs = extract("le norme di cui all'articolo 4 del presente decreto", "cc")
    assert classify(cs[0], "cc") == "unresolved"


def test_corpus_class():
    cs = extract("l'articolo 27 della Costituzione", "cp")
    assert classify(cs[0], "cp") == "corpus"


def test_from_href():
    assert from_href("/akn/it/act/regioDecreto/stato/1930-10-19/1398/!main#art_240") == ("cp", (240, 0, 0, 0))
    assert from_href("/akn/it/act/codice.civile/stato/1942-03-16/262/!main#art_1136-com5") == ("cc", (1136, 0, 0, 0))
    assert from_href("/akn/it/act/decretoLegislativo/stato/1992-04-30/285/!main#art_186bis-com1-letb") == ("cds", (186, 2, 0, 0))
    assert from_href("/akn/it/act/codice.civile/stato/1942-03-16/262/!main") is None


def test_unknown_words_before_an_act_phrase_make_it_unresolved():
    t = "dall'articolo 12, comma 1, aggravato ai sensi del comma 1-bis, del decreto legislativo 25 luglio 1998, n. 286"
    cs = extract(t, "cp")
    assert [classify(c, "cp") for c in cs] == ["unresolved"]


def test_medesimo_codice_of_another_code_is_outside():
    t = "dagli articoli 53-bis, comma 2, lettera c), e 53-quater del medesimo codice della nautica da diporto"
    assert [(c["target_key"], tuple(c["article"])) for c in extract(t, "cp")] == [
        (None, (53, 2, 0, 0)), (None, (53, 4, 0, 0))]


def test_anaphoric_stesso_codice_is_unresolved():
    cs = extract("l'articolo 5 dello stesso codice", "cc")
    assert [classify(c, "cc") for c in cs] == ["unresolved"]


def test_range_is_marked():
    cs = extract("gli articoli da 314 a 316", "cp")
    assert [c["via_range"] for c in cs] == [True, True, True]
    assert [c["via_range"] for c in extract("l'articolo 314", "cp")] == [False]


def _classes(text, self_key):
    return [classify(c, self_key) for c in extract(text, self_key)]


def test_act_phrase_only_matches_at_word_start():
    # "dalla legge" must not match "alla legge" inside the word (c.p. art. 301)
    t = ("indicata negli articoli 276, 277, 278, 280, 281, 282, 295, 296, 297 e 298, "
         "e' considerata dalla legge come reato anche in base a disposizioni diverse")
    assert _classes(t, "cp") == ["internal"] * 10


def test_unnamed_act_after_citation_is_not_internal():
    cases = [
        ("l'articolo 39, comma 3, del citato decreto legislativo n. 385 del 1993", "cc", "unresolved"),
        ("salvo che per i delitti di cui all'articolo 171 della medesima legge", "cp", "unresolved"),
        # the procedure codes, the codice della navigazione, the military codes and the
        # D.Lgs. 196/2003 are in the corpus since the remaining codes were added
        ("ai sensi dell'art. 5 c.p.p.", "cp", "corpus"),
        ("ai sensi dell'art. 5 c.p.c.", "cc", "corpus"),
        ("ai sensi dell'art. 5 cod. proc. pen.", "cp", "corpus"),
        ("l'articolo 5 del codice di commercio", "cc", "outsideCorpus"),
        ("l'articolo 5 del D. Lgs. 30 giugno 2003, n. 196", "cc", "corpus"),
        ("l'articolo 5 del D. P. R. 22 dicembre 1986, n. 917", "cc", "outsideCorpus"),
        ("l'articolo 5 dell'allegato A", "cc", "outsideCorpus"),
        ("ai sensi dell'art. 5 l. 241/1990", "cc", "outsideCorpus"),
        ("ai sensi dell'art. 5 d.l. 18/2020", "cc", "outsideCorpus"),
        ("ai sensi dell'art. 5 TUF", "cc", "outsideCorpus"),
        ("ai sensi dell'art. 5 cod. nav.", "cc", "corpus"),
        ("l'articolo 47 del codice penale militare di pace", "cp", "corpus"),
    ]
    for text, key, cls in cases:
        assert _classes(text, key) == [cls], text


def test_disp_prel_abbreviation():
    assert _targets("ai sensi dell'art. 12 disp. prel.", "cc") == [("preleggi", (12, 0, 0, 0))]


def test_plain_following_words_stay_internal():
    assert _classes("ai sensi dell'articolo 2645-bis, limitatamente alla quota", "cc") == ["internal"]


def test_regio_decreto_of_the_codes():
    assert _targets("l'articolo 5 del R.D. 19 ottobre 1930, n. 1398", "cc") == [("cp", (5, 0, 0, 0))]
    assert _targets("dall'attuale art. 1469-bis del regio decreto 16 marzo 1942, n. 262.", "cp") == [("cc", (1469, 2, 0, 0))]
    # artt. 1-31 of R.D. 262/1942 could be the preleggi or the c.c.
    assert _classes("l'articolo 12 del regio decreto 16 marzo 1942, n. 262", "cp") == ["unresolved"]
    assert _classes("dell'articolo 38 del regio decreto 18 giugno 1931, n. 773", "cp") == ["outsideCorpus"]


def test_from_href_regio_decreto_262_low_article_is_unresolved():
    assert from_href("/akn/it/act/regioDecreto/stato/1942-03-16/262/!main#art_12") == ("UNRESOLVED", (12, 0, 0, 0))
    assert from_href("/akn/it/act/codice.civile/stato/1942-03-16/262/!main#art_12") == ("cc", (12, 0, 0, 0))


def test_citations_in_the_heading_are_extracted():
    art = {"heading": "Applicabilita' dell'articolo 322-ter", "text": "Le disposizioni si applicano.",
           "tagged_refs": []}
    assert [(c["target_key"], tuple(c["article"])) for c in cites_for_article(art, "cp")] == [("cp", (322, 3, 0, 0))]


def test_elided_preposition_later_in_the_clause_is_not_an_act():
    # "all'accordo" is the agreement, not an act named after the citation (c.p. art. 304)
    t = "per commettere uno dei delitti indicati nell'articolo 302, coloro che partecipano all'accordo sono puniti"
    assert _classes(t, "cp") == ["internal"]


def test_codes_of_the_collection_by_name_and_by_number():
    cases = [
        ("articolo 5 del codice di procedura civile", "cc", "cpc"),
        ("ai sensi dell'art. 309 c.p.p.", "cpc", "cpp"),
        ("articolo 186 del decreto legislativo 30 aprile 1992, n. 285", "cp", "cds"),
        ("dell'articolo 3 del d.lgs. n. 152/2006", "cds", "tua"),
        ("dell'articolo 183, comma 1, lettera a), del decreto legislativo n. 152 del 2006", "cds", "tua"),
        ("l'articolo 80 del decreto legislativo 18 aprile 2016, n. 50", "cad", "contratti16"),
        ("l'articolo 2 del D.Lgs. 30 giugno 2003, n. 196", "cpp", "privacy"),
        ("articolo 47 del codice penale militare di pace", "cp", "cpmp"),
        ("articolo 47 del codice penale militare di guerra", "cp", "cpmg"),
        ("l'articolo 1 del codice della navigazione", "cc", "cnav"),
        ("l'articolo 2 del codice del consumo", "cc", "consumo"),
        ("l'articolo 41 del codice dell'amministrazione digitale", "cpp", "cad"),
        ("l'articolo 21 del codice della proprieta' industriale", "cc", "cpi"),
        ("dell'articolo 4 del decreto del Presidente della Repubblica 22 settembre 1988, n. 447", "cp", "cpp"),
        ("dell'articolo 4 del regio decreto 28 ottobre 1940, n. 1443", "cc", "cpc"),
        ("dell'art. 5 disp. att. c.p.p.", "cpp", "dacpp"),
        ("dell'articolo 5 delle disposizioni di attuazione del codice civile", "cp", "dacc"),
        ("dell'articolo 2 del codice del processo amministrativo", "cpc", "cpa"),
    ]
    for text, key, target in cases:
        assert [c["target_key"] for c in extract(text, key)] == [target], text


def test_both_military_codes_share_their_decree():
    assert _classes("l'articolo 5 del regio decreto 20 febbraio 1941, n. 303", "cp") == ["unresolved"]


def test_codice_inside_implementing_rules_is_the_parent_code():
    assert _targets("ai sensi dell'articolo 384 del codice", "dacpc") == [("cpc", (384, 0, 0, 0))]
    assert _targets("ai sensi dell'articolo 384", "dacpc") == [("dacpc", (384, 0, 0, 0))]
    assert _targets("dall'articolo 7 del codice", "regcds") == [("cds", (7, 0, 0, 0))]
    assert _targets("dall'articolo 7 del presente regolamento", "regcds") == [("regcds", (7, 0, 0, 0))]
    assert _targets("l'articolo 112 del codice", "dacpp") == [("cpp", (112, 0, 0, 0))]
    assert _targets("l'articolo 12 del codice", "cpaatt") == [("cpa", (12, 0, 0, 0))]


def test_presente_decreto_is_the_code_only_when_the_decree_is_the_code():
    assert _targets("l'articolo 5 del presente decreto", "tua") == [("tua", (5, 0, 0, 0))]
    assert _targets("l'articolo 5 del presente decreto legislativo", "cad") == [("cad", (5, 0, 0, 0))]
    assert _classes("l'articolo 5 del presente decreto", "cpp") == ["unresolved"]  # c.p.p. is annexed to its decree
    assert _classes("l'articolo 5 del presente decreto", "cc") == ["unresolved"]
    assert _targets("l'articolo 186 del presente codice", "cds") == [("cds", (186, 0, 0, 0))]


def test_compound_latin_suffix_in_a_citation():
    assert _targets("di cui all'articolo 98-vicies-semel", "cce") == [("cce", (98, 21, 0, 0))]
    assert _targets("di cui all'articolo 2-sexdecies", "privacy") == [("privacy", (2, 16, 0, 0))]


def test_text_older_than_the_cited_code_meant_the_old_one():
    # c.p. (1930) naming the "codice di procedura penale" meant the 1930 code, not the 1988 one
    art = {"heading": None, "text": "Si osservano le norme dell'articolo 5 del codice di procedura penale.",
           "tagged_refs": [], "amended": []}
    assert [c["class"] for c in cites_for_article(art, "cp")] == ["unresolved"]
    # the same words written by a later amendment mean the code in force
    t = art["text"]
    art["amended"] = [[t.index("articolo"), len(t)]]
    assert [(c["class"], c["target_key"]) for c in cites_for_article(art, "cp")] == [("corpus", "cpp")]
    # the c.p.c. (1940) is older than the c.c. (1942): no question there
    art = {"heading": None, "text": "ai sensi dell'articolo 700 del codice di procedura civile", "tagged_refs": []}
    assert [c["class"] for c in cites_for_article(art, "cc")] == ["corpus"]


def test_from_href_codes_of_the_collection():
    assert from_href("/akn/it/act/decretoLegislativo/stato/2006-04-03/152/!main#art_21") == ("tua", (21, 0, 0, 0))
    assert from_href("/akn/it/act/codice.procedura.penale/presidente.repubblica/1988-09-22/447/!main#art_5-com1-leta") == ("cpp", (5, 0, 0, 0))
    assert from_href("/akn/it/act/decretoLegislativo/stato/2005-07-18/171/!main#art_26ter") == ("nautica", (26, 3, 0, 0))
    assert from_href("/akn/it/act/regio.decreto/stato/1942-03-30/327/!main#art_1331") == ("cnav", (1331, 0, 0, 0))
    # annexed codes: an article number of D.Lgs. 104/2010 could be the decree's or the code's
    assert from_href("/akn/it/act/decretoLegislativo/stato/2010-07-02/104/!main#art_1")[0] == "UNRESOLVED"
    assert from_href("/akn/it/act/legge/stato/1990-08-07/241/!main#art_12a") is None  # odd fragment: skipped


def test_citation_inside_quoted_text_is_set_aside():
    # an amendment quoting the new text of another act's article (disp. att. c.p.p. art. 240-bis)
    t = ("1. L'articolo 2 della legge 7 ottobre 1969, n. 742, e' sostituito dal seguente:\n"
         "\"Art. 2. - In materia penale la sospensione non si applica ai procedimenti di cui all'articolo 5.\"\n\n"
         "2. Si applica l'articolo 7.")
    art = {"heading": None, "text": t, "tagged_refs": [], "amended": []}
    got = [(c["class"], tuple(c["article"])[0]) for c in cites_for_article(art, "dacpp")]
    assert got == [("outsideCorpus", 2), ("unresolved", 2), ("unresolved", 5), ("internal", 7)]


def test_anaphoric_and_former_numbering_are_set_aside():
    t = ("si applicano gli articoli 14 e 14-quinquies della legge 7 agosto 1990, n. 241, "
         "ad eccezione dei termini di cui al suddetto articolo 14-quinquies")
    assert _classes(t, "cce") == ["outsideCorpus", "outsideCorpus", "unresolved"]
    assert _classes("(ex art. 87 Codice 2003)", "cce") == ["unresolved"]
    assert _classes("si applica il citato articolo 5", "cds") == ["unresolved"]


def test_amending_provisions_cite_the_amended_act():
    t = ("1. Al decreto del Presidente della Repubblica 29 marzo 1973, n. 156, sono apportate le seguenti modificazioni:\n"
         "a) all'articolo 1, primo comma, sono soppresse le parole: \"i servizi\";\n"
         "s) sono o restano abrogati gli articoli 3, 6 e 413.\n\n"
         "2. Si applica l'articolo 7.")
    art = {"heading": None, "text": t, "tagged_refs": [], "amended": []}
    got = [(c["class"], tuple(c["article"])[0]) for c in cites_for_article(art, "cce")]
    assert got == [("unresolved", 1), ("unresolved", 3), ("unresolved", 6), ("unresolved", 413), ("internal", 7)]


def test_source_note_line_before_the_first_comma():
    t = "(Sanzioni)\n(art. 29 eecc e art. 98 Codice 2003)\n\n1. Si applica l'articolo 22."
    art = {"heading": None, "text": t, "tagged_refs": [], "amended": []}
    got = [(c["class"], tuple(c["article"])[0]) for c in cites_for_article(art, "cce")]
    assert got == [("unresolved", 29), ("unresolved", 98), ("internal", 22)]
    # a note naming the code it implements still resolves, and is set aside as historical
    art = {"heading": None, "text": "(Artt. 3 e 4 Cod. Str.)\n\n1. Testo.", "tagged_refs": [], "amended": []}
    assert [(c["class"], c["target_key"]) for c in cites_for_article(art, "regcds")] == [("historical", "cds")] * 2


def test_detto_codice_and_abrogated_code_are_vague():
    assert _classes("nell'articolo 577 di detto codice", "cpmp") == ["unresolved"]
    assert _classes("a' termini degli articoli 517 dell'abrogato codice penale per l'esercito", "dacpm") == ["unresolved"]


def test_nuovo_codice_in_transitional_rules_is_the_code():
    assert _targets("e' soggetta al termine stabilito dall'art. 271 del nuovo codice", "dacc") == [("cc", (271, 0, 0, 0))]


def test_ordinamento_giudiziario_is_another_act():
    assert _classes("di cui all'articolo 76- bis dell'ordinamento giudiziario", "cpp") == ["outsideCorpus"]


def test_long_qualifier_run_is_read_to_its_act():
    t = "delitti previsti dagli articoli 416, " + ", ".join(f"{n}, secondo comma" for n in range(420, 470)) + ", del codice penale"
    assert set(_classes(t, "cpp")) == {"corpus"}
    assert set(_classes(t[:-len(", del codice penale")] + ".", "cpp")) == {"internal"}


def _cites(text, key, known=None, tagged=()):
    art = {"heading": None, "text": text, "tagged_refs": list(tagged), "amended": []}
    return [(c["class"], c["target_key"], tuple(c["article"])[0]) for c in cites_for_article(art, key, known)]


def D(*ns):
    return {(n, 0, 0, 0) for n in ns}


def test_tag_that_contradicts_the_words_is_set_aside():
    t = "nonche' all'articolo 4-bis della legge 26 luglio 1975, n. 354"
    s = t.index("4-bis")
    tag = {"href": "/akn/it/act/regioDecreto/stato/1930-10-19/1398/!main#art_4bis", "text": "4-bis", "start": s, "end": s + 5}
    assert _cites(t, "cpp", tagged=[tag]) == [("unresolved", "UNRESOLVED", 4)]
    # a tag whose text does not even hold the number is not used
    t = "le nullita' indicate nell'articolo 181 commi 2 e 3, la costituzione di parte civile"
    s = t.index("3, la costituzione")
    tag = {"href": "/akn/it/act/costituzione/stato/1947-12-27/const/!main#art_181", "text": "3, la costituzione", "start": s, "end": s + 18}
    assert _cites(t, "cpp", known={"cpp": D(181)}, tagged=[tag]) == [("internal", "cpp", 181)]


def test_bare_number_after_another_act_in_the_same_comma():
    t = "si applicano gli articoli 14 e 14-bis della legge 7 agosto 1990, n. 241, salvo i termini di cui all'articolo 14-quinquies"
    known = {"cce": D(1, 2, 14)}
    assert _cites(t, "cce", known)[-1] == ("unresolved", "UNRESOLVED", 14)  # 14-quinquies: elliptical
    # a number the code has stays internal; without another act nearby a missing one is a candidate fault
    assert _cites("si applica l'articolo 14", "cce", known) == [("internal", "cce", 14)]
    assert _cites("si applica l'articolo 99", "cce", known) == [("internal", "cce", 99)]


def test_bare_number_in_implementing_rules():
    known = {"dacc": D(5, 57), "cc": D(5, 849)}
    assert _cites("Nel caso regolato dall'art. 849 il giudice fissa l'udienza", "dacc", known) == [("corpus", "cc", 849)]
    assert _cites("Nel caso dell'art. 5", "dacc", known) == [("internal", "dacc", 5)]  # its own, by drafting convention
    assert _cites("Nel caso dell'art. 57", "dacc", known) == [("internal", "dacc", 57)]
    assert _cites("Nel caso dell'art. 999", "dacc", known) == [("internal", "dacc", 999)]


def test_tag_on_a_bare_number_the_act_has_is_set_aside():
    t = "prima della raccolta ai sensi dell'articolo 185-bis;\ncc) combustibile"
    s = t.index("articolo")
    tag = {"href": "/akn/it/act/codice.civile/stato/1942-03-16/262/!main#art_185bis", "text": "articolo 185-bis;\ncc", "start": s, "end": s + 20}
    known = {"tua": {(185, 2, 0, 0)}, "cc": {(185, 0, 0, 0)}}
    assert _cites(t, "tua", known, [tag]) == [("unresolved", "UNRESOLVED", 185)]


def test_tag_that_lands_nowhere_is_set_aside():
    t = "in conformita' del successivo art. 1212, n. 3, e dell'art. 126 del codice di procedura civile"
    s = t.index("art. 1212")
    tag = {"href": "/akn/it/act/codice.procedura.civile/stato/1940-10-28/1443/!main#art_1212-num3", "text": "art. 1212, n. 3", "start": s, "end": s + 15}
    known = {"dacc": D(1, 2), "cpc": D(126), "cc": D(1212)}
    assert _cites(t, "dacc", known, [tag])[0] == ("unresolved", "UNRESOLVED", 1212)
    # a tag that agrees with the words, or lands on an article, is kept
    t2 = "ai sensi dell'art. 126 del codice di procedura civile"
    s = t2.index("art. 126")
    tag = {"href": "/akn/it/act/codice.procedura.civile/stato/1940-10-28/1443/!main#art_126", "text": "art. 126", "start": s, "end": s + 8}
    assert _cites(t2, "dacc", known, [tag]) == [("corpus", "cpc", 126)]


def test_missing_number_after_another_act_named_in_the_comma():
    t = ("Resta fermo il decreto-legge 9 settembre 1988, n. 397, convertito dalla legge 9 novembre 1988, n. 475, "
         "ad eccezione dell'articolo 9 e dell'articolo 9-quinquies come riformulato dal presente decreto.")
    known = {"tua": D(9)}
    assert _cites(t, "tua", known) == [("internal", "tua", 9), ("unresolved", "UNRESOLVED", 9)]
    # in a repealing comma every cited article is set aside: as historical when its act is known
    assert {c[0] for c in _cites("Sono abrogati " + t[len("Resta fermo "):], "tua", known)} == {"historical", "unresolved"}


def test_chained_list_takes_the_act_at_its_end():
    t = ("In caso di violazione dell'articolo 3, commi 1, 2, 5, 6 e 7, dell'articolo 4, commi 1, 2 e 3, "
         "dell'articolo 6-bis, dell'articolo 6-ter, comma 1, o dell'articolo 16, comma 4, del regolamento (UE) n. 531/2012, si applica")
    assert set(_classes(t, "cce")) == {"outsideCorpus"}


def test_missing_number_in_a_comma_about_another_act_is_set_aside():
    t = ("b) delitti previsti dal capo I del codice penale, esclusi quelli indicati dagli articoli 329 e 335;\n"
         "c) delitti previsti dagli articoli 416, 416-bis, da 600-bis a 600-sexies puniti con reclusione, 644 del codice penale;")
    known = {"cpp": {(329, 0, 0, 0): False, (335, 0, 0, 0): True, (416, 0, 0, 0): False}}
    got = _cites(t, "cpp", known)
    assert got[0] == ("internal", "cpp", 329)  # live: by convention its own
    assert got[1] == ("internal", "cpp", 335)  # repealed but its own: a finding, by drafting convention
    assert ("unresolved", "UNRESOLVED", 416) in got  # 416-bis: missing


def test_chain_ending_in_a_corpus_act_is_vague():
    assert _classes("dell'articolo 3, comma 1, e dell'articolo 4 del codice civile", "cpp") == ["unresolved", "corpus"]


def test_numbered_lines_inside_a_quoted_novella_do_not_split_the_comma():
    t = ('19. Nel decreto legislativo 12 aprile 2006, n. 163, sono apportate le seguenti modificazioni:\n'
         'g) l\'articolo 245-quater e\' sostituito dal seguente: "Art.\n245-quater. Sanzioni alternative.\n'
         '1. Le sanzioni alternative sono disciplinate dal codice.";\n20. Si applica l\'articolo 3.')
    from cite import comma_spans
    assert len(comma_spans(t)) == 2
    assert [c[0] for c in _cites(t, "cpacoord", {"cpacoord": D(3)})] == ["unresolved", "unresolved", "internal"]


def test_quotes_pair_by_position_not_by_count():
    from cite import quoted_spans
    t = 'legali.". b) le parole: "dell\'articolo 5" sono sostituite: "Art.\n7. Testo.";'
    spans = quoted_spans(t)
    assert (t.index('"dell'), t.index('" sono') + 1) in spans
    assert any(a <= t.index("Art.") < b for a, b in spans)


def test_repealing_comma_is_set_aside():
    t = "1. Gli articoli da 4 a 52 del decreto legislativo 3 aprile 2006, n. 152, sono abrogati."
    assert {c[0] for c in _cites(t, "tua")} == {"unresolved"}


def test_source_note_line_and_act_before_article():
    t = "1. Il Comitato e' istituito.\n(legge 9 dicembre 1977, n. 903, articoli 4, 9, 10, 11 e 12)"
    assert set(_classes(t, "cpo")) == {"unresolved"}
    assert _classes("1. Si applica la legge 9 dicembre 1977, n. 903, articolo 4, ai lavoratori.", "cpo") == ["unresolved"]
    assert _classes("1. Si applica l'articolo 4 ai lavoratori (salvo deroghe).", "cpo") == ["internal"]


def test_repeal_list_sets_aside_every_cited_article():
    t = ("1. A decorrere dalla data di entrata in vigore del presente codice sono abrogate le seguenti disposizioni:\n\n"
         "a) gli articoli 213 e 1291 del codice della navigazione;\nb) l'articolo 52 della legge 9 febbraio 1963, n. 82;\n\n"
         "2. Si applica l'articolo 4 del codice della navigazione.")
    got = _cites(t, "nautica")
    assert got[:2] == [("historical", "cnav", 213), ("historical", "cnav", 1291)]
    assert got[2][0] == "outsideCorpus" and got[3] == ("corpus", "cnav", 4)


def test_list_after_an_act_and_a_colon_belongs_to_that_act():
    # dacpp 245: "le seguenti disposizioni del codice: a) articolo 104; ... m) articolo 564;"
    t = ("2. Nei procedimenti indicati nel comma 1 si osservano, inoltre, le seguenti disposizioni del codice:\n"
         "a) articolo 104;\nb) articolo 200;\ne) articolo 296 comma 3, per i soli procedimenti pendenti;\n"
         "m) articolo 564;")
    assert [(k, a[0]) for k, a in _targets(t, "dacpp")] == [("cpp", 104), ("cpp", 200), ("cpp", 296), ("cpp", 564)]
    # a list whose lead-in names no act stays the citing act's own
    t2 = "2. Si applicano le seguenti disposizioni:\na) articolo 104;\nb) articolo 200;"
    assert [k for k, _ in _targets(t2, "dacpp")] == ["dacpp", "dacpp"]
    # prose between the colon and the citation breaks the list
    t3 = "le disposizioni del codice:\na) articolo 104.\nIl giudice applica l'articolo 200;"
    assert [k for k, _ in _targets(t3, "dacpp")] == ["cpp", "dacpp"]


def test_list_lead_in_does_not_reach_prose_items():
    # protciv 33: the items cite in their own words; the lead-in act is not theirs
    t = ("3. Ai sensi di quanto previsto dall'articolo 41, comma 6, del decreto legislativo 3 luglio 2017, n. 117:\n"
         "a) sono reti associative quelle iscritte nell'Elenco di cui all'articolo 34;")
    assert [k for k, _ in _targets(t, "protciv")][-1] == "protciv"


def test_codice_abrogato_is_not_the_parent_code():
    # dacpp 251: the repealed 1930 code, not the c.p.p.
    assert _classes("le misure previste dall'articolo 282 comma 1 del codice abrogato", "dacpp") == ["unresolved"]
    assert _classes("dell'articolo 292 del codice previgente", "dacpp") == ["unresolved"]


def test_semicolon_list_of_articles_reaches_its_act():
    # cnav 604
    t = "Si applicano gli articoli 430, secondo comma; 431 a 433; 438 del codice di procedura civile."
    assert {k for k, _ in _targets(t, "cnav")} == {"cpc"}
    # a semicolon before a new list item still ends the clause
    t2 = "nei casi previsti dall'articolo 2343;\n3) per la veridicita' delle comunicazioni ai sensi del codice penale"
    assert [k for k, _ in _targets(t2, "cc")] == ["cc"]


def test_e_seguenti_does_not_end_the_clause():
    # protciv 3, a source note in the rubric
    t = "(Articolo 14, commi 27 e ss., decreto-legge 78/2010, conv. legge 122/2010)"
    assert _classes(t, "protciv") != ["internal"]


def test_contracts_codes_by_name():
    t = ("dall'articolo 163 e seguenti del codice dei contratti pubblici relativi a lavori, servizi e forniture, "
         "di cui al decreto legislativo 12 aprile 2006, n. 163")
    assert _targets(t, "contratti23") == [("contratti06", (163, 0, 0, 0))]
    # three codes share the short name: in the corpus, but which one is not said
    assert _classes("dall'articolo 80 del codice dei contratti pubblici", "cci") == ["unresolved"]
    # ... unless the decree follows (antimafia 34, cpa 121)
    t = "ai sensi dell'articolo 213 del codice dei contratti pubblici, di cui al decreto legislativo 18 aprile 2016, n. 50, dall'Autorita'"
    assert _targets(t, "antimafia") == [("contratti16", (213, 0, 0, 0))]
    t = "dall'articolo 18 del codice dei contratti pubblici, di cui al decreto legislativo di attuazione della legge n. 78 del 2022, qualora"
    assert _targets(t, "cpa") == [("contratti23", (18, 0, 0, 0))]


def test_tag_does_not_choose_among_the_contracts_codes():
    # Normattiva links every "codice dei contratti pubblici" to D.Lgs. 163/2006, even for the 2016 and 2023 codes
    t = "stabilito dall'articolo 18 del codice dei contratti pubblici, qualora"
    s = t.index("articolo 18")
    tag = {"href": "/akn/it/act/decretoLegislativo/stato/2006-04-12/163/!main#art_18",
           "text": "articolo 18 del codice dei contratti pubblici", "start": s, "end": s + 45}
    assert _cites(t, "cpa", known={"contratti06": D(18), "cpa": D(1)}, tagged=[tag]) == [("unresolved", "UNRESOLVED", 18)]


def test_questo_codice_is_the_citing_code():
    # cnav 681
    t = ("ai sensi dell'articolo 677 di questo codice, quanto del ricavato della vendita e' regolata dagli "
         "articoli 510 a 512; 596 a 598 del codice di procedura civile.")
    assert _targets(t, "cnav")[0] == ("cnav", (677, 0, 0, 0))


def test_link_contradicted_by_the_words_after_it_is_not_used():
    # contratti23 225: Normattiva links "214" to D.Lgs. 163/2006, the words name D.Lgs. 50/2016
    t = ("le disposizioni di cui agli articoli 213 commi 8, 9 e 10, 214, comma 6 del codice dei contratti pubblici, "
         "di cui al decreto legislativo 18 aprile 2016, n. 50 continuano ad applicarsi")
    s = t.index("214")
    e = t.index(", di cui al")  # the link covers the code's name too
    tag = {"href": "/akn/it/act/decretoLegislativo/stato/2006-04-12/163/!main#art_214-com6", "text": t[s:e],
           "start": s, "end": e}
    known = {"contratti06": D(213, 214), "contratti16": D(213, 214)}
    assert ("corpus", "contratti06", 214) not in _cites(t, "contratti23", known, [tag])
    assert ("corpus", "contratti06", 214) not in _cites(t, "contratti23", known, [dict(tag, end=s + 3, text="214")])
    # a link the words after it confirm is kept
    t2 = "le disposizioni 214, comma 6, del decreto legislativo 12 aprile 2006, n. 163, continuano ad applicarsi"
    s2 = t2.index("214")
    tag2 = dict(tag, start=s2, end=s2 + 3, text="214")
    assert ("corpus", "contratti06", 214) in _cites(t2, "contratti23", known, [tag2])


def test_link_covering_the_act_name_is_read_from_its_number():
    t = "si applica l'articolo 214 del decreto legislativo 12 aprile 2006, n. 163, ai lavori"
    s = t.index("214")
    tag = {"href": "/akn/it/act/decretoLegislativo/stato/2006-04-12/163/!main#art_214", "text": t[s:s + 3],
           "start": s, "end": s + 3}
    from cite import _words_name_other
    assert not _words_name_other(t, s, "contratti23", "contratti06")
    assert _words_name_other(t.replace("12 aprile 2006, n. 163", "18 aprile 2016, n. 50"), s, "contratti23", "contratti06")


def test_article_after_a_closed_commi_list_is_a_new_article():
    t = "agli articoli 22, commi 3 e 4, e 22-bis, comma 1, della legge 1° aprile 1999, n. 91, si applica"
    cs = extract(t, "cp")
    assert [(c["target_key"], tuple(c["article"]), c["comma"]) for c in cs] == [
        (None, (22, 0, 0, 0), 3), (None, (22, 2, 0, 0), 1)]


def test_article_after_commi_list_without_conjunction():
    t = ("per i reati di cui all'articolo 12, commi 1, 3 e 3-ter, 12-bis del testo unico delle disposizioni "
         "concernenti la disciplina dell'immigrazione")
    assert [tuple(c["article"]) for c in extract(t, "cp")] == [(12, 0, 0, 0), (12, 2, 0, 0)]


def test_article_after_ordinal_commas():
    t = ("dagli articoli 2, primo e secondo comma, e 3, comma primo e secondo, del decreto legislativo "
         "16 marzo 1946, n. 98.")
    assert [tuple(c["article"]) for c in extract(t, "cost")] == [(2, 0, 0, 0), (3, 0, 0, 0)]


def test_numbers_inside_an_open_commi_or_lettere_list_are_not_articles():
    assert [tuple(c["article"]) for c in extract(
        "all'articolo 5, commi 1, 2 e 3, del decreto legislativo 10 marzo 2000, n. 74", "cc")] == [(5, 0, 0, 0)]
    assert [tuple(c["article"]) for c in extract(
        "all'articolo 5, comma 1, lettere a) e b), del decreto legislativo 10 marzo 2000, n. 74", "cc")] == [(5, 0, 0, 0)]


def test_number_in_running_text_after_qualifiers_is_not_an_article():
    assert [tuple(c["article"]) for c in extract(
        "dell'articolo 2, primo comma, e 25 per cento del valore", "cc")] == [(2, 0, 0, 0)]


def test_list_goes_on_after_the_new_article():
    t = "negli articoli 958, secondo comma, 961, secondo comma, 962, 965, 968, 971 e 973."
    assert [tuple(c["article"])[0] for c in extract(t, "cc")] == [958, 961, 962, 965, 968, 971, 973]


def test_ordinal_number_with_degree_sign_is_not_an_article():
    t = "dell'articolo 2, terzo comma, 4° periodo, del presente codice"
    assert [tuple(c["article"]) for c in extract(t, "cc")] == [(2, 0, 0, 0)]


def _long_list(n):
    return ", ".join(str(100 + 3 * i) for i in range(n))


def test_long_list_after_qualifiers_is_read_to_its_end():
    t = f"previsti dagli articoli 14, primo comma, {_long_list(60)} e 644, commessi in danno"
    got = [tuple(c["article"])[0] for c in extract(t, "cp")]
    assert got == [14] + [100 + 3 * i for i in range(60)] + [644]
    assert {c["target_key"] for c in extract(t, "cp")} == {"cp"}


def test_act_after_a_long_list_is_found():
    t = f"agli articoli 5, comma 2, {_long_list(60)} e 644 della legge 24 novembre 1981, n. 689."
    cs = extract(t, "cp")
    assert len(cs) == 62 and {c["target_key"] for c in cs} == {None}


def test_article_after_ordinals_and_comma_with_e_only():
    t = "degli articoli 1899, secondo comma, 1917, terzo e quarto comma e 1926 non possono essere derogate"
    assert [tuple(c["article"])[0] for c in extract(t, "cc")] == [1899, 1917, 1926]


def test_last_article_of_a_list_before_running_text_is_kept():
    t = "per i delitti di cui agli articoli 314, primo comma, 317, 318 e 320 importa altresi' l'estinzione"
    assert [tuple(c["article"])[0] for c in extract(t, "cp")] == [314, 317, 318, 320]


def test_chained_article_is_not_taken_twice():
    t = "ai sensi dell'articolo 3, commi 1 e 2, e dell'articolo 4, comma 2, del presente codice"
    arts = [tuple(c["article"])[0] for c in extract(t, "cc")]
    assert arts.count(4) <= 1 and arts.count(3) == 1


def test_a_list_is_kept_when_a_conjunction_joins_it_to_running_text():
    # "e 35-duodecies e la relativa disciplina di attuazione" (#36)
    for after in ("si applicano.", "e la relativa disciplina.", "nonche' le norme di attuazione.", "o altre norme."):
        cs = extract(f"Gli articoli 34, 35, commi 2 e 3, 35-bis e 36, comma 1, {after}", "codice.civile")
        assert [(c["article"][:2], c["comma"]) for c in cs][2:] == [([35, 2], None), ([36, 0], 1)], after
    cs = extract("Gli articoli 16 e 17, comma 1, e 25 e la quota.", "codice.civile")
    assert [c["article"][0] for c in cs] == [16, 17]


def test_ranges_and_the_lists_after_them():
    def read(said):
        return [(c["article"][0], c["comma"], c["via_range"]) for c in extract(f"Si applicano gli {said} del codice civile.", "codice.penale")]
    # each article is said to stand in a range or not by its own words (#36)
    assert read("articoli da 1 a 2, 20 e 21") == [(1, None, True), (2, None, True), (20, None, False), (21, None, False)]
    assert read("articoli 1, da 4 a 5, comma 2, e 9") == [(1, None, False), (4, None, True), (5, None, True), (9, None, False)]
    assert read("articoli 71, commi da 1 a 5, e 72") == [(71, 1, False), (72, None, False)]
    # one article read so far, and the words say "articoli"
    assert read("articoli 70, 71, commi da 1 a 5, e 72")[-1][0] == 71
    assert [c["article"][0] for c in extract("Si applica l'articolo 71, commi da 1 a 5, e 72 del codice civile.", "codice.penale")] == [71]


def test_numbers_lower_than_the_article_are_commi_not_articles():
    t1 = "ai sensi degli articoli 186, commi 2, lettera c), 2-bis e 7, 186-bis, comma 6, e 187, sono assegnati"
    assert [tuple(c["article"]) for c in extract(t1, "cds")] == [(186, 0, 0, 0), (186, 2, 0, 0), (187, 0, 0, 0)]
    t2 = "ai sensi dell'articolo 29-sexies, comma 9-bis, 9-bis.1, 9-ter o 9-quater, ovvero ai sensi"
    assert [tuple(c["article"]) for c in extract(t2, "tua")] == [(29, 6, 0, 0)]
    t3 = "violano gli articoli 107, comma 5, 109, commi 2, ultimo periodo, 3, 4, 4-bis e 6, 109-bis, 110, commi 2 e 3,"
    assert [tuple(c["article"])[:2] for c in extract(t3, "cap")] == [(107, 0), (109, 0), (109, 2), (110, 0)]
    # the commi go on after the letters or the sentence of one of them, also where they go up from the article (#27)
    t4 = "derivante dall'articolo 1, commi 1, lettere a) e b), 2, 3, 4, 5, e 7, del codice civile, pari a"
    assert [tuple(c["article"]) for c in extract(t4, "cpc")] == [(1, 0, 0, 0)]
    t5 = "previsto dall'articolo 3, commi 1, 2, 5, 6, primo periodo, 7, 8 e 9, del codice civile, e"
    assert [tuple(c["article"]) for c in extract(t5, "cpc")] == [(3, 0, 0, 0)]
    t6 = "previste dagli articoli 103, commi 1, 6, 7, 8 e 104, comma 1, del codice civile, sono"
    assert [tuple(c["article"]) for c in extract(t6, "cpc")] == [(103, 0, 0, 0), (104, 0, 0, 0)]


def test_no_extra_articles_when_the_clause_names_an_act_later():
    t = ("c) delitti previsti dagli articoli 416, 420, terzo comma, 429, secondo comma, 440, 449, secondo comma, "
         "564, da 600-bis a 600-sexies puniti con reclusione non inferiore nel massimo a cinque anni, 609-bis e 644 "
         "del codice penale; d) reati")
    assert {tuple(c["article"])[0] for c in extract(t, "cpp")} <= {416, 420, 600, 601, 602, 603, 604, 605}


def test_the_ordinal_of_a_comma_is_not_an_article():
    t = "nei casi previsti dagli articoli 135, 2° comma, e 136 del presente codice"
    assert [tuple(c["article"])[0] for c in extract(t, "cc")] == [135, 136]
    t = "a norma dell'articolo 135, 2° e 3° comma, del presente codice"
    assert [(tuple(c["article"])[0], c.get("comma")) for c in extract(t, "cc")] == [(135, 2)]
    assert [tuple(c["article"])[0] for c in extract("l'articolo 1° del presente codice", "cc")] == [1]
    # written with a dot, or as a plain number with no number after "comma" (#27)
    for words in ("2.o e 3.o comma", "2.° comma", "2 comma", "2 e 3 comma"):
        t = f"a norma dell'articolo 135, {words}, del presente codice"
        assert [(tuple(c["article"])[0], c.get("comma")) for c in extract(t, "cc")] == [(135, 2)], words
    for said in ("comma 3", "comma II", "comma (3)", "commi da 1 a 3", "comma n. 3", "comma a)", "comma b)", "comma tredicesimo"):
        t = f"a norma degli articoli 135, 136 {said}, del presente codice"
        assert [tuple(c["article"])[0] for c in extract(t, "cc")] == [135, 136], said
    # the letter an act's short name begins with is not the letter of a comma: d.m. 540/1995 "art. 10, 3 e 4 comma D.P.R. 3/57"
    for act in ("D.P.R. 3/57", "D. P. R. 3/57", "D.Lgs. 5/2000", "D. Lgs. 5/2000", "L. 241/1990", "l. n. 241/1990", "R.D. 5/1930", "c.p."):
        for words in ("3 comma", "3 e 4 comma"):
            assert [(tuple(c["article"])[0], c.get("comma")) for c in extract(f"art. 10, {words} {act}", "cc")] == [(10, 3)], act


def test_an_article_written_with_a_slash_before_bis_is_the_bis():
    assert [tuple(c["article"])[:2] for c in extract("gli articoli 36 e 36/bis del presente codice", "cc")] == [(36, 0), (36, 2)]


def test_comma_01_is_not_given_as_comma_1():
    for words, comma in (("comma 1", 1), ("comma 10", 10), ("comma 01", None), ("commi 01 e 2", None), ("01 comma", None)):
        assert [(tuple(c["article"])[0], c["comma"]) for c in extract(f"di cui all'articolo 135, {words}, del codice penale",
                                                                      "cc")] == [(135, comma)], words
