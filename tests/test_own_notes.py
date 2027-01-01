"""What a regional source's own notes say was repealed, where its text is gone (tools/regions/own_notes.py). A note with the law
that it comes from beside it has the source's words, cut where they are long, and with the numbers of the articles and commi used
here. The other notes, and most texts, were made for the tests."""
import gzip
import json
import os
import re
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "regions"))

import common  # noqa: E402
import own_notes as ON  # noqa: E402
import region_index as RI  # noqa: E402

LEFT_OUT = "(Omissis)."
CLOSING = ["La presente legge sarà pubblicata nel Bollettino Ufficiale della Regione.",  # l.r. Sardegna 5/1964, art. 12
           "E’ fatto obbligo a chiunque spetti di osservarla e di farla osservare come legge della Regione."]
STANDS = "La Regione concede contributi alle imprese artigiane che assumono apprendisti."
REPEALED = "Articolo abrogato dall'art. 34, primo comma, legge regionale 10 giugno 1974, n. 12."


def comma(text, *notes, n="", **more):
    return {"n": n, "t": text, "r": [], **({"notes": list(notes)} if notes else {}), **more}


def article(n, *commi, notes=(), **more):
    """An article as the converters write it: a comma without notes may be given as its text."""
    return {"n": f"Art. {n}", "d": common.desig(f"Art. {n}"), "h": "", "c": [comma(c) if isinstance(c, str) else c for c in commi],
            **({"notes": list(notes)} if notes else {}), **more}


def law(*articles, key="legge.regionale.puglia:1983-12-19;24", **more):
    date, number = key.split(":")[1].split(";")
    return {"key": key, "date": date, "number": number, "title": "", "status": "live", "status_note": "",
            "parts": [{"name": "", "articles": list(articles)}], **more}


def gone(a, whole=None):
    """The articles that the reading marks."""
    return [x["n"][5:] for p in ON.read(a, whole or {})["parts"] for x in p["articles"] if x.get("x")]


def gone_commi(a):
    return [(x["n"][5:], c["n"].rstrip(".")) for p in ON.read(a, {})["parts"] for x in p["articles"] for c in x["c"] if c.get("x")]


# --- what a note says of its article ---

ON_THE_ARTICLE = [
    "articolo abrogato dall'art. 2, L.R. 14 agosto 1976, n. 24;",  # l.r. Basilicata 33/1974, art. 9
    "Per l'interpretazione autentica del presente articolo vedi l'articolo 22 della L.R. 41/2014 . L'articolo è stato abrogato dall'art. 27 "
    "della L.R. 6 giugno 2017, n. 12.",  # l.r. Liguria 43/1995, art. 42
    "Il presente articolo, già sostituito dall'art. 1, L.R. 8 agosto 1991, n. 29 è stato abrogato, a decorre dal 1° gennaio 1995, "
    "dall'art. 26, comma 2, L.R. 20 aprile 1993, n. 17.",  # l.r. Sardegna 57/1986, art. 2
    "Articolo prima sostituito dall’art. 2 della l.r. 19/85 e successivamente abrogato dall’art. 16 della l.r. 18/99",  # l.r. Puglia 24/1983
    "Articolo abrogato dall' art. 27 della L.R. 12 marzo 1998, n. 9 ; in precedenza modificato dall' art. 32 della L.R. 3 maggio 1985, n. 33 "
    "e sostituito dall' art. 63 della L.R. 3 marzo 1994, n. 10 .",  # l.r. Liguria 6/1983, art. 10
    "Articolo abrogato dall'articolo 2, comma 9ter della legge regionale 16 novembre 2015, n. 15, come inserito dall'articolo 17, comma 84 "
    "della legge regionale 14 agosto 2017, n. 9",  # l.r. Lazio 37/1983, art. 12
    "Articolo abrogato dall'articolo 107, comma 1, lettera ll), della legge regionale 6 novembre 2019, n. 22 (1c1) Termine modificato "
    "dall'articolo 9, comma 14, della legge regionale 27 febbraio 2020, n. 1",  # l.r. Lazio 7/2018, art. 33
    "Articiolo abrogato dall'articolo 22, comma 1, lettera n) della legge regionale 29 dicembre 2014, n. 15",  # l.r. Lazio 24/2001, art. 58
    "Aggiunge i commi 3-bis e 3-ter all'art. 2 della legge regionale 19 febbraio 1998, n. 7; articolo abrogato dall'articolo 86, comma 1, "
    "lettera f) della legge regionale 10 luglio 2007, n. 10",  # l.r. Lazio 3/1999, art. 1
    # the article within the sentence
    "Secondo quanto disposto dell'art. 28, comma 2, della legge regionale 20 ottobre 2025, n. 15 l'articolo è stato abrogato a far data "
    "dall'8 ottobre 2026 con l'entrata in vigore del regolamento 16 settembre 2026, n. 3.",  # l.r. Liguria 4/2022, art. 12
    "Detto Ente è stato soppresso dall'art. 7, comma, 1 L.R. 14 luglio 2006, n. 11, il cui comma 2 ha abrogato il presente articolo, "
    "unitamente ai successivi artt. da 8 a 11",  # l.r. Basilicata 29/1998, art. 7
    # the title or the chapter that it is in
    "Il presente titolo e gli articoli che lo compongono sono stati soppressi dall'articolo 25, comma 1 della legge regionale 29 dicembre "
    "2005, n. 24.",  # l.r. Campania 28/1987, art. 13
    "Il titolo III, unitamente agli articoli che lo compongono (ivi compreso il presente articolo), è stato abrogato dall'art. 48, comma 2, "
    "L.R. 5 dicembre 2005, n. 20 a far data dalla costituzione dell'Agenzia regionale per il lavoro",  # l.r. Sardegna 33/1988, art. 25
    "I Capi I e II sono stati abrogati dall'art. 39, L.R. 9 febbraio 1994, n. 4.",  # l.r. Sardegna 37/1989, art. 1
    "Capo e articolo abrogati dall'art. 15 della L.R. 13 agosto 2002, n. 31 .",  # l.r. Liguria 28/2001, art. 1
    # by its number: l.r. Sardegna 11/1988, art. 68
    "Aggiunge l'art. 53-bis alla L.R. 31 maggio 1984, n. 26. L'art. 2 della presente legge è stato successivamente abrogato dall'art. 17, "
    "comma 1, L.R. 19 ottobre 1993, n. 51. Vedi anche l'art. 5 comma 1, L.R. 3 novembre 1992, n. 19.",
]
NO_SUBJECT = [  # the note opens with what was done
    "(prima sostituito da art. 45 L.R. 20 giugno 2014 n. 8, successivamente abrogato da art. 32 L.R. 13 aprile 2023, n. 3)",  # Emilia-Romagna
    "Prima modificato dall'art. 19, l.r. 5 settembre 1992, n. 46, e dall'art. 17, l.r. 31 ottobre 1994, n. 44, poi abrogato dall'art. 46, "
    "l.r. 18 aprile 2019, n. 8.",  # l.r. Marche 25/1980, art. 53
    "Aggiunto dall'art. 4, l.r. 24 ottobre 2008, n. 29, poi modificato dall'art. 31, l.r. 28 luglio 2009, n. 18, e in seguito abrogato "
    "dall'art. 12, l.r. 29 aprile 2011, n. 7.",  # l.r. Marche 20/2003, art. 14 bis
    "Abrogato per il combinato disposto degli artt. 35 e 36, l.r. 30 novembre 2023, n. 19, dall'1 gennaio 2024. Prima modificato dall'art. "
    "35, l.r. 28 dicembre 2010, n. 20.",  # l.r. Marche 16/2010, art. 27
    "Prima sostituito dall'art. 21, l.r. 29 aprile 2011, n. 7, e poi dall'art. 16, l.r. 27 dicembre 2012, n. 45. Quindi modificato dall'art. "
    "5, l.r. 1 agosto 2016, n. 18, infine abrogato dall'art. 29, l.r. 2 agosto 2021, n. 19.",  # l.r. Marche 20/2003, art. 34
    "Abrogato dall'art. 1, r.r. 14 maggio 2018, n. 3 Il TAR delle Marche, con sentenza 866/2017, aveva annullato la deliberazione assembleare "
    "n. 49 del 28 febbraio 2017 nella parte in cui, modificando il r.r. 9 febbraio 2009, n. 3, introduce il limite di 100 metri dalle civili "
    "abitazioni per l'esercizio dell'attività delle sale di commiato.",  # r.r. Marche 3/2017, art. 1
]


@pytest.mark.parametrize("note", ON_THE_ARTICLE + NO_SUBJECT)
def test_a_note_says_that_its_article_was_repealed(note):
    assert gone(law(article(1, STANDS), article(2, LEFT_OUT, notes=[note]))) == ["2"]


@pytest.mark.parametrize("note", ON_THE_ARTICLE)
def test_the_note_may_stand_on_a_comma_of_the_article(note):
    assert gone(law(article(1, STANDS), article(2, "Finalità.", comma(LEFT_OUT, note)))) == ["2"]


