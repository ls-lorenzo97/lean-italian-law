"""Centre-South regional converters: article and comma splitting on small pages shaped like the
sources (Lazio, Campania, Puglia, Gazzetta Ufficiale 3a Serie Speciale)."""
import argparse
import json
import os
import sys
import time

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "regions"))
import cs_common as C  # noqa: E402
import campania  # noqa: E402
import gu_regioni  # noqa: E402
import lazio  # noqa: E402
import puglia  # noqa: E402


def B(*texts):
    return [{"t": t, "r": [], "cls": ""} for t in texts]


def test_commi_follow_numbers_and_keep_lettere():
    c = C.split_commi(B("1. Primo comma:", "a) lettera;", "2. Secondo.", "2 bis. Inserito."))
    assert [x["n"] for x in c] == ["1.", "2.", "2 bis."]
    assert c[0]["t"] == "Primo comma:\na) lettera;"


def test_comma_01_and_comma_1_are_two_commi():
    def heads(*texts):
        return [x["n"] for x in C.split_commi(B(*texts))]
    # Lazio l.r. 22/1997 art. 3, Campania l.r. 14/2016 art. 40: comma 1 after a comma 01 put before it
    assert heads("01. Inserito.", "1. Primo.", "2. Secondo.") == ["01.", "1.", "2."]
    assert heads("01. Inserito.", "02. Inserito.", "1. Primo.", "2. Secondo.") == ["01.", "02.", "1.", "2."]
    assert heads("1. Primo.", "02. Inserito.", "2. Secondo.") == ["1.", "02.", "2."]
    assert heads("1. Primo.", "2. Secondo.", "02. voce;", "3. Terzo.") == ["1.", "2.", "3."]  # not a comma: 2 is past
    # a source that writes one of the numbers with a zero
    assert heads("01. Primo.", "2. Secondo.", "3. Terzo.") == ["01.", "2.", "3."]
    assert heads("3. Terzo.", "04. Quarto.", "5. Quinto.") == ["3.", "04.", "5."]
    # in one paragraph
    assert heads("01. Inserito. 1. Primo. 2. Secondo.") == ["01.", "1.", "2."]
    assert heads("1. Primo. 02. Inserito. 2. Secondo.") == ["1.", "02.", "2."]


def test_numbers_inside_a_quotation_do_not_split():
    c = C.split_commi(B("1. L'articolo 3 è sostituito dal seguente: «Art. 3", "1. Nuovo testo.",
                        "2. Altro.»", "2. Secondo comma."))
    assert [x["n"] for x in c] == ["1.", "2."]
    assert "Nuovo testo" in c[0]["t"]


def test_a_quotation_never_closed_does_not_hide_what_follows():
    # l.r. Lazio 13/2018, art. 4, comma 6: "“4. Agli oneri ... “Altri fondi” ... accantonamenti”." has a mark too few, and
    # articles 5 to 22 were in that comma (#39)
    act = B("Art. 4", "(Spese)", "5. Quinto.", "6. Il comma 4 è sostituito dal seguente:", "“4. Agli oneri si provvede: “Altri fondi”.",
            "8. Un numero della legge modificata.", "7. Dopo il comma 2 è aggiunto il seguente:", "“2 bis. La Regione concede.", "3. Quoted.”.",
            "8. Ottavo.", "8 bis. Inserito.", "Art. 9", "Art. 5", "(Entrata in vigore)", "1. L'articolo 2 è sostituito: «Art. 2", "Art. 6", "2. Citato.»",
            "2. Secondo.", "Art. 5 bis", "1. Primo.", "Art. 7", "1. Primo.")
    _, arts = C.articles_from_blocks(act)
    assert [a["n"] for a in arts] == ["Art. 4", "Art. 5", "Art. 5 bis", "Art. 7"]
    assert [[c["n"] for c in a["c"]] for a in arts] == [["5.", "6.", "7.", "8.", "8 bis."], ["1.", "2."], ["1."], ["1."]]
    assert arts[0]["c"][1]["t"].endswith("“Altri fondi”.\n8. Un numero della legge modificata.") and arts[0]["c"][-1]["t"] == "Inserito.\nArt. 9"
    # two quotations never closed, one after the other, and one at the end of the text
    _, arts = C.articles_from_blocks(B("Art. 1", "1. «Uno.", "Art. 2", "1. «Due.", "2. «Tre.", "Art. 3", "1. Fine «così."))
    assert [[c["t"] for c in a["c"]] for a in arts] == [["«Uno."], ["«Due.", "«Tre."], ["Fine «così."]]


def test_a_number_missing_outside_the_quotations_is_looked_for_in_them():
    # l.p. Bolzano reg. 50/2001: articles 8 to 25 were in the quotation that article 7 leaves open, because a closing
    # mark too many in article 25 closed it (#39)
    _, arts = C.articles_from_blocks(B("Art. 1", "1. È sostituito: «1. Ai fini", "2. Secondo.", "3. Terzo.", "4. Quarto».", "Art. 2",
                                       "1. È inserito: «Art. 9", "Art. 10", "1. Citato.»", "Art. 3", "1. «Aperta.", "Art. 4", "1. Primo.»", "Art. 5",
                                       "1. Primo.", "6. Sesto."))
    assert [(a["n"], [c["n"] for c in a["c"]]) for a in arts] == [
        ("Art. 1", ["1."]), ("Art. 2", ["1."]), ("Art. 3", ["1."]), ("Art. 4", ["1."]), ("Art. 5", ["1.", "6."])]
    c = C.split_commi(B("1. Dopo il comma 1: «2. Ai fini", "2. Secondo.", "3. Terzo».", "4. Quarto.", "5. Dopo il 5: «5 bis. X", "6. Y.»"))
    assert [x["n"] for x in c] == ["1.", "2.", "3.", "4.", "5."]


def test_the_hidden_numbers_that_fill_a_gap_are_the_laws():
    # l.r. Lazio 16/2022: article 10 quotes an article 10 and does not close it; a mark too many in article 23 (#39)
    def law(hidden, after):
        return [x for n in (1, *hidden) for x in (f"Art. {n}", "1. È sostituito: «Art. 1" if n == 1 else "1. Testo.")] + ["2. Chiusa.»"] + [
            x for n in after for x in (f"Art. {n}", "1. Testo.")]
    for hidden, after, own in (((2, 3, 4), (5, 6), [1, 2, 3, 4, 5, 6]), ((2, 3, 4), (2, 3), [1, 2, 3]), ((2,), (3, 4), [1, 3, 4])):
        _, arts = C.articles_from_blocks(B(*law(hidden, after)))
        assert [a["d"][0] for a in arts] == own
    # not so for commi: l.r. Calabria 11/2015, art. 7, quotes seven commi and goes on with its own "8."
    commi = C.split_commi(B("1. È sostituito: «1. Citato.", "2. Citato.", "3. Citato.", "4. Citato.»", "5. Il presente articolo."))
    assert [c["n"] for c in commi] == ["1.", "5."]


def test_a_head_with_a_space_before_its_dot():
    # printed as the source has it; l.r. Lazio 2/2003, "Art . 64": articles 64 to 100 were in article 63 (#39)
    _, arts = C.articles_from_blocks(B("Art. 1", "1. Primo.", "Art . 2", "1. È sostituito: «1. Aperta.", "Art .3.", "1. Terzo."))
    assert [(a["n"], a["d"][0], len(a["c"])) for a in arts] == [("Art. 1", 1, 1), ("Art . 2", 2, 1), ("Art .3.", 3, 1)]


def test_an_open_quotation_is_no_article_where_the_commi_go_on_after_it():
    """L.r. Campania 4/2011 has one article of 266 commi; comma 129 writes artt. 2 and 3 of another law and the page does not close
    the quotation: comma 130 says that art. 1 goes on."""
    law = ["Art. 1", *(f"{n}. Comma numero {n}." for n in range(1, 25)), "25. Gli articoli 2 e 3 della legge regionale n. 13/1993 sono sostituiti dai seguenti:",
           "\"Art. 2 Campeggi", "1. I campeggi sono esercizi.", "2. Possono avere piazzole.", "Art. 3 Villaggi", "1. I villaggi sono esercizi."]
    _, arts = C.articles_from_blocks(B(*law, "26. Per il conferimento si procede a gara.", "27. Fine."))
    assert [a["n"] for a in arts] == ["Art. 1"]
    assert [c["n"] for c in arts[0]["c"]] == [f"{n}." for n in range(1, 28)]
    assert arts[0]["c"][24]["t"].endswith("1. I villaggi sono esercizi.")
    _, arts = C.articles_from_blocks(B(*law, "2. Fine."))  # nothing goes on: the mark alone is no reason to lose the article
    assert [a["n"] for a in arts] == ["Art. 1", "Art. 3"]


def test_a_quoted_article_without_its_opening_mark_is_not_a_head():
    # l.r. Lazio 22/2009, art. 2: "Dopo l'articolo 26 è inserito il seguente:", "Art. 26 bis" with no opening mark, and
    # articles 3 to 8 come after it (#39)
    act = B("Art. 1", "1. Primo.", "Art. 2", "1. Dopo l'articolo 26 è inserito:", "Art. 26 bis", "1. Citato.”.", "Art. 3", "1. Primo.",
            "Art. 5", "1. Il 4 manca nella fonte.", "Art. 6", "1. Primo.", "Allegato", "Art. 4", "1. Dell'allegato.")
    _, arts = C.articles_from_blocks(act)
    assert [a["n"] for a in arts] == ["Art. 1", "Art. 2", "Art. 3", "Art. 5", "Art. 6"]
    assert "Art. 26 bis" in arts[1]["c"][0]["t"]


def test_the_commi_of_a_quoted_article_are_not_the_laws():
    # the review of #39: 123 amending articles had taken the commi of the text they quote, that opens with an article or a part
    def commi(*lines):
        return [c["n"] for c in C.split_commi(B(*lines))]
    clause = "1. Dopo l'art. 15 sono inseriti i seguenti:"
    # closed where it should be: l.r. Valle d'Aosta 8/2010, art. 14, and l.r. Abruzzo 1/2013, art. 3 ("1 . Gli enti")
    for head in ("«Capo IV-bis - Contrassegno - Art. 15-bis (Istituzione). - 1. È istituito.", "«Titolo II", "«Art. 15-bis (Riassetto). - 1. La Regione.",
                 "«Articolo 15 bis", "«15-bis (Riassetto). - 1. La Regione.", "«7-bis - 1. La Regione."):
        assert commi(clause, head, "2. La Giunta.", "Art. 15-ter (Uso). - 1 . Il rilascio.", "2. La Giunta.", "3. La revoca.».") == ["1."], head
        assert commi(clause, head, "2. La Giunta.", "3. La revoca.».", "2. L'art. 16 è abrogato.") == ["1.", "2."], head
    # a quotation closed, then one never closed: l.r. Puglia 20/2016, art. 8
    assert commi("1. Dopo l’articolo 10 è inserito:", "“Art. 10 bis", "1. L’Agenzia.", "2. Il direttore.”", "“Art. 10 ter", "2. Il Comitato.", "3. Partecipano.") == ["1."]
    # never closed, and the commi go on from the quoted ones: l.r. Abruzzo 9/2010, art. 2
    clause = "1. L'art. 3 è sostituito dal seguente:"
    assert commi(clause, "«Art. 3 (Autorizzazione). - 1. La raccolta.", "2. Il tesserino.", "3. La provincia.") == ["1."]
    # one mark opens it and the last comma has the mark that closes it, with others in between: reg. Friuli-Venezia Giulia 71/2021, art. 3
    assert commi(clause, "«4-bis (Fondo «economale). - 1. Per la gestione.", "2. Il fondo.", "3. Il fondo si estingue.».") == ["1."]
    assert commi(clause, "«Art. 20-bis (Assunzione «di personale). - 1. La Provincia.", "2. Le aspiranti.», 3. Il decreto.") == ["1."]
    # the formula of the act follows the mark: d.P.P. Bolzano 2/2006, art. 1
    assert commi(clause, "«Art. 20-bis (Assunzione «di personale)", "2. Le aspiranti.", "3. Le prove.».", "Il presente decreto sarà pubblicato.") == ["1."]
    # a quoted term that ends a comma closes nothing: l.r. Molise 19/2011, art. 3
    assert commi("1. Dopo l'art. 16 sono aggiunti i seguenti:", "«Art. 16-bis (Classi). - 1. L'Albo ha due classi, «classe A» e «classe B».", "2. Per la «classe A».",
                 "«Art. 16-ter (Requisiti). - 1. Le imprese.", "2. In allegato.».") == ["1."]
    # the head of the quoted article is before the mark: l.r. Puglia 14/2006, art. 6
    assert commi("1. L’articolo 6 è sostituito dal seguente:", "Art. 6 (Autorizzazione)", "“1. La vendita.", "2. La vendita presso gli esercizi.", "3. I controlli.") == ["1."]
    # no "seguente" and no colon: d.P.P. Bolzano 45/2011, art. 5
    assert commi("1. L'articolo 13 e' cosi' sostituito «Art. 13. Alberghi", "1. Gli alberghi.", "2. Gli ostelli.") == ["1."]


def test_the_commi_of_the_law_after_a_quoted_article():
    def commi(*lines):
        return [c["n"] for c in C.split_commi(B(*lines))]
    # a mark too few and a comma that amends a text itself: l.p. Bolzano 8/2019, art. 33
    assert commi("1. L'art. 12 è così sostituito:", "«Art. 12 (Formazione). - 1. «maestro artigiano è un titolo.", "2. La Provincia.", "3. I corsi.».",
                 "2. Dopo l'art. 19-bis è inserito il seguente:", "«Art. 19-ter. - 1. Presso la Camera.", "2. I compiti.».",
                 "3. Al comma 14 sono aggiunte le parole: «d'opera.».", "4. Alla copertura si provvede.") == ["1.", "2.", "3.", "4."]
    # the law's commi 4 and 5 after a quoted article of five: l.r. Friuli-Venezia Giulia 17/2006, art. 2
    assert commi("1. Il comma 1 è abrogato.", "2. Gli oneri.", "3. L'Art. 17 è sostituito dal seguente:", "«Art. 17 (Servizio). - 1. Al fine.", "2. I contributi.",
                 "3. Le spese.", "4. Le comunità.", "5. Le priorità:", "a) insegnanti.", "4. In via transitoria.", "5. Gli oneri «restano.»") == ["1.", "2.", "3.", "4.", "5."]
    # no text is amended, and a mark too many: l.r. Puglia 35/2008, art. 5
    assert commi("1. Le piscine:", "a) “categoria A”.", "2. Le piscine si distinguono nei seguenti gruppi:“", "a) “gruppo A1”.", "3. Le piscine.",
                 "4. Si intende.") == ["1.", "2.", "3.", "4."]


def test_unnumbered_paragraphs_are_one_comma_each():
    c = C.split_commi(B("La Regione promuove.", "La Giunta provvede."))
    assert [x["t"] for x in c] == ["La Regione promuove.", "La Giunta provvede."]


def test_a_heading_on_more_lines():
    # l.r. Lazio 24/2001, art. 26; l.r. Friuli-Venezia Giulia 9/1999, art. 43; l.r. Lazio 2/2003, art. 63; l.r. Valle d'Aosta 31/2005 (#51)
    _, arts = C.articles_from_blocks(B(
        "Art. 1", "(Modifiche all’articolo 13 della legge regionale 1° luglio 1996,", "n. 25, recante “Norme sulla dirigenza”)", "1. Primo.",
        "Art. 2 Modifica all'art. 5 della legge regionale n. 22/1992", "in materia di elezione nelle commissioni provinciali del", "1992", "1. Primo.",
        "Art. 3 (2e)", "(Fondo finanziario)", "1. Primo.",
        "Art. 4", "Restauro conservativo della Tour de Saint-Anselme", "in comune di Gressan", "1. Primo."))
    assert [(a["h"], [c["n"] for c in a["c"]]) for a in arts] == [
        ("Modifiche all’articolo 13 della legge regionale 1° luglio 1996, n. 25, recante “Norme sulla dirigenza”", ["1."]),
        ("Modifica all'art. 5 della legge regionale n. 22/1992 in materia di elezione nelle commissioni provinciali del 1992", ["1."]),
        ("Fondo finanziario", ["1."]), ("Restauro conservativo della Tour de Saint-Anselme in comune di Gressan", ["1."])]
    # not the heading: a rule without number, a list, the head of a part (l.r. Molise 24/1988, art. 27), text with no comma 1 after it,
    # the head of the next article (l.r. Lazio 10/2001, art. 254)
    for own in (["La legge regionale 2/1990 è abrogata.", "Restano salvi gli effetti.", "1. Primo."],
                ["Le residenze devono avere", "i requisiti del decreto.", "1. Primo."], ["E’ revocato il beneficio.", "1. Primo."],
                ["Sono esclusi i beni di cui", "ai seguenti punti:", "1. Primo."], ["Contributi ai comuni", "della montagna"],
                ["Art. 1", "(Leggi di spesa)", "1. Primo."], ["(Modifiche alla l.r. 43/1989", "sulla pesca)", "255", "(Capitoli di spesa)", "1. Primo."],
                ["A) Visite mediche di controllo.", "1. Primo."], ["A - Fascia protetta", "1. Primo."], ["1 Requisiti strutturali", "1. Primo."],
                ["a) primo punto", "1. Primo."]):
        _, arts = C.articles_from_blocks(B("Art. 3 Oggetto", *own))
        assert arts[0]["h"] == "Oggetto" and arts[0]["c"][0]["t"].startswith(own[0])


