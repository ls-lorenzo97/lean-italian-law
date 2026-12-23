import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from commi import comma_desig, comma_table, extract_comma_refs, predates_target, subsidiary_act, table_certain  # noqa: E402


def _refs(text, self_key="cc", subsidiary=False):
    return [(r["kind"], r["target_key"], tuple(r["article"]) if r["article"] else None, [tuple(c) for c in r["commi"]])
            for r in extract_comma_refs(text, self_key, subsidiary)]


def test_comma_designations():
    assert comma_desig("secondo") == (2, 0)
    assert comma_desig("2-bis") == (2, 2)
    assert comma_desig("4 ter") == (4, 3)
    assert comma_desig("1°") == (1, 0)
    assert comma_desig("dodicesimo") == (12, 0)
    assert comma_desig("ultimo") is None


def _article(*commi):
    """An article of the paragraph layout. commi: (label, text)."""
    return {"commi_nums": [n for n, _ in commi], "commi": [t for _, t in commi], "text": "\n\n".join(t for _, t in commi)}


def test_comma_01_is_not_comma_1():
    # an amendment puts comma 01 before comma 1: art. 161 of the code of criminal procedure (#11)
    assert comma_desig("01.") == (0, 1) and comma_desig("1.") == (1, 0) and comma_desig("02") == (0, 2)
    assert comma_desig("01-bis") is None
    assert _refs("gli avvertimenti di cui all'articolo 161, comma 01, che", "cpp") == [("article", "cpp", (161, 0, 0, 0), [(0, 1)])]
    assert _refs("previsti dall'articolo 161, commi 01, 1 e 3 e la", "cpp") == [
        ("article", "cpp", (161, 0, 0, 0), [(0, 1), (1, 0), (3, 0)])]
    assert _refs("La Commissione di cui al comma 01 assume", "com") == [("self", "com", None, [(0, 1)])]
    assert _refs("di cui ai commi da 01 a 3", "cp") == []  # how many commi that is depends on the article


def test_the_table_of_an_article_with_a_comma_01():
    gone = "(( COMMA ABROGATO DALLA L. 1 GENNAIO 2010, N. 1 ))"
    a = _article(("01.", gone), ("1.", "Testo."), ("2.", "Testo."))
    assert comma_table(a) == [((0, 1), True), ((1, 0), False), ((2, 0), False)] and table_certain(a)
    b = _article(("01.", "Testo."), ("1.", gone), ("1-bis.", "Testo."), ("2.", "Testo."))
    assert comma_table(b) == [((0, 1), False), ((1, 0), True), ((1, 2), False), ((2, 0), False)] and table_certain(b)
    assert table_certain(_article(("01.", "Testo."), ("02.", "Testo."), ("1.", "Testo.")))
    # a number is skipped, or the order is not the one the numbers say: the count is not trusted
    assert not table_certain(_article(("01.", "Testo."), ("03.", "Testo."), ("1.", "Testo.")))
    assert not table_certain(_article(("02.", "Testo."), ("1.", "Testo.")))
    assert not table_certain(_article(("01.", "Testo."), ("2.", "Testo.")))


def test_the_labels_in_the_text_may_start_from_01():
    a = {"commi": ["(Rubrica)\n01. Testo primo.\n1. Testo secondo.\n2. Testo terzo."]}
    assert comma_table(a) == [((0, 1), False), ((1, 0), False), ((2, 0), False)] and table_certain(a)


def test_post_article_ordinal():
    assert _refs("ai sensi dell'articolo 1136, secondo comma, si applica") == [("article", "cc", (1136, 0, 0, 0), [(2, 0)])]


def test_post_article_numbered_with_suffix_and_letter():
    assert _refs("di cui all'articolo 12, comma 2-bis, lettera a), sono", "cp") == [("article", "cp", (12, 0, 0, 0), [(2, 2)])]


