"""An annex whose articles the source serves one by one, each as a text of its own (tools/state/parse.py):
the first carries the opening of the annex too, and is read as its first article all the same."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "state"))

import index as I  # noqa: E402
import parse as P  # noqa: E402
import refs as R  # noqa: E402

KEY = "legge:1895-08-08;486"


def _act(*docs):
    """An act of one article and the given texts annexed to it, as Normattiva exports them."""
    atts = "".join(f'<attachment><doc name="{name}"><mainBody><paragraph><content><p>{text}</p></content>'
                   f'</paragraph></mainBody></doc></attachment>' for name, text in docs)
    return P.parse_xml((
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<akomaNtoso xmlns="http://docs.oasis-open.org/legaldocml/ns/akn/3.0"><act><meta><identification source="">'
        '<FRBRWork><FRBRalias name="urn:nir" value="urn:nir:stato:legge:1895-08-08;486"/></FRBRWork>'
        '</identification></meta><body><article eId="art_1"><num>Art. 1.</num><paragraph><content><p>Testo.</p>'
        f'</content></paragraph></article></body><attachments>{atts}</attachments></act></akomaNtoso>').encode(), "x")


def _shape(act):
    """[(name, [number of each article, or None for a text without articles])] of the annexed texts."""
    return [(p["name"], [None if a.get("noart") else a["d"][0] for a in p["articles"]]) for p in act["parts"][1:]]


# l. 8 agosto 1895, n. 486, shortened: the heading of an annex in small letters before "Art. 1."
B1 = ("Allegato B-art. 1", "Allegato B all'articolo 2.\n\nRiforma delle tasse sulla cicoria e sul glucosio.\n\nArt. 1.\n\n"
                           "La tassa di lire 50 il quintale e' portata a lire 60.")
B2 = ("Allegato B-art. 2", "Art. 2.\n\nLa tassa sul glucosio e' stabilita in lire 30.")
B3 = ("Allegato B-art. 3", "Art. 3.\n\nOltre a quanto e' indicato negli art. 1 e 2, si applica la multa.")


def test_the_first_article_of_an_annex_is_read_after_a_heading_in_small_letters():
    act = _act(B1, B2, B3)
    assert _shape(act) == [("Allegato B", [None, 1, 2, 3])]
    opening, first = act["parts"][1]["articles"][:2]
    assert first["n"] == "Art. 1"
    assert first["c"][0]["t"] == "La tassa di lire 50 il quintale e' portata a lire 60."
    # the words before it are kept, as a text without articles
    assert opening["c"][0]["t"] == "Allegato B all'articolo 2.\n\nRiforma delle tasse sulla cicoria e sul glucosio."


def test_a_heading_in_capitals_is_left_out_as_before():
    act = _act(("Allegato B-art. 1", "ALLEGATO B\n\nTASSA SULLA CICORIA\n\nArt. 1.\n\nLa tassa e' di lire 60."), B2)
    assert _shape(act) == [("Allegato B", [1, 2])]


def test_the_first_article_is_read_after_a_long_preamble():
    # a decree or an agreement carried by an annex: its preamble can fill pages
    recitals = "\n\n".join(f"Veduta la legge 7 aprile 1881, n. {n};" for n in range(133, 200))
    act = _act(("Allegato N-art. 1", f"Allegato N all'art. 26.\n\n{recitals}\n\nArt. 1.\n\nIl servizio e' unificato."),
               ("Allegato N-art. 2", "Art. 2.\n\nIl decreto ha effetto dal 1° gennaio."))
    assert _shape(act) == [("Allegato N", [None, 1, 2])]
    assert act["parts"][1]["articles"][1]["c"][0]["t"] == "Il servizio e' unificato."


def test_the_links_of_the_opening_and_of_the_article_keep_their_words():
    href = "/akn/it/act/legge/stato/1881-04-07/133/!main"
    act = _act(("Allegato N-art. 1", f'Veduta la <ref href="{href}">legge 7 aprile 1881, n. 133</ref>;\n\nArt. 1.\n\n'
                                     f'La <ref href="{href}">legge n. 133</ref> si applica.'))
    opening, first = act["parts"][1]["articles"]
    for art, words in ((opening, "legge 7 aprile 1881, n. 133"), (first, "legge n. 133")):
        (s, e, h), = art["c"][0]["r"]
        assert (art["c"][0]["t"][s:e], h) == (words, href)


def test_a_link_that_runs_into_the_label_keeps_the_words_before_it():
    # d.P.R. 7 agosto 1968, n. 1116: the link of the source ends inside "Art. 1"
    href = "/akn/it/act/legge/stato/1965-04-23/458/!main"
    act = _act(("Statuto-art. 1", f'Ente istituito con <ref href="{href}">legge 23 aprile 1965, n. 458\n\nArt. 1</ref>.\n\n'
                                  f'La <ref href="{href}">legge n. 458</ref> si applica.'))
    opening, first = act["parts"][1]["articles"]
    t = opening["c"][0]["t"]
    assert opening["c"][0]["r"] == [[t.index("legge"), len(t), href]] and t.endswith("n. 458")
    assert first["c"][0]["r"] == [[3, 15, href]]


def test_an_article_after_the_heading_of_a_section_is_read_in_its_place():
    # d.P.R. 25 settembre 1955, n. 1038: "Gestione." stands before art. 6 of the statute
    act = _act(("Statuto-art. 5", "Art. 5.\n\nIl consiglio delibera."), ("Statuto-art. 6", "Gestione.\n\nArt. 6.\n\nL'Ente provvede."),
               ("Statuto-art. 7", "Art. 7.\n\nIl bilancio e' annuale."))
    assert _shape(act) == [("Statuto", [5, None, 6, 7])]


def test_a_text_not_named_after_an_article_needs_a_heading_in_capitals():
    # nothing but the words says that "Art. 1." starts an article here
    t = "Istruzioni per la compilazione del modello.\n\nArt. 1.\n\nIndicare il cognome."
    assert P.doc_article("Allegato 1", t, []) is None
    assert P.doc_article("Allegato 1", "ISTRUZIONI\n\nArt. 1.\n\nIndicare il cognome.", [])[1]["d"][0] == 1


def test_a_label_of_another_article_is_not_the_one_the_name_gives():
    assert P.doc_article("Allegato B-art. 1", "Riforma delle tasse.\n\nArt. 2.\n\nLa tassa e' di lire 30.", []) is None


def test_the_first_article_of_an_agreement_can_be_labelled_in_words():
    # agreements ("Article premier"): the articles after it have a number
    second = ("Convenzione-art. 2", "Articolo 2\n\nLe Parti si consultano.")
    for label in ("Articolo primo", "ARTICOLO PRIMO", "Art. primo."):
        act = _act(("Convenzione - art. 1", f"Convenzione sui diritti del fanciullo\n\n{label}\n\nOgni essere umano."), second)
        assert _shape(act) == [("Convenzione", [None, 1, 2])], label
    # "Articolo I" is followed by "Articolo II", which is not read: the annex would hold its first article alone
    assert P.doc_article("Convenzione-art. 1", "Convenzione.\n\nArticolo I\n\nOgni essere umano.", []) is None
    # not where the name gives another number, and not a word inside a line
    assert P.doc_article("Convenzione-art. 2", "Convenzione.\n\nArticolo primo\n\nOgni essere umano.", []) is None
    assert P.doc_article("Convenzione-art. 1", "Convenzione.\n\nArticolo primo della legge\n\nTesto.", []) is None
    t = "Convenzione.\n\nArticolo primo\n\nOgni essere umano.\n\nArticolo 2\n\nLe Parti si consultano."
    assert P.doc_article("Convenzione-art. 1", t, []) is None  # both articles in one text
    assert P.doc_article("Convenzione-art. 2", t, [])[1]["d"][0] == 2


def test_the_article_an_amendment_quotes_is_not_the_one_it_stands_in():
    # l. 9 febbraio 1982, n. 106: "ART. I" is the article, and "Art. 1" the one it writes anew in another text
    t = "Regolamento aggiuntivo.\n\nART. I\n\nL'articolo 1 del regolamento e' sostituito:\n\nArt. 1.\n\nIl presente regolamento."
    assert P.doc_article("Regolamento aggiuntivo-art. 1", t, []) is None
    # after the label it is the quoted one
    t = "Regolamento aggiuntivo.\n\nArt. 1.\n\nL'articolo I del regolamento e' sostituito:\n\nART. I\n\nIl presente regolamento."
    assert P.doc_article("Regolamento aggiuntivo-art. 1", t, [])[1]["d"][0] == 1


def test_a_text_that_holds_the_next_article_too_is_not_one_article():
    # l. 30 luglio 1998, n. 290: "Allegato A - art. 1" holds the four articles of a protocol
    t = "Protocollo sulle armi laser.\n\nArticolo 1\nE' proibito l'uso.\n\nArticolo 2\nLe Parti prendono ogni precauzione."
    assert P.doc_article("Allegato A - art. 1", t, []) is None
    # the article an amending agreement writes anew is quoted by its own art. 1 (l. 30 luglio 1973, n. 491)
    t = "Protocollo aggiuntivo.\n\nArticolo 1\nE' inserita la seguente disposizione:\n\nArticolo 5\nLe Istituzioni sono esenti."
    assert P.doc_article("Protocollo-art. 1", t, [])[1]["d"][0] == 1


def test_the_first_article_of_a_second_text_of_the_same_name_stays_apart():
    # two agreements annexed under one name: art. 1 of the second is not an article of the first
    act = _act(("Accordo-art. 1", "Accordo di pesca.\n\nArt. 1.\n\nLa pesca e' libera."), ("Accordo-art. 2", "Art. 2.\n\nDura un anno."),
               ("Accordo-art. 1", "Accordo di transito.\n\nArt. 1.\n\nIl transito e' libero."))
    assert _shape(act) == [("Accordo", [None, 1, 2]), ("Accordo-art. 1", [None])]
    # nor where the art. 1 of the first was not read
    act = _act(("Accordo-art. 2", "Art. 2.\n\nDura un anno."), ("Accordo-art. 1", "Accordo di transito.\n\nArt. 1.\n\nIl transito e' libero."))
    assert _shape(act) == [("Accordo", [2]), ("Accordo-art. 1", [None])]
    # nor an article of the number the part ends with
    act = _act(("Accordo-art. 1", "Art. 1.\n\nLa pesca e' libera."), ("Accordo-art. 2", "Art. 2.\n\nDura un anno."),
               ("Accordo-art. 2", "Accordo di transito.\n\nArt. 2.\n\nDura due anni."))
    assert _shape(act) == [("Accordo", [1, 2]), ("Accordo-art. 2", [None])]


def test_the_articles_after_the_first_of_a_second_text_go_with_it():
    # l. 6 dicembre 1993, n. 570: two protocols, one with Spain, of one article, and one with Portugal
    act = _act(("Protocollo - art. 1", "Protocollo con la Spagna.\n\nArt. 1.\n\nLa Spagna aderisce."),
               ("Protocollo - art. 1", "Protocollo con il Portogallo.\n\nArt. 1.\n\nIl Portogallo aderisce."),
               ("Protocollo - art. 2", "Art. 2.\n\nIl Portogallo e l'Italia si consultano."))
    assert _shape(act) == [("Protocollo", [None, 1]), ("Protocollo", [None, 1, 2])]
    assert act["parts"][2]["articles"][1]["c"][0]["t"] == "Il Portogallo aderisce."


def test_a_second_text_without_words_before_its_label_is_put_as_before():
    # nothing says that another text begins, or that the source serves one article twice
    act = _act(("Accordo-art. 1", "Art. 1.\n\nLa pesca e' libera."), ("Accordo-art. 1", "Art. 1.\n\nIl transito e' libero."))
    assert _shape(act) == [("Accordo", [1, 1])]


def test_a_reference_to_the_first_article_stays_in_its_annex(monkeypatch):
    # Allegato B, art. 3: "negli art. 1 e 2". Art. 1 was read in Allegato U, the only annex that had one
    act = _act(B1, B2, B3, ("Allegato U-art. 1", "Art. 1.\n\n((ARTICOLO ABROGATO DAL R.D. 23 MARZO 1933, N. 185))"))
    monkeypatch.setattr(R, "IX", {"acts": {KEY: I.Act("legge", "1895-08-08", "486", "", "live", "", I.parts_of(act),
                                                      I.loose_designations(act["parts"]))},
                                  "by_dn": {("1895-08-08", "486"): [KEY]}, "by_kyn": {("legge", "1895", "486"): [KEY]}})
    ctx = R.Ctx(act, 1, act["parts"][1]["articles"][-1], set())
    found = R.extract(ctx, 0, ctx.art["c"][0]["t"], [])
    assert [(r["d"][0], R.check(r, ctx)[0], r["part"]) for r in found] == [(1, "ok", 1), (2, "ok", 1)]


def _article(text, number):
    return P.doc_article(f"Allegato F-art. {number}", f"Art. {number}.\n\n{text}", [])[1]


def test_the_line_that_says_an_article_is_repealed_is_not_its_heading():
    # l. 20 marzo 1865, n. 2248, allegato F, art. 308: the line, the number of a note, and the note
    art = _article("((ARTICOLO ABROGATO DAL D.P.R. 11 LUGLIO 1980, N. 753))\n((37))\n\n---------------\n\nAGGIORNAMENTO (37)\n\n\n"
                   "Il D.P.R. 11 luglio 1980, n. 753 ha disposto l'abrogazione del presente articolo.", 308)
    assert (art["h"], art.get("x"), art["note"]) == ("", True, "ARTICOLO ABROGATO DAL D.P.R. 11 LUGLIO 1980, N. 753")
    # art. 210: the source writes "AGGIORAMENTO"
    art = _article("((ARTICOLO ABROGATO DAL D.P.R. 11 LUGLIO 1980, N. 753))\n((37))\n\n-----------------\nAGGIORAMENTO (37)\n"
                   "Il D.P.R. 11 luglio 1980, n. 753 ha disposto l'abrogazione del presente articolo.", 210)
    assert (art["h"], art.get("x")) == ("", True)
    assert [c.get("note", False) for c in art["c"]] == [False, True]
    # r.d. 30 gennaio 1941, n. 12, art. 30: the number of the note has a letter
    art = _article("((ARTICOLO ABROGATO DAL D.LGS. 19 FEBBRAIO 1998, N. 51))\n((110a))", 30)
    assert (art.get("x"), art["note"]) == (True, "ARTICOLO ABROGATO DAL D.LGS. 19 FEBBRAIO 1998, N. 51")


def test_a_note_with_the_word_misspelt_is_a_note_in_a_paragraph_of_its_own_too():
    # l. 7 agosto 1990, n. 241, art. 2, writes "AGGIORAMENTO" as l. 2248/1865 does
    commi = [{"n": n, "e": "", "t": t, "r": []} for n, t in (("1.", "Il procedimento si conclude."), ("", "AGGIORAMENTO (3)\nLa L. 15/2005 ha disposto."))]
    assert [c.get("note", False) for c in P.split_notes(commi)] == [False, True]


def test_the_last_article_is_repealed_though_the_signatures_follow():
    # r.d. 22 novembre 1914, n. 1486, art. 37: the annex ends with the words of the minister who signed it
    art = _article("((ARTICOLO ABROGATO DAL D.P.R. 30 MAGGIO 2002, N. 115))\n\nVisto, d'ordine di Sua Maesta':\n\nIl ministro\nCavasola.", 37)
    assert (art["h"], art.get("x"), art["note"]) == ("", True, "ARTICOLO ABROGATO DAL D.P.R. 30 MAGGIO 2002, N. 115")
    # d.P.R. 29 marzo 1973, n. 156, art. 413
    art = _article("((ARTICOLO ABROGATO DAL D.LGS. 1 AGOSTO 2003, N. 259))\n\nIl Presidente del Consiglio dei Ministri\nANDREOTTI", 413)
    assert art.get("x")
    # any other text after the line is law until someone reads it
    art = _article("((ARTICOLO SOSTITUITO DAL D.P.R. 30 MAGGIO 2002, N. 115))\n\nLe spese sono a carico dello Stato.", 37)
    assert (art["h"], art.get("x")) == ("", None)


def test_a_repealed_first_comma_leaves_the_article_in_force():
    # r.d. 10 settembre 1914, n. 1326, art. 84: the line speaks of the first comma, and stays in its place
    art = _article("((COMMA ABROGATO DAL REGIO D.L. 23 OTTOBRE 1924, N. 1737)).\n\nPer le copie il notaro non puo' servirsi della stampa.", 84)
    assert (art["h"], art.get("x")) == ("", None)
    assert art["c"][0]["t"].startswith("((COMMA ABROGATO DAL REGIO D.L. 23 OTTOBRE 1924, N. 1737)).\n\nPer le copie")


def test_a_heading_in_brackets_is_still_a_heading():
    art = _article("(Abrogazioni).\n\nSono abrogate le leggi 7 aprile 1881, n. 133, e 8 agosto 1895, n. 486.", 5)
    assert (art["h"], art.get("x")) == ("Abrogazioni", None)


def test_the_index_knows_when_the_articles_of_an_act_were_amended():
    # l. 354/1975, art. 4-bis, r.d. 12/1941 and r.d. 303/1941 (their articles are in annexes): Normattiva gives with each act what
    # it amends (#44)
    law, code = "urn:nir:stato:legge:1975-07-26;354", "urn:nir:stato:regio.decreto:1941-01-30;12"
    mods = [law + "#4 bis", law + "#18", code + "#Ordinamento giudiziario-art. 46", law, law + "#all. A", code + "#Tabella-art. unico",
            "urn:nir:stato:regio.decreto:1941-02-20;303#Codice penale militare di pace - art. 261 bis"]
    assert list(I.amendments({"mods": [["urn:nir:stato:legge:1991-07-12;203#1", m] for m in mods]})) == [
        ("legge:1975-07-26;354", "", (4, 2, 0, 0)), ("legge:1975-07-26;354", "", (18, 0, 0, 0)),
        ("regio.decreto:1941-01-30;12", "ordinamento giudiziario", (46, 0, 0, 0)),
        ("regio.decreto:1941-02-20;303", "codice penale militare di pace", (261, 2, 0, 0))]
    assert list(I.amendments({})) == []