@pytest.mark.parametrize("lines, heading, rest", [
    # l.r. Lazio 7/2018, art. 33: repealed, with its heading left and the mark of the note on it
    (["Art. 33", "(Modifiche alla legge regionale 18 novembre 1999, n. 33", "“Disciplina relativa al settore commercio” e successive modifiche)", "(1c)"],
     "Modifiche alla legge regionale 18 novembre 1999, n. 33 “Disciplina relativa al settore commercio” e successive modifiche", ["(1c)"]),
    # l.r. Lazio 58/1983, art. 14: commi with no number
    (["Art. 14", "(Criteri di ripartizione per le spese relative", "alla funzione amministrazione e servizi generali)", "Il finanziamento è ripartito."],
     "Criteri di ripartizione per le spese relative alla funzione amministrazione e servizi generali", ["Il finanziamento è ripartito."]),
    (["Art. 14 (Rapporti tra programma pluriennale", "di attuazione e strumenti urbanistici attuativi)", "I Comuni provvedono."],  # l.r. Puglia 6/1979
     "Rapporti tra programma pluriennale di attuazione e strumenti urbanistici attuativi", ["I Comuni provvedono."]),
    (["Art. 2", "(Modifica alla lettera a)", "del comma 1 dell’articolo 9)", "La lettera è abrogata."],
     "Modifica alla lettera a) del comma 1 dell’articolo 9", ["La lettera è abrogata."])])
def test_a_heading_in_brackets_on_more_lines_needs_no_comma_1_after_it(lines, heading, rest):
    _, arts = C.articles_from_blocks(B(*lines))
    assert (arts[0]["h"].strip("()"), [c["t"] for c in arts[0]["c"]]) == (heading, rest)


@pytest.mark.parametrize("lines", [["(Rubrica mai chiusa", "I Comuni provvedono."], ["(Rubrica", "chiusa) prima della fine.", "I Comuni provvedono."],
                                   ["(Primo caso)", "I Comuni", "provvedono."]])
def test_a_bracket_that_does_not_close_at_the_end_of_a_line_is_no_heading(lines):
    _, arts = C.articles_from_blocks(B("Art. 1", *lines))
    assert " ".join([arts[0]["h"], *(c["t"] for c in arts[0]["c"])]).endswith(" ".join(lines[1:]))


def test_an_article_left_with_a_heading_on_more_lines_is_repealed_by_its_note():
    _, arts = C.articles_from_blocks(B("Art. 33", "(Modifiche alla legge regionale 18 novembre 1999, n. 33", "e successive modifiche)", "(1c)", "Art. 34", "1. Testo."))
    C.apply_notes(arts, {"1c": "Articolo abrogato dall'articolo 107, comma 1, lettera ll), della legge regionale 6 novembre 2019, n. 22"})
    assert [a.get("x") for a in arts] == [True, None]


def test_a_numbered_comma_in_square_brackets_is_no_heading():
    # l.r. Campania 5/1999, art. 17: comma 1 was repealed, the others stand; l.r. Lazio 34/1991, art. 4
    _, arts = C.articles_from_blocks(B("ART. 17", "[1. La Giunta determina il contributo.] (1)", "2. I contributi in eccesso sono trattenuti.",
                                       "Art. 18", "“1. Le richieste sono presentate alla struttura.”", "2. Qualora emergano esigenze."))
    assert [(a["h"], [c["n"] for c in a["c"]]) for a in arts] == [("", ["1.", "2."]), ("", ["1.", "2."])]
    C.apply_notes(arts, {"1": "Comma abrogato dall'articolo 52 della legge regionale 27 gennaio 2012, n. 1."})
    assert [bool(c.get("x")) for c in arts[0]["c"]] == [True, False]


@pytest.mark.parametrize("lines, numbers", [
    # l.r. Lazio 10/2001, art. 57; l.r. Lazio 42/1990, art. 4; l.r. Lazio 32/2002, art. 13; l.r. Lazio 22/2009, art. 1
    (["4. Primo.", "5 La commissione, nella prima seduta utile, elegge un Presidente.", "a) lettera", "6. Terzo."], ["4.", "5.", "6."]),
    (["1. Primo.", "2, Le amministrazioni e gli enti di cui al precedente articolo provvedono.", "3. Terzo."], ["1.", "2.", "3."]),
    (["2. Primo.", "3. (1)", "4 Dopo il comma 1 dell’articolo 36 bis è aggiunto il comma 1 bis."], ["2.", "3.", "4."]),
    (["1. Primo.", "2. La proposta si intende respinta].", "[3 Il comma 9 dell’articolo 20 è abrogato.]", "4. Quarto."], ["1.", "2.", "3.", "4."])])
def test_a_comma_whose_number_has_no_point(lines, numbers):
    assert [c["n"] for c in C.split_commi(B(*lines))] == numbers


@pytest.mark.parametrize("line, number", [
    # l.r. Lazio 6/1996, art. 4, and 42/1997, art. 23; l.r. Lazio 8/1994, art. 2; l.r. Campania 16/2014, art. 1, 11/2019, art. 12, and 22/2016, art. 10;
    # l.r. Puglia 28/1999, art. 16, 45/2013, art. 30, and 27/2001, art. 2
    ("4bis La forma di cooperazione prescelta è autorizzata.", "4bis."), ("4bis) Gli archivi storici di aziende sono conservati.", "4bis."),
    ("4-bis La spesa di lire 500 milioni è iscritta nello stato.", "4-bis."), ("4 bis - I Comuni costieri approvano i piani.", "4 bis."),
    ("4 bis: In mancanza di designazione si provvede.", "4 bis."), ("[ 4 bis L’Autorità d’ambito denominata “ATO Puglia” è soppressa.]", "4 bis."),
    ("4 bis….A far data dal 1° luglio 2020 si provvede.", "4 bis."), ("4 bis). Qualora il progetto preveda lavori, si provvede.", "4 bis.")])
def test_a_comma_put_between_others_whose_number_has_no_point(line, number):
    assert [c["n"] for c in C.split_commi(B("4. Quarto.", line, "5. Quinto."))] == ["4.", number, "5."]
    assert [c["n"] for c in C.split_commi(B("3. Terzo.", "4. Quarto.", line))] == ["3.", "4.", number]


@pytest.mark.parametrize("line, number", [
    # r.r. Campania 3/2017, artt. 30, 31 and 24; l.r. Campania 38/2017, art. 10; l.r. Lazio 6/1996, art. 19
    ("8.bis. Nel caso dei Soggetti pubblici", "8 bis."), ("8.bis) Nel caso in cui", "8 bis."), ("8. bis. Nel caso", "8 bis."),
    ("8.bis La Regione Campania", "8 bis."), ("8. bis Per valorizzare i siti", "8 bis.")])
def test_a_latin_number_after_a_point(line, number):
    commi = C.split_commi(B("7. Settimo.", "8. Ottavo.", line, "9. Nono."))
    assert [x["n"] for x in commi] == ["7.", "8.", number, "9."]
    assert commi[2]["t"] == line.split(maxsplit=2 if line.startswith("8. ") else 1)[-1]


def test_latin_numbers_after_a_point_in_a_row():
    lines = ("1. Primo.", "1 octies. Ottavo.", "1. novies. Nono.", "2. Secondo.", "2.bis. Bis.", "2.ter Ter.", "2.quater) Quater.")
    assert [x["n"] for x in C.split_commi(B(*lines))] == ["1.", "1 octies.", "1 novies.", "2.", "2 bis.", "2 ter.", "2 quater."]
    # what a comma puts into another act stays its text: l.r. Campania 13/2022, art. 3, and r.r. 4/2022, artt. 11 and 34
    for lines in (['"9.bis. La pianificazione favorisce il riuso.', '9.ter. Lo strumento stabilisce gli obiettivi.', '10. Decimo."'], ['"1.bis. Bis.', '1.ter. Ter.', '1.quater. Quater."']):
        assert [x["n"] for x in C.split_commi(B("1. Dopo il comma sono aggiunti i seguenti:", *lines))][:2] == ["1."] + (["10."] if "10" in lines[2] else []), lines
    # a comma that begins with a small letter has its number: "1. a) ..."
    assert [x["n"] for x in C.split_commi(B("1. a) Primo.", "4. e altro."))] == ["1.", "4."]
    assert [x["n"] for x in C.split_commi(B("1. È aggiunto il seguente:", "“1.bis. Il contributo spetta.”", "2. Secondo."))] == ["1.", "2."]


def test_a_latin_number_in_two_words():
    # l.r. Campania 22/2016, art. 10
    lines = ["6 duodecies. Primo.", "6 ter decies. Per quanto non previsto si osservano le disposizioni.", "6 quater decies. I proventi sono della Regione."]
    assert [c["n"] for c in C.split_commi(B(*lines))][1:] == ["6 terdecies.", "6 quaterdecies."]


@pytest.mark.parametrize("first", ["1 La Regione promuove lo sviluppo.", "1, La Regione promuove lo sviluppo.", "l. La Regione promuove lo sviluppo.",
                                   "I. La Regione promuove lo sviluppo.", "[1 La Regione promuove lo sviluppo.]", "1[. La Regione promuove lo sviluppo.]"])
def test_a_first_comma_whose_number_has_no_point(first):
    assert [c["n"] for c in C.split_commi(B(first, "2. La Giunta provvede."))] == ["1.", "2."]


@pytest.mark.parametrize("heading, first", [("Osservatorio degli appalti", "1 Al fine di incentivare la qualità è istituito l’Osservatorio."),  # l.r. Campania 1/2008, art. 30
                                            ("Osservatorio degli appalti", "I. Al fine di incentivare la qualità è istituito l’Osservatorio."),
                                            ("Osservatorio regionale degli appalti e delle\nconcessioni", "1 Al fine di incentivare la qualità è istituito l’Osservatorio.")])
def test_the_heading_before_a_first_comma_whose_number_has_no_point(heading, first):
    _, (a, b) = C.articles_from_blocks(B("Art. 30", *heading.split("\n"), first, "2. La Giunta provvede.", "Art. 31", "Clausola valutativa", "1. Primo."))
    assert (a["h"], [c["n"] for c in a["c"]]) == (heading.replace("\n", " "), ["1.", "2."])


@pytest.mark.parametrize("first, numbers", [("Al regolamento sono apportate le seguenti modifiche ed integrazioni.", ["", "1.", "2."]),  # r.r. Puglia 28/2009
                                            ("(•)", ["", "1.", "2."])])  # l.r. Puglia 33/2008, art. 12
def test_commi_without_points_after_a_first_line_that_ends_a_sentence(first, numbers):
    lines = [first, "1 All’art. 4 comma 1 sono aggiunte le parole seguenti.", "2 L’autorità provvede all’iscrizione nel registro."]
    assert [c["n"] for c in C.split_commi(B(*lines))] == numbers


def test_a_table_after_the_first_line_of_an_article_is_no_list_of_commi():
    _, (a, b) = C.articles_from_blocks(B("Art. 5", "Sono ammessi i comuni seguenti", "1 Comune di Roma Capitale, con tutti i suoi municipi",
                                         "2 Comune di Viterbo, con tutte le sue frazioni", "Art. 6", "1. Primo."))
    assert (a["h"], [c["n"] for c in a["c"]]) == ("", ["", "", ""])


@pytest.mark.parametrize("line", ["2.[ Il direttore cessa dall’incarico.]", "2.È facoltà dell’ente gestore provvedere.", "2.. Il rilascio della licenza è sospeso.",
                                  "[[2. Il presidio rappresenta la risposta.]]", "]2. Ai fini della revisione si provvede.", "2.* Per l’anno 1986 si provvede.",
                                  "2.\u2060 Agli oneri si provvede mediante l’istituzione."])  # a sign that is not seen: l.r. Lazio 22/2024, art. 6
def test_the_point_of_a_number_with_another_sign(line):
    assert [c["n"] for c in C.split_commi(B("1. Primo.", line, "3. Terzo."))] == ["1.", "2.", "3."]


@pytest.mark.parametrize("text, gone", [
    # l.r. Campania 13/1993, art. 16; l.r. Puglia 28/2000, art. 8; l.r. Puglia 20/2002, art. 11
    ("[Al titolare viene revocata l’autorizzazione.] (3)", True), ("[A decorrere dalla data di entrata in vigore si provvede] .", True),
    ("[L’autorità di cui all’articolo 206 è il delegato] 9", True), ("[Primo periodo.]", True), ("[Primo [1998] periodo.].", True),
    ("[La Regione] Il Consiglio regionale eroga un contributo.", False),  # l.r. Puglia 12/1980, art. 7
    ("[Primo periodo.] Il secondo periodo resta in vigore. [Terzo periodo.]", False)])
def test_a_comma_in_square_brackets_from_its_first_sign_to_its_last(text, gone):
    a = C.article("5", "Art. 5", "Titolo", B("1. Primo.", "2. " + text, "3. Terzo."))
    C.bracketed(a)
    assert [bool(c.get("x")) for c in a["c"]] == [False, gone, False]


def test_square_brackets_that_go_on_over_some_commi():
    a = C.article("5", "Art. 5", "Titolo", B("1. Primo.", "2. [Secondo.", "3. Terzo [1998].", "4. Quarto.] .", "5. Quinto."))
    C.bracketed(a)
    assert [bool(c.get("x")) for c in a["c"]] == [False, True, True, True, False]


@pytest.mark.parametrize("texts, gone", [
    # never closed: l.r. Lazio 12/2016, art. 1 (comma 1 alone was repealed); a formula in l.r. Campania 16/2014, art. 1, comma 155; a letter in
    # l.r. Campania 19/2012, art. 6
    (["1. [Le cause di inconferibilità restano ferme.", "2. I soggetti designati decadono.", "3. [Il comma 6 è sostituito.]", "4. Nel caso."], "x-x-"),
    (["1. Si applica 0,75*[a3*25+b3*(MTOW-25) €.", "2. Le tabelle si applicano.", "3. Si applica [a3+b3]."], "---"),
    (["1. Il Centro provvede:", "[d) ad attivare una connessione;", "2. I soggetti trasmettono i dati."], "--"),
    # the source lost the bracket of a word, l.r. Puglia 10/2009, art. 20; quoted commi read as text, l.r. Puglia 17/2007, art. 6
    (["1. [Al fine di supportare i consorzi si provvede.", "2. I rientri sono rateizzati in [dieci anni.", "3. Al finanziamento si provvede.]"], "xxx"),
    (["1. [La legge è modificata.", "2. Il comitato è presieduto dal dirigente.", "2. [Alla legge 18 sono aggiunte parole.]", "3. La delega è confermata."], "xx-"),
    (["1. [Le piante sono ispezionate.][", "2. La Regione tutela i vivai."], "x-"),  # l.r. Puglia 4/2017, art. 10
    (["1. [Primo.", "2. Il fondo è quello della legge [n. 5].", "3. Terzo."], "x--"), (["1. [Primo.", "2. Il comune approva:", "a) il piano;", "[b) il fondo.]"], "x-"),
    # from a letter on, l.r. Campania 13/1998, art. 5; twice, r.r. Puglia 7/2017, art. 8
    (["1. Alle condizioni:", "[a) presentazione della domanda;", "2. La domanda di cui alla lettera a).]", "3. Terzo."], "-x-"),
    (["1. [[Il presidio è istituito.", "2. Secondo.", "3. Terzo.]]", "4. Quarto."], "xxx-")])
def test_a_square_bracket_that_is_not_closed_holds_its_own_comma(texts, gone):
    a = C.article("5", "Art. 5", "Titolo", B(*texts))
    a["c"][0]["notes"] = ["Comma abrogato dalla l.r. 30 dicembre 2021, n. 20, art. 13, comma 2, lettera a)"]
    C.bracketed(a)
    assert "".join("x" if c.get("x") else "-" for c in a["c"]) == gone


@pytest.mark.parametrize("note, gone", [
    # l.r. Puglia 65/1980, art. 6: the law that the note names, 25/2003, says that commi 1 and 2 stand; l.r. Puglia 57/1979, art. 1
    ("Vedi, anche, l'art. 8, comma 1, legge regionale 4 dicembre 2003, n. 25.", "--"), ("", "--"),
    ("Parole soppresse dalla l.r. 6/2014, art. 7.", "--"), ("Il secondo periodo è stato soppresso dalla l.r. 6/2014, art. 7.", "--"),
    ("Comma inserito dalla l.r. 67/2018, art. 99, comma 1, lett. c). è stato abrogato dalla l.r. 45/2021, art. 6", "x-")])  # l.r. Puglia 4/2017, art. 10
def test_a_square_bracket_that_is_not_closed_needs_a_note_on_the_repeal(note, gone):
    a = C.article("6", "Art. 6", "Sanzioni", B("1. [Chi esercita senza atto è punito.", "2. Il pubblico ufficiale è punito."))
    a["c"][0]["notes"] = [note] * bool(note)
    C.bracketed(a)
    assert "".join("x" if c.get("x") else "-" for c in a["c"]) == gone


@pytest.mark.parametrize("note, gone", [
    ("Comma abrogato dalla l.r. 1/2004, art. 29", "-x"),  # l.r. Puglia 32/2001, art. 6, comma 4
    ("Il presente regolamento è stato abrogato dal r.r. n. 17/2015, art. 23", "-x"),  # r.r. Puglia 2/2009, art. 18
    ("Abrogata dalla l.r. 4/2013, art. 27, comma 1, lett. ì bis", "-x"),  # l.r. Puglia 20/1999, artt. 9 and 24
    ("Articolo aggiunto dalla l.r. 24/1989, successivamente abrogato dall'articolo 49 della l.r. 16/2004", "-x"),  # l.r. Campania 14/1982, art. 4-bis
    ("Articolo così sostituito dalla l.r. 14/98, art. 59, comma 1", "--"), ("Parole soppresse dalla l.r. 6/2014, art. 7", "--")])
