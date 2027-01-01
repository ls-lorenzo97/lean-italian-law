"""The Province of Bolzano from its own database, WeLex (tools/regions/bolzano.py)."""
import json
import collections
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "regions"))
import bolzano as BZ  # noqa: E402


def _version(work, lang, day, **more):
    return {"workFRBRuri": work, "expressionFRBRlanguage": lang, "expressionFRBRdate": day,
            "expressionFRBRuri": f"{work}/{lang}@{day}", "documentSubtype": "lp", "docTitle": "Difesa civica", **more}


def _listed(*works):
    return json.dumps({"count": len(works), "value": [{"workFRBRuri": w[0]["workFRBRuri"], "info": list(w)} for w in works]})


def test_of_each_act_the_last_italian_text_in_force_today_is_read():
    w = "/akn/it-bz/act/lp/pab/2010-02-04/3"
    got = BZ.chosen(_listed([_version(w, "ita", "2020-10-19"), _version(w, "deu", "2026-03-30"), _version(w, "ita", "2024-04-30"),
                             _version(w, "ita", "2027-06-01"), _version(w, "lld-badiot", "2025-01-01")]), "2027-01-01")
    assert [(a["uri"], a["work"], a["title"]) for a in got] == [(f"{w}/ita@2024-04-30", w, "Difesa civica")]


def test_acts_of_the_region_and_acts_without_an_italian_text_are_left_out():
    region, german = "/akn/it-32/act/reg/taa/1983-02-17/1", "/akn/it-bz/act/lp/pab/1951-08-12/1"
    assert BZ.chosen(_listed([_version(region, "ita", "1983-02-17")], [_version(german, "deu", "1951-08-12")]), "2027-01-01") == []


_AKN = ('<akomaNtoso xmlns="http://docs.oasis-open.org/legaldocml/ns/akn/3.0"><act name="act"><meta><identification source="#pab"><FRBRWork>'
        '<FRBRuri value="/akn/it-bz/act/{kind}/pab/{date}/{number}"/></FRBRWork></identification>'
        '<publication date="2012-10-16" name="B.U." showAs="Pubblicata nel B.U. 16 ottobre 2012, n. 42."/>\n      <notes source="#pab">{notes}</notes></meta>\n'
        '    <preface><p><docType>{named}</docType></p></preface>\n    {body}\n  </act>\n</akomaNtoso>')
_LP16 = '<ref href="/akn/it-bz/act/lp/pab/2012-10-11/16/!main#art_16__para_1">art. 16, comma 1, della  L.P. 11 ottobre 2012, n. 16</ref>'


def _note(i, text, of="cons"):
    return f'\n<note class="breket" refersTo="#consolidation" eId="note_{of}_{i}" marker="{i}">\n  <p>\n    {text}\n  </p>\n</note>'


def _ref(i, of="cons"):
    return f'\n      <noteRef href="#note_{of}_{i}" marker="{i}"/>\n    '


def _act(body, notes="", kind="lp", date="1988-11-17", number="48", named="Legge provinciale", pub="Pubblicata nel B.U. 16 ottobre 2012, n. 42.", title="Ordinamento"):
    return BZ.act_of(_AKN.format(kind=kind, date=date, number=number, named=named, notes=notes, body=body).replace("Pubblicata nel B.U. 16 ottobre 2012, n. 42.", pub),
                     {"work": f"/akn/it-bz/act/{kind}/pab/{date}/{number}", "title": title,
                      "uri": f"/akn/it-bz/act/{kind}/pab/{date}/{number}/ita@2026-10-02"})


def _article(num, *paragraphs, heading=""):
    return f"<article>\n  <num>{num}</num>\n  <heading>\n   {heading}</heading>\n{''.join(paragraphs)}</article>\n"


def _comma(num, text, notes=""):
    return f"<paragraph>\n  <num>{num}</num>\n  <content>\n    <p>\n      {text}{notes}</p>\n  </content>\n</paragraph>\n"


def test_an_act_has_the_key_and_the_days_of_the_source():
    law = _act(f"<body>{_article('Art. 1', _comma('(1)', 'La Provincia tutela il paesaggio.'), heading='(Finalità)')}</body>")
    assert {k: law[k] for k in ("key", "kind", "date", "number", "title", "pub", "version", "status", "status_note")} == {
        "key": "legge.provinciale.provincia.bolzano:1988-11-17;48", "kind": "legge.provinciale", "date": "1988-11-17", "number": "48",
        "title": "Ordinamento", "pub": "2012-10-16", "version": "2026-10-02", "status": "live", "status_note": ""}
    assert law["source"] == "https://welex.provinz.bz.it/it/documento/akn/it-bz/act/lp/pab/1988-11-17/48/ita@2026-10-02"  # the page for a reader
    art = law["parts"][0]["articles"][0]
    assert (art["n"], art["d"], art["h"], [(c["n"], c["t"]) for c in art["c"]]) == (
        "Art. 1", [1, 0, 0, 0], "Finalità", [("1.", "La Provincia tutela il paesaggio.")])


@pytest.mark.parametrize("named, kind", [
    ("Decreto del Presidente della Provincia", "decreto.presidente.provincia"),
    ("Decreto del Presidente della Giunta provinciale", "decreto.presidente.giunta.provinciale"),
    (" DECRETO DEL PRESIDENTE DELLA GIUNTA\n PROVINCIALE", "decreto.presidente.giunta.provinciale")])
def test_a_regulation_is_the_decree_that_its_heading_names(named, kind):
    law = _act(f"<body>{_article('Art. 1', _comma('(1)', 'Testo.'))}</body>", kind="reg", date="2012-01-12", number="3", named=named)
    assert (law["key"], law["kind"]) == (f"{kind}.provincia.bolzano:2012-01-12;3", kind)


def test_a_law_of_which_the_page_says_only_that_it_was_repealed():
    law = _act(f"<body>\n<paragraph>\n<content>\n<p>\n            (Abrogato dall'\n            {_LP16}\n            .)\n          </p>\n</content>\n</paragraph>\n</body>")
    assert (law["status"], law["status_note"], law["parts"]) == ("repealed", "Abrogato dall'art. 16, comma 1, della L.P. 11 ottobre 2012, n. 16.", [])


def test_an_article_and_a_comma_repealed_by_the_notes():
    notes = _note(1, f"L'art. 2 è stato inserito dall'art. 1 e successivamente abrogato dall'\n {_LP16}\n .") + _note(2, f"L'art. 3, comma 2, è stato abrogato dall'\n {_LP16}\n .")
    law = _act(f"<body>{_article('Art. 2', heading=_ref(5, 'info') + _ref(1))}"
               f"{_article('Art. 3', _comma('(1)', 'Resta.'), _comma('( 2 )', '', _ref(2)), _comma('(2-bis)', 'Resta anche questo.'))}</body>", notes)
    two, three = law["parts"][0]["articles"]
    gone = "è stato abrogato dall'art. 16, comma 1, della L.P. 11 ottobre 2012, n. 16."
    assert (two["x"], two["notes"], two["c"]) == (True, [f"L'art. 2 è stato inserito dall'art. 1 e successivamente abrogato dall'{gone.split(chr(39))[1]}"], [])
    assert [(c["n"], c["t"], c.get("x"), c.get("notes")) for c in three["c"]] == [
        ("1.", "Resta.", None, None), ("2.", "", True, [f"L'art. 3, comma 2, {gone}"]), ("2-bis.", "Resta anche questo.", None, None)]
    assert not three.get("x") and law["status"] == "live"


def _articles(law, part=0):
    return law["parts"][part]["articles"]


