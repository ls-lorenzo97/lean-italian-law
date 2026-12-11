from akn import is_repealed, parse_akn_docs, parse_cost_html, split_article

NS = 'xmlns="http://docs.oasis-open.org/legaldocml/ns/akn/3.0"'
XML = f"""<?xml version="1.0" encoding="UTF-8"?><akomaNtoso {NS}><act name="x">
<attachments>
<attachment><doc name="CODICE CIVILE-art. 1136"><meta/><mainBody>
<paragraph><content><p> Art. 1136. 
 (Costituzione dell'assemblea). 
 L'assemblea e' regolarmente costituita. 
 
 Si applica l'articolo <ref eId="r1" href="/akn/it/act/codice.penale/stato/1930-10-19/1398/!main#art_52">52 del codice penale</ref> <ins eId="ins_1">((12))</ins>. 
</p></content></paragraph>
<paragraph><content><p>-------------</p><p>AGGIORNAMENTO (12)</p><p>Nota con <ref eId="r2" href="/akn/it/act/legge/stato/2012-12-11/220/!main">L. 220/2012</ref></p></content></paragraph>
</mainBody></doc></attachment>
</attachments></act></akomaNtoso>"""


def test_split_article_label_heading_body():
    label, heading, body = split_article(" Art. 2043. \n (Risarcimento per fatto illecito). \n Qualunque fatto doloso o colposo.")
    assert label == "2043"
    assert heading == "Risarcimento per fatto illecito"
    assert body.strip() == "Qualunque fatto doloso o colposo."


def test_split_article_hyphen_dot_label():
    label, heading, _ = split_article(" Art. 648-ter.1. (Autoriciclaggio). Si applica la pena.")
    assert label == "648-ter.1"
    assert heading == "Autoriciclaggio"


def test_repealed_stub():
    assert is_repealed("Art. 17. ((ARTICOLO ABROGATO DALLA L. 31 MAGGIO 1995, N. 218))")


def test_repealed_stub_with_note_marker():
    assert is_repealed("Art. 19. \n \n ARTICOLO ABROGATO DALLA L. 31 MAGGIO 1995, N. 218 ((167))")


def test_live_article_is_not_repealed():
    assert not is_repealed("Art. 1. (Fonti). Sono fonti del diritto: 1) le leggi; 2) i regolamenti. Le norme abrogate non si applicano.")


def test_parse_akn_docs_drops_update_notes_and_keeps_ref_spans():
    docs = parse_akn_docs(XML.encode())
    assert len(docs) == 1
    d = docs[0]
    assert d["name"] == "CODICE CIVILE-art. 1136"
    assert "AGGIORNAMENTO" not in d["text"]
    assert "((12))" not in d["text"]
    assert len(d["tagged_refs"]) == 1
    r = d["tagged_refs"][0]
    assert r["href"].endswith("1398/!main#art_52")
    assert d["text"][r["start"]:r["end"]] == "52 del codice penale"


def test_parse_cost_html_article():
    html = ('<div class="bodyTesto"><h2 class="article-num-akn" id="art_1">Art. 1</h2>'
            '<span class="art-just-text-akn"><br> L\'Italia &egrave; una Repubblica.<br> La sovranit&agrave; appartiene al popolo.<br></span></div>')
    a = parse_cost_html(html, kind="art")
    assert a["label"] == "1"
    assert a["text"].startswith("L'Italia è una Repubblica.")
    assert not a["repealed"]


def test_parse_cost_html_repealed():
    html = ('<div class="bodyTesto"><h2 class="article-num-akn" id="art_115">Art. 115</h2><span class="art-just-text-akn">'
            '<div class="ins-akn art_abrogato-akn" eId="ins_1">((ARTICOLO ABROGATO DALLA L. COSTITUZIONALE 18 OTTOBRE 2001, N. 3))</div></span></div>')
    assert parse_cost_html(html, kind="art")["repealed"]


def test_parse_cost_html_disposizione():
    html = ('<div class="bodyTesto"><span class="attachment-just-text"> XIII <br> <br> I membri di Casa Savoia non sono elettori. '
            '<div class="ins-akn" eId="ins_1">((15))</div> <br></span>'
            '<div class="art_aggiornamento-akn"><div>---------------</div><div>AGGIORNAMENTO (15)</div></div></div>')
    a = parse_cost_html(html, kind="disp")
    assert a["label"] == "XIII"
    assert a["text"] == "I membri di Casa Savoia non sono elettori."