@pytest.mark.parametrize("note", [
    # not yet: l.r. Liguria 38/2009, art. 2
    "Il presente articolo sarà abrogato dalla data di collocazione presso il Consiglio regionale Assemblea Legislativa della Liguria delle "
    "singole strutture regionali di supporto alle figure di garanzia di cui all'articolo 2 della l.r. 11/2023, come stabilito dall'articolo 6 "
    "della citata legge regionale.",
    # another law, which the article amended: l.p. Trento 44/1988, artt. 1, 22; l.r. Toscana 64/2003, art. 3; l.r. Lazio 12/1976, 33/1977, 54/1986
    "Articolo modificativo dell'art. 4 della l.r. 16 novembre 1956, n. 19, abrogata ora, per il territorio della provincia di Trento, "
    "dall'art. 27 della l.p. 3 febbraio 1995, n. 1.",
    "Articolo modificativo dell'art. 10 della l.p. 20 novembre 1987, n. 28, abrogato ora dall'art. 44 della l.p. 10 gennaio 1992, n. 2.",
    "Articolo di modifica della l.r. 99/52 , abrogata con l.r. 05/01 .",
    "Omessi perchè attinenti alla legge regionale 17 settembre 1974, n. 47, abrogata dall'art. 18 della legge regionale 26 giugno 1980, n. 88.",
    "Modifica l'art. 64 della legge regionale 29 maggio 1973, n. 20, peraltro successivamente abrogato dall'art. 29 della legge regionale "
    "21 aprile 1988, n. 24.",
    "La legge regionale 23 luglio 1983, n. 55 è stata abrogata dall'articolo 22, comma 2 della legge regionale 27 febbraio 2004, n. 2",
    "L'articolo 5 della l.r. 7/1980 è stato abrogato dall'art. 3 della l.r. 9/1990.",
    # what the article itself takes out: d.P.P. Trento 8-84/2023, art. 2
    "Articoli soppressivi di parole negli articoli 5 e 7 della legge provinciale di recepimento delle direttive europee in materia di contratti",
    "Articolo che ha abrogato la l.r. 7/1980.",
    # a part of the article: Emilia-Romagna 30/1992, art. 8; l.r. Liguria 22/1976, art. 22; l.r. Lazio 15/1975, art. 6; l.r. Sardegna 33/1988
    "(sostituito comma 1 e soppressi commi 2, 3 e 4 da art. 32 L.R. 27 luglio 2018, n. 11)",
    # l.r. Emilia-Romagna 12/2013, art. 9; 4/2016, art. 8; 8/1994, art. 50; 34/1999, art. 48
    "(abrogato ultimo periodo comma 1 da art. 8 L.R. 21 novembre 2013, n. 23)",
    "(abrogato punto 4) lett. a) comma 2 da art. 16 L.R. 18 luglio 2017, n. 14)",
    "(sostituito comma 2 da art. 38 L.R. 16 febbraio 2000 n. 6;poi abrogata lett. d) del comma 2 da art. 23 L.R. 26 luglio 2003 n. 15, "
    "modificata lettera c) comma 2 da art. 28 L.R. 27 luglio 2007 n. 16. In seguito modificati commi 1, lett. a) comma 1 e sostituito comma 2 "
    "da art. 45 L.R. 26 febbraio 2016 n. 1)",
    "(abrogata lettera c) da art. 32 L.R. 27 maggio 2008 n. 8)",
    "Tabella già sostituita dall' art. 25 della L.R. 13 marzo 1986, n. 6 e successivamente abrogata dall' art. 2 della L.R. 16 dicembre 1996",
    "Seguivano due commi abrogati dall'art. 6 della legge regionale 20 settembre 1993, n. 55.",
    "Lettera abrogata dall'art. 3, comma 4, L.R. 20 gennaio 1997, n. 7.",
    "L'art. 2, comma 3, è stato abrogato dall'art. 3 della l.r. 9/1990.",
    "Il secondo comma dell'articolo è stato abrogato dall'art. 3 della l.r. 9/1990.",
    "L'articolo ha esaurito gli effetti; il secondo comma è stato abrogato dall'art. 1 della l.r. 27 dicembre 1972, n. 20.",  # l.r. Trentino-
    # Alto Adige 10/1972, art. 10
    "Articolo abrogato limitatamente ai contributi in conto interessi dall'art. 3 della l.r. 9/1990.",
    # an annex that the note of the last article speaks of: l.r. Marche 36/2016, art. 12
    "Allegato 18 Abrogato dall'art. 6, l.r. 18 ottobre 2017, n. 29.",
    # brought back
    "Articolo già abrogato dall'art. 18 della l.r. 6/88, è stato richiamato in vigore dalla l.r. 10/93.",
    "Articolo sostituito dall'art. 18 della l.r. 6/88.",
])
def test_a_note_on_something_else_leaves_the_article(note):
    a = law(article(1, STANDS), article(2, LEFT_OUT, notes=[note]))
    assert ON.read(a, {}) == a


def test_the_article_keeps_the_words_on_its_repeal():
    note = "Comma sostituito dall'art. 3 della l.r. 2/1990. " + REPEALED + " Rubrica modificata dall'art. 4 della l.r. 2/1990."
    a = ON.read(law(article(1, STANDS), article(2, LEFT_OUT, notes=[note])), {})
    assert a["parts"][0]["articles"][1]["note"] == REPEALED


def note_of(own, *on_commi):
    """The note of an article that the converter marked: own is its note, on_commi the notes of its commi."""
    x = article(2, *(comma("", note, x=True) for note in on_commi), x=True, **({"note": own} if own else {}))
    return ON.read(law(article(1, STANDS), x), {})["parts"][0]["articles"][1].get("note")


def test_the_words_on_the_repeal_of_an_article_may_stand_on_a_comma():
    older = "Comma modificato dall'art. 9, comma 5, legge regionale 1 giugno 1993, n. 25, a decorrere dal 18 giugno 1993."
    assert note_of(older, older, REPEALED) == REPEALED  # l.r. Sardegna 33/1975, art. 25
    assert note_of(None, REPEALED) == REPEALED  # l.r. Toscana 46/1975, art. 3
    # what the article's own note says of its repeal comes first, and the repeal of one comma is not that of the article
    assert note_of("Articolo abrogato dall'art. 3 della l.r. 9/1990.", REPEALED) == "Articolo abrogato dall'art. 3 della l.r. 9/1990."
    assert note_of(older, "Comma abrogato dall'art. 3 della l.r. 9/1990.") == older


# --- what the source shows as gone ---

@pytest.mark.parametrize("commi", [
    [], [""], ["."], ["... ."], ["(Omissis)."], ["omissis"], ["Abrogato."], ["2. 3. 4."],
    # in square brackets, over the commi of the article
    ["[La Regione concede contributi alle imprese artigiane.", "I contributi sono concessi per un anno.]"],
    ["[La Regione concede contributi. ] .", "[I contributi sono concessi per un anno.] (13)"],
    # the bracket that opens the article is never closed: l.r. Basilicata 33/1974, art. 9; the other way round: l.r. Campania 18/2000, art. 7
    ["[Prima dell'inizio di ogni anno scolastico la Giunta provvede all'assegnazione dei fondi.", "La somma è assegnata ai Comuni."],
    ["I termini per l'approvazione dei programmi e dei piani di riparto sono prorogati al 31 dicembre 2000.]"],
    # it opened in the heading: l.r. Lazio 18/2022, art. 4; l.r. Calabria 16/1995, art. 2
    [comma("Il Comitato è composto dall’Assessore regionale competente in materia di sviluppo economico o suo delegato.", n="1."),
     comma("La partecipazione alle attività del Comitato è a titolo gratuito.]", n="2.")],
    # closed a few words too early: l.r. Calabria 10/1997, art. 1
    ["Finalità [", "La Regione Calabria promuove una politica generale di governo delle risorse idriche mirata alla loro tutela, "
     "riqualificazione e corretta utilizzazione secondo principi di solidarietà e di reciprocità, anche con le Regioni viciniori, con il "
     "concorso degli enti locali e ] soggetti gestori del servizio idrico integrato."],
    # a heading is left: l.r. Sardegna 37/1989, art. 1; 10/1997, art. 49; 33/1988, art. 12; l.r. Campania 1/2008, art. 19; l.r. Lazio 37/1983
    ["Programma straordinario per la sughericoltura. ... ."],
    ["Competenze del direttore sanitario e del direttore amministrativo delle aziende sanitarie.",
     comma("[Sono fatte salve le norme della legge regionale n. 5 del 1995 in materia di competenza del direttore sanitario] .", n="1.", x=True)],
    ["Acquisizione di nuovi soci lavoratori da parte di cooperative o società giovanili. [L'acquisizione è equiparata all'assunzione.]"],
    ["Contributo ambientale"],
    ["(Modalita' di attuazione delle iniziative", "delle amministrazioni provinciali e verifica regionale)"],
    # a long one: l.r. Lazio 4/2006, art. 109; l.r. Trentino-Alto Adige 5/1956, art. 80, with the headings of what follows
    ["(Modifiche alla legge regionale 2 aprile 1991, n. 14 “Disciplina e promozione delle manifestazioni fieristiche nella Regione Lazio. "
     "Valorizzazione delle piccole e medie industrie e dell’artigianato del Lazio.”. Riorganizzazione del", "calendario fieristico per l’anno 2006)"],
    ["Disposizioni particolari per la surrogazione nei Comuni con popolazione superiore ai 4.000 abitanti della provincia di Trento e in tutti i "
     "Comuni della provincia di Bolzano Artt. 81 - 83", "Disposizioni varie, transitorie e finali"],
    # the heading of what comes next: l.r. Puglia 37/1985, art. 1; l.r. Calabria 14/1999, art. 13
    ["[La presente legge disciplina la ricerca delle sostanze minerali.]", "TITOLO 2"],
    ["[La Regione concede contributi alle imprese artigiane.] RUBRICA 4^ Sicurezza sociale"],
    ["[La spesa grava sul capitolo 24 del bilancio.]", *CLOSING],
])
def test_an_article_is_gone_when_only_its_heading_is_left(commi):
    assert gone(law(article(1, STANDS), article(2, *commi, notes=[REPEALED]))) == ["2"]


def test_a_bracket_never_closed_says_nothing_of_the_commi_after_the_one_it_opens():
    # l.r. Puglia 65/1980, art. 6: the note is on the third comma, which has no number and stands in the text of the second
    a = article(6, comma("[Chi esercita un'attività senza aver assolto la tassa è punito con la sanzione amministrativa.", n="1."),
                comma("Il pubblico ufficiale è tenuto al pagamento del tributo medesimo.\nNel caso di pagamento oltre i termini si incorre in una sopratassa.",
                      "Comma abrogato dalla l.r. 25/2003, art. 8", n="2."), notes=["Articolo così sostituito dalla l.r. 14/98, art. 59, comma 1"])
    assert gone(law(a)) == [] and gone_commi(law(a)) == []
    # but the whole article is struck by it: l.r. Sardegna 23/2014, art. 7, with the note on the law under the other articles
    note = "La presente legge è stata abrogata dall'art. 52, comma 1, lettera c), legge regionale 11 settembre 2020, n. 24."
    a = article(7, comma("[La Regione promuove la realizzazione delle Case della salute.", n="1."), comma("Le Case della salute operano per l'integrazione dei servizi.", n="2."))
    assert ON.read(law(article(1, f"[{STANDS}]", notes=[note]), a), {})["status"] == "repealed"