def test_a_note_on_the_article_tells_of_a_square_bracket_that_is_not_closed(note, gone):
    a = C.article("6", "Art. 6", "Titolo", B("1. Primo.", "2. [Secondo."))
    a["notes"] = [note]
    C.bracketed(a)
    assert "".join("x" if c.get("x") else "-" for c in a["c"]) == gone


def test_an_open_square_bracket_before_an_article_without_text():
    """L.r. Lazio 3/2009, art. 1."""
    _, arts = C.articles_from_blocks(B("Art. 4", "1. Quarto.", "[Art. 5", "Art. 6", "1. Sesto."))
    assert [(a["d"][0], a["c"] == [], a.get("x")) for a in arts] == [(4, False, None), (5, True, None), (6, False, None)]


def test_a_square_bracket_that_is_not_closed_in_an_article_whose_note_says_it_is_gone():
    """L.r. Puglia 18/1974, art. 12, and r.r. 12/2012, art. 9, whose note stands on a paragraph with no text."""
    def marks(blocks, notes):
        a = C.article("5", "Art. 5", "Titolo", B(*blocks))
        a["notes"] = notes
        C.bracketed(a)
        return "".join("x" if c.get("x") else "-" for c in a["c"]) + (" X" if a.get("x") else "")
    texts = ("1. [Primo.", "2. Secondo.")
    assert marks(texts, ["Articolo abrogato dalla l.r. 4 febbraio 1997, n. 7, art. 34"]) == "xx X"
    assert marks(texts, ["Il presente regolamento è da considerarsi implicitamente abrogato dal Reg. reg. 1/2009"]) == "xx X"
    assert marks(texts, ["Articolo sostituito dalla l.r. 14/98, art. 59"]) == marks(texts, ["Rubrica modificata per la soppressione di parole"]) == "--"
    a = C.article("9", "Art. 9", "Canone", B("(1)", "[c.1 Il canone è determinato.", "c.2 I canoni sono aggiornati."))
    C.apply_notes([a], {"1": "Il presente regolamento è stato abrogato dall'art. 33 del r.r. 1° agosto 2013, n. 17."})
    assert a.get("x") and all(c.get("x") for c in a["c"])


@pytest.mark.parametrize("texts, on_comma, on_article, gone", [
    # l.r. Lazio 2/2013, art. 8, and l.r. Puglia 40/2007, art. 3
    (["1. Primo.", "2. [L’articolo 3 della l.r. 28/1998 (Istituzione)] è sostituito dal seguente: “Art. 3”.]"], "Comma abrogato dal numero 14) dell'allegato D alla l.r. 6/2017", "", "-x"),
    (["1. Primo.", "2. [L’articolo 3 della l.r. 28/1998 (Istituzione)] è sostituito dal seguente: “Art. 3”.]"], "Periodo soppresso dalla l.r. 1/2008, art. 30", "", "--"),
    (["1. Primo.", "2. [Il primo periodo.] Il secondo. [Il terzo.]"], "Comma modificato dalla l.r. 6/2017, che ha soppresso il primo e il terzo periodo", "", "--"),
    (["1. Primo.", "2. Secondo.] Resta in vigore."], "Comma abrogato dalla l.r. 6/2017", "", "--"),
    # l.r. Puglia 67/2018, art. 113
    (["1. []]Al comma 8 la lettera d) è abrogata.", "2. Secondo.]"], "", "Articolo abrogato dalla l.r. 52/2019, art. 25", "xx X"),
    (["1. []]Al comma 8 la lettera d) è abrogata.", "2. Secondo.]"], "", "Articolo aggiunto dalla l.r. 52/2019, art. 25", "--")])
def test_a_text_in_brackets_where_a_bracket_too_many_closes(texts, on_comma, on_article, gone):
    a = C.article("8", "Art. 8", "Titolo", B(*texts))
    a.update({"notes": [on_article]} if on_article else {})
    a["c"][1].update({"notes": [on_comma]} if on_comma else {})
    C.bracketed(a)
    assert "".join("x" if c.get("x") else "-" for c in a["c"]) + (" X" if a.get("x") else "") == gone


def test_a_comma_whose_bracket_stands_after_its_number_is_repealed():
    a = C.article("5", "Art. 5", "Direttore", B("1. Primo.", "2.[ Il direttore cessa dall’incarico.]", "3. Terzo."))
    C.bracketed(a)
    assert [bool(c.get("x")) for c in a["c"]] == [False, True, False]


def test_a_number_without_a_point_after_the_mark_of_a_note():
    # l.r. Puglia 11/1999, art. 59: the marks of the notes stand at the end of the line before
    lines = ["5. La camera è a norma. \ue00012\ue001 ", "[6 La SCIA può comprendere la somministrazione dei cibi. \ue00013\ue001 \ue00014\ue001", "7. Settimo."]
    assert [c["n"] for c in C.split_commi(B(*lines))] == ["5.", "6.", "7."]


def test_numbers_without_points_before_a_quotation_that_is_never_closed():
    # l.r. Puglia 40/2007, art. 3: 25 and 26 have no point, and a mark in 26 that nothing closes hid 27 and all that follow
    lines = ["4. Allo scopo si provvede.", "5 All’articolo 30 sono apportate le seguenti modifiche:", "“9. Il Garante è nominato dal Consiglio.”",
             "6 [ A decorrere dalla data è fatto divieto di assumere.", "Le prestazioni sono rese in day service“anche con riduzione.", "7. I dipendenti provvedono.",
             "8. La Giunta provvede."]
    assert [c["n"] for c in C.split_commi(B(*lines))] == ["4.", "5.", "6.", "7.", "8."]


@pytest.mark.parametrize("line", ["“2 bis. L’Unità è istituita.", "“2 bis L’Unità è istituita.", "“2 bis. \ue0006\ue001 L’Unità è istituita.", "“2-bis. L’Unità è istituita."])
def test_a_quotation_mark_left_before_the_number_of_a_comma(line):
    # l.r. Puglia 31/2009, art. 12, 34/2008, art. 14 bis, 17/2013, art. 4: what another act put in, with the mark that opened it there
    commi = C.split_commi(B("1. Primo.", "2. Secondo.", line, "3. Terzo."))
    assert [c["n"].replace("-", " ") for c in commi] == ["1.", "2.", "2 bis.", "3."] and commi[2]["t"].endswith("L’Unità è istituita.") and "“" not in commi[2]["t"]


def test_quotation_marks_left_before_the_numbers_of_two_commi():
    # l.r. Puglia 23/2004, art. 4
    lines = ["1. Gli impianti di cui alla legge 133/2008 e successive modificazioni offrono: benzina e metano.", "“1 bis Gli impianti sono dotati di apparecchiature.",
             "“2. I nuovi impianti sono dotati di servizi.", "3. Le autorizzazioni decadono."]
    assert [c["n"] for c in C.split_commi(B(*lines))] == ["1.", "1 bis.", "2.", "3."]
    # l.r. Puglia 34/2008, art. 14 bis: the mark of a note with a bracket too many
    lines = ["1. Primo.", "“1 bis Il sistema tratta i gas del loculo. ( \ue0009\ue001 ", "“1 ter I filtri riportano il marchio del fabbricante."]
    assert [c["n"] for c in C.split_commi(B(*lines))] == ["1.", "1 bis.", "1 ter."]


def test_the_last_commi_of_an_article_whose_numbers_have_no_point():
    # l.r. Puglia 15/2002, art. 24: "4 quinques" is no number, and what comes after it is out of place
    lines = ["4. Provvede il Settore.", "4 bis L’accreditamento è sospeso.", "4 ter L’accreditamento può essere sospeso.", "4 quinques All’esito si decide.",
             "4 sexies Non può essere concesso."]
    assert [c["n"] for c in C.split_commi(B(*lines))] == ["4.", "4 bis.", "4 ter."]
    # l.r. Puglia 30/2020, art. 18: a line of few words before a list
    assert [c["n"] for c in C.split_commi(B("1. Primo.", "2 Il Parco è istituito al fine di:", "a) conservare le specie;"))] == ["1.", "2."]


@pytest.mark.parametrize("letter", ["b) somministrare pasti;", "a bis) somministrare pasti;"])
def test_a_quotation_mark_left_before_a_letter(letter):
    # l.r. Puglia 42/2013, art. 2: the mark hid comma 3 bis
    commi = C.split_commi(B("1. Primo.", "2. Rientrano fra le attività:", "a) dare ospitalità in alloggi;", "“" + letter, "c) organizzare degustazioni.",
                            "“2 bis. L’impresa può rendere disponibili le aree.", "3. Terzo."))
    assert [c["n"] for c in commi] == ["1.", "2.", "2 bis.", "3."] and "\n" + letter + "\n" in commi[1]["t"]


@pytest.mark.parametrize("line", ["a) la lettera b) è sostituita dalla seguente:", "a) la lettera b) è così sostituita:", "a) la lettera b) è così modificata:",
                                  "a) dopo la lettera a) è aggiunta la seguente:", "a) il punto b) è cosi’ sostituito:"])
def test_a_quotation_mark_before_a_letter_that_is_put_in(line):
    # l.r. Puglia 41/2018, art. 1, and 20/2016, art. 9: "così sostituita:"
    letter = "b) preparare pasti e bevande;"
    assert "“" + letter in C.split_commi(B("1. Alla legge sono apportate le modifiche:", line, "“" + letter + "”;", "b) è abrogata la lettera c)."))[0]["t"]
    assert "“" + letter in C.split_commi(B("1. Alla legge sono apportate le modifiche:", line, "“" + letter, "b) è abrogata la lettera c)."))[0]["t"]


@pytest.mark.parametrize("before", ["2. Dopo il comma 2 è aggiunto il seguente.", "2. All’articolo 5 sono apportate le modifiche seguenti:", "2. Il testo è:",
                                    "2. Il comma 2 bis è così sostituito:"])
def test_a_quoted_number_after_words_that_amend_is_not_the_laws(before):
    assert [c["n"] for c in C.split_commi(B("1. Primo.", before, "“2 bis. L’Unità è istituita.”", "3. Terzo."))] == ["1.", "2.", "3."]


def test_the_words_that_brought_a_comma_in():
    # l.r. Puglia 43/2013, art. 7, and 9/2014, art. 4
    commi = C.split_commi(B("1. Primo.", "2. il comma 2 è sostituito dal seguente: “2. Le autorizzazioni non vengono concesse.", "2 bis. Per nuova si intende.", "[3. Terzo.]"))
    assert [(c["n"], c["t"]) for c in commi] == [("1.", "Primo."), ("2.", "Le autorizzazioni non vengono concesse."), ("2 bis.", "Per nuova si intende."), ("3.", "[Terzo.]")]
    # r.r. Lazio 27/2014, art. 4: an act that amends, and closes the quotation
    lines = ["1. All’art. 3 il comma 1 è abrogato.", "2. il comma 2 e' sostituito dal seguente: «2. La realizzazione è ammessa.»;"]
    assert [c["t"] for c in C.split_commi(B(*lines))][1].startswith("il comma 2 e'")


def test_the_links_of_a_comma_whose_number_had_no_point_keep_their_place():
    b = {"t": "2 La legge 5/1990 è abrogata nel suo testo vigente.", "r": [[5, 17, "x"]], "cls": ""}
    c = C.split_commi([*B("1. Primo."), b, *B("3. Terzo.")])[1]
    assert (c["n"], c["t"][slice(*c["r"][0][:2])]) == ("2.", "legge 5/1990")


@pytest.mark.parametrize("lines", [
    ["1. Sono ammessi i comuni seguenti.", "1 Comune di Roma e altri enti.", "2 Comune di Viterbo e altri enti."],  # the lines of a table
    ["1. Si applica la legge regionale n.", "2 Agosto 1990 e le sue modifiche."], ["1. Le spese sono", "2 Le entrate e gli altri conti."],
    ["1. L’articolo 2 è sostituito: “Art. 2.", "2 La Regione tutela i boschi del suo territorio.”"], ["1. Primo.", "2 Le entrate."],
    ["1. Primo.", "2 metri di altezza e tre di larghezza."], ["1. Primo.", "3 La Regione tutela i boschi del suo territorio."],
    ["1. Primo.", "[1] Sono ammessi i manufatti edilizi del luogo.", "[2] Si precisa che si finanziano le strutture."],  # notes at the foot: r.r. Puglia 21/2005, art. 4
    ["1. Sono autorizzate le opere seguenti;", "1 bis) le concessioni di spiagge lacuali e le loro pertinenze."], ["1. Primo.", "2 bis La Regione tutela i boschi."]])
def test_a_line_that_only_begins_with_the_next_number_is_no_comma(lines):
    assert [c["n"] for c in C.split_commi(B(*lines))] == ["1."]


def test_the_notes_at_the_foot_of_an_article_without_numbers():
    lines = ["La Regione sostiene i programmi.", "Si precisa che i dati sono riferiti all’unità.", "[1] Sono ammessi i manufatti edilizi del luogo.",
             "[2] Si precisa che si finanziano le strutture."]
    assert [c["n"] for c in C.split_commi(B(*lines))] == [""] * 4


@pytest.mark.parametrize("lines", [["1 Comune di Roma Capitale, con tutti i suoi municipi", "2 Comune di Viterbo, con tutte le sue frazioni"],
                                   ["I. Interventi per la tutela dei boschi della Regione;", "II. Interventi per la tutela delle acque della Regione;"],
                                   ["I Comuni provvedono ai servizi di profilassi.", "I Consorzi provvedono agli altri servizi."]])
def test_an_article_that_begins_with_a_list_has_no_numbered_commi(lines):
    assert [c["n"] for c in C.split_commi(B(*lines))] == ["", ""]


def test_articles_headings_formula_and_repeal_stub():
    pre, arts = C.articles_from_blocks(B(
        "IL CONSIGLIO REGIONALE ha approvato", "Art. 1", "(Finalità)", "1. La Regione tutela.",
        "Art. 2", "(Abrogato dall'articolo 5 della l.r. 12/2004)",
        "Art. 2 bis", "(Norma finanziaria)", "1. Nessun onere.",
        "La presente legge regionale sarà pubblicata nel Bollettino Ufficiale.", "Roma, 1 marzo 2000"))
    assert [a["n"] for a in arts] == ["Art. 1", "Art. 2", "Art. 2 bis"]
    assert arts[0]["h"] == "Finalità" and arts[0]["d"] == [1, 0, 0, 0]
    assert arts[1].get("x") is True
    assert arts[2]["d"] == [2, 2, 0, 0]
    assert all("pubblicata" not in c["t"] for c in arts[2]["c"])
    assert len(pre) == 1


def test_article_mentions_in_text_are_not_heads():
    _, arts = C.articles_from_blocks(B("Art. 1", "1. Testo.", "Art. 5 della legge regionale 3/1990, come modificato, si applica.",
                                       "Art. 2", "1. Altro."))
    assert [a["n"] for a in arts] == ["Art. 1", "Art. 2"]


@pytest.mark.parametrize("line", ["art. 127 della Costituzione e dell' art. 31 dello statuto", "art. 26 e in atto alla data di entrata in vigore della",
                                  "articolo 68 DPR n. 748 del 1972", "art. 4;", "art. 73 comma 1 lettera e) d.lgs 23 giugno 2011, n. 118"])
def test_a_line_of_text_that_begins_with_an_article_is_no_head(line):
    # l.r. Lazio 43/1979, 57/1979, 4/1980, 101/1979, 5/2016, whose pages break the text into lines
    _, arts = C.articles_from_blocks(B("Art. 1", "Primo.", "Art. 2", "La presente legge e' dichiarata urgente ai sensi dell'", line, "regionale."))
    assert [a["n"] for a in arts] == ["Art. 1", "Art. 2"]
    assert line in " ".join(c["t"] for c in arts[1]["c"])


def test_articles_named_in_a_list_are_not_heads():
    # l.r. Lazio 29/1995 art. 2: its own articles 3 to 7 were lost behind them
    _, arts = C.articles_from_blocks(B("Art. 1", "1. Primo.", "Art. 2", "1. Il comitato previsto negli:", "articolo 4 della legge regionale 29 gennaio 1983 n. 8",
                                       "articolo 5 della legge regionale 29 gennaio 1983 n. 10", "è sostituito.", "Art. 3", "1. Terzo.", "Art. 4", "1. Quarto."))
    assert [(a["n"], len(a["c"])) for a in arts] == [("Art. 1", 1), ("Art. 2", 1), ("Art. 3", 1), ("Art. 4", 1)]


def test_a_head_in_small_letters_alone_on_its_line():
    # l.r. Friuli-Venezia Giulia 20/1994, l.r. Abruzzo 97/1988 in the Gazzetta
    _, arts = C.articles_from_blocks(B("Art. 1.", "Primo.", "art. 2.", "Secondo.", "art. 3", "(Entrata in vigore)", "Terzo."))
    assert [(a["d"][0], a["h"]) for a in arts] == [(1, ""), (2, ""), (3, "Entrata in vigore")]