def test_post_article_list_of_commi():
    assert _refs("l'articolo 5, commi 2, 3 e 4, si applica") == [("article", "cc", (5, 0, 0, 0), [(2, 0), (3, 0), (4, 0)])]
    assert _refs("l'articolo 5, primo e secondo comma, si applica") == [("article", "cc", (5, 0, 0, 0), [(1, 0), (2, 0)])]


def test_post_article_other_code():
    assert _refs("l'articolo 52, secondo comma, del codice penale", "cc") == [("article", "cp", (52, 0, 0, 0), [(2, 0)])]


def test_pre_article_ordinal_and_number():
    assert _refs("con la maggioranza indicata dal quinto comma dell'art. 1136, possono") == [("article", "cc", (1136, 0, 0, 0), [(5, 0)])]
    assert _refs("di cui al comma 3 dell'articolo 7 del presente codice", "cp") == [("article", "cp", (7, 0, 0, 0), [(3, 0)])]
    assert _refs("indicati nel 1° comma dell'art. 9") == [("article", "cc", (9, 0, 0, 0), [(1, 0)])]


def test_range_of_commi():
    assert _refs("di cui ai commi da 1 a 3", "cp") == [("self", "cp", None, [(1, 0), (2, 0), (3, 0)])]


def test_self_reference():
    assert _refs("Nel caso previsto dal terzo comma, il giudice provvede.") == [("self", "cc", None, [(3, 0)])]
    assert _refs("ai sensi del comma 4 del presente articolo", "cp") == [("self", "cp", None, [(4, 0)])]


def test_relative_and_last_commi_are_ignored():
    assert _refs("nel caso previsto dal comma precedente e dall'ultimo comma") == []


def test_self_reference_after_another_article_in_the_sentence_is_ambiguous():
    # "terzo comma" may belong to art. 1153 here, so it is not taken as a self reference
    assert _refs("Si applica l'articolo 1153 e, nel caso del terzo comma, il giudice provvede.") == []


def test_self_reference_in_a_new_sentence_after_another_article():
    assert _refs("Si applica l'articolo 1153. Nel caso del terzo comma il giudice provvede.") == [
        ("self", "cc", None, [(3, 0)])]


def test_comma_of_another_act_is_outside():
    rs = extract_comma_refs("l'articolo 3, comma 2, della legge 31 maggio 1995, n. 218", "cc")
    assert [(r["kind"], r["target_key"]) for r in rs] == [("article", None)]
    assert extract_comma_refs("ai sensi del comma 2 della legge 4 maggio 1990, n. 107", "cc") == []


def test_multi_article_citation_is_skipped():
    assert _refs("gli articoli 5 e 6, secondo comma, si applicano") == []


def test_comma_table_from_nums_and_stubs():
    art = {"commi": ["Testo uno.", "COMMA ABROGATO DAL D.L. 23 MAGGIO 2008, N. 92.", "Testo."],
           "commi_nums": ["1.", "1-bis.", "2."]}
    assert comma_table(art) == [((1, 0), False), ((1, 2), True), ((2, 0), False)]


def test_comma_table_by_position():
    art = {"commi": ["Primo.", "((COMMA ABROGATO DALLA L. 25 NOVEMBRE 1962, N. 1634)).", "Terzo."]}
    assert comma_table(art) == [((1, 0), False), ((2, 0), True), ((3, 0), False)]


def test_comma_table_text_mentioning_abrogato_is_not_a_stub():
    art = {"commi": ["L'offesa non puo' essere ritenuta ... ABROGATO dal decreto, quando ..."]}
    assert comma_table(art) == [((1, 0), False)]


def test_old_layout_single_newline_after_a_full_stop_starts_a_comma():
    art = {"commi": ["Chiunque cagiona ... e' punito con la reclusione da tre mesi a due anni.\n"
                     "Chiunque cagiona a una donna per colpa un parto prematuro e' punito."]}
    assert comma_table(art) == [((1, 0), False), ((2, 0), False)]
    assert table_certain(art)