@pytest.mark.parametrize("commi", [
    [STANDS],
    ["[La Regione concede contributi.]", "I contributi sono revocati quando l'impresa cessa la sua attività nel territorio."],
    ["La Regione concede contributi alle imprese [artigiane."],
    ["I contributi (omissis) sono concessi dalla Giunta regionale."],
    ["(Omissis). La Giunta regionale approva il programma. (Omissis)."],
    ["La Regione concede contributi alle imprese artigiane. [Il contributo dura un anno.]"],
    ["Le imprese che intendono usufruire dei benefici previsti dal presente capo, devono far pervenire apposita domanda e la documentazione "
     "richiesta all'Assessorato della difesa dell'ambiente. ... ."],  # l.r. Sardegna 4/1984, art. 7
    ["E' istituito il fondo"],
])
def test_a_text_that_stands_is_not_gone(commi):
    a = law(article(1, STANDS), article(2, *commi, notes=[REPEALED]))
    assert ON.read(a, {}) == a


# --- a note on other articles ---

@pytest.mark.parametrize("note, articles", [
    ("Articoli 1 e 2 abrogati dalla L.R. 22 gennaio 1996, n. 2", ["1", "2"]),  # l.r. Calabria 2/1975
    ("Gli articoli dal 2 al 4 sono abrogati dall’allegato B della L.R. 10 agosto 2011, n. 28.", ["2", "3", "3 bis", "4"]),  # l.r. Calabria 15/1988
    ("Gi articoli dall’1 al 3 sono abrogati dall’allegato B della L.R. 10 agosto 2011, n. 28.", ["1", "2", "3"]),  # l.r. Calabria 19/2000
    ("Gli articoli 3, 3 bis e 5, introdotti dalle LL.RR. n. 27 e n. 28/1990, sono stati abrogati per effetto dell’abrogazione delle due citate "
     "leggi operata dall’art. 13, comma 2, della L.R. 18 febbraio 1994, n. 6.", ["3", "3 bis", "5"]),  # l.r. Calabria 22/1984
    ("Capo III e articoli da 2 a 4 abrogati dall'art. 1 della L.R. 7 ottobre 2002, n. 35 .", ["2", "3", "3 bis", "4"]),  # l.r. Liguria 17/1999
    # not article 3: l.p. Bolzano 28/1981, art. 30 and 30/bis
    ("L'art. 3/bis è stato inserito dall'art. 10 della L.P. 26 luglio 2002, n. 11, e successivamente abrogato dall'art. 26, comma 1, del D.P.P. 27 "
     "dicembre 2016, n. 36.", ["3 bis"]),
    # of the same law: l.r. Piemonte 63/1978, art. 22
    ("L'articolo 5 della l.r. 24/1983 è stato abrogato - in conseguenza all'abrogazione dell'art. 22 della l.r. 22/2009", ["5"]),
    ("L'articolo 5 della legge regionale 24 del 1983 è stato abrogato dalla l.r. 22/2009", ["5"]),
])
def test_a_note_names_the_articles_that_were_repealed(note, articles):
    a = law(article(1, notes=[note]), *(article(n) for n in ("2", "3", "3 bis", "4", "5")), article(6, STANDS))
    assert gone(a) == articles
    assert {x["note"] for p in ON.read(a, {})["parts"] for x in p["articles"] if x.get("x")} == {note}


def test_the_text_of_the_articles_named_is_gone_too():
    note = "Gli articoli dal 1 al 3 sono abrogati dall’allegato B della L.R. 10 agosto 2011, n. 28."
    assert gone(law(article(1, notes=[note]), article(2, STANDS), article(3, LEFT_OUT))) == ["1", "3"]


# --- commi ---

@pytest.mark.parametrize("note", [
    "Comma abrogato dalla l.r. 19/2006, art. 70",  # l.r. Puglia 11/1990, art. 11
    "Commi abrogati dall’art. 5, comma 3, lettera b), 2), l.r. 1 marzo 2022, n. 1.",  # l.r. Calabria 26/2007, art. 3
    "Abrogato dall'art. 9 della legge regionale 3 novembre 1977, n. 42.",  # l.r. Lazio 8/1973, art. 1
    "Implicitamente abrogato dall’art. 5 della legge regionale 5 aprile 1988, n. 19.",  # l.r. Lazio 25/1979, art. 1
    "Comma già sostituito dalla l.r. 1/2004, art. 30, è stato abrogato dalla l.r. 1/2006, art. 2 e nuovamente abrogato dalla l.r. 26/2006, "
    "art. 14, punto 12.",  # l.r. Puglia 36/1994, art. 26
    "Comma così modificato dall'art. 1, L.R. 30 giugno 1993, n. 27. Successivamente il presente comma è stato abrogato dall'art. 2, L.R. 14 "
    "settembre 1993, n. 41.",  # l.r. Sardegna 33/1988, art. 3
    "comma sostituito dall'articolo 120, comma 1, lettera b) della legge regionale 10 maggio 2001, n. 10 (4b1) comma abrogato dall'articolo "
    "11, comma 13, lettera d), numero 2), della legge regionale 10 agosto 2016, n. 12",  # l.r. Lazio 4/1984, art. 22
    "Comma abrogato dall'art. 3, L.R. 5 giugno 1989, n. 24, il quale è stato successivamente a sua volta abrogato dall'art. 1, L.R. 2 giugno "
    "1994, n. 25.",  # l.r. Sardegna 42/1988, art. 2
    "commi abrogati dall’art. 9, comma 5, L.R. 18 aprile 2023, n. 3;",  # l.r. Basilicata 58/2021, art. 5
])
def test_a_note_says_that_its_comma_was_repealed(note):
    for text in ("... .", "[" + STANDS + "]"):
        a = law(article(1, comma(STANDS, n="1."), comma(text, note, n="2.")))
        assert gone_commi(a) == [("1", "2")] and not gone(a)
    a = law(article(1, comma(STANDS, n="1."), comma(STANDS, note, n="2.")))
    assert ON.read(a, {}) == a  # the text stands


@pytest.mark.parametrize("note", [
    "Il presente comma è stato così sostituito dall'art. 35, comma 2, L.R. 29 gennaio 1994, n. 2. Successivamente il suddetto art. 35, comma 2, "
    "è stato abrogato dall'art. 1, L.R. 30 marzo 1994, n. 13.",  # l.r. Sardegna 33/1988, art. 38
    "Comma aggiunto dall’articolo unico, L.R. 24 maggio 1985, n. 47 (peraltro poi abrogata dalla tabella B, n. 6), L.R. 13 agosto 1998, n. 28).",
    "Lettera abrogata dall'art. 35, comma 1, L.R. 29 gennaio 1994, n. 2.",
    "Il comma 5 è stato abrogato dall'art. 35, comma 1, L.R. 29 gennaio 1994, n. 2.",
    "Comma abrogato dall'articolo 13, comma 1, lettera e) della legge regionale 4 agosto 2009, n. 19, nella parte in cui è prevista "
    "l’abrogazione degli articoli 3 e 4 della l.r. 56/1987",  # l.r. Lazio 11/1997, art. 16
])
def test_a_note_on_something_else_leaves_the_comma(note):
    a = law(article(1, comma(STANDS, n="1."), comma("... .", note, n="2.")))
    assert ON.read(a, {}) == a


def test_a_note_under_two_commi_that_the_source_runs_together_is_on_the_second():
    notes = ["Sostituisce l'art. 11 della l.r. 1° agosto 1996, n. 3.", "Comma abrogato dall’art. 60, comma 1, lettera c), della l.r. 21 settembre 2005, n. 7."]
    a = law(article(1, comma("(omissis) 37.", *notes, n="36.")))  # l.r. Trentino-Alto Adige 10/1998, art. 19
    assert ON.read(a, {}) == a
    a = law(article(1, comma("Al comma 1 dell’articolo 7 della l.r. 8/2003 le parole sono soppresse. 8 bis.[I consiglieri regionali eletti nella IX legislatura "
                             "hanno facoltà di versare le somme corrispondenti ai contributi previdenziali mensili di cui alla legge regionale 27 giugno "
                             "2003, n. 8, occorrenti per completare il quinquennio contributivo della legislatura in corso, purché abbiano maturato "
                             "un’anzianità contributiva non inferiore a trenta mesi. ]", "Comma dapprima inserito dalla l.r. 11/2013, art. 2 e poi "
                             "abrogato dalla l.r. 13/2013, art. 1", n="8.")))  # l.r. Puglia 34/2012, art. 3
    assert ON.read(a, {}) == a
    a = law(article(1, comma("1. (Omissis)", notes[1], n="1."), comma(STANDS, n="2.")))  # its own number, twice: l.r. Liguria 38/2011, art. 1
    assert gone_commi(a) == [("1", "1")]


@pytest.mark.parametrize("n, text, notes", [
    (None, "1.", ["Comma abrogato dall'art. 7, comma 1, lett. a) della l.r. 10 luglio 2012, n. 4."]),  # l.r. Trentino-Alto Adige 3/1985, art. 7
    (None, "1. 2.", ["Comma abrogato dall'art. 15, comma 1, lett. a) della l.r. 10 luglio 2012, n. 4."] * 2),  # art. 20: a note each
    ("1.", "2.", ["Commi abrogati dall’allegato B della L.R. 10 agosto 2011, n. 28."]),  # l.r. Calabria 18/2004, art. 3
])
def test_commi_run_together_are_gone_when_the_notes_are_on_them_all(n, text, notes):
    a = law(article(1, comma(text, *notes, n=n)), article(2, comma(STANDS)))
    assert gone(a) == ["1"]


def test_one_note_under_two_commi_is_not_on_both():
    a = law(article(1, comma("1. 2.", "Comma abrogato dall'art. 15, comma 1, lett. a) della l.r. 10 luglio 2012, n. 4.", n=None)))
    assert ON.read(a, {}) == a


@pytest.mark.parametrize("note, commi", [
    ("I commi 1 e 2 sono abrogati dall’allegato B della L.R. 10 agosto 2011, n. 28.", ["1", "2"]),  # l.r. Calabria 2/1989, art. 5
    ("I commi dall’1 al 3 e 5 sono abrogati dall’allegato B della L.R. 10 agosto 2011, n. 28.", ["1", "2", "3", "5"]),  # 36/2001, art. 1
    ("Commi 3, 4, precedentemente aggiunti dall’art. 21, comma 2, l.r. 23 dicembre 2011, n. 47; successivamente abrogati dall’art. 3, comma 1, "
     "lett. d), della l.r. 28 dicembre 2021, n. 43.", ["3", "4"]),  # 9/2007, art. 3
    ("Il comma 1 è abrogato dall’allegato B della L.R. 10 agosto 2011, n. 28.", ["1"]),  # 9/1993, art. 7
    # after the verb: l.r. Emilia-Romagna 24/2001, art. 58; 2/2004, art. 24; 6/2005, art. 55; 29/2004, art. 2
    ("(abrogato comma 1 da art. 36 L.R. 13 dicembre 2013 n. 24)", ["1"]),
    ("(modificati commi 1 e 4, abrogati commi 2 e 3 da art. 18 L.R. 30 giugno 2008, n. 10)", ["2", "3"]),
    ("(sostituiti commi 1 e 2 da art. 27 L.R. 23 dicembre 2011 n. 24 , abrogati commi 3, 4 e 5 da art. 38 L.R. 23 dicembre 2011 n. 24)", ["3", "4", "5"]),
    ("(soppresso comma 3 da art. 25 L.R. 6 novembre 2019, n. 22)", ["3"]),
])
def test_a_note_names_the_commi_that_were_repealed(note, commi):
    texts = [comma("[" + STANDS + "]", n=f"{n}.") for n in range(1, 6)] + [comma(STANDS, n="6.")]
    assert [n for _, n in gone_commi(law(article(1, *texts, notes=[note])))] == commi


