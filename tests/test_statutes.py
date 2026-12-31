"""The statute of a Region among the acts that a reference can go to (tools/state/statutes.py, tools/state/refs.py)."""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tools", "regions"), os.path.join(ROOT, "tools", "state")]

import index as ixm  # noqa: E402
import refs as R  # noqa: E402
import region_index as RI  # noqa: E402
import region_refs as RR  # noqa: E402
import statutes  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "tools"))
import who_cites as W  # noqa: E402

SARDEGNA = "legge.costituzionale:1948-02-26;3"
AOSTA = "legge.costituzionale:1948-02-26;4"
TRENTINO_1948 = "legge.costituzionale:1948-02-26;5"
TRENTINO = "decreto.del.presidente.della.repubblica:1972-08-31;670"
FRIULI = "legge.costituzionale:1963-01-31;1"
SICILIA = "regio.decreto.legislativo:1946-05-15;455"
UMBRIA = "legge.regionale.umbria:2005-04-16;21"
ABROGATO = "ARTICOLO ABROGATO DALLA L. COSTITUZIONALE 31 GENNAIO 2001, N. 2"


def text(numbers, gone=()):
    return {(n, 0, 0, 0): (n in gone, {}, ABROGATO if n in gone else "", {}) for n in numbers}


def act(key, *parts):
    kind, rest = key.split(":")
    date, number = rest.split(";")
    return ixm.Act(kind, date, number, "", "live", "", [(name, arts, len(arts), 0) for name, arts in parts])


ACTS = {SARDEGNA: act(SARDEGNA, ("", text(range(1, 59), {29, 32}))), AOSTA: act(AOSTA, ("", text(range(1, 53), {28}))),
        TRENTINO_1948: act(TRENTINO_1948, ("", text(range(1, 98)))), FRIULI: act(FRIULI, ("", text(range(1, 71)))),
        TRENTINO: act(TRENTINO, ("", text([1])), ("Testo unificato", text(range(1, 116), {78}))),
        SICILIA: act(SICILIA, ("", text([1])), ("Statuto della Regione siciliana", text(range(1, 44)))),
        UMBRIA: act(UMBRIA, ("", text(range(1, 86), {82})))}


@pytest.fixture
def read(monkeypatch):
    by_dn = {}
    for k in ACTS:
        by_dn.setdefault((ACTS[k].date, ACTS[k].number), []).append(k)
    monkeypatch.setattr(R, "IX", {"acts": ACTS, "by_dn": by_dn, "by_kyn": {}})
    monkeypatch.setattr(RR, "REG", {"acts": {UMBRIA: ACTS[UMBRIA]}, "dn": {}, "yn": {}, **RI.regulations({})})

    def one(t, region=None, date="2008-02-02", title="Norme in materia di bilancio", texts=None, part=0, parts=None):
        kind = "legge" if not region else "legge.provinciale." + region if region.startswith("provincia") else "legge.regionale." + region
        monkeypatch.setattr(R, "ACT_HOOK", RR.act_hook if region else None)
        ctx = R.Ctx({"key": f"{kind}:{date};7", "date": date, "title": title, **({"parts": parts} if parts else {})}, part, {}, set())
        ctx.texts = texts or [t]
        out = []
        for r in R.extract(ctx, 0, t, []):
            out.append((r["d"] and r["d"][0], r["key"], R.check(r, ctx)[0]))
        return out
    return one