def test_split_article_skips_code_title_line():
    label, heading, body = split_article("CODICE CIVILE\n\nArt. 1.\n\n(Capacita' giuridica).\n\nLa capacita' giuridica si acquista.")
    assert (label, heading, body) == ("1", "Capacita' giuridica", "La capacita' giuridica si acquista.")


def test_split_article_doc_name_as_label_line():
    label, _, body = split_article("Codice Penale-art. 519\n\nARTICOLO ABROGATO DALLA L. 15 FEBBRAIO 1996, N. 66")
    assert label == "519"
    assert body.startswith("ARTICOLO ABROGATO")
    assert is_repealed("Codice Penale-art. 519\n\nARTICOLO ABROGATO DALLA L. 15 FEBBRAIO 1996, N. 66")


def test_update_note_inside_the_article_paragraph_is_dropped():
    xml = XML.replace("L'assemblea e' regolarmente costituita. ",
                      "L'assemblea e' regolarmente costituita. \n ---------------- \n AGGIORNAMENTO (9) \n Nota interna. ")
    d = parse_akn_docs(xml.encode())[0]
    assert "AGGIORNAMENTO" not in d["text"]
    assert d["text"].endswith("regolarmente costituita.")
    assert d["tagged_refs"] == []


def test_deemed_suppressed_article_counts_as_repealed():
    assert is_repealed("Art. 21. (Pena di morte). ARTICOLO DA RITENERSI SOPPRESSO A SEGUITO DELL'ABOLIZIONE DELLA PENA DI MORTE")


def test_split_article_rubric_line_then_first_comma():
    t = (" Art. 540. \n Riserva a favore del coniuge.\nA favore del coniuge e' riservata la meta' del "
         "patrimonio, salve le disposizioni dell'articolo 542.\n\nAl coniuge sono riservati i diritti.")
    label, heading, body = split_article(t)
    assert heading == "Riserva a favore del coniuge"
    assert body.startswith("A favore del coniuge")
    assert "articolo 542" in body


def test_split_article_rubric_without_period():
    _, heading, body = split_article(" Art. 416-bis. \n Associazioni di tipo mafioso anche straniere\n\nChiunque fa parte.")
    assert heading == "Associazioni di tipo mafioso anche straniere"
    assert body == "Chiunque fa parte."


def test_split_article_long_first_comma_after_rubric():
    first = "Il coniuge dell'assente, oltre cio' che gli spetta per effetto del regime patrimoniale " * 3
    _, heading, body = split_article(f" Art. 51. \n Assegno alimentare a favore del coniuge dell'assente.\n{first}")
    assert heading == "Assegno alimentare a favore del coniuge dell'assente"
    assert body.startswith("Il coniuge dell'assente")


def test_repealed_stub_other_wordings():
    for t in [
        "Art. 91. \n IL D.LGS. LUOGOTENENZIALE 14 SETTEMBRE 1944, N. 287 HA CONFERMATO L'ABROGAZIONE DEL PRESENTE ARTICOLO",
        "Art. 2642. \n ARTICOLO NON PIU' PREVISTO A SEGUITO DELLA SOSTITUZIONE DEL LIBRO V, TITOLO XI DISPOSTA DAL D.LGS. 11 APRILE 2002, N. 61",
        "Art. 531. \n ARTICOLO SOSTITUITO DALL'ARTICOLO 3 DELLA L. 20 FEBBRAIO 1958, N. 75",
        "Art. 1469-ter. \n Il D.Lgs. 6 settembre 2005, n. 206 ha disposto (con l'art. 142, comma 1) che il presente "
        "articolo e' sostituito dall'attuale art. 1469-bis del regio decreto 16 marzo 1942, n. 262.",
    ]:
        assert is_repealed(t), t


def test_article_about_repeal_is_not_a_stub():
    assert not is_repealed("Art. 15. (Abrogazione delle leggi). \n Le leggi non sono abrogate che da leggi posteriori per "
                           "dichiarazione espressa del legislatore.")


