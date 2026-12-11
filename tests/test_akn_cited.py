from akn_cited import label_desig, parse_act_xml

NS = 'xmlns="http://docs.oasis-open.org/legaldocml/ns/akn/3.0"'


def _xml(body, attachments=""):
    return (f'<akomaNtoso {NS}><act name="monovigente"><meta><identification><FRBRWork>'
            '<FRBRalias name="urn:nir" value="urn:nir:stato:legge:1981-11-24;689"/></FRBRWork></identification></meta>'
            f'<body>{body}</body>{attachments}</act></akomaNtoso>').encode()


def _art(eid, num, heading, *paras):
    h = f"<heading>{heading}</heading>" if heading else ""
    ps = "".join(f"<paragraph><content><p>{p}</p></content></paragraph>" for p in paras)
    return f'<article eId="{eid}"><num>{num}</num>{h}{ps}</article>'


def test_articles_labels_and_repeal_stubs():
    act = parse_act_xml(_xml(
        "<chapter>" + _art("art_1", "Art. 1.", "(Principio di legalita')", "Nessuno puo' essere assoggettato ...")
        + _art("art_22-bis", "Art. 22-bis.", None, "((ARTICOLO ABROGATO DAL D.LGS. 1 SETTEMBRE 2011, N. 150)) ((42))",
               "----------------", "AGGIORNAMENTO (42) Il D.Lgs. ...")
        + _art("art_23", "Art. 23.", "(Opposizione)", "(( ARTICOLO ABROGATO DAL D.LGS. 1 SETTEMBRE 2011, N. 150 ))")
        + "</chapter>"))
    assert act["urn"] == "urn:nir:stato:legge:1981-11-24;689"
    got = [(a["label"], tuple(a["desig"]), a["repealed"]) for a in act["articles"]]
    assert got == [("1", (1, 0, 0, 0), False), ("22-bis", (22, 2, 0, 0), True), ("23", (23, 0, 0, 0), True)]
    assert act["articles"][1]["text"].startswith("ARTICOLO ABROGATO DAL D.LGS. 1 SETTEMBRE 2011")
    assert "AGGIORNAMENTO" not in act["articles"][1]["text"]


def test_a_repealed_comma_does_not_repeal_the_article():
    act = parse_act_xml(_xml(_art("art_72", "Art. 72.", "(Attivita' illecite)",
                                  "1. ((COMMA ABROGATO DAL D.P.R. 5 GIUGNO 1993, N. 171))", "2. E' vietato ...")))
    assert [a["repealed"] for a in act["articles"]] == [False]


def test_attachment_articles_are_not_the_act():
    act = parse_act_xml(_xml(_art("art_1", "Art. 1.", None, "E' approvato il testo allegato."),
                             "<attachments><attachment><doc name='Allegato'><mainBody>"
                             + _art("art_1", "Art. 1.", None, "Testo allegato.")
                             + "</mainBody></doc></attachment></attachments>"))
    assert len(act["articles"]) == 1 and act["attachment_articles"] == 1


def test_label_forms():
    assert label_desig("Art. 4-bis.1.") == ("4-bis.1", (4, 2, 1, 0))
    assert label_desig("Art. 16 septies") == ("16 septies", (16, 7, 0, 0))
    assert label_desig("Articolo unico") == ("unico", (1, 0, 0, 0))
    assert label_desig("Art. 01.") == ("01", (0, 0, 1, 0))  # inserted before art. 1
    assert label_desig("Art. 02") == ("02", (0, 0, 2, 0))


def test_ranks_above_vicies():
    assert label_desig("Art. 69-vicies-semel.") == ("69-vicies-semel", (69, 21, 0, 0))
    assert label_desig("Art. 126-viciesquater.") == ("126-viciesquater", (126, 24, 0, 0))


def test_unholdable_designation_is_reported_not_guessed():
    import pytest
    with pytest.raises(ValueError):
        label_desig("Art. 60-bis.4-bis.")


