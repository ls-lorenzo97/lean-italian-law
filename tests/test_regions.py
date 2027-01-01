"""The regional pipeline (tools/regions): the converters on small made-up files in each source's
layout, the readings the regional run adds to tools/state/refs.py, the repealing notes, the
reviews, and the published results against the generated Lean files and docs/regions.md.

None of these tests changes the state modules: the regional run sets its hooks only in
region_refs.setup(), which the tests do not call, and it sets the names and paths of the Lean
generator and of the verdicts on copies of those modules (tools/regions/common.private)."""
import csv
import glob
import gzip
import json
import os
import re
import sys
import time
import types

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "regions"))
sys.path.insert(0, os.path.join(ROOT, "tools", "state"))

import common  # noqa: E402
import emilia_romagna as ER  # noqa: E402
import region_findings as RF  # noqa: E402
import region_index as RI  # noqa: E402
import region_refs as RR  # noqa: E402
import region_texts as RT  # noqa: E402
import toscana as TO  # noqa: E402

RESULTS = os.path.join(ROOT, "results", "regions")


# --- the converters ---

AKN = """<?xml version="1.0" encoding="UTF-8"?>
<akomaNtoso xmlns="http://docs.oasis-open.org/legaldocml/ns/akn/3.0/CSD13">
<meta xmlns=""><notes>
<note id="not1" class="NOTA_NDR"><p>Comma abrogato con <ref href="/it/legge/regione.toscana/2010-01-05/2/main">l.r. 5 gennaio 2010, n. 2</ref>, art. 3.</p></note>
<note id="not2" class="NOTA_NDR"><p>Capo abrogato con l.r. 5 gennaio 2010, n. 2, art. 4.</p></note>
<note id="not3" class="NOTA_NDR"><p>Articolo abrogato con l.r. 5 gennaio 2010, n. 2, art. 5.</p></note>
</notes></meta>
<preface xmlns=""><docDate date="2001-03-02">2 marzo 2001</docDate><docNumber>7</docNumber>
<docTitle>Norme di prova.</docTitle></preface>
<body xmlns="">
<article id="art1"><num>Art. 1</num><heading>- Oggetto</heading>
<clause id="cla"><num>1. </num><content><p>La Regione applica la <ref href="/it/legge/regione.toscana/1999-01-01/3/main#art2-com1">l.r. 3/1999</ref>:</p></content></clause>
<clause id="cla"><content><p>a) una lettera della<ref href="/it/legge/regione.toscana/1999-01-01/3/main">l.r. 3/1999</ref>sono abrogate;</p></content></clause>
<clause id="cla"><num>2. </num><content><p>Abrogato.<noteRef href="not1"/></p></content></clause>
<clause id="cla"><num>5 ter) </num><content><p>Un comma.</p></content></clause>
</article>
<chapter id="chp2"><num>CAPO II<noteRef href="not2"/></num><heading>- Altro</heading></chapter>
<article id="art4"><num>Art. 4</num><heading>- Abrogato<noteRef href="not3"/></heading>
<clause id="cla"><num>1. </num><content><p>Abrogato.</p></content></clause>
</article>
</body></akomaNtoso>"""


def test_toscana_akoma_ntoso():
    a = TO.parse_xml(AKN.encode(), "made-up")
    assert a["key"] == "legge.regionale.toscana:2001-03-02;7" and a["status"] == "live"
    art1, art4 = a["parts"][0]["articles"]
    # a clause without a number continues the comma before it, on a new line, its links shifted
    assert [c["n"] for c in art1["c"]] == ["1.", "2.", "5 ter)"]
    c1 = art1["c"][0]
    assert c1["t"].endswith(":\na) una lettera della l.r. 3/1999 sono abrogate;")  # the spaces the files leave out
    s, e, href = c1["r"][0]
    assert c1["t"][s:e] == "l.r. 3/1999" and href.endswith("#art2-com1")
    s, e, href = c1["r"][1]
    assert c1["t"][s:e] == "l.r. 3/1999" and not href.endswith("#art2-com1")
    # every comma gets its own id ("cla" repeats), a repealed one is marked with its note
    assert len({c["e"] for c in art1["c"]}) == 3
    assert art1["c"][1].get("x") and "Comma abrogato" in art1["c"][1]["notes"][0]
    # an article repealed in full, and the chapter between articles 1 and 4 that lost its articles
    assert art4.get("x") and art4["note"].startswith("Articolo abrogato")
    assert a["parts"][0]["gone"] == [[1, 4, "Capo abrogato con l.r. 5 gennaio 2010, n. 2, art. 4."]]


def _tuscan_article(commi, article_note="", comma_notes=()):
    """Art. 5 of a law of Tuscany: its commi, a note on its number, a note on each comma."""
    notes = [t for t in (article_note, *comma_notes) if t]
    ref = {t: f'<noteRef href="n{i}"/>' for i, t in enumerate(notes)} | {"": ""}
    clauses = "".join(f'<clause id="cla"><num>{n}</num><content><p>{t}{ref[c]}</p></content></clause>'
                      for (n, t), c in zip(commi, (*comma_notes, *[""] * len(commi))))
    return _tuscan_act(f'<article id="art5"><num>Art. 5{ref[article_note]}</num><heading/>{clauses}</article>', notes)["parts"][0]["articles"][0]


def _tuscan_act(articles, notes=()):
    x = (AKN.split("<notes>")[0] + "<notes>" + "".join(f'<note id="n{i}"><p>{t}</p></note>' for i, t in enumerate(notes))
         + "</notes></meta>" + AKN.split("</meta>")[1].split("<article")[0] + articles + "</body></akomaNtoso>")
    return TO.parse_xml(x.encode(), "made-up")


def test_toscana_an_article_is_repealed_wherever_the_note_stands():
    # l.r. 30 dicembre 1971, n. 2, art. 14: the note hangs on the comma
    says = "Articolo abrogato con l.r. 18 febbraio 2005, n. 31, art. 28."
    art = _tuscan_article([("", "Abrogato.")], comma_notes=[says])
    assert (art.get("x"), art.get("note")) == (True, says)
    # l.r. 19 dicembre 1996, n. 95, art. 1, and l.r. 3 marzo 2010, n. 28: on the article, in other words
    for says in ("Abrogato con l.r. 27 dicembre 2011, n. 68, art. 116.", "Capo abrogato con l.r. 9 luglio 2012, n. 35, art. 4.",
                 "Articoli abrogati dall'art. 18 di questa stessa legge."):
        art = _tuscan_article([("", "Abrogato.")], article_note=says)
        assert (art.get("x"), art.get("note")) == (True, says)
    # l.r. 5 dicembre 1995, n. 104, art. 2: no note; a note that says something else does not date the repeal
    assert _tuscan_article([("", "Abrogato.")])["x"] is True and "note" not in _tuscan_article([("", "Abrogato.")])
    art = _tuscan_article([("", "abrogato")], article_note="Articolo inserito con l.r. 2 agosto 2013, n. 46, art. 3.")
    assert art.get("x") is True and "note" not in art


def test_toscana_an_article_repealed_comma_by_comma_is_gone_with_the_last():
    # l.r. 7 maggio 1985, n. 57, art. 5
    art = _tuscan_article([("1.", "Abrogato"), ("2.", "Abrogato")],
                          comma_notes=["Comma abrogato con l.r. 3 gennaio 2005, n. 1, art. 150.", "Comma abrogato con l.r. 16 gennaio 1995, n. 5, art. 41."])
    assert (art.get("x"), art.get("note")) == (True, "Comma abrogato con l.r. 3 gennaio 2005, n. 1, art. 150.")


@pytest.mark.parametrize("text", [
    "Soppresso.",  # l.r. 21 maggio 1975, n. 46, art. 3
    "Abrogato.(1)",  # l.r. 11 settembre 1989, n. 62, artt. 2-4: the mark of a note
    "1) Abrogato.</p><p>2) Abrogato.</p><p>3) Abrogato.",  # l.r. 7 maggio 1985, n. 51, art. 3
])
def test_toscana_an_article_is_repealed_in_other_words(text):
    assert _tuscan_article([("", text)]).get("x")


def test_toscana_words_that_repeal_something_else_are_a_rule():
    # l.r. 6 aprile 1993, n. 23, art. 10; l.r. 27 luglio 1995, n. 83, art. 3
    assert not _tuscan_article([("", "\u00c8 abrogato l'art. 4 della L.R. 3 febbraio 1975 n. 10.")]).get("x")
    assert not _tuscan_article([("1.", "Sono organi dell'Azienda:\na) l'Amministratore;\nb) il Collegio dei revisori;\nc) abrogata.")]).get("x")


@pytest.mark.parametrize("num, heading, text, span", [
    ("Art. 1 \u2013 5", "", "Abrogati.", (0, 6)),  # l.r. 10 maggio 1982, n. 35
    ("", "Artt. 05 - 12", "Abrogati.", (4, 13)),  # l.r. 21 agosto 1989, n. 51
    ("Artt. da 15 a 34 :", "", "Abrogati.", (14, 35)),  # l.r. 2 settembre 1992, n. 42
    ("Art. 1 \u2013 Art. 6", "", "Abrogati.", (0, 7)),  # l.r. 26 aprile 1993, n. 28
    ("Art. 37- Art. 61", "", "Articoli abrogati.", (36, 62)),  # l.r. 21 novembre 2008, n. 62
])
def test_toscana_articles_repealed_under_one_heading(num, heading, text, span):
    says = "Articolo abrogato con l.r. 2 aprile 2002, n.11 , art.1."
    act = _tuscan_act(f'<article id="art5"><num>{num}<noteRef href="n0"/></num><heading>{heading}</heading>'
                      f'<clause id="cla"><num/><content><p>{text}</p></content></clause></article>', [says])
    assert act["parts"][0]["gone"] == [[*span, says]]


def test_toscana_articles_left_out_under_one_heading_are_not_repealed():
    # l.r. 8 febbraio 1994, n. 18: "omissis" says only that the source leaves the text out
    act = _tuscan_act('<article id="art1"><num>Art. 1 - 4</num><heading/><clause id="cla"><num/><content><p>omissis</p></content></clause></article>')
    assert "gone" not in act["parts"][0]


def test_toscana_an_article_stands_while_one_comma_does():
    says = "Comma abrogato con l.r. 3 gennaio 2005, n. 1, art. 150."
    art = _tuscan_article([("1.", "Abrogato."), ("2.", "La Regione applica la legge.")], comma_notes=[says])
    assert not art.get("x") and [bool(c.get("x")) for c in art["c"]] == [True, False]
    # nothing is served of an annex, or of an article of a repealed chapter
    assert not _tuscan_article([]).get("x")
    assert _tuscan_article([], article_note="Capo abrogato con l.r. 3 marzo 2015, n. 22, art. 26.").get("x")
    assert not _tuscan_article([], article_note="Allegato cos\u00ec sostituito con l.r. 4 agosto 2014, n. 46, art. 51.").get("x")


def test_toscana_a_law_repealed_in_full():
    x = AKN.replace('<body xmlns="">', '<body xmlns="" status="removed">').replace(
        "<docTitle>Norme di prova.</docTitle>",
        '<docTitle>Norme di prova.<noteRef href="not9"/></docTitle>').replace(
        "</notes>", '<note id="not9"><p>[Abrogata con l.r. 5 gennaio 2010, n. 2, art. 9]</p></note></notes>')
    a = TO.parse_xml(x.encode(), "made-up")
    assert a["status"] == "repealed" and "Abrogata con" in a["status_note"]


def test_toscana_amendment_without_its_words_gets_its_quotation_marks_back():
    # the files of recent laws keep only the links and the quoted words of an amendment
    x = AKN.replace("<p>Un comma.</p>", '<p><ref href="/it/legge/regione.toscana/1999/60/main#art5-com1">comma 1 '
                    "dell’articolo 5 della l.r. 60/1999</ref><quotedText>all’</quotedText><ref "
                    'href="/it/decreto.legislativo/stato/1999/165/main#art3bis"><quotedText>articolo 3 bis del decreto '
                    "legislativo n. 165 del 1999</quotedText></ref><quotedText>all’</quotedText>"
                    "<quotedText>articolo 6 del d. lgs. 74/2018</quotedText></p>")
    t = TO.parse_xml(x.encode(), "made-up")["parts"][0]["articles"][0]["c"][-1]["t"]
    assert t == ("comma 1 dell’articolo 5 della l.r. 60/1999 “all’” “articolo 3 bis del decreto "
                 "legislativo n. 165 del 1999” “all’” “articolo 6 del d. lgs. 74/2018”")
    # a paragraph with its own words, or its own marks, is left as it is
    a = TO.parse_xml(AKN.encode(), "made-up")
    assert "“" not in a["parts"][0]["articles"][0]["c"][0]["t"]


def test_toscana_links_from_2021_on():
    t = ('<ref href="/it/legge/regione.toscana/2023-03-16/12/main">x</ref>'
         '<ref href="/it/legge/regione.toscana/2019-01-02/1/main#art3">y</ref>'
         '<ref href="/it/legge/regione.toscana/2021-16-04/5/main">a slip</ref>')
    assert TO.links(t) == {(2023, 12): "2023-03-16"}


PAGE = """<html><body><div id="doc_tes_intestazione"><div class="NIR_Vigente">
<h4 class="intestazione">LEGGE REGIONALE  12 maggio 1994, n. 19</h4><div class="titoloDoc">NORME DI PROVA</div></div></div>
<div id="doc_tes_contenuto">
<a name="art1" class="scroll_position"></a><div class="articolo">Art. 1</div><div class="articolo_rubrica">Oggetto</div>
<a name="art1-com1"></a> <div class="lex_p_corpo_alinea corpo"><span class="Comma">1.</span> La Regione applica l'<a href="articolo?urn=urn:nir:regione.emilia.romagna:legge:1980-01-03;1&amp;urn_tl=dl&amp;anc=art47">art. 47 della legge regionale 3 gennaio 1980, n. 1</a>. </div>
<a name="art1-com2"></a> <div class="lex_p_corpo_alinea corpo"><span class="Comma">2.</span> abrogato. </div>
<a name="art2" class="scroll_position"></a><div class="articolo">Art. 2 <div class="ndr"><p class="ndr_mod">(abrogato da art. 21 L.R. 9 marzo 1990 n. 15)</p></div></div>
<a name="art2-com1"></a> <div class="lex_p_corpo_alinea corpo"><span class="Comma">1.</span> abrogato. </div>
</div><div id="doc_piede"></div></body></html>"""


def test_emilia_romagna_page(reg):
    a = ER.parse_page(PAGE, 1994, 19)
    assert a["key"] == "legge.regionale.emilia.romagna:1994-05-12;19" and a["status"] == "live"
    art1, art2 = a["parts"][0]["articles"]
    assert art1["h"] == "Oggetto" and [c["e"] for c in art1["c"]] == ["art1-com1", "art1-com2"]
    c1 = art1["c"][0]
    s, e, href = c1["r"][0]
    assert c1["t"][s:e] == "art. 47 della legge regionale 3 gennaio 1980, n. 1" and "anc=art47" in href
    assert art1["c"][1].get("x") and not art1.get("x")
    assert art2.get("x") and "L.R. 9 marzo 1990 n. 15" in art2["note"]
    # "Legge abrogata da:" with the repealer in the next note
    gone = PAGE.replace('<div class="titoloDoc">NORME DI PROVA</div>',
                        '<div class="titoloDoc">NORME DI PROVA<div class="ndr"><p class="ndr_mod">Legge abrogata da:</p>'
                        '<p class="ndr_mod"><a href="x">art. 79 L.R. 21 dicembre 2017, n. 24</a></p></div></div>')
    g = ER.parse_page(gone, 1994, 19)
    assert g["status"] == "repealed" and g["status_note"] == "Legge abrogata da: art. 79 L.R. 21 dicembre 2017, n. 24"
    assert g["amended_by"] == [] and RF.repealer(g["status_note"])[1] == "2017-12-21"
    # a comma a later law inserted, without an anchor of its own
    x = PAGE.replace('<span class="Comma">2.</span> abrogato. </div>',
                     '<span class="Comma">2.</span> abrogato. </div> <div class="lex_p_corpo_alinea corpo">'
                     '<span class="Comma">2 bis.</span> Un comma inserito. </div>')
    art1 = ER.parse_page(x, 1994, 19)["parts"][0]["articles"][0]
    assert [(c["n"], c["e"]) for c in art1["c"]][1:] == [("2.", "art1-com2"), ("2 bis.", "art1-com2bis")]
    # an article a later law inserted, without an anchor of its own either
    x = x.replace('<a name="art2" class="scroll_position">',
                  '<div class="articolo"><span class="inlinea">Art. 1 bis</span><div class="ndr"><p class="ndr_mod">'
                  '(inserito da art. 2 L.R. 17 luglio 2014 n. 13)</p></div></div><div class="lex_p_corpo_alinea corpo">'
                  '<span class="Comma">1.</span> Inserito. </div><a name="art2" class="scroll_position">')
    arts = ER.parse_page(x, 1994, 19)["parts"][0]["articles"]
    assert [(a["e"], a["n"]) for a in arts] == [("art1", "Art. 1"), ("art1bis", "Art. 1 bis"), ("art2", "Art. 2")]
    assert [(c["n"], c["e"]) for c in arts[1]["c"]] == [("1.", "art1bis-com1")] and "inserito" in arts[1]["notes"][0]


@pytest.mark.parametrize("lines, taken", [
    # l.r. 36/1988, 6/1984 and 13/1978
    (["(Legge già modificata da L.R. 30 gennaio 1995 n. 6,", "infine abrogata da art. 52 L.R. 24 marzo 2000 n. 20)"], 2),
    (["(Legge già modificata da", "L.R. 13 novembre 1984 n. 50 , da", "L.R. 5 settembre 1988 n. 36 e da", "L.R. 18 luglio 1991 n. 17 ; infine",
      "abrogata da art. 52 L.R. 24 marzo 2000 n. 20)"], 5),
    (["(Già modificati articoli 18 e 21 e abrogato art. 19 da art.", "45 L.R. 27 febbraio 1984 n. 6; legge infine abrogata da art.",
      "35 L.R. 18 luglio 1991 n. 17)"], 3),
    # l.r. 2/1985 and 12/1983: no "Legge" at the start
    (["(legge abrogata da art. 64 L.R. 12 marzo 2003 n. 2)"], 1),
    (["Testo abrogato da: L.R. 14 giugno 2024, n. 7 - Allegato A"], 1),
    # l.r. 14/1988 and 35/1992: the act stands on the line below
    (["Legge abrogata:", "art. 2 L.R. 20 dicembre 2013, n. 27"], 2),
    (["Legge abrogata da Allegato A", "L.R. 3 agosto 2022 n. 11"], 2),
    # l.r. 35/1974. l.r. 8/1974: the articles that the repeal leaves out are quoted after the note
    (["(Legge abrogata dall'art. 48 della L.R. 5 gennaio 1993 n. 1", "che abroga la L.R. 17 agosto 1973 n. 30 a cui la presente", "legge si riferisce)"], 3),
    (["(Legge abrogata art. 241 L.R. 21 aprile 1999 n. 3, ad eccezione degli artt. 8 e 9 che si riportano:", '"Art. 8', 'Ricorsi amministrativi")'], 1),
    # another note stays out: l.r. 33/1997
    (["Testo coordinato con le modifiche apportate da:", "art. 2 L.R. 16 luglio 2015 n. 10"], 0)])
def test_the_lines_of_the_note_on_a_repealed_law_are_put_together(lines, taken):
    page = PAGE.replace('<div id="doc_tes_contenuto">', '<div id="NIR_tes_tipo" class="NIR_Abrogato"></div><div id="doc_tes_contenuto">').replace(
        "NORME DI PROVA</div>", 'NORME DI PROVA<div class="ndr">' + "".join(f'<p class="ndr_mod">{t}</p>' for t in lines) + "</div></div>")
    a = ER.parse_page(page, 1994, 19)
    assert a["status"] == "repealed" and a["status_note"] == " ".join(lines[:taken]) and a["amended_by"] == lines[taken:]


def test_designations():
    assert common.desig("Art. 16 bis") == [16, 2, 0, 0]
    assert common.desig("Articolo unico") == [1, 0, 0, 0]
    assert common.desig("Allegato A") is None


# --- the index ---

def _act(articles, status="live", key="legge.regionale.toscana:2001-03-02;7", gone=None):
    p = {"name": "", "articles": articles}
    if gone:
        p["gone"] = gone
    return {"key": key, "date": "2001-03-02", "number": "7", "title": "", "status": status, "status_note": "",
            "parts": [p]}


def _art(n, commi, **kw):
    return {"e": f"art{n}", "n": f"Art. {n}", "d": common.desig(f"Art. {n}"), "h": "",
            "c": [{"n": c, "e": f"art{n}-c{i}", "t": "testo", "r": []} for i, c in enumerate(commi)], **kw}


def test_index_reads_bracketed_comma_numbers_and_gone_chapters():
    a = RI.act_of(_act([_art(1, ["1.", "5 ter)"]), _art(4, ["1."])], gone=[[1, 4, "Capo abrogato con l.r. 2/2010"]]))
    am = a.parts[0][1]
    assert (5, 3) in am[(1, 0, 0, 0)][1]  # "5 ter)" is comma 5 ter
    assert am[(2, 0, 0, 0)][0] and am[(3, 0, 0, 0)][0]  # in the repealed chapter: repealed
    assert a.parts[0][3] == 0


def test_index_names_no_act_where_two_repealed_what_is_missing_at_one_place():
    # l.r. Piemonte 67/1980: titles III and IV stood between articles 6 and 14, and the page does not say where the one ended
    third = "Gli articoli di questo titolo sono stati abrogati dal terzo comma dell'articolo 19 della l.r. 45/1994."
    fourth = "Il Titolo IV \u00e8 stato abrogato dal comma 1 dell'articolo 7 della l.r. 13/2003."
    am = RI.act_of(_act([_art(6, ["1."]), _art(14, ["1."])], gone=[[0, 6, third], [6, 14, third], [6, 14, fourth]])).parts[0][1]
    assert am[(1, 0, 0, 0)] == (True, {}, third, {})
    assert am[(7, 0, 0, 0)] == am[(13, 0, 0, 0)] == (True, {}, third + " (oppure) " + fourth, {})


def test_index_does_not_call_missing_what_the_source_left_out():
    # no article text at all (a law kept as a scanned annex): no article map
    assert RI.act_of(_act([])).parts == []
    # articles 1 to 13 dropped by the source ("Legge parzialmente abrogata"): unknown, not missing
    a = RI.act_of(_act([_art(14, ["1."]), _art(15, ["1."])]))
    assert a.parts[0][3] > 0
    # an original text (a bulletin's), or a law whose status the source does not give: the law as a whole only
    assert RI.act_of({**_act([_art(1, ["1."])], status=""), "text": "original"}).parts == []
    assert RI.act_of({**_act([_art(1, ["1."])]), "text": "originale (elenco: Testo = Originale)"}).parts == []  # Basilicata


# --- the reading of references ---

@pytest.fixture
def reg(monkeypatch):
    acts = {"legge.regionale.toscana:1999-01-01;3": None, "legge.regionale.puglia:1998-04-02;28": None,
            "legge.provinciale.provincia.trento:1988-08-29;28": None}
    monkeypatch.setattr(RR, "REG", {"acts": acts, "dn": {("toscana", "1999-01-01", "3"): "legge.regionale.toscana:1999-01-01;3",
                                                         ("provincia.trento", "1988-08-29", "28"): "legge.provinciale.provincia.trento:1988-08-29;28"},
                                    "yn": {("puglia", "1998", "28"): ["legge.regionale.puglia:1998-04-02;28"],
                                           ("toscana", "1999", "3"): ["legge.regionale.toscana:1999-01-01;3"],
                                           ("provincia.trento", "1988", "28"): ["legge.provinciale.provincia.trento:1988-08-29;28"]}, **RI.regulations(acts),
                                    "in_force": {}})
    monkeypatch.setattr(RR, "SITE_IDS", {("lazio", "123"): "legge.regionale.lazio:2000-01-01;5",
                                         ("provincia.trento", "760"): "legge.provinciale.provincia.trento:1988-08-29;28"})


def test_regional_links(reg):
    k = "legge.regionale.toscana:1999-01-01;3"
    assert RR.href_hook("/it/legge/regione.toscana/1999-01-01/3/main#art2-com1")[:2] == (k, "art_2-com1")
    assert RR.href_hook("/it/legge/regione.toscana/1999/3/main")[:2] == (k, "")
    assert RR.href_hook("articolo?urn=urn:nir:regione.toscana:legge:1999-01-01;3&dl_t=text/xml&anc=art7")[:2] == (k, "art_7")
    assert RR.href_hook("https://arianna.cr.piemonte.it/x?urnLegge=urn:nir:regione.toscana:legge:1999-01-01;3@2026-12-10#art1-com1")[:2] == (k, "art_1-com1")
    assert RR.href_hook("//bussolanormativa.consiglio.puglia.it/public/leges/azione.asp?K=1998LV28#art5")[:2] == (
        "legge.regionale.puglia:1998-04-02;28", "art_5")
    assert RR.href_hook("https://www.consiglio.regione.lazio.it/consiglio-regionale/?vw=leggiregionalidettaglio&id=123&sv=vigente#art5bis")[:2] == (
        "legge.regionale.lazio:2000-01-01;5", "art_5bis")
    assert RR.href_hook("https://www.consiglio.regione.lazio.it/?vw=leggiregionalidettaglio&id=9&sv=storico")[0] == "@outside"
    assert RR.href_hook("/akn/it/act/legge/stato/1990-08-07/241/!main") is None  # Normattiva's form: the state reading
    # Puglia's "S" (the text as first published) is the same law
    assert RR.href_hook("//bussolanormativa.consiglio.puglia.it/public/leges/azione.asp?K=1998LS28")[0] == "legge.regionale.puglia:1998-04-02;28"
    # Sardegna by number and year; an article with its latin suffix
    assert RR.href_hook("https://leggiregionali.regione.sardegna.it/legge/12/2007/articolo/25%20bis") == (
        "@outside", "art_25bis", "legge.regionale.sardegna:2007;12")
    # Trento: the archive page named by the act, the dispatcher by the law's id, a decree of the President
    k = "legge.provinciale.provincia.trento:1988-08-29;28"
    assert RR.href_hook("/leggi-e-archivi/codice-provinciale/archivio/Pages/Legge provinciale 29 agosto 1988, n. 28_760.aspx")[0] == k
    assert RR.href_hook("/_layouts/15/dispatcher/doc_dispatcher.aspx?app=clex&at_id=760")[0] == k
    assert RR.href_hook("/leggi-e-archivi/codice-provinciale/archivio/Pages/Decreto del Presidente della Provincia "
                        "14 giugno 2001, n. 21-72_1234.aspx")[0] == "@outside"


def test_the_keys_of_the_province_of_trento(reg):
    assert RI.region_of("legge.provinciale.provincia.trento:1993-08-12;20") == "provincia.trento"
    assert RI.region_of("decreto.presidente.provincia.provincia.trento:2001-06-14;21-72/Leg") == "provincia.trento"
    assert RI.kind_of("legge.provinciale.provincia.trento:1993-08-12;20") == "legge.provinciale"
    assert RI.kind_of("legge.statutaria.marche:2005-01-08;1") == "legge.statutaria"
    assert RF.region_of_key("decreto.presidente.giunta.provinciale.provincia.trento:1952-03-08;2") == "provincia.trento"
    assert RF.repealer("Legge abrogata dall'art. 18 e allegato A, n. 12 della l.p. 3 novembre 2009, n. 13.")[1] == "2009-11-03"


def test_a_mention_inside_another_acts_title_is_the_titles():
    t = ("ai sensi della legge regionale 3 maggio 2007, n. 27 (Misure di razionalizzazione delle spese. "
         "Modifiche alla legge regionale 5 agosto 2003, n. 44), e dell'articolo 7 della l.r. 25/1998 (Norme)")
    assert RR.in_title(t, t.index("5 agosto"))
    assert not RR.in_title(t, t.index("articolo 7"))
    t = "della l.r. 65/2014 (articolo 4), si applica"  # a bracket that names an article is a reference
    assert not RR.in_title(t, t.index("articolo 4"))
    t = ("all'allegato 5 al decreto ministeriale 4 agosto 1988 n. 375 (norme di esecuzione della legge 11 giugno 1971 "
         "n. 426 , sulla disciplina del commercio)")  # a title in lower case (Liguria)
    assert RR.in_title(t, t.index("legge 11 giugno"))
    t = "della l.r. 65/2014 (e successive modificazioni), si applica la legge 10/1977"
    assert not RR.in_title(t, t.index("legge 10/1977"))


def test_who_amended_and_lists_of_what_is_gone_are_not_rules():
    t = "continuano ad applicarsi le disposizioni della l.r. 52/1999, come modificata da ultimo dalla legge regionale 2 aprile 2002, n. 13"
    assert RR._AMENDER_LAST.search(t, 0, t.index("legge regionale 2 aprile"))
    t = "svolgono le funzioni dei seguenti organi già soppressi:\na) la commissione di cui all'art. 8 della l. 475/1968."
    colon = t.rfind(":", 0, t.index("art. 8"))
    assert RR._GONE_LEAD.search(t, 0, colon)


@pytest.mark.parametrize("words, link, kept", [
    ("Alla lettera c bis) del comma 2 dell’articolo 21 octies della l.r. 32/2002", (2, 2), None),  # the link says 2 bis
    ("del comma 2 bis dell'art. 4 della legge n. 241 del 1990", (2, 2), (2, 2)),
    ("ai sensi del secondo comma dell'art.35 della legge regionale", (2, 1), (2, 1)),
    ("dall'art. 11, I comma, della Legge regionale", (1, 1), (1, 1)),
    ("dal 4º comma dell’ art. 1 della legge", (4, 1), (4, 1)),
    ("dell'art. 11 comma primo della L.R. 6 luglio 1977 n. 31", (1, 1), (1, 1)),
    ("l’articolo 82 della legge regionale 18 giugno 2012, n. 29", (50, 1), (50, 1)),  # no comma in the words
])
def test_a_links_comma_gives_way_to_the_words(words, link, kept):
    assert RR.tag_comma(words, 0, len(words), link) == kept


def test_a_link_to_an_article_of_the_act_itself():
    assert RR.href_hook("#art29-com2") == (RR.R.SELF, RR.frag_of("art29-com2"), "own article")