def test_the_words_around_a_link_are_joined_as_printed_and_the_link_keeps_its_place():
    body = _comma("(1)", 'Ai sensi dell\'\n      <ref href="/akn/it-bz/act/lp/pab/1988-11-17/48/!main#art_15">articolo 15</ref>\n      -bis, e del\n      '
                         '<ref href="/akn/it-bz/act/lp/pab/1993-10-22/17/!main">decreto</ref>\n      , si provvede.')
    c = _articles(_act(f"<body>{_article('Art. 1', body)}</body>"))[0]["c"][0]
    assert c["t"] == "Ai sensi dell'articolo 15-bis, e del decreto, si provvede."
    assert [c["t"][s:e] for s, e, _ in c["r"]] == ["articolo 15", "decreto"] and c["r"][0][2].endswith("/48/!main#art_15")


def test_a_list_has_one_item_on_a_line_with_its_letter():
    point = "<point>\n<num>{}</num>\n<content>\n<p>{}</p>\n</content>\n</point>\n"
    text = ("<paragraph>\n<num>(1)</num>\n<alinea>\n<content>\n<p>Le seguenti prestazioni:</p>\n</content>\n</alinea>\n<list>\n"
            + point.format("a)", "cessione di immobili;") + point.format("b)", _ref(1)) + point.format("c)", "permuta.") + "</list>\n</paragraph>")
    law = _act(f"<body>{_article('Art. 1', text)}</body>", _note(1, f"La lettera b) è stata abrogata dall'\n{_LP16}\n."))
    c = _articles(law)[0]["c"][0]
    assert c["t"] == "Le seguenti prestazioni:\na) cessione di immobili;\nb)\nc) permuta." and not c.get("x") and len(c["notes"]) == 1


def test_a_heading_that_stands_for_several_repealed_articles():
    law = _act(f"<body>{_article('Art. 7-10.' + _ref(1))}{_article('Art. 11', _comma('(1)', 'Resta.'))}</body>",
               _note(1, f"Abrogati dall'\n{_LP16}\n."))
    assert [(a["n"], a["d"][0], a.get("x"), len(a["c"])) for a in _articles(law)] == [
        ("Art. 7", 7, True, 0), ("Art. 8", 8, True, 0), ("Art. 9", 9, True, 0), ("Art. 10", 10, True, 0), ("Art. 11", 11, None, 1)]


def test_an_amendment_that_the_source_only_sums_up_has_no_text():
    notes = _note(1, "Modifica l'art. 6 della L.P. 3 gennaio 1986, n. 1.")
    law = _act(f"<body>{_article('Art. 62', heading=_ref(1))}{_article('Art. 63', _comma('(1)', '', _ref(1)), _comma('(2)', 'Resta.'))}</body>", notes)
    one, two = _articles(law)
    assert (one["omissis"], one["c"], one.get("x")) == (True, [], None)
    assert [(c["n"], c.get("omissis"), c.get("x")) for c in two["c"]] == [("1.", True, None), ("2.", None, None)]


@pytest.mark.parametrize("before, after, commi", [
    # l.p. 25/1976, art. 39; l.p. 6/2015, art. 5; l.p. 9/2018, artt. 61-bis and 104; l.p. 17/1993, art. 14
    ("La presente legge è urgente.", [], [("", "La presente legge è urgente.")]),
    ("La contrattazione è disciplinata.", [("(2)", "Resta.")], [("1.", "La contrattazione è disciplinata."), ("2.", "Resta.")]),
    ("", [("(1)", "Il vincolo è breve."), ("(2)", "È prorogato."), "3. Il decorso è sospeso."],
     [("1.", "Il vincolo è breve."), ("2.", "È prorogato."), ("3.", "Il decorso è sospeso.")]),
    ("", [("(1)", "Il comma 1 è così sostituito:"), "“2. In territori sottoposti a vincolo.”", ("(2)", "Resta.")],
     [("1.", "Il comma 1 è così sostituito:\n“2. In territori sottoposti a vincolo.”"), ("2.", "Resta.")]),
    ("", [("(1)", "Sono indicati:"), "a) la ripartizione;"], [("1.", "Sono indicati:\na) la ripartizione;")]),
])
def test_text_that_stands_outside_the_numbered_commi(before, after, commi):
    loose = "<alinea>\n<content>\n<p>{}</p>\n</content>\n</alinea>\n"
    kids = ([loose.format(before)] if before else []) + [loose.format(x) if isinstance(x, str) else _comma(*x) for x in after]
    law = _act(f"<body>{_article('Art. 1', *kids)}</body>")
    assert [(c["n"], c["t"]) for c in _articles(law)[0]["c"]] == commi


def test_an_annex_is_a_part_of_its_own():
    annex = ("<title>\n<heading>\nAllegato A<eol/>\n(articolo 66, comma 1)</heading>\n<alinea>\n<content>\n<p>Interventi non soggetti:</p>\n</content>\n</alinea>\n"
             "<list>\n<point>\n<num>A1)</num>\n<content>\n<p>opere interne.</p>\n</content>\n</point>\n</list>\n</title>")
    law = _act(f"<body>{_article('Art. 1', _comma('(1)', 'Testo.'))}{annex}</body>")
    a = _articles(law, 1)[0]
    assert (law["parts"][1]["name"], a["doc"], a["d"], a["h"]) == ("Allegato A", True, None, "(articolo 66, comma 1)")
    assert [c["t"] for c in a["c"]] == ["Interventi non soggetti:\nA1) opere interne."] and len(_articles(law)) == 1


def test_a_sign_that_the_file_puts_on_a_line_of_its_own_joins_the_words_again():
    # l.p. 17/1993, artt. 16 and 2-bis
    c = _articles(_act(f"<body>{_article('Art. 16', _comma('(1)', chr(10).join(['ai sensi dell’', ' articolo 15', ' -bis', ' , comma ', ' 1', ' , una somma di euro', ' 500', ',00.'])))}</body>"))
    assert c[0]["c"][0]["t"] == "ai sensi dell’articolo 15-bis, comma 1, una somma di euro 500,00."


def test_a_number_cut_from_its_bracket():
    # l.p. 9/2018, art. 40
    law = _act(f"<body>{_article('Art. 40', _comma('(1)', 'Resta.'), _comma('(1-ter', ') Nella formazione di tale graduatoria.'))}</body>")
    assert [(c["n"], c["t"]) for c in _articles(law)[0]["c"]] == [("1.", "Resta."), ("1-ter.", "Nella formazione di tale graduatoria.")]


@pytest.mark.parametrize("heading, d, name", [
    ("65-quinquies (Costituzione dell'azienda sanitaria)", [65, 5, 0, 0], "Costituzione dell'azienda sanitaria"),  # l.p. 7/2001
    ("Art 29-bis (Dati aperti e loro riutilizzo)", [29, 2, 0, 0], "Dati aperti e loro riutilizzo"),  # l.p. 17/1993
])
def test_an_article_with_its_number_in_the_heading(heading, d, name):
    text = f"<article>\n<heading>\n{heading}\n{_ref(1, 'info')}</heading>\n{_comma('(1)', 'Testo.')}</article>"
    a = _articles(_act(f"<body>{text}</body>"))[0]
    assert (a["d"], a["h"], len(a["c"])) == (d, name, 1)


def test_an_article_with_its_heading_beside_the_number():
    a = _articles(_act(f"<body>{_article('Art. 9 (Strutture immobiliari)', _comma('(1)', 'Testo.'))}</body>"))[0]
    assert (a["n"], a["d"], a["h"]) == ("Art. 9", [9, 0, 0, 0], "Strutture immobiliari")


