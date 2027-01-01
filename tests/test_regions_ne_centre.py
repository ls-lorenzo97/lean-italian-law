"""Regional converters for Umbria, Marche, Provincia di Trento and Trentino-Alto Adige
(tools/regions): one small sample per source, read from tests/fixtures/regions."""
import gzip
import json
import os
import re
import shutil

import pytest

from desig import parse_desig
from regions import marche, trento, umbria
from regions import trentino_alto_adige as taa
from regions.harvest import finalize

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "regions")


def _gz(name: str) -> bytes:
    with gzip.open(os.path.join(FIX, name)) as f:
        return f.read()


def _arts(law: dict) -> dict:
    return {a["n"]: a for p in law["parts"] for a in p["articles"]}


# --- Umbria: NIR multivigente XML ---------------------------------------------------------

def _umbria(tmp_path, name, today="20261210"):
    p = tmp_path / f"{name}.xml"
    p.write_bytes(_gz(f"umbria-{name}.xml.gz"))
    return finalize(umbria.convert_file(str(p), today))


def test_umbria_repealed_law(tmp_path):
    law = _umbria(tmp_path, "lr1972-01")
    assert law["key"] == "legge.regionale.umbria:1972-03-08;1"
    assert law["status"] == "repealed"
    assert "15 novembre 1999, n. 30" in law["status_note"]
    assert all(a.get("x") for a in _arts(law).values())
    assert (law["pub"], law["in_force"]) == ("1972-03-10", "1972-03-25")


def test_umbria_repealed_commi_keep_their_note(tmp_path):
    law = _umbria(tmp_path, "lr2016-14")
    assert law["status"] == "live" and law["pub"] == "2016-11-25"
    art = _arts(law)["Art. 28"]
    gone = [c for c in art["c"] if c.get("x")]
    assert [c["n"] for c in gone] == ["6.", "7."]
    assert all(c["t"] == "" for c in gone)
    assert "25 luglio 2022, n. 12" in gone[0]["notes"][0]
    assert not art.get("x")


def test_umbria_a_version_that_another_one_followed_is_left_out(tmp_path):
    """The files mark every version that is no longer in force "abrogato", also one that was replaced. Art. 12 of l.r. 11/1979 was
    replaced in 1997 and in 2003, and repealed in 2018; l.r. 20/1995 replaced three commi of art. 31 and added the last one."""
    arts = [a for p in _umbria(tmp_path, "lr1979-11")["parts"] for a in p["articles"]]
    twelve = [a for a in arts if a["d"] == [12, 0, 0, 0]]
    assert [(a["e"], a["x"]) for a in twelve] == [("art12-t10", True)]
    assert twelve[0]["notes"][0].endswith("Abrogazione da: Articolo 29 Comma 2 legge Regione Umbria 4 dicembre 2018, n. 10")
    commi = next(a for a in arts if a["d"] == [31, 0, 0, 0])["c"]
    assert [(c["e"], bool(c.get("x"))) for c in commi] == [(f"art31-com{n}", False) for n in range(1, 7)]


def test_umbria_a_law_repealed_in_full_has_each_article_once(tmp_path):
    """L.r. 16/1978 replaced art. 3 of l.r. 11/1976, l.r. 19/2013 repealed the law: the file holds both versions of the article."""
    law = _umbria(tmp_path, "lr1976-11")
    assert law["status"] == "repealed"
    assert [(a["e"], a["x"]) for p in law["parts"] for a in p["articles"]] == [("art1", True), ("art2", True), ("art3", True)]


def test_umbria_a_version_still_to_come_does_not_push_out_the_present_one(tmp_path):
    """L.r. 11/1979 as it stood on 1 January 2000: the version of art. 12 that follows began on 5 June 2003."""
    arts = [a for p in _umbria(tmp_path, "lr1979-11", "20000101")["parts"] for a in p["articles"]]
    assert [(a["e"], a.get("x", False)) for a in arts if a["d"] == [12, 0, 0, 0]] == [("art12-t4", False)]