def test_the_numbers_alone_of_the_commi_repealed_may_stand_in_the_first():
    """L.r. Calabria 23/1987, art. 5."""
    a = law(article(5, comma("2. 3.", n="1."), comma(STANDS, n="4."), notes=["I commi 1, 2 e 3 sono abrogati dall’allegato B della L.R. 10 agosto 2011, n. 28."]))
    assert gone_commi(a) == [("5", "1")]


def test_an_article_whose_commi_are_all_gone_is_gone():
    note = "Comma abrogato dalla l.r. 19/2006, art. 70"
    a = law(article(1, STANDS), article(2, comma("... .", note, n="1."), comma("[" + STANDS + "]", n="2.", x=True)))
    assert gone(a) == ["2"] and ON.read(a, {})["parts"][0]["articles"][1]["note"] == note
    # the converter had marked them all: l.r. Marche 7/1995
    a = law(article(1, STANDS), article(2, comma("[" + STANDS + "]", note, n="1.", x=True), comma("[" + STANDS + "]", n="2.", x=True)))
    assert gone(a) == ["2"]
    # not when a comma stands
    a = law(article(1, STANDS), article(2, comma("... .", note, n="1."), comma(STANDS, n="2.")))
    assert gone_commi(a) == [("2", "1")] and not gone(a)
    # a heading before them, or of what comes after, and no note on any of them: l.r. Puglia 18/1974, art. 70
    a = law(article(1, STANDS), article(2, "Sanzioni.", comma("[" + STANDS + "]", n="1.", x=True), "TITOLO 8", "SANZIONI DISCIPLINARI"))
    assert gone(a) == ["2"] and "note" not in ON.read(a, {})["parts"][0]["articles"][1]
    a = law(article(1, STANDS), article(2, comma("[" + STANDS + "]", x=True), *CLOSING))  # the words that close an old law: 22/1955, art. 7
    assert gone(a) == ["2"]


ABROGATO = comma("(Omissis) .", "Comma abrogato dall' art. 44 della L.R. 6 dicembre 2012, n. 42 .", n="1.", x=True)


@pytest.mark.parametrize("commi, notes", [
    # what a comma puts into another act is left out too: l.r. Liguria 16/2009, art. 15; 6/2009, art. 55; l.r. Trentino-Alto Adige 1/2013
    ([ABROGATO, comma("(Omissis) .", "Inserisce il comma 4 bis nell' art. 9 della L.R. 28 ottobre 2008, n. 39 .", n="2.")], []),
    ([ABROGATO, comma("Il comma 1 dell'articolo 9 della legge regionale 24 dicembre 2008, n. 44 è abrogato;", n="2.")], []),
    ([ABROGATO, comma("", "Abroga il comma 1-bis dell’art. 4 della l.r. 4 gennaio 1993, n. 1.", n="2.")], []),
    ([ABROGATO, comma("", "Abroga il comma 1-bis dell’art. 4 della l.r. 4 gennaio 1993, n. 1.")], []),
    # l.r. Lazio 10/2001, art. 257; l.r. Sardegna 36/1994, art. 26
    ([ABROGATO, comma("Al comma 1 dell’articolo 2 della l.r. 52/1994 e successive modifiche, le parole << Omissis>>, sono sostituite dalle "
                      "seguenti: << Omissis >>.", n="2.")], []),
    (["Modifiche alla legge regionale 5 maggio 1983, n. 1 - Norme in materia di contabilità.",
      comma("... .", "Aggiunge i commi 3 e 4 all'art. 29, L.R. 5 maggio 1983, n. 11.", n="1."), {**ABROGATO, "n": "2."}], []),
    # l.p. Trento 18/2011, art. 15
    ([comma("", n="1."), comma("", "abrogato", n="2.", x=True), comma("", "abrogato", n="3.", x=True)],
     ["Il comma 1 modifica l'art. 18 della l.p. 28 marzo 2009, n. 2; il testo delle modifiche, quindi, è riportato in quest'ultimo articolo.",
      "I commi 2 e 3 sono stati abrogati dall’art. 38 della l.p. 7 agosto 2026, n. 6."]),
    # a short comma without its full stop: l.r. Puglia 31/2023, art. 2
    ([ABROGATO, comma("La Giunta regionale adotta tutti gli atti necessari al fine di perfezionare la costituzione della Fondazione", n="2.")], []),
    # a first comma without a number is not a heading: l.r. Piemonte 32/1982, art. 37; r.r. Puglia 1/1987, art. 3
    (["L'organizzazione e le modalità di nomina delle guardie ecologiche volontarie di cui all'art. 36, saranno stabilite nel Regolamento.",
      {**ABROGATO, "n": "[2]"}], []),
    (["Lesercizio finanziario del Consiglio coincide con lanno solare, in osservanza di quanto previsto dallart. 5 della L.R. 17/1977.",
      comma("[Per le riscossioni la chiusura dei conti è protratta al 31 gennaio successivo] .", n="", x=True)], []),
])
def test_an_article_stands_with_one_of_its_commi(commi, notes):
    a = law(article(1, STANDS), article(2, *commi, notes=notes))
    assert ON.read(a, {}) == a


def test_a_bracket_that_nothing_opened_closes_its_own_comma():
    """R.r. Puglia 5/2015, art. 15."""
    a = law(article(1, comma("Si procede alla revoca dell’esercizio del pascolo per subconcessione.", n="1."),
                    comma("Intervenuta la revoca non si potrà procedere all’esercizio del pascolo per un periodo non inferiore ad anni tre.]",
                          "Comma soppresso dal R.R. n. 6/2022. art. 6, comma 1.", n="2.")))
    assert gone_commi(a) == [("1", "2")] and not gone(a)


# --- what the converter marks and a note does not ---

DOTS = "............................................................................"


@pytest.mark.parametrize("note, commi, left", [
    # l.r. Marche 21/1994, art. 40, whose comma 5 six laws cite; 7/1999, art. 40
    ("Il comma 1 modifica la denominazione del capitolo 3111112 dello stato di previsione della spesa, istituito con l.r. 27 dicembre 1993, n. "
     "37. Il comma 2 modifica il quarto comma dell'art. 57, l.r. 30 aprile 1980, n. 25. Il comma 3 sostituisce il secondo comma dell'art. 1, "
     "l.r. 14 marzo 1994, n. 8.", [DOTS, DOTS, DOTS, STANDS], []),
    ("Così modificato dall'art. 48, l.r. 9 giugno 2006, n. 5. Il comma 1 sostituisce il comma 2 dell'art. 13, l.r. 13 aprite 1995, n. 50. Il "
     "comma 3 sostituisce il comma 2 dell'art. 26, l.r. 23 gennaio 1996, n. 4.", [DOTS, STANDS, DOTS, "(Abrogato)"], ["4"]),
    ("I commi 1 e 2 aggiungono due commi all'art. 3, l.r. 26 dicembre 1983, n. 41.", [DOTS, DOTS, DOTS], ["3"]),
    ("Il terzo comma eleva a lire 150.000.000 il limite di cui al primo e quarto comma dell'art. 13, l.r. 11 ottobre 1976, n. 31.",
     [DOTS, STANDS, DOTS], ["1"]),  # 17/1979, art. 24
    ("Il comma 1 è stato abrogato prima dall'art. 10, l.r. 10 agosto 1998, n. 31, poi dall'art. 34, l.r. 9 novembre 1998, n. 38.",
     [DOTS, STANDS], ["1"]),  # 16/1990, art. 29
    ("Così modificato dall'art. 2, l.r. 18 aprile 2019, n. 8.", [DOTS, STANDS], ["1"]),  # 24/1985, art. 3
    # abrogated after it had amended another act
    ("Il comma 1 sostituisce il comma 2 dell'art. 13, l.r. 13 aprile 1995, n. 50. Il comma 1 è stato abrogato dall'art. 34, l.r. 38/1998.",
     [DOTS, STANDS], ["1"]),
    # words between the comma and what it does: 11/1995, art. 4; 2/2015, art. 2; 20/2022, art. 15; 4/2007, art. 16
    ("Il comma 2, modificato dall'art. 1, l.r. 15 ottobre 1996, n. 43, sostituisce l'allegato alla l.r. 22 agosto 1988, n. 35.", [STANDS, DOTS], []),
    ("Il comma 1, per effetto delle disposizioni del comma 2, modifica gli importi dell'art. 11 e del comma 1 dell'art. 15, l.r. 30 dicembre 2014, "
     "n. 37.", [DOTS, STANDS], []),
    ("Il comma 1, lettere a), b), c), d), e) ed f), aggiunge la lett. c bis) al comma 1, sostituisce il comma 4", [DOTS, STANDS], []),
    ("Il comma 2, fatto salvo quanto disposto al comma 3 del presente articolo: - modifica: il comma 2 dell’art. 8, l.r. 5 settembre 1992, n. 46",
     [STANDS, DOTS], []),
    # words of that kind before a repeal
    ("Il comma 1, modificato dall'art. 1, l.r. 15 ottobre 1996, n. 43, è stato abrogato dall'art. 34, l.r. 9 novembre 1998, n. 38. Il comma 2 "
     "modifica il comma 1 dell'art. 2, l.r. 30 giugno 1997, n. 40.", [DOTS, DOTS], ["1"]),
    # another verb, one with a slip, and none: 34/1996, art. 14; 13/2015, art. 7; 25/1996, art. 10
    ("Il comma 2 conferma l'abrogazione della l.r. 11 luglio 1977, n. 26.", [STANDS, DOTS], []),
    ("Il comma 1 sostitutisce la lett. b) del comma 2 dell'art. 12, l.r. 5 gennaio 1995, n. 7.", [DOTS, STANDS], []),
    ("Il comma 3 il comma 2 dell'art. 2, l.r. 29 agosto 1994, n. 36. Il comma 4 aggiunge il comma 2 bis all'art. 2, l.r. 29 agosto 1994, n. 36.",
     [STANDS, STANDS, DOTS, DOTS], []),
    # what was repealed is another act, which the comma repeals or speaks of: r.r. Marche 8/2015, art. 38
    ("Il comma 2 abroga il r.r. 27 giugno 2011, n. 4.\n(n.d.r.: il comma 7 di questo articolo riporta il riferrimento al r.r. 28 febbraio 2005, n.1, "
     "che è stato abrogato dall'art. 28, l.r. 2 aprile 2012, n. 5)", [STANDS, DOTS], []),
])
def test_a_comma_that_amends_another_act_was_not_repealed(note, commi, left):
    """The converter marks each comma that the site of the Marche shows as dots."""
    a = law(article(1, *(comma(t, n=f"{i}.", **({"x": True} if t in (DOTS, "(Abrogato)") else {})) for i, t in enumerate(commi, 1)), notes=[note]))
    assert [n for _, n in gone_commi(a)] == left