@pytest.mark.parametrize("href, key, place", [
    ("/akn/it-bz/act/lp/pab/2017-08-07/12/!main#art_36__para_1__point_f", "legge.provinciale.provincia.bolzano:2017-08-07;12", "art_36-com1"),
    ("/akn/it-bz/act/lp/pab/2017-08-07/12/!main#art_9-quinquies__para_9-bis", "legge.provinciale.provincia.bolzano:2017-08-07;12", "art_9quinquies-com9bis"),
    ("/akn/it-bz/act/lp/pab/2017/12/!main", "legge.provinciale.provincia.bolzano:2017-08-07;12", ""),
    ("/akn/it-bz/act/lp/pab/2017-08-07/12/!main#para_3", "legge.provinciale.provincia.bolzano:2017-08-07;12", ""),
    ("/akn/it-bz/act/reg/pab/1996-06-25/21/!main#art_2__heading", "decreto.presidente.giunta.provinciale.provincia.bolzano:1996-06-25;21", "art_2"),
    ("/akn/it/act/legge/stato/1990-08-07/241/ita@/!main#art_4__para_1", "legge:1990-08-07;241", "art_4-com1"),
    ("/akn/it/act/decreto_legislativo/stato/1992-12-30/502/ita@/!main#art_9-ter", "decreto.legislativo:1992-12-30;502", "art_9ter"),
    ("/akn/it-bz/act/del/pab/2013-07-08/1020/!main", "@outside", ""),
    ("/akn/it/judgment/ordinanza/cost/1999-07-01/273/ita@/!main", "@outside", ""),
    ("#art_9__para_2", "@self", "art_9-com2"),
])
def test_the_links_of_the_source_name_the_act_and_the_article(monkeypatch, href, key, place):
    import region_refs as RR
    law, decree = "legge.provinciale.provincia.bolzano:2017-08-07;12", "decreto.presidente.giunta.provinciale.provincia.bolzano:1996-06-25;21"
    monkeypatch.setattr(RR, "REG", {"dn": {("provincia.bolzano", "2017-08-07", "12"): law}, "yn": {("provincia.bolzano", "2017", "12"): [law]},
                                    "rdn": {("provincia.bolzano", "1996-06-25", "21"): decree}, "ryn": {}})
    state = {("legge", "1990-08-07", "241"): "legge:1990-08-07;241", ("decreto.legislativo", "1992-12-30", "502"): "decreto.legislativo:1992-12-30;502"}
    monkeypatch.setattr(RR.R, "resolve_key", lambda kind, date, year, n: state.get((kind, date, n)))
    assert RR.href_hook(href)[:2] == (key, place)


def _gazette(kind, date, number, text="Testo come pubblicato."):
    return {"key": f"{kind}.provincia.bolzano:{date};{number}", "kind": kind, "date": date, "number": number, "status": "", "status_note": "testo originario",
            "source": "https://www.gazzettaufficiale.it/x", "gu": {"code": "012R0001"},
            "parts": [{"name": "", "articles": [{"n": "Art. 1", "d": [1, 0, 0, 0], "h": "", "c": [{"n": "1.", "t": text, "r": []}]}]}]}


def test_the_gazette_gives_the_acts_and_the_words_that_the_database_lacks():
    full = _act(f"<body>{_article('Art. 1', _comma('(1)', 'Testo in vigore.'))}</body>")
    summed_up = _act("<body><alinea><content><p>(reca modifiche alla L.P. n. 2/1977)</p></content></alinea></body>", date="2002-07-26", number="11")
    repealed = _act(f"<body><paragraph><content><p>(Abrogato dall'{_LP16}.)</p></content></paragraph></body>", date="2001-01-05", number="1")
    decree = _act(f"<body>{_article('Art. 1', _comma('(1)', 'Testo.'))}</body>", kind="reg", date="2012-01-12", number="3", named="Decreto del Presidente della Provincia")
    gazette = [_gazette("legge.provinciale", "1988-11-17", "48"), _gazette("legge.provinciale", "2002-07-26", "11"), _gazette("legge.provinciale", "2001-01-05", "1"),
               _gazette("regolamento.provinciale", "2012-01-13", "3"),  # the Gazette is a day out
               _gazette("decreto.presidente.provincia", "2002-07-26", "11")]
    got = BZ.with_gazette([full, summed_up, repealed, decree], gazette)
    assert [(a["key"].split(".provincia.bolzano:")[0], a["key"].split(":")[1], a["status"], a.get("text"), [p["articles"][0]["c"][0]["t"] for p in a["parts"]]) for a in got] == [
        ("legge.provinciale", "1988-11-17;48", "live", None, ["Testo in vigore."]),
        ("legge.provinciale", "2002-07-26;11", "live", "originale (Gazzetta Ufficiale, 3a Serie Speciale)", ["Testo come pubblicato."]),
        ("legge.provinciale", "2001-01-05;1", "repealed", None, []),
        ("decreto.presidente.provincia", "2012-01-12;3", "live", None, ["Testo."]),
        ("decreto.presidente.provincia", "2002-07-26;11", "", None, ["Testo come pubblicato."])]
    assert not any("text_missing" in a for a in got)


def test_an_act_that_the_source_only_sums_up_keeps_its_note():
    law = _act("<body><alinea><content><p>Disposizioni (reca modifiche alla L.P. n. 2/1977)</p></content></alinea></body>")
    assert (law["status"], law["parts"], law["text_missing"]) == ("live", [], "la fonte riporta solo un riassunto dell'atto")


@pytest.mark.parametrize("words, status, note, missing", [
    ("abrogata dall'art. 41 della  L.P. 21 aprile 2017, n. 3", "repealed", "Abrogata dall'art. 41 della L.P. 21 aprile 2017, n. 3.", None),
    ("abroagato dall'art. 8 del D.P.G.P. 3 maggio 1990, n. 9", "repealed", "Abrogato dall'art. 8 del D.P.G.P. 3 maggio 1990, n. 9.", None),
    ("tacitamente abrogato con D.P.G.P. 3 maggio 1990, n. 9", "repealed", "Tacitamente abrogato con D.P.G.P. 3 maggio 1990, n. 9.", None),
    ("revocato con D.P.G.P. 3 maggio 1990, n. 9", "repealed", "Abrogato (revocato) con D.P.G.P. 3 maggio 1990, n. 9.", None),
    # the site keeps the title and not the text, and does not say that the act was repealed
    ("testo non pi\u00f9 attuale", "", "testo non pi\u00f9 attuale", "la fonte segna il testo come non pi\u00f9 attuale e non lo riporta"),
    ("Texto non pi\u00fa attuale;", "", "Texto non pi\u00fa attuale", "la fonte segna il testo come non pi\u00f9 attuale e non lo riporta"),
    ("legge non riportata in quanto di contenuto esclusivamente finanziario", "", "legge non riportata in quanto di contenuto esclusivamente finanziario",
     "la fonte non riporta le leggi di contenuto solo finanziario"),
    ("con sentenza della Corte Costituzionale n. 340 del 2009 \u00e8 stata dichiarata la sua illegittimit\u00e0 costituzionale", "",
     "con sentenza della Corte Costituzionale n. 340 del 2009 \u00e8 stata dichiarata la sua illegittimit\u00e0 costituzionale", "la fonte riporta solo un riassunto dell'atto"),
    ("abroga il D.P.G.P. 3 maggio 1990, n. 9", "live", "", "la fonte riporta solo un riassunto dell'atto"),
])
def test_what_the_line_on_the_publication_says_of_an_old_act(words, status, note, missing):
    pub = f"(pubblicata nel B.U. 31 agosto 1951, n. 28; {words})"
    law = _act(f"<body><alinea><content><p>Ordinamento {pub}</p></content></alinea></body>", pub=pub)
    assert (law["status"], law["status_note"], law["parts"], law.get("text_missing")) == (status, note, [], missing)