@pytest.mark.parametrize("t, amending", [
    ("La tabella A/ 1 allegata alla legge regionale 17 maggio 1980, n. 45, viene sostituita dalla seguente:", True),
    ("Con la presente legge, l'art. 2 della legge regionale n. 42 del 12 dicembre 1979 è integrato con l'aggiunta del seguente comma:", True),
    ("Al comma 4, articolo 2 della legge regionale 27 agosto 2002, n. 17, sono eliminate le parole da \"legge\" fino a \"sanitaria\"", True),
    ("L art. 36 della legge regionale 22 maggio 1985, n. 37 e così sostituito:", True),
    ("Al secondo rigo del comma 2 dell'art. 9 della L.R. n. 41 del 1997 eliminare le parole \" comprese \" e sostituirle con \" beneficiarie \".", True),
    ("Dopo l' articolo 34 della l.r. 9/2004 , \u00e9 inserito il seguente: \" Art. 34 quinquies.", True),
    ("Dalla data di entrata in vigore della presente legge, il comma 5 dell\u2019articolo 28 bis della l.r. 33/2013 cessa di avere effetto", True),
    ("L'articolo 3 della l.r. 2/2010 si interpreta nel senso di applicazione dell'articolo 125 del d.lgs. 163/2006", True),
    ("Nella lettera c) del comma 1 dell'articolo 61 della l.r. 68/2011 le parole: “ 1° dicembre 2012” sono, in entrambi i casi, sostituite dalle seguenti:", True),
    ("Alla legge regionale 28 agosto 2001, n. 18 le date \"1 luglio 2000\" e \"29 febbraio 2000\" sono, rispettivamente, sostituite dalle date", True),
    ("Al comma 2 dell'articolo 8 della legge regionale 10 aprile 1995, n. 28 , dopo la parola \" approvazione \", vanno aggiunte le seguenti parole:", True),
    ("Al secondo comma dell'articolo 7 della l.r. 16/1983 dopo la parola \"pubblicazione\" si aggiunge la parola \"telematica\".", True),
    ("All'articolo 5, ultimo capoverso, si sostituiscono le parole “La cartella clinica” con le parole", True),
    ("Il 2° comma dell'art. 5 della L.R. 3 settembre 1981, n. 42 , viene integrato nei seguenti termini:", True),
    ("All'articolo 2 della legge regionale 3 settembre 2002, n.20, alla fine del comma 1 aggiungere:", True),
    ("Alla lettera a) del comma 3 dell'art. 3 della L.R. 10 dicembre 1997, n. 41sono aggiunte le seguenti parole:", True),
    ("Il comma 12 dell'articolo 27 della L.R. 20/2000 è sostituto dal seguente:", True),
    ("All'articolo 20 della legge regionale n. 21/2002 sostituire il comma 8 con il seguente:", True),
    ("La legge regionale 11 aprile 1985, n. 36, alla tabella \"B\", sostituire la denominazione del 4^ Ufficio caccia con: Servizio tecnico", True),
    ("Il comma 7 dell'art. 16 della L.R. 2 febbraio 2001, n.6, è così riformulato:", True),
    ("L'articolo 9, comma 4 è cosi interamente sostituito \"Il capo di Gabinetto", True),
    ("La lettera e) dell'articolo 10 della legge regionale 16 marzo 1973, n. 7 e' cosi' integrato:", True),
    ("L'articolo 27 della legge regionale 1 luglio 1981, n. 34, come integrato dalla l.r. 26/1982, è ulteriormente così modificato:", True),
    ("Il 2° comma dell art. 2 della LR 11 maggio 1990, n. 30, viene così come di seguito sostituito:", True),
    ("L' articolo 26 della legge regionale 7/1996 è integrato con le seguenti coppie di capitoli:", True),
    ("L'art. 1 della L. R. 11 marzo 1974, n. 19 è stato sostituito con il seguente:", True),
    ("La legge regionale 3 marzo 1973, n. 6, viene modificata ed integrata dalla presente legge.", True),
    ("Al comma 3 dell'articolo 9 della Legge Regionale 18 marzo 2000 n. 7 vengono eliminate le abrogazioni dei commi 5 e 6", True),
    ("L art. 14 della legge regionale 20 gennaio 1975, n. 6 e sostituito dal seguente:", True),
    ("Dopo il comma 2 dell art. 33 della legge regionale 26 aprile 1995, n. 27, e aggiunto il seguente comma:", True),
    ("L'art. 38 della L.R. 9 gennaio 1995, n.2, cessa la sua efficacia.]", True),
    ("In caso di assenza ne fa le veci il membro piu' anziano il quale e', a sua volta, sostituito dal rispettivo membro supplente.", False),
    ("Il limite fissato con la L.R. 27 gennaio 1981, n. 5 a cui vanno aggiunti i benefici previsti dalla presente legge.", False),
    ("Gli incarichi di sostituto del dirigente di cui alla legge provinciale 29 aprile 1983, n. 12 sono prorogati.", False),
    ("La Giunta può sostituire il commissario di cui all'articolo 3 della legge regionale n. 5 del 1990.", False),
    ("La commissione di cui all'articolo 5 della legge regionale n. 3 del 1990 è integrata da due esperti.", False),
    ("Gli interventi previsti dalla legge regionale n. 20 del 1979 vengono finanziati con lire 860.000.000.", False),
    # what is added or replaced is not the text of a law
    ("Ai criteri di scelta indicati nell'art. 8 della presente legge, si aggiungono i seguenti altri:", False),
    ("Al coordinatore di cui all'articolo 5 si aggiunge il seguente personale:", False),
    ("Nel patentino previsto dalla legge regionale n. 9 del 1983 va inserita la seguente annotazione:", False),
    ("L'ente provvede in via sostitutiva, con costo a carico del concessionario, per eliminare: a) le trasformazioni", False),
    ("I soggetti di cui alla legge regionale n. 28 del 2006 sono tenuti altresì ad inserire la seguente clausola:", False),
    ("Ogni cinque anni la relazione di cui al comma 2 è integrata con le seguenti informazioni:", False),
    ("Per gli impianti indicati all'art. 2, comma 1, la domanda è integrata con i seguenti dati: a) ubicazione dell'impianto", False),
    ("Al valore del terreno è sottratto il plusvalore di cui all'art. 19 della legge, e aggiunti i seguenti costi:", False),
    ("La convenzione stipulata ai sensi dell'articolo 5 della legge provinciale n. 10 del 1980 cessa la propria efficacia", False),
    # wordings read on the texts of the regions, one law each (Lazio, Sardegna, Puglia, Campania, Calabria, Toscana, Marche, Trento ...)
    ("All'articolo 2, comma 1 della legge regionale 15 ottobre 1991, n. 64, è eliminata la frase \"per una quota", True),
    ("Nell'articolo 30 della legge regionale 19 maggio 1981, n. 17, è eliminata l'espressione «da presentarsi", True),
    ("Al comma 2 dell'articolo 16 della legge regionale n. 42 del 1995 sono eliminate le seguenti parole:", True),
    ("Al comma 4 dell'articolo 3 della legge regionale n. 11 del 1983 è eliminato il riferimento alla lettera c).", True),
    ("All'articolo 6 della legge regionale n. 11 del 1983 sono eliminati i commi 2 e 3.", True),
    ("Al comma 1 dell'articolo 9 della legge regionale n. 11 del 1983 è eliminata la lettera b).", True),
    ("Dopo l'articolo 7 della legge regionale n. 45 del 1980, e' introdotto il seguente:", True),
    ("Nell'articolo 29 della legge regionale 5 maggio 1983, n. 11, sono introdotti, dopo il secondo comma, i seguenti:", True),
    ("Alla legge regionale 18 luglio 2008, n. 24 sono introdotte le seguenti modifiche:", True),
    ("Al terzultimo rigo dell ultimo comma dell art. 31 della legge regionale 12 maggio 1980, n. 42 è introdotta la seguente variazione:", True),
    ("All'articolo 5, comma 1, lettera a), della legge regionale 1° settembre 1993, n. 33, si aggiunge: \"12) fiume Sarno\".", True),
    ("All'art. 1 della legge regionale 29 dicembre 1978, n. 61, si aggiunge il comma seguente:", True),
    ("Allart. 9, si sostituisce il secondo capoverso con il seguente:", True),
    ("Al terzo comma dellart. 24 della legge regionale 22 maggio 1985, n. 37, e aggiunto: ... nonchè", True),
    ("All art. 2 della legge regionale 25 gennaio 1977, n. 2, e aggiunta, dopo la lettera t) del comma 1, la seguente lettera u):", True),
    ("Dopo l art. 3 della legge regionale 25 gennaio 1977, n. 2, e inserito il seguente:", True),
    ("L art. 3 della legge regionale 25 gennaio 1977, n. 2, e modificato dal seguente:", True),
    ("Al comma 12, articolo 6, della legge regionale 11 agosto 2010, n. 21, sostituire la frase «dalla scadenza", True),
    ("Alla lettera a), comma 1, articolo 5 della legge regionale n. 33, aggiungere all'elenco delle aree protette: \"13) diecimare\".", True),
    ("Le parole \"presentando un nuovo progetto\" sono sostituire dalle seguenti:", True),
    ("Il quarto e il sesto comma dell'articolo 42 della legge regionale 23 marzo 1979, n. 19, sono, rispettivamente sostituiti dai seguenti:", True),
    ("All'articolo 4, come sostituito dall'articolo 5 della legge regionale 9 gennaio 1996, n.3 aggiunta la seguente frase:", True),
    ("Alla fine della lettera a) del comma 2sono aggiunte le parole:", True),
    ("Al comma 2 dell'articolo 10 della l.r. 70/2004 sono in fine aggiunte le seguenti parole:", True),
    ("L'articolo 24 della legge regionale n. 4 del 1984, sostituito dal seguente:", True),
    ("La rubrica dell'articolo 33 della legge regionale 21 ottobre 1963, n. 29 è nel solo testo tedesco sostituita dalla seguente:", True),
    ("Sono conseguentemente modificati: a) l'elenco contenuto nel comma 4 dell'articolo 30 della legge regionale n. 4;", True),
    ("I limiti di importo stabiliti dall'articolo 20 della legge regionale 6 settembre 1976, n. 45, sono così aggiornati e modificati:", True),
    ("Il cap. 3110 istituito con legge regionale 26 gennaio 1974, n. 7 e la cui denominazione, dal 1981, sarà così sostituita:", True),
    ("Il comma 2 dell'articolo 3 della legge regionale 26 gennaio 1974, n. 7 va così modificato:", True),
    ("Il comma 2 dell'articolo 3 della legge regionale 26 gennaio 1974, n. 7 risulta così sostituito:", True),
    ("Il comma 2 dell'articolo 3 della legge regionale 26 gennaio 1974, n. 7 è così ulteriormente modificato:", True),
    ("L'allegato n. 2 alla presente legge sostituisce l'allegato \"B\" alla legge regionale 17 agosto 1984, n. 41", True),
    ("Al personale spetta il trattamento di cui all'allegata tabella B), che sostituisce la tabella B) di identica denominazione, allegata - in forza dell'art. 32 - "
     "alla legge regionale 15 giugno 1979, n. 26.", True),
    ("Le disposizioni della presente legge: a) sostituiscono le seguenti norme statali: 1) gli articoli 13 e 14 della legge 17 agosto 1942, n. 1150", True),
    ("L'art. 10 della presente legge sostituisce il decreto legislativo luogotenenziale 27 luglio 1945, n. 475", True),
    ("Le disposizioni di cui alla presente legge sostituiscono, per quanto non compatibili, le disposizioni: a) del regio decreto legge", True),
    ("La presente legge abroga e sostituisce la precedente legge regionale 26 giugno 1980, n. 92.", True),
    ("All'articolo 12, comma 1 della l.r. 70/2004 sono infine aggiunte le seguenti parole:", True),
    ("Al primo comma dell'articolo 8 della legge regionale 15 gennaio 1983, n. 2, sostituire dopo << INADEL >> la", True),
    ("Al comma 3 dell'art. 16 della legge regionale n. 45/2004, dopo le parole «Commissione competente» inserire «e nel rispetto", True),
    ("Alla tabella dell'articolo 12 della legge regionale n. 13/96 sopprimere \"16 ed oltre\" e", True),
    ("Gli ambiti di competenza indicati nell'allegato \"A\" della legge regionale 4 luglio 1991, n. 11 sono stati modificati: Area generale", True),
    ("L'appendice E della legge provinciale 9 novembre 1987, n. 26, è stata aggiornata ed integralmente sostituita: essa cambia denominazione", True),
    ("Sostituisce inoltre la legge regionale 21/8/1977, n.46 la cui validità resta limitata agli interventi in essa previsti", True),
    ("La presente legge sostituisce, limitatamente all'ambito delle competenze regionali, le relative norme contenute nel D.L. 12/4/1948", True),
    ("La presente legge modifica e integra gli articoli 10 e 11 della L.R. n. 54/1980.", True),
    ("Il presente regolamento modifica il Regolamento per la concessione di contributi ai presidi previsti dall'art. 18 della legge regionale "
     "25 settembre 1996, n. 41", True),
    ("Il presente articolo parzialmente modifica gli artt. 1 e 2 della legge regionale 14 maggio 1975, n. 29", True),
    ("Le nuove strutture ospedaliere indicate nel comma 1 modificano ed integrano l'allegato A, della legge regionale 12 dicembre 1997, n. 61", True),
    ("Al comma 7 dell'articolo 3 della l.r. 13/2005 sono premesse le seguenti parole:", True),
    ("Al comma 1 dell'articolo 21 della legge regionale 13 settembre 1999, n. 20 è premesso il seguente comma:", True),
    ("Al regolamento emanato con decreto del Presidente della giunta provinciale 4 dicembre 1996, n. 47 sono apportate le seguenti "
     "integrazioni:", True),
    # the place and the words of the law in quotation marks, whatever is done with them, and whatever the misprint
    ("Al comma 3 dell'articolo 39 della l.r. 33/1987, da ultimo modificata dalla l.r. 12/1999 e successive modifiche, le parole: <>.", True),
    ("Al comma 2-bis dell'art. 28 della L.R. n. 2 del 1995, l'espressione “e le squadre di caccia al cinghiale,” è eliminata.", True),
    ("1) Al comma 1 dell'articolo 3 del regolamento, emanato con decreto del 29 agosto 1989, n. 21, le parole \"iscritto al servizio\" sono "
     "cancellate.", True),
    ("È ratificato il decreto legislativo presidenziale 13 giugno 1949, n. 18, con le seguenti modificazioni: - sopprimere l' articolo 2; "
     "- all' articolo 1 aggiungere dopo le parole « di un contributo annuo » le altre", True),
    ("È emanato il testo unico, integrato in adunanza 14 gennaio 1975, col testo seguente, da aggiungere all'art. 8, dopo il quarto comma: \"", True),
    ("All'articolo 11 della legge regionale 3 agosto 1982 n. 49 la parola «di trasferimento» deve intendersi «di trasferta».", True),
    ("Al comma 2, lettera h, dell'articolo 10 le parole: “tutte le spese non capitalizzate”, sono sostuite con le seguenti:", True),
    ("All'allegato A, Titolo «Segretariato Generale»: dopo le parole: «Elenco delle strutture» viene inserita la seguente struttura:", True),
    ("Alla fine del primo comma dell'art. 17 dopo le parole... \"Amministrazioni pubbliche, si sopprime il punto e viene aggiunto… e della scuola\"",
     True),
    # a comma that ends another's effect, whatever the verb
    ("La legge provinciale 12 settembre 1967, n. 7 e l'articolo 1 della legge provinciale 16 agosto 1977, n. 16 cessano di avere applicazione", True),
    ("A decorrere dall'entrata in vigore della presente legge cessa di essere applicata la legge provinciale 6 novembre 1978, n. 44", True),
    ("A decorrere dal medesimo esercizio cessano di trovare applicazione l'articolo 22 della legge provinciale 12 settembre 1994, n. 4", True),
    ("Dalla data di entrata in vigore della presente legge cessa l'applicazione delle norme contenute negli articoli 185 e 186 della legge", True),
    ("A decorrere dal 1° novembre 2009 cessa l'applicazione del comma 8 dell'articolo 3 della legge regionale 31 dicembre 2007, n. 40", True),
    ("Con l'entrata in vigore del presente regolamento cessano gli effetti della legge regionale 3 marzo 1995, n. 7.", True),
    ("Dal 1° gennaio 2019, l'art. 2, comma 13 della legge regionale n. 27/2014, cessa di avere efficacia.", True),
    ("Con l'entrata in vigore della presente legge il decreto legislativo presidenziale 31 ottobre 1951, n. 31 cessa di avere efficacia.", True),
    ("Con l'entrata in vigore della presente legge cessano di avere efficacia tutte le altre norme incompatibili", True),
    ("Dalla stessa data cessa di produrre effetti il secondo comma dell'articolo 5 della legge regionale n. 3 del 1990.", True),
    ("Gli articoli 4 e 5 della legge regionale 9 gennaio 1995, n. 2, cessano la loro efficacia.", True),
    ("Fatto salvo quanto previsto dall'articolo 29 cessano di applicarsi, per quanto attiene gli esercizi alberghieri e di affittacamere: "
     "a) gli articoli 31 e 75 della legge provinciale 22 dicembre 1983, n. 46", True),
    ("Dalla data di entrata in vigore della presente legge cessano di avere applicazione nel territorio provinciale, in particolare: "
     "a) gli articoli 86, 87 e 93 del testo unico delle leggi di pubblica sicurezza", True),
    ("Dalla data di entrata in vigore del presente regolamento cessano di trovare applicazione sul territorio provinciale: "
     "a) il regio decreto 14 agosto 1920, n. 1285", True),
    ("Il primo, secondo e terzo comma dell'art. 5 della legge regionale 9 gennaio 1995, n. 2 cessano di applicarsi", True),
    # what the old law grants ends with it: the pharmacies of 1980 (Piemonte, Umbria, Emilia-Romagna, Lazio)
    ("Cessano di avere applicazione le esenzioni e le agevolazioni tributarie di cui alla legge 22 maggio 1913, n. 468", True),
    ("A decorrere dalla data di entrata in vigore della presente legge non si applicano più in Piemonte le disposizioni di cui al "
     "R.D. 24 maggio 1925, n. 1102", True),
    ("Dalla stessa data non si applicano piu' nella regione Valle d'Aosta le disposizioni della legge 16 giugno 1939, n. 1111", True),
    ("A decorrere dall'entrata in vigore di quest'articolo non è più applicabile in provincia di Trento l'articolo 10 del decreto-legge "
     "28 maggio 1981, n. 251", True),
    ("Dalla data di entrata in vigore del regolamento non trova più applicazione la legge regionale 14 luglio 1988, n. 34", True),
    ("L'articolo 4, comma 7, e l'articolo 50, commi 1, 2, 3 della l.r. 26/2009 non sono più applicabili.", True),
    ("Dalla data di entrata in vigore del presente articolo cessano di applicarsi il titolo II del regio decreto 11 dicembre 1933, n. 1775", True),
    ("Con la stessa data cessa di avere applicazione il disposto di cui al n. 3 del secondo comma dell'articolo 60 del D.P.R. 30 giugno 1972", True),
    ("Cessano di avere applicazione sul territorio regionale, se non richiamate dalla stessa legge ovvero se in contrasto con le norme da essa "
     "recate, tutte le disposizioni regolamentari e legislative contenute nel d.p.r. 327/2001", True),
    ("Cessa, nei confronti del personale interessato, l'applicazione dell'articolo 1 della legge regionale 21 marzo 1982, n. 4", True),
    ("La L.R. 17 luglio 1996, n. 52, cessa di avere efficacia alla data del 30 giugno 1997.", True),
    ("Dalla data di entrata in vigore della presente legge cessa di applicarsi la disciplina prevista per le guide turistiche dall'articolo 123, "
     "primo e terzo comma del regio decreto 18 giugno 1931, n. 773", True),
    ("La presente legge abroga: a) la legge regionale 6 aprile 1987, n. 7", True),
    ("La presente norma abroga l'Art. 11 della L.R. 42/98 e la L.R. dell'11.06.1997 n. 28", True),
    ("Le disposizioni della presente legge abrogano: a) gli articoli 10 e 11 della legge regionale 28 febbraio 1983, n. 6", True),
    ("Le disposizioni del presente testo unico abrogano le seguenti leggi e disposizioni regionali:", True),
    ("Con la presente legge si abrogano gli articoli 4 e 20 della legge regionale 13 agosto 1993, n. 17", True),
    ("Il presente regolamento sostituisce ed abroga quello approvato con decreto del Presidente della Regione 31 maggio 2002, n. 160", True),
    ("I regolamenti di esecuzione stabiliscono la data di abrogazione delle seguenti disposizioni: a) la legge provinciale 31 ottobre 1983, "
     "n. 35", True),
    # "viene sostituito", "vengono inseriti": of a piece of a law's text
    ("Al 3° comma dell'art. 9 viene aggiunto il seguente testo: \" Gli elenchi", True),
    ("All' ultimo comma dell' art. 5 viene aggiunto: << Tale contributo sarà corrisposto", True),
    ("Allo stesso articolo 5 vengono aggiunti, dopo il terzo comma, i seguenti commi:", True),
    ("Le parole: \" Per le istanze già presentate \" vengono sostituite da un comma aggiuntivo che recita:", True),
    ("Articolo del T.U. che viene sostituito o aggiunto con la presente legge e comma che prevede la spesa", True),
    ("L'art. 1 della legge regionale 14 dicembre 1950, n. 68, viene sostituito dalla presente legge.", True),
    ("Nell'allegato A. della legge provinciale 21 maggio 1981, n. 11, viene aggiunto con decorrenza dal 1987 il seguente ufficio:", True),
    ("Nellart. 1 della legge regionale 14 aprile 1975, n. 34, ai comuni della 5ª zona omogenea viene aggiunto il comune di Gioia del Colle.", True),
    ("Gli allegati di cui all'articolo 7 della legge regionale n. 9 del 2021 vengono sostituiti secondo la seguente indicazione:", True),
    ("Viene soppresso il secondo comma dell'articolo 3 della legge regionale 5 maggio 1983, n. 11.", True),
    ("Nel primo e quarto comma dell'art. 28 della Legge regionale numero 42 del 2 agosto 1982, il termine «acquisito» viene sostituito", True),
    ("La denominazione di cui all'art. 6 della legge regionale n. 4 del 1999, viene sostituita con quella di \"Alto Crotonese\"", True),
    ("Il terzo punto dell'art. 14 del Regolamento regionale n. 7/2012 viene sostituito integralmente dal seguente:", True),
    ("La tabella \"C\" allegata alla legge regionale 19 ottobre 1984, n. 49, viene sostituita dalla nuova tabella \"C\"", True),
    ("L'appendice C della legge provinciale 9 novembre 1987, n. 26 viene sostituita con un elenco aggiornato", True),
    ("Al punto 14 Cultura tedesca dell'allegato A della legge provinciale viene aggiunta la competenza «integrazione».", True),
    ("2001, n. 0292/Pres. dopo il comma 1. viene aggiunto il seguente com«2. Agli effetti dell'erogazione della sovvenzione", True),
    ("4) alla lettera u) la parola: \"Elettrodi\", e sostituita da: \"Elettrodotti\";", True),
    ("Al punto f), la parola \"il\" viene sostituita da: \"l'obbligo del\".", True),
    ("Nell'allegato 1 del regolamento regionale 10 agosto 2017, n. 14 (Regolamento per la disciplina delle strutture ausiliarie), nella sezione "
     "che riguarda il Dipartimento della Presidenza della Giunta regionale e le strutture che ne dipendono, dopo la Segreteria tecnica "
     "dell'agenda digitale e la struttura del responsabile della prevenzione, viene inserita la Segreteria", True),
    ("Allo stesso n. 3 sopracitato vengono aggiunti, dopo il terzo comma, i seguenti altri: «", True),
    ("Ai sensi dell'articolo 2 della legge regionale 20 gennaio 1982, n. 10, il capitolo 1752 viene inserito nell'elenco n. 1 allegato ai bilanci.", False),
    ("La Regione realizza il sistema informativo, nel quale vengono inserite le informazioni di cui all'articolo 14 della legge n. 157 del 1992.", False),
    ("Le domande non conformi alle disposizioni della legge regionale 23 marzo 1984, n. 19 non vengono inserite in graduatoria.", False),
    ("Una copia del verbale viene inserita nel libretto di immatricolazione ai sensi degli articoli 5 e 6 della legge.", False),
    ("In caso di assenza il presidente viene sostituito dal vicepresidente nominato ai sensi dell'articolo 4 della legge.", False),
    ("I consiglieri di cui all'articolo 5 vengono sostituiti con le stesse modalità con le quali sono stati nominati.", False),
    ("Ai criteri dell'articolo 5 vengono aggiunti 3 punti per ciascun figlio.", False),
    ("Il comitato di cui all'articolo 3 della legge regionale n. 5 del 1990 è integrato con i seguenti componenti:", False),
    ("Sono eliminati i seguenti cespiti dell'inventario di cui alla legge regionale n. 5 del 1990:", False),
    ("Nel bilancio della Regione per l'anno finanziario 1988 sono introdotte le seguenti variazioni:", False),
    ("Ai sensi dell'articolo 30 della legge regionale n. 11 del 1983 nel bilancio sono introdotte le seguenti variazioni:", False),
    ("Nell'elenco n. 3 allegato al bilancio per l'anno 1975, sono introdotte le seguenti modificazioni:", False),
    ("Alla legge regionale 29 dicembre 2014, n. 5 (Bilancio di previsione 2015-2017) sono introdotte le seguenti modifiche:", True),
    ("Nella tabella B allegata alla legge regionale 13 novembre 1998, n. 31, sono introdotte le seguenti variazioni in aumento:", True),
    ("Nel bilancio per il 1981, approvato con legge regionale n. 33, alla parte spesa, sono introdotte le seguenti variazioni:", False),
    ("Nello stato di previsione della spesa, tabella B, sono introdotte le seguenti variazioni:", False),
    ("Per le finalità di cui alla legge regionale 10 dicembre 1973, n. 39, sono introdotte le seguenti variazioni:", False),
    ("La Giunta decide di inserire le seguenti clausole nella convenzione di cui alla legge regionale n. 5 del 1990", False),
    # what ends is an act of the administration, a contract, a time limit
    ("L'approvazione è dichiarazione di pubblica utilità; tale dichiarazione cessa di avere efficacia se le opere di cui alla legge", False),
    ("Si osservano le norme sullo stato giuridico del personale. La sospensione del servizio, disposta ai sensi del primo comma, "
     "cessa di avere efficacia qualora entro il termine di 180 giorni", False),
    ("Dalla medesima data cessano di avere effetto i contratti di consulenza attivati dalle Federazioni di cui alla legge", False),
    ("Gli atti di affidamento adottati ai sensi dell'articolo 5 della legge cessano di produrre effetti.", False),
    ("Il paragrafo 9 e l'allegato 8 del piano sanitario cessano di produrre effetti, nel rispetto dell'art. 25 della L.R. 2 gennaio 1995, n. 1", False),
    ("Dal momento dell'affidamento cessano gli effetti del vincolo posto ai sensi dell'art. 7 della legge.", False),
    ("Alla scadenza delle concessioni i provvedimenti di inclusione coattiva disposti ai sensi dell'art. 44 del R.D. 1016/1939 cessano di avere "
     "applicazione", False),
    ("L'imposta regionale sulla benzina istituita con l'art. 3 della legge regionale 10 gennaio 2011, n. 1, cessa di avere effetto", False),
    ("Le linee guida di cui all'articolo 5 cessano di avere applicazione a partire dall'entrata in vigore del decreto", False),
    ("Dalla data di entrata in vigore del regolamento di cui all'articolo 15 cessano di trovare applicazione le seguenti deliberazioni:", False),
    ("Ai Consiglieri in carica non si applicano più le trattenute di cui agli articoli 2 e 8 della l.r. 24/2001.", False),
    ("Il regolamento (UE) n. 1305/2013, che abroga il regolamento (CE) n. 1698/2005 del Consiglio, disciplina il sostegno", False),
    # the application ends with the act that says so (Liguria 1992/13 and 1994/23, Piemonte 1977/56)
    ("Fatto salvo quando disposto dal comma 1 a decorrere dalla data di entrata in vigore della presente legge non si applicano nel territorio "
     "regionale le disposizioni della l. 16 giugno 1939, n. 1111 «Disciplina degli affittacamere»", True),
    ("Dalla data di entrata in vigore della presente legge non si applica l' articolo 4 della legge 1° giugno 1971, n 291 .", True),
    # for a time only (Lazio 2005/7), or for some
    ("Nelle more degli adempimenti previsti dal comma 1 bis, e comunque, non oltre sei mesi dalla data di entrata in vigore della presente legge, "
     "non si applicano le disposizioni di cui agli articoli 5, commi 1 e 1 bis, 5 bis e 5 ter della l.r. 58/1993", False),
    ("Agli appostamenti fissi già costituiti alla data di entrata in vigore della presente legge non si applica la norma di cui all'art. 12", False),
    ("Agli appostamenti fissi costituiti all'entrata in vigore della presente legge non si applica la norma di cui l'art. 9, comma 3", False),
    ("Nel primo triennio dall'entrata in vigore della presente legge non si applica il comma 5 dell'art. 10", False),
    # a table of a law (Marche 1981/11)
    ("la tabella \"A\" allegata alla legge regionale 6.6.1980, n. 50, istituita per effetto dell'articolo 4 della legge stessa, è integrata con "
     "l'istituzione di una unità organizzativa pluridisciplinare", True),
    ("Fino alla data di abrogazione dell'articolo 10 del decreto legislativo 4 dicembre 1997, n. 460 l'esenzione si applica", False),
    # it names no act, and what follows is a rule in force (Toscana 20/1988)
    ("Con l'entrata in vigore della presente legge cessa di avere applicazione ogni altra disposizione legislativa regionale. Gli enti cooperativi "
     "disciplinati dal decreto legislativo 7 maggio 1948, n. 1235, sono comunque beneficiari delle provvidenze", False),
    # what replaces is a licence, a badge, an office
    ("Le licenze di pesca rilasciate ai sensi della presente legge sostituiscono ad ogni effetto le licenze già rilasciate ai sensi della legge 17 febbraio 1982, n. 41", False),
    ("La Consulta di cui al presente articolo sostituisce a tutti gli effetti la Conferenza permanente di cui alla legge", False),
    ("Il contrassegno previsto dal presente articolo sostituisce eventuali contrassegni di cui alla legge regionale n. 3 del 1990", False),
    ("Il direttore è nominato ai sensi dell'articolo 6 della presente legge che sostituisce l'articolo 16 della legge regionale 5 febbraio 2010, n. 8", False),
    ("I piani approvati ai sensi dell'articolo 5 della legge regionale n. 3 del 1990 sono stati modificati dalla Giunta.", False),
    ("Sono infine indicate le spese dipendenti dagli interventi di cui alla legge regionale n. 3 del 1990", False),
    ("Il rapporto di lavoro è disciplinato, nel rispetto degli artt. 2, 3 e 10 della legge 29 marzo 1983, n. 93, dalla presente legge, che "
     "modifica e integra le leggi regionali 9 agosto 1973, n. 33 e 15 giugno 1979, n. 26", False),
    ("Il presente regolamento integra i precedenti regolamenti, dettando disposizioni sulle agevolazioni previste dalla legge 16 luglio 1997, "
     "n. 228", False),
    # a note printed in the text of a rule in force (the regulations of Calabria)
    ("La Commissione valuta le domande. L'art. 2 del Regolamento regionale n. 19 del 30 dicembre 2022 ha inserito la parola “al” dopo le parole "
     "“comma 2, lett. d)”", False),
    # the annex with the offices of the Province of Bolzano, and the other changes its decrees write in words of their own
    ("Nell’allegato 1 del decreto del Presidente della Giunta provinciale 25 giugno 1996, n. 21, e successive modifiche, il Dipartimento “Cultura "
     "Italiana, Edilizia e Lavori pubblici” assume la seguente denominazione: “DIPARTIMENTO CULTURA ITALIANA”", True),
    ("Nell’allegato 1 al decreto del Presidente della Giunta provinciale 25 giugno 1996, n. 21, e successive modifiche, all’interno della struttura "
     "organizzativa Segreteria generale della Provincia la ripartizione di cui alla lettera j) assume la denominazione “7. Ripartizione Enti locali”", True),
    ("Nell’allegato 1 del decreto del Presidente della Giunta provinciale 25 giugno 1996, n. 21, e successive modifiche, nel Dipartimento “Beni culturali” "
     "è incorporata la Ripartizione 10. INFRASTRUTTURE.", True),
    ("Presso il punto 18.1. dell’allegato 1 al decreto del Presidente della Giunta provinciale 25 giugno 1996, n. 21, e successive modifiche, è rettificata "
     "la versione italiana della denominazione dell’Ufficio in “Ufficio Cultura e scuola ladina”.", True),
    ("All’art. 35 del Regolamento Regionale 18 gennaio 2007, n. 4, il comma 3 è eliminato.", True),
    ("L'allegato A dell'articolo 1, comma 1, della legge provinciale 6 dicembre 1983, n. 48, è integrato con il programma di insegnamento per la materia "
     "inglese di cui all'allegato 1.", True),
    ("Il comma 3 dell’articolo 19 della legge provinciale 20 luglio 2006, n. 7, e successive modifiche, è cosí sostituito: “3. Nel bando”", True),
    ("Il comma 11 dell'Art. 107 della legge provinciale 11 agosto 1997, n. 13, e successive modifiche, e cosi' sostituito: «11. Edifici»", True),
    # an office that takes a name, a programme with more in it, waste done away with: no law changes
    ("Il corpo forestale della Provincia autonoma di Bolzano, istituito dall’articolo 11 della legge provinciale 7 settembre 1973, n. 33, assume la "
     "denominazione di “Corpo forestale provinciale”", False),
    ("Il programma di cui all'allegato A della legge provinciale 6 dicembre 1983, n. 48, è integrato con le materie scelte dalla scuola", False),
    ("I rifiuti di cui all'articolo 35 della legge regionale 18 gennaio 2007, n. 4, sono eliminati dal comune", False),
    ("Al rendiconto generale di cui all'articolo 5 è premessa una relazione illustrativa dei dati consuntivi", False),
    ("Per lo sviluppo dei piccoli comuni sono introdotte le seguenti disposizioni: a) ai fini delle misure di cui all'articolo 13", False),
])
def test_regional_amending_formulas(t, amending):
    assert bool(RR._REG_NOVELLA.search(t)) == amending


