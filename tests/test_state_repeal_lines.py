"""The line Normattiva writes in place of an article, or of a comma, that is repealed: every text here is the
source's own (the act is named above each)."""
import os
import sys
import types
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tools", "state"), os.path.join(ROOT, "tools")]
import findings as F  # noqa: E402
import index as I  # noqa: E402
import parse as P  # noqa: E402

FORMULA = ("Ordiniamo che la presente, munita del sigillo dello Stato, sia inserta nella Raccolta ufficiale delle leggi e dei "
           "decreti del Regno d'Italia, mandando a chiunque spetti di osservarla e di farla osservare come legge dello Stato.")


def _article(*commi):
    """An article of the source's XML; each comma is its text, or its number and its text."""
    rows = [("", c) if isinstance(c, str) else c for c in commi]
    paras = "".join(f"<paragraph>{f'<num>{n}</num>' if n else ''}<content><p>{escape(t)}</p></content></paragraph>" for n, t in rows)
    return P.parse_article(ET.fromstring(f'<article xmlns="{P.A[1:-1]}"><num>Art. 5.</num>{paras}</article>'))


def _repealed(*commi):
    return bool(_article(*commi).get("x"))


@pytest.mark.parametrize("line", [
    # d.l. 18 gennaio 1993, n. 8, art. 21: the month in small letters
    "((ARTICOLO ABROGATO DAL D.LGS. 25 febbraio 1995, N. 77))",
    # l. 27 ottobre 1973, n. 628, art. 1
    "((ARTICOLO SOPPRESSO DALLA L. 11 luglio 1980, n.312))\n((4))",
    # d.P.R. 9 ottobre 1990, n. 309, art. 69: the line is broken in the middle
    "((IL D.L. 20 MARZO 2014, N. 36, CONVERTITO CON MODIFICAZIONI\nDALLA L. 16 MAGGIO 2014, N. 79, HA CONFERMATO\nL'ABROGAZIONE DEL PRESENTE ARTICOLO))",
    # r.d. 14 dicembre 1865, n. 2641, annex, art. 347
    "((IL REGIO DECRETO 5 OTTOBRE 1913, N. 1177 HA CONFERMATO L'ABROGAZIONE DEL PRESENTE ARTICOLO))",
    # r.d.l. 9 febbraio 1939, n. 126
    "((IL REGIO D.L. 20 GENNAIO 1944, N. 26, PUBBLICATO IN ALLEGATO AL D.LGS. LUOGOTENENZIALE 5 OTTOBRE 1944, N. 252, "
    "HA DISPOSTO L'ABROGAZIONE DEL PRESENTE PROVVEDIMENTO))",
    # d.lgs.lgt. 19 ottobre 1944, n. 348, art. 6; r.d. 7 novembre 1942, n. 1515: no article before the act
    "((L. 24 DICEMBRE 1949, N. 941, HA CONFERMATO L'ABROGAZIONE DEL PRESENTE ARTICOLO))",
    "((D.LGS. 13 DICEMBRE 2010, N. 212 HA CONFERMATO L'ABROGAZIONE DEL PRESENTE PROVVEDIMENTO))",
    # d.l. 9 settembre 1988, n. 397, art. 9-decies; l. 10 dicembre 1981, n. 741, art. 13; l. 29 ottobre 1961, n. 1216, art. 2
    "((IL D.LGS. 3 APRILE 2006, N. 152 HA RICONFERMATO L'ABROGAZIONE DEL PRESENTE ARTICOLO))",
    "((IL D.P.R. 21 DICEMBRE 1999, N. 554 HA RIPROPOSTO L'ABROGAZIONE DEL PRESENTE ARTICOLO ))",
    "((IL D.LGS. 17 MARZO 1995, N. 175 HA CONFERMATO LA SOPPRESSIONE DEL PRESENTE ARTICOLO))",
    # l. 12 dicembre 1962, n. 1702
    "((IL D.L. 25 GIUGNO 2008, N. 112, HA NUOVAMENTE CONFERMATO L'ABROGAZIONE DEL PRESENTE PROVVEDIMENTO))",
    # d.l. 17 marzo 1995, n. 79
    "(( IL D. LGS. 3 APRILE 2006, N. 152, HA CONFERMATO L' ABROGAZIONE DELL'INTERO PROVVEDIMENTO ))",
    # r.d. 20 dicembre 1877, n. 4211; r.d. 23 agosto 1890, n. 7040; r.d. 30 aprile 1865, n. 1603; d.P.R. 18 luglio 1975, n. 1002
    "((PROVVEDIMENTO REVOCATO DAL REGIO DECRETO 28 FEBBRAIO 1878, N. 4314))",
    "((PROVVEDIMENTO ABOLITO DAL REGIO DECRETO 9 GIUGNO 1898, N. 230))",
    "((PROVVEDIMENTO ANNULLATO DAL REGIO DECRETO 9 AGOSTO 1865, N. 2460))",
    "((D.P.R REVOCATO DAL D.P.R. 22 APRILE 1977, N.446))",
    # ordinanza 3 aprile 1987, n. 135
    "((ORDINANZA REVOCATA DALL'ORDINANZA DEL PRESIDENTE DEL CONSIGLIO DEI MINISTRI 31 MARZO 1988, N. 101 )).",
    # l. 16 febbraio 1913, n. 89, art. 120; d.l. 17 agosto 2005, n. 162, art. 2; d.lgt. 21 agosto 1945, n. 540, art. 3
    "((IL REGIO DECRETO 31 DICEMBRE 1923, N. 3138 HA DISPOSTO (CON L'ART. 8, COMMA 1) CHE, A DECORRERE DAL 1 MARZO 1924, IL PRESENTE "
    "ARTICOLO E' SOSTITUITO DALL'ATTUALE ART. 119)).",
    "((LA L. 17 OTTOBRE 2005, N. 210 HA DISPOSTO (CON L'ART. 1, COMMA 1) CHE A DECORRERE DAL 18 OTTOBRE 2005, IL PRESENTE ARTICOLO E' "
    "SOSTITUITO DALL'ATTUALE ART. 1 DEL D.L. 17 AGOSTO 2005, N. 162))",
    "((Il D.P.R. 31 MARZO 1971, N. 286 HA DISPOSTO (CON L'ART. 1) CHE, IL PRESENTE ARTICOLO E' SOSTITUITO DALL'ATTUALE ART. 2 DEL DECRETO "
    "LUOGOTENENZIALE 21 AGOSTO 1945, N. 540)).",
    # d.P.R. 31 agosto 1972, n. 670, art. 76; d.P.R. 26 luglio 1976, n. 752, art. 18-bis; d.P.R. 12 novembre 1958, n. 1280, art. 14
    "((IL PRESENTE ARTICOLO E' SOSTITUITO DALLA L. 30 NOVEMBRE 1989, N.386, CON L'ATTUALE ART. 75))",
    "((IL D.LGS. 23 MAGGIO 2005, N. 99 HA DISPOSTO CHE L'ART. 18-BIS E' SOSTITUITO CON L'ATTUALE ART. 18))",
    "((LA L. 26 APRILE 1976, N.185 HA SOSTITUITO GLI ARTICOLI 13 E 14 CON L'ATTUALE ART. 13)).",
])
def test_the_line_is_read_in_every_wording_of_the_source(line):
    assert _repealed(line)