def test_a_head_that_is_only_its_number():
    # l.r. Lazio 10/2001, art. 255, and 8/1972, art. 6
    _, arts = C.articles_from_blocks(B("Art. 254", "(Modifiche alla l.r. 43/1989", "sulla pesca)", "(6a3)", "255", "(Capitoli di spesa)", "1. Primo.", "Art. 256", "1. Altro."))
    assert [(a["n"], a["h"], [c["t"] for c in a["c"]]) for a in arts][1:] == [("Art. 255", "Capitoli di spesa", ["Primo."]), ("Art. 256", "", ["Altro."])]
    _, arts = C.articles_from_blocks(B("Art. 5", "La Giunta dispone.", "6. (5)", "La Giunta approva.", "Art. 7", "Settimo."))
    C.apply_notes(arts, {"5": "Vedi l'art. 1."})
    assert [(a["n"], a["c"][-1]["t"], a.get("notes")) for a in arts] == [
        ("Art. 5", "La Giunta dispone.", None), ("Art. 6.", "La Giunta approva.", ["Vedi l'art. 1."]), ("Art. 7", "Settimo.", None)]


@pytest.mark.parametrize("line, following", [("6", "Art. 6"), ("6", "Art. 8"), ("7", "Art. 7"), ("6 posti", "Art. 7")])
def test_a_number_that_is_no_head(line, following):
    _, arts = C.articles_from_blocks(B("Art. 5", "1. Testo.", line, "altro", following, "1. Testo."))
    assert [a["n"] for a in arts] == ["Art. 5", following]


@pytest.mark.parametrize("line, label, rest", [
    ("Art. 7 quater1 (9)", "7 quater.1", "(9)"), ("Art 31 bis. 1 (75b)", "31 bis.1", "(75b)"),  # l.r. Lazio 22/1995 and 24/1998
    ("Art. 5 bis.1 (Titolo)", "5 bis.1", "(Titolo)"), ("Art. 5 bis. 1. La Regione provvede.", "5 bis", "1. La Regione provvede."),
    ("Art. 5 bis 1. La Regione provvede.", "5 bis", "1. La Regione provvede."), ("Art. 5 1 (Titolo)", "5", "1 (Titolo)")])
def test_a_head_with_a_number_after_its_latin_word(line, label, rest):
    assert C.art_head(line) == (label, rest)


def test_a_head_with_a_point_before_its_latin_word():
    """r.r. Campania 3/2017: "Art. 83.septies" was the end of article 83."""
    assert C.art_head("Art. 83.septies") == ("83 septies", "") and C.art_head("Art. 101.ter - Misure di tutela") == ("101 ter", "Misure di tutela")
    assert C.art_head("Art. 5.Termini per la domanda") == ("5", "Termini per la domanda")
    _, arts = C.articles_from_blocks(B("Art. 83", "Piani", "1. Primo.", "Art. 83.bis", "Albo", "1. Le imprese.", "Art. 84", "Definizioni", "1. Ottavo."))
    assert [(a["n"], a["d"], a["h"], len(a["c"])) for a in arts] == [
        ("Art. 83", [83, 0, 0, 0], "Piani", 1), ("Art. 83.bis", [83, 2, 0, 0], "Albo", 1), ("Art. 84", [84, 0, 0, 0], "Definizioni", 1)]


def test_a_head_with_a_blank_in_its_word():
    # l.r. Lazio 58/1988
    _, arts = C.articles_from_blocks(B("Art. 7", "1. Settimo.", "A rt. 8", "1. Ottavo.", "Art. 9", "1. Nono."))
    assert [a["d"][0] for a in arts] == [7, 8, 9]


def test_ordered_list_items_get_their_numbers():
    el = C.tree("<div><ol><li>Primo.</li><li>Secondo.</li></ol></div>")
    assert [b["t"] for b in C.blocks_of(el)] == ["1. Primo.", "2. Secondo."]


def test_links_become_references():
    el = C.tree('<div><p>vedi la <a href="/x?id=3">l.r. 3/1990</a> e oltre</p></div>')
    b = C.blocks_of(el)[0]
    a, e, h = b["r"][0]
    assert b["t"][a:e] == "l.r. 3/1990" and h == "/x?id=3"


LAZIO = """<html><body><h4 id='titolo_contenuto'>Norme di prova</h4>
<div id='dati_legge'><strong>Numero della legge</strong>: 7<br><strong>Data</strong>: 3 marzo 2001<br>
<strong>Numero BUR</strong>: 9<br><strong>Data BUR</strong>: 10/03/2001<br></div>
<div id='contenuto_legge'><p class="RUBRICAArticolo"><b>Art. </b><b>1</b></p>
<p class="RUBRICAArticolo"><b>(Oggetto)</b></p><p>1. La presente legge disciplina.</p>
<p class="RUBRICAArticolo"><b>Art. 2</b></p><p>(Entrata in vigore)</p><ol><li>Entra in vigore domani.</li></ol>
<p id='firma_legge'>Il testo non ha valore legale.</p></div></body></html>"""


def test_lazio_page():
    p = lazio.parse_law(LAZIO.encode("cp1252"), 1)
    assert (p["date"], p["number"], p["pub"]) == ("2001-03-03", "7", "2001-03-10")
    arts = p["parts"][0]["articles"]
    assert [(a["n"], a["h"]) for a in arts] == [("Art. 1", "Oggetto"), ("Art. 2", "Entrata in vigore")]
    assert arts[1]["c"][0]["n"] == "1." and "valore legale" not in arts[1]["c"][0]["t"]


def lazio_law(monkeypatch, tmp_path, title, *lines, before=()):
    """The law that the converter writes for a page with this title and these lines."""
    page = LAZIO[:LAZIO.index("<div id='contenuto_legge'>")].replace("Norme di prova", title) + "<div id='contenuto_legge'>" + "".join(
        f"<p>{t}</p>" for t in (*before, *lines)) + "</div></body></html>"
    (tmp_path / "lazio" / "laws").mkdir(parents=True)
    (tmp_path / "lazio" / "laws" / "1.html").write_bytes(page.encode("cp1252"))
    (tmp_path / "lazio" / "index.json").write_text(json.dumps({"vigente": {"1": {"label": "Legge"}}}))
    monkeypatch.setattr(C, "RAW", str(tmp_path))
    monkeypatch.setattr(gu_regioni, "convert_region", lambda *a, **k: ([], [], None))
    laws, problems = lazio.convert(argparse.Namespace(out=str(tmp_path / "out")))
    assert not problems
    return laws[0]


@pytest.mark.parametrize("mark", ["1a", "2", "1a.1"])
def test_the_note_that_repeals_a_law_of_lazio(monkeypatch, tmp_path, mark):
    # l.r. Lazio 12/1973, with "(1) (1a)" after its title
    title, note = "Contributi per i trasporti pubblici", "Legge abrogata dal numero 10) dell'allegato E alla legge regionale 20 giugno 2017, n. 6"
    a = lazio_law(monkeypatch, tmp_path, f"{title} (1) ({mark})", "L.R. 03 Marzo 2001, n. 7", f"{title} (1) ({mark})", "Art. 1", "1. Primo.",
                  "Note:", "(1) Pubblicata sul Bollettino ufficiale", f"({mark}) {note}")
    assert (a["title"], a["status"], a["status_note"]) == (title, "repealed", f"({mark}) {note}")


@pytest.mark.parametrize("note, status", [
    # l.r. Lazio 21/2006
    ("Legge pubblicata sul Bollettino Ufficiale della Regione Lazio del 9 dicembre 2006, n. 34, s.o. n. 10, abrogata dall'articolo 107, comma 1, lettera v), della legge regionale 6 novembre 2019, n. 22",
     "repealed"),
    ("Pubblicata sul BUR 15 maggio 1995, n. 13 (S.O. n. 7). La legge regionale 1/1990, abrogata dall'art. 27 della legge regionale 1 luglio 1996, n. 25, la prevedeva.", "live"),
    ("Pubblicata sul BUR 15 maggio 1995, n. 13 (S.O. n. 7). Articolo abrogato dall'art. 27, comma 1, della legge regionale 1 luglio 1996, n. 25.", "live")])
def test_a_note_on_the_publication_that_tells_of_the_repeal_too(monkeypatch, tmp_path, note, status):
    title = "Disciplina della somministrazione"
    a = lazio_law(monkeypatch, tmp_path, title + " (1)", "L.R. 03 Marzo 2001, n. 7", title + " (1)", "Art. 1", "1. Primo.", "Note:", "(1) " + note)
    assert (a["status"], a["status_note"]) == (status, "(1) " + note if status == "repealed" else "")


@pytest.mark.parametrize("lines, note", [
    # l.r. Lazio 33/1991, 20/1993, 5/1997, 4/1997 and 7/1997
    (["Pubblicata sul BUR 20 agosto 1991, n. 23 ed", "abrogata dall'art. 21 della legge regionale", "25 luglio 1996, n. 29."],
     "Pubblicata sul BUR 20 agosto 1991, n. 23 ed abrogata dall'art. 21 della legge regionale 25 luglio 1996, n. 29."),
    (["Pubblicata sul BUR 30 aprile 1993, n. 12 (S.O. n. 6)", "abrogata dall'art. 3 della legge regionale", "22 maggio 1995, n. 30.",
      "N.B.: per le indennità spettanti al Commissario si riporta di seguito il comma 2 dell'art. 14 della legge regionale 20 maggio 1996, n. 17:", "\"Art. 14", "(Omissis)",
      "2. E' altresì approvato il bilancio preventivo 1996.", "(Omissis).\"."],
     "Pubblicata sul BUR 30 aprile 1993, n. 12 (S.O. n. 6) abrogata dall'art. 3 della legge regionale 22 maggio 1995, n. 30."),
    (["Pubblicata sul BUR 12 marzo 1997, n.7 (S. O. n. 1) e implicitamente", "abrogata dall'art. 209, comma 1, lettera b) della legge regionale", "6 agosto 1999, n. 14."],
     "Pubblicata sul BUR 12 marzo 1997, n.7 (S. O. n. 1) e implicitamente abrogata dall'art. 209, comma 1, lettera b) della legge regionale 6 agosto 1999, n. 14."),
    (["Pubblicata sul BUR 12 marzo 1997, n. 7 (S.O. n. 1) e abrogata", "dall'art. 209, comma 1, lettera b) della legge regionale 6 agosto 1999, n. 14."],
     "Pubblicata sul BUR 12 marzo 1997, n. 7 (S.O. n. 1) e abrogata dall'art. 209, comma 1, lettera b) della legge regionale 6 agosto 1999, n. 14."),
    # l.r. Lazio 76/1975, where the page has lost a letter
    (["Pubblicata sul BUR 10 luglio 1975, n. 19 e abrogata", "all'art. 30 della legge regionale 24 novembre 1997, n. 42."],
     "Pubblicata sul BUR 10 luglio 1975, n. 19 e abrogata all'art. 30 della legge regionale 24 novembre 1997, n. 42."),
    (["Legge abrogata dall'articolo 67 della legge regionale 18 novembre 1999, n. 33", "NOTE:", "(1) Pubblicata sul BUR 22 maggio 1997, n. 14 (S.O. n. 1)."],
     "Legge abrogata dall'articolo 67 della legge regionale 18 novembre 1999, n. 33"),
    # l.r. Lazio 38/1995: what follows is an article of the law that repealed it
    (["Pubblicata sul BUR 7 giugno 1995, n. 15 (S.O. n. 5)", "e abrogata dall'art. 25 della legge regionale", "9 luglio 1998, n. 27 (1).",
      "(1) Per utile coordinamento, si ritiene opportuno riportare integralmente il citato art. 25:", "Art.25", "(Abrogazioni)", "1. Le leggi regionali 22 maggio 1995, n. 38 e 23 maggio 1996, n. 19, sono abrogate."],
     "Pubblicata sul BUR 7 giugno 1995, n. 15 (S.O. n. 5) e abrogata dall'art. 25 della legge regionale 9 luglio 1998, n. 27 (1).")])
def test_a_note_under_the_title_that_tells_of_the_repeal(monkeypatch, tmp_path, lines, note):
    title = "Istituzione del fondo straordinario per l'occupazione."
    a = lazio_law(monkeypatch, tmp_path, title, "L.R. 03 Marzo 2001, n. 7", title, *lines)
    assert (a["status"], a["status_note"], [x for p in a["parts"] for x in p["articles"]]) == ("repealed", note, [])


def test_a_note_under_the_title_on_a_law_repealed_but_for_a_table(monkeypatch, tmp_path):
    # l.r. Lazio 51/1989
    a = lazio_law(monkeypatch, tmp_path, "Norme per l'agricoltura biologica.", "L.R. 03 Marzo 2001, n. 7", "Norme per l'agricoltura biologica.",
                  "Abrogata dall'art. 16 della legge regionale 30 giugno", "1998, n. 21, ad eccezione dei numeri 9 e 10 della", "Tabella A, che si riportano comunque in allegato.",
                  "Tabella A", "Parametri agronomici.", "(Omissis)", "9) Tecniche di allevamento")
    assert a["status"] == "repealed" and a["status_note"].startswith("Abrogata dall'art. 16") and a["status_note"].endswith("in allegato.")
    assert [c["t"] for p in a["parts"] for x in p["articles"] for c in x["c"]] == ["Tabella A", "Parametri agronomici.", "(Omissis)", "9) Tecniche di allevamento"]


def test_lines_under_the_title_that_are_no_note_on_a_repeal(monkeypatch, tmp_path):
    a = lazio_law(monkeypatch, tmp_path, "Interpretazione autentica.", "L.R. 03 Marzo 2001, n. 7", "Interpretazione autentica.", "Pubblicata sul BUR 20 agosto 1991, n. 23",
                  "Articolo unico", "L'articolo 5 è abrogato.")
    assert (a["status"], [x["n"] for x in a["parts"][0]["articles"]]) == ("live", ["Articolo unico"])


@pytest.mark.parametrize("end, kept", [(" (1).", ""), (" (1 )", ""), (". ( 1 )", "."), (" .(1)(2).", " ."), ("(1) (2) .", ""), (" (legge n. 5).", " (legge n. 5).")])
def test_the_marks_of_notes_at_the_end_of_a_title(monkeypatch, tmp_path, end, kept):
    # l.r. Lazio 7/1972, 7/1973, 8/2003, 19/1976, 40/1974
    title = "Contributi per i trasporti pubblici"
    a = lazio_law(monkeypatch, tmp_path, title + end, "L.R. 03 Marzo 2001, n. 7", title + end, "Art. 1", "1. Primo.", "Note:", "(1) Pubblicata sul Bur")
    assert (a["title"], a["law_notes"]) == (title + kept, ["(1) Pubblicata sul Bur"] if "1" in end else [])


@pytest.mark.parametrize("mark", ["1a", "1a.1"])
def test_a_mark_that_only_the_title_in_the_text_has(monkeypatch, tmp_path, mark):
    # l.r. Lazio 42/1997 and 26/2009
    title, note = "Norme in materia di beni culturali", "Legge abrogata dall'articolo 35, comma 1, lettera a), della legge regionale 15 novembre 2019, n. 24"
    a = lazio_law(monkeypatch, tmp_path, title + " (1)", "L.R. 03 Marzo 2001, n. 7", f"{title} (1) ({mark})", "Art. 1", "1. Primo.",
                  "Note:", "(1) Pubblicata sul Bur", f"({mark}) {note}")
    assert (a["title"], a["status"], a["status_note"]) == (title, "repealed", f"({mark}) {note}")


@pytest.mark.parametrize("lines, texts", [
    (["Bilancio (1a.1)", "Omissis"], []), (["Bilancio", "Omissis (1a.1)"], []), (["Bilancio", "(1a.1)", "Omissis (1a.1)"], []),
    (["Bilancio", "(1a.1)", "La Regione approva."], ["La Regione approva."])])
def test_a_note_with_points_in_its_mark_on_a_law_without_articles(monkeypatch, tmp_path, lines, texts):
    note = "(1a.1) Legge abrogata dalla legge regionale 5 maggio 2010, n. 5"
    a = lazio_law(monkeypatch, tmp_path, "Bilancio", "L.R. 03 Marzo 2001, n. 7", *lines, "Note:", "(1) Pubblicata sul Bur", note)
    assert (a["law_notes"], [c["t"] for p in a["parts"] for x in p["articles"] for c in x["c"]]) == ([note], texts)


def test_a_note_in_the_text_of_a_law_without_articles(monkeypatch, tmp_path):
    note = "(1a) Pubblicata sul BUR 10 luglio 1975, n. 19"
    a = lazio_law(monkeypatch, tmp_path, "Bilancio", "L.R. 03 Marzo 2001, n. 7", "Bilancio", "La Regione approva.", note)
    assert (a["law_notes"], [c["t"] for p in a["parts"] for x in p["articles"] for c in x["c"]]) == ([note], ["La Regione approva."])


def test_a_title_that_names_an_article_is_no_head(monkeypatch, tmp_path):
    # l.r. Lazio 32/1994 and 28/2001
    title = "Articolo 23 legge regionale 26 ottobre 1993, n. 58. Riapertura termini."
    a = lazio_law(monkeypatch, tmp_path, title + " (1)", "L.R. 03 Marzo 2001, n. 7", title + " (1)", "Art. 1", "Primo.", "Art. 2", "Secondo.", "Note:", "(1) Pubblicata sul Bur")
    assert [x["n"] for x in a["parts"][0]["articles"]] == ["Art. 1", "Art. 2"]
    assert a["law_notes"] == ["(1) Pubblicata sul Bur"]


CAMPANIA = """<html><body><div id="main-content"><h2>Legge Regionale 18 maggio 1978, n. 12. (Abrogata)</h2>
<div id="document"><p>"Integrazione alla Legge Regionale 1° settembre 1977, n. 56".</p>
<p>Avvertenze: la presente legge è stata abrogata dall'articolo 2 della legge regionale 9 ottobre 2012, n. 29.</p>
</div></div></body></html>"""


