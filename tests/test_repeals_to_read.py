"""tools/regions/repeals_to_read.py: the published faults on a repeal whose own words speak of an event or leave something standing,
in the source's note or in the act that repeals, and that no reading of data/region-repeal-reviews.json covers."""
import gzip
import json
import os
import re
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "regions"))

import repeals_to_read as T  # noqa: E402

TRENTO = "legge.provinciale.provincia.trento:"
LAZIO = "legge.regionale.lazio:"
SARDEGNA = "legge.regionale.sardegna:"


# --- the words of an event and of an exception ---

@pytest.mark.parametrize("t", [
    # l.r. Toscana 32/2002, art. 33
    "Dalla data di entrata in vigore del regolamento di cui all' articolo 32, sono abrogate le seguenti disposizioni e leggi:",
    # l.p. Trento 4/2002, art. 12
    "Decorsi centottanta giorni dall’entrata in vigore della deliberazione di cui all’articolo 8, comma 1, sono abrogate le seguenti disposizioni:",
    # l.p. Trento 4/2003, art. 62
    "Sono abrogate, dalla data di cui all'articolo 64, comma 1, le seguenti disposizioni:",
    # l.r. Emilia-Romagna 25/2019, art. 3
    "Alla data di entrata in vigore dell'ultima legge regionale di ratifica di cui all’articolo 2, è abrogata la legge regionale 7 marzo 1995, n. 11",
    # l.r. Liguria 9/2017, art. 20, and 9/2000, art. 26
    "A seguito dell’approvazione dei provvedimenti di cui all’articolo 3, comma 1, lettera a), sono abrogate le seguenti disposizioni:",
    "L'abrogazione delle norme ha effetto a partire dai trasferimenti delle risorse finanziarie per far fronte ai nuovi compiti",
    # l.r. Sardegna 18/2006, art. 11, and 21/2005, art. 47
    "L’abrogazione delle disposizioni di cui al comma 1 decorre dalla data di approvazione dei relativi atti di programmazione",
    "Sono abrogati: c) la legge regionale 27 agosto 1982, n. 16 a decorrere dall’attuazione del comma 3 dell’articolo 44;",
    # l.r. Lazio 7/2014, art. 2, and 45/1998, art. 22
    "Dalla data di ultimazione dell’attività di liquidazione del consorzio di cui al comma 22, il medesimo consorzio è estinto e la l.r. 14/1989 è abrogata.",
    "sono abrogate con effetto dalla data di adozione della deliberazione della Giunta regionale di cui all'articolo 19, comma 1.",
    # l.r. Sardegna 20/2005, art. 48; l.r. Liguria 6/2011, art. 2
    "l'articolo 25 della legge regionale n. 33 del 1988 è abrogato a far data dalla costituzione dell’Agenzia regionale per il lavoro",
    # the note of l.r. Sardegna 26/1975; l.r. Lazio 13/2007, art. 59; an item of l.r. Umbria 13/2023, art. 28
    "Legge abrogata, a decorrere dal novantesimo giorno successivo alla pubblicazione del Piano di riordino degli ambiti territoriali ottimali",
    "L’abrogazione delle disposizioni elencate al comma l decorre dalla data di entrata in vigore dei regolamenti stessi.",
    "la legge regionale 22 dicembre 2005, n. 30, con effetto dalla data di entrata in vigore delle norme regolamentari di cui all'articolo 24.",
    # l.r. Sardegna 6/2008, art. 47; l.r. Puglia 13/1993, art. 2, whose text has lost its apostrophes
    "L’articolo 11, comma 7, è abrogato dalla data di pubblicazione, a cura dell’Assessorato, nel Bollettino ufficiale della Regione dell’avviso",
    "Sono abrogati, alla data delleffettivo trasferimento alle unità sanitarie locali delle funzioni richiamate nel presente articolo:",
    "è abrogata a decorrere dallentrata in vigore del regolamento",
    # the notes of l.r. Marche 29/1985 and Sardegna 20/1992, and that of l.r. Emilia-Romagna 48/1977, which ends there
    "Abrogato dall'art. 23, l.r. 25 maggio 1999, n. 13, con la decorrenza di cui all'art. 18 della medesima l.r. 13/1999.",
    "Comma abrogato dall'art. 47, comma 4, L.R. 23 maggio 2008, n. 6, con la decorrenza ivi indicata.",
    "(Legge abrogata da art. 4 L.R. 1 febbraio 2000 n. 3 a far data",
    "Con la costituzione della società di cui all'articolo 1 sono abrogate le seguenti disposizioni regionali:",
])
def test_a_repeal_that_starts_from_an_event_is_to_be_read(t):
    assert T.open_words(t)