@pytest.mark.parametrize("line", [
    "((ARTCOLO ABROGATO DAL D.P.R. 11 GENNAIO 1956, N. 20))",  # r.d.l. 31 dicembre 1925, n. 2383, art. 28
    "((ARICOLO ABROGATO DAL D.LGS. 28 DICEMBRE 2013, N. 154))",  # l. 31 maggio 1995, n. 218, art. 34
    "((PROVVIDEMENTO ABROGATO DAL D.P.R. 20 AGOSTO 2001, N. 384))",  # d.P.R. 1 dicembre 1993, n. 600
    "((PROVVEIDMENTO ABROGATO DAL D.P.R. 20 AGOSTO 2001, N. 384))",  # d.P.R. 12 luglio 1991, n. 354, art. 6
    "((PROVVEIMENTO ABROGATO DAL D.P.C.M. 20 GENNAIO 2015, N. 77))",  # d.P.R. 17 maggio 2001, n. 297
    "((PROVVEDIMNTO ABROGATO DAL DECRETO LUOGOTENENZIALE 24 APRILE 1919, N. 685))",  # d.lgt. 24 marzo 1918, n. 382
    "((PPROVVEDIMENTO ABROGATO DAL D.P.R. 13 DICEMBRE 2010, N. 248))",  # r.d. 8 aprile 1880, n. 5370, art. 7
    "((COMMMA ABROGATO DALLA L. 3 NOVEMBRE 1998, N. 384)).",  # l. 27 dicembre 1997, n. 453, art. 9
    "((ARTICOLO ABROGRATO DALLA L. 19 GENNAIO 2026, N. 11))",  # l. 27 ottobre 1988, n. 470, art. 9
    "DECREDO DECADUTO",  # d.l. 30 gennaio 1992, n. 42
    "DDECRETO DECADUTO",  # d.l. 8 gennaio 1996, n. 5, art. 19
    # r.d.l. 9 maggio 1944, n. 132; d.l. 8 gennaio 1951, n. 1
    "((IL D.L. 22 DICEMBRE 2008, N. 200 CONVERTITO CON MODIFICAZIONI DALLA L. 18 FEBBRAIO 2009, N. 9 HA CONFERNATO "
    "L'ABROGAZIONE DEL PRESENTE PROVVEDIMENTO))",
    "((Il D.LGS. 13 DICEMBRE 2010, N. 212, HA COMFERMATO L'ABROGAZIONE DEL PRESENTE PROVVEDIMENTO))",
])
def test_the_line_is_read_where_the_source_misspells_it(line):
    assert _repealed(line)


