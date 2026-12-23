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
        ("(2e) (Fondo finanziario)", ["1."]), ("Restauro conservativo della Tour de Saint-Anselme in comune di Gressan", ["1."])]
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
    def first(heading, *more):
        i, k = PUGLIA_NOTES.index("<p class='titoloArt'>"), PUGLIA_NOTES.index("<div class='contenitorenote'><span class='nota'>(2)")
        text = "".join(f"<p>{t}</p>" for t in (*more, "1. Primo."))
        a = puglia.parse_act(f"{PUGLIA_NOTES[:i]}<p class='titoloArt'>{heading}</p>{text}{PUGLIA_NOTES[k:]}".encode())["parts"][0]["articles"][0]
        return a["h"], len(a["c"])
    assert first("(Modifica all’articolo 33", "della legge regionale 26 aprile 1995, n. 27)") == (
        "Modifica all’articolo 33 della legge regionale 26 aprile 1995, n. 27", 1)
    assert first("Aree tratturali", "(giurisprudenza)", "Corte Costituzionale", "Sent. n. 388 del 14-10-2005") == ("Aree tratturali", 2)
    assert first("Procedure di verifica", "(•)") == ("Procedure di verifica", 2)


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