def test_old_layout_list_capoverso_makes_the_table_uncertain():
    art = {"commi": ["Si devono trascrivere:\n1) le domande di risoluzione dei contratti.\n"
                     "Se la domanda e' trascritta dopo cinque anni, la sentenza non pregiudica i terzi."]}
    assert comma_table(art) == [((1, 0), False)]
    assert not table_certain(art)


def test_old_layout_line_break_before_a_capital_without_full_stop_is_uncertain():
    art = {"commi": ["di rappresentare una societa'\nAi fini della registrazione delle sedi secondarie"]}
    assert not table_certain(art)


def test_numbered_layout_is_certain():
    art = {"commi": ["Uno.", "Due.\nAltro periodo."], "commi_nums": ["1.", "2."], "commi_reliable": True}
    assert comma_table(art) == [((1, 0), False), ((2, 0), False)]
    assert table_certain(art)


def test_comma_after_an_unrecognised_article_number_is_not_self():
    # "articoli ... 615, secondo comma" (an elided list): the comma belongs to art. 615
    assert _refs("preveduti dagli articoli ... 615, secondo comma, 617-ter, primo comma", "cp") == []


def test_article_numbers_after_a_comma_are_not_commi():
    assert _refs("ai sensi degli articoli 450, comma 2, 456, 552 e 601 sia eseguita", "cp") == [
        ("article", "cp", (450, 0, 0, 0), [(2, 0)])]
    assert _refs("le disposizioni degli articoli 192, commi 3 e 4, 195, comma 7, 203", "cp") == [
        ("article", "cp", (192, 0, 0, 0), [(3, 0), (4, 0)])]  # 195 is not matched by cite.py: skipped


def test_numbered_layout_inline_labels_and_continuations():
    art = {"commi": ["Testo uno.", "1-bis. Testo inserito.", "a) lettera che continua", "Secondo.\n2-bis. Altro."],
           "commi_nums": ["1.", "", "", "2."]}
    assert comma_table(art) == [((1, 0), False), ((1, 2), False), ((2, 0), False), ((2, 2), False)]
    assert table_certain(art)


def test_numbered_layout_with_labels_out_of_order_is_uncertain():
    art = {"commi": ["Uno.", "Due.", "1-bis. Inserito dopo."], "commi_nums": ["1.", "2.", ""]}
    assert not table_certain(art)


def test_amending_provisions_and_quotes_are_skipped():
    assert _refs("Al decreto legislativo n. 385 sono apportate le seguenti modificazioni: a) all'articolo 39, "
                 "comma 4, le parole «a revocatoria» sono soppresse.") == []
    assert _refs("b) il comma 3 e' sostituito dal seguente: «3. La fideiussione»") == []
    assert _refs("Si applica il testo «di cui al comma 9» e il comma 2.") == [("self", "cc", None, [(2, 0)])]


def test_anaphoric_and_act_named_before():
    assert _refs("legge 23 dicembre 1993, n. 559: articolo 5, comma 3, limitatamente alle parole") == []
    assert _refs("rientra nella fattispecie di cui al citato articolo 5, comma 3 o, in alternativa") == []
    assert _refs("istituiti ai sensi del citato comma 2-sexies, ove la persona dimori") == []
    assert _refs("per il personale di cui al comma 2-bis, lettera b) del medesimo articolo 679;") == []
    assert _refs("nel caso di cui al comma 4 di detto articolo, il giudice") == []


def test_abrogation_lists_are_skipped():
    assert _refs("A decorrere dalla data di entrata in vigore del codice, sono o restano abrogati i seguenti atti: "
                 "939) decreto legislativo 28 novembre 1997, n. 459, a esclusione del comma 5 dell'articolo 4; "
                 "39-vicies semel, commi 38, 40 e 42;", "com") == []
    assert _refs("Restano abrogati gli articoli 3 e 4, e il comma 2 dell'articolo 9.", "com") == []