@pytest.mark.parametrize("what", [
    "le seguenti parole", "il seguente comma", "i seguenti articoli", "la seguente lettera", "i seguenti numeri", "il seguente punto",
    "i seguenti periodi", "il seguente capoverso", "il seguente alinea", "la seguente frase", "la seguente espressione", "la seguente dizione",
    "la seguente dicitura", "la seguente locuzione", "il seguente inciso", "il seguente trattino", "la seguente lineetta", "il seguente paragrafo",
    "le seguenti disposizioni", "la seguente definizione", "il seguente testo", "il seguente art.", "la seguente lett.", "il seguente secondo comma",
    "i seguenti due commi", "i seguenti ulteriori articoli", "le seguenti:", "il seguente «", "la seguente \""])
def test_what_an_amendment_adds_is_a_piece_of_a_laws_text(what):
    for verb in ("si aggiunge", "vengono aggiunti", "va inserito"):
        assert RR._REG_NOVELLA.search(f"Alla fine dell'articolo 5 della legge {verb} {what}")


@pytest.mark.parametrize("what", ["i seguenti parametri", "la seguente annotazione", "la seguente clausola", "il seguente personale",
                                  "i seguenti dati", "i seguenti altri:", "i seguenti costi"])
def test_what_is_added_to_a_list_or_a_form_amends_nothing(what):
    for verb in ("si aggiunge", "vengono aggiunti", "va inserito"):
        assert not RR._REG_NOVELLA.search(f"Al modulo di cui all'articolo 5 della legge {verb} {what}")


@pytest.mark.parametrize("run", ["1" * 4000, "1 " * 2000, "12  " * 1000, "3° " * 1000, "primo e " * 500])
def test_a_long_run_of_numbers_is_read_in_a_moment(run):
    start = time.monotonic()
    assert not RR._REG_NOVELLA.search("Al " + run)
    assert time.monotonic() - start < 2


def test_a_long_run_of_dots_is_read_in_a_moment():
    start = time.monotonic()
    assert not RR._REG_NOVELLA.search(". " * 40000)
    assert time.monotonic() - start < 2


@pytest.mark.parametrize("how", ["conseguentemente", "pertanto", "altresì", "inoltre", "espressamente"])
def test_a_sentence_that_repeals_is_set_aside_and_the_rule_before_it_is_not(how):
    rule = "Si applica l'articolo 33 del decreto legislativo 12 aprile 2006, n. 163. "
    repeal = f"È {how} abrogato, dal 1° gennaio, l'articolo 2 della L.R. 3 luglio 2015, n. 18."
    assert RR.amending_spans(rule) == []
    assert RR.amending_spans(rule + repeal) == [(len(rule), len(rule + repeal))]
    assert RR.amending_spans(rule + repeal + " " + rule) == [(len(rule), len(rule + repeal))]


def test_the_dot_of_an_abbreviation_ends_no_sentence():
    # Sicilia 1993/26
    t = "Gli articoli 5, 6 e 7 del testo unico approvato con D.P. Reg. 20 agosto 1960, n. 3, sono espressamente abrogati."
    assert RR.amending_spans(t) == [(0, len(t))]
    # Basilicata 2023/3
    t = ("Modifiche alla legge regionale 16 novembre 2018, n. 35 (Norme di attuazione della parte IV del D. Lgs. 3 aprile 2006, n. 152 in materia di "
         "gestione dei rifiuti)")
    assert RR.amending_spans(t) == [(0, len(t))]
    for rule in ("Il termine è quello di cui al comma 5. ", "Il contributo è quello di cui all'articolo 5, tabella A. "):
        assert RR.amending_spans(rule + "È altresì abrogato l'articolo 2.") == [(len(rule), len(rule) + 32)]


@pytest.mark.parametrize("t", [
    "Modifica dell'art. 4 della legge regionale 1° agosto 1973, n. 17 ... .",  # the source leaves out what follows (Sardegna 1983/31)
    "Integrazioni all'art. 8 della L.R. n. 16 del 1982. ... .",
    "Modifiche all'articolo 57 della L.R. n. 5 del 1995, in materia di competenze del collegio dei revisori. [ ... ] .",
    "(Modifiche all’articolo 27 della legge regionale 27 aprile 1993, n. 21, istitutivo dell’Agenzia regionale per",  # Lazio 2006/4
    "Modificazione dell' art. 26 della legge 16 giugno 1939, n. 942.",  # the first comma is the heading (Sicilia 1950/28)
    "Modifiche al secondo comma dell'articolo 7 della legge n. 109 del 1994",
    "Modifiche ed integrazioni alla legge regionale 18 marzo 1964, n. 8.",
    "Modifica del comma 14 dell'articolo 5 della legge regionale 12 maggio 2020, n. 9",  # Sicilia 2021/9
    "Modifica degli articoli 11 e 12 della legge regionale 8 luglio 1977, n. 47 sulla contabilità regionale.",  # Sicilia 1993/15
    "Modifiche agli articoli 8 e 9 della legge regionale 12 luglio 2011, n. 12",  # Sicilia 2017/1
    "Modifiche ai commi da 30 a 35 dell'articolo 14 della legge regionale 25 maggio 2022, n. 13",  # Sicilia 2022/16
    "Ulteriori modifiche alla legge regionale 25 maggio 2022, n. 13",
    "Modifiche alle leggi regionali 20 dicembre 1975, n. 79 e 5 dicembre 1977, n. 95",  # Sicilia 2000/19
    "Sostituzione dell'art. 7 della L.R. n. 40 del 1993.",  # Sardegna 1998/9
    "Abrogazione della L.R. n. 22 del 1989.",  # Sardegna 1996/9
    "Abrogazioni al Regolamento regionale 4 agosto 2008. n. 3, s.m.i.",  # Calabria 2010/10
    # without the preposition (Sardegna 1984/26, Campania 1982/42 and 1987/28, regulation 2009/18 of Calabria)
    "Modifica articolo 30 legge regionale n. 17 del 1981 - Contributi ai Comuni per redazione strumenti urbanistici.",
    "Integrazione legge regionale 49/77",
    "Integrazione articolo 7 Legge regionale 3 gennaio 1985, n. 2",
    "ABROGAZIONE REGOLAMENTO N. 7 DEL 28/06/2012 s. m.i.",
])
def test_the_heading_of_an_amending_article_cites_what_it_amends(t):
    assert RR.amending_spans(t) == [(0, len(t))]


def test_what_follows_the_heading_of_an_amending_article_is_judged():
    # Sicilia 1997/20
    heading = "Modifica dell'articolo 1 della legge regionale n. 76 del 1995 1."
    assert RR.amending_spans(heading + " Il numero di cinquanta unità di cui all'articolo 1, comma 3, della legge regionale 30 ottobre 1995, n. 76, è "
                             "incrementato di 10 unità") == [(0, len(heading))]


@pytest.mark.parametrize("t", [
    "Proroga dei termini di impegnabilità dei fondi di cui all'articolo 10 della legge regionale 22 aprile 1987, n. 24.",  # Sardegna 1994/36
    "Modificazione della presunta giacenza di cassa all'inizio dell'esercizio 1984 L'ammontare presunto della giacenza di cassa, iscritto ai sensi "
    "dell'articolo 41 della legge regionale 30 aprile 1980, n. 25",  # Marche 1984/41
    "Modificazioni della legislazione regionale ai sensi dell’articolo 13-ter della legge regionale di contabilità",  # Trentino-Alto Adige 2016/7
    "Variazioni al bilancio della Regione di cui alla legge regionale 5 gennaio 1996, n. 3",
    "Integrazione Commissione ispezioni nelle farmacie",  # Sicilia 1995/38
])
def test_a_heading_that_names_no_law_it_changes_is_judged(t):
    assert RR.amending_spans(t) == []


def test_a_redirect_clause_that_covers_one_act_only(reg):
    rec = ["legge.regionale.puglia:2010-01-01;1", "art8", "art8-com7", None, None, None,
           "I riferimenti al servizio di cui alla legge regionale 26 aprile 1990, n. 30, contenuti nelle disposizioni "
           "della l.r. 28/1998 non espressamente modificate si intendono fatti alla struttura competente."]
    assert RF.cure_scope(rec) == {"legge.regionale.puglia:1998-04-02;28"}
    rec[6] = "Nella legge regionale n. 28 del 1998, tutti i riferimenti alla legge regionale n. 41 del 1997 sono da intendersi riferiti alla presente legge."
    assert RF.cure_scope(rec) == {"legge.regionale.puglia:1998-04-02;28"}
    rec[6] = "I rinvii contenuti nelle leggi e negli atti della Regione alla legge regionale n. 12 del 2005 si intendono riferiti alla presente legge."
    assert RF.cure_scope(rec) == RF.InRegion("puglia")
    assert "legge.regionale.puglia:1998-04-02;28" in RF.cure_scope(rec)
    assert "legge.regionale.veneto:2007-09-21;29" not in RF.cure_scope(rec)
    assert RF.cure_scope(["legge:2016-04-18;50"] + rec[1:]) is None  # a state clause: every act
    rec[6] = ("I rinvii effettuati dal d.p.r. 235/2001 alle disposizioni della legge 25 agosto 1991 n. 287 devono "
              "intendersi riferiti alle corrispondenti disposizioni della presente legge.")
    assert "legge.regionale.puglia:1998-04-02;28" not in RF.cure_scope(rec)
    rec[3], rec[6] = "legge.regionale.puglia:1998-04-02;28", "ogni riferimento al catasto delle cave contenuto nella l.r. 28/1998 \u00e8 da intendersi riferito al SIRMAE"
    assert "legge.regionale.puglia:1998-04-02;28" not in RF.cure_scope(rec)
    rec[6] = ("I riferimenti al servizio di cui alla legge regionale 26 aprile 1990, n. 30, abrogata dalla l.r. 28/1998, "
              "si intendono fatti alla struttura competente ai sensi della l.r. 28/1998 suddetta.")
    assert "legge.regionale.puglia:2010-01-01;1" not in RF.cure_scope(rec)  # 28/1998 is the repealer only


SICILIA, UMBRIA, FRIULI = "legge.regionale.sicilia:", "legge.regionale.umbria:", "legge.regionale.friuli.venezia.giulia:"
TRENTO, LIGURIA = "legge.provinciale.provincia.trento:", "legge.regionale.liguria:"
DPR_SICILIA, RR_UMBRIA = "regolamento.regionale.sicilia:2012-01-31;13", "regolamento.regionale.umbria:1998-02-04;4"
RR_VENETO = "regolamento.regionale.veneto:2018-08-10;4"
DPGP_TRENTO = "decreto.presidente.giunta.provinciale.provincia.trento:1994-09-30;12-10/Leg"
DPP_TRENTO = "decreto.presidente.provincia.provincia.trento:2008-10-01;42-149/Leg"


@pytest.fixture
def held(reg, monkeypatch):
    for k in (SICILIA + "2011-07-12;12", SICILIA + "1969-07-30;29", SICILIA + "2007-02-27;4", UMBRIA + "2010-01-04;2", UMBRIA + "2010-02-16;12",
              UMBRIA + "1998-07-20;30", UMBRIA + "1998-01-21;4", UMBRIA + "1981-07-01;34", FRIULI + "1991-09-11;48", LIGURIA + "1998-08-20;27",
              LIGURIA + "1999-12-23;44", LIGURIA + "2014-04-01;7", LIGURIA + "2006-10-04;28", "legge.regionale.toscana:2009-05-22;26",
              TRENTO + "1993-09-10;26"):
        region, (day, number) = RI.region_of(k), k.split(":")[1].split(";")
        monkeypatch.setitem(RR.REG["dn"], (region, day, number), k)
        monkeypatch.setitem(RR.REG["yn"], (region, day[:4], number), [k])
    for k in (DPR_SICILIA, "regolamento.regionale.sardegna:2012-01-31;13", RR_UMBRIA, DPGP_TRENTO, DPP_TRENTO, RR_VENETO):
        monkeypatch.setitem(RR.REG["acts"], k, None)
    for name, table in RI.regulations(RR.REG["acts"]).items():
        monkeypatch.setitem(RR.REG, name, table)
    monkeypatch.setattr(RF, "_REGULATIONS", {})
    monkeypatch.setattr(RF, "_TN_DECREES", {})
    monkeypatch.setattr(RF, "_TN_TITLES", [("legge provinciale sulla scuola 2006", TRENTO + "2006-08-07;5")])


@pytest.mark.parametrize("key, t, target, scope", [
    # the act named is where the old references stand, and the clause sends them away from something else
    (SICILIA + "2011-07-12;12", "I riferimenti al Bollettino ufficiale della Regione' e alla Gazzetta ufficiale della Repubblica italiana' "
     "contenuti nel decreto legislativo 163/2006 devono intendersi riferiti alla Gazzetta ufficiale della Regione siciliana'; nel caso di "
     "riferimenti ad organi ed istituzioni statali deve farsi riferimento ai corrispondenti organi ed istituzioni regionali.",
     "decreto.legislativo:2006-04-12;163", {"@no act redirected"}),
    (TRENTO + "2000-05-16;6", "I riferimenti contenuti nella legge provinciale 10 settembre 1993, n. 26 alle norme di cui è disposta la "
     "cessazione di efficacia ai sensi del comma 1, sono da intendersi fatti alle corrispondenti norme applicabili ai sensi del comma 2.",
     TRENTO + "1993-09-10;26", {"@no act redirected"}),
    ("legge.regionale.sardegna:1979-03-06;7", "I richiami agli articoli del testo unico approvato con decreto del Presidente della "
     "Repubblica 5 febbraio 1948, n. 26, contenuti nel decreto del Presidente della Repubblica 12 dicembre 1948, n. 1462, si intendono "
     "riferiti ai corrispondenti articoli del testo unico approvato con decreto del Presidente della Repubblica 30 marzo 1957, n. 361.",
     "decreto.del.presidente.della.repubblica:1948-12-12;1462", {"@no act redirected"}),
    ("legge.regionale.sardegna:2004-05-11;6", "II rinvio disposto dai commi 1 e 3 dell\u00b4articolo 53 della legge regionale n. 31 del 1998 "
     "al decreto del Presidente della Repubblica n. 487 del 1994 è da intendersi riferito anche alle sue successive modificazioni",
     "legge.regionale.sardegna:1998-11-13;31", {"@no act redirected"}),
    ("legge.regionale.marche:2023-11-30;19", "I riferimenti contenuti nel comma 1 dell'articolo 5 della legge regionale 17 giugno 2008, "
     "n. 14 (Norme per l'edilizia sostenibile) si intendono effettuati agli strumenti della pianificazione urbanistica di cui agli articoli "
     "14 e 16 di questa legge.", "legge.regionale.marche:2008-06-17;14", {"@no act redirected"}),
    ("legge.regionale.umbria:2015-02-23;4", "I riferimenti normativi al Consiglio regionale contenuti nella l.r. 2/2010 e nella l. 108/1968, "
     "come recepita dalla legislazione regionale, si intendono effettuati all'Assemblea legislativa dell'Umbria.",
     "legge:1968-02-17;108", {"@no act redirected"}),
    (TRENTO + "2011-04-07;7", "I rinvii interni del decreto del Presidente della Giunta provinciale n. 12-10/Leg. del 1994 alle disposizioni "
     "della legge provinciale sui lavori pubblici si intendono riferiti ai corrispondenti istituti", DPGP_TRENTO, {"@no act redirected"}),
    # the window of the clause begins after "I riferimenti"
    ("legge.regionale.marche:2011-05-24;11", "ervizio sistema informativo statistico di cui alla legge regionale 26 aprile 1990, n. 30 "
     "(Organizzazione amministrativa della Regione), abrogata dalla l.r. 20/2001, contenuti nelle disposizioni della l.r. 6/1999 non "
     "espressamente modificate dalla presente legge si intendono fatti alla struttura organizzativa regionale competente in materia di "
     "sistema informativo statistico ai sensi della l.r. 20/2001 suddetta.", "legge.regionale.marche:1999-03-29;6", {"@no act redirected"}),
    # another clause of the window names the same act
    ("legge.regionale.marche:2025-07-02;13", "A partire dalla data di cui al comma 1: a) ogni riferimento al catasto delle cave contenuto "
     "nella l.r. 71/1997 è da intendersi riferito al SIRMAE; b) i commi 2, 3, 3 bis, 3 ter e 4 dell'articolo 23 della l.r. 71/1997 cessano "
     "di avere applicazione rispetto al catasto delle cave.", "legge.regionale.marche:1997-12-01;71", {"@no act redirected"}),
    # its own articles
    (TRENTO + "1982-12-20;28", "In tali casi i riferimenti al Presidente della Giunta provinciale contenuti nel primo comma del presente "
     "articolo e nel secondo comma dell'articolo 3 si intendono fatti nei confronti dei legali rappresentanti degli enti di cui al presente "
     "comma.", TRENTO + "1982-12-20;28", {"@no act redirected"}),
    (TRENTO + "2014-12-30;14", "I rinvii a disposizioni statali contenuti negli articoli 1, 5, commi 4 e 5, 6, commi 4 e 6, e nell'articolo 7 "
     "s'intendono effettuati al testo vigente alla data di entrata in vigore di questa legge.", TRENTO + "2014-12-30;14",
     {"@no act redirected"}),
    ("regolamento.regionale.sicilia:2012-07-18;48", "Tutti i riferimenti contenuti nelle disposizioni del presente articolo al decreto del Presidente della "
     "Repubblica 3 giugno 1998, n. 252, devono intendersi riferiti alle sue eventuali modifiche, integrazioni e sostituzioni",
     "decreto.del.presidente.della.repubblica:1998-06-03;252", {"regolamento.regionale.sicilia:2012-07-18;48"}),
    # the references of the acts it names, and no other's
    (SICILIA + "2016-05-17;8", "Tutti i riferimenti al decreto legislativo 12 aprile 2006, n. 163 e successive modifiche ed integrazioni, "
     "contenuti nella legge regionale n. 12/2011 e nel decreto del Presidente della Regione 31 gennaio 2012, n. 13, si intendono riferiti "
     "alle omologhe disposizioni previste dal decreto legislativo n. 50/2016 e dai relativi provvedimenti di attuazione.",
     "decreto.legislativo:2006-04-12;163", {SICILIA + "2011-07-12;12", DPR_SICILIA}),
    (SICILIA + "1971-04-14;11", "Il richiamo all' art. 2 del decreto legge 11 dicembre 1967, n. 1150, convertito nella legge 7 febbraio 1968, "
     "n. 26, che si contiene nell' art. 4 della legge regionale 30 luglio 1969, n. 29, deve intendersi riferito al primo comma dell' art. 43 "
     "del decreto legge 15 marzo 1965, n. 124", "legge:1968-02-07;26", {SICILIA + "1969-07-30;29"}),
    (TRENTO + "2011-04-07;7", "I rinvii interni del decreto del Presidente della Giunta provinciale n. 12-10/Leg. del 1994 alle disposizioni "
     "della legge provinciale sui lavori pubblici si intendono riferiti ai corrispondenti istituti disciplinati dalla legge provinciale sui "
     "lavori pubblici come modificata da questa legge.", TRENTO + "1993-09-10;26", {DPGP_TRENTO}),
    ("legge.regionale.valle.d.aosta:2015-12-11;19", "I rinvii alle disposizioni della parte I del decreto legislativo n. 267/2000 contenuti "
     "nella parte II del medesimo decreto si intendono riferiti alle corrispondenti disposizioni della normativa regionale vigente.",
     "decreto.legislativo:2000-08-18;267", {"decreto.legislativo:2000-08-18;267"}),
    # the references of the laws of the State
    (TRENTO + "1995-04-18;5", " diversamente disposto dalla presente legge. I richiami contenuti nelle predette norme statali a disposizioni "
     "di altre leggi statali sostituite nel territorio della Provincia dalle disposizioni della legge provinciale 5 settembre 1991, n. 22 "
     "(Ordinamento urbanistico e tutela del territorio) e successive modifiche o integrazioni, o di altre leggi provinciali si intendono "
     "effettuati a queste ultime.", TRENTO + "1991-09-05;22", {"@a state act's references"}),
    (TRENTO + "1995-04-18;5", "I richiami contenuti nelle leggi dello Stato alla legge provinciale 5 settembre 1991, n. 22 si intendono "
     "effettuati alla presente legge.", TRENTO + "1991-09-05;22", {"@a state act's references"}),
    # an act that the words do not tell
    (TRENTO + "1995-04-18;5", "I richiami contenuti nel d.p.g.p. 20-52 alla legge provinciale 5 settembre 1991, n. 22 si intendono effettuati "
     "alla presente legge.", TRENTO + "1991-09-05;22", {"@unread scope"}),
    # those of administrative acts, which no law is
    (TRENTO + "1997-04-03;7", "I richiami all'articolo 92 della legge provinciale n. 12 del 1983 contenuti in atti amministrativi applicativi "
     "del medesimo articolo, si intendono riferiti a questo articolo.", TRENTO + "1983-04-29;12", {"@administrative acts"}),
    # the act is told by its own number, not by one of an article: adapted, as are the next ones on l.r. Umbria 34/1998 and l.p. Trento 22/1991
    (UMBRIA + "2015-01-21;1", "I riferimenti alla l.r. 34/1998 contenuti nell'articolo 34 della l.r. 30/1998 si intendono effettuati alla presente "
     "legge.", UMBRIA + "1998-10-14;34", {UMBRIA + "1998-07-20;30"}),
    # several acts, and an act named in other ways
    (UMBRIA + "2015-01-21;1", "I riferimenti alla l.r. 34/1998 contenuti nel regolamento regionale 4 febbraio 1998, n. 4, nella l.r. 30/1998 o nella "
     "legge regionale 4 gennaio 2010, n. 2 (Norme relative alla montagna) e nella l.r. 12/2010 si intendono effettuati alla presente legge.",
     UMBRIA + "1998-10-14;34", {RR_UMBRIA, UMBRIA + "1998-07-20;30", UMBRIA + "2010-01-04;2", UMBRIA + "2010-02-16;12"}),
    (UMBRIA + "2015-01-21;1", "I riferimenti alla l.r. 34/1998 contenuti nel r.r. 4/1998, nella l.r. 2/2010, come modificata dalla l.r. 30/1998, e l.r. "
     "12/2010 si intendono effettuati alla presente legge.", UMBRIA + "1998-10-14;34", {RR_UMBRIA, UMBRIA + "2010-01-04;2", UMBRIA + "2010-02-16;12"}),
    (TRENTO + "1995-04-18;5", "I richiami alla legge provinciale 5 settembre 1991, n. 22 contenuti nel d.p.p. 1 ottobre 2008, n. 42-149/Leg si "
     "intendono effettuati alla presente legge.", TRENTO + "1991-09-05;22", {DPP_TRENTO}),
    # a law of Trento named by its short title: adapted, and no law of Bolzano
    (TRENTO + "1995-04-18;5", "I richiami alla legge provinciale 5 settembre 1991, n. 22 contenuti nella legge provinciale sulla scuola si intendono "
     "effettuati alla presente legge.", TRENTO + "1991-09-05;22", {TRENTO + "2006-08-07;5"}),
    ("legge.provinciale.provincia.bolzano:1995-04-18;5", "I richiami alla legge provinciale 5 settembre 1991, n. 22 contenuti nella legge provinciale sulla "
     "scuola si intendono effettuati alla presente legge.", "legge.provinciale.provincia.bolzano:1991-09-05;22", {"@unread scope"}),
    # parts of one act: the act is named after the last
    (UMBRIA + "1982-05-31;26", "I riferimenti contenuti nella tabella H e nell'art. 50 della legge regionale 1 luglio 1981, n. 34, alla legge "
     "regionale 3 giugno 1975, n. 40, devono intendersi riferiti alla presente legge.", UMBRIA + "1975-06-03;40", {UMBRIA + "1981-07-01;34"}),
    # the place right after the word, or ahead of it
    (SICILIA + "2020-07-20;16", "Il rinvio dell'articolo 1, comma 5, della legge regionale 27 febbraio 2007, n. 4 alle norme in atto in vigore deve "
     "intendersi riferito a quelle vigenti alla data di entrata in vigore della medesima legge regionale n. 4/2007.", SICILIA + "2007-02-27;4",
     {"@no act redirected"}),
    ("legge.regionale.valle.d.aosta:2002-11-13;21", "Ogni riferimento, nel testo della legge regionale n. 3/1993, al \"Pretore\" o alla \"Pretura\" deve "
     "intendersi effettuato al \"Tribunale ordinario\".", "legge.regionale.valle.d.aosta:1993-01-12;3", {"@no act redirected"}),
    ("regolamento.regionale.veneto:2025-01-27;5", "Alla lettera b) del comma 1 dell’articolo 4 del regolamento regionale 10 agosto 2018, n. 4 il rinvio "
     "all’articolo 25 della legge regionale 3 novembre 2017, n. 39 deve intendersi riferito al testo della disposizione come modificata dalla sentenza "
     "della Corte Costituzionale 7 marzo 2024, n. 67.", "legge.regionale.veneto:2017-11-03;39", {RR_VENETO}),
    (UMBRIA + "2015-01-21;1", "I riferimenti della l.r. 2/2010 e della l.r. 12/2010 alla l.r. 34/1998 si intendono effettuati alla presente legge.",
     UMBRIA + "1998-10-14;34", {UMBRIA + "2010-01-04;2", UMBRIA + "2010-02-16;12"}),
    (FRIULI + "1991-12-27;64", "Al comma 3 dell'art. 70 della legge regionale 11 settembre 1991, n. 48, il riferimento all'art. 50 della legge "
     "regionale 18 ottobre 1990, n. 50, deve intendersi sostituito con il riferimento all'art. 150 della medesima legge regionale n. 50 del 1990",
     FRIULI + "1990-10-18;50", {FRIULI + "1991-09-11;48"}),
    (LIGURIA + "2016-11-30;30", "Nel testo della l.r. 27/1998 e successive modificazioni ed integrazioni ogni riferimento ad Agenzia Liguria Lavoro si "
     "intende riferito ad ARSEL.", LIGURIA + "1998-08-20;27", {"@no act redirected"}),
    (LIGURIA + "2015-04-10;15", "In tutto il testo della l.r. 44/1999 e successive modificazioni e integrazioni e della l.r. 7/2014 i riferimenti alle "
     "province, dove non specificamente indicato nel testo del presente Titolo, si intendono sostituiti dal riferimento alla Regione.",
     LIGURIA + "2014-04-01;7", {"@no act redirected"}),
    (LIGURIA + "2014-02-24;2", "c) nel testo della l.r. 28/2006 e successive modificazioni ed integrazioni tutti i riferimenti al Presidente si intendono "
     "riferiti al Direttore generale.", LIGURIA + "2006-10-04;28", {"@no act redirected"}),
    ("legge.regionale.toscana:2019-12-30;82", "Nell’ambito della l.r. 26/2009 tutti i riferimenti alla legge 4 febbraio 2005, n. 11 (Norme generali sulla "
     "partecipazione dell’Italia al processo normativo dell’Unione europea e sulle procedure di esecuzione degli obblighi comunitari) si intendono "
     "riferimenti alla legge 24 dicembre 2012, n. 234", "legge:2005-02-04;11", {"legge.regionale.toscana:2009-05-22;26"}),
    ("legge.regionale.toscana:2020-06-16;39", "In osservanza del decreto legislativo 3 luglio 2017, n. 117 (Codice del Terzo settore), il riferimento nella "
     "presente legge alle organizzazioni di volontariato e alle associazioni di promozione sociale è da intendersi agli enti del Terzo settore",
     "decreto.legislativo:2017-07-03;117", {"legge.regionale.toscana:2020-06-16;39"}),
    (UMBRIA + "2015-01-21;1", "Nel secondo comma dell'articolo 3 della l.r. 2/2010, il richiamo alla l.r. 34/1998 deve intendersi riferito alla presente "
     "legge.", UMBRIA + "1998-10-14;34", {UMBRIA + "2010-01-04;2"}),
    (UMBRIA + "2015-01-21;1", "In tutta la legge, ogni riferimento alla l.r. 34/1998 è da intendersi riferito alla presente legge.",
     UMBRIA + "1998-10-14;34", {"@unread scope"}),
    (UMBRIA + "2015-01-21;1", "A decorrere dal 1° gennaio 2016, nella l.r. 2/2010 qualunque riferimento alla l.r. 34/1998 si intende effettuato alla "
     "presente legge.", UMBRIA + "1998-10-14;34", {UMBRIA + "2010-01-04;2"}),
    # "contenuti" agrees with both words
    (UMBRIA + "2015-01-21;1", "Ogni rinvio e riferimento contenuti nella l.r. 2/2010 alla l.r. 34/1998 si intendono effettuati alla presente legge.",
     UMBRIA + "1998-10-14;34", {UMBRIA + "2010-01-04;2"}),
    # no word for a reference, and yet the articles are cited
    (UMBRIA + "2015-01-21;1", "Gli articoli della l.r. 34/1998 citati nella l.r. 2/2010 si intendono riferiti ai corrispondenti articoli della presente "
     "legge.", UMBRIA + "1998-10-14;34", {UMBRIA + "2010-01-04;2"}),
    (UMBRIA + "2015-01-21;1", "I riferimenti alla l.r. 34/1998 contenuti nel testo unico in materia di agricoltura si intendono effettuati alla presente "
     "legge.", UMBRIA + "1998-10-14;34", {"@unread scope"}),
    # a rule that is explained, and no reference
    ("legge.regionale.sardegna:2019-12-06;20", "L'articolo 8, comma 47, della legge regionale n. 48 del 2018, deve intendersi riferito al "
     "progetto \"RigenerAzione urbana\" attivato nel quartiere Sant'Elia di Cagliari", "legge.regionale.sardegna:2018-12-28;48",
     {"@not a redirect of references"}),
])
def test_a_regional_clause_covers_the_references_that_stand_where_it_says(held, key, t, target, scope):
    assert RF.cure_scope([key, "art1", "c1", target, None, None, t]) == scope


