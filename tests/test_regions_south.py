"""Offline tests for the regional converters of Basilicata, Calabria, Sicilia, Sardegna.

Each test feeds a small piece shaped like the real source (taken from pages
fetched on 10/12/2026) to the parser; no network.
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "regions"))

import southcommon as sc  # noqa: E402


def test_desig_of_article_labels():
    assert sc.desig_of("Art. 16 bis") == [16, 2, 0, 0]
    assert sc.desig_of("Articolo 3-ter") == [3, 3, 0, 0]
    assert sc.desig_of("ARTICOLO 12") == [12, 0, 0, 0]
    assert sc.desig_of("Articolo unico") == [1, 0, 0, 0]


def test_numbered_commi_with_points_and_repeal():
    paras = ["1. La Regione promuove:", "a) la tutela;", "b) lo sviluppo.", "2. (abrogato)", "2 bis. Testo nuovo."]
    c = sc.split_commi(paras, "art_1")
    assert [x["n"] for x in c] == ["1.", "2.", "2 bis."]
    assert c[0]["t"] == "La Regione promuove:\na) la tutela;\nb) lo sviluppo."
    assert c[1].get("x") is True and not c[2].get("x")


def test_quoted_comma_stays_in_the_amending_comma():
    paras = ["1. Dopo il comma 3 sono inseriti i seguenti:", "“3-bis. Primo.", "3-ter. Secondo.”.", "2. Altro."]
    c = sc.split_commi(paras, "art_1")
    assert [x["n"] for x in c] == ["1.", "2."]
    assert "3-ter. Secondo." in c[0]["t"]


def test_a_quotation_never_closed_does_not_hide_the_next_commi():
    # l.r. Calabria 8/2010, art. 14: a mark too few in comma 1, and commi 2 to 7 were in it (#39)
    c = sc.split_commi(["1. I giovani del Programma Stages\" di cui alla legge.", "2. Il Consiglio provvede.", "3. La Regione indice."], "art_14")
    assert [x["n"] for x in c] == ["1.", "2.", "3."]
    paras = ["1. Primo.", "2. Il comma 3 è sostituito dal seguente:", "“3. La Giunta “regionale” provvede.", "5. Un numero della legge modificata.",
             "3. Terzo:", "1) un punto;", "4. Quarto: “4 bis. Citato.", "5. Citato.”", "5. Quinto."]
    c = sc.split_commi(paras, "art_1")
    assert [x["n"] for x in c] == ["1.", "2.", "3.", "4.", "5."]
    assert c[1]["t"].endswith("5. Un numero della legge modificata.") and c[2]["t"] == "Terzo:\n1) un punto;"
    # closed by a mark too many of a later comma: the next number outside skips one
    c = sc.split_commi(["1. È inserito: «2. Citato.", "2. Secondo.", "3. Terzo.»", "4. Quarto."], "art_1")
    assert [x["n"] for x in c] == ["1.", "2.", "3.", "4."]
    # a quotation closed where it should be is one text
    c = sc.split_commi(["1. È inserito: «1. Citato.", "2. Citato.»", "2. Secondo.", "3. È inserito: «3. Citato.", "4. Citato.»"], "art_1")
    assert [x["n"] for x in c] == ["1.", "2.", "3."]


def test_the_commi_of_a_quoted_article_with_straight_marks():
    # l.r. Calabria 34/2010, art. 34: the article quoted in comma 1 has commi 1 to 8, with names in the same marks (#39)
    c = sc.split_commi(["1. L'articolo 7 è sostituito dal seguente: \"1. La gestione è affidata all'associazione \"Amici della Terra\" riconosciuta.",
                        "2. L'Ente predispone lo Statuto.", "8. Il Programma è trasmesso al Dipartimento \"Politiche dell'Ambiente\", con le risorse.\"",
                        "9. Dopo l'articolo 7 è inserito il seguente: \"Per quanto non previsto.\"",
                        "10. Il comma 4 è sostituito dal seguente: \"Il bilancio.\""], "art_34")
    assert [x["n"] for x in c] == ["1.", "9.", "10."]


def test_quoted_commi_that_do_not_go_on_from_the_quoted_ones():
    # l.r. Sardegna 8/2025, art. 13: comma 1 of the second quoted article has no number, and "2." comes after "3."
    c = sc.split_commi(["1. Dopo l'articolo 37 sono inseriti i seguenti articoli:", "\"Art. 37 bis (Centro)", "2. Il centro è istituito.", "3. Il direttore è nominato.",
                        "Art. 37 ter (Dipartimento)", "2. Il dipartimento opera.", "3. Il direttore è scelto.\"."], "art_13")
    assert [x["n"] for x in c] == ["1."]
    # l.r. Basilicata 8/2001, art. 12: the clause names the commi it quotes; not so for one that names others
    text = ["1. Primo.", "2. Secondo.", "3. I commi 1 e 4 dell'art. 3 sono così modificati:", "\"1. La Commissione.", "4. Le funzioni di segretario.\"."]
    assert [x["n"] for x in sc.split_commi(text, "art_12")] == ["1.", "2.", "3."]
    text[2] = "3. I commi 1 e 2 dell'art. 3 sono così modificati:"
    assert [x["n"] for x in sc.split_commi(text, "art_12")] == ["1.", "2.", "3.", "4."]


def test_unnumbered_paragraphs_are_commi():
    paras = ["Primo comma senza numero.", "Secondo comma:", "a) lettera;", "Terzo."]
    c = sc.split_commi(paras, "art_2")
    assert len(c) == 3 and all(x["n"] == "" for x in c)
    assert c[1]["t"] == "Secondo comma:\na) lettera;"


def test_it_date():
    assert sc.it_date("Legge regionale 1° aprile 2026, n. 11") == "2026-04-01"
    assert sc.it_date("BURC n. 7 del 16 aprile 2002") == "2002-04-16"


SARDEGNA = """<?xml version="1.0" encoding="UTF-8"?><html><head><style>x{}</style></head><body>
<akomaNtoso xmlns="http://docs.oasis-open.org/legaldocml/ns/akn/3.0" xmlns:leos="urn:eu:europa:ec:leos" id="x">
<bill name="DEC"><preface id="p"><longTitle id="lt"><aknP id="ltp"><docDate date="1989-12-22" id="d">22 dicembre 1989</docDate>
<docNumber id="n">45</docNumber><docPurpose id="t">Norme per l'uso e la tutela del territorio regionale</docPurpose></aknP></longTitle></preface>
<preamble id="pr"><citations id="cs"><citation id="c1"><aknP id="c1p">Pubblicata nel Bollettino Ufficiale della Regione autonoma della Sardegna (BURAS) 22 dicembre 1989, n. 48</aknP></citation></citations></preamble>
<aknBody id="b"><article id="a1"><num id="a1n" leos:editable="false">Art. 2</num><heading id="a1h">Soggetti</heading>
<paragraph id="p1"><content id="p1c"><aknP id="p1a">1. I soggetti sono:</aknP></content></paragraph>
<paragraph id="p2"><content id="p2c"><aknP id="p2a">a) la Regione;</aknP></content></paragraph>
<paragraph class="lr-abrogato" id="p3"><content id="p3c"><aknP id="p3a">[b) le Province;] <a href="#endNote_x" class="lr-notelink"><authorialNote id="n1" marker="1"><aknP id="n1p">Lettera abrogata dall'art. 75, legge regionale 4 febbraio 2016, n. 2.</aknP></authorialNote></a></aknP></content></paragraph>
<paragraph id="p4"><content id="p4c"><aknP id="p4a">2. Vedi l'<a href="https://leggiregionali.regione.sardegna.it/legge/23/1985">legge regionale 11 ottobre 1985, n. 23</a>.</aknP></content></paragraph>
<span id="t" class="leos-authnote-table leos-authnote-table-article"><hr size="2"/><span class="leos-authnote">1 Lettera abrogata</span></span>
</article>
<article class="portrait lr-abrogato" id="a2"><num id="a2n">Art. 3</num><paragraph id="q1"><content id="q1c"><aknP id="q1a">[1. Testo abrogato.] <a href="#e" class="lr-notelink"><authorialNote id="n2" marker="2"><aknP id="n2p">Articolo abrogato dall'art. 1, legge regionale 1 gennaio 2000, n. 1.</aknP></authorialNote></a></aknP></content></paragraph></article>
</aknBody></bill></akomaNtoso></body></html>"""


def test_sardegna_rendering(tmp_path):
    import sardegna
    p = tmp_path / "r.html"
    p.write_text(SARDEGNA, encoding="utf-8")
    meta, parts = sardegna.parse_rendering(str(p))
    assert meta["date"] == "1989-12-22" and meta["number"] == "45" and meta["pub"] == "1989-12-22"
    a, b = parts[0]["articles"]
    assert a["n"] == "Art. 2" and a["h"] == "Soggetti" and not a.get("x")
    assert [c["n"] for c in a["c"]] == ["1.", "2."]
    assert a["c"][0]["t"] == "I soggetti sono:\na) la Regione;\n[b) le Province;]"
    assert "Lettera abrogata" not in a["c"][0]["t"]
    t = a["c"][1]["t"]
    (s, e, href), = a["c"][1]["r"]
    assert t[s:e] == "legge regionale 11 ottobre 1985, n. 23" and href.endswith("/legge/23/1985")
    assert b["x"] and b["notes"][0].startswith("Articolo abrogato") and b["c"][0]["x"]
    assert b["c"][0]["notes"] == b["notes"]
    assert any(n.startswith("Lettera abrogata") for n in a["c"][0]["notes"])
    assert "notes" not in a


BASILICATA = """<span id="MainContent_LblLegge"><div><p class=MsoNormal>Legge Regionale 16 luglio 1994, n. 30</p>
<p class=MsoNormal>DISCIPLINA DELLE MOSTRE</p><p>Bollettino Ufficiale n. 34 del 21 luglio 1994</p>
<p class=MsoNormal>Art. 1<a style='mso-footnote-id:ftn1' href="#_ftn1" name="_ftnref1"><sup>[1]</sup></a></p>
<p>Finalità</p>
<p>1. La Regione
disciplina le mostre.</p>
<p><![if !supportLists]><span style='mso-list:Ignore'>a)</span><![endif]> le fiere;</p>
<p>2. Abrogato.</p>
<p>Art. 2</p><p>Abrogato.</p>
<div style='mso-element:footnote-list'><div style='mso-element:footnote' id=ftn1>
<p><a href="#_ftnref1" name="_ftn1">[1]</a> Articolo sostituito dall'art. 1 della L.R. 3 marzo 2000, n. 10.</p></div></div>
</div></span>"""


def test_basilicata_word_page(tmp_path):
    import basilicata
    p = tmp_path / "b.html"
    p.write_text(BASILICATA, encoding="utf-8")
    head, arts, notes, gone, law_notes = basilicata.parse_page(str(p))
    assert "Legge Regionale 16 luglio 1994, n. 30" in head
    assert notes == {"1": "Articolo sostituito dall'art. 1 della L.R. 3 marzo 2000, n. 10."}
    a1, a2 = arts
    assert a1["h"] == "Finalità" and a1["notes"] == [notes["1"]]
    assert a1["c"][0]["t"] == "La Regione disciplina le mostre.\na) le fiere;"
    assert a1["c"][1].get("x") and not a1.get("x")
    assert a2["x"]


BASILICATA_NOTES = """<span id="MainContent_LblLegge"><h2>Legge Regionale 2 settembre 1991, n. 16 </h2>
<h3>DETERMINAZIONE ADDIZIONALE (1)</h3><p>Bollettino Ufficiale n. 35 del 6 settembre 1991 </p>
<h4>Art. 1 (2)</h4><p>1. In attuazione del D.Lgs. 2 febbraio 2007, n. 26, la misura (3) delle aliquote.</p>
<p>[2. Comma abrogato.]</p>
<h4>_______________</h4><h4>NOTE</h4>
<p>(1) Le disposizioni della presente legge sono state sostituite.<br><br>(2) Articolo così sostituito
dall'art. 2, L.R. 21 dicembre 2012, n. 35.<br><br>(3) Parole aggiunte dall'art. 1, L.R. 1/2013.</p>
Elenco Allegati <table><tr><td>208 66 3 ALLEGATO</td></tr></table><div"""


def test_basilicata_day_of_the_bulletin():
    import basilicata
    day = {line: basilicata.bulletin_day(["Legge Regionale 11 luglio 2014, n. 14", "NORME", line, "Art. 1"]) for line in (
        "Bollettino Ufficiale n. 45 del 16 novembre 2014", "B.U. Regione Basilicata n.19 del 16 aprile 1996", "(B.U. 31 gennaio 2002, n. 7)",
        "B. U. - N.31 del 01 maggio 2003", "Bolettino Ufficiale n. 56 del 22 dicembre 1994", "Bollettino Ufficiale n. 25 del 14/07/2014",
        "Bollettino Ufficiale n. 80 (Speciale) del 17settembre 2020", "TESTO AGGIORNATO E COORDINATO CON: L.R. 12 marzo 1986, n. 6")}
    assert list(day.values()) == ["2014-11-16", "1996-04-16", "2002-01-31", "2003-05-01", "1994-12-22", "2014-07-14", "2020-09-17", ""]


def test_basilicata_plain_notes(tmp_path):
    import basilicata
    p = tmp_path / "b2.html"
    p.write_text(BASILICATA_NOTES, encoding="utf-8")
    head, arts, notes, gone, law_notes = basilicata.parse_page(str(p))
    assert law_notes == ["Le disposizioni della presente legge sono state sostituite."]
    a1, = arts
    assert a1["n"] == "Art. 1" and a1["notes"] == ["Articolo così sostituito dall'art. 2, L.R. 21 dicembre 2012, n. 35."]
    assert a1["c"][0]["t"] == "In attuazione del D.Lgs. 2 febbraio 2007, n. 26, la misura delle aliquote."
    assert a1["c"][0]["notes"] == ["Parole aggiunte dall'art. 1, L.R. 1/2013."]
    assert a1["c"][1]["x"] and "ALLEGATO" not in a1["c"][-1]["t"]


def test_calabria_body_and_footnotes():
    import calabria
    M = calabria.MARK
    text = "\n".join([
        "Legge regionale 16 aprile 2002, n. 19",
        "(Testo coordinato con le modifiche di cui alle seguenti leggi regionali: 22 maggio 2002, n. 23)",
        "Art. 1",
        "(Oggetto della legge)",
        f"1. La presente legge disciplina la pianificazione{M}2 del",
        "territorio.",
        "2",
        "2 bis. (abrogato)",
        "Art. 2",
        "(abrogato)",
        f"CAPO II (abrogato){M}3",
        "TITOLO III",
        "Disposizioni finali",
        "Art. 9",
        "1. Entrata in vigore.",
    ])
    notes = {"2": "Comma così modificato dall'art. 1, l.r. 14/2006.",
             "3": "Capo abrogato dall'art. 4, l.r. 1 marzo 2010, n. 8."}
    head, arts, gone = calabria.parse_body(text, notes)
    a1, a2, a9 = arts
    assert a1["h"] == "Oggetto della legge"
    assert a1["c"][0]["t"] == "La presente legge disciplina la pianificazione del territorio."
    assert a1["c"][0]["notes"] == [notes["2"]] and "notes" not in a1
    assert a1["c"][1]["n"] == "2 bis." and a1["c"][1]["x"]
    assert a2["x"] and not a2["c"]
    assert a9["c"][0]["t"] == "Entrata in vigore."
    assert gone == [["Art. 2", "Art. 9", notes["3"]]]


def test_repealed_division_with_articles():
    arts = [sc.article("a1", "Art. 1", "", []), sc.article("a2", "Art. 2", "", []), sc.article("a3", "Art. 3", "", [])]
    blocks = [{"after": 0, "lines": ["TITOLO II \ue0001\ue001", "Norme varie"]},
              {"after": 1, "lines": ["TITOLO III", "Norme finali"]}]
    gone = sc.gone_entries(blocks, arts, {"1": "Il titolo II è stato abrogato dall'art. 9, L.R. 27/1996."})
    assert gone == [] and arts[1]["x"] and not arts[0].get("x") and not arts[2].get("x")
    assert arts[1]["notes"] == ["Il titolo II è stato abrogato dall'art. 9, L.R. 27/1996."]


def test_unique_comma_ids():
    a = sc.article("art_1", "Art. 1", "", [sc.comma("1.", "x", "a"), sc.comma("2.", "x", "b"), sc.comma("3.", "", "c")])
    assert [c["e"] for c in a["c"]] == ["x", "x_2", "art_1__com_3"]


SICILIA = """<html><body>
<p><font>(X Legislatura)</font></p><p><center><b>Legge Regionale n. 10 del 30 04 1991</b></center></p><p>-°-</p>
<p>Disposizioni per i procedimenti amministrativi.</p>
<p><center>(Gazzetta Ufficiale Regione Siciliana 04 05 1991 n. 22)</center></p>
<p>Titolo I.</p><p>ARTICOLO 1</p><p>1. L'attivit&agrave; amministrativa persegue i fini</p>
<p>determinati dalla legge.</p><p>2. La pubblica amministrazione non pu&ograve; aggravare il procedimento.</p>
<p>TITOLO II</p><p>Disposizioni finali</p>
<p>ARTICOLO 2</p><p>Primo comma.</p><p>Secondo comma.</p>
</body></html>"""


def test_sicilia_whole_act(tmp_path):
    import sicilia
    p = tmp_path / "L_1991_010.htm"
    p.write_bytes(SICILIA.encode("cp1252"))
    head, arts, gone = sicilia.parse_file(str(p))
    assert any("Legge Regionale n. 10 del 30 04 1991" in h for h in head)
    a1, a2 = arts
    assert [c["n"] for c in a1["c"]] == ["1.", "2."]
    assert a1["c"][0]["t"] == "L'attività amministrativa persegue i fini determinati dalla legge."
    assert [c["t"] for c in a2["c"]] == ["Primo comma.", "Secondo comma."]
    assert gone == []


SICILIA_PIECES = """<html><body><p>Legge Regionale n. 13 del 25 03 1986</p>
<p>ARTICOLO 1</p><p>Dalla data della presente legge cessano di essere applicate le seguenti norme:</p>
<p>- legge regionale 6 giugno 1968, n. 14, articolo 5;</p><p>- legge regionale 3 giugno 1975, n. 24, articolo 2.</p>
<p>Le richieste sono definite con le norme anteriori.</p>
<p>ARTICOLO 1 SUBARTICOLO 1</p><p>Dalla data della presente legge cessano di essere applicate le seguenti norme:</p>
<p>- legge regionale 6 giugno 1968, n. 14, articolo 5; OMISSIS Le richieste sono definite con le norme anteriori.</p>
<p>Testo : ARTICOLO 2</p><p>All'onere si provvede con il bilancio 1986.</p><p>OMISSIS</p>
<p>ARTICOLO 3</p><p>La presente legge sara' pubblicata nella Gazzetta Ufficiale.</p><p>Palermo, 25 marzo 1986.</p>
<p>ARTICOLO 1 SUBARTICOLO 2</p><p>Dalla data della presente legge cessano di essere applicate le seguenti norme:</p>
<p>OMISSIS - legge regionale 3 giugno 1975, n. 24, articolo 2.</p><p>Una riga che manca sopra.</p>
<p>ARTICOLO 2 SUBARTICOLO 1</p><p>All'onere si provvede con il bilancio 1986.</p>
</body></html>"""


def test_sicilia_pieces_of_an_article_are_not_the_article_again(tmp_path):
    """The source prints a long article whole, then again in pieces ("SUBARTICOLO 1", "SUBARTICOLO 2"), each
    with the article's opening and closing words (l.r. 13/1986, artt. 53 and 56)."""
    import sicilia
    p = tmp_path / "L_1986_013.htm"
    p.write_bytes(SICILIA_PIECES.encode("cp1252"))
    _, arts, _ = sicilia.parse_file(str(p))
    assert [(a["n"], a["h"]) for a in arts] == [("ARTICOLO 1", ""), ("ARTICOLO 2", ""), ("ARTICOLO 3", "")]
    one = "\n".join(c["t"] for c in arts[0]["c"])
    assert one.count("n. 14, articolo 5") == one.count("n. 24, articolo 2") == one.count("cessano di essere") == 1
    assert "Una riga che manca sopra." in one  # words only a piece has are kept
    assert [c["t"] for c in arts[1]["c"]] == ["All'onere si provvede con il bilancio 1986.", "OMISSIS"]
    assert [c["t"] for c in arts[2]["c"]] == ["La presente legge sara' pubblicata nella Gazzetta Ufficiale."]