def test_subsidiary_acts_are_recognised_from_the_title():
    assert subsidiary_act("Approvazione del Regolamento per l'esecuzione del Codice della navigazione")
    assert subsidiary_act("Regolamento di esecuzione e di attuazione del nuovo codice della strada.")
    assert subsidiary_act("Norme di attuazione, di coordinamento e transitorie del codice di procedura penale")
    assert subsidiary_act("Regolamento di attuazione del Codice della proprieta' industriale")
    assert not subsidiary_act("Codice della normativa statale in tema di ordinamento e mercato del turismo, "
                              "nonche' attuazione della direttiva 2008/122/CE")
    assert not subsidiary_act("Codice civile")
    assert not subsidiary_act(None)


def test_in_a_subsidiary_act_the_code_is_another_act():
    # "del Codice" in a regolamento di attuazione names the parent code, not the regolamento
    assert _refs("ai sensi dell'articolo 13, comma 2 del Codice, e' necessario", "reg", subsidiary=True) == []
    assert _refs("ai sensi dell'articolo 13, comma 2, si provvede", "reg", subsidiary=True) == \
        [("article", "reg", (13, 0, 0, 0), [(2, 0)])]
    assert _refs("ai sensi dell'articolo 13, comma 2 del codice", "cpi") == [("article", "cpi", (13, 0, 0, 0), [(2, 0)])]


def test_unnumbered_paragraph_with_comma_labels_is_read_by_its_labels():
    # Normattiva often gives a whole article as one paragraph without <num>: "(Rubrica)\n1. ...\n2. ..."
    art = {"commi": ["(Autorizzazioni)\n1. L'autorizzazione e' rilasciata:\na) per le strade statali;\n"
                     "b) per le autostrade.\n2. Tutte le procedure sono semplici.\n2-bis. Inserito.\n3. Il soggetto."],
           "commi_nums": [""], "commi_reliable": False}
    assert comma_table(art) == [((1, 0), False), ((2, 0), False), ((2, 2), False), ((3, 0), False)]
    assert table_certain(art)
    art = {"commi": ["Attivita' di protezione civile (Articoli 3, 3-bis, legge 225/1992)\n\n1. Uno.\n2. Due."]}
    assert comma_table(art) == [((1, 0), False), ((2, 0), False)]
    assert table_certain(art)


def test_unnumbered_paragraph_with_labels_and_doubtful_text_is_uncertain():
    lead_is_a_sentence = {"commi": ["Il giudice provvede.\n1. Uno.\n2. Due."]}
    assert not table_certain(lead_is_a_sentence)
    out_of_order = {"commi": ["1. Uno.\n2. Due elenca:\n1. Tizio;\n2. Caio."]}
    assert not table_certain(out_of_order)


def test_comma_phrase_before_an_article_belongs_to_it():
    assert _refs("Si applicano il comma 1 dell'articolo 232, i commi 2, 3 e 4 dell'articolo 233, il comma 1 "
                 "dell'articolo 236.", "cap") == [("article", "cap", (232, 0, 0, 0), [(1, 0)]),
                                                 ("article", "cap", (233, 0, 0, 0), [(2, 0), (3, 0), (4, 0)]),
                                                 ("article", "cap", (236, 0, 0, 0), [(1, 0)])]
    assert _refs("ai sensi dell'articolo 29-quater, commi 1 e 13, dell'articolo 29-sexies, commi 1-bis e 6 e "
                 "dell'articolo 29-decies, comma 2.", "tua") == [
        ("article", "tua", (29, 4, 0, 0), [(1, 0), (13, 0)]),
        ("article", "tua", (29, 6, 0, 0), [(1, 2), (6, 0)]),
        ("article", "tua", (29, 10, 0, 0), [(2, 0)])]