def test_a_decree_law_that_lapsed_is_lapsed_though_the_source_misspells_it():
    # d.l. 31 gennaio 1994, n. 77
    act = {"key": "decreto.legge:1994-01-31;77", "kind": "decreto.legge", "parts": [{"name": "", "articles": [
        _article("DECREDO DECADUTO; I SUOI EFFETTI SONO STATI FATTI SALVI\nDALLA L. 27 GIUGNO 1994, N. 426")]}]}
    assert I.status_of(act, set())[0] == "lapsed"


@pytest.mark.parametrize("label", [
    "Art. 5\n\n", "Art. 11 bis.\n\n", "Art.15 ter\n", "Art. 14-vicies ter\n\n", "Art. 29-quinques (R)\n", "Art. 20-quinquies. 1\n",
    "Art. 22 bis ", "Art. art. 1 ", "Art. II\n\n", "Art. 67-l)\n", "Art 1.\n", "Art\n\n", "Articolo unico.\n"])
def test_the_number_of_the_article_may_stand_before_the_line(label):
    art = _article(label + "((ARTICOLO ABROGATO DAL D.LGS. 11 MAGGIO 1999, N. 141))")
    assert (art.get("x"), art.get("note")) == (True, "ARTICOLO ABROGATO DAL D.LGS. 11 MAGGIO 1999, N. 141")


def test_the_number_of_the_comma_may_stand_before_the_line():
    # r.d. 18 giugno 1931, n. 773, art. 31-bis, comma 4; l. 17 agosto 2005, n. 166, art. 7, comma 5
    art = _article(("3.", "La licenza ha validita' di tre anni."), ("4.", "4. COMMA ABROGATO DAL D.LGS. 29 SETTEMBRE 2013, N. 121."),
                   ("5.", "5. ((COMMA SOPPRESSO DAL D.LGS. 19 SETTEMBRE 2012, N. 169))."), ("6.", "6. La licenza e' personale."))
    assert not art.get("x") and [bool(c.get("x")) for c in art["c"]] == [False, True, True, False]
    # d.l. 8 gennaio 1996, n. 6, art. 7
    assert _repealed("1 ((COMMA ABROGATO DAL D.LGS. 21 NOVEMBRE 1997, N. 461)).")


@pytest.mark.parametrize("closing", [
    "\n\n" + FORMULA + "\n\nData a Roma, addi' 25 maggio 1876.\n\nVITTORIO EMANUELE.\n\nDepretis.",  # l. 25 maggio 1876, n. 3124, art. 20
    "\n((3))\n\n" + FORMULA,  # l. 14 luglio 1887, n. 4730, art. 8
    "\n\nOrdiniamo, a chiunque spetti, di osservare il presente decreto.",  # d.lgs.lgt. 23 novembre 1944, n. 369, art. 44
    "\nLa presente legge munita del sigillo dello Stato, sara' inserta nella Raccolta ufficiale.",  # l. 5 luglio 1965, n. 798, art. 16
    "\n\nLa presente legge, munita, del sigillo dello Stato sara' inserta nella Raccolta ufficiale.",  # l. 26 giugno 1965, n. 785, art. 5
    "\nIl presente decreto, munito del sigillo di Stato, sara' inserito nella Raccolta ufficiale.",  # d.m. 17 settembre 1996, n. 561, art. 2
    ".\n\nDato a Roma, addi' 30 gennaio 1979\n\nPERTINI\n\nANDREOTTI - PRODI",  # d.l. 30 gennaio 1979, n. 26, art. 7
    "\n\nData a La Maddalena, addi' 11 agosto 2003\nCIAMPI",  # l. 11 agosto 2003, n. 231, art. 16
])
def test_the_closing_words_of_the_act_may_follow_the_line(closing):
    art = _article("((ARTICOLO ABROGATO DAL D.LGS. 13 DICEMBRE 2010, N. 212))" + closing)
    assert (art.get("x"), art.get("note", "").rstrip(".")) == (True, "ARTICOLO ABROGATO DAL D.LGS. 13 DICEMBRE 2010, N. 212")


def test_the_closing_words_may_be_split_into_commi_by_their_figures():
    # r.d. 30 dicembre 1923, n. 2960, art. 127: "addi' 30 dicembre\n1923. VITTORIO EMANUELE." looks like a comma 1923
    assert _repealed("((ARTICOLO ABROGATO DAL D.P.R. 10 GENNAIO 1957, N. 3))\n\nDato a Roma, addi' 30 dicembre",
                     ("1923.", "VITTORIO EMANUELE.\n\nMussolini - Federzoni"), ("1924.", "Atti del Governo, registro 220, foglio 217. - Granata."))


