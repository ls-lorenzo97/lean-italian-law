"""The Constitution among the acts that a reference can go to (tools/state/index.py, tools/state/refs.py)."""
import gzip
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tools", "state")]

import index as ixm  # noqa: E402
import refs as R  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "tools"))
import who_cites as W  # noqa: E402

COST = "costituzione:1947-12-27"
GONE = "ARTICOLO ABROGATO DALLA L. COSTITUZIONALE 18 OTTOBRE 2001, N. 3"


def article(n, text, context="cost", repealed=False):
    return {"label": str(n), "desig": [n, 0, 0, 0], "context": context, "text": text, "commi": [text], "commi_reliable": False,
            "repealed": repealed}


MODEL = {"key": "cost", "title": "Costituzione della Repubblica italiana", "date": "1947-12-27", "articles": [
    article(1, "L'Italia è una Repubblica democratica, fondata sul lavoro."), article(117, "La potestà legislativa è esercitata dallo Stato."),
    article(130, GONE, repealed=True), article(13, "I membri di Casa Savoia non sono elettori.", "cost-disp")]}


@pytest.fixture
def models(tmp_path, monkeypatch):
    (tmp_path / "cost.json").write_text(json.dumps(MODEL), encoding="utf-8")
    (tmp_path / "V").mkdir()
    law = {"key": "legge:2005-02-02;7", "kind": "legge", "date": "2005-02-02", "number": "7", "title": "T", "parts": [
        {"name": "", "articles": [{"n": "Art. 1.", "d": [1, 0, 0, 0], "e": "art_1", "c": [{"n": "1.", "e": "", "t": "Testo.", "r": []}]}]}]}
    with gzip.open(tmp_path / "V" / "2005.jsonl.gz", "wt", encoding="utf-8") as f:
        f.write(json.dumps(law) + "\n")
    monkeypatch.setattr(ixm, "MODEL", str(tmp_path))
    monkeypatch.setattr(ixm, "INDEX", str(tmp_path / "index.pkl"))
    monkeypatch.setattr(ixm, "CONSTITUTION", str(tmp_path / "cost.json"))
    return tmp_path


def test_the_constitution_is_an_act_of_the_index(models):
    ixm.main()
    ix = ixm.load()
    act = ix["acts"][COST]
    assert (act.kind, act.date, act.status) == ("costituzione", "1947-12-27", "live")
    (name, arts, n, unread), = act.parts  # the transitional provisions have numbers of their own, and no reference goes to them
    assert (name, n, unread) == ("", 3, 0)
    assert arts[1, 0, 0, 0] == (False, {}, "", {})  # its commi have no numbers: none is judged
    assert arts[130, 0, 0, 0][0] and arts[130, 0, 0, 0][2] == GONE
    assert "legge:2005-02-02;7" in ix["acts"]


def test_without_the_text_of_the_constitution_no_index_is_written(models):
    (models / "cost.json").unlink()
    with pytest.raises(SystemExit, match="tools/akn.py"):
        ixm.main()
    assert not (models / "index.pkl").exists()


@pytest.fixture
def read(models, monkeypatch):
    ixm.main()
    monkeypatch.setattr(R, "IX", ixm.load())

    def one(t, tags=(), title="Norme in materia di bilancio", part=0):
        ctx = R.Ctx({"key": "legge:2005-02-02;7", "date": "2005-02-02", "title": title}, part, {}, set())
        return [(r["d"] and r["d"][0], r["key"]) for r in R.extract(ctx, 0, t, R.coded_links(t, list(tags), ctx))]
    return one


@pytest.mark.parametrize("t", [
    "ai sensi dell'articolo 117 della Costituzione", "ai sensi dell'art. 117 della costituzione.", "(art. 117 Cost.)",
    "ai sensi dell'articolo 117, secondo comma, lettera e), della Costituzione, le Regioni",
    "ai sensi dell'articolo 117 della Costituzione della Repubblica", "ai sensi dell'articolo 117 della Costituzione della Repubblica italiana",
    "ai sensi dell'articolo 117 della Costituzione della Repubblica Italiana", "ai sensi dell'articolo 117 della Costituzione Nella seduta",
    "ai sensi dell'articolo 117 della Costituzione e della legge",
    # l. 339/1971, art. 6
    "la designazione a norma del secondo comma dell'articolo 117 della Costituzione dei delegati della Regione"])
def test_the_constitution_named_in_words(t, read):
    assert read(t)[0] == (117, COST)


