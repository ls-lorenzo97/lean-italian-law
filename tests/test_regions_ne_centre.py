"""Regional converters for Umbria, Marche, Provincia di Trento and Trentino-Alto Adige
(tools/regions): one small sample per source, read from tests/fixtures/regions."""
import gzip
import json
import os
import shutil

import pytest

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

def _umbria(tmp_path, name):
    p = tmp_path / f"{name}.xml"
    p.write_bytes(_gz(f"umbria-{name}.xml.gz"))
    return finalize(umbria.convert_file(str(p), "20261210"))


def test_umbria_repealed_law(tmp_path):
    law = _umbria(tmp_path, "lr1972-01")
    assert law["key"] == "legge.regionale.umbria:1972-03-08;1"
    assert law["status"] == "repealed"
    assert "15 novembre 1999, n. 30" in law["status_note"]
    assert all(a.get("x") for a in _arts(law).values())


def test_umbria_repealed_commi_keep_their_note(tmp_path):
    law = _umbria(tmp_path, "lr2016-14")
    assert law["status"] == "live" and law["pub"] == "2016-11-25"
    art = _arts(law)["Art. 28"]
    gone = [c for c in art["c"] if c.get("x")]
    assert [c["n"] for c in gone] == ["6.", "7."]
    assert all(c["t"] == "" for c in gone)
    assert "25 luglio 2022, n. 12" in gone[0]["notes"][0]
    assert not art.get("x")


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