def _doc(name, text):
    return (f"<attachment><doc name='{name}'><mainBody><paragraph><content><p>{text}</p></content></paragraph>"
            "</mainBody></doc></attachment>")


def test_annexed_text_of_an_approval_decree():
    act = parse_act_xml(_xml(
        _art("art_1", "Articolo unico.", None, "E' approvato l'unito testo unico delle leggi di pubblica sicurezza."),
        "<attachments>" + _doc("Testo unico delle leggi di pubblica sicurezza-art. 1", "Art. 1.\nL'autorita' ...")
        + _doc("Testo unico delle leggi di pubblica sicurezza-art. 2", "Art. 2.\n((ARTICOLO ABROGATO DALLA L. 1 GENNAIO 1990, N. 1))")
        + _doc("Tabelle", "A B C") + "</attachments>"))
    assert act["approval_decree"]
    tu = act["annexes"]["Testo unico delle leggi di pubblica sicurezza"]
    assert [(a["label"], a["repealed"]) for a in tu] == [("1", False), ("2", True)]


def test_decree_with_own_articles_and_an_annex_is_not_an_approval_decree():
    act = parse_act_xml(_xml(
        "".join(_art(f"art_{i}", f"Art. {i}.", None, "1. Sono approvate le disposizioni contenute nell'allegato 1.")
                for i in range(1, 4)),
        "<attachments>" + _doc("Allegato 1-art. 84", "Art. 84.\nContrabbando ...") + "</attachments>"))
    assert not act["approval_decree"] and [a["label"] for a in act["annexes"]["Allegato 1"]] == ["84"]


def test_annex_article_whose_text_repeats_the_doc_name_is_a_stub():
    # D.P.R. 320/1954: "<p> Regolamento di polizia veterinaria- art. 38 ((PROVVEDIMENTO ABROGATO ...))</p>"
    act = parse_act_xml(_xml(
        _art("art_1", "Art. 1.", None, "E' approvato l'annesso regolamento di polizia veterinaria."),
        "<attachments>" + _doc("Regolamento di polizia veterinaria- art. 38", "Regolamento di polizia veterinaria- "
                               "art. 38 \n \n ((PROVVEDIMENTO ABROGATO DAL D.LGS. 5 AGOSTO 2022, N. 136))")
        + _doc("Regolamento di polizia veterinaria- art. 39", "Art. 39.\nI veicoli adibiti al trasporto ...")
        + "</attachments>"))
    reg = act["annexes"]["Regolamento di polizia veterinaria"]
    assert [(a["label"], a["repealed"]) for a in reg] == [("38", True), ("39", False)]
    assert reg[0]["text"].startswith("PROVVEDIMENTO ABROGATO")


def test_table_cells_are_kept_apart_from_the_text():
    # D.P.R. 115/2002, art. 302: a correspondence table inside the comma's content
    table = ("<table><tr><th><p>Testo unico</p></th><th><p>Norme previgenti</p></th></tr>"
             "<tr><td><p>art. 1</p></td><td><p>art. 52 disposizioni di attuazione del del codice</p></td></tr></table>")
    art = ('<article eId="art_302"><num>Art. 302.</num><paragraph><num>1.</num><content>'
           f"<p>Le disposizioni entrano in vigore il 1° luglio 2002.</p>{table}<p>Fine.</p></content></paragraph>"
           "<paragraph><content><p>----------</p><p>AGGIORNAMENTO (1)</p>"
           "<table><tr><td><p>nota nota</p></td></tr></table></content></paragraph></article>")
    a = parse_act_xml(_xml(art))["articles"][0]
    assert "Testo unico" not in a["text"]  # the text is unchanged
    assert a["table_cells"] == ["Testo unico", "Norme previgenti", "art. 1",
                                "art. 52 disposizioni di attuazione del del codice"]


def test_no_table_no_cells():
    a = parse_act_xml(_xml(_art("art_1", "Art. 1.", None, "Testo.")))["articles"][0]
    assert a["table_cells"] == []