@pytest.mark.parametrize("words, key", [
    ("Statuto speciale per la Sardegna", SARDEGNA), ("Statuto speciale della Sardegna", SARDEGNA), ("Statuto speciale della Regione autonoma della Sardegna", SARDEGNA),
    ("statuto speciale per la Valle d'Aosta", AOSTA), ("Statuto speciale della Regione autonoma Valle d\u2019Aosta", AOSTA), ("statuto speciale per la Regione Valle D'Aosta", AOSTA),
    ("Statuto speciale della Regione autonoma Friuli-Venezia Giulia", FRIULI), ("Statuto della Regione Autonoma Friuli Venezia Giulia", FRIULI),
    ("Statuto speciale per il Trentino-Alto Adige", TRENTINO), ("statuto speciale per la regione Trentino - Alto Adige/S\u00fcdtirol", TRENTINO),
    ("Statuto della Regione siciliana", SICILIA), ("Statuto siciliano", SICILIA), ("statuto speciale della Regione siciliana", SICILIA),
    ("Statuto di autonomia della Regione Friuli-Venezia Giulia", FRIULI), ("nuovo statuto speciale per il Trentino-Alto Adige", TRENTINO)])
@pytest.mark.parametrize("region", [None, "umbria"])
def test_a_statute_with_the_name_of_its_region(words, key, region, read):
    assert read(f"ai sensi dell'articolo 5 dello {words}, la Giunta", region) == [(5, key, "ok")]


@pytest.mark.parametrize("region, key", [("sardegna", SARDEGNA), ("valle.d.aosta", AOSTA), ("friuli.venezia.giulia", FRIULI), ("sicilia", SICILIA),
                                         ("trentino.alto.adige", TRENTINO), ("provincia.trento", TRENTINO), ("provincia.bolzano", TRENTINO)])
@pytest.mark.parametrize("words", ["Statuto speciale", "statuto speciale", "Statuto di autonomia", "Statuto d'autonomia", "Statuto speciale di autonomia",
                                   "Statuto regionale di autonomia", "statuto regionale", "Statuto della Regione", "Statuto"])
def test_in_the_acts_of_a_special_region_its_own(region, key, words, read):
    assert read(f"La presente legge \u00e8 dichiarata urgente ai sensi dell'articolo 5 dello {words} ed entra in vigore", region) == [(5, key, "ok")]


def test_an_article_that_the_statute_no_longer_has_in_force(read):
    assert read("a norma dell'articolo 78 dello Statuto speciale", "provincia.trento") == [(78, TRENTINO, "article-repealed")]
    assert read("a norma dell'art. 28 dello Statuto speciale per la Valle d'Aosta") == [(28, AOSTA, "article-repealed")]


def test_before_the_testo_unico_of_1972_the_statute_of_1948(read):
    # l.r. Trentino-Alto Adige 20/1953, art. 3
    t = "ai sensi dell'art. 49 dello Statuto Speciale per il Trentino - Alto Adige ed entrer\u00e0 in vigore"
    assert read(t, "trentino.alto.adige", "1953-11-20") == [(49, TRENTINO_1948, "ok")]
    assert read(t, "trentino.alto.adige", "1972-11-10") == [(49, TRENTINO_1948, "ok")]  # it came out on 20 November
    assert read(t, "trentino.alto.adige", "1973-01-10") == [(49, TRENTINO, "ok")]


@pytest.mark.parametrize("region, date, key", [("sicilia", "2010-01-01", SICILIA), ("provincia.bolzano", "2010-01-01", TRENTINO)])
def test_article_1_is_of_the_statute_and_not_of_the_decree_that_approves_it(region, date, key, read, monkeypatch):
    assert read("ai sensi dell'articolo 1 dello Statuto speciale", region, date) == [(1, key, "ok")]


@pytest.mark.parametrize("t", [
    # l.r. Sardegna 32/1982, l.r. Marche 15/1975, l.r. Emilia-Romagna 6/2004, l.r. Calabria 10/1991
    "di cui all'articolo 14 dello Statuto dell'azienda stessa, facente parte integrante", "ai sensi dell'art. 5 dello statuto dell'Insor", "l'articolo 6 dello statuto della Provincia di Bologna",
    "alle modificazioni dell'articolo 5 dello statuto consortile", "in base all'articolo 5 del proprio statuto", "ai sensi dell'articolo 5 del suo Statuto", "di cui all'articolo 5 del presente Statuto",
    "ai sensi dell'art. 5 dello Statuto del Banco, approvato con decreto", "dell'articolo 5 dello Statuto delle Nazioni Unite", "l'articolo 5 dello Statuto dell'Associazione"])