@pytest.mark.parametrize("key, t, target", [
    ("legge.regionale.emilia.romagna:2021-11-15;15", "Il rinvio alla legge regionale n. 15 del 1997 in merito all’esercizio delle funzioni "
     "amministrative in materia di agricoltura, disposto in altre leggi regionali o regolamenti, si intende riferito alla presente legge.",
     "legge.regionale.emilia.romagna:1997-05-30;15"),
    ("legge.regionale.emilia.romagna:2023-04-13;3", "I rinvii contenuti nelle leggi e negli atti amministrativi della Regione alla legge "
     "regionale n. 12 del 2005 e alla legge regionale n. 34 del 2002 si intendono riferiti al d.lgs. 117/2017 e alla presente legge.",
     "legge.regionale.emilia.romagna:2002-12-09;34"),
    ("legge.regionale.friuli.venezia.giulia:1997-11-12;34", "il richiamo, contenuto in leggi statali o regionali, delle categorie degli "
     "interventi di recupero del patrimonio edilizio esistente secondo le definizioni previste dall'articolo 31 della legge 5 agosto 1978, "
     "n. 457, si intende riferito alle definizioni di cui al presente capo.\".", "legge:1978-08-05;457"),
    ("legge.regionale.sardegna:1998-11-13;31", "I rinvii alle disposizioni del decreto del Presidente della Repubblica 10 gennaio 1957, n. 3, "
     "contenuti nell'ordinamento del personale regionale, devono intendersi riferiti al testo vigente del medesimo decreto.",
     "decreto.del.presidente.della.repubblica:1957-01-10;3"),
    (TRENTO + "2016-12-29;19", "Dalla medesima data i richiami al decreto del Presidente della Giunta provinciale n. 24-42/Leg del 2000 "
     "presenti nella normativa provinciale si intendono riferiti alla predetta deliberazione della Giunta provinciale.",
     "decreto.presidente.giunta.provinciale.provincia.trento:2000-09-25;24-42/Leg"),
    ("legge.regionale.umbria:2008-12-16;20", "Dall'abrogazione di cui al comma 1, ogni rinvio all'articolo 15 della L.R. n. 34/1998, operato "
     "da norme regionali, si intende riferito alla presente legge.", "legge.regionale.umbria:1998-10-14;34"),
    ("legge.regionale.umbria:2015-01-21;1", "Le normative, contenute anche nei piani approvati ai sensi del d.lgs. 152/2006, che fanno rinvio "
     "alla legge regionale 2 settembre 1974, n. 53 (Prime norme di politica urbanistica), alla l.r. 31/1997 ed alla l.r. 11/2005, comprese "
     "quelle che riguardano gli interventi nelle zone agricole, nonché quelle che fanno rinvio alle leggi regionali abrogate al Titolo IX, "
     "devono intendersi riferite alle corrispondenti disposizioni del presente TU.", "legge.regionale.umbria:1974-09-02;53"),
    ("legge.regionale.umbria:2015-04-09;12", "Ogni rinvio effettuato da leggi regionali e da altri atti, normativi o amministrativi a norme "
     "abrogate dalla abroganda l.r. 16/2014 deve intendersi riferito, ove compatibili, alle corrispondenti disposizioni del presente "
     "Titolo.", "legge.regionale.umbria:2014-08-07;16"),
    ("legge.regionale.umbria:2010-02-16;12", "Ogni rinvio e riferimento alle disposizioni della l.r. 34/1998, contenuto in atti amministrativi, "
     "regolamenti e leggi regionali, si intende riferito alla presente legge.", "legge.regionale.umbria:1998-10-14;34"),
    (UMBRIA + "2010-02-16;12", "I riferimenti alla l.r. 34/1998 contenuti negli atti amministrativi e normativi della Regione si intendono effettuati "
     "alla presente legge.", UMBRIA + "1998-10-14;34"),
    (UMBRIA + "2010-02-16;12", "I riferimenti alla l.r. 34/1998 contenuti in leggi dello Stato e della Regione si intendono effettuati alla presente "
     "legge.", UMBRIA + "1998-10-14;34"),
    (UMBRIA + "2010-02-16;12", "Gli articoli della l.r. 34/1998 citati nelle leggi regionali si intendono riferiti ai corrispondenti articoli della "
     "presente legge.", UMBRIA + "1998-10-14;34"),
    (TRENTO + "2003-03-28;4", "i riferimenti della vigente normativa provinciale all'albo degli imprenditori agricoli di cui al titolo III della legge "
     "provinciale 26 novembre 1976, n. 39 s'intendono sostituiti con il riferimento all'archivio provinciale delle imprese agricole",
     TRENTO + "1976-11-26;39"),
    # the words after "si intendono" tell the new act, and no place
    (UMBRIA + "2010-02-16;12", "I riferimenti alla l.r. 34/1998 si intendono effettuati ai principi contenuti nella l.r. 2/2010.",
     UMBRIA + "1998-10-14;34"),
    # a day, and no place
    (UMBRIA + "2010-02-16;12", "Alla data di cui all'articolo 5 della l.r. 2/2010, i riferimenti alla l.r. 34/1998 si intendono effettuati alla presente "
     "legge.", UMBRIA + "1998-10-14;34"),
    # a case, and no place
    ("legge.regionale.umbria:2010-02-16;12", "Nei casi di cui all'articolo 5 i riferimenti alla l.r. 34/1998 si intendono effettuati alla "
     "presente legge.", "legge.regionale.umbria:1998-10-14;34"),
    # an article is repealed, and the references to it are redirected (Basilicata 2021/13, art. 14, without its first words)
    (UMBRIA + "2015-01-21;1", "L'articolo 2 della l.r. 34/1998 è abrogato e ogni richiamo alla Conferenza di cui all'articolo 2 della l.r. 34/1998 si intende "
     "riferito al Consiglio delle Autonomie Locali.", UMBRIA + "1998-10-14;34"),
    # the provisions that stand in the old act are not where the references stand
    ("legge.regionale.umbria:2015-01-21;1", "I richiami alle disposizioni contenute nella legge regionale 2 settembre 1974, n. 53, si "
     "intendono riferiti alla presente legge.", "legge.regionale.umbria:1974-09-02;53"),
])
def test_a_regional_clause_that_speaks_of_the_laws_covers_those_of_its_region(held, key, t, target):
    assert RF.cure_scope([key, "art1", "c1", target, None, None, t]) == RF.InRegion(RF.region_of_key(key))


@pytest.mark.parametrize("t", ["I rinvii alla l.r. 34/1998 %s nella l.r. 2/2010 si intendono effettuati alla presente legge." % w
                               for w in ("contenuti", "operati", "effettuati", "disposti", "fatti", "presenti", "che si contengono")]
                         + ["Il rinvio alla l.r. 34/1998 %s nella l.r. 2/2010 si intende effettuato alla presente legge." % w
                            for w in ("contenuto", "operato", "effettuato", "disposto", "fatto", "presente", "che si contiene")])
def test_each_word_that_says_where_the_old_references_stand(held, t):
    assert RF.cure_scope([UMBRIA + "2015-01-21;1", "art1", "c1", UMBRIA + "1998-10-14;34", None, None, t]) == {UMBRIA + "2010-01-04;2"}


@pytest.mark.parametrize("place", ["nell'articolo 5", "nell'art. 5", "negli artt. 5 e 6", "nel comma 2", "nella lettera a)", "nell'allegato A", "nella tabella B",
                                   "nel titolo II", "nel capo I", "nella parte II"])
def test_a_part_that_names_no_act_is_one_of_the_clause_s_own_act(held, place):
    t = f"I rinvii alla l.r. 34/1998 contenuti {place} si intendono effettuati alla presente legge."
    assert RF.cure_scope([UMBRIA + "2015-01-21;1", "art1", "c1", UMBRIA + "1998-10-14;34", None, None, t]) == {UMBRIA + "2015-01-21;1"}


@pytest.mark.parametrize("t, target, scope", [
    ("Ogni richiamo in disposizioni legislative, regolamentari o amministrative vigenti al decreto legislativo 18 aprile 2016, "
     "n. 50, o al codice dei contratti pubblici vigente alla data di entrata in vigore del codice, si intende riferito alle "
     "corrispondenti disposizioni del codice", "decreto.legislativo:2016-04-18;50", None),
    ("Quando leggi, regolamenti, decreti, contratti collettivi od altre norme o provvedimenti, fanno riferimento a norme del d.lgs "
     "n.29 del 1993, il riferimento si intende effettuato alle corrispondenti disposizioni del presente decreto.",
     "decreto.legislativo:1993-02-03;29", None),
    ("i riferimenti alla legge 18 maggio 1989, n. 183, devono intendersi riferiti alla sezione prima della parte terza del "
     "presente decreto, ove compatibili.", "legge:1989-05-18;183", None),
    # the references of one act
    ("Il rinvio operato dal primo comma, secondo periodo, dell'articolo 9 della legge 2 aprile 1968, n. 475, alle modalita' di "
     "gestione di cui alla legge 8 giugno 1990, n. 142, e' da intendersi riferito alle corrispondenti norme del presente decreto.",
     "legge:1990-06-08;142", {"@a state act's references"}),
    ("All'articolo 5 del decreto del Ministero 29 luglio 2008, n. 146, i richiami agli articoli 9 e 10 del decreto legislativo "
     "18 luglio 2005, n. 171, si intendono riferiti agli articoli 18 e 28 del presente decreto.",
     "decreto.legislativo:2005-07-18;171", {"@a state act's references"}),
    ("Tutti i richiami all'Osservatorio di cui all'articolo 207 del decreto legislativo 3 aprile 2006, n. 152, effettuati "
     "dall'articolo 221, commi 5, 7, 8 e 9, si intendono riferiti al Ministero.", "decreto.legislativo:2006-04-03;152",
     {"@a state act's references"}),
    # not a redirect of references at all
    ("L'articolo 4 del decreto-legge 25 settembre 2001, n. 351, si intende riferito anche ai beni immobili degli enti "
     "previdenziali pubblici.", "decreto.legge:2001-09-25;351", {"@not a redirect of references"}),
])
def test_a_state_redirect_clause_covers_regional_laws_only_when_its_words_do(t, target, scope):
    rec = ["decreto.legislativo:2023-03-31;36", "art_226", "", target, None, None, t]
    assert RF.cure_scope(rec) == scope


def test_the_clause_of_a_redirect_window_that_names_the_act():
    # d.lgs. 1/2018, art. 47, as Normattiva sets it out
    t = ("Tutti i riferimenti alla legge 24 febbraio 1992, n. 225 e ai relativi articoli, contenuti in altre disposizioni, "
         "si intendono riferiti al presente decreto e ai corrispondenti articoli. In particolare:\n\n\n\n\n\na)   l'articolo 11 "
         "della legge n. 225 del 1992, citato nell'articolo 4, comma 2, del decreto legislativo 29 maggio 2017, n. 97, deve "
         "intendersi riferito all'articolo 13 del presente decreto legislativo;\n\n\n\n\n\nb)   gli articoli 2 e 5 della legge "
         "n. 225 del 1992, citati nei commi 6 e 8 dell'articolo 163 del decreto legislativo 18 aprile 2016, n. 50, devono "
         "intendersi rispettivamente riferiti agli articoli 7 e 24 del presente decreto;")
    assert RF.clause_of(t, "legge:1992-02-24;225").startswith("Tutti i riferimenti")  # the window starts at the comma
    assert RF.clause_of(t, "decreto.legislativo:2016-04-18;50").startswith("b)   gli articoli 2 e 5")
    assert RF.cure_scope(["decreto.legislativo:2018-01-02;1", "art_47", "", "decreto.legislativo:2016-04-18;50", [163, 0, 0, 0],
                          None, t]) == {"@not a redirect of references"}  # 163 is where the old references stand


@pytest.mark.parametrize("t, target, d, comma, covered, not_covered", [
    # references to a body the act set up, not to its provisions (d.P.R. 78/2007, art. 4)
    ("I riferimenti contenuti in atti normativi ed amministrativi alla Commissione Centrale per le Cooperative ed al "
     "Comitato Centrale per le Cooperative, di cui al decreto legislativo del Capo provvisorio dello Stato del 14 dicembre "
     "1947, n. 1577, devono intendersi riferiti alla Commissione Centrale per le Cooperative di cui al presente decreto.",
     "decreto.legislativo.del.capo.provvisorio.dello.stato:1947-12-14;1577", None, None, [], [([13, 0, 0, 0], None)]),
    # the provisions an amendment replaced (d.lgs. 182/2021, art. 3): a repealed one was not
    ("Fino alla data di entrata in vigore delle disposizioni di attuazione previste al comma 6, le disposizioni normative che "
     "rinviano o comunque fanno riferimento a norme modificate o sostituite del Titolo III, Capo II, Sezioni I e II, del "
     "decreto legislativo 1° settembre 1993, n. 385, si intendono riferite al Titolo III, Capo II, Sezioni I e II, del "
     "decreto legislativo 1° settembre 1993, n. 385, come modificato dal presente decreto, in quanto compatibili.",
     "decreto.legislativo:1993-09-01;385", None, None, [], [([155, 0, 0, 0], [4, 1])]),
    # the articles it lists, one of them struck out (d.lgs. 159/2011, art. 116)
    ("Dalla data di entrata in vigore delle disposizioni del libro II, capi I, II, III e IV, i richiami agli articoli ((...)) "
     "4 e 5-bis del decreto legislativo 8 agosto 1994, n. 490 nonche' quelli alle disposizioni contenute nel decreto del "
     "Presidente della Repubblica 3 giugno 1998, n. 252, ovunque presenti, si intendono riferiti alle corrispondenti "
     "disposizioni contenute nel presente decreto.",
     "decreto.legislativo:1994-08-08;490", None, None, [([4, 0, 0, 0], None), ([5, 2, 0, 0], [1, 1])], [([3, 0, 0, 0], [1, 1])]),
    # one comma (d.P.R. 168/2010, art. 12)
    ("Le leggi, i regolamenti, i decreti, o altri provvedimenti, che fanno riferimento al comma 7 dell'articolo 113 del "
     "decreto legislativo 18 agosto 2000, n. 267, e successive modificazioni, abrogato dal comma 1, lettera a), si intendono "
     "riferiti al comma 1 dell'articolo 3 del presente regolamento.",
     "decreto.legislativo:2000-08-18;267", [113, 0, 0, 0], None, [([113, 0, 0, 0], [7, 1])],
     [([113, 0, 0, 0], None), ([113, 0, 0, 0], [15, 2])]),
    ("Il rinvio all'articolo 68 comma 3, lettere a) e b), del decreto legislativo n. 82 del 2005, si intende riferito "
     "all'articolo 1, comma 1, rispettivamente alle lettere l-bis) e m-bis).",
     "decreto.legislativo:2005-03-07;82", [68, 0, 0, 0], None, [([68, 0, 0, 0], [3, 1])], [([68, 0, 0, 0], [1, 1])]),
    # comma 01 is not comma 1 (#11)
    ("Il rinvio all'articolo 68, comma 01, del decreto legislativo n. 82 del 2005, si intende riferito all'articolo 1.",
     "decreto.legislativo:2005-03-07;82", [68, 0, 0, 0], None, [([68, 0, 0, 0], [0, 1])], [([68, 0, 0, 0], [1, 1])]),
    ("Il rinvio al comma 01 dell'articolo 68 del decreto legislativo n. 82 del 2005, si intende riferito all'articolo 1.",
     "decreto.legislativo:2005-03-07;82", [68, 0, 0, 0], None, [([68, 0, 0, 0], [0, 1])], [([68, 0, 0, 0], [1, 1])]),
])
def test_a_state_clause_on_one_part_of_an_act_cures_references_to_that_part_only(t, target, d, comma, covered, not_covered):
    n = RF.state_narrow(t, target, d, comma)
    assert n is not None
    for fd, fc in covered:
        assert n(fd, fc)
    for fd, fc in not_covered:
        assert isinstance(n, str) or not n(fd, fc)


@pytest.mark.parametrize("t, target, d", [
    ("A decorrere dalla data di entrata in vigore del presente codice, ogni richiamo al decreto legislativo 31 marzo 1998, "
     "n. 123, contenuto in disposizioni legislative, regolamentari o amministrative vigenti, si intende riferito alle "
     "corrispondenti disposizioni del presente codice.", "decreto.legislativo:1998-03-31;123", None),
    ("I richiami agli articoli del decreto legislativo 18 maggio 2001, n. 227, contenuti in altri testi normativi, sono da "
     "intendersi riferiti ai corrispondenti articoli del presente decreto.", "decreto.legislativo:2001-05-18;227", None),
    ("Dalla data di entrata in vigore del presente decreto, i richiami alle disposizioni contenute nella legge 27 dicembre "
     "1956, n. 1423, ovunque presenti, si intendono riferiti alle corrispondenti disposizioni contenute nel presente decreto.",
     "legge:1956-12-27;1423", None),
    ("A decorrere dal 25 maggio 2018, i rinvii alle disposizioni del codice in materia di protezione dei dati personali, di "
     "cui al decreto legislativo n. 196 del 2003, abrogate dal presente decreto, contenuti in norme di legge e di "
     "regolamento, si intendono riferiti alle corrispondenti disposizioni del Regolamento (UE) 2016/679 e a quelle "
     "introdotte o modificate dal presente decreto, in quanto compatibili.", "decreto.legislativo:2003-06-30;196", None),
    ("Ogni richiamo al Documento di programmazione economico-finanziaria, di cui all'articolo 3 della legge 5 agosto 1978, "
     "n. 468, contenuto in disposizioni di legge, deve intendersi riferito al Documento di economia e finanza.",
     "legge:1978-08-05;468", [3, 0, 0, 0]),
])
def test_a_state_clause_on_a_whole_act_is_not_narrowed(t, target, d):
    assert RF.state_narrow(t, target, d, None) is None


def test_a_table_of_correspondence_run_into_a_comma_is_not_read():
    row = "art. 40, comma 2 art. 14 LR n. 10/1998 e s.m. "
    assert RR.table(row * 600) and RR.clean(row * 600) == " " * len(row * 600)
    prose = "Al comma 1 dell'articolo 4 della l.r. 24/1998 le parole da omissis a omissis sono sostituite. " * 300
    assert not RR.table(prose) and RR.clean(prose) == RR.STATE_CLEAN(prose)


@pytest.mark.parametrize("t, done", [
    ("La Ragioneria provvede ad attivare, per il pagamento dei debiti di bilancio sorti entro la data del 31 dicembre 1992, un capitolo", True),
    ("sono stanziate risorse per provvedere al pagamento dei contributi sui mutui contratti entro il 31 dicembre 2010 da Enti locali", True),
    ("delle spese sostenute, che devono essere state effettuate entro e non oltre il 31 dicembre 2015, nel", True),
    ("relativo alle opere abusive realizzate dopo il 1\u00ba settembre 1967 ed entro il 29 gennaio 1977, \u00e8 determinato", True),
    ("La dotazione organica complessiva è determinata in 18.382 unità a tempo pieno, tenuto conto anche del numero residuo di 76,75 delle complessive 200 unità a tempo pieno ridotte ai sensi dell’articolo 7, comma 4, della legge "
     "provinciale 23 dicembre 2005, n. 13, entro il 1° settembre 2008.", True),
    ("Le dotazioni devono essere ridotte ai sensi dell'articolo 7 della legge provinciale 23 dicembre 2005, n. 13, entro il 31 dicembre 2004", False),
    ("Le domande devono essere presentate entro il 31 marzo 1999", False),
    ("Gli enti devono stipulare i contratti entro il 31 dicembre 1999", False),
    ("Le aziende sono costituite entro e non oltre il 30 aprile 1994", False),
])
def test_a_date_that_says_when_something_was_done_is_not_a_deadline(t, done):
    import textchecks
    (d,) = textchecks.find_deadlines(t)
    assert RT.done_by(t, d["span"][0]) == done


@pytest.mark.parametrize("t, slip", [
    ("Tarantola mauritanica (Tarentola mauritanica mauritanica);", False),
    ("granchi di acqua dolce (Potamon fluviatile fluviatile) non provenienti da allevamento.", False),
    ("Podarcis sicula sicula, Podarcis sicula latastei, Podarcis sicula pasquinii", False),
    ("lepre, germano reale, quaglia (preferibilmente della specie coturnix coturnix). La Regione", False),
    ("cos\u00ec risultanti: Somme Somme Somme Totale versate rimaste rimaste da versare da riscuotere Lire Lire Lire Lire", False),
    ("cassa cassa - L. 1.500", False),
    ("contributi FESR per opere di loro esclusiva competenza competenza 518.200.000 cassa 518.200.000 - Cap. 7230", False),
    ("aUre ac\u00e8essori di plt!\u00ectislone della spesa del del Lavoro, n. legge. bila(lciCl~\u00b7, I '342/15", False),
    ("emessi al funzionario tecnico predetto, mano mano che detti certificati gli vengano inoltrati.", False),
    ("Gli oneri relativi relativi al personale di cui al comma 2 fanno carico al bilancio.", True),
    ("come dal consuntivo di bilancio in in L. 18.226.821.400 delle quali furono riscosse L. 3.709.337.000", True),
    ("con uno stanziamento pari a euro euro 20.000.000,00, a decorrere dall'anno 2026", True),
    # German words in the Italian text of Bolzano: the relative pronoun and the article
    ("Zur Prüfung zugelassen werden können sämtliche Personen, die die Pflichtschule abgeschlossen haben", False),
    ("Dienste zur Einsichtnahme in die eigenen Grundbuchsdaten, die die Abteilung 41 im Internet zur Verfügung stellt", False),
    # a table set out row by row (Trento): a row's head and its cell, a cell and the next
    ("TIPO\n" * 8 + "SERVIZI IGIENICI\nrivestimento rivestimento del pavimento e delle pareti con materiale lavabile", False),
    ("grado\n" * 8 + "brigadiere forestale capo brigadiere forestale appuntato forestale forestale Millerighe", False),
    # prose in a text of many lines is still read
    ("Il testo prosegue.\n" * 8 + "La Giunta regionale anche in rapporto al programma promozionale promozionale predisposto dal Ministero", True),
])
def test_a_repeated_word_in_a_name_or_a_table_is_not_a_slip(t, slip):
    import texts
    import textchecks
    (r,) = [r for r in textchecks.find_repeats(t) if textchecks.repeat_is_fault(r["w1"], r["sep"], r["w2"])][:1]
    found = not (texts.tabular(t, *r["span"]) or RT.listed(t, r) or RT.species(t, r))
    assert found == slip


def test_a_soft_hyphen_inside_a_word_is_not_a_break():
    import textchecks
    t = RT.strip_brackets("dare informazione alle medesime persone fisi\u00adche che i dati di cui sopra sono pubblicati")
    assert not [r for r in textchecks.find_repeats(t) if textchecks.repeat_is_fault(r["w1"], r["sep"], r["w2"])]


def test_words_in_square_brackets_hold_no_slip(tmp_path, monkeypatch):
    """L.r. Campania 4/2011: words that a source strikes are not in force. The words after them keep their places."""
    import texts
    for name in ("IX", "done_by", "species", "listed", "strip_brackets", "commi_read"):  # what setup() replaces
        monkeypatch.setattr(texts, name, getattr(texts, name, None), raising=False)
    key, slip = "legge.regionale.campania:2011-03-15;4", "\u00c8 istituito un fondo a valere sull'UPB 6.23.54 per le per le attivit\u00e0 del Dipartimento"
    monkeypatch.setattr(RR, "setup", lambda: None)
    monkeypatch.setattr(RR.R, "IX", {"acts": {key: types.SimpleNamespace(status="live")}}, raising=False)
    commi = [{"n": n, "e": n, "t": t} for n, t in (("1.", f"[{slip}]."), ("2.", f"[Entro il 30 febbraio 2010.] {slip}."), ("3.", slip), ("4.", "a"))]
    act = {"key": key, "date": "2011-03-15", "parts": [{"name": "", "articles": [{"n": "Art. 3", "e": "art3", "c": commi}]}]}
    with gzip.open(tmp_path / "campania.jsonl.gz", "wt", encoding="utf-8") as f:
        f.write(json.dumps(act) + "\n")
    RT.setup()
    texts.process((str(tmp_path / "campania.jsonl.gz"), str(tmp_path / "out.gz")))
    with gzip.open(tmp_path / "out.gz", "rt", encoding="utf-8") as f:
        assert [(r["kind"], r["comma"]) for r in map(json.loads, f)] == [("repeat-group", "2."), ("repeat-group", "3.")]


def test_the_words_that_come_from_the_gazzetta_are_not_checked_for_slips(monkeypatch, tmp_path):
    """l.r. Lombardia 6/2008, art. 1: the Gazzetta prints the budget item 7.2.0.3.6 as "7 febbraio 0 marzo 6". A slip there need not be the law's."""
    import texts
    for name in ("IX", "done_by", "species", "listed", "strip_brackets", "commi_read", "parsed"):
        monkeypatch.setattr(texts, name, getattr(texts, name, None), raising=False)
    keys = [f"legge.regionale.lombardia:2008-03-31;{n}" for n in (6, 7)]
    monkeypatch.setattr(RR, "setup", lambda: None)
    monkeypatch.setattr(RR.R, "IX", {"acts": {k: types.SimpleNamespace(status="live") for k in keys}}, raising=False)
    law = {"date": "2008-03-31", "parts": [{"name": "", "articles": [{"n": "Art. 1", "e": "art1", "c": [{"n": "1.", "e": "1", "t": "Entro il 30 febbraio 2009."}]}]}]}
    with gzip.open(tmp_path / "lombardia.jsonl.gz", "wt", encoding="utf-8") as f:
        f.writelines(json.dumps(x) + "\n" for x in ({"key": keys[0], **law, "gu": {"date": "2008-09-13"}}, {"key": keys[1], **law}))
    RT.setup()
    texts.process((str(tmp_path / "lombardia.jsonl.gz"), str(tmp_path / "out.gz")))
    with gzip.open(tmp_path / "out.gz", "rt", encoding="utf-8") as f:
        assert [r["act"] for r in map(json.loads, f)] == [keys[1]]


def test_a_law_whose_source_ran_an_article_into_a_comma_is_not_complete():
    arts = [{"n": "Art. 28", "c": [{"n": "", "t": "Le schede ...\nArt. 29\n1. Entro 40 giorni ..."}]}]
    assert RI.merged_heading(arts, {28})
    quoted = [{"n": "Art. 2", "c": [{"n": "1.", "t": "\u00e8 inserito il seguente: \u201c\nArt. 5\n1. Testo.\u201d"}]}]
    assert not RI.merged_heading(quoted, {2})


def test_the_part_of_a_long_note_that_names_the_repealer():
    note = ("Avvertenze: la presente legge, pubblicata nel Bollettino Ufficiale della Regione n. 65 del 19 novembre 1973, "
            "è stata abrogata dall'articolo 3 della legge regionale 5 dicembre 2005, n. 21: \"Riordino normativo ed "
            "abrogazione espressa di leggi tacitamente abrogate o prive di efficacia\" vedi l'allegato")
    assert "legge regionale 5 dicembre 2005, n. 21" in RI.repeal_part(note)


TAA = "Articolo abrogato dall\u2019art. 337, comma 1, della l.r. 3 maggio 2018, n. 2."