def test_umbria_articles_brought_back_after_their_repeal_are_in_force(tmp_path):
    """L.r. 30/1999 repealed artt. 1, 3, 4 and 5 of l.r. 19/1997 from 2 December 1999; l.r. 1/2000 brought them back from 27 January."""
    arts = [a for p in _umbria(tmp_path, "lr1997-19")["parts"] for a in p["articles"]]
    assert [(a["e"], bool(a.get("x"))) for a in arts] == [(f"art{n}", False) for n in range(1, len(arts) + 1)]


def test_umbria_an_old_version_stays_where_the_heading_of_the_next_one_is_not_read(tmp_path):
    """"[Art. 22 (3)", of l.r. 14/2018: without the version before it the law would have no art. 22."""
    page = _gz("umbria-lr1997-19.xml.gz")
    heading = re.compile(rb'(<articolo id="art3" iniziovigore="t3">\s*<num>)[^<]*')
    assert len(heading.findall(page)) == 1
    p = tmp_path / "lr.xml"
    p.write_bytes(heading.sub(rb"\1[Art. 3", page))
    law = finalize(umbria.convert_file(str(p), "20261210"))
    assert [(a["e"], a["d"]) for a in law["parts"][0]["articles"]][:4] == [
        ("art1", [1, 0, 0, 0]), ("art2", [2, 0, 0, 0]), ("art3-t2", [3, 0, 0, 0]), ("art3", None)]


def test_umbria_formula_at_the_end_of_a_law(tmp_path):
    """It is no article; what it says on the entry into force is kept (the words are those of l.r. 8/2017)."""
    page = _gz("umbria-lr2016-14.xml.gz").decode("iso-8859-15")
    assert "closing" not in _umbria(tmp_path, "lr2016-14")
    words = "La presente legge è dichiarata urgente ai sensi dell' articolo 38, comma 1 dello Statuto regionale ed entra in vigore il giorno successivo a quello della sua pubblicazione."
    p = tmp_path / "lr.xml"
    p.write_bytes(page.replace("<formulafinale>", f"<formulafinale>{words} ").encode("iso-8859-15"))
    assert [t.startswith(words) for t in umbria.convert_file(str(p), "20261210")["closing"]] == [True]


@pytest.mark.parametrize("declared, raw, read", [
    # l.r. 16/1987, art. 2: twelve files are in UTF-8
    ("UTF-8", "della Comunit\u00e0, \u00e8 cos\u00ec sostituito".encode("utf-8"), "della Comunit\u00e0, \u00e8 cos\u00ec sostituito"),
    # l.r. 11/1995, art. 5; l.r. 4/1998
    ("windows-1252", b"di cui al comma 7 dell\x92articolo 2, \x93Regolamento\x94, \x80 5",
     "di cui al comma 7 dell\u2019articolo 2, \u201cRegolamento\u201d, \u20ac 5"),
    ("iso-8859-15", b"la comunit\xe0 \xe8 di \xa4 5", "la comunit\u00e0 \u00e8 di \u20ac 5"),
    # some letters of a file in UTF-8, the rest as declared: l.r. 26/1979, l.r. 24/1978, l.r. 37/1975, l.r. 9/1998
    ("iso-8859-15", b"la professionalit\xe0 pi\xc3\xb9 elevata, altres\xc3\xac, contabilit\xc3\xa0 e nonch\xc3\xa9",
     "la professionalit\u00e0 pi\u00f9 elevata, altres\u00ec, contabilit\u00e0 e nonch\u00e9"),
    ("iso-8859-15", b"della legge 1\xc2\xba luglio 1977, n. 404", "della legge 1\u00ba luglio 1977, n. 404"),
    # l.r. 27/1984: the two bytes as two references
    ("iso-8859-15", b"alla legge 1&#194;&#186; giugno 1977, n. 285; uno o pi&#195;&#185; mutui, necessit&#224;&#160; di",
     "alla legge 1\u00ba giugno 1977, n. 285; uno o pi\u00f9 mutui, necessit\u00e0\u00a0 di"),
    # l.r. 9/1978, l.r. 37/1975: of "\u00e8" the second byte was lost
    ("iso-8859-15", b"nei concorsi, e cio\xc3? : il funzionamento \xc3? regolato", "nei concorsi, e cio\u00e8 : il funzionamento \u00e8 regolato")])