@pytest.mark.parametrize("region", ["sardegna", "umbria"])
def test_the_statute_of_another_body(t, region, read):
    assert {k for _, k, _ in read(t, region)} <= {R.OUTSIDE}


def test_the_statute_alone_where_the_article_speaks_of_another(read):
    # "lo Statuto del Consorzio ... all'articolo 5 dello Statuto": the consortium's
    texts = ["Lo statuto del Consorzio \u00e8 approvato dal Presidente.", "Le modifiche dell'articolo 5 dello Statuto sono approvate dalla Giunta."]
    assert read(texts[1], "sardegna", texts=texts) == [(5, R.OUTSIDE, "outside")]
    texts[1] = "La presente legge \u00e8 dichiarata urgente ai sensi dell'articolo 33 dello Statuto ed entra in vigore il giorno della pubblicazione."
    assert read(texts[1], "sardegna", texts=texts) == [(33, SARDEGNA, "ok")]  # what only the Region's statute rules
    assert read("Lo Statuto dell'Ente \u00e8 modificato. (Articolo omesso in quanto impugnato dal Commissario dello Stato ai sensi dell'art. 28 dello Statuto)", "sicilia") == [
        (28, SICILIA, "ok")]


def test_the_statute_under_which_the_commissioner_for_sicily_challenges_a_law(read):
    # the Gazzetta files l.r. Sicilia 34/1995 under Valle d'Aosta too, whose statute has an article 28 of its own
    t = "(Comma omesso in quanto impugnato, ai sensi dell'art. 28 dello statuto, dal Commissario dello Stato per la Regione siciliana)."
    assert read(t, "valle.d.aosta") == read(t) == [(28, SICILIA, "ok")]


def test_the_title_that_names_the_statute_of_a_body(read):
    t = "le iniziative di cui all'articolo 4 dello Statuto"
    assert read(t, "sardegna", title="Approvazione dello Statuto della XV Comunit\u00e0 Montana denominata \u00abDel Barigadu\u00bb") == [(4, R.OUTSIDE, "outside")]
    assert read(t, "sardegna", title="Istituzione di agenzie ai sensi dell'articolo 54 dello Statuto") == [(4, SARDEGNA, "ok")]  # r.r. Lazio 11/2008


@pytest.mark.parametrize("key", ["decreto.presidente.provincia.provincia.trento:2022-06-30;10-67/Leg", "decreto.presidente.giunta.provinciale.provincia.trento:1998-06-30;10-67/Leg",
                                 "regolamento.provinciale.provincia.bolzano:2004-12-14;41"])
def test_the_regulations_of_a_province(key, read):
    ctx = R.Ctx({"key": key, "date": key.split(":")[1][:10], "title": "T"}, 0, {}, set())
    assert statutes.region_of(ctx) == "trentino.alto.adige"


def test_its_own_statute_of_the_region_itself(read):
    # l.r. Sardegna 26/1997, art. 1
    assert read("ispirandosi ai principi fissati dagli articoli 3, 4 e 5 del proprio Statuto speciale", "sardegna") == [(n, SARDEGNA, "ok") for n in (3, 4, 5)]


@pytest.mark.parametrize("t", [
    # l.r. Emilia-Romagna 20/2014, l.r. Umbria 16/1994
    "La Regione, in attuazione delle finalit\u00e0 previste all'articolo 5 del proprio Statuto, promuove le attivit\u00e0 cinematografiche",
    "1. La Regione dell'Umbria, in armonia con l'art. 5 del proprio Statuto, promuove la Fondazione", "Con la presente legge la Regione, a norma dell'articolo 5 del suo statuto, tutela la lingua"])
def test_where_the_region_is_the_subject_its_own_statute_is_the_one_of_the_region(t, read):
    assert read(t, "umbria") == [(5, UMBRIA, "ok")]


