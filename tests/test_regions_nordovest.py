"""Converters of the North-West regions (tools/regions/): Liguria, Piemonte, Lombardia, Veneto."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "regions"))

import liguria  # noqa: E402
import gu_regioni  # noqa: E402
import lombardia  # noqa: E402
import piemonte  # noqa: E402
import veneto  # noqa: E402
from nordovest import is_stub, norm, parse_html  # noqa: E402

LIG_AKN = """<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<akomaNtoso xmlns="http://www.akomantoso.org/2.0"><act contains="singleVersion" name="legge"/><meta>
<publication date="2022-04-08" name="Bollettino Ufficiale" showAs="BUR" number="5"/>
<lifecycle source="#somebody"><eventRef date="2023-08-03" id="v1" type="generation"/><eventRef date="2025-10-21" id="v2" type="generation"/></lifecycle>
<notes source="#somebody"><note id="not1" class="NOTA_NDR"><p>Comma abrogato dall'<ref href="/it/legge/regione.liguria/2025-10-20/15/main#art12" id="1">art. 12 della legge regionale 20 ottobre 2025, n. 15</ref>.</p></note>
<note id="not2" class="NOTA_NDR"><p>Articolo inserito dall'art. 1 della l.r. 3/2023.</p></note></notes></meta>
<preface><block name="preface"><docType>Legge regionale</docType><docDate date="2022-04-06">6 aprile 2022</docDate><docNumber>4</docNumber>
<docTitle>DISCIPLINA DELLA DIRIGENZA</docTitle></block></preface>
<body><chapter id="capo1"><num>Capo I</num>
<article id="art1"><num>Art. 1.</num><heading>(Oggetto)</heading>
<clause id="art1-cla1"><num>1.</num><content><p>La presente legge disciplina, ai sensi del <ref href="/it/decreto.legislativo/stato/2001-03-30/165/main" id="2">d.lgs. 165/2001</ref>, quanto segue:</p></content>
<list><num>a)</num><content><p> la dirigenza;</p></content></list><list><num>b)</num><content><p> gli uffici.</p></content></list></clause>
<clause id="cla"><content><p>“3. testo citato.”</p></content></clause>
<clause id="art1-cla2"><num>2.</num><content><p> <inline name="inlinea0">(Omissis)</inline> <noteRef href="not1" marker="(1)"/></p></content></clause>
</article>
<article id="art1bis"><num>Art. 1 bis</num><heading>(Gone)<noteRef href="not2" marker="(2)"/></heading>
<clause id="art1bis-cla1"><num>1.</num><content><p>(Omissis) <noteRef href="not1" marker="(1)"/></p></content></clause></article>
</chapter></body>
<attachments><documentRef id="nn1" src="/it/legge/regione.liguria/2022-04-06/4/schedule1" showAs="Allegato A"/></attachments></akomaNtoso>
""".encode()

LIG_PAGE = ('<div id="NIR_tes_tipo" class="NIR_Vigente"><div class="NIR_Tipodocumento">\n Documento vigente: '
            '<span class="tipo_doc_vig">Testo Coordinato</span></div><div class="STD_Stampe_sx"><div class="STD_Stampe">'
            '<a title="x" href="class/download_doc.php?id=ee69676b-803d-11ec-a9d4-005056a610e1&amp;ext=akm">')


def test_norm_keeps_ref_spans():
    t, r = norm("  a   <b>\n\n\n c ", [[6, 9, "h"]])
    assert t == "a <b>\nc"
    assert t[r[0][0]:r[0][1]] == "<b>"


def test_stub():
    assert is_stub("(Omissis)") and is_stub("Abrogato.") and is_stub("Comma abrogato dall'art. 3 della l.r. 5/2010.")
    assert not is_stub("I commi 2 e 3 sono abrogati.")


def test_liguria_page_info():
    i = liguria.page_info(LIG_PAGE)
    assert i["class"] == "NIR_Vigente" and i["tipo"] == "Documento vigente: Testo Coordinato"
    assert i["akm"] == "ee69676b-803d-11ec-a9d4-005056a610e1"


def test_liguria_tree_root_echo():
    root = (b'<block><item id="a" type="ajaxnode"><a href="leggi">Leggi</a></item></block>')
    assert list(liguria._items(root + root)) == []  # nothing below: only the root comes back
    kids = root + b'<block><item id="a_0" type="ajaxnode"><a>2026</a></item></block>'
    assert [k["id"] for k in liguria._items(kids)] == ["a_0"]


def test_liguria_akn():
    d = liguria.parse_akn(LIG_AKN)
    assert d["pub"] == "2022-04-08" and d["version"] == "2025-10-21" and not d["removed"]
    a1, a2 = d["articles"]
    assert a1["e"] == "art1" and a1["d"] == [1, 0, 0, 0] and a1["h"] == "(Oggetto)"
    c1, c2 = a1["c"]
    assert c1["n"] == "1." and c1["t"].endswith("quanto segue:\na) la dirigenza;\nb) gli uffici.\n“3. testo citato.”")
    s, e, h = c1["r"][0]
    assert c1["t"][s:e] == "d.lgs. 165/2001" and h.endswith("/2001-03-30/165/main")
    assert c2["x"] and c2["t"] == "(Omissis)" and c2["notes"][0].startswith("Comma abrogato")
    assert "notes" not in c1 and c1["e"] == "art1-cla1"
    assert a2["d"] == [1, 2, 0, 0] and a2["x"] and a2["note"].startswith("Comma abrogato")
    assert a2["notes"] == ["Articolo inserito dall'art. 1 della l.r. 3/2023."]
    assert d["annexes"] == ["Allegato A"]


def test_liguria_table_printed_twice_in_a_row_is_read_once():
    """L.r. 14/2003, art. 4: the file holds the table of the comma twice, one right after the other."""
    row = "<tr><td>\n<ref href=\"/it/legge/regione.liguria/{y}/{n}/main\" id=\"{i}\">l.r. {n}/{y}</ref></td><td>U.P.B. {i}</td></tr>"
    one = "<table>" + row.format(y=2001, n=23, i=4) + row.format(y=2002, n=27, i=5) + "</table>"
    again = one.replace("<table>", '<table id="Tabella1" width="100%">').replace('id="4"', 'id="91"')
    other = "<table>" + row.format(y=2001, n=23, i=4) + "</table>"
    akn = LIG_AKN.decode().replace("<p>“3. testo citato.”</p>", f"<p>Copertura:{one}{again}{other}</p>").encode()
    [c, *_] = liguria.parse_akn(akn)["articles"][0]["c"]
    assert c["t"].count("U.P.B. 5") == 1 and c["t"].count("U.P.B. 4") == 2  # the other table is not the same
    assert [c["t"][a:b] for a, b, _ in c["r"][1:]] == ["l.r. 23/2001", "l.r. 27/2002", "l.r. 23/2001"]


def test_liguria_convert_one():
    leaf = {"top": "legge", "urn": "urn:nir:regione.liguria:legge:2022-04-06;4", "title": "x"}
    a = liguria.convert_one(leaf, LIG_PAGE, LIG_AKN)
    assert a["key"] == "legge.regionale.liguria:2022-04-06;4" and a["issuer"] == "regione.liguria"
    assert a["status"] == "live" and a["version"] == "2025-10-21"
    assert [p["name"] for p in a["parts"]] == ["", "Allegato A"]
    removed = LIG_AKN.replace(b'<body>', b'<body status="removed"/><x>').replace(b'</body>', b'</x>')
    page = LIG_PAGE.replace("NIR_Vigente", "NIR_Abrogato")
    r = liguria.convert_one(leaf, page, removed)
    assert r["status"] == "repealed" and r["version"] is None and r["parts"][0]["name"] == "Allegato A"
    # repealed in full but served as "Documento vigente" with an empty body
    empty = LIG_AKN.split(b"<body>")[0] + b"<body/></akomaNtoso>"
    empty = empty.replace(b"Articolo inserito dall'art. 1 della l.r. 3/2023.", b"Abrogata dall'art. 3 della L.R. 24 dicembre 2019, n. 24.")
    e = liguria.convert_one(leaf, LIG_PAGE, empty)
    assert e["status"] == "repealed" and e["status_note"].startswith("Abrogata dall'art. 3") and e["version"] is None


def test_unique_article_ids_and_typos():
    from nordovest import desig_of, unique_article_ids
    assert desig_of("Art .18") == [18, 0, 0, 0] and desig_of("Art, 29 bis") == [29, 2, 0, 0]
    parts = [{"name": "", "articles": [{"e": "art3", "d": [3, 0, 0, 0]}, {"e": "art3", "d": [4, 0, 0, 0]},
                                       {"e": "", "d": None}]}]
    unique_article_ids(parts)
    assert [a["e"] for a in parts[0]["articles"]] == ["art3", "art4", "art-pos3"]


PIE_PAGE = """<html><body>
<script>datiTimeline.push({ times: [ { "nota":"dal 05/02/1975", "urn":"./x", "color":"#c1392b", "selezionato":"true", "label":"V1"}]});</script>
<h5 id="titoloDoc"><i></i><span class="lead">Legge regionale n. 10 del 13 ottobre 1972 &nbsp;( Versione vigente <span id="periodoVigente"></span> )</span></h5>
<div class="panel-body" id="titoloAtto"> "Indennit&agrave; dei consiglieri."<sup><a class="rifnota" href="#ndrm1">[1]</a></sup>
<div class="bur">(B.U. 16 ottobre 1972, n. 22)</div></div>
<div class="NIR"><div class="articolato" id="articolato">
<a id="art1" name="art1"></a><div class="articolo"><div class="num">Art. 1.&nbsp;</div><div class="rubrica">(Trattamento)</div>
<a id="art1-com1" name="art1-com1"></a><div class="comma"><div class="num">1.&nbsp;</div><div class="corpo">Si applica l'
 <a target="_blank" href="http://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:legge:1990-03-19;55~art4">art. 4 della legge 55/1990</a> in:
 <a id="art1-com1-leta"></a><div class="el"><div class="num">a)&nbsp;</div><div class="corpo">indennit&agrave;;</div></div></div></div>