@pytest.mark.parametrize("t", [
    "Sono abrogate: a) la legge regionale 27 marzo 1980, n. 20 (Interventi a favore delle persone non autosufficienti);",
    "A decorrere dalla data di entrata in vigore della presente legge sono abrogate le seguenti disposizioni:",
    "Dalla data di entrata in vigore di questa legge è abrogata la legge provinciale 25 luglio 1973, n. 16.",
    "Dal 1 luglio 2018 sono abrogate le seguenti disposizioni:",
    "Con effetto dal 1° gennaio 2010 è abrogata la legge provinciale 25 luglio 1973, n. 16.",
    "Legge abrogata dall'art. 27, L.R. 7 novembre 2012, n. 21, a decorrere dal giorno successivo a quello della sua pubblicazione",
    "abrogata dall'art. 68, L.R. 24 dicembre 1998, n. 36, a decorrere dalla sua entrata in vigore.",
    # the notes of l.r. Lazio 42/1974, Sardegna 8/1964, Liguria 5/1983, Campania 15/1989 and 17/1991, Toscana 59/1980
    "Legge abrogata a decorrere dalla data del 1 ottobre 2002 per il personale regionale in servizio presso la Giunta regionale e dalla data del 15 marzo "
    "2003 per il personale regionale in servizio presso il Consiglio regionale",
    "Legge abrogata dall'art. 15, comma 1, legge regionale 14 settembre 1993, n. 40, a decorrere dall'8 ottobre 1993.",
    "(Abrogata dall' art. 20 della L.R. 9 settembre 1998, n. 31 , a far data dall'1 gennaio 1999).",
    "è stata abrogata dal regolamento approvato il 19 febbraio 2013 con decorrenza dal novantesimo giorno successivo a quello della pubblicazione.",
    "è stata abrogata per effetto dall'articolo 60, comma 1, lettera a), della Legge Regionale 23 ottobre 2007, n. 11",
    "Abrogata dalla data di entrata in vigore del Dpgr 9 febbraio 2007, n. 6/R, in base alle disposizioni dell'art. 203 della l.r. 3 gennaio 2005, n. 1.",
    # l.r. Calabria 62/2023, art. 4; l.r. Sardegna 25/2024, art. 10
    "Dall’attuazione della presente legge non derivano nuovi o maggiori oneri. Dalla data di entrata in vigore del presente articolo sono abrogate:",
    "A decorrere dall'anno 2025, sono abrogati: b) il comma 3 dell'articolo 4;",
    # l.r. Campania 27/2012, art. 4
    "La lettera b) del comma 14 dell'articolo 52 della legge regionale 1/2012 è abrogata e rivive la lettera l) del comma 2 dell'articolo 3 della legge "
    "regionale 2/2011 dalla data dell'entrata in vigore della legge medesima.",
    # an event that is not the one of the repeal: the note of l.r. Marche 13/2003
    "Abrogata dall'art. 49, l.r. 8 agosto 2022, n. 19. A decorrere dalla costituzione delle Aziende sanitarie territoriali, i riferimenti all'Azienda "
    "sanitaria unica regionale si intendono fatti alle aziende.",
    # what follows the repeal, and is no condition of it: l.r. Marche 9/2002, art. 20; l.p. Trento 16/2012, art. 23
    "Alla copertura si provvede con le somme che si rendono disponibili a seguito dell'abrogazione delle leggi regionali 38/1990 e 60/1995",
    "minori spese derivanti dall'abrogazione degli articoli 1 e 2, comma 1, della legge provinciale n. 10 del 1980",
    # l.r. Emilia-Romagna 13/2015, art. 77
    "sono abrogati. Tali disposizioni continuano ad applicarsi fino alla data di effettiva decorrenza di esercizio delle funzioni dell'Agenzia",
    # l.r. Marche 4/2010, art. 25, in the note
    "Abrogata dall'art. 27, l.r. 9 febbraio 2010, n. 4. Ai sensi dell'art. 25, l.r. 4/2010, fino alla data di esecutività del piano di cui all'art. 7 "
    "della medesima l.r. 4/2010, continuano ad applicarsi la presente legge e i relativi provvedimenti attuativi.",
])
def test_a_repeal_at_once_or_from_a_day_or_with_a_transitional_rule_is_not(t):
    assert T.open_words(t) == ""


@pytest.mark.parametrize("t", [
    # l.r. Toscana 41/2005, art. 65; l.r. Puglia 33/2017, art. 9; l.r. Trento 14/2020, in a note
    "c) legge regionale 3 ottobre 1997, n. 72, ad esclusione dell'articolo 21; è abrogata",
    "Sono abrogate, a eccezione delle disposizioni riguardanti la difesa passiva, le seguenti norme:",
    "Legge abrogata dall'art. 27 della l.p. 19 dicembre 2001, n. 10, fatta eccezione per l'art. 18",
    "ha abrogato questa legge eccettuando dall'abrogazione, però, gli articoli 57, da 81 a 91",
    "sono abrogate le leggi regionali 18 marzo 1996, n. 10 e 1 luglio 1996, n. 25 limitatamente agli articoli 2, 3 e 4",
    # l.p. Trento 4/2016, art. 42, and the note of l.p. Trento 27/1988
    "legge provinciale 16 luglio 1990, n. 21, esclusi gli articoli 7 ter e 18 ter;",
    "Questa legge è stata abrogata dall'art. 38 della l.p. 13 dicembre 1999, n. 6; il solo art. 13 è stato escluso dall'abrogazione.",
    # l.p. Trento 16/1993, art. 3, and l.r. Piemonte 18/1984, art. 33
    "la legge provinciale 17 ottobre 1978, n. 43, ad eccezione del primo comma dell'articolo 25",
    "sono abrogate le norme istitutive di organi consultivi, limitatamente alle competenze ai medesimi attribuite in materia di opere pubbliche",
    # l.r. Piemonte 32/2023, art. 63: an exception that points to the law that is repealed
    "Sono abrogati: m) la legge regionale 22 dicembre 2008, n. 34, fatto salvo quanto previsto dall'articolo 8, commi 2 e 3 della medesima legge regionale e quanto "
    "previsto dall'articolo 62, commi 4, 6, 7 e 9 della presente legge;",
    # l.r. Calabria 11/1987, art. 32, and the note of the law that it repeals; l.r. Piemonte 24/2001, art. 15
    "Sono abrogate le disposizioni di cui alla legge regionale 3 settembre 1984, n. 27 non espressamente richiamate dalla presente legge;",
    "Legge abrogata parzialmente dall’art. 32 della L.R. n. 11/1987; Vedi anche LL.RR. n. 5/1991 e n. 8/1996",
    "Sono abrogate, salvo per quanto espressamente richiamato dalla presente legge, le leggi regionali: b) 1 marzo 1995, n. 27.",
])
def test_a_repeal_that_leaves_something_out_is_to_be_read(t):
    assert T.open_words(t)


@pytest.mark.parametrize("t", [
    # l.r. Lazio 29/1997, art. 39, comma 8: the references of the laws on protected areas keep their law
    "In attesa dell'adeguamento delle vigenti leggi regionali istitutive di aree naturali protette alle norme previste dalla presente legge, sono "
    "fatte salve le disposizioni contenute nella l.r. 46/1977, espressamente richiamate nelle leggi stesse.",
    # l.r. Marche 19/2023, art. 33, comma 29
    "continuano ad applicarsi le disposizioni della l.r. 34/1992 richiamate dalla l.r. 25/2017, pur se abrogate da questa legge.",
    # l.r. Piemonte 23/2008, art. 39, comma 2
    "Sono fatti salvi gli effetti giuridici conseguenti all'applicazione di leggi regionali che, a vario titolo, rinviano alle disposizioni dell'abrogata l.r. 51/1997 .",
    # l.r. Calabria 38/2011, art. 4: a closed group, with no last day
    "Le disposizioni di cui all'articolo 8 della legge regionale 14 febbraio 1996, n. 3, continuano a trovare applicazione in favore di tutti coloro che "
    "hanno versato e versano i relativi contributi",
    # l.r. Toscana 1/2009, art. 74; l.r. Emilia-Romagna 2/2015, art. 153
    "Restano in vigore le seguenti leggi e disposizioni: b) articolo 29 della legge regionale 5 agosto 2003, n. 44",
    "è abrogata. Resta salva la sua applicazione ai dipendenti che abbiano maturato, prima dell'entrata in vigore della presente legge, il requisito",
    # l.r. Liguria 16/1986, art. 12; l.r. Puglia 22/1990, artt. 47 and 30; l.r. Sardegna 27/2011
    "Le disposizioni contenute nella legge regionale 11 giugno 1984, n. 30 conservano la loro efficacia in quanto compatibili con la presente legge.",
    "Restano confermate, ove non modificate o sostituite dalla presente legge, le disposizioni della legge regionale 9 maggio 1984, n. 26",
    "La negoziazione decentrata resta disciplinata dalle disposizioni di cui al capo V della L.R. n. 13/1988, con le integrazioni di cui ai commi che seguono.",
    "Gli organi di amministrazione e la gestione del fondo sono disciplinati dagli articoli 14, 15, 16, 17, 18, 19, 20, 21 e 22 della legge regionale n. 15 "
    "del 1965, in quanto compatibili con la presente legge.",
    # l.r. Lazio 22/2019, art. 107; l.r. Toscana 30/2015, art. 41
    "Ferme restando le disposizioni normative contenute nella disciplina transitoria di cui alla sezione I del presente capo, sono o restano abrogate:",
    "Ferma restando la disciplina speciale prevista dalla legge regionale 11 agosto 1997, n. 65, al personale dell’ente parco si applica lo stato giuridico",
])
def test_a_law_that_goes_on_applying_with_no_last_day_is_to_be_read(t):
    assert T.open_words(t)