def test_the_gazette_gives_the_words_of_an_act_that_the_site_calls_not_current():
    law = _act("<body/>", date="1988-11-17", number="48", pub="(pubblicata nel B.U. 31 agosto 1988, n. 28; testo non pi\u00f9 attuale)")
    got, = BZ.with_gazette([law], [_gazette("legge.provinciale", "1988-11-17", "48")])
    assert (got["status"], got["parts"][0]["articles"][0]["c"][0]["t"], "text_missing" in got) == ("", "Testo come pubblicato.", False)


def test_a_law_whose_title_is_followed_by_its_repeal_is_gone():
    body = ("<body><alinea><content><p>Norme per la protezione della flora alpina</p></content></alinea><paragraph><content><p>\n(abrogata dall'\n"
            "<ref href=\"/akn/it-bz/act/lp/pab/2010-05-12/6/!main#art_36\">art. 36, comma 1, lettera a), della L.P. 12 maggio 2010, n. 6</ref>\n)</p></content></paragraph></body>")
    law = _act(body)
    assert (law["status"], law["status_note"]) == ("repealed", "Abrogata dall'art. 36, comma 1, lettera a), della L.P. 12 maggio 2010, n. 6.")
    law = _act("<body><alinea><content><p>Costituzione di un fondo</p><p>(legge abrogata dall'art. 3 della L.P. 10 dicembre 2007, n. 13)</p></content></alinea></body>")
    assert (law["status"], law["status_note"]) == ("repealed", "Abrogata dall'art. 3 della L.P. 10 dicembre 2007, n. 13.")
    of_another = _act("<body><alinea><content><p>Norme sulla flora</p><p>(modifica la L.P. 28 giugno 1972, n. 13, abrogata dall'art. 36 della L.P. 12 maggio 2010, n. 6)</p></content></alinea></body>")
    assert of_another["status"] == "live"


def test_a_decree_whose_title_ends_with_its_repeal_is_gone_and_not_when_the_repeal_is_of_the_law_it_names():
    words = "Regolamento di esecuzione della legge provinciale 24 luglio 1957, n. 8 ({} dall'art. 9 del D.P.P. 22 ottobre 2007, n. 56)"
    own, of_the_law = (_act(f"<body><alinea><content><p>{words.format(w)}</p></content></alinea></body>", kind="reg",
                            named="Decreto del Presidente della Giunta provinciale") for w in ("abrogato", "abrogata"))
    assert (own["status"], own["status_note"]) == ("repealed", "Abrogato dall'art. 9 del D.P.P. 22 ottobre 2007, n. 56.")
    assert of_the_law["status"] == "live"


@pytest.mark.parametrize("words, kind, named", [
    # no space before the bracket (d.P.P. 14/2003), and a line on the publication left in German (l.p. 48/1975)
    ("Riconoscimento delle qualifiche(abrogato dall'art. 12 del D.P.P. n. 41/2007)", "reg", "Decreto del Presidente della Provincia"),
    ("Impianti depurativi (kundgemacht im A.Bl. vom 23. September 1975, Nr. 46; abrogata dall'art. 60 della L.P. 18 giugno 2002, n. 8)", "lp", "Legge provinciale")])
def test_the_repeal_of_the_whole_act_in_odd_places(words, kind, named):
    law = _act(f"<body><alinea><content><p>{words.replace(' (kund', '</p><p>(kund')}</p></content></alinea></body>", kind=kind, named=named)
    assert (law["status"], law["status_note"][:20]) == ("repealed", words[words.index("abrogat"):][:20].capitalize())


def test_the_line_on_the_publication_may_be_only_in_the_text():
    body = ("<body><alinea><content><p>Fissazione della quota base</p><p>(pubblicato nel B.U. 24. gennaio 1984, n. 4; testo non pi\u00f9 attuale)</p>"
            "</content></alinea></body>")
    law = _act(body, pub="Pubblicato nel B.U. 19 dicembre 1983, n. 4")
    assert (law["status"], law["status_note"]) == ("", "testo non pi\u00f9 attuale")


def test_the_only_article_keeps_its_heading_apart():
    law = _act("<body><article><heading>Articolo unico<eol/>Regolamento di esecuzione</heading>" + _comma("(1)", "Testo.") + "</article></body>", kind="reg",
               named="Decreto del Presidente della Giunta provinciale")
    (a,), = [part["articles"] for part in law["parts"]]
    assert (a["n"], a["d"], a["h"], a["c"][0]["t"]) == ("Articolo unico", [1, 0, 0, 0], "Regolamento di esecuzione", "Testo.")


def test_an_act_listed_twice_is_held_once():
    of = "/akn/it-bz/act/reg/pab/"
    listed = [{"work": of + w, "uri": f"{of}{w}/ita@2011-06-30", "title": ""} for w in (
        "1996-06-26/31_2.0", "1996-06-26/31", "1990-12-03/nn", "2006-09-14/213_1.4", "1998-10-20/207_1.5.", "1976-01-14/3_dpgp", "2003-02-13/23_1.4_dpgp")]
    got = BZ.once(listed)
    assert [(a["work"].split("/")[-1], BZ.number_of(a["work"])) for a in got] == [
        ("31", "31"), ("213_1.4", "213/1.4"), ("207_1.5.", "207/1.5"), ("3_dpgp", "3"), ("23_1.4_dpgp", "23/1.4")]


def test_an_act_kept_under_a_wrong_day_too_is_held_under_its_own():
    # "17 settembre 1973, n. 57" and "4 dicembre 1996, n. 47", as the other acts cite them
    of = "/akn/it-bz/act/"
    listed = [{"work": of + w, "uri": f"{of}{w}/ita@2011-06-30", "title": ""} for w in (
        "lp/pab/1973-09-17/57", "lp/pab/1973-09-27/57", "reg/pab/1996-12-03/47", "reg/pab/1996-12-04/47", "reg/pab/1996-08-23/31", "reg/pab/1996-06-26/31")]
    assert [a["work"].removeprefix(of) for a in BZ.once(listed)] == ["lp/pab/1973-09-17/57", "reg/pab/1996-12-04/47", "reg/pab/1996-08-23/31", "reg/pab/1996-06-26/31"]


def test_of_two_acts_with_one_number_in_a_year_the_gazette_gives_its_words_to_the_one_of_that_day():
    def decree(date, body):
        return _act(f"<body>{body}</body>", kind="reg", date=date, number="5", named="Decreto del Presidente della Giunta provinciale")

    bare = "<alinea><content><p>Modifica (reca modifiche al D.P.G.P. n. 2/1977)</p></content></alinea>"
    gazette = [_gazette("decreto.presidente.provincia", "2000-02-25", "5")]
    got = BZ.with_gazette([decree("2000-02-25", bare), decree("2000-09-22", bare)], gazette)
    assert [(a["date"], bool(a["parts"])) for a in got] == [("2000-02-25", True), ("2000-09-22", False)]
    got = BZ.with_gazette([decree("2000-02-26", bare), decree("2000-09-22", bare)], gazette)  # no telling which of the two it is
    assert [(a["date"], bool(a["parts"])) for a in got] == [("2000-02-26", False), ("2000-09-22", False)]