def test_sicilia_article_printed_only_in_pieces(tmp_path):
    """With no whole print, the pieces are the article: each paragraph once, in its place."""
    import sicilia
    p = tmp_path / "L_1949_008.htm"
    p.write_bytes("""<html><body><p>Legge Regionale n. 8 del 25 03 1949</p>
<p>ARTICOLO 1 SUBARTICOLO 1</p><p>Sono istituiti i seguenti comuni:</p><p>Primo comune.</p><p>Il Governo provvede.</p>
<p>ARTICOLO 1 SUBARTICOLO 2</p><p>Sono istituiti i seguenti comuni:</p><p>Secondo comune.</p><p>Il Governo provvede.</p>
<p>ARTICOLO 2</p><p>La presente legge entra in vigore.</p></body></html>""".encode("cp1252"))
    _, arts, _ = sicilia.parse_file(str(p))
    assert [(a["n"], a["h"]) for a in arts] == [("ARTICOLO 1", ""), ("ARTICOLO 2", "")]
    assert [c["t"] for c in arts[0]["c"]] == ["Sono istituiti i seguenti comuni:", "Primo comune.", "Secondo comune.",
                                             "Il Governo provvede."]


def test_sicilia_a_line_of_a_piece_that_stands_elsewhere_is_kept(tmp_path):
    """Two items of a list can end with the same line, or begin with it (l.r. 36/1970, art. 1), and a
    heading can come again under the next letter (l.r. 8/1949). The opening may stand on the line of the
    number: "ARTICOLO 2 SUBARTICOLO 1 Sono abrogati:" (l.r. 20/1986, art. 12)."""
    import sicilia
    pieces = [["a) In aumento:"], ["a) In aumento:", "FINANZE", "- Cap. n. 71 Spese per", "missioni L. 1.000.000"],
              ["a) In aumento:", "OMISSIS", "- Cap. n. 296 Spese per", "missioni L. 2.000.000"],
              ["a) In aumento:", "OMISSIS", "- Cap. n. 344 Spese per", "missioni L. 1.000.000"],
              ["a) In aumento:", "OMISSIS", "- Cap. n. 296 Spese per", "missioni L. 1.000.000"],
              ["OMISSIS", "b) In diminuzione:"], ["OMISSIS", "b) In diminuzione:", "FINANZE", "- Cap. n. 9 Fondo."]]
    text = "<p>Legge Regionale n. 36 del 15 10 1970</p>" + "".join(
        f"<p>ARTICOLO 1 SUBARTICOLO {i}</p><p>I capitoli sono i seguenti:</p>" + "".join(f"<p>{x}</p>" for x in p)
        for i, p in enumerate(pieces, 1))
    text += ("<p>ARTICOLO 2</p><p>Sono abrogati:</p><p>ARTICOLO 2 SUBARTICOLO 1 Sono abrogati:</p><p>- la legge n. 1;</p>"
             "<p>ARTICOLO 2 SUBARTICOLO 2 Sono abrogati:</p><p>OMISSIS</p><p>- la legge n. 2.</p>")
    p = tmp_path / "L_1970_036.htm"
    p.write_bytes(f"<html><body>{text}</body></html>".encode("cp1252"))
    _, arts, _ = sicilia.parse_file(str(p))
    assert [a["n"] for a in arts] == ["ARTICOLO 1", "ARTICOLO 2"]
    one, two = ("\n".join(c["t"] for c in a["c"]).split("\n") for a in arts)
    assert " ".join(one) == ("I capitoli sono i seguenti: a) In aumento: FINANZE - Cap. n. 71 Spese per missioni L. 1.000.000 "
                             "- Cap. n. 296 Spese per missioni L. 2.000.000 - Cap. n. 344 Spese per missioni L. 1.000.000 "
                             "- Cap. n. 296 Spese per missioni L. 1.000.000 b) In diminuzione: FINANZE - Cap. n. 9 Fondo.")
    assert two == ["Sono abrogati:", "- la legge n. 1;", "- la legge n. 2."]