def test_the_closing_words_may_follow_on_the_same_line():
    # l. 7 gennaio 1929, n. 4, art. 63
    assert _repealed("((ARTICOLO ABROGATO DAL D.LGS. 18 DICEMBRE 1997, N. 472)) " + FORMULA)


def test_a_sentence_that_starts_as_a_signature_does_is_law():
    # l. 27 febbraio 1992, n. 222, art. 4: two commi repealed, and the third in force
    line = "(( COMMA ABROGATO DAL D. LGS. 28 FEBBRAIO 2000, N. 81 ))."
    art = _article(("1.", line), ("2.", line), ("3.", "Il Presidente del Consiglio dei Ministri, con la relazione prevista dall'articolo 30, "
                                                      "riferisce anche sull'attivita' svolta."))
    assert not art.get("x") and [bool(c.get("x")) for c in art["c"]] == [True, True, False]


def test_the_closing_words_alone_do_not_repeal():
    art = _article("Sono abrogate le norme contrarie.\n\n" + FORMULA)
    assert not art.get("x")


def test_an_article_is_repealed_when_every_comma_is():
    # d.l. 3 maggio 1991, n. 143, art. 6: eleven commi, more than 600 characters
    line = "(( COMMA ABROGATO DAL D.LGS. 1 SETTEMBRE 1993, N. 385 ))."
    assert _repealed(*[(f"{n}.", line) for n in range(1, 13)])


def test_an_article_is_repealed_when_every_comma_is_in_one_text():
    # d.P.R. 24 luglio 1977, n. 616, art. 82: commi without numbers
    assert _repealed("\n".join(["((COMMA SOPPRESSO DAL D.LGS. 26 MARZO 2008, N. 63))."] * 2 + ["((COMMA ABROGATO DAL D. LGS. 29 OTTOBRE 1999, N. 490))."] * 11))


def test_an_article_stands_while_one_comma_does():
    # d.l. 30 aprile 2019, n. 34, art. 2: eight commi repealed, and the ninth in force
    line = "((COMMA ABROGATO DALLA L. 27 DICEMBRE 2019, N. 160)).((9))"
    art = _article(*[(f"{n}.", line) for n in range(1, 9)], ("9.", "All'articolo 1 della legge 30 dicembre 2018, n. 145, i commi da 28 a 34 sono abrogati."))
    assert not art.get("x") and [bool(c.get("x")) for c in art["c"]] == [True] * 8 + [False]


def test_an_article_stands_while_one_line_of_its_text_does():
    # l. 10 gennaio 1983, n. 8, thirteen commi repealed, without numbers, and the last in force. However many the lines
    # in capitals are, a short sentence counts
    line = "((COMMA ABROGATO DAL D.P.R. 9 DICEMBRE 1987 N. 499 A SEGUITO DI REFERENDUM POPOLARE))."
    assert not _repealed("\n".join([line] * 40 + ["L'ENEL procede ad udienze pubbliche."]))


def test_the_number_and_the_date_of_an_act_may_be_a_line_in_small_letters():
    # d.l. 28 marzo 1979, n. 98
    assert _repealed("DECRETO DECADUTO; I SUOI EFFETTI SONO STATI FATTI SALVI DALLA\nL. 14 gennaio 1980, n. 7;")
    # d.l. 30 settembre 2003, n. 269, art. 27, comma 13-quater
    assert _repealed("((COMMA ABROGATO DAL D.LGS. 15 MARZO 2010, N. 66)).\n13-quinquies.COMMA ABROGATO DALLA L. 27 DICEMBRE 2006, N. 296.")


def test_a_first_comma_repealed_before_other_text_is_not_the_article():
    # l. 16 febbraio 1913, n. 89, art. 3: commi without numbers in one text
    assert not _repealed("((COMMA ABROGATO DAL D.LGS. 3 DICEMBRE 1999, N. 491)).\n\nIl distretto cui siano assegnati meno di 15 notari, "
                         "sara' con decreto Reale riunito ad altro distretto limitrofo.")
    # d.P.R. 22 dicembre 1986, n. 917, art. 47: one sentence of the comma
    assert not _repealed(("1.", "PERIODO SOPPRESSO DALLA L. 27 DICEMBRE 2017, N. 205.\nIndipendentemente dalla delibera assembleare, si "
                                "presumono prioritariamente distribuiti l'utile dell'esercizio e le riserve."))


def test_a_heading_in_capitals_is_not_the_line():
    # d.P.R. 14 luglio 1960, n. 1017, annex, art. 55
    assert not _repealed("ABROGAZIONE DEI PRECEDENTI CONTRATTI\nCONDIZIONI DI MIGLIOR FAVORE\n\n\nIl presente contratto annulla e sostituisce i contratti collettivi.")
    # d.m. 17 dicembre 2010, n. 256, art. 10: what another decree did to other articles
    assert not _repealed("IL DECRETO 24 GIUGNO 2013, N. 103 HA DISPOSTO (CON L'ART. 1, COMMA 1, LETTERA I)) L'ABROGAZIONE DELL'ART. 8; "
                         "(CON L'ART. 1, COMMA 1, LETTERA L)) CHE GLI ARTICOLI 9 E 10 SIANO RINUMERATI.")