def test_an_act_of_the_gazette_with_no_articles_gives_no_words():
    """The pages with Italian and German in two columns, of which no article was read (l.p. 11/2002)."""
    law = _act("<body><alinea><content><p>(reca modifiche alla L.P. n. 2/1977)</p></content></alinea></body>", date="2002-07-26", number="11")
    got, = BZ.with_gazette([law], [{**_gazette("legge.provinciale", "2002-07-26", "11"), "parts": [{"name": "", "articles": []}]}])
    assert (got["parts"], got["text_missing"], "gu" in got) == ([], "la fonte riporta solo un riassunto dell'atto", False)


def test_the_title_has_no_space_around_it():
    law = _act(f"<body>{_article('Art. 1', _comma('(1)', 'Testo.'))}</body>", title=" Norme  sulla\u00a0flora ")
    assert law["title"] == "Norme sulla flora"


@pytest.mark.parametrize("num, got", [
    ("Art. 35/septies", [("Art. 35-septies", [35, 7, 0, 0])]),
    ("Art. 8/bis (Disposizione transitoria)", [("Art. 8-bis", [8, 2, 0, 0])]),
    ("Art. 12 \u2013 Art. 13", [("Art. 12", [12, 0, 0, 0]), ("Art. 13", [13, 0, 0, 0])]),
    ("Art. 20 e 21", [("Art. 20", [20, 0, 0, 0]), ("Art. 21", [21, 0, 0, 0])]),
    ("Art. 40/41", [("Art. 40", [40, 0, 0, 0]), ("Art. 41", [41, 0, 0, 0])]),
    ("Art. 25-26-27-28", [(f"Art. {n}", [n, 0, 0, 0]) for n in (25, 26, 27, 28)]),
    ("Art. 3, 5 e 7/bis", [("Art. 3", [3, 0, 0, 0]), ("Art. 5", [5, 0, 0, 0]), ("Art. 7-bis", [7, 2, 0, 0])]),
    ("Art. 20 e 25", [("Art. 20", [20, 0, 0, 0]), ("Art. 25", [25, 0, 0, 0])]),
    ("Art. 10 .", [("Art. 10", [10, 0, 0, 0])]),
    ("Articolo unico", [("Articolo unico", [1, 0, 0, 0])]),
    ("Art. 53-bis.1 (Equiparazione di diplomi)", [("Art. 53-bis.1", [53, 2, 1, 0])]),
    ("Art. 41.1 (Definizione dei requisiti)", [("Art. 41.1", [41, 0, 1, 0])]),
    ("Art. 24)", [("Art. 24", [24, 0, 0, 0])]),
    ("Articolo 34 (Abrogazioni)", [("Art. 34", [34, 0, 0, 0])]),
    ("Art .7 (Principio)", [("Art. 7", [7, 0, 0, 0])]),
    ("Art. 1. Modifica della legge provinciale 16 novembre 2007, n. 12", [("Art. 1", [1, 0, 0, 0])]),
    ("Art. 4a) Musei provinciali", [("Art. 4a) Musei provinciali", None)]),
    ("A rt. 6 - bis (Alienazione di partecipazioni)", [("Art. 6-bis", [6, 2, 0, 0])]),
    ("Art. 16 - Art. 17/bis", [("Art. 16", [16, 0, 0, 0]), ("Art. 17", [17, 0, 0, 0]), ("Art. 17-bis", [17, 2, 0, 0])]),
])
def test_numbers_of_articles_as_the_old_laws_write_them(num, got):
    law = _act(f"<body>{_article(num + _ref(1))}</body>", _note(1, "Abrogati dall'art. 1 della L.P. 2 maggio 1988, n. 10."))
    assert [(a["n"], a["d"]) for a in _articles(law)] == got


def test_a_comma_put_in_later_is_numbered_with_a_slash():
    law = _act(f"<body>{_article('Art. 7', _comma('(1)', 'Uno.'), _comma('(1/bis)', 'Due.'), _comma('(1/ter)', 'Tre.'))}</body>")
    assert [(c["n"], c["t"]) for c in _articles(law)[0]["c"]] == [("1.", "Uno."), ("1-bis.", "Due."), ("1-ter.", "Tre.")]


CLOSING = ["La presente legge \u00e8 dichiarata urgente ai sensi dell'articolo 55 dello Statuto speciale. \u00c8 fatto obbligo a chiunque spetti di osservarla.",
           "La presente legge sar\u00e0, pubblicata nel Bollettino Ufficiale della Regione. \u00c8 fatto obbligo a chiunque spetti di osservarla."]


@pytest.mark.parametrize("closing", CLOSING)
def test_the_closing_words_of_a_law_are_not_those_of_its_repealed_last_article(closing):
    words = f"<content><p>{closing}</p></content>"
    law = _act(f"<body>{_article('Art. 57-58' + _ref(1), words)}</body>", _note(1, "Abrogati dall'art. 25 della L.P. 13 febbraio 1997, n. 4."))
    assert [(a["n"], a.get("x"), a["c"]) for a in _articles(law)] == [("Art. 57", True, []), ("Art. 58", True, [])]
    law = _act(f"<body>{_article('Art. 14' + _ref(1), words)}</body>", _note(1, "L'art. 14 \u00e8 stato abrogato dall'art. 33 della L.P. 2 ottobre 2006, n. 9."))
    assert [(a["n"], a.get("x"), a["c"]) for a in _articles(law)] == [("Art. 14", True, [])]
    law = _act(f"<body>{_article('Art. 14' + _ref(1), words)}</body>", _note(1, "Modifica l'art. 3 della L.P. 2 ottobre 2006, n. 9."))
    assert [(a.get("x"), a.get("omissis")) for a in _articles(law)] == [(None, True)]
    law = _act(f"<body>{_article('Art. 14', words)}</body>")  # an article of its own: "Art. 14 (Clausola d'urgenza)"
    assert [(a.get("x"), a.get("omissis"), len(a["c"])) for a in _articles(law)] == [(None, None, 1)]


def test_an_article_in_brackets_was_annulled():
    law = _act(f"<body>{_article('[Art. 20', _comma('(1)', 'I procedimenti saranno estinti.'), _comma('(2)', 'Sono cancellate le annotazioni.]' + _ref(1)))}</body>",
               _note(1, "La Corte costituzionale ha deciso con sentenza 25 maggio 1963, n. 87, che sono illegittime le norme contenute nell'art. 20."))
    a = _articles(law)[0]
    assert (a["n"], a["d"], a["x"]) == ("Art. 20", [20, 0, 0, 0], True)
    assert a["notes"] == ["La Corte costituzionale ha deciso con sentenza 25 maggio 1963, n. 87, che sono illegittime le norme contenute nell'art. 20."]


def test_a_chapter_that_was_repealed_leaves_its_articles_out():
    """L.p. 34/1987: under "CAPO I" stands no article, the next chapter begins with article 6, and a note that no word points at says
    that the chapter was repealed."""
    note = "Il capo I \u00e8 stato abrogato dall'art. 22, comma 1, lettera c), della L.P. 12 dicembre 2011, n. 14."
    body = ("<body>{}<chapter><num>CAPO I</num><heading>Funzioni</heading></chapter><chapter><num>CAPO II</num><heading>Norme</heading>" + _article("Art. 6", _comma("(1)", "Resta.")) + "</chapter></body>")
    got = lambda law: [(a["n"], a["d"][0], a.get("x"), a.get("notes")) for a in _articles(law)]  # noqa: E731
    gone = [(f"Art. {n}", n, True, [note]) for n in range(1, 6)]
    assert got(_act(body.format(""), _note(1, note))) == gone + [("Art. 6", 6, None, None)]
    first = _article("Art. 1", _comma("(1)", "Uno."))
    assert got(_act(body.format(first), _note(1, note))) == [("Art. 1", 1, None, None)] + gone[1:] + [("Art. 6", 6, None, None)]
    assert got(_act(body.format(""), _note(1, "Il capo II \u00e8 stato modificato."))) == [("Art. 6", 6, None, None)]