@pytest.mark.parametrize("notes, said", [
    (["Articolo abrogato dall\u2019art. 22, comma 1, lettera a), l.r. 24 dicembre 2025, n. 51."], None),
    (["Articoli 23, 24 e 25 abrogati dall\u2019art. 38, comma 1 della L.R. 29 dicembre 2010, n. 34."], None),
    (["Abrogazione da: Articolo 43 Comma 2 legge Regione Umbria 22 dicembre 2008, n. 22"], None),
    (["La l.r. 31/2012, art.10 ha abrogato la presente legge fatta salva l\u2019applicazione della stessa"], None),
    (["Il comma 1 dell'art. 1 della l.r. 14/2000 ha abrogato la presente legge"], None),
    (["Legge, gi\u00e0 modificata dalla l.r. 22/94, art. 43, comma 1, lett. b), \u00e8 stata poi abrogata dalla l.r. 23/96, art. 32, comma 1"], None),
    # each statement is on its own: the law, one letter of the article
    (["Legge abrogata dalla l.r. 29/2018, art. 19, comma 1, lett.a). Lettera abrogata dalla l.r. 9/2000, art. 49, comma 2."],
     "Legge abrogata dalla l.r. 29/2018, art. 19, comma 1, lett.a)."),
    (["Articolo abrogato dalla l.r. 13/2001, art. 27 Comma abrogato dal primo comma dell'art. 4, l.r. 4 febbraio 1994, n. 4."],
     "Articolo abrogato dalla l.r. 13/2001, art. 27"),
    # the article went before its law
    (["Legge abrogata dalla l.r. 13/99, art. 37 Articolo abrogato dal primo comma dell'art. 15, l.r. 8 gennaio 1992, n. 3."],
     "Articolo abrogato dal primo comma dell'art. 15, l.r. 8 gennaio 1992, n. 3."),
    # gone once, it cannot go again: l.r. Calabria 18/1985, art. 37; l.r. Sardegna 21/1984, art. 9
    (["Articolo abrogato dall'art. 30, comma 1, l.r. 19 febbraio 2001, n. 5. Successivamente \u00e8 stato abrogato "
      "dall\u2019art. 22, comma 1, lettera a), l.r. 24 dicembre 2025, n. 51."],
     "Articolo abrogato dall'art. 30, comma 1, l.r. 19 febbraio 2001, n. 5."),
    (["Articolo abrogato dall'art. 11, L.R. 6 novembre 1992, n. 20. Peraltro la presente legge \u00e8 stata poi interamente abrogata "
      "dall'art. 47, comma 1, L.R. 23 maggio 2008, n. 6, ad esclusione dell'art. 13, abrogato dal comma 2 del medesimo articolo."],
     "Articolo abrogato dall'art. 11, L.R. 6 novembre 1992, n. 20."),
    (["Articolo sostituito dall'art. 4, l.r. 4/1995. Successivamente, il presente provvedimento \u00e8 stato abrogato "
      "dall\u2019art. 75, L.R. 4 febbraio 2016, n. 2."], None),
    # the repeal of another law, the one that repealed this
    (["Legge abrogata dall'art. 11, legge regionale 2 agosto 2005, n. 12. La legge n. 12 del 2005 \u00e8 stata poi abrogata "
      "dall\u2019art. 75, comma 1, lettera h), legge regionale 4 febbraio 2016, n. 2."],
     "Legge abrogata dall'art. 11, legge regionale 2 agosto 2005, n. 12."),
    (["Articolo sostituito dalla l.r. 5/85, art. 1. La l.r. 5/85 \u00e8 stata successivamente abrogata dalla l.r. 29/2003, art. 7"], ""),
    # articles 49 and 50, which the source leaves out after 48
    ([TAA, "Articoli abrogati dall\u2019art. 3, comma 5, della l.r. 2/1997."], TAA),
    # nothing on the repeal of the article
    (["articolo cos\u00ec sostituito dall'art. 3, L.R. 27 luglio 1977, n. 28;"], ""),
    (["Articolo introdotto dall\u2019art. 54, comma 1, della l.r. 22 dicembre 2004, n. 7."], ""),
    (["per l'interpretazione autentica di quanto disposto dal presente articolo, vedi l'art. 34, L.R. 5 febbraio 2010, n. 18;"], ""),
    (["Comma abrogato dall'art. 3, comma 1, legge regionale 13 dicembre 1988, n. 44, a decorrere dal 29 dicembre 1988."], ""),
    (["Comma modificato dall'art. 12, legge regionale 20 dicembre 1962, n. 26, La norma citata ha soppresso le parole finali"], ""),
    (["Il secondo periodo del presente comma \u00e8 stato abrogato, dall'art. 9, comma 18, legge regionale 5 marzo 2008, n. 3."], ""),
    (["la lett. d) del presente articolo era stata gi\u00e0 abrogata dall'art. 9, L.R. 27 febbraio 1998, n. 9;"], ""),
    (["Articolo sostituito dall\u2019art. 14, l.r. 27 dicembre 2012, n. 69. Successivamente detto art. 14 \u00e8 stato abrogato "
      "dall\u2019art. 1, comma 1, l.r. 21 marzo 2013, n. 8"], "")])
def test_in_a_repealed_law_an_article_keeps_only_a_note_that_says_it_was_repealed(notes, said):
    # the articles of a law repealed in full are all gone, and the notes on them speak of other things too: a rewording, one
    # comma, an interpretation. The act named there did not repeal the article (#54)
    art = _art(1, ["1.", "2."], x=True, notes=notes)
    for c, n in zip(art["c"], ("Comma abrogato dalla l.r. 13/2001, art. 27", "Comma abrogato dal primo comma dell'art. 4, l.r. 4 febbraio 1994, n. 4.")):
        c.update(x=True, notes=[n])  # the lines on its commi say no more on the article
    note = lambda status, art: RI.act_of(_act([art], status=status)).parts[0][1][(1, 0, 0, 0)][2]  # noqa: E731
    assert note("repealed", art) == (notes[0] if said is None else said)
    assert note("live", _art(1, ["1."], x=True, notes=notes)) == RI.repeal_part(" ".join(notes))


def test_in_a_repealed_law_the_article_has_a_repeal_the_source_does_not_mark():
    # l.r. Calabria 25/1980, art. 16; l.r. Sardegna 11/1983, art. 60, where the note is on the comma (#54)
    said = "Articolo abrogato dall\u2019art. 38 della L.R. 7 luglio 1988, n. 15."
    on_comma = _art(60, ["1."])
    on_comma["c"][0]["notes"] = [said]
    arts = RI.act_of(_act([_art(16, [], notes=[said]), on_comma, _art(61, ["1."], notes=["Agenzia soppressa ai sensi dell'articolo 2, l.r. 14 luglio 2014, n. 7"]),
                           _art(62, ["1."], notes=[said[9:].capitalize()]),
                           _art(16, ["1."])], status="repealed")).parts[0][1]  # and an article 16 of the statute after the law
    assert [arts[(n, 0, 0, 0)][2] for n in (16, 60, 61, 62)] == [said, said, "", said[9:].capitalize()]
    assert RI.act_of(_act([_art(16, ["1."], notes=[said])])).parts[0][1][(16, 0, 0, 0)][2] == ""  # in a law in force the marks count


@pytest.mark.parametrize("text, said", [
    # l.r. Lazio 9/2005, art. 68; l.r. Lazio 11/1987, art. 1; l.r. Lazio 4/2006, art. 187
    ("[Il comma 2 dell\u2019articolo 2 della l.r. 34/2003 \u00e8 abrogato.", ""),
    ("L' articolo 2 della legge regionale 1 aprile 1985, n. 29, e' abrogato e sostituito dal seguente:", ""),
    ("[\u00c8 istituito presso l\u2019Ufficio di presidenza il comitato.", ""),
    ("(Articolo abrogato dall'art. 5 della l.r. 12/2004)", None), ("Articoli abrogati.", None), ("(Abrogato)", None)])
def test_the_text_that_a_source_strikes_is_no_note_on_its_repeal(text, said):
    # where the source says nothing of the repeal, the note that the converters give a repealed article is its own text
    art = _art(68, ["1.", "2."], x=True, note=text)
    art["c"][0].update(x=True, t=text)
    for status in ("live", "repealed"):
        assert RI.act_of(_act([art], status=status)).parts[0][1][(68, 0, 0, 0)][2] == (text if said is None else said)
    # and a repealed comma of an article that stands, which mostly has no other word
    art = _art(68, ["1.", "2."])
    art["c"][0].update(x=True, t=text)
    assert RI.act_of(_act([art])).parts[0][1][(68, 0, 0, 0)][3] == {(1, 1): text.strip("()") if said is None else said}
    art["c"][0]["notes"] = ["Comma abrogato dalla l.r. 13/2001, art. 27"]
    assert RI.act_of(_act([art])).parts[0][1][(68, 0, 0, 0)][3] == {(1, 1): "Comma abrogato dalla l.r. 13/2001, art. 27"}


def test_a_note_on_several_articles_says_of_each_its_own_repeal():
    # l.r. Marche 25/1980, with one note on the law and on each of its articles
    last, first = "Articoli abrogati dall'art. 74, l.r. 11 dicembre 2001, n. 31.", (
        "Gli artt. 6, 7, 8, 9, 10, 11, 12, 13, 14 e 15 erano gi\u00e0 stati abrogati dall'art. 19, l.r. 5 settembre 1992, n. 46.")
    law = {**_act([_art(n, ["1."], x=True, note=f"{last} {first}") for n in (5, 6, 15, 22)], status="repealed"), "status_note": f"{last} {first}"}
    said = RI.act_of(law)
    assert said.note == last
    assert [said.parts[0][1][(n, 0, 0, 0)][2] for n in (5, 6, 15, 22)] == [last, first, first, last]
    # l.p. Trento 13/1997, in force, has the like on art. 1; a number may have a suffix
    last, first = "Articolo abrogato dall\u2019art. 37 della l.p. 16 giugno 2022, n. 6.", (
        "Gli articoli 2, 2 bis, 4, 5, 6, 7, 8 bis e 9 di questa sezione erano stati abrogati dall'art. 151, comma 2 della legge urbanistica provinciale 2008")
    arts = RI.act_of(_act([_art(n, ["1."], x=True, notes=[f"{last} {first}"]) for n in (1, "2 bis", 3)])).parts[0][1]
    assert [arts[d][2] for d in ((1, 0, 0, 0), (2, 2, 0, 0), (3, 0, 0, 0))] == [last, first, last]


def test_a_note_on_the_law_gives_way_to_the_note_of_the_law_itself():
    # l.r. Puglia 32/1977 went in 1988, and an annex of 1998 repealed it again; the notes on its articles know the second repeal only (#54)
    law = {**_act([_art(3, ["1."], x=True, notes=["Legge abrogata dalla l.r. 28/98, allegato B"])], status="repealed"),
           "status_note": "La presente legge \u00e8 stata abrogata dal primo comma dell'art. 23, L.R. 11 marzo 1988, n. 11 e, successivamente, dalla l.r. 28/98"}
    assert RI.act_of(law).parts[0][1][(3, 0, 0, 0)][2] == ""
    assert RI.act_of({**law, "status_note": "Legge abrogata"}).parts[0][1][(3, 0, 0, 0)][2] == "Legge abrogata dalla l.r. 28/98, allegato B"


def test_the_note_of_a_repealed_law_leaves_out_the_repeal_of_the_law_that_repealed_it():
    # l.r. Sardegna 28/1983 (#54)
    first = "Legge abrogata dall'art. 14, comma 1, legge regionale 24 febbraio 1994, n. 7."
    law = {**_act([_art(1, ["1."])], status="repealed"), "status_note": first + " La citata legge n. 7 del 1994 \u00e8 stata poi abrogata "
           "dall'art. 18, comma 1, legge regionale 28 luglio 2008, n. 11, a decorrere dal 22 agosto 2008."}
    assert RI.act_of(law).note == first


@pytest.mark.parametrize("note", [
    # what the repealing law did not repeal, or says of the repealed ones, is not the repeal of this law: l.r. Sardegna 21/1984, 9/1956
    "La presente legge \u00e8 stata abrogata dall'art. 47, comma 1, L.R. 23 maggio 2008, n. 6, ad esclusione dell'art. 13, abrogato dal "
    "comma 2 del medesimo articolo con la decorrenza ivi indicata.",
    "Legge abrogata dall\u2019art. 4, comma 4, legge regionale 20 ottobre 2016, n. 24. Le disposizioni abrogate con la suddetta legge "
    "continuano ad applicarsi per la disciplina dei rapporti sorti nel periodo della loro vigenza."])
def test_the_note_of_a_repealed_law_starts_at_its_own_repeal(note):
    law = {**_act([_art(1, ["1."])], status="repealed"), "status_note": note}
    said = RI.act_of(law).note
    assert "dall'art. 47, comma 1, L.R. 23 maggio 2008, n. 6" in said or "dall\u2019art. 4, comma 4, legge regionale 20 ottobre 2016, n. 24" in said


def test_a_repealed_law_whose_note_is_on_a_comma_names_no_repealing_act():
    # l.r. Basilicata 18/1978: the page says the law is repealed, and its only note is on a comma (#66)
    law = {**_act([_art(1, ["1."])], status="repealed"), "status_note": "comma abrogato dall'art. 1, lettera a), L.R. 31 agosto 1995, n. 58;"}
    assert "58" not in RI.act_of(law).note
    # with a repeal of the law beside it, the note says who did it
    law["status_note"] = "Il comma 2 \u00e8 stato abrogato dall'art. 1, l.r. 9 gennaio 2001, n. 1. Abrogata dall'art. 3, l.r. 3 marzo 2010, n. 5."
    assert "3 marzo 2010, n. 5" in RI.act_of(law).note


def set_up(monkeypatch, index=None, models=()):
    """What the runs of the regions set in the tools of the state laws, without a model or with these files of it."""
    for name in ("HREF_HOOK", "ACT_HOOK", "lead_in", "other_has", "historical", "TAG_COMMA_HOOK", "NAMES_ACT_HOOK", "comma_of", "check", "clean", "extract", "choose_part", "CITING", "IX", "coded_links", "parsed"):
        monkeypatch.setattr(RR.R, name, getattr(RR.R, name))
    monkeypatch.setattr(RR, "REG", RR.REG)
    monkeypatch.setattr(RR.stix, "load", lambda: {"acts": {}})
    monkeypatch.setattr(RR.region_index, "load", lambda clauses=None: index or {"acts": {}, "src": {}})
    monkeypatch.setattr(RR.common, "models", lambda: list(models))
    RR.setup()


def test_a_law_that_its_source_gives_on_two_pages_keeps_the_words_of_both(monkeypatch, tmp_path):
    # l.r. Lazio 14/1999: articles 1 to 90 on a page, the others on the next one
    key = "legge.regionale.lazio:1999-08-06;14"
    model = tmp_path / "lazio.jsonl.gz"
    with gzip.open(model, "wt", encoding="utf-8") as fh:
        for n in (1, 91):
            page = {**_act([_art(n, ["1."])]), "key": key}
            page["parts"][0]["articles"][0]["c"][0]["t"] = f"Parole dell'articolo {n}."
            fh.write(json.dumps(page) + "\n")
    monkeypatch.setattr(RR.R, "_TEXTS", {})
    monkeypatch.setattr(RR, "SITE_IDS", {})
    set_up(monkeypatch, {"acts": {}, "src": {key: "lazio"}}, [str(model)])
    assert [t for _, _, t in RR.R.act_record(key)["texts"]] == ["Parole dell'articolo 1.", "Parole dell'articolo 91."]
    RR.setup()  # a second run in the same process reads them anew
    assert len(RR.R.act_record(key)["texts"]) == 2


@pytest.mark.parametrize("own, counts", [
    ("Il presente articolo \u00e8 stato abrogato dall\u2019art. 14, comma 1, lett. a), numero 1), l.r. 29 marzo 2024, n. 16.", True),
    ("Legge abrogata dalla l.r. n. 7/2023, art. 27", True),
    ("Regolamento abrogato dal R.R. 5/2021, art.15, comma 7", True),
    ("Articolo abrogato dall'art. 9, legge regionale 27 agosto 1992, n. 17.", True),
    ("La l.r. 31/2012, art.10 ha abrogato la presente legge", False),  # the note of the law is read as well
    ("Abrogato.", False)])
def test_the_note_on_an_article_counts_where_it_names_an_act_as_the_regions_do(own, counts, monkeypatch):
    # l.r. Calabria 38/2001, art. 12: the note of the law is cut before the name of the act (#54)
    set_up(monkeypatch)
    monkeypatch.setattr(RR.R, "IX", {"acts": {}, "by_dn": {}, "by_kyn": {}, "src": {}})
    law = RI.stix.Act("legge.regionale", "2001-12-24", "38", "", "repealed", "Legge abrogata dall\u2019art. 14, comma 1, lett. a",
                      [("", {(12, 0, 0, 0): (True, {}, own, {})}, 1, 0)])
    assert RR.R.gone_note({"part": 0, "d": (12, 0, 0, 0)}, law) == (own if counts else law.note)


# --- the repealing notes ---

@pytest.mark.parametrize("note, date", [
    ("(Legge abrogata da art. 21 L.R. 9 marzo 1990 n. 15)", "1990-03-09"),
    ("Articolo prima sostituito con .l.r. 3 febbraio 2010, n. 2, art. 8, ed ora abrogato con l.r. 1 marzo 2016, n. 20, art. 10.", "2016-03-01"),
    (". 1 agosto 2002 n. 18; infine abrogato articolo da art. 15 L.R. 28 dicembre 2023, n. 20)", "2023-12-28"),
    ("[Abrogata con l.r. 24 febbraio 2005, n. 41, art. 65]", "2005-02-24"),
    # Campania: a law's own title after the repealer may say "abrogate" again
    ("Avvertenze: la presente legge è stata abrogata dall'articolo 3 della legge regionale 5 dicembre 2005, n. 21: "
     "\"Riordino normativo ed abrogazione espressa di leggi tacitamente abrogate\"", "2005-12-05"),
    ("Abrogazione da: Articolo 3 Lettera a legge Regione Umbria 15 novembre 1999, n. 30", "1999-11-15"),
    ("(2) Legge abrogata dal numero 6) dell'allegato L alla legge regionale 20 giugno 2017, n. 6", "2017-06-20"),
    # Basilicata
    ("legge totalmente abrogata per effetto dell’art. 39, L.R. 17 febbraio 1998, n. 12", "1998-02-17"),
])
def test_the_repealing_act_and_its_date(reg, note, date):
    assert RF.repealer(note)[1] == date



@pytest.mark.parametrize("note, date, act", [
    # words between the repeal and the act (#66): l.r. Sardegna 24/1987, Lazio 25/1996 and 31/1990, Liguria 28/1976, Puglia 32/1977
    ("La presente legge \u00e8 stata abrogata, unitamente alle sue successive modifiche ed integrazioni, dall'art. 72, comma 1, lettera g), "
     "L.R. 7 agosto 2007, n. 5.", "2007-08-07", "5"),
    ("(2) Legge abrogata a decorrere dalla data del 1 ottobre 2002 per il personale regionale in servizio presso la Giunta regionale e "
     "dalla data del 15 marzo 2003 per il personale regionale in servizio presso il Consiglio regionale, ai sensi dell'articolo 43 comma 1 "
     "della legge regionale 18 febbraio 2002 ,n. 6", "2003-03-15", "6"),
    ("Abrogata, salvo norma transitoria, dall'art. 88 della L.R. 4 settembre 1997, n. 36. Si veda infine l'articolo 2 della legge "
     "regionale 1 luglio 2024, n. 9, fermi restando gli effetti abrogativi gi\u00e0 prodotti in precedenza.", "1997-09-04", "36"),
    ("La presente legge \u00e8 stata abrogata (ad eccezione dell'art. 1) dal primo comma dell'art. 23, L.R. 11 marzo 1988, n. 11 e, "
     "successivamente, dall'allegato B, n. 1), L.R. 13 agosto 1998, n. 28.", "1988-03-11", "11"),
    # the day the repeal took effect is the one of the regulation, the act that repealed is the law: l.r. Toscana 8/1999
    ("[Abrogata dalla data di entrata in vigore del d.p.g.r. 24 dicembre 2010, n. 61/R, in base alle disposizioni dell'art. 52 della "
     "l.r. 5 agosto 2009, n. 51].", "2010-12-24", "51"),
    # a part, and then the whole law: l.r. Liguria 16/1992, Marche 2/1982
    ("Legge abrogata parzialmente dall'art. 1, comma 2 lettera a), della L.R. 17 marzo 2000, n. 17 e integralmente dall'art. 2 della "
     "L.R. 14 maggio 2013, n. 13 .", "2013-05-14", "13"),
    ("Abrogata, con decorrenza 1 luglio 1993, dall'art. 6, l.r. 2 settembre 1992, n. 38, per la parte riferita alle associazioni dei "
     "comuni e in seguito totalmente dall'art. 1, l.r. 18 aprile 2001, n. 10.", "2001-04-18", "10"),
    ("Abrogata implicitamente dall'art. 8, l.r. 24 ottobre 1978, n. 19, che ha abrogato la l.r. 11/1975 ed esplicitamente dall'art. 1, "
     "l.r. 18 aprile 2001, n. 10.", "2001-04-18", "10"),
    # another repeal the note tells of as well: l.r. Trentino-Alto Adige 1/1983, Marche 16/1997
    ("La presente L.R. \u00e8 stata abrogata dall\u2019art. 74 della L.R. 5 marzo 1993, n. 4 ad eccezione dell\u2019art. 8, il quale \u00e8 stato "
     "successivamente abrogato dall\u2019art. 22, comma 1, lettera d), della L.R. 25 maggio 2012, n. 2", "1993-03-05", "4"),
    ("Abrogata dall'art. 76, l.r. 11 luglio 2006, n. 9. La presente legge era gi\u00e0 stata abrogata implicitamente dall'art. 26, "
     "l.r. 6 agosto 1997, n. 53, che oltre ad aver abrogato la l.r. 7 aprile 1988, n. 10, aveva anche soppresso le aziende.", "2006-07-11", "9"),
    ("Legge abrogata dall'art. 64 della l.p. 8 luglio 1996, n. 4, tranne che per gli articoli 11, 12 e 13, successivamente abrogati "
     "dall'art. 6 della l.p. 19 febbraio 2002, n. 1.", "1996-07-08", "4"),
    ("Legge abrogata dall'art. 2 e allegato A, n. 158 della l.p. 13 novembre 1998, n. 15, escluso l'art. 3, gi\u00e0 abrogato dall'art. 24 "
     "della l.p. 1 febbraio 1993, n. 3.", "1998-11-13", "15"),
    ("Legge abrogata dall'art. 61 e allegato D, n. 49 della l.p. 29 dicembre 2005, n. 20. La sua precedente abrogazione da parte dell'art. "
     "26 della l.p. 6 marzo 1998, n. 4 era subordinata a una condizione che non risulta si sia verificata.", "2005-12-29", "20"),
    ("(2) Legge abrogata dall'articolo 68, comma 1, lettera f) della legge regionale 9 settembre 1996, n. 38. (Le disposizioni "
     "incompatibili con la legge regionale 14 gennaio 1987, n. 9 erano state gi\u00e0 abrogate dall'articolo 7 della stessa l.r. 9/1987)",
     "1996-09-09", "38"),
    # the repeal of the law that repealed this one: l.r. Lazio 25/1986 and 48/1978
    ("(2) Legge abrogata dall'articolo 10 della legge regionale 9 agosto 1991, n. 35, a sua volta abrogata dall'articolo 30 della legge "
     "regionale 24 novembre 1997, n. 42", "1991-08-09", "35"),
    ("(2) Legge abrogata dall'articolo 27 della legge regionale1\u00b0 luglio 1996, n. 25, successivamente abrogata dall'articolo 43, comma "
     "1, lettera uuuu) della legge regionale 18 febbraio 2002, n. 6", "1996-07-01", "25"),
    # a second statement that names no act: l.r. Marche 14/1976
    ("Abrogata dall'art. 28, l.r. 2 aprile 2012, n. 5. Ai sensi delle norme transitorie di cui all'art. 27 della l.r. 5/2012 la presente "
     "legge \u00e8 abrogata a decorrere dal 1\u00b0 gennaio 2013, inoltre fino all'adozione degli atti continuano ad applicarsi le "
     "disposizioni legislative abrogate dall'art. 28 della stessa legge", "2013-01-01", "5"),
    # the act that brings the repeal about, not the one an exception is in: l.r. Lazio 27/1993
    ("(2) Legge abrogata dalla data di entrata in vigore del regolamento di cui all'articolo 7 della legge regionale 6 dicembre 2004, "
     "n. 17 , fatto salvo quanto previsto dall'articolo 39, comma 2 della medesima legge regionale.", "2004-12-06", "17"),
    # l.r. Marche 22/2011, 40/2012 and 19/2013, Puglia 39/1979, r.r. Puglia 2/2003
    ("Abrogata per il combinato disposto degli artt. 35 e 36, l.r. 30 novembre 2023, n. 19, dall'1 gennaio 2024.", "2024-01-01", "19"),
    ("poi abrogata dallo art. 15 della l.r. 13 aprile 2015, n. 14.", "2015-04-13", "14"),
    ("Abrogata dalll'art. 19, l.r. 28 dicembre 2023, n. 25.", "2023-12-28", "25"),
    ("La presente legge \u00e8 stata abrogata sia dall'art. 18, l.r. 11 febbraio 1988, n. 6 (a decorrere dal 1\u00b0 gennaio 1988) che dal "
     "primo comma dell'art. 8, l.r. 22 agosto 1989, n. 12.", "1988-02-11", "6"),
    # a day that is not in the calendar is passed over
    ("Abrogata, a decorrere dal 31 giugno 2011, dall'art. 3, l.r. 3 marzo 2010, n. 5.", "2010-03-03", "5"),
    # but the exception named first is no other repeal: l.r. Liguria 16/1978
    ("Ad esclusione dell'articolo 18, i restati articoli sono stati abrogati, salvo norma transitoria, dalla legge regionale 4 settembre "
     "1997, n. 36.", "1997-09-04", "36"),
    # the date after the number, and slips in the name: l.r. Calabria 37/2015, Toscana 14/2007
    ("Legge abrogata dall\u2019art. 18, comma 2, l.r. n. 16 del 17 settembre 2020 a decorrere dalla data di entrata in vigore del "
     "regolamento regionale di attuazione n. 1 del 04 gennaio 2021", "2021-01-04", "16"),
    ("Abrogata con l.r. 11 ottobre 2022, n, 35, art. 7.", "2022-10-11", "35"),
    # the act before the verb: l.r. Puglia 29/1990
    ("L'art. 13, della L.R. 12 dicembre 2000, n. 26, ha abrogato la presente legge, con eccezione dell'art. 15. L'art. 15 \u00e8 da "
     "intendersi abrogato dall' art. 14 della L.R. 11 dicembre 2000, n. 23.", "2000-12-12", "26"),
    # an apostrophe for the accent: l.r. Marche 13/1985
    ("Abrogata dall'art. 19, l.r. 17 giugno 2013, n. 13. La presente legge era gia' stata abrogata dall'art. 14, l.r. 9 maggio 1997, "
     "n. 30; in seguito, pero', la Corte costituzionale ha dichiarato l'illegittimita' costituzionale dell'art. 14, l.r. 30/1997.",
     "2013-06-17", "13"),
    # the repeal of one comma, told after the article's: l.r. Puglia 17/1990, art. 8
    ("Articolo abrogato dal settimo comma, lett. d), dell'art. 2, l.r. 5 agosto 1993, n. 13. Il secondo comma era stato precedentemente "
     "abrogato, con decorrenza 1\u00b0 luglio 1993, dall'art. 29, l.r. 19 giugno 1993, n. 9.", "1993-08-05", "13"),
    # l.p. Trento 62/1978, l.r. Lazio 9/1974
    ("Legge abrogata dall'art. 99 della l.p. 6 giugno 1983, n. 16, eccetto l'art. 28, successivamente abrogato dall'art. 157 della l.p. "
     "5 settembre 1991, n. 22.", "1983-06-06", "16"),
    ("abrogata dall'art. 19 della legge regionale 27 settembre 1978, n. 65, a sua volta abrogata dall'art. 43 della legge regionale 7 "
     "settembre 1987, n. 51, anche quest'ultima abrogata dall'art. 33 della legge regionale 19 febbraio 1998, n. 7.", "1978-09-27", "65"),
    # of two repeals of the whole law the first one counts: l.r. Liguria 29/1985
    ("Abrogata dalla legge regionale 4 settembre 1997, n. 36 salvo norma transitoria e successivamente abrogata, salvo norma transitoria, "
     "dalla legge regionale 2 aprile 2015, n. 11.", "1997-09-04", "36")])
def test_the_repealing_act_with_other_words_before_it(reg, monkeypatch, note, date, act):
    day = {"2003-03-15": "2002-02-18", "2010-12-24": "2009-08-05", "2013-01-01": "2012-04-02", "2024-01-01": "2023-11-30",
           "2021-01-04": "2020-09-17"}.get(date, date)
    key = f"legge.regionale.toscana:{day};{act}"
    # every act the note names is one the model has: the note alone tells which of them repealed
    named = [m.groups() for m in RF._REG_LAW.finditer(note)] + [(*m.groups()[1:], m.group(1)) for m in RF._REG_NUM_DATE.finditer(note)]
    for one, number in {(RF.common.date_it(*g[:3]), g[3]) for g in named} | {(day, act)}:
        monkeypatch.setitem(RR.REG["dn"], ("toscana", one, number), f"legge.regionale.toscana:{one};{number}")
    assert RF.repealer(note)[:2] == (key, date)


@pytest.mark.parametrize("note, date, act", [
    # l.r. Campania 17/1991 and Basilicata 5/1979: the words between the repeal and the act are not what the index cuts off
    ("Avvertenze: la presente legge, pubblicata nel Bollettino Ufficiale della Regione n. 47 del 18 novembre 1991, \u00e8 stata abrogata per "
     "effetto dall'articolo 60, comma 1, lettera a), della Legge Regionale 23 ottobre 2007, n. 11: \"Legge per la dignit\u00e0 e la "
     "cittadinanza sociale\" che ha disposto l'abrogazione della citata Legge Regionale 18 ottobre 1989, n. 21. Testo abrogato PDF",
     "2007-10-23", "11"),
    ("la presente legge \u00e8 stata abrogata, unitamente alle sue successive modificazioni, dall'art. 6, L.R. 4 gennaio 2002, n. 7, e "
     "successivamente dall'art. 20, L.R. 29 ottobre 2002, n. 38 il quale ha in pari tempo abrogato la suddetta L.R. n. 7/2002.",
     "2002-01-04", "7"),
    # l.r. Marche 10/1996: "che ha abrogato" is of the repealing act
    ("Abrogata implicitamente dall'art. 28, l.r. 4 giugno 1996, n. 18, che ha abrogato, dalla data di costituzione del coordinamento "
     "regionale e dei coordinamenti provinciali di cui agli artt. 2 e 4 della predetta l.r. 18/1996, la l.r. 12 maggio 1982, n. 18.",
     "1996-06-04", "18")])
def test_the_part_of_a_note_the_index_keeps_has_the_repealing_act(reg, monkeypatch, note, date, act):
    for one, number in (("2007-10-23", "11"), ("2002-01-04", "7"), ("2002-10-29", "38"), ("1996-06-04", "18"), ("1982-05-12", "18")):
        monkeypatch.setitem(RR.REG["dn"], ("toscana", one, number), f"legge.regionale.toscana:{one};{number}")
    assert RF.repealer(RI.repeal_part(note)[:RI.stix.KEPT])[:2] == (f"legge.regionale.toscana:{date};{act}", date)