def test_a_comma_of_dots_in_an_article_without_a_note_was_not_repealed():
    """The site has a note on each article that another act has changed: l.r. Marche 15/2017, art. 15, "Modifica della l.r. 5/2006"."""
    a = law(article(15, comma(DOTS, n="1.", x=True), comma(STANDS, n="2.")))
    assert gone_commi(a) == []
    a = law(article(15, comma("(Abrogato)", n="1.", x=True), comma(STANDS, n="2.")))
    assert gone_commi(a) == [("15", "1")]


# --- the whole act ---

@pytest.mark.parametrize("note", [
    "La presente legge è stata abrogata dall'art. 1, legge regionale 24 gennaio 1956, n. 40.",  # l.r. Sardegna 2/1952
    "L'intero testo della presente legge è stato abrogato dall'art. 9, comma 12, secondo periodo, legge regionale 24 febbraio 2006, n. 1.",
    "Legge abrogato dall’art. 89, comma 3, lettera d), legge regionale 23 ottobre 2023, n. 9, a decorrere dal 24 ottobre 2023",  # 6/1969
    "Il presente provvedimento è stato abrogato dall'art. 4, comma 4, legge regionale 20 ottobre 2016, n. 24, e dal relativo allegato A",
    "Il presente regolamento è stato interamente corretto con avviso di rettifica pubblicato nel BURP n. 119/2008.Il presente regolamento è da "
    "considerarsi implicitamente abrogato dal Reg. reg. 1/2009",  # r.r. Puglia 9/2008
    "Legge abrogata dalla l.r. 22/2019, art. 37, comma 1.",  # l.r. Puglia 37/1985
])
def test_a_note_on_every_article_says_that_the_law_was_repealed(note):
    a = ON.read(law(article(1, "[" + STANDS + "]", notes=[note]), article(2, comma(STANDS, note)), article(3, "[" + STANDS + "]")), {})
    assert a["status"] == "repealed" and "abrogat" in a["status_note"] and a["status_note"] in note


@pytest.mark.parametrize("note", [
    # with a part that is kept: l.r. Calabria 10/1998; l.r. Campania 13/1998; l.r. Sardegna 17/1950
    "Il presente provvedimento è stato abrogato dall'art. 3, comma 1, l.r. 10 agosto 2011, n. 28, in relazione all'allegato B, n. 16), della "
    "stessa legge, ad eccezione dei commi 5, 7 e 8.",
    "L'intero testo della presente legge è stato abrogato dall'articolo 1, comma 169, della legge regionale 7 agosto 2014, n. 16: \"Interventi "
    "di rilancio e sviluppo dell'economia regionale\" ad eccezione del comma 1 dell'articolo 4 e dell'alinea del comma 1 dell'articolo 5",
    "La presente legge è stata abrogata dall'art. 44, L.R. 17 maggio 1999, n. 17, a decorrere dalla data di entrata in vigore della suddetta "
    "legge, per la parte riguardante lo sport.",
    "Legge già abrogata dall' art. 18 della l.r. 6/88, è stata richiamata in vigore dalla l.r. 10/93.",  # l.r. Puglia 21/1979
    "La legge regionale 23 luglio 1983, n. 55 è stata abrogata dall'articolo 22, comma 2 della legge regionale 27 febbraio 2004, n. 2",
])
def test_a_note_on_every_article_may_leave_the_law(note):
    a = law(article(1, STANDS, notes=[note]), article(2, comma(STANDS, note)))
    assert ON.read(a, {}) == a


def test_a_note_without_a_subject_may_be_on_the_law():
    """L.r. Puglia 20/1999: "Abrogata", under every article. On a comma it is a letter that was repealed."""
    note = "Abrogata dalla l.r.4/2013, art.27, comma 1, lett. ì bis, aggiunta dalla l.r. 23/2018, art. 5, comma 1."
    a = law(article(1, STANDS, notes=[note]), article(2, STANDS, notes=[note]))
    assert ON.read(a, {})["status_note"] == note
    a = law(article(1, comma(STANDS, note)), article(2, comma(STANDS, note)))
    assert ON.read(a, {}) == a


def test_a_note_on_the_law_says_it_of_what_the_source_strikes():
    """L.r. Calabria 10/1998, repealed but for some of its commi: the others are in brackets."""
    note = ("Il presente provvedimento è stato abrogato dall'art. 3, comma 1, l.r. 10 agosto 2011, n. 28, in relazione all'allegato B, n. 16), "
            "della stessa legge, ad eccezione del comma 3.")
    struck = "[" + STANDS + "]"
    a = law(article(1, STANDS), article(2, comma(struck, n="1."), comma(STANDS, n="3."), comma(LEFT_OUT, n="4."), notes=[note]),
            article(3, struck, notes=[note]), article(4, LEFT_OUT, notes=[note]))
    assert gone(a) == ["3"] and gone_commi(a) == [("2", "1")]
    assert ON.read(a, {})["parts"][0]["articles"][2]["note"] == note


def test_a_comma_with_a_note_of_another_kind_keeps_it_and_takes_the_one_on_its_repeal():
    """L.r. Calabria 10/1998, art. 7: the act that repealed a comma is read from the notes of the comma."""
    own = "Importo così corretto con avviso di errata corrige pubblicato nel B.U. 16 gennaio 1999, n. 2."
    note = ("Il presente provvedimento è stato abrogato dall'art. 3, comma 1, l.r. 10 agosto 2011, n. 28, in relazione all'allegato B, n. 16), "
            "della stessa legge, ad eccezione dei commi 5, 6, 7, 8 e 9.")
    a = law(article(7, comma(STANDS, n="5."), comma("[" + STANDS + "]", own, n="11."), notes=[note]))
    commi = ON.read(a, {})["parts"][0]["articles"][0]["c"]
    assert not commi[0].get("x") and commi[1]["x"] and commi[1]["notes"] == [own, note]


def test_a_note_on_the_law_at_its_end_is_not_on_the_last_article():
    """L.r. Lazio 56/1985: "[" opens its first article and "]" closes its last, but the start of its repeal depends on an event."""
    note = "Legge abrogata dall'articolo 7 della legge regionale 4 dicembre 2008, n. 21."
    a = law(article(1, "[" + STANDS), article(2, STANDS), article(3, "Le spese gravano sul bilancio.", comma("Agli oneri si provvederà con legge.]", note)))
    assert not gone(a) and ON.read(a, {})["status"] == "live"


def test_a_note_on_one_article_does_not_repeal_the_law():
    """L.r. Puglia 22/2019, art. 37, repeals three articles of l.r. 21/2004, whose note says "Legge abrogata"."""
    note = "Legge abrogata dalla l.r. 22/2019, art. 37, comma 2."
    a = law(article(1, STANDS), article(2, STANDS, notes=[note]))
    assert ON.read(a, {}) == a
    # unless someone read the repealing law, and found the whole law in it (data/region-repeal-reviews.json)
    b = ON.read(a, {a["key"]: note})
    assert (b["status"], b["status_note"]) == ("repealed", note)


# --- a note on the law itself ---