@pytest.mark.parametrize("name, note", [
    ("CAPO III", "Il capo III del titolo II \u00e8 stato abrogato dall'art. 10, comma 1, del D.P.P. 16 dicembre 2014, n. 32."),
    ("Titolo I", "Il Titolo I \u00e8 stato abrogato dall'art. 57, comma 1, del D.P.P. 13 gennaio 2020, n. 4."),
    ("Sezione V<eol/>Centro di assistenza", "Capo II, sezione V, \u00e8 stato abrogato dall'art. 1, comma 1, lettera e), del D.P.P. 7 gennaio 2016, n. 1."),
    ("Titolo I<eol/>Esame di Stato", "Il titolo I del capo III \u00e8 stato abrogato dall'art. 5, comma 1, della L.P. 26 settembre 2014, n. 8.")])
def test_a_repealed_chapter_may_have_its_number_in_the_heading(name, note):
    body = (_article("Art. 24", _comma("(1)", "Uno.")) + f"<chapter><heading>{name}{_ref(1)}</heading></chapter><chapter><heading>Sezione VI</heading>"
            + _article("Art. 27", _comma("(1)", "Resta.")) + "</chapter>")
    got = [(a["n"], a.get("x"), a.get("notes")) for a in _articles(_act(f"<body>{body}</body>", _note(1, note)))]
    assert got == [("Art. 24", None, None), ("Art. 25", True, [note]), ("Art. 26", True, [note]), ("Art. 27", None, None)]


@pytest.mark.parametrize("num, text, got", [
    ("(2)(3)", "", ["2.", "3."]), ("(2) (3) (4)", "", ["2.", "3.", "4."]), ("(2) - (5)", "", ["2.", "3.", "4.", "5."]), ("(2) \u2013 (4)", "", ["2.", "3.", "4."]),
    ("(2) (4)", "-", ["2.", "3.", "4."]), ("(2-quater) - (2-sexies)", "", ["2-quater.", "2-quinquies.", "2-sexies."])])
def test_one_number_may_stand_for_several_commi(num, text, got):
    note = "Abrogati dall'art. 28 della L.P. 10 agosto 1995, n. 16."
    law = _act(f"<body>{_article('Art. 5', _comma('(1)', 'Uno.'), _comma(num + _ref(1), text), _comma('(8)', 'Resta.'))}</body>", _note(1, note))
    assert [(c["n"], c["t"], c.get("x"), c.get("notes")) for c in _articles(law)[0]["c"]] == (
        [("1.", "Uno.", None, None)] + [(n, "", True, [note]) for n in got] + [("8.", "Resta.", None, None)])


def test_what_was_suppressed_is_repealed():
    law = _act(f"<body>{_article('Art. 2', _comma('(1)', '', _ref(1)), _comma('(2)', 'Resta.'))}</body>", _note(1, "Soppresso dall'art. 3 della L.P. 15 aprile 1991, n. 11."))
    assert [c.get("x") for c in _articles(law)[0]["c"]] == [True, None]


def test_a_note_is_of_the_place_it_names():
    """In the file of l.p. 58/1988 the signs point some notes too far on: comma 5 of article 1, which has no words, points at a note on
    article 6, and the note on its repeal stands at article 2."""
    notes = "".join(_note(i, t) for i, t in enumerate([
        "L'art. 6, comma 2, \u00e8 stato aggiunto dall'art. 55, comma 2, della L.P. 11 luglio 2018, n. 10.",
        "L'art. 1, comma 2, \u00e8 stato abrogato dall'art. 75, comma 1, lettera d), della L.P. 2 dicembre 2019, n. 12.",
        "L'art. 41 \u00e8 stato prima sostituito dall'art. 6, comma 3, della L.P. 13 novembre 2009, n. 10, e poi abrogato dall'art. 11, comma 7, lettera d), della L.P. 19 luglio 2013, n. 11.",
        "L'art. 9, comma 4, \u00e8 stato abrogato dall'art. 1 della L.P. 2 maggio 1988, n. 10.",
        "L'art. 2, comma 19, della L.P. 12 dicembre 2011, n. 14, ha sostituito la denominazione."], 1))
    law = _act("<body>" + _article("Art. 1", _comma("(1)", "Uno."), _comma("(2)", "", _ref(1))) + _article("Art. 2", _comma("(1)", "Due.", _ref(2) + _ref(5)))
               + _article("Art. 6", _comma("(1)", "Sei.", _ref(4)), _comma("(2)", "Sette.")) + _article("Art. 41") + _article("Art. 43", _comma("(1)", "", _ref(3))) + "</body>", notes)
    one, two, six, a41, a43 = _articles(law)
    assert (one["c"][1].get("x"), one["c"][1].get("omissis")) == (True, None) and one["c"][1]["notes"][0].startswith("L'art. 1, comma 2, \u00e8 stato abrogato")
    assert [t[:15] for t in two["c"][0]["notes"]] == ["L'art. 2, comma"]  # of another law's article 2
    assert six["c"][0]["notes"][0].startswith("L'art. 9, comma 4")  # the act has no such place: the sign is all there is to go by
    assert six["c"][1]["notes"][0].startswith("L'art. 6, comma 2") and not six["c"][1].get("x")
    assert a41["x"] and "L.P. 19 luglio 2013" in a41["notes"][0]
    assert (a43["c"][0].get("x"), a43["c"][0].get("omissis"), a43["c"][0].get("notes")) == (None, True, None)


def test_a_note_on_a_repeal_stays_where_there_are_no_words():
    """"L'art. 6, comma 1, ..." said of comma 1 of article 3: a slip in the note, as article 6 has its words."""
    law = _act(f"<body>{_article('Art. 3', _comma('(1)', '', _ref(1)))}{_article('Art. 6', _comma('(1)', 'Sei.'))}</body>",
               _note(1, "L'art. 6, comma 1, \u00e8 stato abrogato dall'art. 1 della L.P. 2 maggio 1988, n. 10."))
    three, six = _articles(law)
    assert three["c"][0]["x"] and not six["c"][0].get("x") and not six["c"][0].get("notes")


def test_an_article_that_a_law_writes_into_another_is_no_article_of_its_own():
    """l.p. 1/2011, art. 4: the file puts the new art. 8 of l.p. 5/2001 among the words of the comma."""
    quoted = ("<p>L'articolo 8 della legge provinciale 19 febbraio 2001, n. 5, \u00e8 cos\u00ec sostituito:</p><p><mod>\u201c<quotedStructure>"
              + _article("Art. 8", _comma("1.", "I maestri di sci si iscrivono.")) + "</quotedStructure>\u201d</mod></p>")
    law = _act("<body>" + _article("Art. 4", '<paragraph eId="p"><num eId="n">(1)</num><content eId="c">' + quoted + "</content></paragraph>")
               + _article("Art. 5", _comma("(1)", "Entra in vigore.")) + "</body>")
    assert [a["n"] for a in _articles(law)] == ["Art. 4", "Art. 5"]
    assert "I maestri di sci si iscrivono." in _articles(law)[0]["c"][0]["t"]