def test_campania_repealed_page():
    p = campania.parse_act(CAMPANIA.encode())
    assert campania._REPEALED.search(p["label"])
    assert p["notes"] and "abrogata" in p["notes"][0]
    assert p["articles"] == []


PUGLIA = """<html><body><span id="ContentPlaceHolder1_lblAnno">2020</span>
<span id="ContentPlaceHolder1_lblNumero">17</span><span id="ContentPlaceHolder1_lblData">07/07/2020</span>
<span id="ContentPlaceHolder1_lblAbrogato">No</span>
<table id="ContentPlaceHolder1_tVigenze"><tr><th><a href='./LeggeNavscroll.aspx?id=13501'>VIGENTE</a></th>
<td><a href='./LeggeNavscroll.aspx?id=13501'>07/07/2020</a></td></tr></table>
<span id="ContentPlaceHolder1_lblTesto"><div class='corpo'><p>Legge Regionale 7 luglio 2020, n. 17</p><p>Titolo</p></div>
<CENTER><a href="#" class="articolo" description="Art. 1" name="art1" data-level='2'>Art. 1</a></CENTER>
<p class='titoloArt'>Oggetto</p><p>1. Vedi la <a href=//bussola/leges/azione.asp?K=2004LV7>L.R. 7/2004</a>.</p>
<CENTER><a href="#" class="articolo" description="Disposizioni finali " name="Disposizioni finali">Disposizioni finali </a></CENTER>
<p class='titoloArt'></p>La presente legge è pubblicata.</span>
</div>
</td></body></html>"""


def test_puglia_page():
    p = puglia.parse_act(PUGLIA.encode())
    assert p["meta"]["Abrogato"] == "No" and p["vigenze"][0]["id"] == 13501
    a = p["parts"][0]["articles"]
    assert len(a) == 1 and a[0]["h"] == "Oggetto"
    c = a[0]["c"][0]
    s, e, h = c["r"][0]
    assert c["t"][s:e] == "L.R. 7/2004" and "2004LV7" in h
    assert p["skipped"] == ["Disposizioni finali"]


def _puglia_anchor(name, heading, text):
    return (f"""<CENTER><a href="#" class="articolo" description="{name}" name="{name}" data-level='2'>{name}</a></CENTER>"""
            f"""<p class='titoloArt'>{heading}</p><p>{text}</p>""")


def _puglia_law(*pieces):
    return (PUGLIA[:PUGLIA.index("<CENTER>")] + "".join(pieces) + "</span>\n</div>\n</td></body></html>").encode()


def test_puglia_law_printed_again_after_its_annex():
    """L.r. 40/2016 and 51/2021: after the annex "TABELLA" the page prints the whole law again, in its first
    wording, and the annex again. The first print, with the later changes, is the law."""
    now = [_puglia_anchor("Art. 1", "Oggetto (\u2022)", "1. Spetta 1 milione."), _puglia_anchor("Art. 2", "Spese", "1. Uno."),
           _puglia_anchor("Art. 3", "Fine", "1. Due.")]
    first = [_puglia_anchor("Art. 1", "Oggetto", "1. Spetta 300 mila."), *now[1:]]
    table = _puglia_anchor("TABELLA", "Importi", "Capitolo 1")
    p = puglia.parse_act(_puglia_law(*now, table, *first, table))
    assert [(x["name"], [a["n"] for a in x["articles"]]) for x in p["parts"]] == [
        ("", ["Art. 1", "Art. 2", "Art. 3"]), ("TABELLA", [""])]
    assert "1 milione" in p["parts"][0]["articles"][0]["c"][0]["t"]
    # an annex with articles of its own is not the law again, even with the same numbers
    own = [_puglia_anchor(f"Art. {i}", h, "1. Altro.") for i, h in ((1, "Sede"), (2, "Organi"), (3, "Fine"))]
    p = puglia.parse_act(_puglia_law(*now, table, *own))
    assert [len(x["articles"]) for x in p["parts"]] == [3, 4]


def test_a_cell_of_a_table_does_not_end_the_text_of_puglia():
    """R.r. 4/2007, art. 47: a cell of the table under the article ends as the text of the page does, in the words of the article
    and before 63 more. The text ends at the last such place."""
    cell = "<table><tr><td><div><span>Ricettivit\u00e0</span>\n</div>\n</td><td>Massimo 6 ospiti</td></tr></table>"
    p = puglia.parse_act(_puglia_law(_puglia_anchor("Art. 47", "Comunit\u00e0 familiare", "1. Tipologia." + cell + "Fine."),
                                     _puglia_anchor("Art. 48", "Comunit\u00e0 educativa", "1. Altra.")))
    first, second = p["parts"][0]["articles"]
    assert "Massimo 6 ospiti" in str(first["c"]) and "Fine." in str(first["c"]) and second["n"] == "Art. 48"


def _puglia_article(heading, *lines, notes=(), name="Art. 1"):
    """The article of a page of Puglia; the notes stand in a box at its end."""
    box = "".join(f"<span class='nota'>{n}</span><BR />" for n in notes)
    return _puglia_anchor(name, heading, "</p><p>".join(lines)) + f"<div class='contenitorenote'>{box}</div>"


def test_puglia_formula_at_the_end_of_an_act():
    """The division "Disposizioni finali", after the last article, is no article; what it says on the entry into force is kept."""
    p = puglia.parse_act(_puglia_law(_puglia_article("Oggetto", "1. Primo."), _puglia_anchor("Disposizioni finali ", "", "La presente legge è dichiarata urgente"
        " ed entrerà in vigore il giorno stesso della sua pubblicazione.</p><p>È fatto obbligo a chiunque spetti di osservarla.")))
    assert p["closing"] == ["La presente legge è dichiarata urgente ed entrerà in vigore il giorno stesso della sua pubblicazione."]
    assert [a["h"] for part in p["parts"] for a in part["articles"]] == ["Oggetto"]
    p = puglia.parse_act(_puglia_law(_puglia_article("Oggetto", "1. Primo."), _puglia_anchor("Disposizioni finali ", "", "È fatto obbligo a chiunque spetti di osservarla.")))
    assert p["closing"] == []


def test_puglia_note_with_a_mark_of_dots():
    # l.r. 67/2018, art. 113, l.r. 3/1994, art. 7 bis, and l.r. 31/2009: the mark is another note's in each article, in a <sup> or in the text
    p = puglia.parse_act(_puglia_law(
        "<p>Norme<sup class=note>(\u2022)</sup></p><div class='contenitorenote'><span class='nota'>(\u2022) Vedi la l.r. 1/2004</span></div>",
        _puglia_article("Demanio<sup id=8 class=note>(\u2022)</sup>&nbsp;", "[1. Primo.]", notes=["(\u2022) Articolo abrogato dalla l.r. 52/2019, art. 25."]),
        _puglia_article("Regolamento interno(\u2022)", "1. Primo.", "2. Secondo.(\u2022\u2022)", name="Art. 2",
                        notes=["(\u2022) Articolo aggiunto dalla l.r. 49/2021, art. 6.", "(\u2022\u2022) Comma sostituito dalla l.r. 5/2022."])))
    first, second = p["parts"][0]["articles"]
    assert p["law_notes"] == ["Vedi la l.r. 1/2004"]
    assert (first["h"], first["notes"], first["x"]) == ("Demanio", ["Articolo abrogato dalla l.r. 52/2019, art. 25."], True)
    assert (second["h"], second["notes"]) == ("Regolamento interno", ["Articolo aggiunto dalla l.r. 49/2021, art. 6."])
    assert [(c["t"], c.get("notes")) for c in second["c"]] == [("Primo.", None), ("Secondo.", ["Comma sostituito dalla l.r. 5/2022."])]


def test_puglia_notes_that_share_a_mark_of_dots():
    # as many marks as notes: one each, in their order; one note: it is every mark's; otherwise they are the article's
    a, b = "(\u2022) Comma inserito dalla l.r. 9/2006, art. 2", "(\u2022) Comma abrogato dalla l.r. 13/99, art. 37"

    def read(*lines, notes):
        x = puglia.parse_act(_puglia_law(_puglia_article("Oggetto", *lines, notes=notes)))["parts"][0]["articles"][0]
        return [n[:14] for n in x.get("notes", [])], [[n[:14] for n in c.get("notes", [])] for c in x["c"]], "\u2022" in str(x["c"])
    assert read("1. Primo.(\u2022)", "2. Secondo.(\u2022)", notes=[a, b]) == ([], [["Comma inserito"], ["Comma abrogato"]], False)
    assert read("1. Primo.(\u2022)", "2. Secondo.(\u2022)", notes=[a]) == ([], [["Comma inserito"], ["Comma inserito"]], False)
    assert read("1. Primo.(\u2022)", "2. Secondo.", notes=[a, b]) == (["Comma inserito", "Comma abrogato"], [[], []], False)


def test_puglia_note_whose_mark_is_not_in_the_text():
    # l.r. 8/1972, art. 5, and l.r. 28/1999, art. 15: the note is the article's; l.r. 11/1994: it is the law's
    note = "(\u2022) Articolo abrogato dalla l.r. 15 dicembre 1976, n. 27, art. 4"
    p = puglia.parse_act(_puglia_law("<div class='contenitorenote'><span class='nota'>(\u2022) Legge abrogata dalla l.r. 11/2025</span></div>",
                                     _puglia_article("Comitato", "", notes=[note]), _puglia_article("Fine", "1. Primo.", name="Art. 2")))
    assert p["law_notes"] == ["Legge abrogata dalla l.r. 11/2025"]
    assert [(a.get("notes"), a.get("x")) for a in p["parts"][0]["articles"]] == [([note[4:]], True), (None, None)]


@pytest.mark.parametrize("marks", ["<sup class=note>(59)&nbsp;<sup class=note>(60)&nbsp;", "<sup>((59) ) ((60) )</sup>", "<sup class=note>(59)</sup> <sup>(60)</sup>",
                                   "<sup class=note>(59)</sup><sup>60</sup>"])
def test_puglia_two_marks_of_notes(marks):
    # l.r. 17/1977, art. 36, l.r. 18/1974, art. 102, and l.r. 11/2003, art. 2 (a number with no parentheses, of a note of the article)
    notes = ["(59) Articolo sostituito dalla l.r. 5/1990", "(60) Articolo abrogato dalla l.r. 28/2001"]
    a = puglia.parse_act(_puglia_law(_puglia_article("Bilancio " + marks, "1. Primo.", notes=notes)))["parts"][0]["articles"][0]
    assert a["h"] == "Bilancio" and a["notes"] == [n[5:] for n in notes]


@pytest.mark.parametrize("heading, lines, printed, commi", [
    ("(Istituzione)<SUP class=note>(1)</sup>&nbsp;", ["1. Primo."], "Istituzione", ["Primo."]),  # l.r. 1/1972, art. 1
    ("", ["<strong><sup class=note>(1)</sup>&nbsp;</strong>", "1. Primo."], "", ["Primo."]),  # l.r. 8/1973, art. 2
    ("", ["<sup class=note>(1)</sup>", "(Oggetto)", "1. Primo."], "Oggetto", ["Primo."]),
    ("(Modifiche", ["alla l.r. 3/1994)", "<sup class=note>(1)</sup>", "1. Primo."], "Modifiche alla l.r. 3/1994", ["Primo."]),
    ("(Fabbisogno", ["di posti letto) <sup class=note>(1)</sup>&nbsp;", "Primo."], "Fabbisogno di posti letto", ["Primo."]),  # r.r. 16/2005, art. 5
    ("Oggetto", ["<sup class=note>(1)</sup>"], "Oggetto", [])])
def test_puglia_mark_of_a_note_that_stands_alone_before_the_text(heading, lines, printed, commi):
    a = puglia.parse_act(_puglia_law(_puglia_article(heading, *lines, notes=["(1) Vedi la l.r. 32/2001"])))["parts"][0]["articles"][0]
    assert (a["h"], a.get("notes"), [c["t"] for c in a["c"]]) == (printed, ["Vedi la l.r. 32/2001"], commi)


def test_puglia_mark_without_a_note_after_a_bracket():
    # l.r. 4/2003, art. 51: the page prints "[1. ... 2. ...] (30)." and has no note 30
    note = "Articolo abrogato dalla l.r. 18/2008, art. 15"
    a = puglia.parse_act(_puglia_law(_puglia_article("Personale<sup>(1)</sup>", "[1. Primo.", "2. Secondo] <sup>(30)</sup>.", notes=["(1) " + note])))["parts"][0]["articles"][0]
    assert (a["x"], a["notes"], [c.get("x") for c in a["c"]]) == (True, [note], [True, True]) and "(30)" in a["c"][1]["t"]


@pytest.mark.parametrize("note, gone", [
    ("Regolamento abrogato dal Reg.Reg. 11/2019, art 41, comma 1.", True),  # r.r. 2/2006, art. 8
    ("Il presente regolamento è stato abrogato dall'art. 6, comma 5, Reg. reg. 6 giugno 2011, n. 11", True),  # r.r. 14/2004, art. 4
    ("Articolo abrogato dal Reg.Reg. 11/2019, art 41, comma 1.", False), ("La legge regionale 3/2001 è stata abrogata dalla l.r. 5/2004", False)])
def test_puglia_note_on_another_article_that_the_act_was_repealed(note, gone):
    """An article with a square bracket that is not closed, and with no note of its own."""
    p = puglia.parse_act(_puglia_law(_puglia_article("Oggetto<sup>(1)</sup>", "1. [Primo.]", notes=["(1) " + note]), _puglia_anchor("Art. 2", "Superficie", "1. [Secondo.")))
    assert [bool(a.get("x")) for a in p["parts"][0]["articles"]] == [True, gone]


@pytest.mark.parametrize("title, clean", [
    ("Provvidenze in favore degli emigrati(\u2022)", "Provvidenze in favore degli emigrati"), ("Formazione professionale.(\u2022) (\u2022\u2022)", "Formazione professionale."),
    ("Norme sul fondo (ERP) (\u2022)", "Norme sul fondo (ERP)")])  # l.r. 37/1974, 54/1978, 1/2003
def test_puglia_title_that_ends_with_marks_of_notes(monkeypatch, tmp_path, title, clean):
    (tmp_path / "puglia" / "acts").mkdir(parents=True)
    (tmp_path / "puglia" / "acts" / "1.html").write_bytes(_puglia_law(_puglia_article("Oggetto", "1. Primo.")))
    row = {"kind": "Legge", "date": "07/07/2020", "number": "17", "title": title, "version": "07/07/2020"}
    (tmp_path / "puglia" / "index.json").write_text(json.dumps({"1": row}))
    monkeypatch.setattr(C, "RAW", str(tmp_path))
    laws, _ = puglia.convert(argparse.Namespace(out=str(tmp_path / "out")))
    assert [a["title"] for a in laws] == [clean]


@pytest.mark.parametrize("name, flag", [("Art. 1", None), ("", True)])
def test_puglia_act_with_no_article_is_written_as_such(monkeypatch, tmp_path, name, flag):
    (tmp_path / "puglia" / "acts").mkdir(parents=True)
    (tmp_path / "puglia" / "acts" / "1.html").write_bytes(_puglia_law(_puglia_anchor(name, "", "1. Primo.")))
    row = {"kind": "Regolamento", "date": "07/07/2020", "number": "17", "title": "Norme", "version": "07/07/2020"}
    (tmp_path / "puglia" / "index.json").write_text(json.dumps({"1": row}))
    monkeypatch.setattr(C, "RAW", str(tmp_path))
    laws, _ = puglia.convert(argparse.Namespace(out=str(tmp_path / "out")))
    assert [a.get("no_article_heads") for a in laws] == [flag]


def test_puglia_note_of_an_annex_whose_mark_is_not_in_the_text():
    box = "<div class='contenitorenote'><span class='nota'>(\u2022) Allegato sostituito dalla l.r. 15/2006</span></div>"
    p = puglia.parse_act(_puglia_law(_puglia_article("Oggetto", "1. Primo."), _puglia_anchor("Allegato A", "", "Tariffe.") + box))
    assert [(x["name"], [a.get("notes") for a in x["articles"]]) for x in p["parts"]] == [("", [None]), ("Allegato A", [["Allegato sostituito dalla l.r. 15/2006"]])]


def test_puglia_raised_number_that_is_no_mark():
    # l.r. 7/1999, art. 3: "100 mg/m3"
    a = puglia.parse_act(_puglia_law(_puglia_article("Limiti", "1. Polveri 100 mg/m<sup>3</sup> al massimo.")))["parts"][0]["articles"][0]
    assert a["c"][0]["t"] == "Polveri 100 mg/m3 al massimo."


@pytest.mark.parametrize("names, expected", [
    (["Art. 7", "7 bis ", "7 ter ", "7 quater ", "7 quinquies ", "Art. 8"], ["7", "7 bis", "7 ter", "7 quater", "7 quinquies", "8"]),  # l.r. 21/2008
    (["Art. 1", "bis 1", "Art. 2", "bis 1", "ter 1", "quorter 1", "quinquies 1"], ["1", "1 bis", "2", "2 bis", "2 ter", "2 quater", "2 quinquies"]),  # l.r. 40/1979
    (["Art. 6", "6 bis 1", "Art. 8", "8 Bis", "Art. 22", "22 quarter ", "22 quinques ", "22  decies "], ["6", "6 bis", "8", "8 bis", "22", "22 quater", "22 quinquies", "22 decies"]),
    (["1", "Art. 1", "Capo III bis "], ["1"])])  # the preamble of a regulation; the heading of a division