def test_umbria_files_are_read_in_the_encoding_they_declare(declared, raw, read):
    root = umbria.parse_bytes(b'<?xml version="1.0" encoding="%s"?>\n\t<!DOCTYPE NIR SYSTEM \'nircompleto.dtd\'>\n<NIR>%s</NIR>'
                              % (declared.encode(), raw))
    assert root.text == read


@pytest.mark.parametrize("declared, raw", [("UTF-8", b"comunit\xe0 montana"), ("windows-1252", b"\x9d"), ("iso-8859-99", b"")])
def test_an_umbria_file_that_is_not_in_the_encoding_it_declares_is_one_that_cannot_be_read(declared, raw):
    # convert() lists such a file among the problems and goes on with the others
    with pytest.raises(umbria.ET.ParseError):
        umbria.parse_bytes(b'<?xml version="1.0" encoding="%s"?>\n<NIR>%s</NIR>' % (declared.encode(), raw))


# --- Marche: HTML pages of the Consiglio regionale ------------------------------------------

def test_marche_text_notes_and_repealed_article():
    law = finalize(marche.convert_page(marche.decode(_gz("marche-vig-3.html.gz")), 3))
    assert law["key"] == "legge.regionale.marche:1971-12-16;3"
    arts = _arts(law)
    assert arts["Art. 4 bis"]["d"] == [4, 2, 0, 0]
    assert arts["Art. 6"]["x"] and "r.r. 4 dicembre 2004, n. 11" in arts["Art. 6"]["notes"][0]
    # a broken tag in the source ("concessione.<b</span>") is not text; an empty paragraph is no comma
    assert arts["Art. 3"]["c"][0]["t"].endswith("canone di concessione.")
    assert len(arts["Art. 8"]["c"]) == 1


def test_marche_repealed_law_has_no_text():
    law = marche.convert_page(marche.decode(_gz("marche-vig-1.html.gz")), 1)
    assert law["status"] == "repealed"
    assert law["status_note"].startswith("Abrogata dall'art. 11, l.r. 15 aprile 1980, n. 20")
    assert law["parts"] == []


# --- Provincia di Trento: Codice provinciale ------------------------------------------------

def test_trento_publication_in_an_issue_with_a_bis():
    assert trento.info_of("<td>Pubblicazione sul BUR n.o 14 bis del 30-03-2009</td> <td>Materia principale 1.8.1.</td>")["pub"] == "2009-03-30"  # l.p. 2/2009


def test_trento_info_and_text():
    info = trento.info_of(_gz("trento-lp-2016-20-info.html.gz").decode())
    assert info["stato"] == "vigente" and info["pub"] == "2016-12-30"
    head, parts, _, _ = trento.convert_text(_gz("trento-lp-2016-20-ultimotesto.html.gz").decode())
    assert head["estremi"] == "LEGGE PROVINCIALE 29 dicembre 2016, n. 20"
    for p in parts:
        for a in p["articles"]:
            trento.settle(a)
    arts = {a["n"]: a for a in parts[0]["articles"]}
    assert [n for n, a in arts.items() if a.get("x")] == ["Art. 6", "Art. 26", "Art. 43"]
    assert arts["Art. 2"].get("omissis") and not arts["Art. 2"].get("x")