ON_THE_LAW = [  # over the articles, which the source keeps in full
    "Abrogata dalla L.R. 17 agosto 1984, n. 41, art. 90, comma 1",  # l.r. Umbria 34/1975
    "Abrogata. dalla L.R. 17 agosto 1984, n. 41, art. 90, comma 1",  # l.r. Umbria 45/1977
    "Abrogata dalla L.R. 25 gennaio 2005, n. 1, art. 15, comma 1. Le disposizioni di cui agli allegati A, B, C, D, E, restano in vigore fino "
    "alla emanazione del regolamento previsto dall'art. 12, L.R. 1/2005",  # l.r. Umbria 34/1990
    # a part that was kept, before the rest went: l.r. Umbria 40/1975
    "Restano in vigore solo gli artt. 33, 39 e 42. Vedi L.R. 10 aprile 1995, n. 28, art. 28. Abrogata dalla L.R. 22 febbraio 2005, n. 11, "
    "art. 73, comma 1, lett. b).",
    # what still applies to what was done before is no part of the law that is kept: l.r. Liguria 33/1975, 61/1978, 9/1980, 40/1977, 33/1996
    "Abrogata dall' art. 34 della L.R. 27 dicembre 2011, n. 37 . Il comma 2 dello stesso art. 34 dispone che continua a trovare applicazione "
    "per i rapporti sorti nel periodo della sua vigenza e per l'esecuzione degli accertamenti dell'entrata e degli impegni di spesa assunti",
    "Legge abrogata dall' art. 36 della L.R. 31 ottobre 2006, n. 33 , a decorrere dalla data di approvazione del primo Programma annuale di "
    "cui all'art. 11 e salvo quanto previsto dall'art. 8 e dall'art. 32 della stessa L.R. 33/2006. Tale programma è stato approvato con "
    "deliberazione della Giunta regionale 19 giugno 2008, n. 696. Vedi anche la l.r. 24/2019.",
    "Legge regionale abrogata dall'art. 82 della L.R. 2 aprile 2015, n. 11 salvo quanto stabilito in via transitoria agli articoli 79, 80 e "
    "81 della medesima legge.",
    "Legge abrogata, salvo norma transitoria, dall' art. 45 della L.R. 24 febbraio 1995, n. 12 .",
    "Legge già abrogata dall' art. 21 della L.R. 10 agosto 2004, n. 14 e ulteriormente abrogata dall' art. 32 della L.R. 4 ottobre 2006, n. 28 "
    "alla data di soppressione delle APT. Tale data è stata fissata al 31 dicembre 2006 dall'articolo 3 della l.r. 18/2005. Vedi anche la "
    "l.r. 24/2019.",  # l.r. Liguria 50/1988
    "Secondo quanto disposto dall'articolo 3 della l.r. 29/2013 la presente legge è abrogata dalla data di entrata in vigore dell'ultima delle "
    "tre leggi regionali di approvazione del nuovo accordo tra le Regioni Piemonte, Liguria e Valle d'Aosta per le modalità di gestione, "
    "organizzazione e funzionamento dell'Istituto Zooprofilattico Sperimentale. Vedi anche la l.r. 24/2019 che ne dispone l'abrogazione "
    "espressa.",  # l.r. Liguria 20/2001
    # a regulation: r.r. Liguria 2/1994, 1/1984; r.r. Marche 1/2012; r.r. Piemonte 6/2015
    "Abrogato dall' art. 14 del R.R. 17 maggio 2011, n. 2 , fatto salvo quanto previsto al comma 2 dello stesso art. 14, R.R. 2/2011.",
    "Regolamento abrogato dall'art. 31 del D.P.G.R. 19 novembre 2002, n. 7 /REG., con effetto a decorrere dalla data indicata dall' art. 32 "
    "dello stesso D.P.G.R. n. 7/2002 .",
    "Prima modificato dal r.r. 14 aprile 2014, n. 1, poi abrogato dall'art. 23, l.r. 29 settembre 2026, n. 12. Ai sensi del comma 3 dell'art. "
    "23, l.r. 29 settembre 2026, n. 12, le disposizioni abrogate con la medesima legge continuano ad applicarsi ai rapporti sorti in base alle "
    "disposizioni medesime nel periodo della loro vigenza.",
    "Il presente regolamento è stato abrogato dal terzo comma dell'art. 25 della l.r. 9 del 2019",
    "la presente legge è stata completamente abrogata dall'art.13, comma 1, L.R. 6 luglio 2016, n. 13;",  # l.r. Basilicata 21/1996
    "legge totalmente abrogata dall'art.15, comma 1, L.R. 13 marzo 2019, n. 4.",  # l.r. Basilicata 3/2018
]


@pytest.mark.parametrize("note", ON_THE_LAW)
def test_a_note_on_the_law_says_that_it_was_repealed(note):
    a = ON.read(law(article(1, STANDS), article(2, STANDS), notes=["Pubblicata nel B.U. 6 maggio 1988, n. 84.", note]), {})
    assert (a["status"], a["status_note"]) == ("repealed", note)


def test_the_note_on_the_law_may_stand_where_the_source_gives_its_state():
    """L.r. Calabria 1/1994: the site says that it is in force, and puts the note there."""
    note = "Legge abrogata dall’art. 5 della L.R. 30 marzo 2001, n. 6"
    a = ON.read(law(article(1, STANDS), status_note=note), {})
    assert (a["status"], a["status_note"]) == ("repealed", note)


@pytest.mark.parametrize("note", [
    # the repeal was undone: l.r. Umbria 17/1979, 24/1991, 24/1997
    "La presente legge era stata in un primo momento abrogata dall'art. 13 , comma 1, lett. e), della L.R. 15 novembre 1999, n. 30. "
    "Successivamente la suddetta lett. e) è stata abrogata dall'art. 9, comma 1, L.R. 20 gennaio 2000, n. 5, con la conseguenza che è "
    "ripristinata la vigenza della presente legge, come disposto dal comma 2 dello stesso art. 9",
    "La presente legge era stata, in un primo momento, abrogata dall'art. 10, lett. ss), L.R. 15 novembre 1999, n. 30, a sua volta modificata "
    "dall'art. 1, com-ma 1, L.R. 16 luglio 2001, n. 16, con l'effetto, espressamente sancito dal comma 2 del citato art. 1, di ripristinare la "
    "vigenza dell'art. 10 della presente legge",
    "Il presente provvedimento è stato abrogato dall'art. 410, comma 1, lettera bbb), L.R. 9 aprile 2015, n. 11. Successivamente l'art. 73, "
    "comma 9, della L.R. 17 agosto 2016, n. 10, ha disposto l'abrogazione della lettera bbb) dell'art. 410, comma 1, della sopracitata L.R. n. "
    "11/2015, con conseguente reviviscenza del presente provvedimento, a decorrere dal 30 aprile 2015.",
    # it has not come yet: l.p. Trento 62/1973
    "Legge abrogata dall'art. 42, comma 5 della l.p. 16 giugno 2006, n. 3; l'efficacia dell'abrogazione, però, è subordinata al verificarsi "
    "della condizione indicata nello stesso comma; fino al verificarsi della condizione, quindi, la legge resta in vigore.",
    # it left some articles, and the text shows which: l.p. Trento 7/1986, 30/1983, 27/1988, 16/1985; l.r. Marche 26/1996, 20/2001; Liguria 12/1994
    "Legge abrogata dall'art. 29 e allegato A, n. 16 della l.p. 29 dicembre 2016, n. 19, fatta eccezione per gli articoli 7, 8, 11 e 18.",
    "Legge abrogata dall'art. 29 e allegato A, n. 10 della l. p. 29 dicembre 2016, n. 19; questi ha eccettuato dall'abrogazione il solo art. 6",
    "Questa legge è stata abrogata dall'art. 38 della l.p. 13 dicembre 1999, n. 6; il solo art. 13 è stato escluso dall'abrogazione.",
    "Legge abrogata dall'art. 14 della l.p. 18 aprile 1995, n. 5. Ai sensi del medesimo articolo devono ritenersi ancora vigenti, però, l'art. "
    "14 e la seconda colonna delle sanzioni previste dalla tabella A",
    "Abrogata dall'art. 49, l.r. 8 agosto 2022, n. 19, escluso l'art. 4.",
    "Abrogata dall'art. 46, l.r. 30 luglio 2021, n. 18, fatto salvo il comma 15 dell'art. 40 di questa legge regionale.",
    "Abrogata dall'art. 57 della L.R. 6 luglio 2020, n. 12, fatto salvo l'art. 22 e fatto salvo quanto previsto dall’articolo 8 della legge "
    "regionale 27 dicembre 2016, n. 33",
    # some of its rules: l.r. Puglia 14/1988, 11/1998
    "La presente legge, prima modificata dalla l.r. 39/95, e' stata abrogata dall'art. 20 della l.r. 30 novembre 2000, n. 18 nelle parti con "
    "essa incompatibili. L’art. 20 della l.r. 18/2000 così dispone: “E’ abrogata la legge regionale 26 aprile 1988, n. 14 \"Organizzazione della "
    "funzione regionale di protezione civile\"",
    "(*) Legge abrogata dall'art. 20 della l.r. 30 novembre 2000, n. 18 \"Conferimento di funzioni e compiti amministrativi in materia di boschi "
    "e foreste\", nelle parti concernenti la disciplina delle competenze in materia di boschi e foreste. La l.r.18/2000 art. 20, comma 1 ha "
    "abrogato presente legge nelle parti concernenti la disciplina delle competenze in materia di boschi e foreste.",
    # what the editors make of it, where no act says so: l.r. Basilicata 16/1988, 27/1995; l.r. Calabria 9/1994
    "L’Esab è stato posto in liquidazione dall’art.1, L.R. 7 agosto 1996, n. 38; la presente legge seppure non espressamente abrogata ha "
    "esaurito la propria efficacia.",
    "VEDI: la presente legge è da considerarsi implicitamente abrogata dall'art. 37, L.R. 4 marzo 1997, n. 11 che ha abrogato la L.R. 18 "
    "dicembre 1989, n. 34.",
    "La presente legge è da intendersi implicitamente abrogata, per effetto dell’abrogazione della L.R. 9 aprile 1990, n. 17",
    # another act, or a part: l.r. Sardegna, the state of every law in force; l.r. Piemonte 54/1975, 1/1987; l.r. Umbria 35/1994
    "non risulta abrogata: la vigenza è approssimata",
    "La l.r. 18/1984 ha abrogato le norme di finanziamento, programmazione, procedurali e di istituzioni di organi consultivi della presente "
    "legge, limitatamente alle competenze ai medesimi attribuite in materia di opere e lavori pubblici e di interesse pubblico.",
    "Sono abrogate le disposizioni riferite agli immigrati extra-comunitari contenute nella l.r. 1/1987 in contrasto con quanto disposto dalla "
    "l.r. 64/1989.",
    "Tabella parzialmente abrogata dall'art. 43, L.R. 22 aprile 1997, n. 15, limitatamente alla dotazione organica della qualifica dirigenziale "
    "e successivamente abrogata dall'art. 6, della L.R. 4 novembre 2011, n. 12.",
])
def test_a_note_on_the_law_may_leave_it_in_force(note):
    for a in (law(article(1, STANDS), notes=[note]), law(article(1, STANDS), status_note=note)):
        assert ON.read(a, {}) == a


def test_a_law_may_stand_whatever_its_note_says():
    """L.r. Piemonte 32/1978: the note leaves out what stands, and the source marks each of the other articles as repealed."""
    a = law(article(5, STANDS), article(18, STANDS), status_note="La legge è stata abrogata dal primo comma dell'art. 24 della l.r. 9/1984, salvo quanto "
            "previsto dagli artt. 6, quarto comma e 15 ultimo comma della stessa legge.")
    assert ON.read(a, {})["status"] == "repealed"
    assert ON.read(a, {a["key"]: ""}) == a  # under "stands" in data/region-repeal-reviews.json


def test_a_law_stands_where_its_note_leaves_an_article_in_force():
    """L.r. Calabria 8/2003: the note is read to its end, and its article 20 was amended in 2026."""
    a = law(article(20, STANDS), status_note="Legge abrogata dall’art. 23, comma 1, lett. a) della l.r. 16 maggio 2013, n. 24, ad eccezione\ndell’art. 20, "
            "per effetto dell’art. 1, comma 1 della l.r. 18 dicembre 2013, n. 51")
    assert ON.read(a, {}) == a


# --- a text that the source keeps in full, where the repeal was read in the act that the note names ---