@pytest.mark.parametrize("t", [
    "Sono fatti salvi gli effetti prodotti dalle disposizioni abrogate.",
    "Restano salvi i rapporti giuridici sorti in base alla legge regionale 14 febbraio 1996, n. 3.",
    "è abrogata. I procedimenti in corso alla data di entrata in vigore della presente legge continuano ad essere disciplinati dalla legge regionale 14 "
    "febbraio 1996, n. 3 fino alla loro conclusione.",
    "Fino all'approvazione del piano restano in vigore le disposizioni della legge regionale 14 febbraio 1996, n. 3.",
    # a pointer: the place it names is read when it names the law
    "Fatto salvo quanto previsto all'articolo 39, comma 8, è abrogata la l.r. 46/1977.",
    # l.r. Sardegna 31/1998, art. 70, and words that only look like an exception
    "integrano la disciplina del rapporto di lavoro nella parte non abrogata esplicitamente o implicitamente dalla presente legge.",
    "è abrogata la legge regionale 21 agosto 1986, n. 44, per i danni delle gelate eccezionali del 1985",
    # the notes of l.r. Marche 14/1974 and Sardegna 15/1950: cases of the past
    "Ai sensi del citato art. 1, l.r. 10/2001, le disposizioni abrogate continuano ad applicarsi ai rapporti sorti in base alle disposizioni medesime, "
    "nel periodo della loro vigenza, al fine della completa esecuzione dei procedimenti di entrata e di spesa.",
    "Le disposizioni abrogate con la suddetta legge continuano ad applicarsi per la disciplina dei rapporti sorti nel periodo della loro vigenza",
    # l.r. Marche 18/1995, art. 9; l.r. Toscana 32/2002, art. 33; l.r. Liguria 3/2013, art. 4
    "Alle violazioni in materia di tasse sulle concessioni regionali anteriori alla data di entrata in vigore della presente legge continuano ad applicarsi "
    "le disposizioni della L.R. 15 aprile 1980, n. 20.",
    "Sono fatte salve tutte le obbligazioni assunte sulla base delle norme abrogate.",
    "La realizzazione degli impianti è ammessa in tutte le zone, fatto salvo il rispetto delle limitazioni previste nella vigente disciplina.",
    # l.p. Trento 18/2015; l.r. Umbria 1/2018, art. 49
    "Fino al 31 dicembre 2017 le istituzioni scolastiche e formative provinciali continuano ad applicare il testo previgente della legge provinciale di "
    "contabilità 1979.",
    "Le disposizioni di cui all'articolo 50, comma 1, ancorché abrogate, continuano ad applicarsi, fino alla loro conclusione, ai procedimenti "
    "amministrativi non conclusi all'entrata in vigore della presente legge.",
    # l.p. Trento 2/2016, art. 72, 2/1992, art. 45, and 9/2024, art. 28
    "Le disposizioni abrogate dal comma 1 continuano ad applicarsi finché non trovano applicazione le disposizioni di questa legge.",
    "Alle domande di intervento presentate precedentemente all'entrata in vigore della presente legge ai sensi dell'articolo 35 della legge provinciale 29 "
    "agosto 1977, n. 19 continuano ad applicarsi le disposizioni previste dalla medesima legge.",
    "Alle istanze di visto di corrispondenza presentate prima della data di entrata in vigore di questa legge continua ad applicarsi l'articolo 13 della "
    "legge provinciale sulla ricettività turistica 2002, ancorché abrogato.",
    # an exception to a rule, not to the repeal: l.r. Sardegna 3/2009, art. 1; the note of l.r. Marche 41/1994
    "L'articolo 5 è abrogato. L'aliquota si applica limitatamente al valore della produzione netta generata nel territorio della Regione.",
    "Abrogata dall'art. 21. Le disposizioni della predetta legge si applicano dall’anno 2013, ad eccezione di quanto previsto ai commi 2 e 3.",
    # l.p. Trento 3/1996, art. 6; l.r. Umbria 22/2012, art. 2: what is not named is repealed too
    "Sono abrogate le altre disposizioni di leggi provinciali, ancorché non richiamate dal comma 1, comunque contrarie o incompatibili con questa legge.",
    "Restano fermi gli effetti di abrogazioni implicite di disposizioni regionali, non comprese negli allegati A e B alla presente legge.",
])
def test_past_effects_pending_cases_and_a_last_day_are_no_exception(t):
    assert T.open_words(t) == ""


# --- which words of a comma are on the law ---

LIST = ("Sono abrogate, dalla data di cui all'articolo 64, comma 1, le seguenti disposizioni: a) legge provinciale 15 dicembre 1972, n. 28 (Provvedimenti "
        "per promuovere e potenziare gli impianti delle cooperative agricole); c) articolo 20 della legge provinciale 10 aprile 1980, n. 8; d) legge "
        "provinciale 31 agosto 1981, n. 17 (Interventi organici in materia di agricoltura, a esclusione della pesca), a eccezione dell'articolo 50; e) "
        "articoli 10, 11 e 12 della legge provinciale 25 gennaio 1982, n. 3. L'articolo 5 della legge provinciale 27/1990 resta in vigore. Le abrogazioni "
        "non si applicano alla pesca.")  # l.p. Trento 4/2003, art. 62, cut, with two sentences more


def test_of_a_list_the_words_that_lead_to_it_the_item_and_the_sentences_that_name_no_act_are_on_the_law():
    said = T.said_of(LIST, TRENTO + "1981-08-31;17")
    assert said.startswith("Sono abrogate, dalla data di cui all'articolo 64, comma 1, le seguenti disposizioni")
    assert "a eccezione dell'articolo 50" in said and "Le abrogazioni non si applicano alla pesca" in said
    assert "1972" not in said and "resta in vigore" not in said
    other = T.said_of(LIST, TRENTO + "1972-12-15;28")
    assert "15 dicembre 1972, n. 28" in other and "eccezione" not in other