def test_wrapped_rubric_is_one_line():
    _, heading, _ = split_article(" Art. 132. \n (Potere discrezionale del giudice nell'applicazione della pena:\nlimiti). \n Nei limiti.")
    assert heading == "Potere discrezionale del giudice nell'applicazione della pena: limiti"


BODY_XML = f"""<?xml version="1.0" encoding="UTF-8"?><akomaNtoso {NS}><act name="x"><meta/>
<body>
  <article eId="art_01"><num>Art. 01.</num><heading/>
    <paragraph eId="art_01__para_1"><num>1.</num><content><p>E' approvato il codice allegato.</p></content></paragraph>
  </article>
  <chapter eId="chp_I"><num>PARTE I</num><heading>Disposizioni generali</heading>
    <article eId="art_3">
      <num>Art. 3.</num>
      <heading> (criteri) </heading>
      <paragraph eId="art_3__para_1">
        <num>1.</num>
        <content>
          <p>Si applica l'articolo 5 <ins eId="ins_1">((, comma 2, del <ref eId="r1" href="/akn/it/act/decretoLegislativo/stato/2005-03-07/82/!main#art_5">decreto legislativo 7 marzo 2005, n. 82</ref>))</ins>. </p>
        </content>
      </paragraph>
      <paragraph><content><p>((40))</p></content></paragraph>
      <paragraph eId="art_3__para_2">
        <num>2.</num>
        <list>
          <intro><p>Sono esclusi:</p></intro>
          <point><num>a)</num><content><p>i beni di cui all'articolo 7;</p></content></point>
          <point><num>b)</num><content><p>i beni pubblici.</p></content></point>
        </list>
      </paragraph>
      <paragraph><content><p>-------------</p><p>AGGIORNAMENTO (40)</p><p>Nota.</p></content></paragraph>
    </article>
    <article eId="art_3-bis"><num>Articolo 3-vicies-semel</num><heading/>
      <paragraph><content><p><ins eId="ins_2">((ARTICOLO ABROGATO DAL D.LGS. 16 GENNAIO 2008, N.4))</ins></p></content></paragraph>
    </article>
  </chapter>
</body>
<attachments><attachment><doc name="Allegato A"><mainBody><paragraph><content><p>Tabella</p></content></paragraph></mainBody></doc></attachment></attachments>
</act></akomaNtoso>"""


def test_parse_akn_body_articles():
    from akn import parse_akn_body
    arts = parse_akn_body(BODY_XML.encode())
    assert [a["label"] for a in arts] == ["3", "3-vicies-semel"]  # enacting art. 01 left out
    a = arts[0]
    assert a["heading"] == "criteri"
    assert "AGGIORNAMENTO" not in a["text"] and "((" not in a["text"] and "40" not in a["text"]
    assert a["text"].split("\n\n")[0] == "1. Si applica l'articolo 5, comma 2, del decreto legislativo 7 marzo 2005, n. 82."
    assert "\n\n2. Sono esclusi:\na) i beni di cui all'articolo 7;\nb) i beni pubblici." in a["text"]
    r = a["tagged_refs"][0]
    assert a["text"][r["start"]:r["end"]] == "decreto legislativo 7 marzo 2005, n. 82"
    assert arts[1]["text"].startswith("ARTICOLO ABROGATO")


def test_amended_spans_are_kept():
    from akn import parse_akn_body
    a = parse_akn_body(BODY_XML.encode())[0]
    (s, e), = a["amended"]
    assert a["text"][s:e] == ", comma 2, del decreto legislativo 7 marzo 2005, n. 82"


def test_amended_spans_in_docs_layout():
    d = parse_akn_docs(XML.replace("regolarmente costituita.", "((regolarmente)) costituita.").encode())[0]
    (s, e), = d["amended"]
    assert d["text"][s:e] == "regolarmente"


def test_base64_source_file(tmp_path):
    import base64
    from akn import load_xml
    p = tmp_path / "x.xml"
    p.write_bytes(base64.b64encode(BODY_XML.encode()))
    assert load_xml(str(p)) == BODY_XML.encode()
    q = tmp_path / "y.xml"
    q.write_bytes(BODY_XML.encode())
    assert load_xml(str(q)) == BODY_XML.encode()