def test_puglia_article_whose_line_does_not_say_art(names, expected):
    p = puglia.parse_act(_puglia_law(*(_puglia_anchor(n, "Oggetto", "1. Primo.") for n in names)))
    assert [a["n"] for a in p["parts"][0]["articles"]] == [f"Art. {n}" for n in expected]
    assert [a["d"][:2] for a in p["parts"][0]["articles"]] == [C.desig_of(n)[:2] for n in expected]


def test_puglia_act_without_articles():
    # r.r. 5/2004, 17/2003 and 2/2019: the text stands in divisions with no name, one of which begins with the preamble again
    preamble = ["IL PRESIDENTE DELLA GIUNTA REGIONALE", "Visto l’art. 121 della Costituzione;", "EMANA", "Il seguente Regolamento:"]

    def division(name, *lines):
        return _puglia_anchor(name, "", "</p><p>".join(lines))
    p = puglia.parse_act(_puglia_law(
        division("", *preamble), division("", "1. Al fine di ammettere a contributo.", "2. La domanda è presentata."),
        division("INDICE", "Capo I"), division("", *preamble, "Modifiche all’art. 1", "Dopo le parole “quota” si aggiunga “parte”."),
        division("Disposizioni finali", "Il presente Regolamento sarà pubblicato sul Bollettino Ufficiale.")))
    assert p["no_heads"] and [(a["e"], a["n"], a["d"], [(c["n"], c["t"]) for c in a["c"]]) for a in p["parts"][0]["articles"]] == [
        ("text", "", None, [("1.", "Al fine di ammettere a contributo."), ("2.", "La domanda è presentata.")]),
        ("text_2", "", None, [("", "Modifiche all’art. 1"), ("", "Dopo le parole “quota” si aggiunga “parte”.")])]
    # an act with articles: the text of the other divisions is a preamble or a heading
    p = puglia.parse_act(_puglia_law(division("", *preamble, "Testo."), _puglia_anchor("Art. 1", "Oggetto", "1. Primo.")))
    assert not p["no_heads"] and [a["n"] for a in p["parts"][0]["articles"]] == ["Art. 1"]


GU = """
(Pubblicata nel Bollettino Ufficiale della Regione Molise n. 5
                         del 16 marzo 1995)
                               Art. 1
                              Finalita'

  1. La Regione promuove
la cultura.
  2. La Giunta provvede:
    a) alla prima cosa;
    b) alla seconda.
                               Art. 2
Norma finanziaria per gli interventi di cui alla presente legge, con
  titolo lungo
  1. Nessun onere.
  La  presente  legge  regionale  sara'  pubblicata  nel   Bollettino.
"""


def test_gu_reflow():
    blocks = gu_regioni.reflow(GU)
    _, arts = C.articles_from_blocks(blocks, heading_cls=("heading",))
    assert [a["h"] for a in arts] == ["Finalita'", "Norma finanziaria per gli interventi di cui alla presente legge, con titolo lungo"]
    assert [c["n"] for c in arts[0]["c"]] == ["1.", "2."]
    assert arts[0]["c"][0]["t"] == "La Regione promuove la cultura."
    assert arts[0]["c"][1]["t"].endswith("b) alla seconda.")
    assert all("pubblicata" not in c["t"] for c in arts[1]["c"])


def test_gu_article_head_at_the_margin():
    """Veneto l.r. 11/2000: a head that the Gazzetta printed at the margin, alone on its line after a full stop, is a head; the end of a
    wrapped citation is not."""
    blocks = gu_regioni.reflow("""
                               Art. 8.
                       Durata dei contributi
  1. I contributi sono dati per qualunque tipo di spesa previsto
dalla legge.
Art. 9
 Presentazione delle domande da parte delle piccole e medie imprese

  1. Le domande sono presentate ai sensi dell'
Art. 9
e seguenti, secondo l'
Art. 12.
""")
    _, arts = C.articles_from_blocks(blocks, heading_cls=("heading",))
    assert [a["n"] for a in arts] == ["Art. 8.", "Art. 9"]
    assert arts[0]["c"][0]["t"].endswith("previsto dalla legge.") and arts[1]["c"][0]["t"].endswith("secondo l' Art. 12.")


def test_inline_notes_go_on_the_comma_and_the_article():
    pre, arts = C.articles_from_blocks(B(
        "[Articolo 3] (1)", "[Trasferimento di personale]", "[1. Nelle more del riordino.",
        "2. Allo scopo di favorire il trasferimento (2).]",
        "(1) Articolo abrogato dall'articolo 1, comma 47 della legge regionale 29 dicembre 2018, n. 60.",
        "(2) Comma sostituito dall'articolo 2 della legge regionale 5 marzo 2015, n. 3.",
        "Articolo 4", "Entrata in vigore", "1. La presente legge entra in vigore oggi."))
    C.apply_notes(arts, {})
    a = arts[0]
    assert (a["n"], a["h"], a["d"]) == ("Articolo 3", "Trasferimento di personale", [3, 0, 0, 0])
    assert a["notes"] == ["Articolo abrogato dall'articolo 1, comma 47 della legge regionale 29 dicembre 2018, n. 60."]
    assert [c["n"] for c in a["c"]] == ["1.", "2."] and a["x"] and all(c.get("x") for c in a["c"])
    assert a["c"][1]["t"] == "Allo scopo di favorire il trasferimento.]"
    assert a["c"][1]["notes"] == ["Comma sostituito dall'articolo 2 della legge regionale 5 marzo 2015, n. 3."]
    assert "(1)" not in " ".join(c["t"] for c in arts[1]["c"]) and not arts[1].get("x")


def test_what_stands_between_two_notes_is_a_note():
    # r.r. Campania 12/2011 art. 33: a note of two paragraphs, before one whose mark stands on the last comma
    renamed = "In seguito, il presente ufficio speciale è stato così ridenominato secondo quanto disposto dell'articolo 18, comma 1 della legge regionale 7 agosto 2019, n. 16."
    replaced, added = "Articolo sostituito dall'articolo 1 del regolamento regionale 5 settembre 2014, n. 7.", "Comma aggiunto dall'articolo 1 del regolamento regionale 30 ottobre 2018, n. 10."
    _, arts = C.articles_from_blocks(B("Art. 33 (1)", "Grandi Opere", "1. L'Ufficio ha funzioni di acquisizione.", "2. Svolge le funzioni di autorità espropriante. (2)",
                                       f"(1) {replaced}", renamed, f"(2) {added}"))
    C.apply_notes(arts, {})
    assert [c["t"] for c in arts[0]["c"]] == ["L'Ufficio ha funzioni di acquisizione.", "Svolge le funzioni di autorità espropriante."]
    assert arts[0]["notes"] == [f"{replaced}\n{renamed}"] and arts[0]["c"][1]["notes"] == [added]
    # l.r. Campania 15/2015 art. 23: a note whose own mark is missing from the text
    _, arts = C.articles_from_blocks(B("Art. 23 (1)", "1. La Regione promuove. (3)", f"(1) {replaced}", f"(2) {added}", "(3) Comma sostituito dalla legge regionale 5 aprile 2016, n. 6."))
    C.apply_notes(arts, {})
    assert [c["t"] for c in arts[0]["c"]] == ["La Regione promuove."] and set(arts[0]["notes"]) == {replaced, added}
    # a comma between two notes is a comma, though the marks of both stand before it
    _, arts = C.articles_from_blocks(B("Art. 7 (1) (2)", "1. La Regione promuove.", f"(1) {replaced}", "2. La Giunta provvede.", f"(2) {added}"))
    assert [c["n"] for c in arts[0]["c"]] == ["1.", "2."]


def test_lost_heading_with_a_sign_before_its_number():
    _, arts = C.articles_from_blocks(B("Art. 1", "1. Primo.", "» 2.", "1. Secondo.", "Art. 3", "1. Terzo."))
    assert [a["d"][0] for a in arts] == [1, 2, 3]


def test_the_marks_of_the_notes_are_sought_quickly():
    # a run of blanks in the middle of a line took a time that grew with its cube
    start = time.perf_counter()
    assert C._NOTE_SIGNS.sub("", "La Regione" + " " * 2500 + "promuove. \ue0001\ue001") == "La Regione" + " " * 2500 + "promuove."
    assert time.perf_counter() - start < 1


def test_article_unico_is_article_one():
    pre, arts = C.articles_from_blocks(B("Articolo unico", "1. È approvato il rendiconto."))
    assert arts[0]["d"] == [1, 0, 0, 0]
    assert C.text_part(B("Tabella A")).get("d") is None


def test_repealed_title_marks_its_articles_and_an_empty_one_is_gone():
    pre, arts = C.articles_from_blocks(B(
        "Art. 1", "1. Primo.", "TITOLO II (1)", "ATTIVITÀ", "CAPO I", "Disposizioni generali",
        "Art. 2", "1. Secondo.", "TITOLO III", "ALTRO", "Art. 3", "1. Terzo.",
        "CAPO IV (2)", "CAPO V", "Art. 4", "1. Quarto.", "Note", "(1) Il presente titolo è stato abrogato dalla l.r. 3/2007.",
        "(2) Capo abrogato dall'art. 5 della l.r. 1/2010."))
    notes = C.notes_after(B("Note", "(1) Il presente titolo è stato abrogato dalla l.r. 3/2007.",
                            "(2) Capo abrogato dall'art. 5 della l.r. 1/2010."))
    gone = C.gone_structures(arts, notes)
    assert [a.get("x", False) for a in arts] == [False, True, False, False]
    assert arts[1]["note"] == "Il presente titolo è stato abrogato dalla l.r. 3/2007."
    assert gone == [[3, 4, "Capo abrogato dall'art. 5 della l.r. 1/2010."]]


def test_a_repealed_chapter_whose_mark_is_on_a_line_of_its_own():
    # l.r. Lazio 15/2002 after article 10, l.r. 53/1998 after article 18
    gone = "Capo abrogato dall'articolo 9, comma 1, lettera n) della legge regionale 1 febbraio 2008, n. 1"
    _, arts = C.articles_from_blocks(B(
        "Art. 9", "1. Nono.", "Art. 10", "1. Decimo.", "TITOLO II", "AGENZIA REGIONALE PER LO SPORT", "Capo I", "AGENZIA REGIONALE PER LO SPORT", "(2)",
        "TITOLO III", "IMPIANTI ED ATTREZZATURE SPORTIVE", "Art. 29", "1. Ventinovesimo."))
    assert C.gone_structures(arts, {"2": gone}) == [[10, 29, gone]]
    assert not any(a.get("x") for a in arts)


def test_an_article_that_goes_with_its_chapter_has_the_note_of_the_chapter():
    # l.r. Campania 8/2008, art. 29, whose own note names the law too far on for the index to keep it; l.r. Lazio 14/2006, art. 28, repealed before
    with_it = ("Articolo abrogato per effetto dell'abrogazione dell'intero Capo IV della presente legge come previsto dall'articolo 1, comma 63, "
               "lettera d) della legge regionale 30 dicembre 2019, n. 27.")
    chapter = "Capo abrogato dall'articolo 1, comma 63, lettera d) della legge regionale 30 dicembre 2019, n. 27."
    before = "Articolo abrogato dall'articolo 16, comma 1, lettera q), della legge regionale 10 agosto 2016, n. 12."
    notes = {"1": with_it, "2": chapter, "3": before}
    _, arts = C.articles_from_blocks(B("Art. 28", "1. Testo.", "CAPO IV (2)", "PICCOLE UTILIZZAZIONI LOCALI", "Art. 29 (1)", "(Utilizzazioni)", "[1. Testo.]",
                                       "Art. 30 (3)", "(Domanda)", "[1. Testo.]"))
    C.apply_notes(arts, notes)
    C.gone_structures(arts, notes)
    assert [(a.get("note"), a.get("notes")) for a in arts] == [(None, None), (chapter, [with_it, chapter]), (before, [before, chapter])]


@pytest.mark.parametrize("head, last", [("Art. 1 - Art. 4", 4), ("[Art. 1 - Art. 4", 4), ("Art. 1- 22", 22), ("Art. 1. - 9", 9), ("Art. 1.- 6", 6),
                                        ("Art. 1. - 15.", 15), ("Art. 1 \u2013 11", 11)])
def test_a_head_for_several_articles(head, last):
    # l.r. Lazio 7/1973, 20/1978, 3/1989, 40/1989, 34/1992, 5/1978
    _, arts = C.articles_from_blocks(B(head, "(Omissis) (3)", f"Art. {last + 1}", "Testo.", f"Art. {last + 2}", "Altro."))
    assert [(a["n"], a["d"][0], a["h"]) for a in arts] == [(f"Art. {n}", n, "") for n in range(1, last + 3)]
    assert len({a["e"] for a in arts}) == last + 2
    C.apply_notes(arts, {"3": "Abrogati dall'art. 9 della legge regionale 3 novembre 1977, n. 42."})
    assert [a["c"][0]["t"] for a in arts] == ["(Omissis)"] * last + ["Testo.", "Altro."]
    assert [bool(a["c"][0].get("notes")) for a in arts] == [True] * last + [False, False]


def test_after_a_head_for_several_articles_the_numbers_go_on_from_its_last():
    _, arts = C.articles_from_blocks(B("Art. 1 - Art. 4", "(Omissis)", "Art. 3", "della legge regionale 5/1990 resta in vigore.", "Art. 5", "Testo."))
    assert [a["n"] for a in arts] == [f"Art. {n}" for n in range(1, 6)]


def test_the_mark_of_a_note_in_the_place_of_a_heading():
    for mark in ("2", "1a", "1a.1"):
        _, arts = C.articles_from_blocks(B("Art. 1", f"({mark})", "1. Primo."))
        C.apply_notes(arts, {mark: "Articolo abrogato."})
        assert [(a["h"], a["notes"]) for a in arts] == [("", ["Articolo abrogato."])]


def test_a_head_for_several_articles_with_its_words():
    # l.r. Lazio 8/1979 and 7/1972: "Art.1 - Art. 14 (Omissis).", "Art. 1. - 2. (Omissis)."
    for head in ("Art.1 - Art. 3 (Omissis).", "Art. 1. - 3. (Omissis)."):
        _, arts = C.articles_from_blocks(B(head))
        assert [(a["n"], a["h"], [c["t"] for c in a["c"]]) for a in arts] == [(f"Art. {n}", "", ["(Omissis)."]) for n in (1, 2, 3)]


def test_a_dash_and_a_day_are_no_range():
    _, arts = C.articles_from_blocks(B("Art. 1", "Testo.", "Art. 2 - 15 giugno, festa della Regione", "Testo.", "Art. 3 - 2", "Testo."))
    assert [a["n"] for a in arts] == ["Art. 1", "Art. 2", "Art. 3"]


def test_the_notes_after_a_word_in_small_letters():
    # l.r. Lazio 2/2004, 40 notes
    blocks = B("Art. 92", "1. La presente legge entra in vigore. (1a7)", "note:", "(1a1) Comma modificato.", "(1a7) Articolo abrogato.")
    assert C.notes_start(blocks) == 2 and C.notes_after(blocks) == {"1a1": "Comma modificato.", "1a7": "Articolo abrogato."}


def test_the_notes_without_a_heading_whose_first_has_two_lines():
    # l.r. Lazio 31/1998
    blocks = B("Art. 18", "1. Testo. (2)", "(1) Pubblicata sul BUR 20 agosto 1998, n. 23 (S.O. n. 1).", "Riprodotta sulla G.U. della Repubblica 13 febbraio 1999, n. 7.",
               "(2) Sostituisce il comma 4.")
    assert C.notes_start(blocks) == 2 and C.notes_after(blocks)["2"] == "Sostituisce il comma 4."


@pytest.mark.parametrize("mark", ["(3)", "(3b1)", "(3.4)", "(2a) (3b1)", "(7 bis)"])
def test_the_heading_after_a_head_with_a_mark(mark):
    # l.r. Lazio 39/2002: "Art. 59 (3b1)" and on the next line "(Materiale di propagazione)", repealed with no text
    notes = {"3": "Articolo abrogato.", "3b1": "Articolo abrogato.", "3.4": "Articolo abrogato.", "2a": "Articolo sostituito.", "7 bis": "Articolo abrogato."}
    _, arts = C.articles_from_blocks(B("Art. 58", "1. Testo.", "Art. 59 " + mark, "(Materiale di propagazione)", "Art. 60", "1. Altro."))
    C.apply_notes(arts, notes)
    a = arts[1]
    assert (a["n"], a["h"], a["c"], a["x"], a["notes"][-1]) == ("Art. 59", "Materiale di propagazione", [], True, "Articolo abrogato.")


def test_two_marks_with_nothing_between_them():
    # l.r. Lazio 74/1991, art. 6, and 9/1999, art. 2
    _, arts = C.articles_from_blocks(B("Art. 2 (2a)(3)", "(Comunità montane)", "1. Testo. (1e)(1c)"))
    C.apply_notes(arts, {"2a": "A", "3": "B", "1e": "C", "1c": "D"})
    assert (arts[0]["n"], arts[0]["h"], arts[0]["notes"], arts[0]["c"][0]["t"], arts[0]["c"][0]["notes"]) == ("Art. 2", "Comunità montane", ["A", "B"], "Testo.", ["C", "D"])