def test_the_citing_law_that_repealed_with_another_is_one_of_the_two(reg, monkeypatch):
    # l.r. Puglia 12/1989 repeals l.r. 39/1979 in article 8 and names it in article 9; l.r. 6/1988 had repealed it before
    monkeypatch.setitem(RR.REG["dn"], ("puglia", "1988-02-11", "6"), "legge.regionale.puglia:1988-02-11;6")
    citing, target = "legge.regionale.puglia:1989-08-22;12", "legge.regionale.puglia:1979-06-29;39"
    monkeypatch.setattr(RF, "OWN_BY_CITING", {citing: [(citing, target, None, "art_8", "com1")]})
    monkeypatch.setattr(RF.F, "REPEALER_HOOK", RF.repealer)
    f = {"citing": citing, "target": target, "d": None, "art_e": "art_9", "comma_e": "com1", "result": "act-repealed",
         "detail": "La presente legge \u00e8 stata abrogata sia dall'art. 18, l.r. 11 febbraio 1988, n. 6 (a decorrere dal 1\u00b0 gennaio 1988) che "
                   "dal primo comma dell'art. 8, l.r. 22 agosto 1989, n. 12."}
    assert RF.F.repealer(f["detail"])[0] == "legge.regionale.puglia:1988-02-11;6" and RF.own_clause(f)
    assert not RF.own_clause(dict(f, detail="La presente legge \u00e8 stata abrogata dall'art. 18, l.r. 11 febbraio 1988, n. 6."))
    # l.r. Liguria 11/2015, art. 82, repeals l.r. 29/1985, which l.r. 36/1997 had repealed: the row is on the repeal itself
    citing = "legge.regionale.liguria:2015-04-02;11"
    for day, number in (("1997-09-04", "36"), ("2015-04-02", "11")):
        monkeypatch.setitem(RR.REG["dn"], ("liguria", day, number), f"legge.regionale.liguria:{day};{number}")
    f = {"citing": citing, "target": "legge.regionale.liguria:1985-05-02;29", "d": None, "art_e": "art82", "comma_e": "art82-cla1", "result": "act-repealed",
         "detail": "Abrogata dalla legge regionale 4 settembre 1997, n. 36 salvo norma transitoria e successivamente abrogata, salvo norma "
                   "transitoria, dalla legge regionale 2 aprile 2015, n. 11."}
    assert RF.F.repealer(f["detail"])[0] == "legge.regionale.liguria:1997-09-04;36" and RF.own_clause(f)
    assert not RF.own_clause(dict(f, citing="legge.regionale.liguria:2016-01-01;1"))


@pytest.mark.parametrize("note", [
    # l.r. Toscana 29/1996: the decree the words name is on the register; l.r. Puglia 33/2001: the note names no act for the law
    "La presente legge \u00e8 abrogata a decorrere dal 23 novembre 2021, in base al decreto direttoriale del Ministero del lavoro e delle "
    "politiche sociali n. 561 del 26 ottobre 2021 che ha reso operativo, ai sensi dell'art. 53 del d.lgs. 117/2017, il Registro unico "
    "nazionale del Terzo settore, vedi l.r. 22 luglio 2020, n. 65, art. 21.",
    "Legge da ritenersi implicitamente abrogata. L\u2019art. 5 del titolo II della l.r. 18/74, al quale la presente legge fa riferimento, "
    "\u00e8 stato abrogato dalla l.r. 7/97, art. 34",
    # r.r. Puglia 2/2001: the act named first is the one that was repealed
    "Il presente regolamento risulta implicitamente abrogato per effetto dell\u2019abrogazione della l.r. 4 agosto 1999, n. 24 disposta dal "
    "comma 5 dell\u2019art. 28 della l.r. 11/2003, \u201cNuova disciplina del commercio\u201d"])
def test_a_note_that_names_another_act_gives_no_repealing_act(reg, monkeypatch, note):
    monkeypatch.setitem(RR.REG["dn"], ("puglia", "1999-08-04", "24"), "legge.regionale.puglia:1999-08-04;24")
    monkeypatch.setitem(RR.REG["yn"], ("puglia", "1997", "7"), ["legge.regionale.puglia:1997-02-04;7"])
    monkeypatch.setattr(RF.F.refs, "IX", {"acts": {"legge.regionale.puglia:1997-02-04;7": types.SimpleNamespace(date="1997-02-04"),
                                                   "decreto.legislativo:2017-07-03;117": types.SimpleNamespace(date="2017-07-03")},
                                          "year_num": {("decreto.legislativo", "2017", "117"): ["decreto.legislativo:2017-07-03;117"]}}, raising=False)
    monkeypatch.setattr(RF, "NOTE_REGION", {note: "puglia"})
    assert (RF.repealer(note) or (None,))[0] is None


@pytest.mark.parametrize("note, key, later", [
    # r.r. Puglia 5/2020, art. 10, and l.r. Puglia 1/2002, art. 14
    ("Comma abrogato dal R.R. 17/2020, la quale a sua volta \u00e8 stato abrogato dal R.R. 6/2021 art.5,comma 1",
     "regolamento.regionale.puglia:2020-09-21;17", "regolamento.regionale.puglia:2021-07-02;6"),
    ("\u00e8 stata abrogata dalla l.r. 67/2018, art. 113, comma 1. L'art. 113 della l.r. 67/2018 \u00e8 stato, a sua volta , abrogato dalla "
     "l.r. 52/2019, art. 25.", "legge.regionale.puglia:2018-12-28;67", "legge.regionale.puglia:2019-11-30;52")])
def test_the_repeal_of_the_act_that_repealed_is_another_repeal(reg, monkeypatch, note, key, later):
    acts = [re.match(r"(\w+)\.regionale\.puglia:([\d-]+);(\d+)", k).groups() for k in (key, later)]
    monkeypatch.setattr(RR, "REG", {"in_force": {}, "acts": dict.fromkeys((key, later)), "dn": {("puglia", day, n): k for k, (_, day, n) in zip((key, later), acts)},
                                    "yn": {("puglia", day[:4], n): [k] for k, (_, day, n) in zip((key, later), acts)}})
    monkeypatch.setattr(RF.F.refs, "IX", {"acts": {k: types.SimpleNamespace(date=day) for k, (_, day, _n) in zip((key, later), acts)}}, raising=False)
    monkeypatch.setattr(RF, "_REGULATIONS", {})
    monkeypatch.setattr(RF, "NOTE_REGION", {note: "puglia"})
    assert RF.repealer(note)[:2] == (key, acts[0][1])


def test_a_law_of_another_region_does_not_repeal(reg, monkeypatch):
    # l.r. Umbria 58/1979, "legge Regione Umbria 18 febbraio 2010, n. 4": of that day and number the model has a law of the Abruzzo (#66)
    note = "Abrogazione da: Articolo 2 Comma 1 legge Regione Umbria 18 febbraio 2010, n. 4"
    monkeypatch.setitem(RR.REG["dn"], ("abruzzo", "2010-02-18", "4"), "legge.regionale.abruzzo:2010-02-18;4")
    monkeypatch.setattr(RF, "NOTE_REGION", {note: "umbria"})
    assert RF.repealer(note) == (None, "2010-02-18", False)
    # the Provinces of Trento and Bolzano stand apart in the model, and are repealed by the Region's laws and by their own
    monkeypatch.setattr(RF, "NOTE_REGION", {"Legge abrogata dall'art. 9 della l.p. 29 agosto 1988, n. 28": "trentino.alto.adige"})
    assert RF.repealer("Legge abrogata dall'art. 9 della l.p. 29 agosto 1988, n. 28")[0] == "legge.provinciale.provincia.trento:1988-08-29;28"
    # two laws of the day and number, the Region's and the Province's: the note's own
    note = "Legge abrogata dall'art. 24 della l.p. 16 febbraio 2015, n. 2."
    for region, key in (("trentino.alto.adige", "legge.regionale.trentino.alto.adige:2015-02-16;2"),
                        ("provincia.trento", "legge.provinciale.provincia.trento:2015-02-16;2")):
        monkeypatch.setitem(RR.REG["dn"], (region, "2015-02-16", "2"), key)
    monkeypatch.setattr(RF, "NOTE_REGION", {note: "provincia.trento"})
    assert RF.repealer(note)[0] == "legge.provinciale.provincia.trento:2015-02-16;2"


def test_the_repealer_by_number_and_year_and_the_nearest_named(reg, monkeypatch):
    import types
    k = "legge.regionale.puglia:1998-04-02;28"
    monkeypatch.setattr(RF.F.refs, "IX", {"acts": {k: types.SimpleNamespace(date="1998-04-02")}}, raising=False)
    piemonte = "La legge \u00e8 stata abrogata dal comma 1 dell'articolo 2 della legge regionale 28 del 1998."
    nearest = ("disposizioni pur se abrogate dalla medesima l.r. 28/1998. Ai sensi del comma 3 dell'art. 1, "
               "l.r. 23 novembre 2011, n. 22, le disposizioni")
    monkeypatch.setattr(RF, "NOTE_REGION", {piemonte: "puglia", nearest: "puglia"})
    assert RF.repealer(piemonte)[0] == k and RF.repealer(nearest)[0] == k

@pytest.mark.parametrize("note, key, date", [
    # "soppresso" for "abrogato": Basilicata 11/1997, Toscana 38/2004, Trentino-Alto Adige 1/2005, Puglia 22/2006
    ("Articolo soppresso dall'art. 13, comma 2, L.R. 14 luglio 2006, n. 11;", "legge.regionale.basilicata:2006-07-14;11", ""),
    ("Comma soppresso con l.r. 3 giugno 2008, n. 33, art. 32.", "legge.regionale.toscana:2008-06-03;33", ""),
    ("Articolo introdotto dall\u2019art. 4, comma 12 della l.r. 23 maggio 2008, n. 3, modificato dall\u2019art. 1, comma 1 della l.r. 11 dicembre "
     "2009, n. 9 (legge finanziaria) e, successivamente, soppresso dall\u2019art. 2, comma 5 della l.r. 14 dicembre 2011, n. 8.",
     "legge.regionale.trentino.alto.adige:2011-12-14;8", ""),
    ("Articolo soppresso dalla l.r. 39/2006, art. 15", "legge.regionale.puglia:2006-12-28;39", ""),
    # slips and rarer words: Lazio 84/1990, Basilicata 7/2003, Puglia 37/1974, Basilicata 13/1974, Toscana 59/1974, Calabria 18/1996
    ("Articolo abrogato dall'art. 27, comma 1, della legge regionale 1^ luglio 1996, n. 25.", "legge.regionale.lazio:1996-07-01;25", ""),
    ("e successivamente abrogato dall\u2019art. 38, comma 2, L.R 15 dicembre 2021, n. 59;", "legge.regionale.basilicata:2021-12-15;59", ""),
    ("Legge abrogata dalla l.r 65/79, art. 16", "legge.regionale.puglia:1979-10-23;65", ""),
    ("Legge abrogata dall'articolo 28 della L.R. n. 27 dell\u2019 11 agosto 2015.", "legge.regionale.basilicata:2015-08-11;27", ""),
    ("[Abrogata con l.r. n. 41 del 1994, art. 19]", "legge.regionale.toscana:1994-05-30;41", ""),
    ("articolo abrogato tacitamente dall\u2019art. 12 della L.R. 30 gennaio 2001, n. 4", "legge.regionale.calabria:2001-01-30;4", ""),
    # Sardegna 11/1988, Calabria 10/1998; Toscana 45/1997, with the day it took effect
    ("Articolo abrogato per effetto della lettera d) del comma 1 dell'art. 40, L.R. 8 agosto 2006, n. 13, a decorrere dalla data di entrata "
     "in vigore della legge finanziaria regionale per l'anno 2007", "legge.regionale.sardegna:2006-08-08;13", ""),
    ("Comma precedentemente abrogato per effetto del comma 15 dell'art. 3, l.r. 21 agosto 2006, n. 7", "legge.regionale.calabria:2006-08-21;7", ""),
    ("Articolo abrogato, a decorrere dal 1\u00b0 gennaio 2026, con l.r. 8 agosto 2025, n. 45 , art. 26.", "legge.regionale.toscana:2025-08-08;45",
     "2026-01-01"),
    # a date without a blank beside its month: Puglia 45/1975, Sardegna 10/1993, Toscana 48/1993, Trentino-Alto Adige 22/2015
    ("Art. abrogato dalla l.r. 11gennaio 1994, n. 3 , art. 7", "legge.regionale.puglia:1994-01-11;3", ""),
    ("Legge abrogata dall'art. 24, comma 1, legge regionale 29 gennaio1994, n. 2.", "legge.regionale.sardegna:1994-01-29;2", ""),
    ("Abrogata con R. 1dicembre 1998, n. 89, art. 18", "legge.regionale.toscana:1998-12-01;89", ""),
    ("Articolo abrogato dall\u2019art. 337, comma 1, della l.r. 3 maggio2018, n. 2.", "legge.regionale.trentino.alto.adige:2018-05-03;2", ""),
    # a date in figures: Basilicata 39/1981, 29/1988
    ("legge totalmente abrogata dall'articolo 3 della L.R. n. 16 del 7-09-1992, unitamente alla L.R. 14 agosto 1984, n. 24.",
     "legge.regionale.basilicata:1992-09-07;16", ""),
    ("legge totalmente abrogata dall\u2019art. 30 della L.R. 30.7.1996, n. 34;", "legge.regionale.basilicata:1996-07-30;34", ""),
    # but not the law that made what was repealed with it: Basilicata 51/1981
    ("legge totalmente abrogata, unitamente allo Statuto approvato con L.R. 23 gennaio 1975, n. 16, dall\u2019art. 39, L.R. 17 febbraio 1993, n. 9.",
     "legge.regionale.basilicata:1993-02-17;9", ""),
    # a regulation: Campania r.r. 4/2010, Umbria 23/1999, Liguria r.r. 5/2007, Marche r.r. 8/2003, Puglia r.r. 1/1988, 14/2005, 2/2006,
    # 5/2021, 10/2011, 9/2012, 3/2015, 1/2002
    ("Articolo abrogato dall'articolo 22, comma 1 del regolamento regionale 27 luglio 2020, n. 9.", "regolamento.regionale.campania:2020-07-27;9", ""),
    ("Abrogazione da: Articolo 10 Comma 1 regolamento Regione Umbria 31 marzo 2021, n. 3", "regolamento.regionale.umbria:2021-03-31;3", ""),
    ("Abrogato dall' art. 50 del R.R. 30 gennaio 2009, n. 2 .", "regolamento.regionale.liguria:2009-01-30;2", ""),
    ("Abrogato dall'art. 13, r.r. 28 febbraio 2005, n. 1.", "regolamento.regionale.marche:2005-02-28;1", ""),
    ("Il presente provvedimento \u00e8 stato abrogato dall\u2019art. 13, comma 2, Reg. reg. 12 dicembre 2011, n. 26, decorsi sessanta giorni",
     "regolamento.regionale.puglia:2011-12-12;26", ""),
    ("Il presente regolamento \u00e8 stato abrogato dall'art. 17, Reg. 18 dicembre 2007, n. 28.", "regolamento.regionale.puglia:2007-12-18;28", ""),
    ("Il presente regolamento \u00e8 stato abrogato dall'art. 8, Reg. 15 marzo 2007, n. 7. Vedi l'art.11 della l.r. 11 maggio 2001, n. 13",
     "regolamento.regionale.puglia:2007-03-15;7", ""),
    ("Regolamento abrogato dal Reg.Reg. 11/2019, art 41, comma 1.", "regolamento.regionale.puglia:2019-03-28;11", ""),
    ("Articolo soppresso dall'art. 1 del RR 5/2025", "regolamento.regionale.puglia:2025-07-21;5", ""),
    ("Regolamento abrogato dal R.R. n.7/2018, art. 19.", "regolamento.regionale.puglia:2018-06-22;7", ""),
    ("Il presente regolamento \u00e8 stato abrogato dal regolamento regionale n. 15/2014, art. 16.", "regolamento.regionale.puglia:2014-08-01;15", ""),
    ("Regolamento abrogato dall'art.14, comma 1, del R.R. 7/2024.", "regolamento.regionale.puglia:2024-09-06;7", ""),
    ("e nuovamente abrogato dal regolamento regionale n. 19 del 13 ottobre 2017", "regolamento.regionale.puglia:2017-10-13;19", "")])
def test_the_ways_to_write_the_repealing_act(reg, monkeypatch, note, key, date):
    region, day, number = re.match(r"\w+\.regionale\.([^:]+):([\d-]+);(\d+)", key).groups()
    # a law and a regulation of the same day and number: the words tell which
    law, regulation = (f"{kind}.regionale.{region}:{day};{number}" for kind in ("legge", "regolamento"))
    monkeypatch.setattr(RR, "REG", {"in_force": {}, "acts": {law: None, regulation: None}, "dn": {(region, day, number): law}, "yn": {(region, day[:4], number): [law]}})
    monkeypatch.setattr(RF.F.refs, "IX", {"acts": {k: types.SimpleNamespace(date=day) for k in (law, regulation)}}, raising=False)
    monkeypatch.setattr(RF, "_REGULATIONS", {})
    monkeypatch.setattr(RF, "NOTE_REGION", {note: region})
    assert RF.repealer(note)[:2] == (key, date or day)
    # the index keeps a part of a long note, and that part leads to the same act
    assert re.search("abroga|soppress", RI.repeal_part("x" * 150 + ". " + note)[:60], re.I)


def test_a_regulation_that_is_not_in_the_index_gives_its_day(reg, monkeypatch):
    note = "Regolamento abrogato dall'art. 66 del R.R. 29 giugno 1999, n. 1."
    law, other = "legge.regionale.liguria:1999-06-29;1", "regolamento.regionale.liguria:1999-02-11;1"
    monkeypatch.setattr(RR, "REG", {"acts": {law: None, other: None}, "dn": {("liguria", "1999-06-29", "1"): law}, "yn": {("liguria", "1999", "1"): [law]}})
    monkeypatch.setattr(RF, "_REGULATIONS", {})
    monkeypatch.setattr(RF, "NOTE_REGION", {note: "liguria"})
    assert RF.repealer(note) == (None, "1999-06-29", False)


def test_trento_repealers_by_decree_by_name_and_with_the_slip(reg, monkeypatch):
    import types
    dpp = "decreto.presidente.provincia.provincia.trento:2008-10-01;42-149/Leg"
    energy = "legge.provinciale.provincia.trento:2012-10-04;20"
    acts = {dpp: types.SimpleNamespace(date="2008-10-01", title="Regolamento"),
            energy: types.SimpleNamespace(date="2012-10-04", title="Legge provinciale sull'energia e attuazione dell'articolo 13")}
    monkeypatch.setattr(RF.F.refs, "IX", {"acts": acts}, raising=False)
    monkeypatch.setattr(RR, "REG", dict(RR.REG, acts={**RR.REG["acts"], **dict.fromkeys(acts)}))
    monkeypatch.setattr(RF, "_TN_DECREES", {})
    monkeypatch.setattr(RF, "_TN_TITLES", [])
    assert RF.repealer("Articoli abrogati dall'art. 39 del d.p.p. 1 ottobre 2008, n. 42-149/Leg, ai sensi dell'art. 119 "
                       "della legge provinciale sulla scuola")[0] == dpp
    assert RF.repealer("Legge abrogata dall'art. 36 della legge provinciale sull'energia; per una disposizione transitoria")[0] == energy
    assert RF.repealer("Articolo abrogato dell'art. 119 e allegato A, lettera j) della l.p. 29 agosto 1988, n. 28.")[0] == (
        "legge.provinciale.provincia.trento:1988-08-29;28")
    # "abrogativi dell'art. 52": the articles that repealed, not a repeal of them
    assert RF.repealer("gli articoli 18 bis e 54 bis, abrogativi dell'art. 52 della l.p. 29 agosto 1988, n. 28.") is None


def test_an_annex_the_act_repeals_is_a_list_not_citing_text():
    def act(sentence, *annexes):
        return {"key": sentence, "parts": [{"name": "", "articles": [{"c": [{"t": sentence}]}]}]
                + [{"name": n, "articles": [{"c": [{"t": "1 legge provinciale 4 gennaio 1954, n. 1"}]}]} for n in annexes]}
    a = act("Sono abrogate o restano abrogate le disposizioni regionali indicate negli allegati A, B, C e D della presente legge.",
            "Allegato A", "Allegato E")
    assert RR.listed_annexes(a) == {"allegato a", "allegato b", "allegato c", "allegato d"}
    ctx = types.SimpleNamespace(act=a, art=a["parts"][1]["articles"][0])
    assert RR.in_listed_annex(ctx)
    ctx.art = a["parts"][2]["articles"][0]
    assert not RR.in_listed_annex(ctx)  # an annex the articles do not repeal
    # Marche prints its annexes in one part, each under its own heading
    b = {"key": "one part", "parts": [a["parts"][0], {"name": "Allegati", "articles": [
        {"c": [{"t": "Allegato A Elenco delle disposizioni abrogate dalla presente legge"}, {"t": "l.r. 13 aprile 1973, n. 7"}]},
        {"c": [{"t": "Allegato E Tabella dei contributi"}]}]}]}
    assert [RR.in_listed_annex(types.SimpleNamespace(act=b, art=x)) for x in b["parts"][1]["articles"]] == [True, False]
    a = act("Nell'ordinamento della Provincia non trovano più applicazione le leggi regionali indicate nell'allegato B della presente legge.", "Allegato B")
    assert RR.listed_annexes(a) == {"allegato b"}
    assert RR.listed_annexes(act("Sono o restano abrogate le disposizioni provinciali incluse nell'allegato A.")) == {"allegato a"}
    # another act's annex, or an annex named without a repeal, is not the act's list
    assert not RR.listed_annexes(act("Sono abrogati i commi indicati nell'allegato B della legge regionale 5/2000."))
    assert not RR.listed_annexes(act("I contributi sono concessi ai soggetti indicati nell'allegato A della presente legge."))
    assert not RR.listed_annexes(act("In particolare: a) sono abrogati gli articoli 3 e 4; b) i contributi sono concessi ai soggetti indicati nell'allegato A."))
    # what stands before the colon holds for each letter (Trento 2006/5)
    assert RR.listed_annexes(act("Sono o restano abrogate le disposizioni di legge provinciale: a) elencate nell'allegato A, a decorrere dalla data di entrata in "
                                 "vigore di questa legge; b) elencate nell'allegato B, a decorrere dalla data individuata dai regolamenti previsti da questa "
                                 "legge; c) le ulteriori disposizioni incompatibili con quanto previsto da questa legge, individuate con regolamento.")
                             ) == {"allegato a", "allegato b"}
    assert not RR.listed_annexes(act("È abrogato l'articolo 3; sono ammessi: a) i comuni; b) i soggetti indicati nell'allegato A."))


def test_a_title_in_the_list_of_what_an_act_repeals_is_named_by_the_list():
    # Campania 2012/29: the titles of the laws it repeals, some of which amended others
    t = "Modifica alla L.R. 20 marzo 1982, n. 13."
    a = {"key": "titles", "parts": [{"name": "", "articles": [{"c": [{"t": "Sono o restano abrogate le leggi regionali riportate nell'allegato A."}]}]},
                                    {"name": "ALLEGATO A", "articles": [{"c": [{"t": t}]}]}]}
    ctx = types.SimpleNamespace(act=a, art=a["parts"][1]["articles"][0], mod_dests=set(), key=a["key"])
    assert RR.historical({"item": (14, 39), "span": (14, 39)}, t, {}, ctx) == "repeal list annex"


def test_a_table_of_the_bodies_an_act_suppresses_is_a_list_too():
    def act(sentence, *annexes):
        return {"key": sentence, "parts": [{"name": "", "articles": [{"c": [{"t": sentence}]}]}]
                + [{"name": n, "articles": [{"c": [{"t": "a) Commissione di cui all'articolo 22 della legge provinciale 19 luglio 1990, n. 23;"}]}]}
                   for n in annexes]}

    def listed(a):
        return [p["name"] for p in a["parts"][1:] for x in p["articles"] if RR.in_listed_annex(types.SimpleNamespace(act=a, art=x))]
    # Trento 1995/1 and 1996/1
    assert listed(act("Al fine di contribuire allo snellimento delle procedure ed al contenimento delle spese correnti sono soppressi gli organi "
                      "collegiali elencati nell'allegata tabella B.", "Tabella A", "Tabella B (art. 50, comma 1)", "Tabella C")) == ["Tabella B (art. 50, comma 1)"]
    # the bodies the table does not name are suppressed (regulation 2004/11 of the Marche), or the fees (Lazio 2013/2)
    assert not listed(act("Gli organismi collegiali regionali non compresi nella tabella A di cui all’articolo 2 sono soppressi.", "Tabella A"))
    assert not listed(act("Gli organismi collegiali regionali non indicati nella tabella A sono soppressi.", "Tabella A"))
    assert not listed(act("Le TCR di cui all’articolo 3 della l. 281/1970 non espressamente indicate nella tabella A allegata alla presente legge sono "
                          "soppresse.", "Tabella A"))
    # Piemonte 1978/63
    assert not listed(act("Sono soppressi gli stanziamenti in termini di competenza dei capitoli elencati nell'allegato A/1 della presente legge.", "Allegato A"))


@pytest.mark.parametrize("t", [
    # the table gives the act's own articles their money (Trento 2010/16, 2010/17 and 2011/9)
    "Per i fini degli articoli indicati nella tabella A le relative spese sono poste a carico degli stanziamenti e delle autorizzazioni di spesa "
    "disposte per i fini delle disposizioni abrogate da questa legge.",
    # words taken out of another law (Liguria 2020/1)
    "Al comma 1 dell'articolo 5 della l.r. 32/2012 e successive modificazioni e integrazioni le parole: “nei casi indicati nell’Allegato A” sono soppresse.",
    # an entry of another act's tables (regulation 1999/185 of Friuli-Venezia Giulia)
    "E' soppressa la voce \"tintura di iodio\" contenuta nelle tabelle B e C di cui all'art. 5 del regolamento.",
    # a table of another law (Sicilia 2009/6)
    "Sono abrogate tutte le norme autorizzative di spesa relativi agli interventi riportati nella tabella H' allegata alla legge regionale 6 febbraio 2008, n. 1.",
    # other forms of the same
    "Sono abrogate le disposizioni indicate negli allegati A e B della legge regionale 5/2000.",
    "Sono abrogate le disposizioni indicate nell'allegato A/1 della legge regionale 5/2000.",
    "Sono abrogate le disposizioni indicate nell'allegato A dell'articolo 5 della legge regionale 5/2000.",
    # the annex names what stays
    "Non sono abrogate le leggi indicate nell'allegato A.",
    "Sono abrogate tutte le leggi regionali di finanziamento, ad eccezione di quelle indicate nell'allegato A.",
    "Sono soppressi gli organi collegiali diversi da quelli elencati nella tabella A.",
])
def test_an_annex_named_beside_a_repeal_is_no_list(t):
    assert not RR.listed_annexes({"key": t, "parts": [{"name": "", "articles": [{"c": [{"t": t}]}]}]})


@pytest.mark.parametrize("name, words", [
    ("Allegato", "Le leggi riportate nell'allegato elenco sono espressamente abrogate e raccolte in un unico volume."),  # Campania 2005/21
    ("Allegati", "Sono o restano abrogate le disposizioni normative indicate nell'allegato alla presente deliberazione."),  # Marche 2001/10
    ("Allegato", "Sono o restano abrogate le disposizioni indicate nell'allegato a questa legge."),
])
def test_the_only_annex_of_an_act_needs_no_letter(name, words):
    main = {"name": "", "articles": [{"c": [{"t": words}]}]}
    rows = {"c": [{"t": "1972 Legge regionale 30 novembre 1972, n. 9: Norme per l'esercizio delle funzioni amministrative"}]}
    a = {"key": "one annex", "parts": [main, {"name": name, "articles": [rows]}]}
    assert RR.in_listed_annex(types.SimpleNamespace(act=a, art=rows))
    # of two annexes the words do not say which
    b = {"key": "two annexes", "parts": a["parts"] + [{"name": "Allegato B", "articles": [{"c": [{"t": "Contributi"}]}]}]}
    assert not RR.in_listed_annex(types.SimpleNamespace(act=b, art=rows))


def test_sardegna_brackets_and_notes_say_what_is_repealed():
    note = "Legge abrogata dall\u2019art. 4, comma 4, legge regionale 20 ottobre 2016, n. 24."
    art = {"n": "Art. 1", "c": [{"n": "", "t": "[Le anticipazioni sono concesse"}, {"n": "", "t": "entro il limite.]", "notes": [note]},
                                {"n": "", "t": "La presente legge sar\u00e0 pubblicata nel Bollettino Ufficiale della Regione."}]}
    assert RI.bracketed(art) == [True, True, False]
    a = RI.sardegna_repeals({"key": "k", "status": "live", "parts": [{"name": "", "articles": [art]}]})
    assert a["status"] == "repealed" and a["status_note"] == note
    assert [bool(c.get("x")) for c in a["parts"][0]["articles"][0]["c"]] == [True, True, False]
    # an open bracket never closed in the article is left as it is; a live law stays live without the note
    art = {"n": "Art. 2", "c": [{"n": "1.", "t": "[Il contributo e' concesso"}, {"n": "2.", "t": "Il comma si applica."}]}
    a = RI.sardegna_repeals({"key": "k", "status": "live", "parts": [{"name": "", "articles": [art]}]})
    assert a["status"] == "live" and not any(c.get("x") for c in a["parts"][0]["articles"][0]["c"])
    art = {"n": "Art. 3", "c": [{"n": "1.", "t": "[Il contributo e' concesso.]"}]}
    a = RI.sardegna_repeals({"key": "k", "status": "live", "parts": [{"name": "", "articles": [art]}]})
    assert a["parts"][0]["articles"][0].get("x")  # every comma in brackets: the article is gone


def test_sardegna_a_bracket_closed_inside_a_comma_does_not_run_on_to_the_next_one():
    """L.r. 31/1998, art. 28: one sentence of comma 3 and one of comma 7 were repealed; the commi between them stand."""
    art = {"n": "Art. 28", "c": [{"n": "3.", "t": "[Alla direzione dell'area legale \u00e8 preposto un avvocato.] Le altre funzioni sono conferite ad un dirigente."},
                                 {"n": "4 bis.", "t": "La Giunta regionale pu\u00f2 attribuire le funzioni ai dipendenti."},
                                 {"n": "7.", "t": "L'attribuzione ha durata quinquennale. [La durata \u00e8 stabilita col decreto.]"}]}
    assert RI.bracketed(art) == [False, False, False]
    # brackets within the brackets, and two pairs of them with nothing between, still hold the whole comma
    art = {"n": "Art. 3", "c": [{"n": "1.", "t": "[Il contributo [di cui sopra] \u00e8 concesso"}, {"n": "2.", "t": "entro l'anno.]"},
                                {"n": "3.", "t": "[Prima frase.] [Seconda frase.]"}, {"n": "4.", "t": "Il comma si applica."}]}
    assert RI.bracketed(art) == [True, True, True, False]
    # l.r. 5/1995, art. 44: a bracket too many, "[[1. Il programma ...", leaves one open to the end of the article
    art = {"n": "Art. 44", "c": [{"n": "", "t": "[[1. Il programma contiene le previsioni."}, {"n": "2.", "t": "Il programma \u00e8 allegato.]"},
                                 {"n": "3.", "t": "Il comma si applica."}]}
    assert RI.bracketed(art) == [True, True, False]
    # l.r. 33/1988, art. 11; l.r. 26/1997, art. 2: a point after the last bracket
    art = {"n": "Art. 11", "c": [{"n": "", "t": "Misure in favore dell'occupazione femminile."}, {"n": "1.", "t": "[Gli incentivi possono essere elevati."},
                                 {"n": "2.", "t": "L'elevazione non pu\u00f2 essere consentita per le imprese] ."}, {"n": "3.", "t": "[Il comma decade];"}]}
    assert RI.bracketed(art) == [False, True, True, True]