def _entry(art):
    """What the index keeps of the one article: (repealed, commi, its line, the line of each comma)."""
    return I.article_map([art])[(5, 0, 0, 0)]


def test_a_comma_of_a_repealed_article_has_its_own_line():
    # d.l. 30 settembre 2003, n. 269, art. 27: the text of comma 13-ter holds three more commi, that of 13-quater one of another law
    rep, _, line, lines = _entry(_article(
        ("1.", "COMMA ABROGATO DAL D.LGS. 24 MARZO 2006, N. 156."), ("2.", "COMMA ABROGATO DAL D.LGS. 24 MARZO 2006, N. 156."),
        ("5.", "IL D.LGS. 24 MARZO 2006, N. 156 HA CONFERMATO L'ABROGAZIONE DEL PRESENTE COMMA."),
        ("13-ter.", "((COMMA ABROGATO DAL D.LGS. 15 MARZO 2010, N. 66)).\n13-ter.1.((COMMA ABROGATO DAL D.LGS. 15 MARZO 2010, N. 66))."),
        ("13-quater.", "((COMMA ABROGATO DAL D.LGS. 15 MARZO 2010, N. 66)).\n13-quinquies.COMMA ABROGATO DALLA L. 27 DICEMBRE 2006, N. 296.")))
    assert rep and lines[(1, 1)] == "COMMA ABROGATO DAL D.LGS. 24 MARZO 2006, N. 156"
    assert lines[(5, 1)] == "IL D.LGS. 24 MARZO 2006, N. 156 HA CONFERMATO L'ABROGAZIONE DEL PRESENTE COMMA"
    assert lines[(13, 3)] == lines[(13, 4)] == "COMMA ABROGATO DAL D.LGS. 15 MARZO 2010, N. 66"
    assert lines[(13, 5)] == "COMMA ABROGATO DALLA L. 27 DICEMBRE 2006, N. 296"
    assert line == "COMMA ABROGATO DAL D.LGS. 15 MARZO 2010, N. 66"  # the article ended with its last comma


def test_a_comma_without_number_has_the_line_at_its_place():
    # d.P.R. 24 luglio 1977, n. 616, art. 82
    old, new = "COMMA ABROGATO DAL D. LGS. 29 OTTOBRE 1999, N. 490", "COMMA SOPPRESSO DAL D.LGS. 26 MARZO 2008, N. 63"
    _, _, line, lines = _entry(_article(".\n".join(f"(({t}))" for t in [new, new, old, old, old]) + "."))
    assert lines == {(1, 1): new, (2, 1): new, (3, 1): old, (4, 1): old, (5, 1): old} and line == new
    # l. 30 maggio 1861, n. 1: one line, broken in the middle
    _, _, line, lines = _entry(_article("((PROVVEDIMENTO ABROGATO DAL D.L. 22 DICEMBRE 2008, N. 200,\nCONVERTITO CON MODIFICAZIONI DALLA L. 18 FEBBRAIO 2009, N. 9))"))
    assert line == "PROVVEDIMENTO ABROGATO DAL D.L. 22 DICEMBRE 2008, N. 200, CONVERTITO CON MODIFICAZIONI DALLA L. 18 FEBBRAIO 2009, N. 9"
    assert not lines


def test_a_note_on_a_comma_of_a_repealed_article_counts_only_where_it_says_the_comma_is_repealed():
    # the regional sources: what each note on a comma says, beside the note on the article
    def lines(note):
        return I.article_map([{"d": [5, 0, 0, 0], "n": "Art. 5", "x": True, "note": "Articolo abrogato con l.r. 24 febbraio 2016, n. 15, art. 55.",
                               "c": [{"n": "1.", "t": note, "x": True}]}])[(5, 0, 0, 0)][3]
    # l.r. Toscana 7 maggio 1985, n. 57, art. 5; l.r. Piemonte 12 agosto 1974, n. 22, art. 9; l.r. Toscana 27 giugno 2012, n. 29
    for note in ("Comma abrogato con l.r. 16 gennaio 1995, n. 5 , art. 41.",
                 "Il secondo comma dell'articolo 9 è stato abrogato dal primo comma dell'articolo 39 della legge regionale 6 del 1979.",
                 "Comma prima inserito con l.r. 9 giugno 2014, n. 30, art. 1, e poi abrogato con l.r. 28 gennaio 2016, n. 8, art. 2."):
        assert lines(note) == {(1, 1): note}
    # l.r. Puglia 25 febbraio 1972, n. 4, art. 2; l.r. Toscana, passim; l.r. Liguria 9 maggio 2003, n. 13, art. 21
    for note in ("Comma modificato dalla l.r. 7 agosto 1979, n. 50 , art. 1", "Abrogato.", "Comma abrogato.",
                 "Sostituisce il comma 2 dell'art. 33 della L.R. 5 febbraio 2002, n. 6 ."):
        assert lines(note) == {}