<a id="art1-com2" name="art1-com2"></a><div class="comma"><div class="num">2.&nbsp;</div><div class="corpo">(...)</div><sup><a class="rifnota" href="#ndr2">[2]</a></sup></div>
</div>
<a id="art2" name="art2"></a><div class="articolo"><div class="num">Art. 2.<sup><a class="rifnota" href="#ndr3">[3]</a></sup>&nbsp;</div><div class="rubrica">(...)</div></div>
</div>
<div class="annessi"><a id="allegatoa" name="allegatoa"></a><div class="annesso"><div class="num">ALLEGATO A&nbsp;</div><p> <a href="http://x/a.pdf">Intesa</a></p></div></div>
<div class="notecoordinate"><p><span id="ndrm1">Nota al titolo.</span></p><p><span id="ndr2">Il comma 2 &egrave; stato abrogato dall'art. 1 della l.r. 3/2000.</span></p>
<p><span id="ndr3">L'articolo 2 &egrave; stato abrogato dal comma 1 dell'articolo 12 della legge regionale 16 del 2012.</span></p></div>
</div></body></html>"""


def test_piemonte_page():
    d = piemonte.parse_page(PIE_PAGE)
    assert d["date"] == "1972-10-13" and d["number"] == "10" and d["state"].startswith("Versione vigente")
    assert d["pub"] == "1972-10-16" and d["version"] == "1975-02-05"
    assert d["title"] == '"Indennità dei consiglieri."'
    a1, a2 = d["articles"]
    c1, c2 = a1["c"]
    assert c1["e"] == "art1-com1" and c1["t"] == "Si applica l' art. 4 della legge 55/1990 in:\na) indennità;"
    s, e, h = c1["r"][0]
    assert c1["t"][s:e] == "art. 4 della legge 55/1990" and h.endswith("~art4")
    assert c2["x"] and c2["notes"][0].startswith("Il comma 2")
    assert a2["e"] == "art2" and a2["x"] and a2["c"] == [] and a2["note"].startswith("L'articolo 2")
    assert d["annexes"][0]["name"] == "ALLEGATO A" and d["annexes"][0]["t"] == "Intesa"


def test_piemonte_convert_one():
    act = {"kind": "legge", "urn": "urn:nir:regione.piemonte:legge:1972;10@2026-12-10",
           "url": "https://arianna.cr.piemonte.it/iterlegcoordweb/dettaglioLegge.do?urnLegge=urn:nir:regione.piemonte:legge:1972;10@2026-12-10&tornaIndietro=true"}
    a = piemonte.convert_one(act, PIE_PAGE)
    assert a["key"] == "legge.regionale.piemonte:1972-10-13;10" and a["status"] == "live"
    ab = piemonte.convert_one(act, PIE_PAGE.replace("Versione vigente", "Abrogata"))
    assert ab["status"] == "repealed" and ab["version"] is None and ab["status_note"] == "Nota al titolo."


def test_piemonte_quoted_articles_and_gone():
    page = PIE_PAGE.replace('<a id="art2" name="art2">', '<a id="capo2"></a><div class="capo"><div class="num">Capo II<sup>'
                            '<a class="rifnota" href="#ndr4">[4]</a></sup></div><div class="rubrica">(...)</div></div>'
                            '<a id="art2" name="art2">')
    page = page.replace('in:\n <a id="art1-com1-leta">', 'in: <div class="virgolette"><div class="articolo"><div class="num">'
                        'Art. 9.</div></div></div>\n <a id="art1-com1-leta">')
    page = page.replace('<p><span id="ndr3">', '<p><span id="ndr4">Il capo II è stato abrogato dalla l.r. 1/2001.</span></p>'
                        '<p><span id="ndr3">')
    d = piemonte.parse_page(page)
    assert [a["e"] for a in d["articles"]] == ["art1", "art2"]  # not the quoted "Art. 9."
    assert d["gone"] == [[1, 2, "Il capo II è stato abrogato dalla l.r. 1/2001."]]


def test_unique_comma_ids():
    from nordovest import unique_ids
    a = {"e": "art3", "c": [{"e": "cla"}, {"e": "x"}, {"e": "x"}, {"e": ""}]}
    unique_ids(a)
    assert [c["e"] for c in a["c"]] == ["art3-c1", "x", "art3-c3", "art3-c4"]


def test_html_tree_tolerates_bad_nesting():
    root = parse_html("<p><div class='a b'>x</div></p></span><br>y")
    assert root.find(lambda n: n.has("b")).text() == "x"


def test_lombardia_rows():
    row = {"ids": "lr002004032400005", "estremi": "Legge Regionale 24 marzo 2004 n. 5", "tipo_doc": "legger",
           "data_legge": "24/03/2004", "numero_legge": "5", "data_BURL": "26/03/2004", "numero_BURL": "",
           "titolo": "Modifiche", "link_testo_html": "http://h/x", "link_testo_xml": "http://h/y",
           "stato_legge": "Abrogata sotto condizione", "data_ultima_modifica": "04/11/2026"}
    a, = lombardia.convert_rows([row])
    assert a["key"] == "legge.regionale.lombardia:2004-03-24;5" and a["pub"] == "2004-03-26"
    assert a["kind"] == "legge.regionale"
    assert a["status"] == "" and a["status_note"] == "Abrogata sotto condizione" and a["parts"] == []
    r, = lombardia.convert_rows([{**row, "estremi": "Regolamento Regionale 24 marzo 2004 n. 5", "stato_legge": "vigente"}])
    assert r["key"] == "regolamento.regionale.lombardia:2004-03-24;5" and r["status"] == "live"


LOMBARDIA_ROW = {"ids": "lr002004032400005", "estremi": "Legge Regionale 24 marzo 2004 n. 5", "tipo_doc": "legger",
                 "data_legge": "24/03/2004", "numero_legge": "5", "data_BURL": "26/03/2004", "numero_BURL": "",
                 "titolo": "Modifiche", "link_testo_html": "http://h/x", "link_testo_xml": "http://h/y",
                 "stato_legge": "vigente", "data_ultima_modifica": "04/11/2026"}


def _gazzetta(date="2004-03-24", number="5", **more):
    return {"key": f"legge.regionale.lombardia:{date};{number}", "issuer": "regione.lombardia", "kind": "legge.regionale", "date": date,
            "number": number, "title": "Modifiche a leggi regionali", "pub": "2004-03-26", "version": date, "status": "",
            "status_note": "testo originario (GU 3a Serie Speciale); stato di vigenza non noto da questa fonte",
            "source": "https://www.gazzettaufficiale.it/a", "gu": {"date": "2004-08-07", "num": "31", "code": "004R0305"},
            "parts": [{"articles": [{"e": "art_1", "n": "Art. 1.", "d": [1, 0, 0, 0], "h": "", "c": [{"n": "1.", "e": "com_1", "t": "Testo.", "r": []}]}]}], **more}


def test_a_law_of_lombardia_has_the_status_of_the_catalogue_and_the_text_of_the_gazzetta():
    law, = lombardia.convert_rows([LOMBARDIA_ROW])
    a, = gu_regioni.with_texts([law], [_gazzetta()])
    assert (a["key"], a["status"], a["title"], a["source"]) == (law["key"], "live", "Modifiche", "http://h/x")
    assert a["parts"] == _gazzetta()["parts"] and a["gu"]["code"] == "004R0305" and "text_missing" not in a
    assert a["text"].startswith("original")  # what the law says now is not known: its findings are reported apart


def test_a_law_of_lombardia_that_the_gazzetta_prints_with_another_day_keeps_the_day_of_the_catalogue():
    law, = lombardia.convert_rows([LOMBARDIA_ROW])
    a, = gu_regioni.with_texts([law], [_gazzetta(date="2004-03-25")])
    assert a["key"] == "legge.regionale.lombardia:2004-03-24;5" and a["parts"]


def test_a_law_of_lombardia_that_the_gazzetta_leaves_out_has_no_text():
    law, = lombardia.convert_rows([LOMBARDIA_ROW])
    a, = gu_regioni.with_texts([law], [_gazzetta(parts=[], text_missing="testo omesso nella GU (Omissis)")])
    assert a["parts"] == [] and a["text_missing"] == "testo omesso nella GU (Omissis)" and "text" not in a
    b, = gu_regioni.with_texts([law], [])
    assert b == law


def test_a_text_that_the_region_itself_gives_is_kept():
    law = {**lombardia.convert_rows([LOMBARDIA_ROW])[0], "parts": [{"articles": [{"e": "a1", "n": "Art. 1", "d": [1, 0, 0, 0], "c": [{"n": "1.", "t": "Del BUR."}]}]}]}
    assert gu_regioni.with_texts([law], [_gazzetta()]) == [law]


def test_an_act_of_lombardia_that_only_the_gazzetta_has_is_read_with_no_status():
    law, = lombardia.convert_rows([LOMBARDIA_ROW])
    other = _gazzetta(date="2004-12-01", number="31")
    a, b = gu_regioni.with_texts([law], [other])
    assert a == law and b["status"] == "" and b["parts"] and b["text"].startswith("original")


VENETO_2004 = """<h3>Bur n. 135 del 31 dicembre 2004</h3><h2 class='cust-dettaglio-tipo-atto'>LEGGE REGIONALE &nbsp;n. 38&nbsp;del 28 dicembre 2004</h2>
<h3 class='cust-dettaglio-titolo-atto'>Titolo.</h3>
<p class='cust-dettaglio-articoli'><div align='center'>Art. 1</div><br><div align='center'>Modifica dell'articolo 1</div><br>1. L'articolo 1 &egrave; sostituito dal seguente:
"Articolo 1
1. Testo nuovo.
2. Altro testo.".
2. Secondo comma.<br><br><div align='center'>Art. 2</div><br><div align='center'>Rubrica due</div><br>1. Unico comma.</p>"""

VENETO_2006 = """<h2 class='cust-dettaglio-tipo-atto'>LEGGE REGIONALE n. 15 del 4 agosto 2006</h2>
<p class='cust-dettaglio-articoli'><p>CAPO I - Disposizioni generali </p>
<p>Art. 1 - Finalit&agrave;</p>
<ol><li>Primo comma.</li><li>In particolare:</li><ol type="a"><li>uno;</li><li>due.</li></ol>
<li>Dopo l'articolo 5 &egrave; aggiunto il seguente:</li></ol>
<p>- Art. 5 bis - Nuovo.</p>
<ol><li>Comma citato uno.</li><li>Comma citato due.</li><li>Comma citato tre.</li><li>Comma citato quattro.</li></ol>
<p align="center"><strong>Art. 2<br/>Urgenza</strong></p>
<ol><li>Urgente.</li></ol>
<div align="center"><strong>INDICE</strong></div><div>Art. 1 - Finalit&agrave;</div></p>"""


def test_veneto_plain_text_layout():
    d = veneto.parse_page(VENETO_2004)
    assert (d["date"], d["number"], d["pub"]) == ("2004-12-28", "38", "2004-12-31")
    a1, a2 = d["articles"]
    assert (a1["n"], a1["h"], a1["d"]) == ("Art. 1", "Modifica dell'articolo 1", [1, 0, 0, 0])
    assert [c["n"] for c in a1["c"]] == ["1.", "2."]
    assert a1["c"][0]["t"].endswith('"Articolo 1\n1. Testo nuovo.\n2. Altro testo.".')
    assert (a2["h"], a2["c"][0]["t"]) == ("Rubrica due", "Unico comma.")


def test_veneto_comma_01_and_comma_1_are_two_commi():
    d = veneto.parse_page(VENETO_2004.replace("1. Unico comma.", "01. Inserito.<br>1. Primo.<br>2. Secondo."))
    assert [c["n"] for c in d["articles"][1]["c"]] == ["01.", "1.", "2."]
    d = veneto.parse_page(VENETO_2004.replace("1. Unico comma.", "1. Primo.<br>02. Inserito.<br>2. Secondo."))
    assert [c["n"] for c in d["articles"][1]["c"]] == ["1.", "02.", "2."]


def test_veneto_list_layout():
    d = veneto.parse_page(VENETO_2006)
    a1, a2 = d["articles"]
    assert (a1["n"], a1["h"]) == ("Art. 1", "Finalità")
    assert [c["n"] for c in a1["c"]] == ["1.", "2.", "3."]
    assert a1["c"][1]["t"] == "In particolare:\na) uno;\nb) due."
    assert a1["c"][2]["t"].count("\n") == 5 and "4. Comma citato quattro." in a1["c"][2]["t"]
    assert (a2["n"], a2["h"], [c["t"] for c in a2["c"]]) == ("Art. 2", "Urgenza", ["Urgente."])
    act = veneto.convert_one({"kind": "legge", "url": "u", "id": "1"}, VENETO_2006)
    assert (act["key"], act["status"], act["version"], act["text"]) == (
        "legge.regionale.veneto:2006-08-04;15", "", None, "original")
    assert len({c["e"] for c in a1["c"]}) == 3


def test_gu_catalogue(tmp_path):
    import json
    import gu_catalog
    idx = {"issues": [], "acts": [
        {"gu_date": "1988-01-02", "gu_num": "1", "code": "087R1104", "emettitore": "REGIONE VALLE D'AOSTA",
         "head": "LEGGE REGIONALE 12 agosto 1987 , n. 78", "title": "Costituzione di una Banca regionale. (087R1104)"},
        {"gu_date": "1990-03-03", "gu_num": "9", "code": "090R0001", "emettitore": "REGIONE VENETO",
         "head": "REGOLAMENTO REGIONALE 1° febbraio 1990, n. 2", "title": "Norme. (090R0001)"},
        {"gu_date": "1990-03-03", "gu_num": "9", "code": "090R0002", "emettitore": "REGIONE VENETO",
         "head": "LEGGE REGIONALE 13 ottobre 2094 , n. 25", "title": "Misprint."},
        {"gu_date": "1990-03-03", "gu_num": "9", "code": "090R0003", "emettitore": "REGIONE VENETO",
         "head": "LEGGE REGIONALE 5 marzo 1990 , n. 7", "title": "Already there."}]}
    p = tmp_path / "idx.json"
    p.write_text(json.dumps(idx), encoding="utf-8")
    v, = gu_catalog.catalogue("valle.d.aosta", idx)
    assert (v["key"], v["title"], v["status"], v["parts"]) == (
        "legge.regionale.valle.d.aosta:1987-08-12;78", "Costituzione di una Banca regionale.", "", [])
    assert "codiceRedazionale=087R1104" in v["source"]
    have = [{"kind": "legge.regionale", "date": "1990-03-06", "number": "7", "key": "x"}]
    acts, added, prov = gu_catalog.merge_missing(have, "veneto", str(p))
    assert added == 1 and acts[-1]["key"] == "regolamento.regionale.veneto:1990-02-01;2" and prov["sha256"]


def test_the_texts_are_written_into_the_model_of_the_region(tmp_path, monkeypatch, capsys):
    import argparse
    import gzip
    import json
    law, = lombardia.convert_rows([LOMBARDIA_ROW])
    path = tmp_path / "data" / "model" / "regions" / "lombardia.jsonl.gz"
    path.parent.mkdir(parents=True)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        f.write(json.dumps(law) + "\n")
    sources = tmp_path / "data" / "sources-regions.json"
    sources.write_text('{"lombardia": {}}')

    def convert_region(region, out=None, kinds=None, write=True):
        gu_regioni.C.write_model(region, [_gazzetta()], out)
        return [], [{"code": "x", "problem": "errata, not an act"}], {}
    monkeypatch.setattr(gu_regioni, "convert_region", convert_region)
    monkeypatch.setattr(gu_regioni.C, "ROOT", str(tmp_path))
    gu_regioni.texts(argparse.Namespace(regions=["lombardia"]))
    with gzip.open(path, "rt", encoding="utf-8") as f:
        a, = [json.loads(line) for line in f]
    assert a["status"] == "live" and a["parts"][0]["articles"][0]["c"][0]["t"] == "Testo."
    assert "1 acts, 1 now with the text of the Gazzetta, 0 that only the Gazzetta has" in capsys.readouterr().out
    assert json.loads(sources.read_text())["lombardia"]["gu_texts"]["acts"] == 1


def test_only_the_texts_that_the_model_lacks_are_asked_for():
    law, = lombardia.convert_rows([LOMBARDIA_ROW])
    read = {**law, "number": "6", "parts": _gazzetta()["parts"]}
    entries = [{"code": "a", "head": "LEGGE REGIONALE 25 marzo 2004 , n. 5"}, {"code": "b", "head": "LEGGE REGIONALE 24 marzo 2004 , n. 6"},
               {"code": "c", "head": "REGOLAMENTO REGIONALE 24 marzo 2004 , n. 5"}, {"code": "d", "head": "ERRATA-CORRIGE"}]
    assert [e["code"] for e in gu_regioni.lacking(entries, [law, read])] == ["a"]


def test_gu_texts_are_told_in_the_list_of_sources(tmp_path):
    """data/sources-regions.json says what was read from the Gazzetta, and keeps what it said of the Region's own source."""
    import hashlib
    import json
    a, b, out = tmp_path / "a.html", tmp_path / "b.html", tmp_path / "sources.json"
    a.write_bytes(b"uno")
    b.write_bytes(b"quattro")
    out.write_text(json.dumps({"lombardia": {"region": "lombardia", "acts": 3}, "molise": {"region": "molise"}}))
    gu_regioni.tell_sources("lombardia", [str(b), str(a)], 1, str(out))
    got = json.loads(out.read_text())
    assert got["molise"] == {"region": "molise"} and got["lombardia"]["acts"] == 3
    t = got["lombardia"]["gu_texts"]
    both = sorted(hashlib.sha256(x).hexdigest() for x in (b"uno", b"quattro"))
    assert (t["acts"], t["pages"]["count"], t["pages"]["bytes"]) == (1, 2, 10) and t["site"] == "https://www.gazzettaufficiale.it"
    assert t["pages"]["sha256_of_sorted_sha256"] == hashlib.sha256("\n".join(both).encode()).hexdigest()