def test_trento_mislabelled_headings_and_rubric_articles():
    # an article heading exported as "Rubricaarticolo"/"Intestcapo", and an act whose only
    # headings are numbered rubrics ("1. Composizione ..."), as in the source's Word export
    raw = ('<p class="Estremiatto">LEGGE PROVINCIALE 1 gennaio 2000, n. 1</p>'
           '<p class="Comma">omissis</p>'
           '<p class="Intestarticolo">Art. 1</p><p class="Rubricaarticolo">Uno</p><p class="Comma">1. Testo uno.</p>'
           '<p class="Rubricaarticolo">Art. 2</p><p class="Rubricaarticolo">Due</p><p class="Comma">1. Testo due.</p>'
           '<p class="Intestcapo">Art. 3</p><p class="Rubricacapo">omissis</p>'
           '<p class="Intestcapo">Capo II</p><p class="Rubricaarticolo">Altre norme</p>'
           '<p class="Intestallegatosenzarubrica">Art. 4</p><p class="Comma">1. Testo quattro.</p>')
    head, parts, notes, preamble = trento.convert_text(raw)
    assert len(parts) == 1 and preamble == "omissis" and notes == []
    arts = parts[0]["articles"]
    assert [(a["n"], a["h"]) for a in arts] == [("Art. 1", "Uno"), ("Art. 2", "Due"), ("Art. 3", "omissis"),
                                                ("Art. 4", "")]
    assert arts[1]["c"][0]["t"] == "Testo due."
    raw = ('<p class="Rubricaarticolo">1. Composizione</p><p class="Comma">Testo uno.</p>'
           '<p class="Rubricaarticolo">2. Commissione</p><p class="Comma">Testo due.</p>')
    _, parts, _, preamble = trento.convert_text(raw)
    assert [(a["n"], a["d"], a["h"], a["c"][0]["t"]) for a in parts[0]["articles"]] == [
        ("1", [1, 0, 0, 0], "Composizione", "Testo uno."), ("2", [2, 0, 0, 0], "Commissione", "Testo due.")]
    _, parts, _, preamble = trento.convert_text('<p class="Comma">Primo.</p><p class="elenco">- a</p>')
    assert preamble == "" and parts[0]["articles"][0]["c"][0]["t"] == "Primo.\n- a"


def test_trento_ranges_become_articles():
    a = {"e": "x1", "n": "Art. 3 - Art. 5", "d": None, "h": "", "c": [], "x": True,
         "notes": ["Articoli abrogati dall'art. 6 della l.p. 29 dicembre 2006, n. 11."]}
    out = trento.expand([a])
    assert [(b["n"], b["d"], b["x"]) for b in out] == [
        ("Art. 3", [3, 0, 0, 0], True), ("Art. 4", [4, 0, 0, 0], True), ("Art. 5", [5, 0, 0, 0], True)]


@pytest.mark.parametrize("head, numbers", [
    # l.p. 5/1992, d.p.p. 23-29/Leg of 2024, d.p.p. 14-89/Leg of 2012, l.p. 3/2017
    ("Art. 1 - Art. Art. 4", ["1", "2", "3", "4"]), ("Art. 1 - art. 3", ["1", "2", "3"]), ("Articolo 2 - Articolo 4", ["2", "3", "4"]),
    ("Art. 71 - Art- 72", ["71", "72"]),
    # l.p. 2/1983 and 12/1983: up to an article added later, and between two of them
    ("Art. 33 - Art. 35 bis", ["33", "34", "35", "35 bis"]), ("Art. 171 ter - Art. 171 quater", ["171 ter", "171 quater"]),
    # l.p. 36/1993, d.p.g.p. 11-51/Legisl of 1987, l.p. 26/1993
    ("Art. 19 bis - Art. 19 ter - Art. 20", ["19 bis", "19 ter", "20"]), ("Art. 31/13 - Art. 31/15", ["31/13", "31/14", "31/15"]),
    ("Art. 58.23 - Art. 58.24", ["58.23", "58.24"])])
def test_trento_heading_of_several_articles(head, numbers):
    raw = (f'<p class="Intestarticolo">{head}</p><p class="Rubricaarticolo">omissis</p><p class="NoteArtintestazione">Note al testo</p>'
           '<p class="NoteArtStandard">Articoli abrogati dall\'art. 65 della l.p. 10 settembre 1993, n. 26.</p>')
    _, parts, _, _ = trento.convert_text(raw)
    for a in parts[0]["articles"]:
        trento.settle(a)
    out = trento.expand(parts[0]["articles"])
    assert [(a["n"], a["d"]) for a in out] == [(f"Art. {n}", list(parse_desig(n))) for n in numbers]
    assert all(a["x"] and a["note"].startswith("Articoli abrogati dall'art. 65") for a in out) and len({a["e"] for a in out}) == len(out)