@pytest.mark.parametrize("t", [
    "l'articolo 19 della Costituzione dell'Organizzazione internazionale del lavoro",
    "l'articolo 22 della Costituzione dell'Unione postale universale", "l'articolo 5 della Costituzione degli Stati Uniti",
    "l'articolo 4 della Costituzione della Repubblica Federativa del Brasile", "l'articolo 19 della Costituzione dell'ILO",
    "l'articolo 7 della Costituzione europea", "l'articolo 36 della Costituzione politica della Colombia", "l'articolo 7 della Costituzione della Repubblica di Colombia",
    "l'articolo 7 della Costituzione della Repubblica Slovacca", "l'articolo 2 della costituzione dell'Organizzazione mondiale della sanita'"])
def test_the_constitution_of_another_body_or_state(t, read):
    assert [k for _, k in read(t)] == [R.OUTSIDE]


@pytest.mark.parametrize("what", ["di parte civile", "della societa' di gestione", "dell'Ente"])
def test_the_making_of_a_body_is_no_constitution(what, read):
    assert read(f"dell'articolo 5, costituzione {what}") == read(f"dell'articolo 5, nomina {what}")


def test_in_a_treaty_the_constitution_is_not_said_to_be_the_italian_one(read):
    # l. 7 April 2005, n. 57, the treaty for a constitution of Europe: "gli articoli III-130 e III-265 della Costituzione"
    title = "Ratifica ed esecuzione del Trattato che adotta una Costituzione per l'Europa"
    assert [k for _, k in read("Nonostante l'articolo 130 della Costituzione", title=title, part=1)] == [R.OUTSIDE]
    assert read("l'articolo 117 della Costituzione della Repubblica italiana", title=title, part=1) == [(117, COST)]
    assert read("l'articolo 117 della Costituzione", title=title) == [(117, COST)]  # the law itself


@pytest.mark.parametrize("t", [
    # d.P.R. 1717/1965, d.P.R. 375/1994: the Constitution of the Universal Postal Union. The Italian one has no "paragrafo"
    "in conformita' rispettivamente agli articoli 31, paragrafo 2, e 33 della Costituzione ed alle clausole finali del Regolamento generale",
    "ai sensi dell'articolo 14, paragrafo 2 della Costituzione se sono muniti dei poteri", "di cui all'art. 21 par. 4 della Costituzione"])
def test_an_article_with_paragraphs_is_of_another_constitution(t, read):
    assert {k for _, k in read(t)} == {R.OUTSIDE}


@pytest.mark.parametrize("t", ["ai sensi del paragrafo 4 e dell'articolo 117 della Costituzione", "di cui al paragrafo 2 dell'allegato, e l'articolo 117 della Costituzione"])
def test_a_paragraph_of_something_else_says_nothing(t, read):
    assert (117, COST) in read(t)


def test_in_the_acts_of_the_postal_union_the_constitution_is_its_own(read):
    # d.P.R. 13 April 1994, n. 375, annexes 49 and 66
    title = "Regolamento recante modifica agli atti costitutivi dell'Unione postale universale, secondo i documenti firmati a Washington"
    assert read("L'articolo 4 della Costituzione non e' applicabile al presente Accordo.", title=title, part=66) == [(4, R.OUTSIDE)]
    assert read("Visto l'articolo 87 della Costituzione;", title=title) == [(87, COST)]  # the decree itself


LINK = "/akn/it/act/costituzione/stato/1947-12-27/const/!main#art_"


@pytest.mark.parametrize("t, words, n", [
    # c.p.p., art. 552; d.m. 53/2015, art. 6; d.lgs. 192/2023, art. 1; d.lgs. 194/2026, art. 6
    ("le nullita' indicate nell'articolo 81 commi 2 e 3, la costituzione di parte civile", "3, la costituzione", 81),
    ("dall'articolo 106 e la costituzione di una stabile organizzazione in Italia", "articolo 106 e la costituzione", 106),
    ("l'articolo 77 e' sostituito dal seguente: \u00abArt. 77 (Costituzione). - 1. Ai fini dell'esercizio", "Art. 77 (Costituzione", 77),
    ("entro i termini di costituzione di cui all'articolo 66 del decreto", "costituzione di cui all'articolo 66", 66),
    ("con delega di cui al precedente articolo 8, lettera d), alla costituzione di alloggi", "articolo 8", 8),
    # l. 401/1990, art. 19
    ("di cui al comma 3 dell'articolo 7 e della costituzione dei fondi di scorta", "comma 3 dell'articolo 7 e della costituzione", 7)])
def test_a_link_to_the_constitution_on_other_words(t, words, n, read):
    s = t.index(words)
    found = read(t, [(s, s + len(words), LINK + str(n))])
    assert found and COST not in [k for _, k in found]