def test_a_title_in_brackets_is_left_out_and_an_exception_in_brackets_is_not():
    assert "pesca" not in T.said_of(LIST.split(" Le abrogazioni")[0], TRENTO + "1981-08-31;17")
    t = "Sono abrogate: a) la l.r. 32/1977 (Norme sulle gelate); b) la l.r. 11/1988 (ad eccezione dell'articolo 15);"
    assert "ad eccezione dell'articolo 15" in T.said_of(t, "legge.regionale.puglia:1988-03-11;11")
    assert "gelate" not in T.said_of(t, "legge.regionale.puglia:1977-10-24;32")


@pytest.mark.parametrize("t", [
    # l.r. Umbria 30/1999, art. 2: a title; l.r. Puglia 52/2019, art. 15, and Lazio 20/2024, art. 74: words put into the law, or taken out of it
    'q) l.r. 8 aprile 1980, n. 27, recante: " Disposizioni per il servizio in Valnerina, a eccezione delle norme sugli eventi del 1979";',
    "e) l’articolo 16 della l.r. 27/1980 è abrogato; g) dopo le parole: “fatta eccezione” sono aggiunte le seguenti: “per l'articolo 8 bis.”;",
    "Alla l.r. 27/1980: b) le parole: «con esclusione delle disposizioni dell’articolo 8», sono soppresse; 2) il comma 2 è abrogato.",
])
def test_words_in_quotes_are_a_title_or_the_text_of_an_amendment(t):
    assert T.open_words(T.said_of(t, "legge.regionale.umbria:1980-04-08;27")) == ""


@pytest.mark.parametrize("t, target", [
    # l.r. Emilia-Romagna 43/2001, art. 65, and 13/2026, art. 75, cut: an item may hold a colon
    ('Sono abrogate le seguenti leggi regionali:\n2) legge regionale 18 agosto 1984, n. 44 recante: "Norme per l\'istituzione";\n4) legge regionale 28 '
     'ottobre 1987, n. 30 recante: "Disciplina del rapporto di impiego regionale", fatto salvo l\'articolo 24;', "legge.regionale.emilia.romagna:1984-08-18;44"),
    ("Dal 1° gennaio 2027 sono abrogati:\na)\ngli articoli 208 , 209 e 216 della legge regionale 21 aprile 1999, n. 3 (Riforma del sistema regionale);\ne)\n"
     "la legge regionale n. 20 del 2014 , a eccezione degli articoli 9 e 17 che restano in vigore, e il titolo della legge è sostituito dal seguente: "
     "“Partecipazione della Regione Emilia-Romagna” ;", "legge.regionale.emilia.romagna:1999-04-21;3"),
])
def test_an_item_with_a_colon_does_not_lead_to_the_other_items(t, target):
    said = T.said_of(t, target)
    assert T.open_words(said) == "" and "abrogat" in said and T.names(said, target)


def test_an_exception_in_one_line_of_an_annex_is_not_on_the_law_of_the_next_line():
    # l.p. Trento 27/2010, annex A
    t = ("9. legge provinciale 26 novembre 1976, n. 39 Provvedimenti per la ristrutturazione dell'agricoltura trentina\n10. legge provinciale 31 gennaio 1977, "
         "n. 11, tranne l'articolo 1 Nuovi interventi a sostegno dell'economia\n11. articolo 33 della legge provinciale 5 novembre 1977, n. 31 Norme "
         "concernenti il personale")
    assert [bool(T.open_words(T.said_of(t, TRENTO + k))) for k in ("1976-11-26;39", "1977-01-31;11", "1977-11-05;31")] == [False, True, False]


@pytest.mark.parametrize("t", [
    "Sono abrogate la l.r. n. 3 del 1996 e le leggi 5/1990", "E' abrogata la legge regionale 14 febbraio 1996, n. 3",
    "sono abrogate le leggi regionali 5/1990 e 3/1996", "è abrogata la l.r. 14.2.1996, n. 3", "è abrogata la l.r. 3/96", "è abrogata la l.r. 14-02-1996 n. 3",
    "è abrogata la legge regionale n. 3 del 14 febbraio 1996", "è abrogata la legge regionale 14 febbraio, n. 3, dell'anno 1996",
])
def test_the_law_is_found_however_the_comma_writes_its_number(t):
    assert T.names(t, "legge.regionale.calabria:1996-02-14;3")


def test_another_law_with_the_same_number_or_year_is_not_the_law():
    assert not T.names("la legge regionale 14 febbraio 1996, n. 13 e la l.r. 3/1997, articolo 1996", "legge.regionale.calabria:1996-02-14;3")


# --- the commi of the repealing act that are read ---

def act(key: str, *articles) -> dict:
    """A law of the model with its articles: (id, [(id of the comma, text), ...])."""
    number = lambda e: [int(re.search(r"\d+", e)[0]), 0, 0, 0] if re.search(r"\d", e) else None  # noqa: E731
    return {"key": key, "parts": [{"articles": [{"e": e, "n": e.replace("_", ". ").capitalize(), "d": number(e),
                                                 "c": [{"e": c, "n": c[-1] + ".", "t": t} for c, t in commi]} for e, commi in articles]}]}


def places(found) -> list:
    return [(p["art_e"], p["comma_e"]) for p in found]


def row(art: str, comma: str, article=None, why="repealing comma") -> tuple:
    """A reference to the law, as the references file gives it: where it stands, the article it names and why it is no fault."""
    return (art, comma), article, why


def test_the_comma_that_repeals_is_read_and_those_of_its_article_that_speak_of_the_repeals():
    # l.r. Sardegna 18/2006, art. 11
    a = act(SARDEGNA + "2006-12-06;18",
            ("art_10", [("com_1", "Le abrogazioni di altre leggi restano ferme dalla data di approvazione del piano.")]),
            ("art_11", [("com_1", "sono abrogate le seguenti disposizioni: e) articolo 50 della legge regionale 7 aprile 1995, n. 6;"),
                        ("com_2", "L’abrogazione delle disposizioni di cui al comma 1 decorre dalla data di approvazione dei relativi atti di programmazione."),
                        ("com_3", "La Giunta approva il piano."),
                        ("com_4", "Dall'approvazione del piano è abrogato l'articolo 7 della legge regionale 5 maggio 1965, n. 15.")]))
    found = T.commi_on(a, SARDEGNA + "1995-04-07;6", (50, 0), [row("art_11", "com_1", (50, 0))])
    assert places(found) == [("art_11", "com_1"), ("art_11", "com_2")]
    assert [bool(p["words"]) for p in found] == [False, True]