def test_trento_heading_that_names_no_run_of_articles():
    # a dash in the number of one article, and two numbers in the wrong order
    for head in ("Art. 5 - bis", "Art. 9 - Art. 3"):
        a = {"e": "x1", "n": head, "d": None, "h": "", "c": [], "notes": []}
        assert trento.expand([a]) == [a]


def _page(*blocks):
    return "".join(f'<p class="{c}">{t}</p>' for c, t in blocks)


def _art(n, *notes):
    return [("Intestarticolo", f"Art. {n}"), ("Rubricaarticolo", "Oggetto"), ("Comma", "1. Testo.")] + [("NoteArtStandard", x) for x in notes]


def _division(name, *notes, rubric="omissis"):
    kind = name.split()[0].lower()
    return [(f"Intest{kind}", name), (f"Rubrica{kind}", rubric), ("NoteArtintestazione", "Note al testo")] + [("NoteArtStandard", x) for x in notes]


def test_trento_chapters_that_a_repeal_took_off_the_page():
    # l.p. 21/1992: two chapters between articles 6 and 20, repealed by two acts; d.p.g.p. 16-29/Leg of 1990: the first titles and the last ones
    third = "Capo abrogato dall'art. 19 del d.p.p. 28 marzo 2014, n. 4-6/Leg, ai sensi dell'art. 38, comma 4 della l.p. 16 giugno 2006, n. 3."
    fourth = "Capo abrogato dall'art. 12 della l.p. 7 novembre 2005, n. 15."
    titles = "Titoli abrogati dall'art. 2 e allegato A, n. 162 del d.p.p. 14 aprile 2008, n. 14-121/Leg."
    _, parts, notes, _ = trento.read_text(_page(
        *_division("Titolo I - Titolo IV", titles), *_art(5), *_art(6, "Articolo aggiunto dall'art. 3 della l.p. 7 novembre 2005, n. 15."),
        *_division("Capo III", third), *_division("Capo IV", fourth), *_division("Capo V", rubric="Deleghe ai comuni"), *_art(20),
        *_division("Titolo VI - Titolo VII", titles)))
    assert parts[0]["gone"] == [[0, 5, titles], [6, 20, third], [6, 20, fourth], [20, None, titles]]
    # the note on a chapter is not one on the article before it, nor on the law
    assert notes == [] and [a.get("notes") for a in parts[0]["articles"]] == [None, ["Articolo aggiunto dall'art. 3 della l.p. 7 novembre 2005, n. 15."], None]


@pytest.mark.parametrize("note", [
    "Sezione abrogata dall'art. 34 e allegato A, n. 37 della l.p. 29 dicembre 2017, n. 17.",  # l.p. 13/1997
    "Articoli abrogati dall'art. 32 della l.p. 2 agosto 2005, n. 14.",  # l.p. 11/2000
    "Capo aggiunto dall'art. 17 della l.p. 13 novembre 2014, n. 12 e abrogato dall\u2019art. 12 della l.p. 6 giugno 2022, n. 7.",  # l.p. 3/2006
    "Il titolo II \u00e8 stato implicitamente abrogato in seguito all'abrogazione dell'art. 47 della l.p. 21 marzo 1977, n. 13 da parte "
    "dell'art. 2 della l.p. 23 luglio 2004, n. 7; vedi ora, in materia, l'art. 50 della l.p. n. 13 del 1977."])  # d.p.g.p. 24/96/Leg of 1998
def test_trento_words_for_a_chapter_that_was_repealed(note):
    _, parts, _, _ = trento.read_text(_page(*_art(9), *_division("Capo II", note), *_art(14)))
    assert parts[0]["gone"] == [[9, 14, note]]


@pytest.mark.parametrize("note", [
    "Rubrica abrogata dall'art. 14 della l.p. 2 maggio 2012, n. 8.",  # l.p. 10/2001: only the heading is gone
    # l.p. 22/2010: the text went into the law that it amends
    "Capo modificativo dell'art. 41 della l.p. 23 febbraio 1990, n. 6; il testo delle modifiche, quindi, \u00e8 riportato in quest'ultimo articolo.",
    "Capo sostitutivo dell'art. 5 della l.p. 14 febbraio 1980, n. 2, abrogata dall'art. 9 della l.p. 3 aprile 1997, n. 7."])