def test_newest_source_file_is_used(tmp_path):
    from akn import source_file
    for n in ("1992-05-18_092G0306_VIGENZA_2026-05-16_V0.xml", "1992-05-18_092G0306_VIGENZA_2026-11-02_V0.xml"):
        (tmp_path / n).write_bytes(b"<x/>")
    assert source_file(str(tmp_path)).endswith("VIGENZA_2026-11-02_V0.xml")


def test_split_article_label_without_dot_or_with_word():
    for t, lab in [("Art 143. \n\n(Formulazione del principio di diritto). \n\nLa Corte enuncia.", "143"),
                   ("Articolo 183-ter. \n(Esecuzione della misura). \n\n1. L'allontanamento.", "183-ter"),
                   ("149-bis. \n(Notificazione a mezzo posta elettronica certificata). \n\nL'ufficiale giudiziario.", "149-bis")]:
        label, heading, body = split_article(t)
        assert label == lab and heading is not None and not body.startswith("("), t


def test_repealed_stub_without_dot_after_art():
    assert is_repealed("Art 173. \n\nARTICOLO ABROGATO DAL D.L. 14 MARZO 2005, N. 35")


def test_body_commi_one_per_paragraph_without_number():
    from akn import parse_akn_body
    a = parse_akn_body(BODY_XML.encode())[0]
    assert a["commi_nums"] == ["1.", "2."]
    assert a["commi"][0] == "Si applica l'articolo 5, comma 2, del decreto legislativo 7 marzo 2005, n. 82."
    assert a["commi"][1].startswith("Sono esclusi:\na) i beni")
    assert a["commi_reliable"]


def test_body_commi_not_reliable_when_paragraphs_lack_numbers():
    from akn import parse_akn_body
    a = parse_akn_body(BODY_XML.encode())[1]  # one unnumbered paragraph holding a stub
    assert not a["commi_reliable"]


def test_misnamed_doc_takes_its_own_heading_label():
    from akn import fix_misnamed
    from desig import parse_desig
    def art(label, text_label=None):
        a = {"label": label, "desig": list(parse_desig(label)), "urn": "u~art" + label}
        if text_label:
            a["label_in_text"] = text_label
        return a
    # c.p.m.g.: the document of art. 22 is named "art. 33"; the real art. 33 follows
    arts = [art("21"), art("33", "22"), art("23"), art("33")]
    fix_misnamed(arts)
    assert [a["label"] for a in arts] == ["21", "22", "23", "33"]
    assert arts[1]["label_in_name"] == "33" and "label_in_text" not in arts[1]
    # c.c. 1159-bis is headed "1159": the name is not a duplicate, so it stands
    arts = [art("1159"), art("1159 bis", "1159"), art("1160")]
    fix_misnamed(arts)
    assert [a["label"] for a in arts] == ["1159", "1159 bis", "1160"]


def test_repealed_whole_act_and_source_typo_stubs():
    from akn import is_repealed_body
    assert is_repealed_body("PROVVEDIMENTO ABROGATO DAL D.LGS. 18 APRILE 2016, N. 50")
    assert is_repealed_body("Art. 112 bis\nPROVVEDIMENTO ABROGATO DAL D.LGS. 18 APRILE 2016, N. 50")
    assert is_repealed("Art. 21. \n ARTICOLO ASOPPRESSO DALLA L. 23 MARZO 1956, N. 167")  # sic in the source
    assert not is_repealed_body("1. Sono abrogate le disposizioni di leggi o decreti che prevedono l'arresto.")


def test_authorial_notes_are_not_law_text():
    xml = BODY_XML.replace("<paragraph eId=\"art_3__para_2\">",
        "<section><content><p><authorialNote eId=\"n1\" placement=\"bottom\"><p> Nota all'art. 3:\n"
        " - Il testo dell'art. 28 della legge 689/1981 e' il seguente: \"Art. 28 (Prescrizione).\"</p>"
        "</authorialNote></p></content></section><paragraph eId=\"art_3__para_2\">")
    from akn import parse_akn_body
    a = parse_akn_body(xml.encode())[0]
    assert "Nota all" not in a["text"] and "689" not in a["text"]
    d = parse_akn_docs(XML.replace("regolarmente costituita. ", "regolarmente costituita. <authorialNote><p>Nota: art. 5</p></authorialNote>").encode())[0]
    assert "Nota" not in d["text"]