GU_ACT = """<html><body><pre>
  Regolamento  di esecuzione della legge regionale 28 luglio 1990, n.
12, concernente lo stemma.
</pre><pre>
  (Pubblicato nella Gazzetta ufficiale della regione Sicilia n. 31
                         del 15 giugno 1991)

                     IL PRESIDENTE DELLA REGIONE

   Visto lo Statuto della Regione;

                              Decreta:
                           Articolo unico

   E' approvato, nel testo allegato, il regolamento  per  l'esecuzione
della legge regionale 28 luglio 1990, n. 12.
    Palermo, 26 marzo 1991

                              NICOLOSI
                               _______
                                                             ALLEGATO
REGOLAMENTO DI ESECUZIONE DELLA LEGGE REGIONALE 28 LUGLIO 1990, N.
   12.

                               Capo I
                        Stemma della Regione
                               Art. 1.

   1. Lo stemma della regione  sara'
riprodotto:
    sugli atti ufficiali;
   2. I sigilli sono assegnati.

                               Art. 2.
                              Sigilli

   1. Il gonfalone e' custodito nella sede.
</pre></body></html>"""


def test_gu_regulation_decree_and_annex():
    import gu_regolamenti as G
    a = G.parse_act(GU_ACT.encode())
    assert a["pub"] == "1991-06-15"
    assert a["title"].startswith("Regolamento di esecuzione")
    dec, ann = a["parts"]
    assert dec["name"] == "" and [x["n"] for x in dec["articles"]] == ["Articolo unico"]
    assert "Palermo" not in dec["articles"][0]["c"][-1]["t"]
    assert ann["name"] == "ALLEGATO"
    assert [x["n"] for x in ann["articles"]] == ["Art. 1", "Art. 2"]
    assert ann["articles"][0]["e"].startswith("allegato__art_1")
    assert ann["articles"][0]["c"][0]["t"] == "Lo stemma della regione sara' riprodotto:\nsugli atti ufficiali;"
    assert ann["articles"][1]["h"] == "Sigilli"