def test_trento_chapters_left_out_and_not_repealed(note):
    _, parts, _, _ = trento.read_text(_page(*_art(9), *_division("Capo II", note), *_art(14)))
    assert "gone" not in parts[0]
    # nor is it known which of the articles left out are the repealed ones, where only one of two chapters is
    repealed = "Capo abrogato dall'art. 12 della l.p. 7 novembre 2005, n. 15."
    for two in ([note, repealed], [repealed, note]):
        _, parts, _, _ = trento.read_text(_page(*_art(9), *_division("Capo II", two[0]), *_division("Capo III", two[1]), *_division("Capo IV", rubric="Altro"), *_art(14)))
        assert "gone" not in parts[0]


@pytest.mark.parametrize("note", [
    # l.p. 21/1990, l.p. 14/2010, l.p. 27/1988, l.p. 6/1999, d.p.p. 18-139/Leg of 2003
    "Tranne che per gli articoli 7 ter e 18 ter questa legge \u00e8 stata abrogata dall'art. 42 della legge provinciale sullo sport 2016.",
    "Legge abrogata dall'art. 25, comma 1 della legge sulla promozione turistica provinciale 2020, fatta eccezione per gli articoli 7 ter e 18 ter.",
    "Questa legge \u00e8 stata abrogata dall'art. 38 della l.p. 13 dicembre 1999, n. 6; i soli articoli 7 ter e 18 ter sono stati esclusi dall'abrogazione.",
    "L'art. 33 della legge provinciale sugli interventi a favore dell'economia 2023 ha abrogato questa legge eccettuando dall'abrogazione, per\u00f2, gli articoli 7 ter e 18 ter.",
    "Questo regolamento \u00e8 stato abrogato dall'art. 7 del d.p.p. 22 marzo 2021, n. 8-42/Leg, fatta eccezione per i suoi articoli 7 ter e 18 ter."])
def test_trento_law_repealed_but_for_some_articles(note):
    # the page prints those that stand, and has the note under the title, or under an "omissis" with the class of a rubric (l.p. 1/2000 and 9/2012)
    for first in ([], [("Rubricaarticolo", "omissis")]):
        _, parts, notes, _ = trento.read_text(_page(*first, ("NoteArtStandard", note), *_art("7 ter"), *_art("18 ter")))
        assert [a["n"] for a in parts[0]["articles"]] == ["Art. 7 ter", "Art. 18 ter"] and notes == [note]
        assert parts[0]["gone"] == [[0, None, note]]  # any other


def test_trento_places_where_no_article_is_missing():
    # l.p. 3/2006: chapter V bis was put in after article 17 bis 1, so its articles were 17 ter and the like
    chapter = "Capo aggiunto dall'art. 17 della l.p. 13 novembre 2014, n. 12 e abrogato dall\u2019art. 12 della l.p. 6 giugno 2022, n. 7."
    _, parts, _, _ = trento.read_text(_page(*_art("17 bis"), *_art("17 bis 1"), *_division("Capo V bis", chapter), *_art(18)))
    assert "gone" not in parts[0]
    # l.p. 10/2001: the article after the repealed chapter is number 14.1, so article 14 is missing too
    _, parts, _, _ = trento.read_text(_page(*_art(1), *_division("Capo II", chapter), *_art("14.1")))
    assert parts[0]["gone"] == [[1, 15, chapter]]
    # l.p. 25/1980: a page with no article does not show which ones stand
    law = ("Legge abrogata dall'art. 64 della l.p. 8 luglio 1996, n. 4, tranne che per gli articoli 11, 12 e 13, successivamente abrogati dall'art. 6 della "
           "l.p. 19 febbraio 2002, n. 1.")
    _, parts, notes, _ = trento.read_text(_page(("Titoloatto", "Disciplina"), ("NoteArtStandard", law)))
    assert notes == [law] and "gone" not in parts[0]


