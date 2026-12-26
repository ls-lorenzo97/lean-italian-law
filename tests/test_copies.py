"""The second copies a source prints (tools/copies.py): commi printed again right after themselves
and articles printed twice in one part are kept once; everything that only looks alike stays."""
import gzip
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ("tools", os.path.join("tools", "regions"), os.path.join("tools", "state")):
    sys.path.insert(0, os.path.join(ROOT, d))

import copies  # noqa: E402
import parse as P  # noqa: E402


def commi(*rows):
    return [{"n": n, "e": "", "t": t, "r": []} for n, t in rows]


def article(n, h, *rows):
    return {"e": "", "n": n, "d": None, "h": h, "c": commi(*rows)}


def nums(cs):
    return [c["n"] for c in cs]


def test_a_run_of_commi_printed_again_right_after_itself_is_kept_once():
    assert nums(copies.commi_once(commi(("1.", "Uno."), ("1.", "Uno."), ("2.", "Due.")))) == ["1.", "2."]
    assert nums(copies.commi_once(commi(("1.", "Uno."), ("2.", "Due."), ("1.", "Uno."), ("2.", "Due.")))) == ["1.", "2."]
    # Sardegna, l.r. 29/1998, art. 5: "3 4 5" four times in a row
    run = [("3.", "Tre."), ("4.", "Quattro."), ("5.", "Cinque.")]
    assert nums(copies.commi_once(commi(("1.", "Uno."), *run, *run, *run, ("6.", "Sei.")))) == ["1.", "3.", "4.", "5.", "6."]
    # Normattiva numbers its notes "((1))": the number is not text of the comma
    assert len(copies.commi_once(commi(("1.", "Uno.  Due."), ("1.", "Uno.\nDue.\n((1))")))) == 1


def test_commi_that_only_look_alike_stay():
    # two lists of one article, each with its own "1." (Calabria, l.r. 40/2015, art. 15)
    lists = commi(("1.", "La parola è sostituita; b) all'articolo 3:"), ("2.", "Altro."), ("1.", "La parola è sostituita;"))
    assert copies.commi_once(lists) == lists
    # the same number with other words: two versions of the comma
    two = commi(("1.", "Uno."), ("1.", "Uno, modificato."))
    assert copies.commi_once(two) == two
    # a run printed again, but not right after itself, may stand in another list
    apart = commi(("1.", "Cassa."), ("2.", "Banca."), ("3.", "Altro."), ("1.", "Cassa."), ("2.", "Banca."))
    assert copies.commi_once(apart) == apart
    # lines with no number, or a number with no text, are not a comma printed twice
    plain = commi(("", "OMISSIS"), ("", "OMISSIS"), ("1.", ""), ("1.", ""))
    assert copies.commi_once(plain) == plain


def test_an_article_printed_twice_in_a_part_is_kept_once():
    one, two = article("Art. 1", "Oggetto", ("1.", "Uno.")), article("Art. 2", "Fine", ("1.", "Due."))
    # Basilicata, l.r. 30/2001: "1 2", then "2" again
    assert copies.articles_once([one, two, article("art. 2", "Fine", ("1.", " Due."))]) == [one, two]
    # another heading or other words: another article, or another version of it
    for other in (article("Art. 2", "Altro", ("1.", "Due.")), article("Art. 2", "Fine", ("1.", "Due, modificato."))):
        assert copies.articles_once([one, two, other]) == [one, two, other]
    # an article with no text, or with no number, says nothing about being a copy
    for empty in (article("Art. 2", "Fine"), article("Art. 2", "Fine", ("", "")), article("", "Fine", ("1.", "Due."))):
        assert copies.articles_once([empty, dict(empty)]) == [empty, empty]


def test_the_parts_of_a_law_are_read_apart():
    # an annex may hold an article equal to one of the law (Friuli-Venezia Giulia, reg. 217/2001)
    law = {"parts": [{"name": "", "articles": [article("Art. 1", "Oggetto", ("1.", "Uno."), ("1.", "Uno."))]},
                     {"name": "Allegato A", "articles": [article("Art. 1", "Oggetto", ("1.", "Uno."))]}]}
    assert copies.law_once(law) is law
    assert [[nums(a["c"]) for a in p["articles"]] for p in law["parts"]] == [[["1."]], [["1."]]]


@pytest.mark.parametrize("module", ["common", "southcommon", "cs_common", "harvest", "nordovest"])
def test_every_regional_model_is_written_without_second_copies(module, tmp_path, monkeypatch):
    m = __import__(module)
    law = {"key": "legge.regionale.prova:2001-01-01;1", "kind": "legge.regionale", "date": "2001-01-01", "number": "1",
           "title": "", "status": "live", "status_note": "", "source": "",
           "parts": [{"name": "", "articles": [article("Art. 1", "Oggetto", ("1.", "Uno.")),
                                               article("Art. 1", "Oggetto", ("1.", "Uno."))]}]}
    if module == "southcommon":
        monkeypatch.setattr(m, "SHARED", str(tmp_path))
        path = m.write_model("prova", [law])
    elif module == "cs_common":
        path = m.write_model("prova", [law], str(tmp_path))
    elif module == "nordovest":
        path = m.write_model("prova", [law], str(tmp_path))
    else:
        monkeypatch.setattr(m, "MODEL", str(tmp_path))
        path = m.write_model("prova", [law])
    with gzip.open(path, "rt", encoding="utf-8") as f:
        [got] = [json.loads(x) for x in f]
    assert len(got["parts"][0]["articles"]) == 1


AKN_TWICE = """<akomaNtoso xmlns="http://docs.oasis-open.org/legaldocml/ns/akn/3.0"><act name="d"><meta/><body>
<article eId="art_2"><num>Art. 2.</num><heading>Soggetti</heading>
<paragraph><num>1.</num><content><p>Possono beneficiare i confidi.</p></content></paragraph>
<paragraph><num>1.</num><content><p>Possono beneficiare i confidi.
((1))</p></content></paragraph>
<paragraph><content><p>---------------

AGGIORNAMENTO (1)

La L. 30 dicembre 2024, n. 207 ha disposto l'abrogazione.</p></content></paragraph></article></body></act></akomaNtoso>"""


def test_a_state_comma_printed_twice_is_read_once():
    # D.P.R. 315/1997, artt. 2 and 6: Normattiva prints each comma twice, the second with the number of its note
    [a] = P.parse_xml(AKN_TWICE.encode(), "x")["parts"][0]["articles"]
    assert [(c["n"], bool(c.get("note"))) for c in a["c"]] == [("1.", False), ("", True)]