def _regional(note, *commi):
    """What the index keeps of an article of a regional law, repealed in full: its note, and the note on each comma."""
    return I.article_map([{"d": [5, 0, 0, 0], "n": "Art. 5", "x": True, "note": note, "c": [{"n": n, "t": t, "x": True} for n, t in commi]}])[(5, 0, 0, 0)]


def test_a_note_on_a_comma_of_a_regional_article_ends_it_only_where_it_repeals():
    note = "L'applicazione delle disposizioni di cui al presente comma \u00e8 stata sospesa a decorrere dal 12 marzo 2015."
    # l.r. Sardegna 7 agosto 2007, n. 5, art. 6
    assert _regional(note, ("17.", "Comma sostituito dall'art. 8, comma 1, legge regionale 5 marzo 2008, n. 3, a decorrere dal 6 marzo 2008."),
                     ("18.", "Comma sostituito dall'art. 7, comma 11, legge regionale 7 agosto 2009, n. 3, a decorrere dal 18 agosto 2009."))[2] == note
    # l.r. Sardegna 11 maggio 2006, n. 4, art. 4: the note on the last comma speaks of the article
    last = "Articolo abrogato dall'art. 2, comma 15, legge regionale 14 maggio 2009, n. 1, a decorrere dal 14 maggio 2009"
    assert _regional(note, ("1.", "Rubrica modificata dall'art. 2, comma 15, lettera a), legge regionale 5 marzo 2008, n. 3."),
                     ("3.", "Comma abrogato dall'art. 1, comma 2, legge regionale 5 marzo 2008, n. 3."), ("11.", last + "."))[2] == last


def test_the_index_keeps_the_beginning_of_a_regional_note():
    # l.r. Sardegna 5 maggio 1965, n. 15
    note = ("Articolo abrogato dall'art. 17, comma 1, legge regionale 22 dicembre 2011, n. 27, a decorrere dal 30 dicembre 2011 "
            "(ai sensi dell'art. 18, comma 1, della medesima legge).")
    assert _regional(note)[2] == note
    long = note + " Il testo originario era il seguente: " + "parole " * 100
    assert _regional(long)[2] == long[:I.KEPT]


def test_a_repealed_article_with_a_namesake_in_force_leaves_the_notes_of_its_commi():
    # l.r. Calabria 11 agosto 2010, n. 22, art. 9: the law quotes another article 9, and the two are read as one
    note = "Comma dapprima interpretato autenticamente dall'art. 2, comma 2, l.r. 23 dicembre 2011, n. 47"
    gone = {"d": [9, 0, 0, 0], "n": "Art. 9", "x": True, "c": [{"n": "2.", "t": note, "x": True}]}
    live = {"d": [9, 0, 0, 0], "n": "Art. 9", "c": [{"n": "", "t": "Il Direttore generale."}]}
    for arts in ([gone, live], [live, gone]):
        assert I.article_map(arts)[(9, 0, 0, 0)][3] == {(2, 1): note}


def test_the_last_repeal_is_the_order_not_its_confirmation():
    # d.l. 30 agosto 1993, n. 331, art. 54, commi 6, 7, 8
    old, last = "COMMA ABROGATO DAL D.LGS. 18 DICEMBRE 1997, N. 471", "COMMA ABROGATO DAL D.LGS. 10 MARZO 2000, N. 74"
    assert _entry(_article(("6.", old), ("7.", "IL D.LGS. 18 DICEMBRE 1997, N. 471 HA CONFERMATO L'ABROGAZIONE DEL PRESENTE COMMA."),
                           ("8.", last)))[2] == last
    # d.P.R. 15 febbraio 1952, n. 328, annex, art. 298: two lines of one day
    lines = ["IL D.LGS. 7 LUGLIO 2011, N. 136, HA CONFERMATO L'ABROGAZIONE DEL PRESENTE COMMA", "COMMA ABROGATO DALLA L. 7 DICEMBRE 1999, N. 472",
             "COMMA ABROGATO DAL D.LGS. 7 LUGLIO 2011, N. 136"]
    assert _entry(_article("\n".join(f"(({t}))." for t in lines)))[2] == lines[2]