def test_gu_regulation_after_a_quotation_never_closed():
    # reg. Sicilia 28/1998: articles 2 and 3 were in the quotation that article 1 opens and does not close (#39)
    import gu_regolamenti as G
    items = [("Art. 1.", True), ("1. Il comma 2 e' sostituito dal seguente: \"2. Citato.", False), ("Art. 2.", True), ("1. Secondo.", False),
             ("Art. 3.", True), ("1. E' inserito il seguente:", False), ("Art. 9", False), ("1. Citato.", False), ("Art. 4.", True), ("1. E' inserito: \"Art. 5", False),
             ("Art. 6.", True), ("1. Citato.\"", False), ("Art. 5.", True), ("1. Ultimo.", False)]
    _, arts, _ = G.articles(items)
    assert [a["n"] for a in arts] == ["Art. 1", "Art. 2", "Art. 3", "Art. 4", "Art. 5"]
    assert arts[3]["c"][0]["t"].endswith("Art. 6.\n1. Citato.\"")


def test_the_repeal_note_of_a_law_of_calabria_runs_to_its_own_bracket():
    import calabria
    m = calabria.MARK
    note = lambda *lines: calabria.repeal_note("\n".join(("Legge regionale 14 luglio 2003, n. 10", *lines, "TITOLO I")))  # noqa: E731
    # "lettera a)" has a bracket of its own, and the act was lost with what follows it (l.r. 10/2003)
    assert note("(Legge abrogata dall’art. 83, comma 1, lettera a), l.r. 24 maggio 2023, n. 22)") == (
        "Legge abrogata dall’art. 83, comma 1, lettera a), l.r. 24 maggio 2023, n. 22")
    # a note on several lines, with an exception (l.r. 9/1992), and one with a full stop after the bracket (l.r. 4/1997)
    assert note("(Legge abrogata dall’art. 3, comma 1, l.r. 10 agosto 2011, n. 28, in relazione all’allegato B, n. 6),",
                "della stessa legge, ad eccezione dell’art. 5, comma 5)").endswith("ad eccezione dell’art. 5, comma 5")
    assert note("(Legge abrogata dall’art. 30, comma 1, della l.r. 24 febbraio 2023, n. 9).").endswith("n. 9")
    # the bracket that nothing closes: the full stop at the end of the line does (l.r. 26/1975)
    assert note("(Legge abrogata dall’art. 38, comma 1, lettera a), l.r. 10 agosto 2023, n. 39.").endswith("n. 39.")
    # its digits in small type, which are read as footnote marks everywhere else (l.r. 33/2004); a mark after the note is one
    small = f"(Legge abrogata dall’art. {m}3{m}1, comma {m}1, numero {m}2), della L.R. {m}6 novembre {m}2{m}0{m}1{m}2, n. {m}5{m}4)"
    assert note(small) == "Legge abrogata dall’art. 31, comma 1, numero 2), della L.R. 6 novembre 2012, n. 54"
    assert note(f"(Legge abrogata dall’art. 5 della L.R. 30 marzo 2001, n. 6){m}1").endswith("n. 6")
    assert note("(Testo coordinato con le modifiche di cui alla L.R. 24 maggio 1999, n. 14)") == ""


def test_calabria_act_in_one_block():
    import calabria
    text = ("REGOLAMENTO REGIONALE 23 marzo 2010, n. 3\nTitolo\nLA GIUNTA REGIONALE\nHA APPROVATO\n"
            "IL PRESIDENTE DELLA GIUNTA REGIONALE\nEMANA\nil seguente regolamento:\n"
            "31-3-2010 - Supplemento straordinario n. 10 al B. U. della Regione Calabria\n"
            "L'art. 8 del Regolamento n. 14 del 23/9/2009 è abrogato ed è sostituito dal presente articolo 8 bis.\n"
            "La gestione del capitolo 2233114 è effettuata mediante budget, secondo le norme vigenti.\n"
            "Catanzaro, 23 marzo 2010\n")
    head, arts, gone = calabria.parse_body(text, {}, dotted=True, whole=True)
    assert len(arts) == 1 and arts[0]["n"] == "" and arts[0]["d"] is None and arts[0]["e"] == "art"
    body = "\n".join(c["t"] for c in arts[0]["c"])
    assert "Supplemento" not in body and "Catanzaro" not in body and body.startswith("L'art. 8")
    assert calabria.parse_body(text, {}, dotted=True)[1] == []


def test_calabria_two_days_of_a_regolamento_are_one_act():
    # the list of the Council and the BURC give r.r. 11/2017 two days: its texts are weighed together, so that the
    # newest coordinated one is taken, of whichever list
    import calabria
    assert calabria.act_of("2017-05-09", "11") == calabria.act_of("2017-05-05", "11") == ("2017-05-05", "11")
    assert calabria.act_of("2018-06-25", "13") == ("2019-06-21", "13")
    assert calabria.act_of("2018-09-03", "13") == ("2018-09-03", "13")


def test_sicilia_bare_angle_quotes(tmp_path):
    import sicilia
    page = ('<html><body><p><center><b>ARTICOLO 1</b></center></p>'
            '<p>All\' articolo 1 della legge regionale 14 dicembre 1953, n. 65, e\' aggiunto il seguente numero:</p>'
            '<p><font size="2"><< 10) sussidi a Enti di assistenza con meno di < 5 soci >>.</font></p>'
            '<p><center><b>ARTICOLO 2</b></center></p><p>La presente legge entra in vigore.</p></body></html>')
    p = tmp_path / "L_1957_044.htm"
    p.write_bytes(page.encode("cp1252"))
    _, arts, _ = sicilia.parse_file(str(p))
    c = arts[0]["c"]
    assert len(c) == 1
    assert c[0]["t"].endswith(":\n« 10) sussidi a Enti di assistenza con meno di < 5 soci ».")