@pytest.mark.parametrize("head, first", [("[Art. 32", "1. Il comune autorizza i servizi."), ("Art. 32", "[1. Il comune autorizza i servizi.")])
def test_the_note_after_the_bracket_that_closes_an_article(head, first):
    # l.r. Lazio 11/2016, art. 32: the note that names the repealing law has its mark on the last comma, after the bracket
    note = "Abrogato dall'articolo 19, comma 1, lettera b), della legge regionale 13 luglio 2026, n. 16"
    _, arts = C.articles_from_blocks(B(head, "(Autorizzazione e accreditamento)", first, "2. La Giunta regionale stabilisce i criteri.] (11)", "Art. 33", "1. Testo."))
    C.apply_notes(arts, {"11": note})
    assert [a.get("x") for a in arts] == [True, None] and arts[0]["note"] == note


def test_the_repeal_of_a_piece_is_not_the_one_of_its_article():
    # l.r. Campania 17/1996, art. 4: the last repeal that its notes tell of is the one of a letter, by another law
    article = "Articolo abrogato dall'alinea del comma 5, dell'articolo 4, della legge regionale 27 luglio 2012, n. 24."
    letter = "Lettera abrogata dall'articolo 1, comma 31, della legge regionale 15 marzo 2011, n. 4."
    _, arts = C.articles_from_blocks(B("Articolo 4 (1)", "(Ineleggibilit\u00e0 e incompatibilit\u00e0)", "[1. Non possono essere eletti:", "[g) gli avvocati;] (2)",
                                       "h) gli appartenenti alle forze armate.]", "Articolo 5", "1. Testo.", "2. Fuori:", "[a) un caso;] (2)]"))
    C.apply_notes(arts, {"1": article, "2": letter})
    assert (arts[0]["x"], arts[0]["note"], arts[0]["notes"]) == (True, article, [article]) and "x" not in arts[1]


@pytest.mark.parametrize("text", [["1. La Giunta regionale, entro il 30 giugno di ogni anno, approva il programma. (1)"], ["(1)"]])
def test_the_whole_note_on_a_repealed_article_is_kept(text):
    # l.r. Puglia 5/1985, art. 13: the number of the act that repealed it stands at the 405th character
    note = ("La presente \u00e8 stata abrogata dall\u2019art. 27, comma 1, lettera c), l.r. 5 febbraio 2013, n. 4, a decorrere dal giorno stesso della sua pubblicazione. Detto art. 27 "
            "ha abrogato anche, con la medesima decorrenza, la l.r. 9 giugno 1980, n. 67 (modificata dalla presente legge). Articolo cos\u00ec sostituito dal primo comma "
            "dell'art. 18, l.r. 17 aprile 1990, n. 10, poi abrogato dall'art. 7, l.r. 23 dicembre 2003, n. 29.")
    text = [t if t == "(1)" else "[" + t.replace(" (1)", "] (1)") for t in text]
    _, arts = C.articles_from_blocks(B("Art. 13", *text, "Art. 14", "1. Testo."))
    C.apply_notes(arts, {"1": note})
    assert arts[0]["x"] and arts[0]["note"] == note


def test_the_years_at_the_end_of_a_heading_are_no_mark():
    _, arts = C.articles_from_blocks(B("Art. 3", "(Programma triennale)", "1. Testo.", "Art. 4 Programma triennale (1992-1994)", "1. Testo."))
    assert [(a["n"], a["h"]) for a in arts] == [("Art. 3", "Programma triennale"), ("Art. 4", "Programma triennale (1992-1994)")]


def test_notes_at_the_end_without_a_heading():
    bl = B("Art. 1", "1. Testo (2).", "(1) Pubblicata sul BUR 5 ottobre 1979, n. 27",
           "(2) Comma modificato dalla l.r. 3/1980.")
    assert C.notes_start(bl) == 2
    notes = C.notes_after(bl)
    pre, arts = C.articles_from_blocks(bl[:C.notes_start(bl)])
    C.apply_notes(arts, notes)
    assert arts[0]["c"][0]["t"] == "Testo." and arts[0]["c"][0]["notes"] == ["Comma modificato dalla l.r. 3/1980."]


def test_marks_of_notes_that_were_put_between_others():
    # l.r. Lazio 8/2002: the note on the repeal of article 10 ran on from the one on article 7
    changed = "Comma modificato dall'articolo 5, comma 3 della legge regionale 11 settembre 2003, n. 29"
    repealed = "Articolo abrogato dall'articolo 1, comma 11, lettera e), della legge regionale 11 agosto 2008, n. 14"
    notes = C.notes_after(B("Note:", "(1a) " + changed, "(1a.1) " + repealed))
    assert notes == {"1a": changed, "1a.1": repealed}
    _, arts = C.articles_from_blocks(B("Art. 7", "(Fondi speciali)", "1. Primo.", "2. Secondo (1a).", "Art. 10", "(Modifica)", "(1a.1)"))
    C.apply_notes(arts, notes)
    assert arts[0]["c"][1]["notes"] == [changed] and not arts[0].get("x")
    assert arts[1]["x"] and arts[1]["note"] == repealed


@pytest.mark.parametrize("mark", ["1", "1a", "a", "1.1", "2a1", "3a.1", "3.1.1", "3aa", "11a4.1", "30ab.1", "2-3", "2eee", "1bis", "7 bis", "35.1a"])
def test_the_forms_of_a_mark(mark):
    notes = C.notes_after(B("Note:", "(0) Pubblicata.", f"({mark}) Comma abrogato."))
    assert notes == {"0": "Pubblicata.", mark: "Comma abrogato."}
    _, arts = C.articles_from_blocks(B(f"Art. 1 ({mark})", "(Oggetto)", f"1. Primo ({mark}).", "2. Le spese (1.500) restano."))
    C.apply_notes(arts, notes)
    assert (arts[0]["n"], [c["t"] for c in arts[0]["c"]]) == ("Art. 1", ["Primo.", "Le spese (1.500) restano."])


def test_a_mark_alone_on_its_line_has_its_note_below():
    # l.r. Lazio 59/1993; in 3/2004 nothing stands below, and the next mark follows
    assert C.notes_after(B("Note:", "(1)", "Legge pubblicata.", "(2)", "(3) Comma abrogato.")) == {"1": "Legge pubblicata.", "3": "Comma abrogato."}


def test_markers_move_with_references():
    t, r = C._cut("vedi la l.r. 3/1990 (4) e oltre", [[8, 19, "/x"]], [(19, 23)])
    assert t == "vedi la l.r. 3/1990 e oltre" and t[r[0][0]:r[0][1]] == "l.r. 3/1990"


PUGLIA_NOTES = """<html><body><span id="ContentPlaceHolder1_lblAbrogato">Sì</span>
<span id="ContentPlaceHolder1_lblTesto"><div class='corpo'><p>Legge Regionale 5 settembre 1972, n. 8</p>
<p>Interventi per l'acquedotto.<sup id=1 class=note>(1)</sup></p>
<div class='contenitorenote'><span class='nota'>(1) Legge abrogata dalla l.r. 28/98, allegato B</span></div></div>
<CENTER><a href="#" class="articolo" description="Art. 1" name="art1">Art. 1</a></CENTER>
<p class='titoloArt'>(Risanamento delle acque)Per la realizzazione dei lavori<sup id=2 class=note>(2)</sup> si spende.</p>
<p>2. Altro comma.</p>
<div class='contenitorenote'><span class='nota'>(2) Parole sostituite dalla l.r. 5/93, art. 1.</span></div>
</span></div></td></body></html>"""


def test_puglia_notes_and_text_inside_the_heading():
    p = puglia.parse_act(PUGLIA_NOTES.encode())
    assert p["law_notes"] == ["Legge abrogata dalla l.r. 28/98, allegato B"]
    assert p["title_text"] == "Interventi per l'acquedotto."
    a = p["parts"][0]["articles"][0]
    assert a["h"] == "Risanamento delle acque"
    assert [c["t"] for c in a["c"]] == ["Per la realizzazione dei lavori si spende.", "Altro comma."]
    assert a["c"][0]["notes"] == ["Parole sostituite dalla l.r. 5/93, art. 1."]


def test_the_index_of_a_budget_law_is_skipped():
    # l.r. Lazio 28/2019 and 17/2016: the index names the commi of article 3, more than six lines for one article, or in heads
    # of its own; the law was all in the last line of the index
    text = ["Art. 1", "(Leggi di spesa)", "1. Primo.", "Art. 2", "(Imposte)", "1. Primo.", "Art. 3", "(Disposizioni varie)", "1. Primo.", "2. Secondo.",
            "Art. 4", "(Entrata in vigore)", "1. Oggi."]
    lines = [f"comma {n} Modifiche alla l.r. {n}/2010" for n in range(1, 30)]
    for index in (["S O M M A R I O", "Art. 1 (Leggi di spesa)", "Art. 2 (Imposte)", "Art. 3 (Disposizioni varie)", *lines, "Art. 4 (Entrata in vigore)"],
                  ["Sommario", "Art. 1 (Leggi di spesa)", "Art. 2 (Imposte)", *("Art. 3 " + t for t in lines), "Art. 3 comma 30 (Entrata in vigore)"]):
        pre, arts = C.articles_from_blocks(B("Legge di stabilità", *index, *text))
        assert [(a["n"], a["h"], len(a["c"])) for a in arts] == [
            ("Art. 1", "Leggi di spesa", 1), ("Art. 2", "Imposte", 1), ("Art. 3", "Disposizioni varie", 2), ("Art. 4", "Entrata in vigore", 1)]
        assert len(pre) == 1 + len(index)


def test_a_comma_number_alone_on_its_line():
    # l.r. Lazio 17/2016, art. 3: 160 commi in one
    link = {"t": "La l.r. 2/2010 si applica.", "r": [[3, 14, "x"]], "cls": ""}
    c = C.split_commi(B("1.", "Primo.", "1 bis.") + [link] + B("a) punto", "2.", "sotto il numero", "3."))
    assert [(x["n"], x["t"]) for x in c] == [
        ("1.", "Primo."), ("1 bis.", "La l.r. 2/2010 si applica.\na) punto\n2.\nsotto il numero\n3.")]
    assert [c[1]["t"][a:b] for a, b, _ in c[1]["r"]] == ["l.r. 2/2010"]
    # the heading before a "1." alone: l.r. Lazio 24/2003, art. 3
    _, arts = C.articles_from_blocks(B("Art. 3", "(Disposizioni finanziarie", "e urgenza)", "1.", "Primo."))
    assert [(a["h"], [c["n"] for c in a["c"]]) for a in arts] == [("Disposizioni finanziarie e urgenza", ["1."])]
    # repealed commi: l.r. Lazio 17/2016, art. 3, l.r. Friuli-Venezia Giulia 20/2015, art. 3, and l.r. Lazio 17/2004, art. 8
    c = C.split_commi(B("1. Primo.", "2.", "(1.1)", "3.", "( ABROGATO )", "4.", "5.", "6. Sesto.", "7."))
    assert [(x["n"], x["t"]) for x in c] == [
        ("1.", "Primo."), ("2.", "(1.1)"), ("3.", "( ABROGATO )"), ("4.", ""), ("5.", ""), ("6.", "Sesto."), ("7.", "")]


def test_a_number_alone_on_its_line_that_is_not_a_commas():
    # l.r. Puglia 4/2003, art. 52: the quoted "5 bis." has no marks, and comma 2 of the law was lost; a cell of a table, l.r. Puglia
    # 31/1982, art. 9; the head of a quoted article, l.r. Lazio 7/2017, art. 10; a comma in an open quotation
    for lines in (["sono aggiunti i seguenti:", "5 bis.", "Qualora."], ["III qualifica", "10.", "Custode"], ["è aggiunto il seguente:", "1.", "\"Art. 1 quater"],
                  ["è inserito: “1. Citato.", "2.", "Citato.”"]):
        assert [x["n"] for x in C.split_commi(B("1. Dopo il comma 5", *lines, "2. Il comma 4 è abrogato."))] == ["1.", "2."], lines


def test_puglia_heading_on_more_lines():
    # l.r. Puglia 42/2008, art. 12 (#51); a decision printed under the heading is a note, not the heading
    def first(heading, *more, own=("1. Primo.",)):
        i, k = PUGLIA_NOTES.index("<p class='titoloArt'>"), PUGLIA_NOTES.index("<div class='contenitorenote'><span class='nota'>(2)")
        text = "".join(f"<p>{t}</p>" for t in (*more, *own))
        a = puglia.parse_act(f"{PUGLIA_NOTES[:i]}<p class='titoloArt'>{heading}</p>{text}{PUGLIA_NOTES[k:]}".encode())["parts"][0]["articles"][0]
        return a["h"], len(a["c"])
    assert first("(Modifica all’articolo 33", "della legge regionale 26 aprile 1995, n. 27)") == (
        "Modifica all’articolo 33 della legge regionale 26 aprile 1995, n. 27", 1)
    assert first("Aree tratturali", "(giurisprudenza)", "Corte Costituzionale", "Sent. n. 388 del 14-10-2005") == ("Aree tratturali", 2)
    assert first("Procedure di verifica", "(•)") == ("Procedure di verifica", 2)
    # l.r. Puglia 5/2008, art. 21: the number of comma 1 has no point
    assert first("Criteri per il riconoscimento dei comuni a economia", "prevalentemente turistica e città d’arte",
                 own=("1 Con apposito regolamento la Regione stabilisce i criteri.", "2. Il regolamento prevede il limite.")) == (
        "Criteri per il riconoscimento dei comuni a economia prevalentemente turistica e città d’arte", 2)


def test_index_before_the_text_is_skipped():
    pre, arts = C.articles_from_blocks(B(
        "Art. 1 Variazioni al bilancio", "Art. 2 Modifiche alla legge regionale 3/2020 “Norme",
        "comma 48 Modifiche alla legge regionale 12 giugno 2023, n. 6", "CAPO II", "ALTRE NORME",
        "Art. 3 (Entrata in vigore)",
        "Art. 1", "(Variazioni al bilancio)", "1. Sono approvate le variazioni.",
        "Art. 2", "(Modifiche)", "1. Alla l.r. 3/2020 sono apportate modifiche.",
        "Art. 3", "(Entrata in vigore)", "1. La legge entra in vigore oggi."))
    assert [(a["n"], a["h"], len(a["c"])) for a in arts] == [
        ("Art. 1", "Variazioni al bilancio", 1), ("Art. 2", "Modifiche", 1), ("Art. 3", "Entrata in vigore", 1)]


def test_a_line_of_the_index_of_any_length():
    # l.r. Lazio 7/2011: two lines of its index are longer than a heading is taken to be, and article 1 was lost
    long = "Modifiche all'articolo 12 della legge regionale 6 dicembre 2004, n. 17 " + "e successive modifiche " * 12
    pre, arts = C.articles_from_blocks(B("Legge", "SOMMARIO", "Art. 1 " + long, "Art. 2 Modifica all'articolo 25", "Art. 3 " + long,
                                         "Art. 1", "(" + long + ")", "1. Primo.", "Art. 2", "(Modifica)", "1. Secondo.", "Art. 3", "1. Terzo."))
    assert [(a["n"], [c["t"] for c in a["c"]]) for a in arts] == [("Art. 1", ["Primo."]), ("Art. 2", ["Secondo."]), ("Art. 3", ["Terzo."])]


def test_an_article_that_the_index_does_not_have_is_not_the_laws():
    # l.r. Lazio 12/2011, whose one article replaces article 52 of another law with no quotation mark before it; and the table of l.r. 9/2005,
    # "Art. 176 - Sulle orme di Enea"
    _, arts = C.articles_from_blocks(B(
        "Legge", "SOMMARIO", "Art. 1, comma 1 Modifiche alla l.r. 10/2008", "Art. 1, comma 6 Sostituzione dell'articolo 52 della l.r. 2/2004", "Art. 1",
        "(Disposizioni varie)", "1. Primo.", "6. L'articolo 52 della l.r. 2/2004 è sostituito dal seguente:", "Art. 52", "(Corsi per la sicurezza)", "1. La Regione.",
        "7. Settimo."))
    assert [a["n"] for a in arts] == ["Art. 1"] and arts[0]["c"][-1]["t"] == "Settimo."
    _, arts = C.articles_from_blocks(B("Legge", "SOMMARIO", "Art. 1 Uno", "Art. 2 Due", "Art. 1", "1. Primo.", "Art. 1 bis", "1. Inserito dopo.", "Art. 2",
                                       "1. Secondo.", "Art. 176 - Sulle orme di Enea", "200", "Art. 3", "1. Aggiunto dopo."))
    assert [a["d"][:2] for a in arts] == [[1, 0], [1, 2], [2, 0], [3, 0]]


def test_an_index_with_no_title_whose_lines_are_not_in_order():
    # l.r. Campania 7/2020: "Art. 22" comes before "Art. 21bis" in the index
    rows = ["Art. 1 - Uno", "Art. 2 - Due", "Art. 4 - Quattro", "Art. 3bis - Tre bis", "Art. 5 - Cinque", "Art. 6 - Sei", "Art. 7 - Sette"]
    text = [t for n in ("1", "2", "3bis", "4", "5", "6", "7") for t in (f"Art. {n}", f"(Rubrica {n})", f"1. Testo {n}.")]
    _, arts = C.articles_from_blocks(B(*rows, *text))
    assert [(a["d"][:2], a["h"], a["c"][0]["t"]) for a in arts] == [
        ([int(n[0]), 2 if n[1:] == "bis" else 0], f"Rubrica {n}", f"Testo {n}.") for n in ("1", "2", "3bis", "4", "5", "6", "7")]