def _sardegna_article(*notes):
    art = {"n": "Art. 3", "x": True, "c": [{"n": "1.", "t": "[Sono istituiti i Centri multizonali.", "x": True},
                                           {"n": "2.", "t": "Il Centro raccoglie i dati.]", "x": True, "notes": list(notes)}]}
    return RI.sardegna_repeals({"key": "k", "status": "live", "parts": [{"name": "", "articles": [art]}]})["parts"][0]["articles"][0]


def test_sardegna_an_article_in_brackets_that_was_only_replaced_is_not_repealed():
    """L.r. 16/1991, art. 3: the database keeps the old words in brackets, and its note gives the law that wrote the article anew."""
    replaced = ("Articolo sostituito dall\u2019art. 2, comma 1, legge regionale 7 novembre 2012, n. 21, a decorrere dal 16 novembre 2012. "
                "Il testo originario era cos\u00ec formulato: \"Art. 3. Sono abrogate le norme in contrasto\".")
    a = _sardegna_article(replaced)
    assert not a.get("x") and not any(c.get("x") for c in a["c"])
    # replaced, and then struck down or repealed: gone all the same
    for note in ("La Corte costituzionale, con sentenza n. 102 del 2008, ha dichiarato l'illegittimit\u00e0 costituzionale del presente articolo.",
                 "Articolo abrogato dall'art. 34, L.R. 21 dicembre 1996, n. 37.", "La presente legge \u00e8 da ritenersi sostituita dalla l.r. 13/1959."):
        a = _sardegna_article(replaced, note)
        assert a.get("x") and all(c.get("x") for c in a["c"])
    a = _sardegna_article("Articolo cos\u00ec sostituito dall'articolo unico, L.R. 24 dicembre 1993, n. 56, e successivamente abrogato dall'art. 34, L.R. 37/1996.")
    assert a.get("x")
    assert _sardegna_article().get("x")  # with no note at all the brackets are all there is


# --- reviews, verdicts and published results ---

def test_reviews_are_complete_and_gate_the_faults():
    path = os.path.join(ROOT, "data", "region-reviews.json")
    if not os.path.exists(path):
        pytest.skip("no reviews yet")
    doc = json.load(open(path, encoding="utf-8"))
    assert doc["judged_by"] == "Claude (AI), not a person"
    confirmed = set()
    for res in RF.GATED:
        for r in doc[res]:
            assert r["verdict"] in ("confirmed", "rejected") and r["note"] and r["context"]
            if r["verdict"] == "confirmed":
                confirmed.add((r["citing"], r["article"], r["comma"] or "", r["target"], json.dumps(r["d"])))
    fpath = os.path.join(RESULTS, "findings.csv")
    if not os.path.exists(fpath):
        return
    with open(fpath, newline="") as f:
        for r in csv.DictReader(f):
            if r["result"] in RF.GATED and r["tier"] == "fault":
                assert (r["citing"], r["article"], r["comma"], r["target"], json.dumps(json.loads(r["d"]))) in confirmed, r["id"]


def _theorem_ids() -> set:
    """Every finding id listed on the right of a RegionGen theorem (as tests/test_state.py reads StateGen)."""
    out = set()
    for p in glob.glob(os.path.join(ROOT, "RegionGen", "**", "*.lean"), recursive=True):
        if os.sep + "Text" + os.sep in p:
            continue  # text faults are numbered apart
        text = open(p, encoding="utf-8").read()
        lists = {m.group(1): m.group(2) for m in re.finditer(r"^def (\w+) : List Nat := (\[[^\]]*\])", text, re.M | re.S)}
        for m in re.finditer(r"^def (\w+) : List Nat := (\w+(?: \+\+ \w+)*)$", text, re.M):
            lists[m.group(1)] = " ".join(lists[x] for x in m.group(2).split(" ++ "))
        for m in re.finditer(r"^theorem (\S+) : \w+ [^=\[\]]*? = (\[[^\]]*\]|\w+) := by", text, re.M):
            out |= {int(i) for i in re.findall(r"\d+", lists.get(m.group(2), m.group(2)))}
    return out


def test_every_regional_finding_has_a_kernel_theorem():
    path = os.path.join(RESULTS, "findings.csv")
    if not os.path.exists(path) or not os.path.isdir(os.path.join(ROOT, "RegionGen")):
        pytest.skip("regional results not generated")
    with open(path, newline="") as f:
        ids = {int(r["id"][1:]) for r in csv.DictReader(f)}
    theorems = _theorem_ids()
    assert not ids - theorems, f"{len(ids - theorems)} findings without a theorem"
    assert 0 not in theorems  # a reference the pipeline judged fine never fails in the kernel


def test_regional_verdicts_reproduce_their_sample_and_arithmetic():
    import region_verdicts as RV
    V = RV.V
    if not os.path.exists(V.VERDICTS):
        pytest.skip("no regional verdicts yet")
    v = json.load(open(V.VERDICTS, encoding="utf-8"))
    pub = V.published()
    for cat, block in v["categories"].items():
        keys = V.sample(cat, pub)
        assert [r["key"] for r in block["rows"]] == keys, cat
        assert all(pub[cat][k]["id"] == r["id"] for k, r in zip(keys, block["rows"])), cat
        assert block["population_rows"] == len(pub.get(cat, {})), cat
        assert block["population_groups"] == len(V.groups(cat, pub)), cat
        k = sum(r["verdict"] == "confirmed" for r in block["rows"])
        assert (block["confirmed"], block["read"]) == (k, len(keys))
        assert abs(block["wilson95_lower"] - V.wilson_lower(k, len(keys))) < 1e-3


def test_the_regions_page_reports_the_result_files():
    import region_report as REP
    if not os.path.exists(os.path.join(RESULTS, "findings.csv")):
        pytest.skip("no regional results yet")
    doc = open(REP.DOC, encoding="utf-8").read()
    a, b = doc.index(REP.START) + len(REP.START), doc.index(REP.END)
    assert doc[a:b].strip() == REP.block().strip()


def test_the_state_modules_are_untouched_by_the_regional_imports():
    import gen_lean
    import refs
    import verdicts
    assert gen_lean.LIB == "StateGen" and verdicts.RESULTS.endswith(os.path.join("results", "state"))
    assert refs.HREF_HOOK is None and refs.ACT_HOOK is None and refs.TAG_COMMA_HOOK is None and refs.NAMES_ACT_HOOK is None
    assert refs.CITING == ("live", "repeal-listed")


_TN = "legge.provinciale.provincia.trento:"
_SHORT = {"legge provinciale sulla scuola": _TN + "2006-08-07;5", "legge provinciale sullo sport": _TN + "1990-07-16;21",
          "legge provinciale sullo sport 2016": _TN + "2016-04-21;4", "legge sul personale della provincia": _TN + "1997-04-03;7",
          "legge provinciale sull'energia": _TN + "2012-10-04;20", "legge urbanistica provinciale": _TN + "2008-03-04;1",
          "legge provinciale di contabilit\u00e0": _TN + "1979-09-14;7", "legge sulla promozione turistica provinciale 2020": _TN + "2020-08-12;8"}


def test_the_index_keeps_the_short_titles_of_the_laws_of_trento(monkeypatch, tmp_path):
    def law(day, number, text="Disposizioni.", notes=()):
        return {**_act([{**_art(1, ["1."]), "c": [{"n": "1.", "e": "c1", "t": text}]}], key=f"{_TN}{day};{number}"), "date": day, "number": number,
                "notes": list(notes)}
    by = "In base all'art. 9 della l.p. 12 settembre 2008, n. 16 questa legge pu\u00f2 essere citata usando solo il titolo breve "
    acts = [law("2006-08-07", "5", notes=[by + '"legge  provinciale sulla scuola".']),
            law("2016-04-21", "4", 'Questa legge \u00e8 citata usando il seguente titolo breve: "Legge provinciale sull\u2019attivit\u00e0 2016".'),
            law("2001-12-19", "10", notes=[by + '"legge provinciale sull\'agriturismo 2001" oppure il titolo breve "legge provinciale sulle strade tematiche 2001"']),
            law("1990-01-01", "1", notes=[by + '"legge provinciale sulla caccia"']), law("1991-01-01", "2", notes=[by + '"legge provinciale sulla caccia"'])]
    model = tmp_path / "provincia.trento.jsonl.gz"
    with gzip.open(model, "wt", encoding="utf-8") as f:
        f.writelines(json.dumps(a) + "\n" for a in acts)
    monkeypatch.setattr(RI.common, "models", lambda: [str(model)])
    assert RI.build()["short"] == {"legge provinciale sulla scuola": _TN + "2006-08-07;5", "legge provinciale sull'attivit\u00e0 2016": _TN + "2016-04-21;4",
                                   "legge provinciale sull'agriturismo 2001": _TN + "2001-12-19;10",
                                   "legge provinciale sulle strade tematiche 2001": _TN + "2001-12-19;10"}  # and not the one that two laws have


@pytest.mark.parametrize("words, want", [
    ("della legge provinciale sulla scuola, ", "2006-08-07;5"), ("della  Legge provinciale sulla\nscuola", "2006-08-07;5"),
    ("della citata legge provinciale sulla scuola 2006.", "2006-08-07;5"), ("della legge provinciale sull\u2019energia", "2012-10-04;20"),
    ("della legge sul personale della Provincia, ", "1997-04-03;7"),
    ("della legge provinciale sullo sport", "1990-07-16;21"), ("della legge provinciale sullo sport 2016", "2016-04-21;4"),
    ("della legge urbanistica provinciale 4 marzo 2008, n. 1", "2008-03-04;1"), ("della legge urbanistica provinciale del 2008", "2008-03-04;1"),
    ("della legge provinciale di contabilit\u00e0 7/1979, ", "1979-09-14;7"),
    # another year, another law; and a longer word is another title
    ("della legge urbanistica provinciale 5 settembre 1991, n. 22", None), ("della legge provinciale sullo sport 2012", None),
    ("della legge urbanistica provinciale del 1991", None), ("della legge provinciale sulla scuolabus", None), ("della legge provinciale sulla pesca", None),
])
def test_a_law_of_trento_is_cited_by_its_short_title(words, want, monkeypatch):
    set_up(monkeypatch)
    monkeypatch.setattr(RR, "REG", {"acts": {}, "dn": {}, "yn": {}, "short": _SHORT})
    ctx = types.SimpleNamespace(key=_TN + "2020-12-12;25", mentions=[])
    found = RR.act_hook(words, 0, ctx, 0)
    assert (found and found[:2]) == (want and (_TN + want, ("text", _TN + want)))
    # only in the laws of the Province
    assert RR.act_hook(words, 0, types.SimpleNamespace(key="legge.provinciale.provincia.bolzano:2020-12-12;25", mentions=[]), 0) is None


def test_the_words_of_a_link_name_the_law_by_its_short_title(monkeypatch):
    # "articoli 3, 4 e 5 della legge provinciale sugli incentivi alle imprese": the link was the only thing that said which law
    set_up(monkeypatch)
    monkeypatch.setattr(RR, "REG", {"acts": {}, "dn": {}, "yn": {}, "short": _SHORT})
    t = "ai sensi dell'articolo 5 della legge provinciale sulla scuola"
    ctx = RR.R.Ctx({"key": _TN + "2020-12-12;25", "date": "2020-12-12", "status": "live"}, 0, {"n": "Art. 1", "h": "", "c": [{"n": "1.", "t": t}]}, set())
    refs = RR.R.extract(ctx, 0, t, [[t.index("legge"), len(t), f"={_TN}2006-08-07;5||"]])
    assert (refs[0]["key"], refs[0]["how"][0]) == (_TN + "2006-08-07;5", "tag+text")


@pytest.mark.parametrize("note, want", [
    ("Legge abrogata dall'art. 52 della legge sulla promozione turistica provinciale 2020; per una disposizione transitoria vedi l'art. 50.", "2020-08-12;8"),
    ("Articolo abrogato dall'art. 119 della legge provinciale sulla scuola.", "2006-08-07;5"),
    ("Articolo aggiunto dall'art. 5 della legge provinciale sullo sport e abrogato dall'art. 45 della legge provinciale sullo sport 2016.", "2016-04-21;4"),
    # the act that repealed is the subject (l.p. 6/1999, 6/1989 and 2/1992)
    ("L'art. 33 della legge provinciale sull'energia ha abrogato questa legge eccettuando dall'abrogazione, per\u00f2, gli articoli 11 ter e 15 bis.", "2012-10-04;20"),
    ("L'art. 119 e allegato A, lettera b) della l.p. 7 agosto 2006, n. 5 hanno abrogato questa legge, fatta eccezione per gli articoli 2 ter e 2 quater", "2006-08-07;5"),
    # a law of another year than the title's
    ("Articolo abrogato dall'art. 45 della legge provinciale sullo sport 2012.", None),
])
def test_a_note_names_the_act_that_repealed_by_its_short_title(note, want, monkeypatch):
    school, tourism, sport, energy = (_TN + x for x in ("2006-08-07;5", "2020-08-12;8", "2016-04-21;4", "2012-10-04;20"))
    acts = {k: types.SimpleNamespace(date=k.split(":")[1][:10], title="Disciplina") for k in (school, tourism, sport, energy, _TN + "1990-07-16;21")}
    # a law whose title begins with the short title of another
    acts[_TN + "1999-01-01;1"] = types.SimpleNamespace(date="1999-01-01", title="Legge provinciale sulla scuola dell'infanzia")
    monkeypatch.setattr(RF.F.refs, "IX", {"acts": acts}, raising=False)
    monkeypatch.setattr(RR, "REG", {"in_force": {}, "acts": dict.fromkeys(acts), "dn": {("provincia.trento", "2006-08-07", "5"): school}, "yn": {}, "short": _SHORT})
    monkeypatch.setattr(RF, "_TN_DECREES", {})
    monkeypatch.setattr(RF, "_TN_TITLES", [])
    named = RF.repealer(note)
    assert (named and named[0]) == (want and _TN + want)
    if want:
        assert named[1] == want[:10]


@pytest.mark.parametrize("note, act", [
    # l.p. 8/1992: the note goes on with what became of an article of the law that repealed
    ("Legge abrogata dall'art. 14 della legge provinciale sul volontariato 2025; per una disposizione transitoria connessa all'abrogazione vedi "
     "l'art. 13, comma 1 della stessa legge. L'art. 13, comma 1 della legge provinciale sul volontariato 2025 \u00e8 stato abrogato dall\u2019art. "
     "27 della l.p. 7 agosto 2026, n. 6.", "2025-12-09;9"),
    # l.p. 10/1993: and with the one article that it had kept
    ("Legge abrogata dall'art. 55 della legge provinciale sulla tutela della salute (per alcune disposizioni transitorie connesse all'abrogazione "
     "vedi l'art. 56 della medesima legge); il solo art. 54 quater, eccettuato da quest'abrogazione, \u00e8 stato successivamente abrogato dall'art. "
     "44 della l.p. 22 aprile 2014, n. 1 (per una disposizione transitoria connessa a quest'ultima abrogazione vedi l'art. 56, comma 3 sexies "
     "della legge provinciale sulla tutela della salute).", "2010-07-23;16"),
])
def test_the_repeal_of_one_article_told_after_the_laws_own_is_not_the_laws(note, act, monkeypatch):
    acts = {_TN + x: types.SimpleNamespace(date=x[:10], title="Disciplina") for x in ("2025-12-09;9", "2026-08-07;6", "2010-07-23;16", "2014-04-22;1")}
    monkeypatch.setattr(RF.F.refs, "IX", {"acts": acts}, raising=False)
    monkeypatch.setattr(RR, "REG", {"in_force": {}, "acts": dict.fromkeys(acts), "dn": {("provincia.trento", k[-len(x):][:10], x[11:]): k for k in acts for x in [k[len(_TN):]]},
                                    "yn": {}, "short": {"legge provinciale sul volontariato 2025": _TN + "2025-12-09;9",
                                                        "legge provinciale sulla tutela della salute": _TN + "2010-07-23;16"}})
    monkeypatch.setattr(RF, "_TN_DECREES", {})
    monkeypatch.setattr(RF, "_TN_TITLES", [])
    assert RF.repealer(RI.repeal_part(note)[:RI.stix.KEPT])[:2] == (_TN + act, act[:10])


def test_of_two_acts_that_repealed_what_is_missing_at_one_place_none_is_named(monkeypatch):
    # l.p. 29/1990: two chapters stood after article 11, and d.p.p. 42-149/Leg of 2008 repealed one of them; its article 37 says until when
    # articles 14 and 16 bis go on applying
    decree, law = "decreto.presidente.provincia.provincia.trento:2008-10-01;42-149/Leg", _TN + "2006-08-07;5"
    acts = {k: types.SimpleNamespace(date=k.split(":")[1][:10], title="Disciplina") for k in (decree, law)}
    monkeypatch.setattr(RF.F.refs, "IX", {"acts": acts}, raising=False)
    monkeypatch.setattr(RR, "REG", {"in_force": {}, "acts": dict.fromkeys(acts), "dn": {("provincia.trento", "2006-08-07", "5"): law}, "yn": {}, "short": {}})
    monkeypatch.setattr(RF, "_TN_DECREES", {})
    monkeypatch.setattr(RF, "_TN_TITLES", [])
    monkeypatch.setattr(RF, "OWN_BY_CITING", {})
    monkeypatch.setattr(RF.F, "REPEALER_HOOK", RF.repealer)
    one = "Capo abrogato dall'art. 39 del d.p.p. 1 ottobre 2008, n. 42-149/Leg, ai sensi dell'art. 119 della l.p. 7 agosto 2006, n. 5"
    other = "Capo abrogato dall'art. 119 e allegato A, lettera d) della l.p. 7 agosto 2006, n. 5."
    assert RF.repealer(one)[0] == decree and RF.repealer(other)[0] == law
    assert RF.F.repealer(one + " (oppure) " + other)[:2] == (None, None)
    again = "Sezione abrogata dall'art. 119 della l.p. 7 agosto 2006, n. 5."
    assert RF.F.repealer(other + " (oppure) " + again)[:2] == (law, "2006-08-07")
    f = {"citing": decree, "target": _TN + "1990-11-09;29", "d": [14, 0, 0, 0], "art_e": "a37", "comma_e": "c1", "result": "article-repealed",
         "detail": one + " (oppure) " + other}
    assert RF.own_clause(f) and RF.own_clause(dict(f, citing=law)) and not RF.own_clause(dict(f, citing=_TN + "1993-02-01;3"))


_10_1993 = ("Legge abrogata dall'art. 55 della legge provinciale sulla tutela della salute (per alcune disposizioni transitorie connesse all'abrogazione vedi "
            "l'art. 56 della medesima legge); ")
_54_QUATER = ("il solo art. 54 quater, eccettuato da quest'abrogazione, \u00e8 stato successivamente abrogato dall'art. 44 della l.p. 22 aprile 2014, n. 1 (per "
              "una disposizione transitoria connessa a quest'ultima abrogazione vedi l'art. 56, comma 3 sexies della legge provinciale sulla tutela della salute).")


def test_the_article_that_a_repeal_had_kept_has_its_own_words_in_the_note(monkeypatch):
    # l.p. 10/1993: l.p. 16/2010 repealed the law, and l.p. 1/2014 its article 54 quater
    set_up(monkeypatch)
    key = _TN + "1993-04-01;10"
    law = RI.act_of({**_act([], status="repealed", key=key), "status_note": _10_1993 + _54_QUATER, "date": "1993-04-01", "number": "10"})
    monkeypatch.setattr(RR.R, "IX", {"acts": {key: law}, "by_dn": {}, "by_kyn": {}, "src": {}})
    monkeypatch.setattr(RR, "REG", {"acts": {key: law}, "dn": {("provincia.trento", "1993-04-01", "10"): key}, "yn": {}})
    t = "articolo 54 quater della legge provinciale 1 aprile 1993, n. 10 e articolo 54 della legge provinciale 1 aprile 1993, n. 10"
    ctx = RR.R.Ctx({"key": _TN + "2012-12-12;25", "date": "2012-12-12", "status": "live"}, 0, {"n": "Art. 1", "h": "", "c": [{"n": "1.", "t": t}]}, set())
    refs = RR.R.extract(ctx, 0, t, [])
    said = [RR.R.check({**r, "_t": t}, ctx) for r in (*refs, {**refs[0], "d": None})]
    assert said == [("act-repealed", _54_QUATER), *[("act-repealed", _10_1993 + _54_QUATER)] * 2]
    assert RF.note_regions()[_54_QUATER] == "provincia.trento"


@pytest.mark.parametrize("citing, article, comma, detail, own", [
    # the law that repealed put its transitional rule into another one: l.p. 1/2014 into l.p. 16/2010, art. 56; the index cuts the second note
    ("2010-07-23;16", "Art. 56", "3 sexies.", _54_QUATER, True), ("2010-07-23;16", "Art. 56", "3 septies.", _54_QUATER, False),
    ("2010-07-23;16", "Art. 48", "3 sexies.", _54_QUATER, False),
    ("2010-07-23;16", "Art. 56", "3 septies.", "Articoli abrogati dall'art. 41 della l.p. 22 aprile 2014, n. 1; per una disposizione transitoria connessa "
     "all'abrogazione vedi l'art. 56, comma 3 septies della ", True),
    # two laws repealed l.p. 35/1978 together, and the second has the rule
    ("2010-07-30;17", "Art. 71", "3.", "Legge abrogata dal combinato disposto dell'art. 38 della l.p. 13 dicembre 1999, n. 6 e dell'art. 71, comma 2 della "
     "l.p. 30 luglio 2010, n. 17 (per una disposizione transitoria connessa vedi lo stesso art. 71, comma 3).", True),
    ("1999-12-13;6", "Art. 71", "3.", "Legge abrogata dal combinato disposto dell'art. 38 della l.p. 13 dicembre 1999, n. 6 e dell'art. 71, comma 2 della "
     "l.p. 30 luglio 2010, n. 17 (per una disposizione transitoria connessa vedi lo stesso art. 71, comma 3).", False),
    # another law's article of that number (l.p. 8/1992)
    ("2010-07-23;16", "Art. 13", "1.", "Legge abrogata dall'art. 14 della l.p. 22 aprile 2014, n. 1; per una disposizione transitoria connessa all'abrogazione "
     "vedi l'art. 13, comma 1 della l.p. 30 luglio 2010, n. 17.", False)])
def test_the_place_that_the_note_names_for_the_transitional_rule_is_no_fault(citing, article, comma, detail, own, monkeypatch):
    acts = {_TN + x: types.SimpleNamespace(date=x[:10], title="Disciplina") for x in ("1999-12-13;6", "2010-07-23;16", "2010-07-30;17", "2014-04-22;1")}
    monkeypatch.setattr(RF.F.refs, "IX", {"acts": acts}, raising=False)
    monkeypatch.setattr(RR, "REG", {"in_force": {}, "acts": dict.fromkeys(acts), "dn": {("provincia.trento", x[:10], x[11:]): k for k in acts for x in [k[len(_TN):]]},
                                    "yn": {}, "short": {"legge provinciale sulla tutela della salute": _TN + "2010-07-23;16"}})
    monkeypatch.setattr(RF, "_TN_DECREES", {})
    monkeypatch.setattr(RF, "_TN_TITLES", [])
    monkeypatch.setattr(RF, "OWN_BY_CITING", {})
    monkeypatch.setattr(RF.F, "REPEALER_HOOK", RF.repealer)
    # of l.p. 35/1978 one article is cited: the law as a whole, in any of the two that repealed it by parts, is the own repeal of both
    f = {"citing": _TN + citing, "target": _TN + "1978-09-02;35", "d": (5, 0, 0, 0) if "combinato" in detail else None, "article": article, "comma": comma, "art_e": "a1",
         "comma_e": "c1", "result": "act-repealed", "detail": detail}
    assert RF.own_clause(f) is own
    if "combinato" in detail:
        assert RF.own_clause({**f, "d": None})


def test_a_note_on_what_a_page_leaves_out_is_of_its_region(monkeypatch):
    # l.p. 2/1992: "L'art. 84 della l.p. 1 luglio 2011, n. 9 ha abrogato questa legge ...", and Piemonte has a law of that day and number too
    note = "L'art. 84 della l.p. 1 luglio 2011, n. 9 ha abrogato questa legge eccettuando dall'abrogazione, per\u00f2, gli articoli 38 e 41."
    two = [[1, None, _CHAPTER], [1, None, _ALL_BUT]]
    acts = {_TN + "1992-01-10;2": RI.act_of(_act([_art(38, ["1."])], key=_TN + "1992-01-10;2", gone=[[0, None, note]])),
            _TN + "1990-07-16;21": RI.act_of(_act([_art(1, ["1."])], key=_TN + "1990-07-16;21", gone=two))}
    monkeypatch.setattr(RR, "REG", {"acts": acts})
    seen = RF.note_regions()
    assert seen.get(note) == "provincia.trento"
    assert seen.get(_CHAPTER) == seen.get(_ALL_BUT) == seen.get(_CHAPTER + " (oppure) " + _ALL_BUT) == "provincia.trento"


def test_a_note_with_a_short_title_after_the_repeal_names_the_act(monkeypatch):
    monkeypatch.setattr(RR, "REG", {"short": _SHORT})
    assert RR.names_act("Articolo abrogato dall'art. 119 della legge provinciale sulla scuola.")
    assert not RR.names_act("Articolo aggiunto dall'art. 3 della legge provinciale sulla scuola e poi abrogato.")


def test_a_provinces_legge_regionale_is_a_law_of_trentino_alto_adige(monkeypatch):
    taa, own = "legge.regionale.trentino.alto.adige:1972-04-26;10", "legge.provinciale.provincia.trento:1972-08-12;10"
    monkeypatch.setattr(RR, "REG", {"acts": {taa: None, own: None},
                                    "dn": {("trentino.alto.adige", "1972-04-26", "10"): taa, ("provincia.trento", "1972-08-12", "10"): own},
                                    "yn": {("trentino.alto.adige", "1972", "10"): [taa], ("provincia.trento", "1972", "10"): [own]}})
    ctx = types.SimpleNamespace(key="legge.provinciale.provincia.trento:1983-04-29;12")
    assert RR.act_hook("legge regionale 26 aprile 1972, n. 10, con esclusione", 0, ctx, 0)[0] == taa
    assert RR.act_hook("legge provinciale 12 agosto 1972, n. 10, con esclusione", 0, ctx, 0)[0] == own


def test_the_same_regional_law_is_the_last_one_named():
    law = "legge.regionale.toscana:1999-01-01;3"
    ctx = RR.R.Ctx({"key": "legge.regionale.toscana:2004-12-06;17", "date": "2004-12-06"}, 0, {}, set())
    ctx.texts = [" " * 60, "della medesima legge regionale."]
    assert RR.act_hook("della medesima legge regionale.", 0, ctx, 1)[0] == RR.R.UNRES
    ctx.mentions = [(0, 10, law, "legge.regionale"), (0, 40, "legge:1990-08-07;241", "legge")]
    assert RR.act_hook("della medesima legge regionale.", 0, ctx, 1)[0] == law


def test_an_article_with_two_suffixes_written_apart_has_its_number():
    # l.p. Trento 4/1998, l.r. Toscana 32/2002: "Art. 1 bis 1.10" had no number, and l.r. Sardegna 8/2016 had two
    # articles 14 ter (#47)
    arts = [{**_art(1, ["1."]), "n": n, "d": d} for n, d in (("Art. 36 ter", [36, 3, 0, 0]), ("Art. 36 ter 1", None), ("Art. 1 bis 1.10", None),
                                                             ("Art. 14 ter 2", [14, 3, 0, 0]), ("Articolo 33-bis 1.", None), ("Art. 9", [9, 0, 0, 0]),
                                                             ("25 bis 2", None), ("Art. 6 bis1", None))]
    assert set(RI.act_of(_act(arts)).parts[0][1]) == {(36, 3, 0, 0), (36, 3, 1, 0), (1, 2, 1, 10), (14, 3, 2, 0), (33, 2, 1, 0), (9, 0, 0, 0),
                                                 (25, 2, 2, 0), (6, 2, 1, 0)}


@pytest.mark.parametrize("t, want", [
    ("dall'articolo 36 ter 1 della legge provinciale n. 23 del 1990", ["36 ter.1"]),
    ("dell'articolo 1 bis 1, comma 3, e dell'articolo 1 bis 1.10.", ["1 bis.1", "1 bis.1/10"]),
    ("gli articoli 6, 6 bis, 6 ter, 6 ter 1, 16 e 18 bis 2 della legge", ["6 ter.1", "18 bis.2"]),
    ("all'art. 9-bis 1 della legge; l'articolo 82 undecies 1; b)", ["9-bis.1", "82 undecies.1"]),
    ("ai sensi dell'articolo 35 bis 1. In tali casi; l'art. 416 bis 1 comma 1 c.p.", ["35 bis.1", "416 bis.1"]),
    # commi, the number of a comma after a heading, lists with a comma left out, "1 comma"
    ("all'articolo 84, comma 4 bis 1", []), ("articoli 36 ter, 1 e 2", []), ("Art. 68-bis 1. Il servizio per la promozione", []),
    ("articoli 14, 14 ter, 14 quater 14 quinquies", []), ("artt. 39-39 bis 9 5 1 12 2", []), ("artt. 40, 41 bis 49", []),
    ("dell'art. 5 bis 1° comma", []), ("dell'art. 5 bis 1 comma", []), ("dell'articolo 5 bis 3/2001", []), ("articoli 7, 8, 8 bis 9, 10", []),
    ("artt. 8 bis 5 12 14", []), ("gli articoli 14 ter 7 quinquies e 8", []),
])
def test_a_citation_of_an_article_with_two_suffixes(t, want):
    got = common.join_suffixes(t)
    assert len(got) == len(t)  # the links of the text keep their places
    assert re.findall(r"\d+[ -]\w+\.\d(?:/\d+)?", got) == want