def test_an_article_read_as_repealed_is_gone_with_its_text():
    """L.r. Lazio 52/1982: l.r. 1/1991, art. 11, repeals the articles that the site still shows. A part of the law with numbers of
    its own, an annex, has other articles 1 and 2."""
    note = ("Articolo abrogato dall' articolo 11, comma 3 della legge regionale 12 gennaio 1991, n. 1, con effetto a decorrere dalla data di "
            "esecutività delle deliberazioni della Giunta regionale concernenti il sistema tariffario di cui al comma 1 e 2 del medesimo articolo 11.")
    a = law(article(1, STANDS, notes=[note]), article("2 bis", STANDS), article(3, STANDS))
    a["parts"].append({"name": "Allegato A", "articles": [article(1, STANDS)]})
    assert ON.read(a, {}) == a
    b = ON.read(a, {}, {(1, 0): note, (2, 2): "Articolo abrogato."})
    assert [(x["n"], x.get("note")) for p in b["parts"] for x in p["articles"] if x.get("x")] == [("Art. 1", note), ("Art. 2 bis", "Articolo abrogato.")]
    assert b["status"] == "live" and ON.read(b, {}, {(1, 0): note, (2, 2): "Articolo abrogato."}) == b


def test_a_comma_read_as_repealed_is_gone_with_its_text():
    """L.r. Lazio 26/2007, art. 38, c. 4: l.r. 12/2011 repeals the comma that the site still shows with this note. The other
    commi of the article stand, and so do those with the same number elsewhere."""
    note, before = "Comma abrogato dall'articolo 1, comma 52, lettera b), della legge regionale 13 agosto 2011, n. 12", "Comma modificato dalla l.r. 14/2008"
    a = law(article(38, comma(STANDS, n="1."), comma(STANDS, before, note, n="4."), comma(STANDS, n="4 bis.")), article(39, comma(STANDS, n="4.")))
    a["parts"].append({"name": "Allegato A", "articles": [article(38, comma(STANDS, n="4."))]})
    assert ON.read(a, {}) == a
    b = ON.read(a, {}, {(38, 0, 4, 1): note, (39, 0, 9, 1): note})
    assert [(x["n"], c["n"], c["notes"]) for p in b["parts"] for x in p["articles"] for c in x["c"] if c.get("x")] == [("Art. 38", "4.", [note, before])]
    assert not any(x.get("x") for p in b["parts"] for x in p["articles"]) and ON.read(b, {}, {(38, 0, 4, 1): note}) == b
    c = ON.read(a, {}, {(38, 0, 1, 1): note, (38, 0, 4, 1): note, (38, 0, 4, 2): note})
    assert [(x["n"], x["note"]) for x in c["parts"][0]["articles"] if x.get("x")] == [("Art. 38", note)]  # with all its commi


# --- the square brackets of Basilicata, mostly without a note ---

COURT = ("la Corte costituzionale, con sentenza 18-30 luglio 2012, n. 211 (Gazz. Uff. 8 agosto 2012, n. 32 - Prima serie speciale), ha dichiarato, "
         "tra l'altro, l'illegittimità costituzionale del presente articolo.")  # l.r. Basilicata 17/2011, art. 31


@pytest.mark.parametrize("commi", [
    ["[La Giunta regionale, sentito l'esecutivo della Commissione, delibera i contributi.", STANDS,
     "I contributi sono cumulabili con analoghi contributi disposti da altre leggi.]"],  # l.r. 6/1990, art. 19
    ["[La presente disciplina ha una validità temporale fino al 31 dicembre [20].", STANDS + "] (20 bis)"],  # l.r. 25/2009, art. 10
])
def test_an_article_in_brackets_was_repealed(commi):
    a = ON.struck(law(article(1, STANDS), article(2, *commi)))
    assert [bool(x.get("x")) for x in a["parts"][0]["articles"]] == [False, True] and a["status"] == "live"


def test_a_comma_in_brackets_was_repealed():
    """L.r. Basilicata 22/1988, art. 15; 31/2008, art. 10, where the bracket opens in one comma and closes in the next."""
    a = ON.struck(law(article(1, comma(STANDS, n="1."), comma("[I sostegni sono erogati secondo il Piano annuale.] (12)", n="2."),
                              comma("[Il comma 2 dell'articolo 3 della L.R. n. 9/2007 è sostituito dal seguente:", n="3."),
                              comma("\"2. " + STANDS + "\"]", n="4."), comma("La Giunta [regionale] provvede.", n="5."))))
    x = a["parts"][0]["articles"][0]
    assert not x.get("x") and [c["n"] for c in x["c"] if c.get("x")] == ["2.", "3.", "4."]


def test_the_words_of_a_numbered_comma_before_the_brackets_are_no_heading():
    """L.r. Basilicata 4/1972, art. 4; 39/2017, art. 5; 9/2016, art. 9; 24/2007, art. 19; 26/2007, art. 8; 30/2016, art. 20."""
    a = ON.struck(law(
        article(4, comma("[La vigilanza sulla regolare esecuzione del servizio di tesoreria regionale spetta ad un componente della Giunta regionale "
                         "all'uopo delegato dalla Giunta stessa.]", "comma abrogato dall'art. 33, comma 3, L.R. 2 febbraio 2006, n. 1.", n="1.", x=True),
                comma("E' fatto obbligo a chiunque spetti di osservarla e farla osservare come legge della Regione Basilicata.", n="2.")),
        article(5, comma("Dall’applicazione delle disposizioni del presente capo non derivano nuovi o maggiori oneri, né minori entrate a carico del "
                         "bilancio regionale.", n="1."), comma("[" + STANDS + "]", n="2."), comma("[" + STANDS + "] (11)", n="3.")),
        article(9, comma(STANDS, n="3."), comma("Il Revisore unico dei conti dura in carica 3 anni [e comunque non oltre la durata della legislatura "
                                                "regionale nella quale è stato nominato.] (10)", n="4.")),
        article(19, comma(STANDS, n="3 bis."), comma("L’Ente gestore verifica il possesso dei requisiti e la veridicità delle dichiarazioni rese ai sensi "
                                                     "della normativa vigente. (71) [3bis [38]. " + STANDS + "] (58)", n="3 ter.")),
        article(8, comma("La presente legge regionale sarà pubblicata sul Bollettino Ufficiale della Regione.", n="1."),
                comma("[E' fatto obbligo a chiunque spetti di osservarla e di farla osservare come legge della Regione Basilicata.] [7]", n="2.")),
        article(20, comma(STANDS, n="1."), comma("E’ fatto obbligo a chiunque spetti di osservarla e farla osservare come legge della Regione Basilicata. "
                                                 "ALLEGATI TESTI OMESSI Allegato 1 Allegato 2 (23) Allegato 3 (23) [Allegato 7]", n="2.")),
        article(21, comma("[" + STANDS + "]\nCAPO III\nDISPOSIZIONI FINALI", n="1."))))  # the title after it: l.r. 3/2024, art. 12
    marks = [(x["n"][5:], bool(x.get("x")), [c["n"] for c in x["c"] if c.get("x")]) for x in a["parts"][0]["articles"]]
    assert marks == [("4", False, ["1."]), ("5", False, ["2.", "3."]), ("9", False, []), ("19", False, []), ("8", False, ["2."]), ("20", False, []), ("21", True, [])]


@pytest.mark.parametrize("x", [
    article(2, comma("[" + STANDS + "]", n="1.", notes=[COURT]), comma(STANDS, n="2.")),
    article(2, "[" + STANDS + "]", notes=[COURT]),
    # "[10]" is the sign of a note: l.r. Basilicata 8/2014, art. 42
    article(2, comma(STANDS, n="1."), comma(CLOSING[1] + "\nALLEGATO UNICO\nALLEGATI OMISSIS [10].", n="2.")),
    article(2, "Il programma è approvato dal Consiglio regionale. [3 bis]"),
])
def test_what_the_brackets_hold_may_not_have_been_repealed(x):
    a = law(article(1, STANDS), x)
    assert ON.struck(a) == a


def test_a_law_with_all_its_articles_in_brackets_was_repealed():
    """L.r. Basilicata 37/2015, which l.r. 1/2020, art. 39, repeals: one of its articles had gone before."""
    struck = "[" + STANDS + "]"
    a = ON.struck(law(article(1, struck), article(2, STANDS, x=True, note="Abrogato dalla l.r. 5/2016"), article(3, struck, notes=[COURT])))
    assert (a["status"], a["status_note"]) == ("repealed", "")
    a = law(article(1, struck, notes=[COURT]), article(2, struck, notes=[COURT]))
    assert ON.struck(a) == a  # annulled, and no act repealed it
    for a in (law(article(1, struck), status="repealed"), law(article(1, struck), status="")):
        assert ON.struck(a) == a


OF_1974 = ("La presente legge è stata abrogata per effetto sia dall'art. 6, L.R. 29 agosto 1983, n. 26 che dell'art. 23, L.R. 2 settembre 1983, n. 30, "
           "le quali hanno abrogato la L.R. 22 giugno 1973, n. 17")


@pytest.mark.parametrize("found, notes, kept", [
    # an act that repealed an article or a comma of the law: l.r. 26/1977, 18/1978, 29/1981
    ("articolo abrogato dall'art. 36, L.R. 14 marzo 1988, n. 11;", [], ""),
    ("comma abrogato dall'art. 1, lettera a), L.R. 31 agosto 1995, n. 58;", [], ""),
    ("articoli abrogati dall’art.7, L.R. 18 agosto 1983, n. 21;", ["legge totalmente abrogata dall’art. 35, L.R. 27 luglio 1998, n. 22."], 0),
    # what the law itself repeals: l.r. 1/2000; the state of another law: l.r. 12/1987
    ("1. La L.R. 16 luglio 1993, n. 38 e la L.R. 3 gennaio 1997, n. 2 sono abrogate.]",
     ["legge totalmente abrogata dall’art. 33, comma 1, L.R. 24 marzo 2026, n. 5."], 0),
    ("VEDI, anche, la L.R. 16 gennaio 1995, n. 5, poi abrogata, al pari della presente legge, dall'art. 17, L.R. 5 aprile 2000, n. 2",
     ["VEDI, anche, la L.R. 16 gennaio 1995, n. 5, poi abrogata, al pari della presente legge, dall'art. 17, L.R. 5 aprile 2000, n. 2",
      "legge totalmente abrogata dall'art. 17, comma 1, L.R. 5 aprile 2000, n. 28."], 1),
    # the note on the law, and words that no other note says better: l.r. 4/1974, 9/1992
    (OF_1974, [OF_1974], OF_1974),
    ("testo non trovato nella banca dati: solo nell'elenco per anno (Testo = Abrogato)", [],
     "testo non trovato nella banca dati: solo nell'elenco per anno (Testo = Abrogato)"),
])
def test_the_note_of_a_repealed_law_is_on_its_own_repeal(found, notes, kept):
    """For a law that the Council lists as repealed the converter keeps the first words of its page with "abrogat"."""
    a = law(article(1, STANDS), status="repealed", status_note=found, notes=notes)
    assert ON.struck(a) == {**a, "status_note": notes[kept] if isinstance(kept, int) else kept}