def test_the_articles_before_a_number_that_goes_back_are_no_index():
    # l.r. Lazio 31/1977: no numbered comma in twelve short articles, then "Art.3" for 13; l.r. 56/1982 ends with three of its articles again
    for again in (["Art.3", "I presidenti."], ["Al fine di contribuire.", "Art. 2", "I contributi.", "Art. 10", "Gli effetti."]):
        _, arts = C.articles_from_blocks(B(*(t for n in range(1, 11) for t in (f"Art. {n}", f"Testo {n}.")), *again))
        assert [a["d"][0] for a in arts] == [*range(1, 11)]
        assert [a["c"][0]["t"] for a in arts] == [f"Testo {n}." for n in range(1, 11)]


def test_puglia_heading_of_the_next_title_is_not_the_end_of_an_article():
    """l.r. Puglia 11/1999, art. 13: the page prints the heading of a title under the article before it."""
    def last(*lines):
        p = puglia.parse_act(_puglia_law(_puglia_anchor("Art. 13", "Vigilanza", "</p><p>".join(("1. Primo.", *lines))),
                                         _puglia_anchor("Art. 14", "Campeggi", "1. Altro.")))
        return p["parts"][0]["articles"][0]["c"][-1]["t"]
    assert last("2. Secondo.", "TITOLO 2", "Strutture ricettive all’aria aperta") == "Secondo."
    assert last("2. Secondo.", "Capo IV Disposizioni finali") == "Secondo."
    # a list of the parts of an accounting text, l.r. 28/2001, art. 46, and the sums of l.r. 7/1991, art. 3, and 14/1986, art. 6
    assert last("2. I titoli:", "Titolo I: spese correnti;", "Titolo II: spese in conto capitale.").endswith("spese in conto capitale.")
    assert last("2. Sono accertate", "ENTRATA", "TITOLO I", "Entrate proprie", "L. 9.900.000").endswith("L. 9.900.000")
    assert last("2. Si provvede con il bilancio.", "PARTE II", "Cap. 1602040 Competenza 1.800.000.000").endswith("1.800.000.000")


def test_unresolved_puglia_marker_goes_back_to_the_source_text():
    t = "Testo del comma 10."
    assert puglia._unmark(t) == "Testo del comma (10)."
    assert len(puglia._unmark(t)) == len(t)  # the ref spans stay where they are


def test_article_ids_stay_unique_when_a_page_repeats_an_article(tmp_path):
    a = C.article("4", "Art. 4", "", B("1. Uno."))
    b = C.article("4", "Art. 4", "", B("1. Ripetuto."))
    law = {"key": "legge.regionale.puglia:2000-01-01;1", "kind": "legge.regionale", "date": "2000-01-01",
           "number": "1", "parts": [{"name": "", "articles": [a, b]}]}
    path = C.write_model("test", [law], str(tmp_path))
    import gzip
    import json
    with gzip.open(path, "rt") as f:
        out = json.loads(f.readline())
    assert [x["e"] for x in out["parts"][0]["articles"]] == ["art_4", "art_4_2"]


def test_burp_head_gives_the_date_and_number():
    m = puglia._BURP_HEAD.search("PARTE PRIMA\nLEGGE REGIONALE 30 dicembre 2020, n. 35\n“Disposizioni")
    assert C.it_date(" ".join(m.group(2, 3, 4))) == "2020-12-30" and m.group(5) == "35"


def test_the_day_that_the_burp_prints_for_an_act():
    page = ("Bollettino Ufficiale della Regione Puglia - n. 145 del 19-12-2016\nLEGGE REGIONALE 12 dicembre 2016, n. 38\n"
            "“Norme in materia di contrasto agli incendi boschivi”\nVista la legge regionale 7 aprile 2015, n. 38 ...\n")
    assert puglia.burp_day(page, "legge.regionale", "38", "2016") == ("2016-12-12", "LEGGE REGIONALE 12 dicembre 2016, n. 38")
    assert puglia.burp_day(page, "legge.regionale", "39", "2016") is None  # the page of another act
    assert puglia.burp_day(page, "regolamento.regionale", "38", "2016") is None
    assert puglia.burp_day(page, "legge.regionale", "38", "2017") is None
    # a heading without "regionale", or with a comma after it
    assert puglia.burp_day("REGOLAMENTO 14 marzo 2016, n. 4 Modifiche", "regolamento.regionale", "4", "2016")[0] == "2016-03-14"
    assert puglia.burp_day("REGOLAMENTO REGIONALE, 10 gennaio 2019, n. 2", "regolamento.regionale", "2", "2019")[0] == "2019-01-10"
    assert puglia.burp_day("REGOLAMENTO REGIONALE 28gennaio 2003, n.1", "regolamento.regionale", "1", "2003")[0] == "2003-01-28"
    assert puglia.burp_day("ai sensi della legge 7 agosto 1990, n. 241", "legge.regionale", "241", "1990") is None  # the State's


def test_an_act_of_puglia_has_the_day_of_the_burp():
    law = {"key": "legge.regionale.puglia:2016-12-14;38", "date": "2016-12-14", "number": "38", "version": "2021-04-19"}
    entry = {"date": "2016-12-12", "head": "LEGGE REGIONALE 12 dicembre 2016, n. 38", "number": "38"}
    a = puglia.under_burp_day(law, entry)
    assert (a["key"], a["date"], a["source_key"]) == ("legge.regionale.puglia:2016-12-12;38", "2016-12-12", law["key"])
    assert a["date_source"] == "BURP: LEGGE REGIONALE 12 dicembre 2016, n. 38"
    assert puglia.under_burp_day(law, {}) == law
    assert puglia.under_burp_day(law, {**entry, "number": "39"}) == law
    assert puglia.under_burp_day(law, {**entry, "date": "2016-12-14"})["key"] == law["key"]


@pytest.mark.parametrize("page, date, day", [
    ("        Bollettino Ufficiale della Regione Puglia - n. 145 del 19-12-2016\nLEGGE REGIONALE 12 dicembre 2016, n. 38", "2016-12-12", "2016-12-19"),
    ("4       Bollettino Ufficiale della Regione Puglia - 130 suppl. del 16-11-2017\n\nPARTE PRIMA", "2017-11-15", "2017-11-16"),
    ("BolletÝno UfÏciale della Regione Puglia - n. 84 del 17-10-2024     70349\n\nSEZIONE PRIMA", "2024-10-16", "2024-10-17"),  # two letters in one
    ("Bollettino ufficiale della Regione Puglia n. 191 del 23/12/2010\n\nREGOLAMENTO REGIONALE 22 dicembre 2010, n. 19\n"
     "sul Bollettino Ufficiale della Regione Puglia n. 188 del 17/12/2010", "2010-12-22", "2010-12-23"),
    # the link leads to another issue: l.r. 19/2000, l.r. 25/2008 and l.r. 36/2014, which stands in the issue of 8 August
    ("Bollettino Ufficiale della Regione Puglia - n. 106 del 8-9-2000", "2000-11-30", ""), ("Bollettino ufficiale della Regione Puglia n. 130 del 18/09/2014", "2014-08-01", ""),
    ("Bollettino Ufficiale della Regione Puglia - n. 92 del 14-11-2024", "2008-10-09", ""), ("LEGGE REGIONALE 16 ottobre 2024, n. 26", "2024-10-16", "")])
def test_the_day_of_the_issue_that_prints_an_act_of_puglia(page, date, day):
    assert puglia.issue_day(page, date) == day


def test_an_act_of_puglia_is_published_on_the_day_of_its_issue(monkeypatch, tmp_path):
    (tmp_path / "puglia" / "acts").mkdir(parents=True)
    for n in "12":
        (tmp_path / "puglia" / "acts" / f"{n}.html").write_bytes(_puglia_law(_puglia_article("Oggetto", "1. Primo.")).replace(b">17<", f">{n}<".encode()))
    row = {"kind": "Legge", "date": "07/07/2020", "title": "Norme", "version": "07/07/2020"}
    (tmp_path / "puglia" / "index.json").write_text(json.dumps({n: {**row, "number": n} for n in "12"}))
    (tmp_path / "issues.json").write_text('{"1": "2020-07-09"}')
    monkeypatch.setattr(C, "RAW", str(tmp_path))
    monkeypatch.setattr(puglia, "BURP_ISSUES", str(tmp_path / "issues.json"))
    laws, _ = puglia.convert(argparse.Namespace(out=str(tmp_path / "out")))
    assert [(a["number"], a["pub"]) for a in laws] == [("1", "2020-07-09"), ("2", "")]


def _stampa(head, title, body):
    return (f'<html><body><div id="testa_atto_preview"><h1>REGIONE ABRUZZO</h1>{head}<pre>{title}</pre></div>'
            f'<div class="wrapper_pre"><PRE>{body}</PRE></div></body></html>').encode()


def test_gu_text_the_gu_omits_is_marked():
    p = gu_regioni.parse_stampa(_stampa("LEGGE REGIONALE 8 settembre 1988, n. 79", "   Sostegno.\n",
                                        "                (PROVVEDIMENTO NON PRESENTE IN B.D.)\n"))
    assert p["omitted"] == "provvedimento non presente nella banca dati della GU" and not p["articles"]
    p = gu_regioni.parse_stampa(_stampa("LEGGE REGIONALE 15 dicembre 1994, n. 94", "  Bilancio.\n",
                                        "------------\n   (Omissis).\n"))
    assert p["omitted"] == "testo omesso nella GU (Omissis)"
    p = gu_regioni.parse_stampa(_stampa("LEGGE REGIONALE 24 dicembre 2008, n. 34", "  Legge finanziaria 2009.\n",
                                        "       (Pubblicata nel 1\u00b0 Suppl. ord. al Bollettino Ufficiale\n della Regione n. 53)\n(Omissis). \n"))
    assert p["omitted"] == "testo omesso nella GU (Omissis)" and not p["articles"]
    p = gu_regioni.parse_stampa(_stampa("LEGGE REGIONALE 14 luglio 2009, n. 11", "  Testo unico.\n",
                                        "         Parte di provvedimento in formato grafico\n"))
    assert p["omitted"] == "testo solo in immagine nella GU" and not p["articles"]


def test_the_articles_printed_again_after_a_law_are_not_of_it():
    """A law of Lombardia that amends another is followed by the new text of the articles it amends (l.r. 33/1985, art. 2)."""
    body = ("                               Art. 1.\n \n   1. All'art. 20 della legge regionale 26 novembre 1984, n. 59, e'\naggiunto un comma.\n"
            "   La  presente  legge  regionale  e'  pubblicata  nel   bollettino\nufficiale della Regione.\n    Milano, 25 maggio 1989\n"
            "                             GIOVENZANA\n"
            "   (Approvata dal consiglio regionale nella seduta del 6 aprile 1989\ne vistata dal Commissario del Governo).\n"
            "                              ---------\n"
            "   Si riporta ai sensi e per gli effetti dell'art. 2, terzo comma,\ndella legge regionale 23 aprile 1985, n. 33, il nuovo testo.\n"
            "                               Art. 20.\n                          Statuto consortile\n \n   1. I consorzi sono retti da uno statuto.\n")
    p = gu_regioni.parse_stampa(_stampa("LEGGE REGIONALE 25 maggio 1989, n. 18", "  Modifiche.\n", body))
    assert [a["d"][0] for a in p["articles"]] == [1]
    for note in ("FORMIGONI Approvata con deliberazione del consiglio regionale n.\nVIII/275 del 5 dicembre 2006.",
                 "(Approvato con deliberazione della giunta regionale n. VII/19129 del\n25 ottobre 2004)."):
        later = body.replace("(Approvata dal consiglio regionale nella seduta del 6 aprile 1989\ne vistata dal Commissario del Governo).", note)
        p = gu_regioni.parse_stampa(_stampa("LEGGE REGIONALE 14 dicembre 2006, n. 28", "  Modifiche.\n", later))
        assert note in later and [a["d"][0] for a in p["articles"]] == [1]
    # nor do those of an article that names an act approved so
    p = gu_regioni.parse_stampa(_stampa("LEGGE REGIONALE 14 dicembre 2006, n. 28", "  Modifiche.\n", body.split("   La  presente")[0] +
                                        "   2. Il piano e' approvato con deliberazione della giunta regionale n. 5.\n"
                                        "                               Art. 2.\n \n   1. Testo.\n"))
    assert [a["d"][0] for a in p["articles"]] == [1, 2]
    # the new text has its own heading where the note does not come first, and it can stand under "Allegato"
    for words in ("   Nuovo testo dell'art. 20 della legge regionale 26 novembre 1984,\nn. 59.\n",
                  "                              Allegato\n   Si riporta il testo risultante dalle modifiche apportate NUOVO\nTESTO DELL'ARTICOLO 20.\n"):
        p = gu_regioni.parse_stampa(_stampa("LEGGE REGIONALE 14 novembre 2008, n. 29", "  Modifiche.\n", body.split("   (Approvata")[0] + words +
                                            "                               Art. 20.\n                          Statuto\n \n   1. Testo.\n"))
        assert [a["d"][0] for a in p["articles"]] == [1] and len(p["parts"]) == 1
    # the words at the head of a law do not end it
    p = gu_regioni.parse_stampa(_stampa("LEGGE REGIONALE 25 maggio 1989, n. 18", "  Modifiche.\n",
                                        "   Approvata dal consiglio regionale nella seduta del 6 aprile 1989.\n                               Art. 1.\n \n   1. Testo.\n"))
    assert [a["d"][0] for a in p["articles"]] == [1]


def test_an_act_that_the_gu_files_under_another_region_is_of_the_one_that_made_it():
    acts = [{"emettitore": "REGIONE VENETO", "code": "095R0667"}, {"emettitore": "REGIONE LOMBARDIA", "code": "088R0020"},
            {"emettitore": "REGIONE ABRUZZO", "code": "095R1109"}]
    assert [a["code"] for a in gu_regioni.filed(acts, "lombardia")] == ["095R0667", "088R0020"]
    assert [a["code"] for a in gu_regioni.filed(acts, "abruzzo")] == ["095R1109"]  # reported as not taken


def test_gu_head_kinds_and_codes():
    m = gu_regioni._HEAD.match("DECRETO DEL PRESIDENTE DELLA GIUNTA REGIONALE 29 aprile 2014 , n. 3")
    k = " ".join(m.group(1).split())
    assert gu_regioni.KINDS[k] == "decreto"
    assert gu_regioni.decree_kind("abruzzo", k, "Linee Guida per il concorso alla spesa") == "regolamento.regionale"
    assert gu_regioni.decree_kind("valle.d.aosta", k, "Abrogazione della legge regionale 12 novembre 1990") == "decreto.presidente.regione"
    p = "DECRETO DEL PRESIDENTE DELLA PROVINCIA"
    assert gu_regioni.decree_kind("provincia.bolzano", p, "Regolamento di esecuzione") == "regolamento.provinciale"
    assert not gu_regioni._belongs("provincia.bolzano", "LEGGE REGIONALE") and gu_regioni._belongs("provincia.bolzano", p)
    assert not gu_regioni._belongs("friuli.venezia.giulia", "LEGGE PROVINCIALE")
    m = gu_regioni._HEAD.match("Modifiche ed integrazioni alle LL.RR. 22 gennaio 1992, n. 4 (Riordino)")
    assert gu_regioni.KINDS.get(" ".join(m.group(1).upper().split())) is None  # a cited law, not the act's head
    assert gu_regioni._GU_CODE.sub("", "Sostegno al Centro Studi Celestiniani. (088R1145)") == "Sostegno al Centro Studi Celestiniani."
    for code in ("0008R128", "09R0560B", "01R0072A"):  # r.r. Lazio 6/2006 and 1/2009, l.r. Molise 46/2000
        assert gu_regioni._GU_CODE.sub("", f"Centri commerciali naturali. ({code})") == "Centri commerciali naturali."


def test_gu_heading_stops_at_comma_one_and_is_unspaced():
    t = ("                               Art. 1.\n"
         "                          F i n a l i t a'\n"
         "    1.  Al  fine  di  garantire la qualita' dello sviluppo sociale ed\n"
         "economico  della  comunita'.\n"
         "    2. L'azione regionale.\n"
         "                               Art. 2.\n"
         "                     Disposizioni  generali\n"
         "                       della legge\n"
         "    La Regione provvede.\n")
    _, arts = C.articles_from_blocks(gu_regioni.reflow(t), heading_cls=("heading",))
    assert [a["h"] for a in arts] == ["Finalita'", "Disposizioni generali della legge"]
    assert [c["n"] for c in arts[0]["c"]] == ["1.", "2."]
    assert arts[0]["c"][0]["t"].startswith("Al fine di garantire")
    assert arts[1]["c"][0]["t"] == "La Regione provvede."


def test_decree_gives_way_to_the_regolamento_it_issues():
    dec = C.text_part(B("Decreta:", "E' approvato il «Regolamento per le strade», nel testo allegato."))
    reg = [C.article("1", "Art. 1.", "Finalita'", B("1. Uno.")), C.article("2", "Art. 2.", "", B("1. Due."))]
    law = {"kind": "regolamento.regionale", "status_note": "", "parts": [
        {"name": "", "articles": [dec]}, {"name": "Allegato", "articles": reg}]}
    gu_regioni._decree_text(law)
    assert [p["name"] for p in law["parts"]] == ["", "Decreto di emanazione"]
    assert [a["n"] for a in law["parts"][0]["articles"]] == ["Art. 1.", "Art. 2."]
    alone = {"kind": "regolamento.regionale", "status_note": "", "parts": [{"name": "", "articles": [
        C.text_part(B("Decreta:", "E' approvato il regolamento, nel testo allegato al presente provvedimento."))]}]}
    gu_regioni._decree_text(alone)
    assert alone["text_missing"].startswith("la GU riporta solo il decreto")