def test_a_repeal_that_an_annex_lists_is_read_with_the_comma_that_names_the_annex():
    # l.r. Calabria 28/2011, art. 33 and annex B
    a = act("legge.regionale.calabria:2011-08-10;28",
            ("art_33", [("com_1", "Sono abrogate, dall'approvazione del regolamento, le leggi elencate nell'allegato B.")]),
            ("art_34", [("com_1", "Si applica la legge regionale 14 febbraio 1996, n. 3, tranne l'articolo 5.")]),
            ("all_B", [("com_1", "legge regionale 14 febbraio 1996, n. 3, tranne l'articolo 5")]))
    rows = [row("all_B", "com_1", why="repeal list annex"), row("art_34", "com_1", why="")]
    found = T.commi_on(a, "legge.regionale.calabria:1996-02-14;3", None, rows)
    assert places(found) == [("art_33", "com_1"), ("all_B", "com_1")] and all(p["words"] for p in found)


def test_a_list_with_an_item_in_each_comma_is_read_with_the_words_that_lead_to_it():
    a = act(TRENTO + "2003-03-28;4", ("art_62", [("c1", "Dall'approvazione del piano sono abrogate le seguenti disposizioni:"),
                                                 ("c2", "a) legge provinciale 6 dicembre 1974, n. 44;"), ("c3", "b) legge provinciale 25 gennaio 1982, n. 3;")]))
    found = T.commi_on(a, TRENTO + "1974-12-06;44", None, [row("art_62", "c2", why="list under a repealing lead-in")])
    assert places(found) == [("art_62", "c1"), ("art_62", "c2")] and [bool(p["words"]) for p in found] == [True, False]


def test_a_comma_on_the_repeal_may_name_an_act_that_it_does_not_repeal():
    # l.r. Liguria 9/2000, art. 26
    a = act("legge.regionale.liguria:2000-02-17;9",
            ("art26", [("cla1", "Sono abrogate la legge regionale 21 ottobre 1996, n. 45 e la legge regionale 28 gennaio 1997, n. 6."),
                       ("cla2", "L'abrogazione delle norme ha effetto a partire dai trasferimenti delle risorse finanziarie per far fronte ai nuovi compiti "
                                "assegnati alla Regione dall'articolo 108 del D.Lgs. 112/1998")]))
    found = T.commi_on(a, "legge.regionale.liguria:1997-01-28;6", None, [row("art26", "cla1")])
    assert places(found) == [("art26", "cla1"), ("art26", "cla2")] and [bool(p["words"]) for p in found] == [False, True]


def test_a_clause_that_the_references_do_not_show_is_found_by_the_number_of_the_law():
    # l.r. Piemonte 33/2001, art. 18: the references of the act to the law are those of its amending commi
    a = act("legge.regionale.piemonte:2001-11-26;33",
            ("art15", [("com2", "Al comma 1 dell'articolo 3 della l.r. 50/1992 le parole sono sostituite; è abrogata la lettera b).")]),
            ("art18", [("com1", "Sono abrogati gli articoli 2 e 3 della legge regionale 20 dicembre 1994, n. 41."),
                       ("com2", "Sono abrogate a decorrere dall'entrata in vigore dei relativi provvedimenti amministrativi, le seguenti norme:\na)\narticolo 4, "
                                "articolo 5, commi 2, 3, 4, 5 e articolo 6 della legge regionale 23 novembre 1992, n. 50 ;")]))
    target = "legge.regionale.piemonte:1992-11-23;50"
    found = T.commi_on(a, target, (4, 0), [row("art15", "com2", (3, 0), "amending comma")])
    assert ("art18", "com2") in places(found) and ("art18", "com1") not in places(found)
    assert places(T.commi_on(a, target, (4, 0), [])) == places(found)


def test_a_comma_that_keeps_the_law_is_read_wherever_it_stands_in_the_repealing_act():
    # l.r. Lazio 29/1997, artt. 32, 39 and 47
    a = act(LAZIO + "1997-10-06;29",
            ("art_32", [("com_1", "Le modalità di cui all'articolo 5 della l.r. 46/1977 si applicano alle sanzioni.")]),
            ("art_39", [("com_8", "sono fatte salve le disposizioni contenute nella l.r. 46/1977, espressamente richiamate nelle leggi stesse.")]),
            ("art_47", [("com_1", "Sono abrogati: a) la l.r. 46/1977; b) la l.r. 7/1988, ad eccezione dell'articolo 2.")]))
    rows = [row("art_32", "com_1", (5, 0), ""), row("art_39", "com_8", why="saving clause"), row("art_47", "com_1")]
    found = T.commi_on(a, LAZIO + "1977-11-28;46", None, rows)
    assert places(found) == [("art_39", "com_8"), ("art_47", "com_1")] and [bool(p["words"]) for p in found] == [True, False]


def test_of_a_comma_that_keeps_the_law_for_a_time_no_other_words_count():
    # l.r. Emilia-Romagna 24/2017, artt. 76 and 79
    a = act("legge.regionale.emilia.romagna:2017-12-21;24",
            ("art76", [("com2", "Le previsioni dei PTCP approvati ai sensi della legge regionale n. 20 del 2000 conservano efficacia fino all'entrata in vigore "
                                "del PTM e dei PTAV, limitatamente ai contenuti attribuiti dalla presente legge ai piani territoriali generali.")]),
            ("art79", [("com1", "Sono abrogate le seguenti disposizioni: b) la legge regionale 24 marzo 2000, n. 20;")]))
    found = T.commi_on(a, "legge.regionale.emilia.romagna:2000-03-24;20", None, [row("art76", "com2", why=""), row("art79", "com1")])
    assert places(found) == [("art76", "com2"), ("art79", "com1")] and not any(p["words"] for p in found)


def test_a_comma_that_keeps_one_article_is_on_the_law_and_on_that_article_only():
    # l.r. Toscana 1/2009, art. 74
    a = act("legge.regionale.toscana:2009-01-08;1",
            ("art_74", [("com_1", "Restano in vigore: b) articolo 29 della legge regionale 5 agosto 2003, n. 44;")]),
            ("art_75", [("com_1", "Sono abrogate: a) la legge regionale 5 agosto 2003, n. 44;")]))
    rows = [row("art_74", "com_1", (29, 0), "saving clause"), row("art_75", "com_1")]
    read = lambda place: places([p for p in T.commi_on(a, "legge.regionale.toscana:2003-08-05;44", place, rows) if p["words"]])  # noqa: E731
    assert read(None) == read((29, 0)) == [("art_74", "com_1")] and read((3, 0)) == []


