"""Centre-South regional converters: article and comma splitting on small pages shaped like the
sources (Lazio, Campania, Puglia, Gazzetta Ufficiale 3a Serie Speciale)."""
import os
import sys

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


def test_unnumbered_paragraphs_are_one_comma_each():
    c = C.split_commi(B("La Regione promuove.", "La Giunta provvede."))
    assert [x["t"] for x in c] == ["La Regione promuove.", "La Giunta provvede."]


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


def test_notes_at_the_end_without_a_heading():
    bl = B("Art. 1", "1. Testo (2).", "(1) Pubblicata sul BUR 5 ottobre 1979, n. 27",
           "(2) Comma modificato dalla l.r. 3/1980.")
    assert C.notes_start(bl) == 2
    notes = C.notes_after(bl)
    pre, arts = C.articles_from_blocks(bl[:C.notes_start(bl)])
    C.apply_notes(arts, notes)
    assert arts[0]["c"][0]["t"] == "Testo." and arts[0]["c"][0]["notes"] == ["Comma modificato dalla l.r. 3/1980."]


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