def test_inserted_note_marker_is_not_text():
    from akn import strip_amendments
    t, _, spans = strip_amendments("a norma dell'articolo 568)).((113a))((115)) Altro")
    assert t == "a norma dell'articolo 568. (113a) (115) Altro"
    # an amended number keeps its brackets dropped
    assert strip_amendments("dell'articolo ((5)) del codice")[0] == "dell'articolo 5 del codice"


def test_article_held_in_its_heading():
    from akn import parse_akn_body
    xml = BODY_XML.replace('<article eId="art_3-bis">', """<article eId="art_334-bis"><num>Art. 334-bis.</num>
      <heading><ins eId="ins_9">(( (Esclusione dell'obbligo di denuncia)
 1. Il difensore non ha obbligo di denuncia ))</ins></heading></article>
    <article eId="art_3-bis">""")
    a = [x for x in parse_akn_body(xml.encode()) if x["label"] == "334-bis"][0]
    assert a["heading"] == "Esclusione dell'obbligo di denuncia"
    assert a["text"] == "1. Il difensore non ha obbligo di denuncia"
    assert a["commi"] == ["Il difensore non ha obbligo di denuncia"] and a["commi_nums"] == ["1."]
    assert a["amended"] == [(0, len(a["text"]))]


def test_acts_without_rubrics_keep_their_first_comma():
    t = " Art. 83. \n \n Sono autorizzati a norma del successivo art. 1516: \n \n 1) gli agenti di cambio;"
    label, heading, body = split_article(t, rubric_line=False)
    assert (label, heading) == ("83", None) and body.startswith("Sono autorizzati")
    assert split_article(" Art. 5. \n (Rubrica). \n Testo.", rubric_line=False)[1] == "Rubrica"


def test_index_before_the_first_article_is_left_out():
    from akn import _own_label_line
    t = ("Articolo 2 - Definizioni\nArticolo 3 - Ambito\n\nALLEGATI\nAllegato A - Categorie\n\n"
         "Art. 1\n\nARTICOLO ABROGATO DAL D.LGS. 18 APRILE 2016, N. 50")
    lm = _own_label_line(t, "1")
    assert lm and t[lm.end():].strip().startswith("ARTICOLO ABROGATO")
    assert _own_label_line("Art. 1\n\nTesto", "1") is None  # nothing before it
    label, _, body = split_article(t[lm.start():])
    assert label == "1" and is_repealed(t[lm.start():])


def test_label_and_rubric_written_in_the_text_are_lifted():
    from akn import _lift_label_and_rubric
    a = {"label": "98-vicies-bis", "heading": None,
         "text": "Art. 98-vicies bis\n(Comunicazioni di emergenza)\n(ex art. 109)\n\n1. Il Ministero provvede.",
         "tagged_refs": [{"href": "x", "start": 75, "end": 83}], "amended": [(0, 90)],
         "commi": ["Art. 98-vicies bis (Comunicazioni di emergenza) (ex art. 109)", "Il Ministero provvede."],
         "commi_nums": ["", "1."]}
    _lift_label_and_rubric(a)
    assert a["heading"] == "Comunicazioni di emergenza"
    assert a["text"] == "(ex art. 109)\n\n1. Il Ministero provvede."
    assert a["commi"] == ["(ex art. 109)", "Il Ministero provvede."]
    assert a["tagged_refs"][0]["start"] == 75 - (len("Art. 98-vicies bis\n(Comunicazioni di emergenza)\n"))
    b = {"label": "11", "heading": None, "text": "(Competenza per i magistrati).\n\n1. I procedimenti.",
         "tagged_refs": [], "amended": [], "commi": ["(Competenza per i magistrati).", "I procedimenti."], "commi_nums": ["", "1."]}
    _lift_label_and_rubric(b)
    assert b["heading"] == "Competenza per i magistrati" and b["text"] == "1. I procedimenti."
    assert b["commi"] == ["I procedimenti."] and b["commi_nums"] == ["1."]


def test_more_repeal_stub_wordings():
    assert is_repealed("ARITCOLO ABROGATO DALLA L. 4 AGOSTO 1984, N.467")
    assert is_repealed("LA L. 16 DICEMBRE 1999, N. 479 HA DISPOSTO LA SOSTITUZIONE DEL LIBRO VIII COMPRENDENTE GLI ARTICOLI DA 549 A 559")