@pytest.mark.parametrize("key, articles, target, place, clause, start", [
    # l.r. Lazio 10/2023, art. 6
    (LAZIO + "2023-08-14;10",
     [("art_5", [("com_4", "L’efficacia delle disposizioni di cui al comma 1 decorre dalla data di nomina del Garante.")]),
      ("art_6", [("com_1", "Alla l.r. 2/2014, sono apportate le seguenti modifiche: p) all’articolo 23: 4) i commi 3 e 4 sono abrogati;"),
                 ("com_4", "L’efficacia delle disposizioni di cui ai commi 1, 2 e 3 decorre dalla data del conferimento dell’incarico di Direttore della "
                           "direzione regionale competente in materia di protezione civile."),
                 ("com_5", "Le disposizioni di cui al comma 4 si applicano dalla data di approvazione del piano.")])],
     LAZIO + "2014-02-26;2", (23, 0), ("art_6", "com_1"), ("art_6", "com_4")),
    # l.r. Umbria 10/2020, artt. 1 and 3
    ("legge.regionale.umbria:2020-11-04;10",
     [("art_1", [("com_2", "Il comma 4 dell'articolo 13 della l.r. 28/2012, è abrogato.")]),
      ("art_2", [("com_1", "Le disposizioni di cui al comma 2 trovano applicazione dalla data di approvazione del piano.")]),
      ("art_3", [("com_1", "Le disposizioni di cui agli articoli 1 e 2 trovano applicazione dalla data di entrata in vigore delle norme del Regolamento "
                           "interno dell'Assemblea legislativa di cui al comma 2 dell'articolo 13-bis della l.r. 28/2012.")])],
     "legge.regionale.umbria:2012-12-27;28", (13, 0), ("art_1", "com_2"), ("art_3", "com_1")),
])
def test_a_comma_that_says_from_when_the_clause_applies_is_read_though_it_does_not_speak_of_a_repeal(key, articles, target, place, clause, start):
    found = T.commi_on(act(key, *articles), target, place, [row(*clause, place)])
    assert places(found) == [clause, start] and [bool(p["words"]) for p in found] == [False, True] and all(p["repeals"] for p in found)


def test_an_exception_that_the_clause_only_points_to_is_read_where_it_stands():
    # l.r. Campania 10/2001, art. 4
    a = act("legge.regionale.campania:2001-08-11;10",
            ("art_4", [("com_1", "La L.R. 31 agosto 1993, n. 28, così come modificata dalla L.R. n. 23 del 2 settembre 1996, è abrogata, salvo quanto disposto "
                                 "dal successivo comma3."),
                       ("com_2", "Tutte le attività regionali di erogazione dei contributi già concessi devono cessare entro il 31 dicembre 2005."),
                       ("com_3", "Il Nucleo di Valutazione e la struttura di supporto ex articolo 7 della citata Legge restano in vigore nelle rispettive "
                                 "competenze, esclusivamente per le previste attività di controllo ed istruttorie relative alle erogazioni di cui sopra")]))
    found = T.commi_on(a, "legge.regionale.campania:1993-08-31;28", None, [row("art_4", "com_1")])
    assert places(found) == [("art_4", "com_1"), ("art_4", "com_3")] and [bool(p["words"]) for p in found] == [False, True]


def test_a_pointer_may_shorten_the_word_article():
    # l.r. Emilia-Romagna 30/1998, art. 51
    assert T._pointed("Fatto salvo quanto previsto all'art. 46 sono abrogate le seguenti leggi regionali:", 51) == {46}
    assert T._pointed("Fatto salvo quanto previsto dai commi 2 e 3, sono abrogate le seguenti leggi. L'art. 46 è abrogato.", 51) == {51}


def test_an_exception_in_another_article_is_read_there_and_only_what_is_on_the_law():
    # l.p. Trento 7/1997, artt. 69 and 70; l.r. Marche 19/2023, art. 33, comma 11, put into art. 69
    a = act(TRENTO + "1997-04-03;7",
            ("art_68", [("c1", "Alle materie di cui all'articolo 5 continuano ad applicarsi le norme vigenti.")]),
            ("art_69", [("c3", "nelle materie oggetto di riserva di legge continuano ad applicarsi le norme vigenti alla data di entrata in vigore della "
                               "presente legge."),
                        ("c4", "Per la composizione delle Commissioni locali per il paesaggio continua ad applicarsi la disciplina della l.r. 34/2008.")]),
            ("art_70", [("c1", "Fermo restando quanto disposto dall'articolo 69 sono abrogate le disposizioni incompatibili con la presente legge e in "
                               "particolare le seguenti norme: - articoli 1; 2; 10 della legge provinciale 29 aprile 1983, n. 12;")]))
    found = T.commi_on(a, TRENTO + "1983-04-29;12", (2, 0), [row("art_70", "c1", (2, 0))])
    assert places([p for p in found if p["words"]]) == [("art_69", "c3")]


# --- what is left to read ---

def fault(**kw) -> dict:
    f = {"citing": LAZIO + "1982-09-22;43", "target": LAZIO + "1977-11-28;46", "d": None, "result": "act-repealed", "tier": "fault",
         "detail": "abrogata dall'art. 47 della legge regionale 6 ottobre 1997, n. 29", "repealer": LAZIO + "1997-10-06;29"}
    f.update(kw)
    return f


def model(tmp_path, monkeypatch, faults: list, acts: dict, refs: list, reviews: dict):
    """A model folder with these findings, laws ({region: [act, ...]}) and references, and this file of readings."""
    (tmp_path / "refs").mkdir()
    write = lambda name, rows: gzip.open(tmp_path / name, "wt", encoding="utf-8").write("".join(json.dumps(r) + "\n" for r in rows))  # noqa: E731
    write("findings.jsonl.gz", faults)
    for region, rows in acts.items():
        write(f"{region}.jsonl.gz", rows)
    write("refs/all.jsonl.gz", [[c, 0, a, cm, t, 0, d, None, "text", "act-repealed", "", "", why] for c, a, cm, t, d, why in refs])
    write("refs/all.findings.jsonl.gz", [{"not": "a reference"}])
    path = tmp_path / "reviews.json"
    path.write_text(json.dumps({"partial": [], "conditional": [], "provisions": [], "kept_for": [], "settled": [], "whole": [], "stands": [],
                                "articles": [], **reviews}), encoding="utf-8")
    monkeypatch.setattr(T.common, "MODEL", str(tmp_path))
    monkeypatch.setattr(T, "REVIEWS", str(path))
    return T.unread()[0]


PARKS = {"lazio": [act(LAZIO + "1997-10-06;29",
                       ("art_39", [("com_8", "sono fatte salve le disposizioni contenute nella l.r. 46/1977, espressamente richiamate nelle leggi stesse.")]),
                       ("art_47", [("com_1", "Sono abrogati: a) la l.r. 46/1977;")]))]}