def test_the_regional_reading_finds_an_article_with_two_suffixes(monkeypatch):
    key = "legge.provinciale.provincia.trento:1990-08-06;23"
    monkeypatch.setattr(RR.R, "IX", {"acts": {key: None}, "by_dn": {}, "by_kyn": {}})
    raw = "ai sensi dell'articolo 36 ter 1, comma 2, della legge provinciale n. 23 del 1990"
    s, t = raw.index("legge"), RR.clean(raw)
    ctx = RR.R.Ctx({"key": "legge.provinciale.provincia.trento:2006-06-16;3", "date": "2006-06-16"}, 0, {}, set())
    refs = RR.R.extract(ctx, 0, t, [[s, len(raw), f"={key}||"]])
    assert [(r["key"], tuple(r["d"]), r["comma"]) for r in refs] == [(key, (36, 3, 1, 0), (2, 1))] and len(t) == len(raw)


@pytest.mark.parametrize("raw, cited", [
    ("di cui agli articoli 61.bis, 77, e 78, comma 7", [([61, 2], None), ([77, 0], None)]),  # r.r. Campania 3/2017, art. 54
    ("dell'articolo 23, comma 9.ter", [([23, 0], (9, 3))]),  # l.r. Campania 16/2004, art. 23
    ("ai sensi dell'art. 73, comma 2. bis", [([73, 0], (2, 2))]),
    ("ai sensi dell'articolo 7. Terminato il lavoro", [([7, 0], None)]),
])
def test_a_point_before_the_latin_word_of_a_number(monkeypatch, raw, cited):
    key = "regolamento.regionale.campania:2017-09-28;3"
    monkeypatch.setattr(RR.R, "IX", {"acts": {key: None}, "by_dn": {}, "by_kyn": {}})
    ctx = RR.R.Ctx({"key": key, "date": "2017-09-28"}, 0, {}, set())
    refs = RR.R.extract(ctx, 0, RR.clean(raw), [])
    assert [(list(r["d"][:2]), r["comma"]) for r in refs] == cited and len(RR.clean(raw)) == len(raw)


@pytest.mark.parametrize("status, articles", [("live", [22, 7]), ("", [22, 12, 7])])
def test_words_in_square_brackets_cite_nothing_in_a_law_kept_up_to_date(monkeypatch, status, articles):
    # l.r. Puglia 40/2012, art. 10; a bulletin gives a text as it was made, and strikes nothing
    key = "legge.regionale.puglia:2012-12-12;40"
    monkeypatch.setattr(RR.R, "IX", {"acts": {key: None}, "by_dn": {}, "by_kyn": {}})
    text = "con le risorse di cui all'articolo 22 [o dai proventi di cui all'articolo 12.] e di quelle di cui all'articolo 7"
    ctx = RR.R.Ctx({"key": key, "date": "2012-12-12", "status": status}, 0, {"n": "Art. 10", "h": "", "c": [{"n": "3.", "t": text}]}, set())
    assert [r["d"][0] for r in RR.extract(ctx, 0, RR.clean(text), [])] == articles


_ALL_BUT = "Tranne che per gli articoli 3 e 7 ter questa legge \u00e8 stata abrogata dall'art. 42 della l.p. 21 aprile 2016, n. 4."
_CHAPTER = "Capo abrogato dall'art. 11 della l.p. 9 maggio 2016, n. 5."


@pytest.mark.parametrize("cited, gone, result", [
    # l.p. Trento 21/1990: the page prints articles 3 and 7 ter alone
    ("articolo 3", None, ("ok", "")), ("articolo 7 ter", None, ("ok", "")),
    *((c, None, ("article-repealed", _ALL_BUT)) for c in ("articolo 2", "articolo 3 bis", "articolo 5 bis", "articolo 7", "articolo 7 bis", "articolo 45")),
    # a chapter was repealed between articles 3 and 7 ter
    ("articolo 5", [[3, 8, _CHAPTER]], ("article-repealed", _CHAPTER)), ("articolo 5 bis", [[3, 8, _CHAPTER]], ("article-repealed", _CHAPTER)),
    ("articolo 2", [[3, 8, _CHAPTER]], ("unknown", "annex or unreadable article")),
    *((c, [[3, 8, _CHAPTER]], ("unknown", "annex or unreadable article")) for c in ("articolo 3 bis", "articolo 45")),
])
def test_a_reference_to_an_article_that_a_page_leaves_out(cited, gone, result, monkeypatch):
    set_up(monkeypatch)
    key = "legge.provinciale.provincia.trento:1990-07-16;21"
    law = RI.act_of({**_act([_art(3, ["1."]), _art("7 ter", ["1."])], key=key, gone=gone or [[0, None, _ALL_BUT]]),
                     "date": "1990-07-16", "number": "21"})
    monkeypatch.setattr(RR.R, "IX", {"acts": {key: law}, "by_dn": {}, "by_kyn": {}, "src": {}})
    monkeypatch.setattr(RR, "REG", {"acts": {key: law}, "dn": {("provincia.trento", "1990-07-16", "21"): key}, "yn": {}})
    t = f"ai sensi dell'{cited} della legge provinciale 16 luglio 1990, n. 21"
    ctx = RR.R.Ctx({"key": "legge.provinciale.provincia.trento:2012-12-12;25", "date": "2012-12-12", "status": "live"}, 0, {"n": "Art. 1", "h": "", "c": [{"n": "1.", "t": t}]}, set())
    refs = RR.R.extract(ctx, 0, t, [])
    assert [RR.R.check({**r, "_t": t}, ctx) for r in refs] == [result]


def test_a_number_in_a_repealed_title_is_in_doubt_where_a_page_shows_only_its_heading(monkeypatch):
    # l.r. Toscana 61/2020 put article 5 bis into l.r. 3/1994, four years after the repeal of the title that ends with article 5: the page
    # shows the heading "Titolo abrogato con l.r. 1 marzo 2016, n. 20, art. 3." and not the article
    set_up(monkeypatch)
    key = "legge.regionale.toscana:1994-01-12;3"
    law = RI.act_of(_act([_art(2, ["1."]), _art(6, ["1."])], key=key, gone=[[2, 6, "Titolo abrogato con l.r. 1 marzo 2016, n. 20, art. 3."]]))
    monkeypatch.setattr(RR.R, "IX", {"acts": {key: law}, "by_dn": {}, "by_kyn": {}, "src": {}})
    monkeypatch.setattr(RR, "REG", {"acts": {key: law}, "dn": {("toscana", "1994-01-12", "3"): key}, "yn": {}})
    t = "ai sensi dell'articolo 5 bis della legge regionale 12 gennaio 1994, n. 3, e dell'articolo 5 della legge regionale 12 gennaio 1994, n. 3"
    ctx = RR.R.Ctx({"key": "legge.regionale.toscana:2021-01-01;1", "date": "2021-01-01", "status": "live"}, 0, {"n": "Art. 1", "h": "", "c": [{"n": "1.", "t": t}]}, set())
    assert [RR.R.check({**r, "_t": t}, ctx)[0] for r in RR.R.extract(ctx, 0, t, [])] == ["unknown", "article-repealed"]


@pytest.mark.parametrize("gone, d", [
    # l.p. 23/1993, art. 36: "... dell'articolo 26 della legge provinciale 1 febbraio 1993, n. 3 ...", then "del comma 2 dell'articolo 30": its own
    # article 30, on the agency "di cui alla presente legge", which l.p. 4/1994 repealed. L.p. 3/1993 was repealed but for some articles
    ([[0, None, _ALL_BUT]], (30, 0, 0, 0)), ([[3, None, _CHAPTER]], (30, 0, 0, 0)), ([[3, 8, _CHAPTER]], (5, 2, 0, 0)),
    # l.p. 23/1990, art. 39: "dei soggetti di cui all'articolo 2", its own too; of l.p. 10/2001, which it names, chapter II is gone (articles 2 to 14)
    ([[3, 8, _CHAPTER]], (5, 0, 0, 0))])
def test_a_bare_number_is_not_of_a_named_law_because_its_page_leaves_articles_out(gone, d, monkeypatch):
    key = "legge.provinciale.provincia.trento:1993-02-01;3"
    law = RI.act_of(_act([_art(3, ["1."]), _art("8", ["1."])], key=key, gone=gone))
    monkeypatch.setattr(RR.R, "IX", {"acts": {key: law}})
    ctx = types.SimpleNamespace(key="legge.provinciale.provincia.trento:1993-09-03;23", mentions=[(0, 10, key, "")])
    before = RR.other_has(ctx, {"d": d, "comma": 2})
    RR.choose_part(law, d, None)  # another law cites the article
    assert [before, RR.other_has(ctx, {"d": d, "comma": 2})] == [False, False]


def test_a_bare_number_may_be_of_the_annex_of_a_named_law_with_articles_left_out(monkeypatch):
    key = "legge.provinciale.provincia.trento:1993-02-01;3"
    act = _act([_art(3, ["1."]), _art("8", ["1."])], key=key, gone=[[3, 8, _CHAPTER]])
    law = RI.act_of({**act, "parts": [*act["parts"], {"name": "Statuto", "articles": [_art(5, ["1.", "2."])]}]})
    monkeypatch.setattr(RR.R, "IX", {"acts": {key: law}})
    ctx = types.SimpleNamespace(key="legge.provinciale.provincia.trento:1993-09-03;23", mentions=[(0, 10, key, "")])
    law.parts[1][1][(5, 0, 0, 0)] = (True, *law.parts[1][1][(5, 0, 0, 0)][1:])  # repealed, so that only the wider rule sees it
    assert RR.other_has(ctx, {"d": (5, 0, 0, 0), "comma": (2, 1)}) and not RR.other_has(ctx, {"d": (6, 0, 0, 0), "comma": (2, 1)})


def test_an_act_named_only_in_a_later_comma_is_not_the_one_of_a_bare_number(monkeypatch):
    """L.r. Sardegna 4/2006, art. 5: "delle imposte di cui agli articoli 2 e 3", and four commi later "della legge regionale 24 febbraio
    2006, n. 1"; d.l. 297/2006, art. 6: "Dall'attuazione degli articoli 1, 2, 3 e 4"."""
    key = "legge.regionale.sardegna:2006-02-24;1"
    law = RI.act_of(_act([_art(2, ["1."]), _art(3, ["1."])], key=key))
    law.parts[0][1][(3, 0, 0, 0)] = (True, *law.parts[0][1][(3, 0, 0, 0)][1:])  # repealed there too: only the rule of the Regions sees it
    monkeypatch.setattr(RR.R, "IX", {"acts": {key: law}})
    ctx = types.SimpleNamespace(key="legge.regionale.sardegna:2006-05-11;4", mentions=[(4, 38, key, "legge.regionale.sardegna")])
    for n in (2, 3):
        assert [RR.other_has(ctx, {"d": (n, 0, 0, 0), "ci": ci}) for ci in (0, 3, 4, 5)] == [False, False, True, True]


def test_the_lean_table_of_a_law_holds_the_cited_articles_that_its_page_leaves_out():
    import region_gen_lean as RG
    key = "legge.provinciale.provincia.trento:1990-07-16;21"
    law = RI.act_of(_act([_art(3, ["1."]), _art("7 ter", ["1."])], key=key, gone=[[0, 3, _ALL_BUT], [3, 8, _ALL_BUT], [7, None, _ALL_BUT]]))
    cited = [(5, (45, 0, 0, 0), "article-repealed"), (0, (3, 0, 0, 0), "ok"), (6, (45, 0, 0, 0), "article-repealed")]
    text = RG.G.gen_target(key, law, [{"id": i, "citing": "x", "cpart": 0, "target": key, "part": 0, "d": d, "comma": None, "status": s} for i, d, s in cited])
    row = f"\u27e8{RG.G.lean_desig((45, 0, 0, 0))}, true\u27e9"
    assert text.count(row) == 1 and "9 articles" in text  # 1 to 7, 7 ter and 45
    assert re.findall(r"\u27e8([56]), 0, \u27e845, 0, 0, 0\u27e9, (\d+)\u27e9", text) == [("5", "8"), ("6", "8")]  # the place of the article in the table


def test_the_runs_of_the_regions_leave_out_the_words_in_square_brackets(monkeypatch):
    set_up(monkeypatch)
    monkeypatch.setattr(RR.R, "IX", {"acts": {}, "by_dn": {}, "by_kyn": {}, "src": {}})
    text = "con le risorse di cui all'articolo 22 [o dai proventi di cui all'articolo 12.] e di quelle di cui all'articolo 7"
    act = {"key": "legge.regionale.puglia:2012-12-12;40", "date": "2012-12-12", "status": "live"}
    ctx = RR.R.Ctx(act, 0, {"n": "Art. 10", "h": "", "c": [{"n": "3.", "t": text}]}, set())
    assert [r["d"][0] for r in RR.R.extract(ctx, 0, RR.R.clean(text), [])] == [22, 7]


def test_a_trento_comma_4_bis_1_is_not_comma_4_bis():
    assert RR.comma_of(", comma 4 bis 1.") is None
    assert RR.comma_of(", comma 4 bis, della legge") == (4, 2)
    assert RR.comma_of(", comma 14 e 15") == (14, 1)


def test_comma_01_of_a_regional_law_is_not_comma_1():
    assert RR.comma_of(", comma 01, della legge") == (0, 1)
    # the words and the link of a reference: comma 01 and comma 1 are two (#11)
    for words in ("al comma 01 dell'articolo 5", "al 01 comma dell'articolo 5", "al comma 0.1 dell'articolo 5"):
        assert RR.said_commas(words, 0, len(words)) == {(0, 1)}, words
    for words, link, kept in (("al comma 01 dell'articolo 5", (0, 1), (0, 1)), ("al comma 01 dell'articolo 5", (1, 1), None),
                              ("al comma 1 dell'articolo 5", (0, 1), None), ("al comma 1 dell'articolo 5", (1, 1), (1, 1)),
                              ("al comma 01 bis dell'articolo 5", (1, 1), None)):
        assert RR.tag_comma(words, 0, len(words), link) == kept, (words, link)
    assert RR.frag_of("art30-com01") == "art_30-com01"


def test_an_article_of_trento_that_repeals_is_not_a_repealed_one():
    # l.p. 20/2012, art. 36: the site prints "omissis" and a note that says what the article did (#46)
    from regions import trento
    omitted = lambda *notes: {"n": "Art. 36", "d": [36, 0, 0, 0], "h": "omissis", "c": [], "notes": list(notes)}
    def settled(art):
        trento.settle(art)
        return art.get("x", False), art.get("omissis", False), art.get("note")
    repeals = "Articolo abrogativo dell'art. 52 della l.p. 28 marzo 2009, n. 2."
    assert settled(omitted(repeals)) == (False, True, None)
    assert settled(omitted("Articoli modificativi degli articoli 18 e 19, abrogativi dell'art. 52 della l.p. 21 marzo 1977, n. 13.")) == (False, True, None)
    repealed = "Articolo abrogato dall'art. 9 della l.p. 7 agosto 2006, n. 5."
    assert settled(omitted(repealed)) == (True, False, repealed)
    assert settled(omitted(repeals, repealed)) == (True, False, repealed)  # it repealed another, and was then repealed
    # the article's text is not even marked as omitted
    assert settled(dict(omitted(repeals), h="Abrogazioni")) == (False, True, None)
    assert settled(dict(omitted(repealed), h="Abrogazioni")) == (True, False, repealed)
    # and a comma
    def comma(note):
        art = {"n": "Art. 7", "d": [7, 0, 0, 0], "h": "Norme finali", "c": [{"n": "1.", "t": "Resta fermo."}, {"n": "2.", "t": "omissis"}], "notes": [note]}
        trento.settle(art)
        return art["c"][1].get("x", False), art["c"][1].get("omissis", False)
    assert comma("Comma 2 abrogativo dell'art. 4 della l.p. 3 aprile 1997, n. 7.") == (False, True)
    assert comma("Comma 2 abrogato dall'art. 4 della l.p. 3 aprile 1997, n. 7.") == (True, False)


def test_what_a_note_of_trento_says_was_repealed():
    # l.p. 7/1979, art. 81 bis: "Articolo aggiunto dall'art. 19 ... e abrogato dall'art. 39 ..." was read as in force (#62)
    from regions import trento
    whole = ["Articolo aggiunto dall'art. 19 della l.p. 30 dicembre 2014, n. 14 e abrogato dall'art. 39 della l.p. 9 dicembre 2015, n. 18.",
             "Allegato abrogato dall'art. 28 della l.p. 29 dicembre 2017, n. 17.", "Tabella abrogata dall’art. 13 della legge provinciale sulle fonti rinnovabili 2022.",
             "Articolo aggiunto dall'art. 48 della l.p. 28 marzo 2009, n. 2 (che ha trascurato d'intestare l'articolo; qui s'è corretto) e abrogato dall'art. 84 della l.p. 1 luglio 2011, n. 9.",
             "Articolo aggiunto dall'art. 2 della l.p. 26 settembre 2014, n. 8, così modificato dall'art. 4 della l.p. 30 dicembre 2015, n. 21, in base al quale è stato successivamente abrogato.",
             "L'intestazione dell'articolo era stata modificata dall'art. 1 del d.p.p. 28 ottobre 2003, n. 35-156/Leg; successivamente l’articolo è stato abrogato dall’art. 51 della l.p. 4 agosto 2022, n. 10.",
             "Tranne che per l'art. 5 questa legge è stata abrogata dall'art. 84 e allegato A, n. 58 della l.p. 27 dicembre 2010, n. 27.",
             "Gli articoli da 1 a 3 e da 5 a 8 sono stati abrogati dall'art. 25, comma 1 della legge sulla promozione turistica provinciale 2020.",
             "Articolo abrogato ora dall'art. 9 della l.p. 7 novembre 2005, n. 15.", "Quest'articolo è stato, successivamente, abrogato dall'art. 9 della l.p. 7 novembre 2005, n. 15."]
    others = ["Articolo modificativo dell'art. 10 della l.p. 20 novembre 1987, n. 28, abrogato ora dall'art. 44 della l.p. 10 gennaio 1992, n. 2.",
              "Il comma 1 modifica l'art. 3 della l.p. 18 giugno 1990, n. 16; il comma 2 è stato abrogato dall'art. 12 della l.p. 7 novembre 2005, n. 15.",
              "Il comma 1 di quest'articolo è stato abrogato dall'art. 38 della l.p. 13 dicembre 1999, n. 6; il comma 2 modifica l'art. 39 della l.p. 15 marzo 1993, n. 8.",
              "Articolo modificato dall’art. 25 della l.p. 13 marzo 2024, n. 3, che ne ha abrogato la lettera b) del comma 4.",
              "Le lettere b) e c) del comma 1 di quest'articolo sono state abrogate dall'art. 2 della l.p. 23 novembre 2004, n. 9.",
              "Il comma 4 modifica l'art. 8 bis della l.p. 9 aprile 1973, n. 13 (il testo è riportato in quest'ultimo articolo); gli altri commi sono stati abrogati dall'art. 8 della l.p. 15 maggio 2013, n. 9.",
              "Il primo comma di quest'articolo è stato abrogato dall'art. 8 della l.p. 15 maggio 2013, n. 9.",
              "ll comma 3 di quest'articolo è stato abrogato dall'art. 8 della l.p. 15 maggio 2013, n. 9.",
              "I restanti commi di quest'articolo sono stati abrogati dall'art. 8 della l.p. 15 maggio 2013, n. 9.",
              "Articolo già modificato dal d.p.p. 28 marzo 2014, n. 4-6/Leg - che ne aveva abrogato il comma 10 - e così sostituito dall'art. 3 del d.p.p. 1 agosto 2019, n. 5-19/Leg.",
              "Articolo così sostituito dall'art. 2 della l.p. 26 settembre 2014, n. 8, abrogata dall'art. 9 della l.p. 7 novembre 2005, n. 15."]
    for note in whole + others:
        art = {"n": "Art. 36", "d": [36, 0, 0, 0], "h": "omissis", "c": [], "notes": [note]}
        trento.settle(art)
        assert (art.get("x", False), art.get("omissis", False)) == (note in whole, note in others), note
    # d.p.p. 4-17/Leg of 2020, art. 1
    art = {"n": "Art. 1", "d": [1, 0, 0, 0], "h": "Misure", "c": [{"n": "3.", "t": "omissis"}, {"n": "4.", "t": "omissis"}, {"n": "6.", "t": "Resta fermo."}],
           "notes": ["Articolo così modificato dall'art. 18 della l.p. 23 aprile 2021, n. 6 (che ne ha abrogato i commi 4, 5 e 7 dal 3 maggio)."]}
    trento.settle(art)
    assert [(c.get("x", False), c.get("omissis", False)) for c in art["c"]] == [(False, True), (True, False), (False, False)]
    # l.p. 9/2000, art. 26, comma 7 bis, and two commi a note does not name
    for n, note, gone in [("7 bis.", "Il comma 7 bis è stato aggiunto dall'art. 47 della l.p. 27 dicembre 2011, n. 18 e abrogato dall'art. 13 della l.p. 22 luglio 2015, n. 13.", True),
                          ("7.", "Il comma 7 bis è stato aggiunto dall'art. 47 della l.p. 27 dicembre 2011, n. 18 e abrogato dall'art. 13 della l.p. 22 luglio 2015, n. 13.", False),
                          ("5.", "Articolo così modificato dall'art. 18 della l.p. 23 aprile 2021, n. 6 (che ne ha abrogato il comma 5 sexies).", False)]:
        art = {"n": "Art. 26", "d": [26, 0, 0, 0], "h": "Sanzioni", "c": [{"n": "1.", "t": "Resta fermo."}, {"n": n, "t": "omissis"}], "notes": [note]}
        trento.settle(art)
        assert art["c"][1].get("x", False) == gone, (n, note)


def test_the_repeal_of_a_long_note_is_not_the_effects_it_kept():
    # l.r. Liguria 28/1976: the note was cut from "abrogativi" on, and with it the law that repealed (#46)
    tail = " Si veda infine l'articolo 2 della legge regionale 1 luglio 2024, n. 9, fermi restando gli effetti abrogativi già prodotti in precedenza."
    once = "Abrogata, salvo norma transitoria, dall'art. 88 della L.R. 4 settembre 1997, n. 36."
    assert RI.repeal_part(once + tail) == once + tail
    twice = "Abrogata, salvo norma transitoria, dalla legge regionale 4 settembre 1997, n. 36 e successivamente "
    again = "abrogata, salvo norma transitoria, dalla legge regionale 2 aprile 2015, n. 11."
    assert RI.repeal_part(twice + again + tail) == twice + again + tail  # a law goes once: the second repeal hides no first (#66)
    reworded = "Articolo prima sostituito con l.r. 6 agosto 2001, n. 38, art. 2, poi modificato con l.r. 3 marzo 2010, n. 28, art. 5, ed ora "
    assert RI.repeal_part(reworded + again + tail)[30:] == again + tail  # from the repeal, with thirty characters before it


def test_a_long_note_whose_subject_is_the_act_that_repealed_is_kept_from_that_act_on():
    # l.p. Trento 6/1999: "... favore dell'economia 2023 ha abrogato questa legge" was left
    note = ("L'art. 33 della legge provinciale sugli interventi a favore dell'economia 2023 ha abrogato questa legge eccettuando dall'abrogazione, per\u00f2, gli "
            "articoli 11 ter, 15 bis, 23, 23 bis, 23 ter, 33, 34, 34 ter 1, 38 bis e 41; vedi per\u00f2, per una disposizione transitoria connessa all\u2019abrogazione, "
            "l\u2019art. 31, comma 2 della legge provinciale sugli interventi a favore dell'economia 2023.")
    assert RI.repeal_part(note) == note
    before = "Legge cos\u00ec modificata dall'art. 2 della l.p. 7 aprile 2011, n. 7. "
    assert RI.repeal_part(before + note) == note
    # l.p. Trento 6/1989: what the note says next is on single articles of the law
    note = ("L'art. 119 e allegato A, lettera b) della l.p. 7 agosto 2006, n. 5 hanno abrogato questa legge, fatta eccezione per gli articoli 2 ter, 2 quater e "
            "2 quinquies, aggiunti dagli articoli 2, 3 e 4 della l.p. 15 marzo 2005, n. 5. Successivamente l'art. 2 ter \u00e8 stato abrogato dall'art. 8 del "
            "d.p.p. 28 dicembre 2006, n. 27-80/Leg")
    assert RI.repeal_part(note) == note
    # l.r. Puglia 29/2003 and a chapter of l.p. Trento 1/2008: the note has already told of the repeal in other words
    note = ("Il presente provvedimento \u00e8 stato abrogato dall\u2019art. 27, comma 1, lettera e), L.R. 5 febbraio 2013, n. 4. Vedi anche la l.r. 4/2013 \u201cTesto "
            "unico delle disposizioni legislative in materia di demanio armentizio e beni della soppressa Opera nazionale combattenti\u201d che con l\u2019art. 27, "
            "c.1, lett. e) ha abrogato la presente legge Il presente provvedimento \u00e8 stato abrogato dalla l.r. n. 4/2013,art. 27, comma 1, lettera e)")
    assert RI.repeal_part(note).endswith("resente provvedimento \u00e8 stato abrogato dalla l.r. n. 4/2013,art. 27, comma 1, lettera e)")
    assert len(RI.repeal_part(note)) < 160
    note = ("Articoli abrogati dall'art. 124 della legge provinciale per il governo del territorio 2015. L'art. 124 della legge provinciale per il governo del "
            "territorio 2015 ha abrogato questa legge eccettuando dall'abrogazione, per\u00f2, gli articoli 57, da 81 a 91")
    assert RI.repeal_part(note) == note


def test_a_long_note_on_an_annulment_is_kept_from_the_ruling_on():
    # l.r. Puglia 4/2010 art. 26 and l.r. Lazio 1/1986 art. 8: the words kept told of a suspension, and of what came before
    before = ("Il comma 1 dell’art. 1 della l.r. 12/2010 così come sostituito dalla l.r.19/2010, art. 9, c. 1 , lett. a) ha disposto la sospensione degli "
              "effetti del presente articolo, fino all’emanazione della sentenza da parte della Corte costituzionale. ")
    ruling = "La Corte Costituzionale con sentenza n. 68/2011 ha dichiarato l’illegittimità costituzionale del presente articolo."
    assert RI.repeal_part(before + ruling) == ruling
    before = ("L'articolo, già sostituito dall'art. 1 della l.r. 57/1996 e poi modificato dall'art. 27, comma 2, della l.r. 6/1999, è stato poi sostituito "
              "dall'articolo 8 della legge regionale 27 gennaio 2005, n. 6 ")
    ruling = "Articolo dichiarato costituzionalmente illegittimo con sentenza della Corte Costituzionale del 31 maggio 2018, n. 113 pubblicata nella Gazzetta ufficiale"
    assert RI.repeal_part(before + ruling) == ruling
    # a repeal that the note also tells of comes first, and a short note stays whole
    gone = "Articolo abrogato dall'art. 3 della legge regionale 2 aprile 2015, n. 11."
    assert RI.repeal_part(before + ruling + ". " + gone).endswith(gone) and len(RI.repeal_part(before + ruling + ". " + gone)) < 110
    assert RI.repeal_part("Così sostituito. " + ruling[:90]) == "Così sostituito. " + ruling[:90]


def test_the_first_numbered_item_of_a_list_is_of_the_act_the_list_hangs_on(monkeypatch):
    # "disposizioni della l.r. ...: 1) articolo 8; 2) articolo 9;" (#48)
    law = "legge:1990-01-10;5"
    monkeypatch.setattr(RF.F.refs, "IX", {"acts": {law: None}, "by_dn": {}, "by_kyn": {}}, raising=False)
    ctx = RF.F.refs.Ctx({"key": "legge.regionale.toscana:2000-02-02;7", "date": "2000-02-02"}, 0, {}, set())
    t = "Sono abrogate le seguenti disposizioni della legge 10 gennaio 1990, n. 5:\n1) articolo 8;\n2) articolo 9;"
    assert [RR.lead_in(t, t.index(a), [], ctx, 0)[0] for a in ("articolo 8", "articolo 9")] == [law, law]
    assert RR.lead_in("Sono abrogate le seguenti disposizioni:\n1) articolo 8;", 43, [], ctx, 0) is None
    # the title of the law names another: l.r. Toscana 74/2004, art. 14
    t = t.replace("n. 5:", "n. 5(Disciplina delle spese: attuazione della legge 3 marzo 1995, n. 30):")
    assert [RR.lead_in(t, t.index(a), [], ctx, 0)[0] for a in ("articolo 8", "articolo 9")] == [law, law]


def test_a_row_of_a_table_names_its_law_by_the_number_before_the_article(monkeypatch):
    # l.r. Lazio 22/2026, "Legge reg. / ... / 17/2024, art. 24 – ..."; l.r. Lazio 9/2005, "27/98 Art. 38 - ..." (#53)
    lazio = "legge.regionale.lazio:"
    monkeypatch.setattr(RR, "REG", {"dn": {}, "yn": {("lazio", "2024", "17"): [lazio + "2024-08-07;17"], ("lazio", "1998", "27"): [lazio + "1998-07-09;27"]}})
    ctx = RF.F.refs.Ctx({"key": lazio + "2026-09-30;22", "date": "2026-09-30"}, 0, {}, set())

    def of(texts, ci, words):
        ctx.texts = texts
        got = RR.lead_in(texts[ci], texts[ci].index(words), [], ctx, ci)
        return got and (got[0], got[1][0])
    row, own = "17/2024, art. 24 – Disposizioni relative al compendio immobiliare", (lazio + "2024-08-07;17", "lead-in")
    assert of(["Missione", "Legge reg.", "2026", row], 3, "art. 24") == own  # each cell a comma of its own
    assert of(["variazioni:\nTit.\nLegge regionale\n2025\n1\n" + row + "\n+ € 300.000,00"], 0, "art. 24") == own
    old = ["LR\nCAP.\n2005\n27/98 Art. 38 - Rifiuti solidi urbani\nE32501\n500", "Art. 39 - Discariche dimesse\nE32504",
           "30/98 Trasporti", "Art. 40 - Taxi", "88/80-47/84 Art. 18 – Acque reflue", "ai sensi dell'art. 7 il fondo"]
    law = (lazio + "1998-07-09;27", "lead-in")
    assert of(old, 0, "Art. 38") == of(old, 1, "Art. 39") == law  # the row under it is of the same law
    assert of(old, 3, "Art. 40") == (RF.F.refs.OUTSIDE, "lead-in")  # a law the index does not hold
    assert of(old, 4, "Art. 18") == (RF.F.refs.UNRES, "act-before")  # two laws
    assert of(old, 5, "art. 7") is None  # a sentence: the law's own article
    # no title says the numbers are of regional laws: the act is another, and it is not known which
    assert of([row], 0, "art. 24") == (RF.F.refs.UNRES, "act-before")
    assert of(["Legge reg.", "Art. 2 - Disposizioni finali"], 1, "Art. 2") is None  # no row above