def test_trento_parts_of_a_table_are_no_chapters_of_the_law():
    # l.p. 4/1994, table B: the note under "Parte I" is on the table
    note = "Tabella sostitutiva dell'art. 27 della l.p. 2 settembre 1978, n. 35."
    _, parts, _, _ = trento.read_text(_page(*_art(40), ("Intesttabellasenzarubrica", "Tabella B"), ("Intestparte", "Parte I"), ("Rubricaparte", "omissis"), ("NoteArtStandard", note)))
    assert [p["name"] for p in parts] == ["", "Tabella B"] and parts[1]["articles"][0]["notes"] == [note]


@pytest.mark.parametrize("note", [
    # l.p. 21/1987: the repeal waits for an event
    "L'art. 119 e allegato B, lettera k) della legge provinciale sulla scuola hanno abrogato questa legge - fatta eccezione per gli articoli 9 e 15 - a decorrere dal "
    "verificarsi della condizione indicata dallo stesso art. 119; fino al suo verificarsi, quindi, le disposizioni in parola restano in vigore.",
    # d.p.p. 25-105/Leg of 2007
    "Per una probabile abrogazione implicita di questo regolamento vedi l'abrogazione dell'art. 2 della l.p. 9 febbraio 2007, n. 3; va fatto salvo, per\u00f2, l'art. 56.",
    "Per il regolamento di attuazione di questa legge vedi il d.p.p. 11 settembre 2012, n. 18-93/Leg."])
def test_trento_notes_that_leave_a_law_in_force(note):
    _, parts, _, _ = trento.read_text(_page(("NoteArtStandard", note), *_art(9), *_art(15)))
    assert "gone" not in parts[0]


def test_trento_law_repealed_but_for_some_articles_and_a_chapter():
    # l.p. 20/1990: of articles 1 to 47 the page does not say which stood in the chapter that another act repealed
    law = "Tranne che per il capo I del titolo II e per il comma 5 dell'art. 48 questa legge \u00e8 stata abrogata dall'art. 34 della l.p. 29 dicembre 2017, n. 17."
    chapter = "Capo abrogato dall'art. 11 del d.p.p. 9 maggio 2016, n. 5-39/Leg."
    _, parts, _, _ = trento.read_text(_page(("NoteArtStandard", law), *_division("Capo I", chapter), *_division("Titolo VI", rubric="Norme finanziarie"), *_art(48)))
    assert parts[0]["gone"] == [[0, 48, chapter], [0, 48, law], [0, None, law]]


def test_trento_title_that_goes_on_in_its_chapters():
    # l.p. 20/1990: "Titolo II", "omissis", without a note, holds "Capo I", which was repealed
    note = "Capo abrogato dall'art. 11 del d.p.p. 9 maggio 2016, n. 5-39/Leg."
    page = [*_art(2), ("Intesttitolo", "Titolo II"), ("Rubricatitolo", "omissis"), *_division("Capo I", note), *_division("Titolo VI", rubric="Norme finanziarie"), *_art(48)]
    _, parts, _, _ = trento.read_text(_page(*page))
    assert parts[0]["gone"] == [[2, 48, note]]


def test_trento_heading_that_is_no_chapter():
    # d.p.p. 14-90/Leg of 2023: "il seguente regolamento:" has the class of a title, and the note under it is on the decree
    note = "Si riporta un estratto della premessa del decreto, dato il suo interesse normativo."
    _, parts, notes, _ = trento.read_text(_page(("Intesttitolo", "il seguente regolamento:"), ("NoteArtStandard", note), *_art(1)))
    assert notes == [note] and [a["n"] for a in parts[0]["articles"]] == ["Art. 1"]