ARS_DOC = """<div class="blocchi_info"><div class="title"><h3>Titolo</h3></div>
<div class="testo_gestionale">Disposizioni in materia di nomine.</div></div>
<div class="testo_gestionale"><div class="overflow"><pre>     ARTICOLO    1
     Modifica di norme  in  materia  di  nomine
       1.  Dopo l'articolo 3 della legge regionale 28  marzo
     1995,  n.  22, sono inseriti i seguenti:
       a)   Art.  3  bis. Norme.
       2.  Restano  ferme  le  disposizioni.
</pre></div></div>
<h3>Riferimenti</h3><p>XV Legislatura<br/>Legge Regionale n. 43 del 02 08 2012<br/>(Art. 1)</p>
<h3>G.U.R.S.</h3><p>N. <a href="http://www.gurs.regione.sicilia.it/Gazzette/g12-32/g12-32.pdf" target="_blank">  32</a>
del <a href="http://www.gurs.regione.sicilia.it/Gazzette/g12-32/g12-32.pdf" target="_blank">04.08.2012</a></p>"""


def test_sicilia_database_article():
    import sicilia
    label, h, paras, meta = sicilia.db_article(ARS_DOC)
    assert label == "ARTICOLO 1" and h == "Modifica di norme in materia di nomine"
    assert meta["date"] == "2012-08-02" and meta["pub"] == "2012-08-04" and meta["number"] == "43"
    assert meta["title"] == "Disposizioni in materia di nomine."
    assert paras == ["1. Dopo l'articolo 3 della legge regionale 28 marzo 1995, n. 22, sono inseriti i seguenti:",
                     "a) Art. 3 bis. Norme.", "2. Restano ferme le disposizioni."]


# --- articles that are not the law's own (tools/regions/southcommon.py, Layout.own) ---

def _layout(*lines):
    """A law from its lines: "Art. N ..." alone or with a heading opens an article, as the converters read it."""
    lay = sc.Layout()
    for ln in lines:
        m = re.match(r"(art(?:icolo|\.)\s*\d+(?:[ -](?:bis|ter|quater))?)\b\.?\s*(.*)$", ln, re.I)
        if m:
            lay.article({"n": m[1], "h": m[2], "p": [], "line": ln})
        else:
            lay.line(ln, ln)
    lay.own()
    return lay


def _shape(lay):
    return [(a["n"], a["h"], a["p"]) for a in lay.arts]


def test_an_article_cited_at_the_head_of_a_line_is_not_an_article():
    # l.r. Sardegna 21/1984, art. 3: a PDF breaks the line before "art. 26"
    lay = _layout("Art. 3", "1. Nei casi previsti dall'", "art. 26, e negli altri casi contemplati dalla legislazione vigente,", "si provvede con decreto.", "Art. 4", "1. Fine.")
    assert _shape(lay) == [("Art. 3", "", ["1. Nei casi previsti dall'", "art. 26, e negli altri casi contemplati dalla legislazione vigente,", "si provvede con decreto."]), ("Art. 4", "", ["1. Fine."])]
    # the number that follows: the real article 4 comes later
    lay = _layout("Art. 3", "1. Nei casi previsti dall'", "art. 4 della legge 8 agosto 1985, n. 431, si provvede.", "Art. 4", "1. Fine.")
    assert [n for n, _, _ in _shape(lay)] == ["Art. 3", "Art. 4"] and lay.arts[0]["p"][1].startswith("art. 4 della legge")
    # a law that writes its own headings in small letters
    lay = _layout("art. 1", "1. Oggetto.", "art. 2", "1. Fine.")
    assert [n for n, _, _ in _shape(lay)] == ["art. 1", "art. 2"]


def test_an_article_written_into_another_law_belongs_to_the_comma_that_writes_it():
    # l.r. Sicilia 5/2021, art. 9: the page has lost the quotation marks, and a second full stop stands where they closed
    lay = _layout("Art. 9", "1. L'articolo 14 della legge regionale 26 agosto 1992, n. 7 è sostituito dal seguente:",
                  "Art. 14", "Incarichi ad esperti", "1. Il sindaco può conferire incarichi.", "2. Gli incarichi non costituiscono rapporto. .",
                  "2. All'articolo 127 della legge regionale 26 marzo 2002, n. 2, il terzo periodo è soppresso.", "Art. 10", "1. Fine.")
    assert [n for n, _, _ in _shape(lay)] == ["Art. 9", "Art. 10"]
    commi = sc.split_commi(lay.arts[0]["p"], "art_9")
    assert [c["n"] for c in commi] == ["1.", "2."]
    assert commi[0]["t"].endswith("seguente:\n«Art. 14\nIncarichi ad esperti\n1. Il sindaco può conferire incarichi.\n2. Gli incarichi non costituiscono rapporto. .»")
    assert commi[1]["t"].startswith("All'articolo 127")


def test_the_commi_after_a_quoted_article_go_on_from_the_comma_that_writes_it():
    # l.r. Sicilia 6/2021, art. 8: no sign of where the quotation ends, but for the number
    lay = _layout("Art. 8", "1. Uno.", "4. L'articolo 7 della legge regionale 14 ottobre 2020, n. 23 è sostituito dal seguente:", "Art. 7", "1. In considerazione dell'emergenza.",
                  "5. Le iniziative sono rendicontate.", "6. Il terzo periodo è soppresso.", "Art. 9", "1. Fine.")
    assert [c["n"] for c in sc.split_commi(lay.arts[0]["p"], "art_8")] == ["1.", "4.", "5.", "6."]


def test_a_quotation_with_its_own_marks_gets_no_others():
    lay = _layout("Art. 13", "1. Dopo l'art. 24 della legge regionale 19 marzo 1999, n. 4 è inserito il seguente articolo 24 bis:",
                  "Art. 24 bis Sezione del Piano", "«1. Una sezione del Piano.", "2. La sezione contiene le convenzioni».", "Art. 14", "1. Fine.")
    assert lay.arts[0]["p"][1:] == ["Art. 24 bis Sezione del Piano", "«1. Una sezione del Piano.", "2. La sezione contiene le convenzioni»."]
    assert [c["n"] for c in sc.split_commi(lay.arts[0]["p"], "art_13")] == ["1."]


def test_several_articles_written_by_one_comma():
    lay = _layout("Art. 17", "1. Gli articoli 18 e 19 della legge regionale n. 7 del 1991 sono sostituiti dai seguenti:", "Art. 18", "1. Uno.", "Art. 19", "1. Due.",
                  "Art. 18", "1. Oggetto.", "Art. 19", "1. Fine.")
    assert [n for n, _, _ in _shape(lay)] == ["Art. 17", "Art. 18", "Art. 19"]
    assert lay.arts[0]["p"][1:] == ["«Art. 18", "1. Uno.", "Art. 19", "1. Due.»"]


def test_what_is_left_alone():
    # the articles of an annex begin again from 1, and a law that skips a number is not quoting
    for lines in (["Art. 1", "1. È approvato lo statuto.", "Art. 2", "1. Entrata in vigore.", "Art. 1", "1. L'ente.", "Art. 2", "1. Organi."],
                  ["Art. 1", "1. Uno.", "Art. 3", "1. Tre.", "Art. 4", "1. Quattro."],
                  ["Art. 1", "1. Uno.", "Art. 10", "1. Dieci.", "Art. 2", "1. Due."]):
        assert len(_layout(*lines).arts) == sum(x.startswith("Art") for x in lines)


def test_a_heading_between_two_articles_keeps_its_place():
    lay = _layout("Art. 3", "1. Nei casi previsti dall'", "art. 26 si provvede.", "TITOLO II", "Art. 4", "1. Fine.")
    assert [b["after"] for b in lay.blocks] == [0]