IN_PARKS = [(LAZIO + "1997-10-06;29", "art_39", "com_8", LAZIO + "1977-11-28;46", None, "saving clause"),
            (LAZIO + "1997-10-06;29", "art_47", "com_1", LAZIO + "1977-11-28;46", None, "repealing comma")]


def test_a_clause_that_nobody_read_is_listed_with_its_findings(tmp_path, monkeypatch):
    left = model(tmp_path, monkeypatch, [fault(), fault(citing=LAZIO + "1983-01-29;10"), fault(tier="spent")], PARKS, IN_PARKS, {})
    assert [(x["target"], x["by"], x["art_e"], x["comma_e"], x["findings"]) for x in left] == [
        (LAZIO + "1977-11-28;46", LAZIO + "1997-10-06;29", "art_39", "com_8", 2)]
    assert "sono fatte salve le disposizioni" in left[0]["words"]


def test_a_law_kept_for_certain_acts_is_listed_again_when_an_act_that_nobody_read_cites_it(tmp_path, monkeypatch):
    kept = {"kept_for": [{"target": LAZIO + "1977-11-28;46", "citing": [LAZIO + "1982-09-22;43"], "not": [LAZIO + "1986-04-29;17"], "why": "...", "note": "..."}]}
    faults = [fault(citing=LAZIO + "1986-04-29;17"), fault(citing=LAZIO + "1990-06-07;70")]
    left = model(tmp_path, monkeypatch, faults, PARKS, IN_PARKS, kept)
    assert [(x["target"], x["findings"]) for x in left] == [(LAZIO + "1977-11-28;46", 1)]


@pytest.mark.parametrize("reviews", [
    {"settled": [{"clause": [LAZIO + "1997-10-06;29", "art_39", "com_8"], "why": "..."}]},
    {"settled": [{"target": LAZIO + "1977-11-28;46", "why": "..."}]},
    {"partial": [{"target": LAZIO + "1977-11-28;46", "kept": [[5, 0]], "why": "...", "note": "..."}]},
    {"conditional": [{"target": LAZIO + "1977-11-28;46", "why": "...", "note": "..."}]},
    {"whole": [{"target": LAZIO + "1977-11-28;46", "why": "...", "note": "..."}]},
    {"stands": [{"target": LAZIO + "1977-11-28;46", "why": "...", "note": "..."}]},
])
def test_what_a_reading_covers_is_not_listed(tmp_path, monkeypatch, reviews):
    assert model(tmp_path, monkeypatch, [fault()], PARKS, IN_PARKS, reviews) == []


def test_a_clause_that_was_read_for_one_law_is_still_to_read_for_the_others_and_so_is_another_clause_on_that_law(tmp_path, monkeypatch):
    by, one, other = LAZIO + "1997-10-06;29", LAZIO + "1977-11-28;46", LAZIO + "1980-01-10;2"
    acts = {"lazio": [act(by, ("art_47", [("com_1", "Dall'approvazione del piano sono abrogate: a) la l.r. 46/1977; b) la l.r. 2/1980;")]),
                          ("art_48", [("com_1", "È abrogata, dalla nomina del commissario, la l.r. 46/1977.")]))]}
    refs = [(by, a, "com_1", t, None, "repealing comma") for a, t in (("art_47", one), ("art_47", other), ("art_48", one))]
    settled = {"settled": [{"target": one, "clause": [by, "art_47", "com_1"], "why": "..."}]}
    left = model(tmp_path, monkeypatch, [fault(detail=""), fault(target=other, detail="")], acts, refs, settled)
    assert [(x["target"], x["art_e"]) for x in left] == [(one, "art_48"), (other, "art_47")]


EVENT = "Articolo abrogato dall'art. 11, L.R. 6 dicembre 2006, n. 18, a decorrere dalla data di approvazione dei relativi atti di programmazione."
STAGE = {"sardegna": [act(SARDEGNA + "2006-12-06;18",
                          ("art_11", [("com_1", "sono abrogate: e) articolo 50 della legge regionale 7 aprile 1995, n. 6;"),
                                      ("com_2", "L’abrogazione delle disposizioni di cui al comma 1 decorre dalla data di approvazione degli atti.")]))]}
IN_STAGE = [(SARDEGNA + "2006-12-06;18", "art_11", "com_1", SARDEGNA + "1995-04-07;6", [50, 0, 0, 0], "repealing comma")]
ARTICLE = dict(citing=SARDEGNA + "1998-04-15;11", target=SARDEGNA + "1995-04-07;6", d=[50, 0, 0, 0], result="article-repealed", detail=EVENT,
               repealer=SARDEGNA + "2006-12-06;18")


def test_the_note_and_the_clause_of_one_repeal_are_listed_once(tmp_path, monkeypatch):
    left = model(tmp_path, monkeypatch, [fault(**ARTICLE)], STAGE, IN_STAGE, {})
    assert [(x["target"], x["article"], x["art_e"], x["comma_e"]) for x in left] == [(SARDEGNA + "1995-04-07;6", [50, 0], "art_11", "com_2")]


@pytest.mark.parametrize("reviews", [
    {"provisions": [{"target": SARDEGNA + "1995-04-07;6", "article": [50, 0], "why": "..."}]},
    {"articles": [{"target": SARDEGNA + "1995-04-07;6", "article": [50, 0], "why": "..."}]},
    {"settled": [{"clause": [SARDEGNA + "2006-12-06;18", "art_11", "com_2"], "why": "..."}]},
    {"settled": [{"target": SARDEGNA + "1995-04-07;6", "article": [50, 0], "why": "..."}]},
])
def test_a_reading_of_the_article_or_of_the_clause_covers_the_note_too(tmp_path, monkeypatch, reviews):
    assert model(tmp_path, monkeypatch, [fault(**ARTICLE)], STAGE, IN_STAGE, reviews) == []


def test_a_note_is_read_where_the_repealing_act_says_nothing_or_has_no_text(tmp_path, monkeypatch):
    left = model(tmp_path, monkeypatch, [fault(**ARTICLE)], {}, [], {})
    assert [(x["target"], x["by"], x["article"]) for x in left] == [(SARDEGNA + "1995-04-07;6", None, [50, 0])] and left[0]["words"]