def test_an_agreement_printed_after_the_law_has_its_own_articles():
    """l.p. 11/2001: the agreement between four Regions, numbered from 1 again."""
    law = _act("<body>" + _article("Art. 1", _comma("(1)", "\u00c8 approvato l'accordo."), heading="(Oggetto)") + _article("Art. 2", _comma("(1)", "Spesa."))
               + '<part eId="part_1"><heading eId="h">Accordo tra la Regione del Veneto e le Province autonome</heading>'
               + _article("Art. 1", _comma("(1)", "Competenze.")) + _article("Art. 2", _comma("(1)", "Compiti.")) + "</part></body>")
    assert [(p["name"], [a["n"] for a in p["articles"]]) for p in law["parts"]] == [
        ("", ["Art. 1", "Art. 2"]), ("Accordo tra la Regione del Veneto e le Province autonome", ["Art. 1", "Art. 2"])]


def test_an_annex_that_counts_its_articles_from_one_has_its_own():
    """Decrees with the statute or the technical rules they approve (d.P.P. 4/2017, 51/2009, 26/2008): in the same row as their articles."""
    law = _act("<body>" + _article("Art. 1", _comma("(1)", "\u00c8 approvato lo statuto.")) + _article("Art. 2", _comma("(1)", "Spesa."))
               + _article("Art. 1", _comma("(1)", "Natura.")) + _article("Art. 2", _comma("(1)", "Sede."))
               + "<title><num>ALLEGATO B</num><heading>ACUSTICA</heading><chapter><num>CAPO I</num>" + _article("1.", _comma("(1)", "Fonoassorbimento.")) + "</chapter></title></body>")
    assert [(p["name"], [(a["n"], a["c"][0]["t"]) for a in p["articles"]]) for p in law["parts"]] == [
        ("", [("Art. 1", "\u00c8 approvato lo statuto."), ("Art. 2", "Spesa.")]),
        ("Allegato", [("Art. 1", "Natura."), ("Art. 2", "Sede.")]), ("ALLEGATO B ACUSTICA", [("Art. 1", "Fonoassorbimento.")])]


def test_an_article_1_bis_does_not_begin_another_count():
    law = _act("<body>" + "".join(_article(n, _comma("(1)", "Testo.")) for n in ("Art. 1", "Art. 1-bis", "Art. 2")) + "</body>")
    assert [[a["n"] for a in p["articles"]] for p in law["parts"]] == [["Art. 1", "Art. 1-bis", "Art. 2"]]


def test_a_box_that_holds_only_an_attached_file_is_no_article():
    """The budget laws (l.p. 18/2016): after the articles, one box for each PDF."""
    box = '<article><content><p/><blockContainer><componentRef src="allegato_a.pdf"/></blockContainer></content></article>'
    assert [a["n"] for a in _articles(_act(f"<body>{_article('Art. 1', _comma('(1)', 'Variazioni.'))}{box}{box}</body>"))] == ["Art. 1"]


def test_a_table_that_names_the_article_it_belongs_to_is_an_annex():
    """l.p. 10/2021: "Tabella/Tabelle A (Art. 1)", tagged as another article 1."""
    table = "<article>\n Tabella/Tabelle A (\n<num>Art. 1)</num>\n<alinea><content><p>Creditore</p></content></alinea></article>"
    law = _act(f"<body>{_article('Art. 1', _comma('(1)', 'Debiti riconosciuti.'))}{table}</body>")
    assert [a["n"] for a in _articles(law)] == ["Art. 1"] and law["parts"][1]["name"] == "Tabella/Tabelle A"
    a = _articles(law, 1)[0]
    assert (a["d"], a["doc"], [c["t"] for c in a["c"]]) == (None, True, ["Creditore"])


@pytest.mark.parametrize("box, parts", [
    ("<article><heading/></article>", []),  # l.p. 13/2016
    ("<article><heading>ALLEGATO A</heading></article>", []),  # l.p. 16/2020: a PDF
    ("<article><heading>ALLEGATO B<eol/>Impianti soggetti a valutazione</heading><content><p>1. Impianti.</p></content></article>",
     [("ALLEGATO B", "Impianti soggetti a valutazione", "1. Impianti.")]),  # l.p. 20/2012
])
def test_an_annex_tagged_as_an_article_is_an_annex(box, parts):
    law = _act(f"<body>{_article('Art. 1', _comma('(1)', 'Testo.'))}{box}</body>")
    assert [a["n"] for a in _articles(law)] == ["Art. 1"]
    assert [(p["name"], p["articles"][0]["h"], p["articles"][0]["c"][0]["t"]) for p in law["parts"][1:]] == parts


@pytest.mark.parametrize("note, gone", [
    ("L\u2019art. 5 \u00e8 stato abrogato dall\u2019art. 3, comma 3, della L.P. 23 luglio 2021, n. 5.", True),  # l.p. 6/1992
    ("L'art. 5 \u00e8 stato abrogato dall'art. 19, comma 2, della L.P. 21 maggio 2026, n. 4, limitatamente alle parti riguardanti la Consigliera.", False),
    ("L'art. 5 \u00e8 stato abrogato dall'art. 36 della L.P. 7 agosto 2017, n. 12, e successivamente riformulato dall'art. 14 della L.P. 11 luglio 2018, n. 10.", False),
    ("L'art. 5, comma 2, \u00e8 stato abrogato dall'art. 4 della L.P. 16 luglio 2024, n. 3.", False),
])
def test_an_article_that_a_plain_note_ends_is_gone_though_the_file_prints_it(note, gone):
    law = _act(f"<body>{_article('Art. 5' + _ref(1), _comma('(1)', 'I criteri di fabbisogno sono stabiliti.'), _comma('(2)', 'Due.'))}</body>", _note(1, note))
    assert bool(_articles(law)[0].get("x")) is gone


def test_a_comma_in_brackets_was_annulled():
    """l.p. 12/2011, art. 10: "[(2) ... Bolzano.]", annulled by the Constitutional Court; in l.p. 7/2012, art. 6, it is the only comma."""
    note = _note(1, "La Corte Costituzionale, con sentenza n. 2 del 14 gennaio 2013, ha dichiarato illegittimi l'art. 10, commi 2 e 3.")
    law = _act(f"<body>{_article('Art. 10', _comma('(1)', 'Uno [o due].'), _comma('[(2)', 'Per laccesso serve la residenza.]', _ref(1)))}"
               f"{_article('Art. 11', _comma('[(1)', 'Orari.]', _ref(1)))}</body>", note)
    a, b = _articles(law)
    assert ([(c["n"], bool(c.get("x"))) for c in a["c"]], bool(a.get("x"))) == ([("1.", False), ("2.", True)], False)
    assert b["x"] is True


@pytest.mark.parametrize("told, gone", [
    ("nella parte in cui sanzionava la violazione dell'obbligo di richiedere la certificazione verde.", False),
    ("nella parte in cui sanzionava la violazione. Il comma 2 \u00e8 stato abrogato dall'art. 3 della L.P. 21 aprile 2017, n. 3.", True),
    ("in riferimento all'art. 117 della Costituzione.", True),
])
def test_a_comma_annulled_in_part_stands_for_the_rest(told, gone):
    """l.p. 4/2020, art. 1, comma 37: in brackets, though judgment 50/2024 annulled a part of it."""
    note = _note(1, "La Corte Costituzionale con sentenza del 28 marzo 2024, n. 50 ha dichiarato l\u2019illegittimit\u00e0 costituzionale dell\u2019art. 1, commi 2 e 3, della legge "
                    "provinciale 8 maggio 2020, n. 4, " + told)
    law = _act(f"<body>{_article('Art. 1', _comma('(1)', 'Uno.'), _comma('[(2)', 'La sospensione \u00e8 disposta per dieci giorni.]', _ref(1)))}</body>", note)
    assert [bool(c.get("x")) for c in _articles(law)[0]["c"]] == [False, gone]


