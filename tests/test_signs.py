"""The signs that a source sends in another code (tools/signs.py): every converter puts them right as it writes the model."""
import gzip
import json
import os
import sys
import zipfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ("tools", os.path.join("tools", "regions"), os.path.join("tools", "state")):
    sys.path.insert(0, os.path.join(ROOT, d))

import cs_common  # noqa: E402
import dates  # noqa: E402
import parse as P  # noqa: E402
import signs  # noqa: E402


@pytest.mark.parametrize("sent, read", [
    # the sign of "1\u00b0" in the Gazzetta's code: l. 67/1988, art. 17, c. 40; d.l. 339/1991; l. 304/1993; in another: l. 75/1993, l. 477/1973
    ("dell'articolo 7, comma 3, della legge 1\x9b marzo 1986, n. 64", "dell'articolo 7, comma 3, della legge 1\u00b0 marzo 1986, n. 64"),
    ("di cui all'articolo 12, 5\x9b, sono i seguenti", "di cui all'articolo 12, 5\u00b0, sono i seguenti"),
    ("dell'art. 8\x9b, punto 2.", "dell'art. 8\u00b0, punto 2."),
    ("temperatura di 37-39 \x9bC", "temperatura di 37-39 \u00b0C"),
    ("avra' effetto dal 1\x8c gennaio 1995", "avra' effetto dal 1\u00b0 gennaio 1995"),
    ("le Commissioni tributarie di I\x8c grado", "le Commissioni tributarie di I\u00b0 grado"),
    # read as windows-1252 by the source: l.r. Basilicata 11/1995, art. 10; the mark in its own use: l.r. Friuli-Venezia Giulia 14/2021
    ("della legge 1\u203a settembre 1989, n. 13", "della legge 1\u00b0 settembre 1989, n. 13"),
    ("dalle seguenti: \u00abgli EDR\u203a\u203a", "dalle seguenti: \u00abgli EDR\u203a\u203a"),
    # the signs of windows-1252: d.m. 213/2011; d.P.R. 90/2010; l. 19/2010; d.lgs. 17/2010; d.lgs. 11/2010; l. 302/2003
    ("Ai sensi dell\x92art. 115, comma 1 bis del codice", "Ai sensi dell\u2019art. 115, comma 1 bis del codice"),
    ("dei profili \x93farista\x94 e", "dei profili \u201cfarista\u201d e"),
    ("\u00abArt. 12. \x96 1. In caso di", "\u00abArt. 12. \u2013 1. In caso di"),
    ("della marcatura \x91CE' vietata", "della marcatura \u2018CE' vietata"),
    ("di cui all'articolo 114\x97sexies", "di cui all'articolo 114\u2014sexies"),
    ("con il grado di\x85. e vitto e viveri (\x80 500.000,00)", "con il grado di\u2026. e vitto e viveri (\u20ac 500.000,00)"),
    # letters, which came in more codes than one: l. 59/1997, l. 775/1985, l. 494/1999
    ("lo Stato pu\x8c avvalersi, nonche\x82 i poteri, nonch\x82 quelle", "lo Stato pu\x8c avvalersi, nonche\x82 i poteri, nonch\x82 quelle"),
    # a mark in three letters: Friuli-Venezia Giulia, d.P.Reg. 134/2007
    ("n. 104 \u00e2\x80\x9cLegge-quadro", "n. 104 \u00e2\x80\x9cLegge-quadro"),
    ("comma 1\u00b0 dell\u2019art. 5", "comma 1\u00b0 dell\u2019art. 5")])
def test_the_signs_are_put_right_one_for_one(sent, read):
    assert signs.put_right(sent) == read
    assert len(read) == len(sent)


LAW = {"key": "legge.regionale.prova:1991-01-01;1", "kind": "legge.regionale", "date": "1991-01-01", "number": "1",
       "title": "Norme di attuazione della legge 1\x9b marzo 1986, n. 64", "status": "live", "status_note": "", "source": "",
       "parts": [{"name": "", "articles": [{"e": "art_1", "n": "Art. 1", "d": [1, 0, 0, 0], "h": "", "c": [
           {"n": "1.", "e": "art_1__com_1", "t": "Il \x93Fondo\x94 dell\x92art. 7 della legge 1\x9b marzo 1986, n. 64.", "r": []}]}]}]}


@pytest.mark.parametrize("module", ["common", "southcommon", "cs_common", "harvest", "nordovest"])
def test_every_regional_model_is_written_with_its_signs(module, tmp_path, monkeypatch):
    m = __import__(module)
    monkeypatch.setattr(m, "SHARED" if module == "southcommon" else "MODEL", str(tmp_path), raising=False)
    path = m.write_model("prova", [json.loads(json.dumps(LAW))], *([str(tmp_path)] if module == "cs_common" else []))
    with gzip.open(path, "rt", encoding="utf-8") as f:
        [law] = [json.loads(x) for x in f]
    assert law["title"] == "Norme di attuazione della legge 1\u00b0 marzo 1986, n. 64"
    assert law["parts"][0]["articles"][0]["c"][0]["t"] == "Il \u201cFondo\u201d dell\u2019art. 7 della legge 1\u00b0 marzo 1986, n. 64."


def test_the_state_model_is_written_with_its_signs(tmp_path):
    akn = """<akomaNtoso xmlns="http://docs.oasis-open.org/legaldocml/ns/akn/3.0"><act name="d"><meta/><body>
<article eId="art_1"><num>Art. 1.</num><paragraph><num>1.</num><content><p>La somma di cui all'articolo 7 della legge 1\x9b marzo 1986,
n. 64.</p></content></paragraph></article></body></act></akomaNtoso>"""
    source, out = tmp_path / "w.zip", tmp_path / "w.jsonl.gz"
    with zipfile.ZipFile(source, "w") as f:
        f.writestr("LEGGE_19880311_67/a.xml", akn.encode())
    assert P.parse_zip((str(source), str(out)))[1:] == (1, 0)
    with gzip.open(out, "rt", encoding="utf-8") as f:
        [act] = [json.loads(x) for x in f]
    assert "della legge 1\u00b0 marzo 1986" in act["parts"][0]["articles"][0]["c"][0]["t"]


def test_the_words_of_the_model_are_found_in_a_page_that_sends_the_other_code():
    page = "della legge 1\x9b marzo 1986, n. 64, dell\x92articolo 7"
    assert dates.norm_words("della legge 1\u00b0 marzo 1986, n. 64, dell\u2019articolo 7") in dates.norm_words(page)


def test_a_block_of_a_page_has_the_same_signs_and_keeps_its_links():
    sent = "dell\x92art. 7  della legge 1\x9b marzo 1986, n. 64"
    assert cs_common._norm(sent, [[5, 11, "#art7"], [19, len(sent), "#l64"]]) == (
        "dell\u2019art. 7 della legge 1\u00b0 marzo 1986, n. 64", [[5, 11, "#art7"], [18, len(sent) - 1, "#l64"]])