def test_a_note_is_read_too_where_the_act_shows_only_what_it_keeps(tmp_path, monkeypatch):
    # l.p. Trento 6/1988: the source prints art. 20 of l.p. 14/2020 as a note, "Articolo abrogativo della legge provinciale 18 febbraio 1988, n. 6"
    old, by = TRENTO + "1988-02-18;6", TRENTO + "2020-12-11;14"
    acts = {"trento": [act(by, ("art_19", [("c1", "I permessi di ricerca rilasciati alla data di entrata in vigore di questa legge restano disciplinati dalla "
                                                  "legge provinciale n. 6 del 1988 e dal relativo regolamento.")]))]}
    f = fault(target=old, repealer=by, detail="Tranne che per gli articoli 3 bis, 4 ter e 4 quinquies questa legge è stata abrogata dall'art. 20 della l.p. "
                                              "11 dicembre 2020, n. 14.")
    left = model(tmp_path, monkeypatch, [f], acts, [(by, "art_19", "c1", old, None, "")], {})
    assert sorted(x["art_e"] or "note" for x in left) == ["art_19", "note"]
    assert T.unread()[1] == 1


@pytest.mark.parametrize("detail, article, listed", [
    # l.r. Marche 7/1985 and 46/1992, art. 2: the source leaves out the text of the commi that repeal; l.r. Liguria 1/1990
    ("Abrogata dall'art. 36, l.r. 23 febbraio 2005, n. 6, fatto salvo quanto previsto al comma 4 dell'art. 34 della predetta l.r. 6/2005 medesima.", None, True),
    ("Abrogato dall'art. 16, l.r. 10 aprile 2007, n. 4, fatto salvo quanto disposto dal comma 3 del medesimo art. 16.", [2, 0, 0, 0], True),
    ("(Abrogata dall' art. 44 della L.R. 21 febbraio 1995, n. 11 , salvo quanto disposto dall'art. 39, comma 2, della stessa L.R. 11/95).", None, True),
    # l.r. Puglia 79/1980
    ("abrogata dal primo comma dell'art. 37, L.R. 25 marzo 1999, n. 13, salvo le disposizioni applicabili ai rapporti sorti in base alle disposizioni "
     "medesime nel periodo della loro vigenza, come disposto dal secondo comma dello stesso art. 37.", None, False),
])
def test_a_note_that_points_to_an_exception_is_to_read_where_no_saved_text_shows_the_clause(tmp_path, monkeypatch, detail, article, listed):
    old, by = "legge.regionale.marche:1985-03-13;7", "legge.regionale.marche:2005-02-23;6"
    f = fault(target=old, repealer=by, detail=detail, d=article, result="article-repealed" if article else "act-repealed")
    left = model(tmp_path, monkeypatch, [f], {"marche": [act(by, ("art36", [("c6", "............")]))]}, [], {})
    assert [(x["target"], x["by"], bool(x["words"])) for x in left] == ([(old, None, True)] if listed else [])


def test_a_note_that_points_to_an_exception_adds_nothing_where_the_clause_was_followed(tmp_path, monkeypatch):
    # l.r. Liguria 33/1996, artt. 18 and 19
    old, by = "legge.regionale.liguria:1989-08-28;39", "legge.regionale.liguria:1996-08-06;33"
    acts = {"liguria": [act(by, ("art18", [("cla2", "Sino all'emanazione delle disposizioni di cui al comma 4 dell'articolo 7 continua ad esercitare le "
                                                    "proprie funzioni la commissione di cui alla legge regionale 28 agosto 1989, n. 39.")]),
                            ("art19", [("cla1", "E' abrogata la legge regionale 28 agosto 1989, n. 39, fermo restando quanto disposto dal comma 2 "
                                                "dell'articolo 18.")]))]}
    f = fault(target=old, repealer=by, detail="Legge abrogata dall' art. 19 della L.R. 6 agosto 1996, n. 33 , salvo quanto disposto dall'art. 18.")
    assert model(tmp_path, monkeypatch, [f], acts, [(by, "art19", "cla1", old, None, "repealing comma")], {}) == []


def test_the_repeals_whose_clause_no_saved_text_shows_are_counted(tmp_path, monkeypatch):
    plain = fault(detail="Legge abrogata dall'art. 47 della legge regionale 6 ottobre 1997, n. 29.")
    faults = [plain, {**plain, "citing": LAZIO + "1983-01-29;10"}, fault(**ARTICLE), fault(tier="spent", target=LAZIO + "1980-01-10;2")]
    model(tmp_path, monkeypatch, faults, STAGE, IN_STAGE, {})
    assert T.unread()[1] == 1


def test_a_law_whose_source_names_no_repealing_act_is_looked_for_in_every_act_that_repeals_it(tmp_path, monkeypatch):
    # l.r. Toscana 53/1981: "[Abrogata con l.r. 22 luglio 2002, n. 32, art.33 ]", and the finding names no act
    old, new = "legge.regionale.toscana:1981-06-19;53", "legge.regionale.toscana:2002-07-26;32"
    acts = {"toscana": [act(new, ("art_33", [("com_1", "Dalla data di entrata in vigore del regolamento di cui all' articolo 32, sono abrogate: a) "
                                              "legge regionale 19 giugno 1981, n. 53 (Interventi per il diritto allo studio);")])),
                        act("legge.regionale.toscana:2000-01-12;2", ("art_10", [("com_1", "Restano ferme le norme della legge regionale 19 giugno 1981, n. 53.")]))]}
    refs = [(new, "art_33", "com_1", old, None, "repealing comma"), ("legge.regionale.toscana:2000-01-12;2", "art_10", "com_1", old, None, "")]
    left = model(tmp_path, monkeypatch, [fault(citing="legge.regionale.toscana:2000-01-12;2", target=old, detail="[Abrogata]", repealer=None)], acts, refs, {})
    assert [(x["by"], x["art_e"], x["comma_e"]) for x in left] == [(new, "art_33", "com_1")]


def test_a_clause_on_another_article_of_the_law_is_not_on_the_article_cited(tmp_path, monkeypatch):
    by = SARDEGNA + "2006-12-06;18"
    acts = {"sardegna": [act(by, ("art_11", [("com_1", "è abrogato l'articolo 50 della legge regionale 7 aprile 1995, n. 6;")]),
                             ("art_12", [("com_1", "è abrogato, dall'approvazione del piano, l'articolo 51 della legge regionale 7 aprile 1995, n. 6;")]))]}
    refs = [(by, "art_11", "com_1", SARDEGNA + "1995-04-07;6", [50, 0, 0, 0], "repealing comma"),
            (by, "art_12", "com_1", SARDEGNA + "1995-04-07;6", [51, 0, 0, 0], "repealing comma")]
    assert model(tmp_path, monkeypatch, [fault(**{**ARTICLE, "detail": "Articolo abrogato"})], acts, refs, {}) == []


def test_a_state_act_is_not_looked_at(tmp_path, monkeypatch):
    f = fault(target="legge:1990-06-08;142", detail="PROVVEDIMENTO ABROGATO a decorrere dalla data di entrata in vigore del regolamento", repealer=None)
    assert model(tmp_path, monkeypatch, [f], {}, [], {}) == []