def test_the_index_keeps_the_whole_line():
    # r.d. 16 marzo 1942, n. 262, civil code, art. 2623: what the line says comes after its 200th character
    line = ("IL D.L. 1 LUGLIO 2009, N. 78, CONVERTITO CON MODIFICAZIONI DALLA L. 3 AGOSTO 2009, N. 102, COME MODIFICATO DAL D.L. 3 AGOSTO 2009, "
            "N. 103, CONVERTITO CON MODIFICAZIONI DALLA L. 3 OTTOBRE 2009, N. 141, HA CONFERMATO L'ABROGAZIONE DEL PRESENTE ARTICOLO")
    assert _entry(_article(f"(({line}))"))[2] == line
    # a repealed comma of an article in force
    line = line.replace("ARTICOLO", "COMMA")
    assert _entry(_article(("1.", "Il testo."), ("2.", f"(({line})).")))[3][(2, 1)].startswith(line)


# The act the line names, and whether it orders the repeal or only confirms one that may be older (findings.py).
_DATED = {k: types.SimpleNamespace(kind=k.split(":")[0], date=k.split(":")[1][:10]) for k in ("legge:1890-07-17;6972", "legge:1926-06-17;1187", "regio.decreto:1923-12-30;2841", "decreto.legislativo:1993-09-01;385",
                           "decreto.legge:2008-06-25;112", "legge:2008-08-06;133", "legge:1982-02-26;58", "decreto.legislativo:2010-12-13;212",
                           "decreto.legislativo:1995-03-17;175", "regio.decreto.legge:1944-01-20;26", "decreto.legislativo:1995-05-12;199",
                           "decreto.legislativo.luogotenenziale:1945-04-05;238", "decreto.legislativo.luogotenenziale:1944-10-05;252",
                           "decreto.legislativo:2006-03-24;156", "decreto.legislativo:2010-03-15;66")}


@pytest.mark.parametrize("line, act, confirmed", [
    # l. 17 luglio 1890, n. 6972, artt. 57 and 59: the act after DALL' is not the one that repeals
    ("LA LEGGE 17 GIUGNO 1926, N. 1187 HA DISPOSTO (CON L'ART. 6) CHE IL PRESENTE ARTICOLO E' SOSTITUITO DALL'ATTUALE ART. 56 DELLA "
     "L. 17 LUGLIO 1890, N. 6972.", "legge:1926-06-17;1187", False),
    ("IL REGIO DECRETO 30 DICEMBRE 1923, N. 2841 HA DISPOSTO (CON L'ART. 29) CHE IL PRESENTE ARTICOLO E' SOSTITUITO DALL'ATTUALE ART. 58 "
     "DELLA L. 17 LUGLIO 1890, N. 6972.", "regio.decreto:1923-12-30;2841", False),
    # r.d. 2 dicembre 1929, n. 2262
    ("LA L. 26 FEBBRAIO 1982, N. 58 HA DISPOSTO (CON L'ART. 2, COMMA 1) CHE IL PRESENTE ARTICOLO E' SOSTITUITO DALL'ATTUALE ART. 24 DEL "
     "REGIO DECRETO 2 DICEMBRE 1929,", "legge:1982-02-26;58", False),
    # acts repealed by the banking code
    ("IL D.LGS. 1 SETTEMBRE 1993, N. 385, COME MODIFICATO DALL' AVVISO DI RETTFICA, HA DISPOSTO L'ABROGAZIONE DELL'INTERO PROVVEDIMENTO",
     "decreto.legislativo:1993-09-01;385", False),
    # l. 17 febbraio 1968, n. 107: the decree-law, not the law that converts it, as in "ABROGATO DAL D.L. ..., CONVERTITO ... DALLA L. ..."
    ("IL D.L. 25 GIUGNO 2008, N. 112, CONVERTITO, CON MODIFICAZIONI, DALLA L. 6 AGOSTO 2008, N. 133 HA DISPOSTO L'ABROGAZIONE DELL'INTERO "
     "PROVVEDIMENTO", "decreto.legge:2008-06-25;112", False),
    # r.d.l. 9 febbraio 1939, n. 126
    ("IL REGIO D.L. 20 GENNAIO 1944, N. 26, PUBBLICATO IN ALLEGATO AL D.LGS. LUOGOTENENZIALE 5 OTTOBRE 1944, N. 252, HA DISPOSTO "
     "L'ABROGAZIONE DEL PRESENTE PROVVEDIMENTO", "regio.decreto.legge:1944-01-20;26", False),
    # r.d. 13 settembre 1874, n. 2079
    ("Il D.LGS. 13 DICEMBRE 2010, N. 212, HA COMFERMATO L'ABROGAZIONE DEL PRESENTE PROVVEDIMENTO", "decreto.legislativo:2010-12-13;212", True),
    ("IL D.LGS. 13 DICEMBRE 2010, N. 212 HA CONFERMATO L'ABROGAZIONE DEL PRESENTE PROVVEDIMENTO", "decreto.legislativo:2010-12-13;212", True),
    # l. 29 ottobre 1961, n. 1216, art. 2
    ("IL D.LGS. 17 MARZO 1995, N. 175 HA CONFERMATO LA SOPPRESSIONE DEL PRESENTE ARTICOLO", "decreto.legislativo:1995-03-17;175", True),
    ("ARTICOLO ABROGATO D.LGS. 17 MARZO 1995, N. 175", "decreto.legislativo:1995-03-17;175", False),
    # the usual line
    ("ARTICOLO ABROGATO DAL D.L. 25 GIUGNO 2008, N. 112, CONVERTITO, CON MODIFICAZIONI, DALLA L. 6 AGOSTO 2008, N. 133",
     "decreto.legge:2008-06-25;112", False),
])
def test_the_act_the_line_names(line, act, confirmed, monkeypatch):
    _index(monkeypatch, _DATED)
    assert F.repealer(line) == (act, _DATED[act].date, confirmed)