@pytest.mark.parametrize("t", [
    "La Regione partecipa al consorzio che, ai sensi dell'articolo 5 del proprio statuto, gestisce il parco", "La Regione contribuisce alle spese. L'ente, a norma dell'articolo 5 del proprio Statuto, delibera",
    "La Regione, sentito il consorzio il quale delibera a norma dell'articolo 5 del proprio statuto, provvede"])
def test_the_own_statute_of_a_body_of_which_the_region_speaks(t, read):
    assert read(t, "umbria") == [(5, R.OUTSIDE, "outside")]


def test_in_small_letters_where_the_act_speaks_of_no_other_statute(read):
    # l.r. Friuli-Venezia Giulia 7/1988, art. 83
    t = "gli altri provvedimenti soggetti al controllo della Corte dei conti ai sensi dell'art. 58 dello statuto, emessi dagli organi"
    acts = {"plain": ["Gli organi della Regione.", t], "other": ["L'ente adotta il proprio statuto.", t], "body": ["Lo statuto dell'ente \u00e8 approvato.", t]}
    for name, key in (("plain", FRIULI), ("other", R.OUTSIDE), ("body", R.OUTSIDE)):
        parts = [{"name": "", "articles": [{"n": f"Art. {i}.", "c": [{"t": x}]} for i, x in enumerate(acts[name], 1)]}]
        assert [k for _, k, _ in read(t, "friuli.venezia.giulia", parts=parts)] == [key]


def test_in_small_letters_the_statute_alone_is_not_said_whose(read):
    assert read("i soggetti di cui all'articolo 5 dello statuto, nominati dal consiglio", "valle.d.aosta") == [(5, R.OUTSIDE, "outside")]
    assert read("ai sensi dell'articolo 31 dello statuto ed entrera' in vigore il giorno", "valle.d.aosta") == [(31, AOSTA, "ok")]


@pytest.mark.parametrize("words", ["Statuto", "Statuto regionale", "Statuto della Regione", "Statuto della Regione Umbria", "vigente Statuto regionale", "nuovo Statuto regionale"])
def test_the_statute_in_force_of_an_ordinary_region(words, read):
    assert read(f"ai sensi dell'articolo 38, comma 1, dello {words}", "umbria") == [(38, UMBRIA, "ok")]
    assert read(f"ai sensi dell'articolo 82 dello {words}", "umbria") == [(82, UMBRIA, "article-repealed")]
    # before it there was another statute, which the acts of then mean
    assert read(f"ai sensi dell'articolo 38, comma 1, dello {words}", "umbria", "1994-06-14") == [(38, R.OUTSIDE, "outside")]


def test_a_region_whose_statute_the_tools_do_not_hold(read):
    assert read("ai sensi dell'articolo 44 dello Statuto ed entra in vigore", "veneto") == [(44, R.OUTSIDE, "outside")]


@pytest.mark.parametrize("words", ["statuto speciale", "Statuto", "predetto statuto", "statuto di autonomia"])
def test_in_the_rules_that_apply_a_statute_that_one(words, read):
    title = "Norme di attuazione dello statuto speciale per il Trentino-Alto Adige in materia di urbanistica"
    assert read(f"ai sensi dell'articolo 8 del {words}, sono esercitate", title=title, date="1974-03-22") == [(8, TRENTINO, "ok")]
    assert read(f"ai sensi dell'articolo 8 del {words}, sono esercitate") == [(8, R.OUTSIDE, "outside")]
    both = "Norme sugli statuti speciali per la Sardegna e per la Valle d'Aosta"
    assert read(f"ai sensi dell'articolo 8 del {words}, sono esercitate", title=both) == [(8, R.OUTSIDE, "outside")]


@pytest.mark.parametrize("words", ["vigente Statuto", "relativo statuto", "loro statuto", "rispettivo Statuto"])
def test_an_article_of_a_statute_is_not_one_of_the_act_that_speaks_of_it(words, read):
    assert read(f"secondo l'articolo 1 del {words}, i consorzi") == [(1, R.OUTSIDE, "outside")]