def test_the_marks_put_around_a_quoted_article_go_with_those_of_the_page():
    writes = "1. L'art. 13 della l.r. 47/2000 è sostituito dal seguente:"
    # a page that keeps only the mark that closes (l.r. Basilicata 35/2002, art. 2): it gets the one that opens, of the same kind
    lay = _layout("Art. 2", writes, "Art. 6", "1. I poderi sono ceduti.", '2. La scelta è operata dall\'Alsia".', "Art. 3", "1. Fine.")
    assert lay.arts[0]["p"][1:] == ['"Art. 6', "1. I poderi sono ceduti.", '2. La scelta è operata dall\'Alsia".']
    lay = _layout("Art. 2", writes, "Art. 6", "1. I poderi sono ceduti”.", "2. L'art. 7 è soppresso.", "Art. 3", "1. Fine.")
    assert lay.arts[0]["p"][1:] == ["“Art. 6", "1. I poderi sono ceduti”.", "2. L'art. 7 è soppresso."]
    # the bracket of an article struck out as a whole stays outside (l.r. Basilicata 7/1987, art. 1)
    lay = _layout("Art. 1", "[" + writes, "Art. 4", "1. Le leggi regionali sono abrogate.]", "Art. 2", "1. Fine.")
    assert lay.arts[0]["p"][1:] == ["«Art. 4", "1. Le leggi regionali sono abrogate.»]"]
    # "<<" is a mark too (l.r. Basilicata 42/1988, art. 4)
    lay = _layout("Art. 4", "1. Dopo l' art 12 della legge regionale n. 32 del 1985 è inserito il seguente articolo:", "Art. 12 bis", "<< La Regione interviene >>.", "Art. 5", "1. Fine.")
    assert lay.arts[0]["p"][1:] == ["Art. 12 bis", "<< La Regione interviene >>."]


def test_a_row_of_a_table_is_not_an_article():
    # l.r. Sicilia 26/1998, art. 16; 27/2016, art. 7; 24/2016, after the last article
    lay = _layout("Art. 16", "1. È autorizzata la spesa così ripartita:", "articolo 3 lire 250 milioni; articolo 4 - lire 250 milioni;", "Art. 7, commi 12 - 8.158.000,00 8.158.000,00", "Stabilizzazione",
                  "Art. 17", "1. Fine.", "Programma di spesa 2016 2017", "ART. 4, COMMA 19, 10 5 1", "SPESE", "ART. 6 FONDO +644 1.200.000 0", "ALTRE")
    assert [n for n, _, _ in _shape(lay)] == ["Art. 16", "Art. 17"]
    assert lay.arts[1]["p"][-4:] == ["ART. 4, COMMA 19, 10 5 1", "SPESE", "ART. 6 FONDO +644 1.200.000 0", "ALTRE"]


def test_the_heading_that_names_an_article_of_another_law():
    # l.r. Sicilia 18/1999, art. 9
    lay = _layout("Art. 9", "Articolo 45 della legge 17 maggio 1999, n. 144. Applicazione nella Regione", "1. Ai fini dell'applicazione.", "Art. 10", "1. Fine.")
    assert _shape(lay)[0] == ("Art. 9", "", ["Articolo 45 della legge 17 maggio 1999, n. 144. Applicazione nella Regione", "1. Ai fini dell'applicazione."])


def test_a_heading_printed_twice_is_one_article():
    # l.r. Sicilia 6/1994, and l.r. 16/2016, art. 1
    lay = _layout("ARTICOLO 2", "Art. 2", "Stato di previsione", "1. Uno.", "TITOLO II", "ARTICOLO 3", "Art. 3", "1. Fine.")
    assert [(n, p) for n, _, p in _shape(lay)] == [("Art. 2", ["Stato di previsione", "1. Uno."]), ("Art. 3", ["1. Fine."])]
    assert [b["after"] for b in lay.blocks] == [0]


def test_a_quoted_article_after_which_the_law_has_lost_one():
    # l.r. Sicilia 14/2019: article 11 is not in the page
    lay = _layout("Art. 10", "1. L'articolo 2 della legge regionale 19 luglio 2019, n. 13 è sostituito dal seguente:", "Art. 2", "1. Il Garante.", "Art. 12", "1. Fine.")
    assert [n for n, _, _ in _shape(lay)] == ["Art. 10", "Art. 12"]


def test_the_articles_after_the_first_of_a_quotation():
    # l.r. Sicilia 7/2002, art. 5: the mark stands before "Art. 7 bis", and the article that follows it is read as a heading
    lay = _layout("Art. 5", "1. Dopo l'articolo 7 della legge 11 febbraio 1994, n. 109, sono aggiunti i seguenti:", "«Art. 7 bis", "1. Uno.", "Art. 7 ter", "1. Due.»", "Art. 6", "1. Fine.")
    assert [n for n, _, _ in _shape(lay)] == ["Art. 5", "Art. 6"] and lay.arts[0]["p"][-2:] == ["Art. 7 ter", "1. Due.»"]


def test_an_annex_does_not_take_the_articles_of_the_law():
    own = [x for n in range(6, 16) for x in (f"Art. {n}", "1. Testo.")]
    annex = [x for n in range(1, 9) for x in (f"Art. {n}", "1. Testo.")]
    lay = _layout("Art. 5", "1. La tabella della legge regionale 7 agosto 1990, n. 5 è sostituita dalla seguente:", *own, *annex)
    assert len(lay.arts) == 19


def test_sicilia_single_marks_around_a_quoted_comma_or_article(tmp_path):
    import sicilia
    # l.r. 7/2002, artt. 4 and 5; l.r. 22/1996, art. 34
    page = ["Legge Regionale n. 7 del 2 08 2002", "ARTICOLO 4", "1. Il comma 2 dell'articolo 3 della legge 11 febbraio 1994, n. 109, è sostituito dai seguenti:", "'2. La Regione e' competente.", "3. Il regolamento e' emanato.'.",
            "2. L'articolo 8 e' soppresso.", "ARTICOLO 5", "1. Dopo l'articolo 7 sono aggiunti i seguenti:", "'Art. 7 bis. Commissione -", "1. E' istituita.", "Art. 7 ter. Ufficio -", "1. E' l'ufficio.'",
            "ARTICOLO 6", "1. Restano le parole:", "'1. Mai chiusa.", "2. Fine dell'articolo."]
    p = tmp_path / "L_2002_007.htm"
    p.write_bytes("".join(f"<p>{x}</p>" for x in page).encode("cp1252"))
    _, arts, _ = sicilia.parse_file(str(p))
    assert [(a["n"], [c["n"] for c in a["c"]]) for a in arts] == [("ARTICOLO 4", ["1.", "2."]), ("ARTICOLO 5", ["1."]), ("ARTICOLO 6", ["1.", "2."])]
    assert arts[0]["c"][0]["t"].endswith("seguenti:\n«2. La Regione e' competente.\n3. Il regolamento e' emanato.».")
    assert arts[1]["c"][0]["t"].endswith("«Art. 7 bis. Commissione -\n1. E' istituita.\nArt. 7 ter. Ufficio -\n1. E' l'ufficio.»")


def _sicilia_article(tmp_path, *paras):
    import sicilia
    p = tmp_path / "1_2099.htm"
    p.write_bytes(("<p>Art. 1</p>" + "".join(f"<p>{x}</p>" for x in paras)).encode("cp1252"))
    return [(c["n"], c["t"]) for c in sicilia.parse_file(str(p))[1][0]["c"]]


def test_sicilia_single_marks_close_after_a_letter_where_the_page_has_accents(tmp_path):
    """L.r. 10/1993 art. 34: "prima della data fissata per la riunione'." closes the quotation; where accents are written as
    letters a mark at the end of a line is no accent, and the commi after it are the law's."""
    got = _sicilia_article(
        tmp_path, "1. Il comma 2 dell'articolo 16 è sostituito dal seguente:",
        "'2. L'avviso è recapitato prima della data fissata per la riunione'.",
        "2. Le richieste di gara sono valutate secondo l'attività svolta ai sensi del decreto n. 406'.", "3. E' abrogato l'articolo 9.")
    assert [n for n, _ in got] == ["1.", "2.", "3."]
    assert got[0][1].endswith("«2. L'avviso è recapitato prima della data fissata per la riunione».")
    assert got[1][1].endswith("n. 406'.")
    # the accents are apostrophes: "priorita'." closes nothing, a consonant before the mark does
    got = _sicilia_article(
        tmp_path, "1. E' inserito il seguente comma:", "'2. La Regione fissa le priorita'.", "3. Le attivita' sono a carico di s.p.a. e di enti non profit'.",
        "2. Le societa' restano in carica.")
    assert [n for n, _ in got] == ["1.", "2."] and got[0][1].endswith("non profit».")