# --- words struck within what stands ---

def struck(*commi, **more):
    """What the brackets strike in each comma of an article."""
    x = article(1, *commi, **more)
    return ["|".join(c["t"][start:end] for start, end in places) for c, places in zip(x["c"], ON.struck_words(x))]


def test_the_words_that_a_source_strikes_within_an_article():
    words = "[ai sensi dell’articolo 22, comma 2, lettera c), dello Statuto.]"
    assert struck("Il PEAR è approvato dal Consiglio regionale " + words) == [words]  # l.r. Puglia 25/2012, art. 3
    # from one comma to another: l.r. Basilicata 17/2011, art. 31, which the Constitutional Court annulled
    whole = ["[La legge regionale 7 giugno 2011, n.10, è abrogata.", "Vige nuovamente l’articolo 12 della legge regionale 3 maggio 2002, n. 16.]"]
    assert struck(*whole, STANDS) == [*whole, ""]
    # from the number of the comma: l.r. Umbria 9/2002, art. 13; from the heading: l.r. Piemonte 20/2002, art. 2
    one = "Le modalità sono definite dalla Giunta regionale, nel rispetto del D.P.R. 20 ottobre 1998, n. 447.]"
    assert struck(comma(one, n="[1.")) == struck(one, h="[(Esenzione pagamento tassa automobilistica regionale)") == [one]
    assert struck(comma(one, n="[1.]"), h="[Finalità]") == [""]
    # one within the other: l.r. Basilicata 43/1996, art. 11; a comma that was repealed is not read, and its brackets are its own
    inner = "[a) le opere di captazione [6] di cui all'art. 16.]"
    assert struck("Sono ammesse: " + inner) == ["[6]|" + inner]
    x = article(1, comma("[I contributi sono concessi per un anno.", x=True), one)
    assert ON.struck_words(x) == [[]]


@pytest.mark.parametrize("text", [
    "b) il comma 15 [ndr dell'articolo 9] della legge regionale 27 febbraio 2020, n. 1",  # l.r. Lazio 17/2022, art. 21
    "[Ndr: art. 9 del Reg. R. n. 8/2016].",  # r.r. Puglia 8/2016, art. 9
    "ed esclusi dalla registrazione di protocollo [cfr. art. 53, comma 5, del testo unico].",  # r.r. Umbria 5/2002
    "dall'art. 9 della legge 20 maggio 1970, n. 300 [Norme sulla tutela della libertà e dignità dei lavoratori] e dall'art.13",  # l.r. Umbria
    # 11/2015, art. 180, and one half of a pair: l.r. Liguria 36/1984, art. 7; l.r. Sardegna 28/1995, art. 34
    "riconosciute ai sensi della l.r. ]0 giugno 1983, n. 23.", "[A decorrere dall'esercizio finanziario 1995, lo stanziamento è utilizzato."])
def test_a_bracket_that_strikes_nothing(text):
    assert struck(text) == [""]


# --- what is left alone ---

def test_only_the_marks_that_are_missing_are_added():
    marked = article(2, "[" + STANDS + "]", notes=["Articolo abrogato."], x=True, note="Abrogato dalla l.r. 3/1990")
    a = law(article(1, STANDS), marked)
    assert ON.read(a, {}) == a
    for status in ("repealed", ""):  # repealed as a whole; a text of a bulletin, which tells nothing of what came after
        a = law(article(1, STANDS), article(2, LEFT_OUT, notes=[REPEALED]), status=status)
        assert ON.read(a, {}) == a
    once = ON.read(law(article(1, STANDS), article(2, LEFT_OUT, notes=[REPEALED])), {})
    assert ON.read(once, {}) == once


# --- the model files ---

def write_models(folder, **regions):
    for region, laws in regions.items():
        with gzip.open(folder / f"{region}.jsonl.gz", "wt", encoding="utf-8") as f:
            f.writelines(json.dumps(a, ensure_ascii=False) + "\n" for a in laws)


def read_model(folder, region):
    with gzip.open(folder / f"{region}.jsonl.gz", "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def test_the_model_file_of_every_region_is_read_again_from_its_notes(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(common, "MODEL", str(tmp_path))
    plain = law(article(1, STANDS), article(2, STANDS), key="legge.regionale.toscana:1983-12-19;24")
    noted = law(article(1, STANDS), article(2, LEFT_OUT, notes=[REPEALED]))
    whole = law(article(1, STANDS), article(2, "[" + STANDS + "]"), key="legge.regionale.puglia:1973-07-04;16")
    in_brackets = law(article(1, comma("[" + STANDS + "]", n="1."), comma(STANDS, n="2.")), key="legge.regionale.sardegna:1986-11-28;57")
    kept = law(article(1, STANDS), article(2, STANDS), key="legge.regionale.umbria:2014-04-29;9")
    all_struck = law(article(1, "[" + STANDS + "]"), key="legge.regionale.basilicata:2001-09-06;33", notes=["Legge abrogata dall'art. 44, comma 1, L.R. 1/2017."])
    reviews = {whole["key"]: "Legge abrogata dalla l.r. 39/1979"}, {kept["key"]: {(2, 0): "Articolo abrogato."}}
    write_models(tmp_path, toscana=[plain], puglia=[plain, noted, whole], sardegna=[in_brackets], lazio=[in_brackets], basilicata=[in_brackets, all_struck], umbria=[kept])
    left = {r: (tmp_path / f"{r}.jsonl.gz").read_bytes() for r in ("toscana", "lazio")}
    RI.normalise(*reviews)
    a, b, c = read_model(tmp_path, "puglia")
    assert a == plain and gone(b) == ["2"] and (c["status"], c["status_note"]) == ("repealed", "Legge abrogata dalla l.r. 39/1979")
    for region in ("sardegna", "basilicata"):  # there brackets alone say it
        assert read_model(tmp_path, region)[0]["parts"][0]["articles"][0]["c"][0]["x"]
    assert read_model(tmp_path, "basilicata")[1]["status_note"] == all_struck["notes"][0]
    assert [x.get("note") for x in read_model(tmp_path, "umbria")[0]["parts"][0]["articles"]] == [None, "Articolo abrogato."]
    assert left == {r: (tmp_path / f"{r}.jsonl.gz").read_bytes() for r in left}  # a file with nothing to mark is not written again
    assert sorted(x.name for x in tmp_path.iterdir()) == [f"{r}.jsonl.gz" for r in ("basilicata", "lazio", "puglia", "sardegna", "toscana", "umbria")]
    assert capsys.readouterr().out == "".join(f"{r}: {n} laws read again from their notes\n" for r, n in (("basilicata", 2), ("puglia", 2), ("sardegna", 1), ("umbria", 1)))
    once = {x.name: x.read_bytes() for x in tmp_path.iterdir()}
    RI.normalise(*reviews)
    assert once == {x.name: x.read_bytes() for x in tmp_path.iterdir()} and not capsys.readouterr().out


def test_the_index_is_built_on_the_models_read_again(tmp_path, monkeypatch):
    monkeypatch.setattr(common, "MODEL", str(tmp_path))
    monkeypatch.setattr(RI, "INDEX", str(tmp_path / "index.pkl"))
    monkeypatch.setattr(RI, "REPEAL_REVIEWS", str(tmp_path / "reviews.json"))
    noted = law(article(1, STANDS), article(2, LEFT_OUT, notes=[REPEALED]))
    whole = law(article(1, STANDS), key="legge.regionale.puglia:1973-07-04;16")
    note = "Legge abrogata dalla l.r. 39/1979"
    reviews = {"partial": [], "conditional": [], "whole": [{"target": whole["key"], "note": note}], "stands": [], "articles": []}
    (tmp_path / "reviews.json").write_text(json.dumps(reviews), encoding="utf-8")
    write_models(tmp_path, puglia=[noted, whole])
    RI.main()
    acts = RI.load()["acts"]
    assert [d for d, (repealed, *_) in acts[noted["key"]].parts[0][1].items() if repealed] == [(2, 0, 0, 0)]
    assert (acts[whole["key"]].status, acts[whole["key"]].note) == ("repealed", note)


def test_what_was_read_in_the_repealing_acts_is_in_the_data_file():
    doc = json.load(open(os.path.join(ROOT, "data", "region-repeal-reviews.json"), encoding="utf-8"))
    whole, articles = RI.repeal_reviews()
    for kind in ("whole", "stands", "articles"):
        assert doc[kind] and all(re.fullmatch(r"(?:legge|regolamento|decreto)\.[a-z.]+:\d{4}-\d\d-\d\d;\d+(?:-\d+/Leg)?", r["target"]) for r in doc[kind])
        # the note tells of the repeal, or the reason says what it has instead
        assert [r["target"] for r in doc[kind] if not re.search("abrogat|soppress", r["note"], re.I) and not re.search("the note says", r["why"], re.I)] == []
        assert all(r["why"].strip() and r["note"].strip() for r in doc[kind])
    # a law of which the repeal leaves some articles, or waits, is counted as repealed too, and its references are put in doubt
    gone = {r["target"]: r["note"] for kind in ("whole", "partial", "conditional") for r in doc[kind]}
    assert whole == {**gone, **{r["target"]: "" for r in doc["stands"]}} and len(whole) == sum(len(doc[k]) for k in ("whole", "partial", "conditional", "stands"))
    assert not set(articles) & set(whole)
    # an entry with commas is of these commi, [number, rank], and not of the whole article
    assert articles == {k: {t: r["note"] for r in doc["articles"] if r["target"] == k
                            for t in ([(*r["article"], *c) for c in r["commas"]] if "commas" in r else [tuple(r["article"])])} for k in {r["target"] for r in doc["articles"]}}
    assert sum(map(len, articles.values())) == sum(len(r.get("commas", [0])) for r in doc["articles"]) and any("commas" in r for r in doc["articles"])
    assert all(len(c) == 2 and c[1] > 0 for r in doc["articles"] for c in r.get("commas", []))