@pytest.mark.parametrize("t", [
    # c.c., art. 2365; d.lgs. 58/1998, art. 147-ter.1; d.lgs. 103/1996, art. 6
    "Fermo quanto disposto dagli articoli 24 e 25, lo statuto puo' attribuire alla competenza dell'organo amministrativo", "Fermo quanto previsto all'articolo 24, commi 1-ter, 3 e 4, lo statuto puo' prevedere",
    "Gli enti di cui agli articoli 24 e 25 assumono natura di fondazione. Lo statuto deve contenere", "Nei casi dell'articolo 24, il proprio statuto e' modificato"])
def test_a_statute_that_does_something_is_not_the_one_of_the_article_before(t, read):
    assert {k for _, k, _ in read(t)} == {"@self"} and {k for _, k, _ in read(t, "sardegna")} == {"@self"}


def test_inside_a_statute_the_word_is_the_statute_itself(read, monkeypatch):
    t = "La Regione, nei limiti dell'articolo 4 del presente Statuto e dell'articolo 5 dello Statuto, emana leggi"
    ctx = R.Ctx({"key": FRIULI, "date": "1963-01-31", "title": "Statuto speciale della Regione Friuli-Venezia Giulia."}, 0, {}, set())
    ctx.texts = [t]
    refs = R.extract(ctx, 0, t, [])
    assert [(r["d"][0], R.check(r, ctx)[0], r["target"]) for r in refs] == [(4, "ok", FRIULI), (5, "ok", FRIULI)]


def test_the_statute_of_the_taxpayer_and_of_the_workers_are_acts_of_the_state(read, monkeypatch):
    taxpayer, workers = "legge:2000-07-27;212", "legge:1970-05-20;300"
    for k in (taxpayer, workers):
        monkeypatch.setitem(ACTS, k, act(k, ("", text(range(1, 40)))))
    for region in (None, "sardegna"):
        assert read("ai sensi dell'articolo 5 dello Statuto dei diritti del contribuente", region) == [(5, taxpayer, "ok")]
        assert read("ai sensi dell'articolo 18 dello Statuto dei lavoratori", region) == [(18, workers, "ok")]


def test_regions_with_a_special_statute_are_no_statute(read):
    t = "ai sensi dell'articolo 5, nelle Regioni a statuto speciale e nelle province autonome"
    assert [k for _, k, _ in read(t)] != [SARDEGNA] and all(k not in ACTS for _, k, _ in read(t, "sardegna"))


def test_the_link_of_sardegna_to_its_statute(monkeypatch):
    monkeypatch.setattr(R, "IX", {"acts": ACTS, "by_kyn": {("legge.costituzionale", "1948", "3"): [SARDEGNA]}})
    url = "https://leggiregionali.regione.sardegna.it/statuto/3/1948/articolo/33"
    assert RR.href_hook(url)[:2] == (SARDEGNA, "art_33")


@pytest.mark.parametrize("words, key", [("Statuto speciale per la Sardegna", SARDEGNA), ("lo Statuto della Regione siciliana", SICILIA), ("Statuto siciliano", SICILIA),
                                        ("Statuto della Regione Umbria", UMBRIA), ("statuto speciale per il Trentino-Alto Adige", TRENTINO)])
def test_who_cites_a_statute(words, key):
    assert W.find_act(words, set(ACTS) | {"legge:1988-08-23;400"}) == key


def test_who_cites_a_statute_that_no_table_has():
    with pytest.raises(SystemExit, match="no act in the table has this name"):
        W.find_act("Statuto della Regione Veneto", set(ACTS))


def test_the_statute_of_lombardia_is_of_30_august_2008():
    assert statutes.in_force("lombardia", "2008-07-01") is None
    assert statutes.in_force("lombardia", "2008-09-01") == "legge.statutaria.regionale.lombardia:2008-08-30;1"