def test_a_repeal_written_with_a_space_in_the_word():
    """l.p. 33/1992: "Gli artt. 2-14 sono stati a brogati dall'art. 2, comma 3, della L.P. 11 agosto 1998, n. 8."."""
    assert BZ.settle({}, True, ["Gli artt. 2-14 sono stati a brogati dall'art. 2."])["x"] is True


def test_brackets_around_two_commi():
    """l.p. 6/2010, art. 11: "[(1) ... (2) ...]"."""
    law = _act(f"<body>{_article('Art. 11', _comma('[(1)', 'Uno.'), _comma('(2)', 'Due.]'), _comma('(3)', 'Tre.'))}{_article('Art. 12', _comma('[(1)', 'Uno.'), _comma('(2)', 'Due.'))}</body>")
    assert [[bool(c.get("x")) for c in a["c"]] for a in _articles(law)] == [[True, True, False], [False, False]]


def test_an_annulled_article_stays_so_when_a_note_moves():
    """l.p. 6/1997, art. 22/bis."""
    notes = _note(1, "L'art. 23 \u00e8 stato cos\u00ec sostituito dall'art. 1 della L.P. 2 maggio 2000, n. 3.") + _note(2, "L'art. 22/bis \u00e8 stato dichiarato costituzionalmente illegittimo con sentenza del 22 aprile 2013, n. 77.")
    law = _act(f"<body>{_article('[Art. 22/bis' + _ref(1), _comma('(1)', 'Ispezioni.]', _ref(2)))}{_article('Art. 23', _comma('(1)', 'Sanzioni.'))}</body>", notes)
    assert [(a["n"], bool(a.get("x"))) for a in _articles(law)] == [("Art. 22-bis", True), ("Art. 23", False)]


def test_an_article_that_the_file_calls_a_title():
    """Article 29 of l.p. 10/1991."""
    title = "<title><heading>Art. 29 (Occupazione d'urgenza)</heading>" + _comma("(1)", "L'occupazione \u00e8 disposta.") + "<chapter><heading>CAPO VI</heading>" + _article("Art. 30", _comma("(1)", "Tre.")) + "</chapter></title>"
    law = _act(f"<body><title><heading>CAPO V</heading>{_article('Art. 28', _comma('(1)', 'Uno.'))}</title>{title}</body>")
    assert [(a["n"], a["h"], a["c"][0]["t"]) for a in _articles(law)] == [("Art. 28", "", "Uno."), ("Art. 29", "Occupazione d'urgenza", "L'occupazione \u00e8 disposta."), ("Art. 30", "", "Tre.")]


def test_the_gazette_s_texts_of_the_province_stay_apart(monkeypatch, tmp_path):
    """The model of the Province is its own database's: what the Gazzetta Ufficiale has goes to a folder that bolzano.py reads."""
    import cs_report as CR
    import gu_regioni
    monkeypatch.setattr(CR, "OUT", str(tmp_path))
    monkeypatch.setattr(gu_regioni, "convert_region", lambda r, out: (told.append((r, os.path.relpath(out, tmp_path))), ([], [], None))[1])
    monkeypatch.setattr(CR, "provenance", lambda r, laws: {"region": r})
    monkeypatch.setattr(CR, "stats", lambda r, laws, problems: collections.defaultdict(int, gu_laws_missing_here=[]))
    monkeypatch.setattr(CR, "write_md", lambda *a: None)
    monkeypatch.setattr(sys, "argv", ["cs_report.py", "--report", "gu-nord", "--regions", "valle.d.aosta", "provincia.bolzano"])
    told = []
    CR.main()
    assert told == [("valle.d.aosta", "."), ("provincia.bolzano", "gu")]
    assert (tmp_path / "sources" / "valle.d.aosta.json").exists() and not (tmp_path / "sources" / "provincia.bolzano.json").exists()
    assert (tmp_path / "gu" / "sources" / "provincia.bolzano.json").exists()


PAB = "legge.provinciale.provincia.bolzano:"
DECREE = "decreto.presidente.provincia.provincia.bolzano:"


@pytest.mark.parametrize("note, got", [
    ("Abrogata dall'art. 42, comma 1, lettera b), della L.P. 24 ottobre 2011, n. 12.", (PAB + "2011-10-24;12", "2011-10-24")),
    ("L'art. 7 \u00e8 stato abrogato dall'art. 4, della L.P 24 ottobre 2011, n. 12.", (PAB + "2011-10-24;12", "2011-10-24")),
    ("L'art. 7 \u00e8 stato abrogato dall'art. 4, della L. P. 24\u00b0 ottobre 2011, n. 12.", (PAB + "2011-10-24;12", "2011-10-24")),
    ("Abrogata dall'art. 42, della L.P. n. 12/2011.", (PAB + "2011-10-24;12", "2011-10-24")),
    ("L'art. 3 \u00e8 stato abrogato dall'art. 12 del D.P.G.P. 26 gennaio 1987, n. 1.", (DECREE + "1987-01-26;1", "1987-01-26")),
    ("Abrogato dall'art. 9, comma 2, dell'allegato B, del D.P.P. 4 dicembre 2015, n. 32.", (DECREE + "2015-12-04;32", "2015-12-04")),
    ("Abrogato dall'art. 9 del D.P.P. 5 dicembre 2015, n. 33.", (None, "2015-12-05")),  # not held
    ("L'art. 8, comma 2, \u00e8 stato abrogato dall'art. 103, comma 1, lettera e), del contratto collettivo 12 febbraio 2008.", (None, "2008-02-12")),
    ("Abrogati dall'art. 98 del Contratto di comparto per il personale provinciale 4 luglio 2002.", (None, "2002-07-04")),
])
def test_the_act_that_repealed_is_read_from_the_note(note, got, monkeypatch):
    import region_findings as RF
    import region_refs as RR
    acts = {k: RR.region_index.stix.Act("", k.split(":")[1].split(";")[0], k.split(";")[1], "", "live", "", []) for k in (PAB + "2011-10-24;12", DECREE + "1987-01-26;1", DECREE + "2015-12-04;32")}
    monkeypatch.setattr(RR.R, "IX", {"acts": acts})
    monkeypatch.setattr(RR, "REG", {"acts": acts, "dn": {("provincia.bolzano", "2011-10-24", "12"): PAB + "2011-10-24;12"}, "yn": {("provincia.bolzano", "2011", "12"): [PAB + "2011-10-24;12"]},
                                    "short": {}, "in_force": {}, **RR.region_index.regulations(acts)})
    monkeypatch.setattr(RF, "NOTE_REGION", {note: "provincia.bolzano"})
    monkeypatch.setattr(RF, "_TN_DECREES", {})
    monkeypatch.setattr(RF, "_TN_TITLES", [("-", "-")])
    monkeypatch.setattr(RF, "_REGULATIONS", {})
    assert RF.repealer(note)[:2] == got


def test_the_list_of_sources_names_the_database_and_keeps_what_was_read_from_the_gazette(tmp_path):
    path = tmp_path / "sources-regions.json"
    path.write_text(json.dumps({"abruzzo": {"acts": 1}, "provincia.bolzano": {"name": "Gazzetta Ufficiale", "requests": 12684}}))
    for acts in (3603, 3604):  # a second conversion does not put one inside the other
        BZ.tell_sources({"region": "provincia.bolzano", "site": "https://welex.provinz.bz.it", "acts": acts}, str(path))
    assert json.loads(path.read_text()) == {
        "abruzzo": {"acts": 1}, "provincia.bolzano": {"region": "provincia.bolzano", "site": "https://welex.provinz.bz.it", "acts": 3604,
                                                       "gu_texts": {"name": "Gazzetta Ufficiale", "requests": 12684}}}
    assert path.read_text().endswith("}\n")