def test_sicilia_a_quotation_does_not_close_with_the_marks_inside_it(tmp_path):
    """L.r. 20/2003 art. 32: a line of the quoted comma that ends with words between marks is not its end, and a quotation that the
    page does not close stops before the next one."""
    got = _sicilia_article(
        tmp_path, "1. L'articolo 5 è sostituito dal seguente:", "'Art. 5. Aiuti", "1. Alla lettera a) la parola 'due' è sostituita da 'tre'.",
        "2. La società è tenuta al versamento'.", "2. L'articolo 9 è abrogato.")
    assert [n for n, _ in got] == ["1.", "2."] and got[1][1] == "L'articolo 9 è abrogato."
    got = _sicilia_article(
        tmp_path, "1. Il comma 5 è sostituito con il seguente:", "'5. L'Amministrazione è autorizzata a versare un contributo.",
        "2. Sono aggiunti i seguenti commi:", "'6. I consorzi operano già in più settori.", "7. Lo statuto è approvato'.", "3. Il comma 9 è abrogato.")
    assert [n for n, _ in got] == ["1.", "2.", "3."]
    assert got[1][1].endswith("«6. I consorzi operano già in più settori.\n7. Lo statuto è approvato».")


def test_sicilia_a_quotation_does_not_go_past_the_next_article_of_the_law(tmp_path):
    """L.r. 35/1991 artt. 22-24: the page does not close the article written by art. 22, and art. 24 closes other words."""
    import sicilia
    page = ["Art. 1", "1. Testo già noto.", "Art. 2", "1. Dopo l'articolo 9 è aggiunto il seguente articolo:", "'Art. 9 bis. - Organi - 1. Sono organi il presidente e la società.",
            "Art. 3", "1. Le disponibilità sono aumentate di 'dieci milioni'.", "2. Il fondo è autorizzato alla temporanea utilizzazione di altri fondi di rotazione'."]
    p = tmp_path / "L_2099_002.htm"
    p.write_bytes("".join(f"<p>{x}</p>" for x in page).encode("cp1252"))
    arts = sicilia.parse_file(str(p))[1]
    assert [a["n"] for a in arts] == ["Art. 1", "Art. 2", "Art. 3"]
    assert arts[2]["c"][1]["t"].endswith("di altri fondi di rotazione'.")


def test_sicilia_the_text_of_an_article_left_out_is_a_note(tmp_path):
    import sicilia
    # l.r. 15/2011, art. 6: the Commissario dello Stato challenged it, and the law was published without it
    page = ["Legge Regionale n. 15 del 20 07 2011", "ARTICOLO 6", "(Articolo omesso in quanto impugnato dal Commissario dello Stato ai sensi dell'art. 28 dello Statuto) *Il testo dell'articolo è riportato nel paragrafo Note N o t e",
            "ARTICOLO 6", "Oneri per il personale", "1. Il personale transita.", "ARTICOLO 7", "1. Norma finale.", "N o t e", "Nota all'art. 1"]
    p = tmp_path / "L_2011_015.htm"
    p.write_bytes("".join(f"<p>{x}</p>" for x in page).encode("cp1252"))
    _, arts, _ = sicilia.parse_file(str(p))
    assert [a["n"] for a in arts] == ["ARTICOLO 6", "ARTICOLO 7"]
    assert arts[0]["c"][0]["t"].startswith("(Articolo omesso") and "transita" not in arts[0]["c"][0]["t"] and len(arts[0]["c"]) == 1


def test_sicilia_the_mark_of_a_challenged_article_is_not_its_text(tmp_path):
    import sicilia
    # l.r. 8/2018: the page marks an article that the State challenged, on a line of its own or on the line of the article's number
    page = ["Legge Regionale n. 8 del 08 05 2018", "ARTICOLO 1", "1. Il limite e' ridotto.",
            "<center><b>Articolo oggetto di impugnativa al comma 2 v. paragrafo Note</b></center> Art. 69.", "Idrocarburi", "1. E' sostituito.",
            "<center><b>Articolo oggetto di impugnativa e di rinuncia v. par.note</b></center>", "Art. 70", "1. La legge oggetto di impugnativa resta."]
    p = tmp_path / "L_2018_008.htm"
    p.write_bytes("".join(f"<p>{x}</p>" for x in page).encode("cp1252"))
    _, arts, _ = sicilia.parse_file(str(p))
    assert [(a["n"], [c["t"] for c in a["c"] if c["n"]]) for a in arts] == [
        ("ARTICOLO 1", ["Il limite e' ridotto."]), ("Art. 69", ["E' sostituito."]), ("Art. 70", ["La legge oggetto di impugnativa resta."])]


def test_the_articles_after_the_first_quoted_one():
    # l.r. Sicilia 7/2002, art. 14: the first article is on the line of a mark, and has no heading of its own
    lay = _layout("ARTICOLO 14", "1. Dopo l'articolo 18 sono inseriti i seguenti articoli:", "'Art. 18 bis. Prezzario", "1. E' adottato ai sensi dell'articolo 2.",
                  "Art. 18 ter Aggiornamento", "1. E' aggiornato.", "Art. 18 quater Cottimo", "1. E' ammesso.", "ARTICOLO 15", "1. Fine.")
    assert [n for n, _, _ in _shape(lay)] == ["ARTICOLO 14", "ARTICOLO 15"]
    # l.r. Calabria 7/2001, art. 6 ter: the first one goes on in the line that writes it
    lay = _layout("Art. 6 ter", "5. Dopo l'art. 23, sono inseriti i seguenti articoli: “Art. 23 bis (Agevolazioni) 1. La Regione agevola.”.",
                  "Art. 23 ter Beneficiari", "1. Ne beneficiano.", "Art. 7", "1. Fine.")
    assert [n for n, _, _ in _shape(lay)] == ["Art. 6 ter", "Art. 7"]
    # l.r. Calabria 27/1994: "è integrata dal seguente articolo:"
    lay = _layout("Art. 4", "1. La legge regionale 5 agosto 1992, n. 12, è integrata dal seguente articolo:", "Art. 20 bis", "\"Ai sensi dell'art. 58.\"", "Art. 5", "1. Fine.")
    assert [n for n, _, _ in _shape(lay)] == ["Art. 4", "Art. 5"]
    # an article that is only cited opens no quotation
    lay = _layout("Art. 4", "1. Restano in vigore:", "Art. 7 della legge 8 agosto 1985, n. 431.", "Art. 8", "1. Norma.", "Art. 9", "1. Fine.")
    assert [n for n, _, _ in _shape(lay)] == ["Art. 4", "Art. 8", "Art. 9"]


def test_sicilia_a_note_ends_at_the_next_article_of_the_law(tmp_path):
    import sicilia
    # l.r. 25/2011: article 26 writes an article 39 bis into another law, and has a note; the note of article 27 has an article of its own
    page = ["Legge Regionale n. 25 del 24 11 2011", "ARTICOLO 25", "1. Norma.", "ARTICOLO 26", "1. Dopo l'articolo 39 e' inserito il seguente:", "Art. 39 bis - Istituto - 1. All'istituto compete:",
            "e) (Lettera omessa)", "N o t e", "e) la ricerca;", "ARTICOLO 27", "(Articolo omesso)", "N o t e", "ARTICOLO 27", "1. E' inserito il seguente:", "Art. 4 ter. 1. La direttiva e' emanata.", "ARTICOLO 28", "1. Fine."]
    p = tmp_path / "L_2011_025.htm"
    p.write_bytes("".join(f"<p>{x}</p>" for x in page).encode("cp1252"))
    _, arts, _ = sicilia.parse_file(str(p))
    assert [a["n"] for a in arts] == ["ARTICOLO 25", "ARTICOLO 26", "ARTICOLO 27", "ARTICOLO 28"]
    text = " ".join(c["t"] for a in arts for c in a["c"])
    assert "ricerca" not in text and "direttiva" not in text and "39 bis" in text