def _index(monkeypatch, acts):
    by_dn = {(a.date, k.split(";")[1]): [k] for k, a in acts.items()}
    monkeypatch.setattr(F.refs, "IX", {"acts": acts, "by_dn": by_dn, "by_kyn": {}}, raising=False)


def test_the_date_is_read_where_the_act_is_not_held(monkeypatch):
    # d.l.lgt. 19 agosto 1917, n. 1399, art. 106
    _index(monkeypatch, _DATED)
    assert F.repealer("IL D.L. LUOGOTENENZIALE 17 NOVEMBRE 1918, N. 1922, CONVERTITO SENZA MODIFICAZIONI DALLA L. 17 APRILE 1925, N. 473, HA "
                      "DISPOSTO CHE IL PRESENTE ARTICOLO E' SOSTITUITO DALL'ATTUALE ART. 105 DEL D.L. LUOGOTENENZIALE 19 AGOSTO 1917, "
                      "N. 1399") == (None, "1918-11-17", False)


@pytest.mark.parametrize("line, citing", [
    # d.P.R. 26 agosto 1959, n. 1088, art. 8, cited by art. 63 of the act that repealed it; a point after DAL
    ("ARTICOLO ABROGATO DAL. D.LGS. 12 MAGGIO 1995, N. 199", "decreto.legislativo:1995-05-12;199"),
    # r.d.l. 20 giugno 1935, n. 1071, art. 8, cited by art. 18; no space in the act's name
    ("ARTICOLO ABROGATO DAL D.LGS.LUOGOTENENZIALE 5 APRILE 1945, N. 238", "decreto.legislativo.luogotenenziale:1945-04-05;238"),
    # r.d.l. 9 febbraio 1939, n. 126, cited by artt. 2 and 3 of the decree-law that repealed it, which is the annex of another act
    ("IL REGIO D.L. 20 GENNAIO 1944, N. 26, PUBBLICATO IN ALLEGATO AL D.LGS. LUOGOTENENZIALE 5 OTTOBRE 1944, N. 252, HA DISPOSTO "
     "L'ABROGAZIONE DEL PRESENTE PROVVEDIMENTO", "decreto.legislativo.luogotenenziale:1944-10-05;252"),
])
def test_what_the_repealing_act_says_of_what_it_repealed_is_no_fault(line, citing, monkeypatch):
    _index(monkeypatch, _DATED)
    text = "Le sospensioni disposte ai sensi di quelle norme cessano."
    ref = {"item": [0, 5], "span": [0, 5], "d": None, "target": "x", "_res": "article-repealed", "_detail": line}
    assert F.refs.historical(ref, text, {}, types.SimpleNamespace(key=citing, mod_dests=(), act={})) == "the act that repealed it"
    assert F.refs.historical(ref, text, {}, types.SimpleNamespace(key="legge:2008-08-06;133", mod_dests=(), act={})) is None


def test_a_reference_to_a_comma_gets_the_line_of_that_comma(monkeypatch):
    # d.l. 30 settembre 2003, n. 269, art. 27
    art = _article(("1.", "COMMA ABROGATO DAL D.LGS. 24 MARZO 2006, N. 156."), ("13-ter.", "((COMMA ABROGATO DAL D.LGS. 15 MARZO 2010, N. 66))."))
    act = I.Act("decreto.legge", "2003-09-30", "269", "", "live", "", [("", I.article_map([art]), 1, 0)])
    _index(monkeypatch, {**_DATED, "decreto.legge:2003-09-30;269": act})
    ctx = types.SimpleNamespace(key="decreto.legge:2005-09-30;203", part=0, act={}, mentions=[])

    def cited(comma):
        t = "ai sensi dell'articolo 5 del decreto-legge 30 settembre 2003, n. 269"
        return F.refs.check({"key": "decreto.legge:2003-09-30;269", "d": (5, 0, 0, 0), "comma": comma, "how": ("text", ""), "span": [0, 5],
                             "item": [0, 5], "_t": t}, ctx)
    assert cited((1, 1)) == ("article-repealed", "COMMA ABROGATO DAL D.LGS. 24 MARZO 2006, N. 156")
    assert cited((13, 3)) == cited(None) == ("article-repealed", "COMMA ABROGATO DAL D.LGS. 15 MARZO 2010, N. 66")