@pytest.mark.parametrize("t, words, n", [
    ("Visto l'articolo 87 della Costituzione;", "articolo 87 della Costituzione", 87), ("Visto l'art. 87, quinto comma, della Costituzione;", "art. 87", 87),
    ("nei limiti dell'art. 61 della, Costituzione", "61 della, Costituzione", 61), ("gli articoli 5 e 128 della Costituzione", "5", 5),
    ("All'articolo 59 della Costituzione, il secondo comma e' sostituito", "articolo 59 della Costituzione", 59)])
def test_a_link_to_the_constitution_on_its_name(t, words, n, read):
    s = t.index(words)
    assert (n, COST) in read(t, [(s, s + len(words), LINK + str(n))])


def test_a_link_in_a_treaty_that_has_a_constitution_of_its_own(read):
    t = "conformemente all'articolo III-101, quarto comma della Costituzione"
    title = "Ratifica ed esecuzione del Trattato che adotta una Costituzione per l'Europa"
    assert COST not in [k for _, k in read(t, [(t.index("101"), len(t), LINK + "101-com4")], title=title, part=1)]


@pytest.mark.parametrize("t", ["\u00abArt. 62 (Costituzione). - 1. Il consiglio", "\u00abArt. 5-bis (Costituzione strutture regionali in Udine) - 1.",
                               "Art. 65 - Costituzione. - Presso l'istituto", "\u00abArt. 12. Costituzione del consiglio. 1.", "Art. 11, comma 5 (Costituzione e funzionamento degli organi)"])
def test_a_heading_is_no_constitution(t, read):
    assert COST not in [k for _, k in read(t)]


def test_the_short_ways_to_write_it(read):
    assert read("nel rispetto dei limiti fissati dall'art. 117 Costituzione, promuove") == [(117, COST)]
    assert read("ai sensi dell'art. 117 dello Costituzione") == [(117, COST)]


@pytest.mark.parametrize("words", ["Costituzione", "la Costituzione", "Cost.", "urn:nir:stato:costituzione:1947-12-27"])
def test_who_cites_the_constitution(words):
    assert W.find_act(words, {COST, "legge:1988-08-23;400"}) == COST


def test_the_constitution_is_not_counted_among_the_acts_of_the_exports(tmp_path, monkeypatch):
    # docs/state.md and the front page say how many acts Normattiva's open data hold, and how many of them have their text checked
    import gen_lean as G
    monkeypatch.setattr(G, "RESULTS", str(tmp_path))
    law = ixm.Act("legge", "2005-02-02", "7", "T", "live", "", [])
    cost = ixm.Act("costituzione", "1947-12-27", "", "Costituzione", "live", "", [])
    G.write_results([], [], [COST, "legge:2005-02-02;7"], {COST: cost, "legge:2005-02-02;7": law}, {})
    counts = json.loads((tmp_path / "counts.json").read_text())
    assert (counts["corpus:all"], counts["corpus:live"]) == (1, 1)


def test_the_regional_counts_are_written_beside_the_constitution(tmp_path, monkeypatch):
    # tools/regions/region_gen_lean.py gives gen_lean.py its own index, in which the Constitution is among the acts of the State
    sys.path.insert(0, os.path.join(ROOT, "tools", "regions"))
    import region_gen_lean as RG
    G = RG.G
    for name in ("write_results", "ixm"):
        monkeypatch.setattr(G, name, getattr(G, name))  # put back after the test: RG.main() sets them
    law = ixm.Act("legge.regionale", "2005-02-02", "7", "T", "live", "", [])
    cost = ixm.Act("costituzione", "1947-12-27", "", "Costituzione", "live", "", [])
    acts = {COST: cost, "legge.regionale.umbria:2005-02-02;7": law}
    monkeypatch.setattr(G, "RESULTS", str(tmp_path))
    monkeypatch.setattr(RG.region_refs, "setup", lambda: None)
    monkeypatch.setattr(RG.region_refs.R, "IX", {"acts": acts})
    monkeypatch.setattr(RG.region_refs, "REG", {"acts": {k: a for k, a in acts.items() if k != COST}, "src": {"legge.regionale.umbria:2005-02-02;7": "umbria"}})
    monkeypatch.setattr(RG.common, "models", lambda: [])
    monkeypatch.setattr(G, "main", lambda: G.write_results([], [], list(acts), acts, {}))
    RG.main()
    counts = json.loads((tmp_path / "counts.json").read_text())
    assert (counts["corpus:all"], counts["corpus:umbria:live"]) == (1, 1)