def test_a_quoted_article_with_the_number_of_the_one_before_it():
    # l.r. Sicilia 23/2021: article 2 writes a heading, article 4 an article 3
    lay = _layout("Art. 2", "1. La rubrica è sostituita dalla seguente:", "TITOLO II", "Recepimento", "Art. 3", "1. I termini sono prorogati.",
                  "Art. 4", "1. L'articolo 3 è sostituito dal seguente:", "Art. 3", "1. Quotato.", "Art. 5", "1. Fine.")
    assert [n for n, _, _ in _shape(lay)] == ["Art. 2", "Art. 3", "Art. 4", "Art. 5"] and "1. Quotato.»" in lay.arts[2]["p"]


def test_a_table_of_contents_is_not_the_articles():
    # l.r. Basilicata 11/2024: the list of the articles, and then the articles
    lay = _layout("Articolo 2 Stanziamenti", "Articolo 3 Avanzo iniziale e fondo", "pluriennale vincolato", "Articolo 4 Conto economico) Articolo 5 (Conto del patrimonio)",
                  "Articolo 6 Dichiarazione di urgenza", "______________", "Art. 1 Rendiconto", "1. È approvato.", "Art. 2 Stanziamenti", "1. Sono questi.", "Art. 3 Avanzo", "1. È questo.")
    assert _shape(lay) == [("Art. 1", "Rendiconto", ["1. È approvato."]), ("Art. 2", "Stanziamenti", ["1. Sono questi."]), ("Art. 3", "Avanzo", ["1. È questo."])]
    # l.r. Basilicata 3/2026: a short one
    lay = _layout("Articolo 1 Modifiche", "(Articolo 2) Abrogazione", "Articolo 3 Neutralità", "Articolo 4 Entrata in vigore", "___________", "Articolo 1", "1. È sostituito.", "Articolo 2", "1. È abrogato.")
    assert [n for n, _, _ in _shape(lay)] == ["Articolo 1", "Articolo 2"]
    # l.r. Sicilia 19/1970: an article in pieces, with rows
    lay = _layout("ARTICOLO 1", "Sono convalidati i decreti.", "Art. 2 Presidenza, L. 500.000", "Art. 16 Trasporti L. 100.000", "Art. 1 Bilancio, L. 600.000", "ARTICOLO 2", "Fine.")
    assert [n for n, _, _ in _shape(lay)] == ["ARTICOLO 1", "ARTICOLO 2"] and len(lay.arts[0]["p"]) == 4
    # l.r. Basilicata 8/1980: a law that approves a text with articles of its own
    lay = _layout("Art. 1", "1. È approvato il testo allegato.", "Art. 2", "1. La legge entra in vigore.", "Articolo 1 Competenze", "Le funzioni sono delegate.", "Articolo 2 Sede", "L'istituto ha sede in Foggia.")
    assert [n for n, _, _ in _shape(lay)] == ["Art. 1", "Art. 2", "Articolo 1", "Articolo 2"]


def test_sicilia_an_article_on_the_line_of_a_centred_title(tmp_path):
    import sicilia
    # l.r. 9/2020 and 13/2019: the number of the article comes after the centred title, in the same paragraph
    page = ["Legge Regionale n. 9 del 12 05 2020", "<center>TITOLO I</center>", "<font><center><b>DISPOSIZIONI FINANZIARIE</b></center> Art. 1.</font>", "Enti locali", "1. Norma.",
            "<center>Articolo 2</center> Oneri", "1. Norma finanziaria, come nell'<center>x</center> art. 5 della legge."]
    p = tmp_path / "L_2020_009.htm"
    p.write_bytes("".join(f"<p>{x}</p>" for x in page).encode("cp1252"))
    _, arts, _ = sicilia.parse_file(str(p))
    assert [(a["n"], a["h"], len(a["c"])) for a in arts] == [("Art. 1", "", 2), ("Articolo 2", "Oneri", 1)]
    page = ["Legge Regionale n. 13 del 19 07 2019", "TITOLO I", "Disposizioni per la crescita e la", "razionalizzazione degli enti regionali Art. 1.", "Centro", "1. Si applica l'articolo 3.",
            "Capo II Norme in materia di personale, ai sensi dell'Art. 7.", "Art. 2.", "1. Le risorse sono quelle della", "legge di cui al presente Art. 1.", "TITOLO II Personale Art. 3.", "1. Fine.",
            "2. Il presidente nomina gli esperti. Art. 4.", "Oneri", "1. Nessuno."]
    p.write_bytes("".join(f"<p>{x}</p>" for x in page).encode("cp1252"))
    _, arts, _ = sicilia.parse_file(str(p))
    assert [(a["n"], len(a["c"])) for a in arts] == [("Art. 1", 2), ("Art. 2", 1), ("Art. 3", 2), ("Art. 4", 2)]


def test_a_row_takes_no_article_after_it():
    # l.r. Sicilia 19/1971: the chapters of a budget, and then an article of the law
    lay = _layout("Art. 6 - « Indennità » L. 229.660", "Art. 10 - « Stipendi » L. 8.400.000", "ARTICOLO 51", "Il riassunto è stabilito.", "Art. 7 - « Spese »", "L. 2.110.640")
    assert [n for n, _, _ in _shape(lay)] == ["Art. 6", "ARTICOLO 51"]
    # l.r. Sicilia 36/1976, 11/1989 and 16/1996: what each article costs
    for row in ("Art. 2: anno 1976 L. 30 milioni; anno 1977 L. 0 milioni", "Art. 2 250 250 250", "Art. 2 .......... 1.000 5.000", "Art. 2, primo comma: anno 1976 L. 100",
                "Art. 2 limite di impegno (capitolo 55680) lire 5.000 milioni;"):
        lay = _layout("Art. 40", "La spesa è così suddivisa:", "Art. 1 L. 20", row, "Art. 41", "Norma finale.")
        assert [n for n, _, _ in _shape(lay)] == ["Art. 40", "Art. 41"], row
    # an article with a year or a number in its first words is no row
    lay = _layout("Art. 1", "La spesa è autorizzata.", "Art. 3 La somma di lire 200.000.000 è stanziata per cinque anni.", "Norma finale.")
    assert [n for n, _, _ in _shape(lay)] == ["Art. 1", "Art. 3"]
    # l.r. Sicilia 33/2026: a table of the budget, cut in cells
    lay = _layout("Art. 42", "1. Variazioni.", "L.R. 1 2 1 1 2 1045 SPESE PER LA BT 1 - 0,00 0, 11/19 19 PARTECIPAZIO 7.445,68 00 72 NE DELLA", "ART.2 REGIONE", "2 SICILIANA", "Art. 43", "1. Fine.")
    assert [n for n, _, _ in _shape(lay)] == ["Art. 42", "Art. 43"]


def test_a_line_of_a_sardinian_page_that_breaks_before_a_citation_with_a_dash():
    # l.r. Sardegna 13/1988, art. 5
    import sardegna
    lines = ["Art. 5", "Autorizzazione", "1. L'apertura è soggetta ad autorizzazione.", "2. L'autorizzazione è rilasciata con decreto, sentito il comitato di cui al successivo",
             "art. 21 - previo formale nulla-osta dell'autorità di pubblica sicurezza.", "3. Il rilascio è comunicato.", "Art. 6", "Requisiti", "1. Occorrono i requisiti."]
    _, parts = sardegna.split_plain_articles([("line", x) for x in lines], {})
    assert [(a["n"], [c["n"] for c in a["c"]]) for a in parts[0]["articles"]] == [("Art. 5", ["", "1.", "2.", "3."]), ("Art. 6", ["", "1."])]