def test_ordinals_after_an_unmatched_article_number_are_not_self():
    assert _refs("si applicano le disposizioni degli articoli 549 a 551; 553 a 555; 556 primo, secondo, quarto e "
                 "quinto comma, 557 a 560.", "cnav") == []


def test_self_comma_coordinated_with_another_article_comma_is_skipped():
    assert _refs("Se non e' stata pronunciata l'ordinanza prevista dal comma 4 ovvero quella prevista dal comma 6 "
                 "dell'articolo 292 del codice abrogato, la cauzione e' restituita.", "dacpp") == []


def test_self_comma_after_a_semicolon_following_another_article_is_skipped():
    assert _refs("si applicano i commi 4, 5, 7 e 8 dell'articolo 47; ai fini dell'applicazione del comma 8 rileva "
                 "anche il mutamento.", "ptrib") == [("article", "ptrib", (47, 0, 0, 0), [(4, 0), (5, 0), (7, 0), (8, 0)])]


def test_rubric_with_source_notes_is_not_read():
    assert _refs("Attivita' (Articolo 14, commi 27 e ss., decreto-legge 78/2010)\n\n1. Fanno parte i soggetti "
                 "di cui al comma 2.\n2. Altro.", "protciv") == [("self", "protciv", None, [(2, 0)])]
    # an article that starts with a comma 01
    assert _refs("Attivita' (Articolo 14, commi 27 e ss., decreto-legge 78/2010)\n\n01. Fanno parte i soggetti "
                 "di cui al comma 2.\n1. Altro.", "protciv") == [("self", "protciv", None, [(2, 0)])]


def test_act_named_later_in_the_sentence_makes_the_target_unknown():
    # cite.py now reads the semicolon list through to its act: the c.p.c., not the citing cnav
    assert _refs("Si applicano gli articoli 430, secondo comma; 431 a 433; 438 del codice di procedura civile.",
                 "cnav") == [("article", "cpc", (430, 0, 0, 0), [(2, 0)])]


def test_list_item_blocks_and_hidden_commi_make_the_table_uncertain():
    assert not table_certain({"commi": ["E' competente qualunque ne sia il valore:", "3) per le cause relative.",
                                        "4) NUMERO ABROGATO DAL D.L. 18 OTTOBRE 1995, N. 432."]})
    t = "Questa disposizione si applica sempre. La parte che non eccepisce non puo' impugnare il lodo."
    assert table_certain({"commi": [t], "text": t})
    assert not table_certain({"commi": [t], "text": t, "amended": [[0, len(t)]]})  # an amendment may hide a comma


def test_gaps_and_malformed_labels_make_the_table_uncertain():
    assert not table_certain({"commi": ["1. Uno.\n3. Tre."]})
    assert not table_certain({"commi": ["Uno.", "Tre."], "commi_nums": ["1.", "3."], "commi_reliable": True})
    assert not table_certain({"commi": ["Uno:\nh) il corpo del reato.\n2 Le parti possono concordare."],
                              "commi_nums": ["1."], "commi_reliable": True})
    assert not table_certain({"commi": ["Uno:\ng) LETTERA SOPPRESSA.\n2-bis) Le utenze possono conferire."],
                              "commi_nums": ["1."], "commi_reliable": True})


def test_a_citation_written_before_the_cited_act_existed_is_not_judged():
    # c.p.m.p. (1941) citing "articolo 201 del codice di procedura penale": the 1930 code, not the 1988 one
    assert predates_target((1941, 2, 20), (1988, 9, 22), [100, 140], [])
    assert not predates_target((1941, 2, 20), (1988, 9, 22), [100, 140], [[90, 200]])  # amended later: judged
    assert not predates_target((1990, 1, 1), (1988, 9, 22), [100, 140], [])


def test_an_article_without_commi_text_has_no_certain_table():
    assert not table_certain({"commi": []})
    assert not table_certain({"text": "Testo."})