def test_trento_chapter_with_no_rubric_of_its_own():
    # l.p. 8/1993: chapter II is repealed, and of chapter III, which has the next articles, only the heading
    second = "Capo abrogato dall'art. 10 del d.p.p. 20 ottobre 2008, n. 47-154/Leg."
    _, parts, _, _ = trento.read_text(_page(*_art(8), *_division("Capo II", second), *_division("Capo III", "Rubrica abrogata dall'art. 10 del d.p.p. 20 ottobre 2008."), *_art(19)))
    assert parts[0]["gone"] == [[8, 19, second]]
    # l.p. 2/1983 and 10/2001: the class of its rubric is the one of an article's, or the class of its heading
    note = "Capo abrogato dall'art. 23 della l.p. 13 luglio 1995, n. 7."
    for first in ([], _art(1)):
        page = _page(*first, ("Intestcapo", "Capo IV"), ("Rubricaarticolo", "omissis"), ("NoteArtStandard", note), *_art(42))
        _, parts, notes, _ = trento.read_text(page)
        assert parts[0]["gone"] == [[len(first) and 1, 42, note]] and notes == [] and parts[0]["articles"][-1]["n"] == "Art. 42"
    _, parts, _, _ = trento.read_text(_page(("Intestarticolo", "Capo I"), ("Rubricaarticolo", "Finalit\u00e0"), *_art(1), ("Intestarticolosenzarubrica", "Capo IV"), *_art(2)))
    assert [a["n"] for a in parts[0]["articles"]] == ["Art. 1", "Art. 2"]


# --- Trentino-Alto Adige: consolidated PDFs -------------------------------------------------

@pytest.mark.skipif(not shutil.which("pdftohtml"), reason="needs poppler's pdftohtml")
def test_taa_pdf_articles_notes_and_lists():
    with open(os.path.join(FIX, "taa-5050.json"), encoding="utf-8") as f:
        rec = json.load(f)
    law = finalize(taa.convert_record(rec, os.path.join(FIX, "taa-LR_1950_18_it.pdf")))
    assert law["key"] == "legge.regionale.trentino.alto.adige:1950-11-08;18"
    assert law["pub"] == "1950-12-29" and law["status"] == "live"
    arts = _arts(law)
    assert len(arts) == 25
    assert arts["Art. 1"]["x"] and arts["Art. 1"]["c"] == []
    assert "l.r. 1 dicembre 1953, n. 22" in arts["Art. 1"]["notes"][0]
    first = arts["Art. 2"]["c"][0]["t"]
    assert "\na) Ispettore regionale" in first and "\nb) Conservatori" in first
    for a in arts.values():  # comma ids are unique within each article
        assert len({c["e"] for c in a["c"]}) == len(a["c"])


def test_finalize_ids_and_notes():
    law = {"key": "k", "parts": [{"name": "", "articles": [
        {"e": "", "n": "Articolo unico", "d": None, "h": "", "c": [
            {"n": "", "e": "", "t": "a"}, {"n": "", "e": "", "t": "", "x": True, "note": "Comma abrogato."}]}]}]}
    a = finalize(law)["parts"][0]["articles"][0]
    assert a["d"] == [1, 0, 0, 0] and a["e"] == "art_unico"
    assert [c["e"] for c in a["c"]] == ["c1", "c2"]
    assert a["c"][1]["notes"] == ["Comma abrogato."] and "note" not in a["c"][1]
    assert all(c["r"] == [] for c in a["c"])


def test_trento_omissis_abrogato_is_a_repealed_comma():
    a = {"e": "a1", "n": "Art. 2", "d": [2, 0, 0, 0], "h": "Oggetto", "c": [
        {"n": "1.", "e": "", "t": "Testo vigente.", "r": []},
        {"n": "2.", "e": "", "t": "omissis (abrogato)", "r": []}]}
    trento.settle(a)
    assert a["c"][1] == {"n": "2.", "e": "", "t": "", "r": [], "x": True, "notes": ["abrogato"]}
    assert not a.get("x") and not a.get("omissis")


@pytest.mark.skipif(not shutil.which("pdftohtml"), reason="needs poppler's pdftohtml")
def test_taa_bracketed_text_is_repealed():
    notes = {3: "Comma abrogato dall'art. 4, comma 1, della l.r. 15 dicembre 2015, n. 27."}
    a = {"e": "", "n": "Art. 2", "d": None, "h": "", "c": [], "_marks": [], "_head": "(Oggetto)",
         "_paras": ["1. Testo vigente.", "\x042. Testo abrogato\x023\x03.]", "3. [Altro testo abrogato]."]}
    a = taa.finish_article(a, notes)
    assert [(c["n"], c["t"], c.get("x")) for c in a["c"]] == [
        ("1.", "Testo vigente.", None), ("2.", "", True), ("3.", "", True)]
    assert a["c"][1]["notes"] == [notes[3]] and not a.get("x")
