"""The short name an act gives to another act, and what it means after that (tools/state/shortnames.py, tools/state/refs.py)."""
import gzip
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tools", "regions"), os.path.join(ROOT, "tools", "state"), os.path.join(ROOT, "tools")]

import index as ixm  # noqa: E402
import refs as R  # noqa: E402
import region_index as RI  # noqa: E402
import region_refs as RR  # noqa: E402
import shortnames as S  # noqa: E402

D152, D42, D114 = "decreto.legislativo:2006-04-03;152", "decreto.legislativo:2004-01-22;42", "decreto.legislativo:1998-03-31;114"
D22, L241 = "decreto.legislativo:1997-02-05;22", "legge:1990-08-07;241"
LR16, LR5, LR4 = (f"legge.regionale.lazio:{x}" for x in ("2014-08-11;16", "2012-03-22;5", "2014-03-19;4"))
RR3 = "regolamento.regionale.lazio:2010-05-24;3"
CDS, CPP = "decreto.legislativo:1992-04-30;285", "decreto.del.presidente.della.repubblica:1988-09-22;447"
TULPS26 = "regio.decreto:1926-11-06;1848"
TULPS, DL745, L400 = "regio.decreto:1931-06-18;773", "decreto.legge:1970-10-26;745", "legge:1988-08-23;400"
OUT = R.OUTSIDE


def act(key, numbers=range(1, 300)):
    kind, rest = key.split(":")
    date, number = rest.split(";")
    arts = {(n, 0, 0, 0): (False, {(c, 1): (False, "") for c in range(1, 20)}, "", {}) for n in numbers}
    return ixm.Act(kind, date, number, "Nuovo codice della strada." if key == CDS else "", "live", "", [("", arts, len(arts), 0)])


ACTS = {k: act(k) for k in (D152, D42, D114, D22, L241, LR16, LR5, LR4, RR3, CDS, CPP, TULPS, TULPS26, DL745, L400)}


@pytest.fixture
def read(tmp_path, monkeypatch):
    """Reads an act, given as its articles (a comma, or a list of them): [(article it stands in, article cited, act)]."""
    by_dn, dn, yn = {}, {}, {}
    for k, a in ACTS.items():
        by_dn.setdefault((a.date, a.number), []).append(k)
        if k.startswith("legge.regionale"):
            dn["lazio", a.date, a.number] = k
            yn.setdefault(("lazio", a.date[:4], a.number), []).append(k)
    monkeypatch.setattr(RR, "REG", {"acts": {}, "dn": dn, "yn": yn, **RI.regulations({RR3: ACTS[RR3]})})

    def one(*articles, region="lazio", date="2022-02-02", kind="regolamento.regionale", every=False, annex=(), links={}, title="Norme"):
        key = f"{kind}.{region}:{date};7" if region else f"{kind}:{date};7"
        own = act(key, range(1, len(articles) + 1))
        own = own._replace(parts=[*own.parts, ("Allegato A", *own.parts[0][1:])]) if annex else own
        monkeypatch.setattr(R, "IX", {"acts": {**ACTS, key: own}, "by_dn": by_dn, "by_kyn": {}})
        monkeypatch.setattr(R, "ACT_HOOK", RR.act_hook if region else None)
        parts = [{"name": name, "articles": [{"e": f"art_{i}", "n": str(i), "d": [i, 0, 0, 0], "h": "", "c": [
            {"n": str(j), "e": f"art_{i}__com_{j}", "t": t, "r": links.get(t, [])} for j, t in enumerate([x] if isinstance(x, str) else x, 1)]}
            for i, x in enumerate(texts, 1)]} for name, texts in (("", articles), ("Allegato A", annex)) if texts]
        with gzip.open(tmp_path / "w.jsonl.gz", "wt", encoding="utf-8") as f:
            f.write(json.dumps({"key": key, "kind": kind, "date": date, "number": "7", "title": title, "status": "live",
                                "parts": parts}) + "\n")
        (tmp_path / "refs").mkdir(exist_ok=True)
        R.process((str(tmp_path / "w.jsonl.gz"), str(tmp_path / "refs" / "w.jsonl.gz")))
        rows = [json.loads(x) for x in gzip.open(tmp_path / "refs" / "w.jsonl.gz", "rt", encoding="utf-8")]
        return [(int(r[2].split("_")[1]), r[6] and r[6][0], r[4], *([r[8]] if every else [])) for r in rows]
    return one


USE = "Il contributo spetta ai soggetti di cui all'articolo 21 {}, che ne fanno domanda."


@pytest.mark.parametrize("words, name, key", [
    # r.r. Lazio 10/2025, art. 1; r.r. Campania 9/2022, art. 1; r.r. Calabria 6/2011, art. 1; r.p. Bolzano 31/2005, art. 1
    ("legge regionale 11 agosto 2014, n. 16 (Norme regionali in materia di attivit\u00e0 culturali), di seguito denominata legge", "della legge", LR16),
    ("Legge regionale 11 agosto 2014, n. 16 (Disposizioni in materia di cooperative di comunit\u00e0), di seguito legge", "della legge", LR16),
    ("Legge regionale n. 16 del 11 agosto 2014 - Norme per la programmazione dell'attivit\u00e0 teatrale - di seguito legge -", "della legge", LR16),
    ("legge regionale 11 agosto 2014, n. 16, e successive modifiche, recante \u00abInterventi per la protezione degli animali\u00bb, di seguito denominata legge",
     "della legge", LR16),
    # r.r. Puglia 7/2009, art. 1: the law, not the one that amended it
    ("legge regionale n. 16 del 11 agosto 2014, come modificata dalla L.R. 22 marzo 2012, n. 5, d'ora innanzi, per brevit\u00e0, citata nel testo come \u201clegge\u201d",
     "della legge", LR16),
    ("legge regionale 11 agosto 2014, n. 16, di riordino delle disposizioni per contrastare la violenza, di seguito denominata legge regionale",
     "della legge regionale", LR16),
    # l.r. Abruzzo 17/2006, art. 1
    ("legge 7 agosto 1990, n. 241: Misure di razionalizzazione, e successive modificazioni ed integrazioni, di seguito denominata: \u00ablegge statale\u00bb",
     "della legge statale", L241),
    # l.r. Emilia-Romagna 10/2007, art. 1; r.r. Friuli-Venezia Giulia 354/2005, art. 1
    ("decreto legislativo 3 aprile 2006, n. 152 (Norme in materia ambientale), di seguito denominato \"decreto\"", "del decreto", D152),
    ("decreto legislativo 3 aprile 2006, n. 152 (di seguito decreto legislativo)", "del decreto legislativo", D152),
    ("decreto legislativo 22 gennaio 2004, n. 42 (Codice dei beni culturali e del paesaggio), di seguito \u00abCodice\u00bb", "del Codice", D42),
    ("decreto legislativo 22 gennaio 2004, n. 42 (Codice dei beni culturali e del paesaggio), di seguito denominato CBC", "del CBC", D42),
    ("decreto legislativo 22 gennaio 2004, n. 42, nel seguito del presente regolamento indicato come \u201ccodice\u201d", "del codice", D42),
    ("legge regionale 11 agosto 2014, n. 16, d'ora in poi chiamata legge", "della legge", LR16),
    # l.r. Marche 47/1996, art. 1; l.r. Sicilia 11/2022
    ("d.lgs. 3 aprile 2006, n. 152 come modificato dal d.lgs. 31 marzo 1998, n. 114 di seguito denominato decreto legislativo di riordino",
     "del decreto legislativo di riordino", D152),
    # l.r. Basilicata 39/2001, art. 1: the acts that amended it are a list
    ("D.Lgs. 3 aprile 2006, n. 152, come modificato dal D.Lgs. 31 marzo 1998, n. 114, dal D.Lgs. 5 febbraio 1997, n. 22 e dal D.Lgs. 22 gennaio 2004, n. 42,"
     " di seguito indicato come \"decreto legislativo di riordino\"", "del decreto legislativo di riordino", D152),
    ("Testo unico delle acque approvato con decreto legislativo 3 aprile 2006, n. 152 (di seguito T.U. acque)", "del T.U. acque", D152)])
def test_an_act_is_cited_by_the_name_given_to_it(words, name, key, read):
    rows = read(f"Il presente regolamento attua l'articolo 9 della {words}, disciplina i criteri per i contributi.".replace("della decreto", "del decreto"),
                USE.format(name))
    assert rows[-1] == (2, 21, key)


@pytest.mark.parametrize("words, name, key", [
    # l.r. Umbria 10/2014, art. 18; l.r. Basilicata 35/2018, art. 4; r.p. Bolzano 11/1989, art. 1; r.r. Puglia 25/2007, art. 1; l.r. Lazio 1/2026
    ("a) per decreto: il decreto legislativo 31 marzo 1998, n. 114 (Riforma della disciplina relativa al settore del commercio);", "del decreto", D114),
    ("a) Decreto: il decreto legislativo 5 febbraio 1997, n. 22 e successive modifiche ed integrazioni; b) ATO: l'ambito;", "del Decreto", D22),
    ("per \"legge\" si intende la legge regionale 11 agosto 2014, n. 16; per \"registro\" il registro;", "della legge", LR16),
    ("a) per \u00abLegge\u00bb, la Legge Regionale n. 16 del 11 agosto 2014 recante \u00abIniziative\u00bb;", "della Legge", LR16),
    ("a) Codice, il decreto legislativo 22 gennaio 2004, n. 42 (Codice dei beni culturali);", "del Codice", D42),
    ("b) \u00abCAD\u00bb: il decreto legislativo 22 gennaio 2004, n. 42, e successive modifiche;", "del CAD", D42),
    ("a) legge regionale, la legge regionale 11 agosto 2014, n. 16;", "della legge regionale", LR16)])
def test_a_list_of_definitions_gives_a_name_too(words, name, key, read):
    assert read(f"Ai fini del presente regolamento si intende: {words}", USE.format(name))[-1] == (2, 21, key)


GIVEN = "Il presente regolamento attua la legge regionale 11 agosto 2014, n. 16 (Norme), di seguito denominata legge, e ne fissa i criteri."


@pytest.mark.parametrize("words", ["della legge", "della medesima legge", "della citata legge", "della legge medesima", "della legge stessa", "della suddetta legge"])
def test_the_name_with_a_word_that_points_back(words, read):
    assert read(GIVEN, USE.format(words))[-1] == (2, 21, LR16)


@pytest.mark.parametrize("words", [
    "della legge di stabilit\u00e0", "della legge statale", "della legge regionale di contabilit\u00e0", "della legge sul procedimento", "della legge forestale",
    "della legge delega", "della legge n. 99", "della legge quadro", "della legge finanziaria"])
def test_more_words_make_it_another_law(words, read):
    assert LR16 not in [k for _, d, k in read(GIVEN, USE.format(words)) if d == 21]


def test_a_name_says_nothing_before_it_is_given(read):
    assert LR16 not in [k for _, d, k in read(USE.format("della legge"), GIVEN) if d == 21]
    assert read([USE.format("della legge"), GIVEN, USE.format("della legge")])[0][2] == R.UNRES
    assert read([USE.format("della legge"), GIVEN, USE.format("della legge")])[-1] == (1, 21, LR16)


def test_a_name_given_again_goes_to_the_later_act(read):
    again = "Alla legge regionale 22 marzo 2012, n. 5, di seguito denominata legge, si applicano gli stessi criteri."
    assert read(GIVEN, USE.format("della legge"), again, USE.format("della legge"))[-1] == (4, 21, LR5)
    assert (2, 21, LR16) in read(GIVEN, USE.format("della legge"), again, USE.format("della legge"))


def test_the_words_of_another_act_give_and_take_no_name(read):
    # d.P.Reg. Friuli-Venezia Giulia 23/2015: "dopo le parole: «di seguito denominata legge,» sono inserite le seguenti"
    quoted = ("All'articolo 1 della legge regionale 22 marzo 2012, n. 5, le parole \u00abdella legge regionale 11 agosto 2014, n. 16, di seguito denominata legge\u00bb"
              " sono soppresse.")
    assert LR16 not in [k for _, d, k in read(quoted, USE.format("della legge")) if d == 21]
    # what an act writes into another speaks with the names of that one
    new = "All'articolo 1 della legge regionale 22 marzo 2012, n. 5, il comma 2 \u00e8 sostituito dal seguente: \u00ab2. Si applica l'articolo 21 della legge.\u00bb."
    assert LR16 not in [k for _, d, k in read(GIVEN, new) if d == 21]


@pytest.mark.parametrize("words", [
    # what is named is not the act: r.r. Friuli-Venezia Giulia 43/2016, art. 1; l.r. Abruzzo 36/2013, art. 1; l.r. Emilia-Romagna 19/2022, art. 3
    "Il Fondo di cui alla legge regionale 11 agosto 2014, n. 16, di seguito FUS, \u00e8 ripartito. Si applica l'articolo 21 del FUS.",
    "Le funzioni previste dal decreto legislativo 3 aprile 2006, n. 152 (Norme in materia ambientale), gi\u00e0 esercitate dalle Autorit\u00e0, di seguito denominate legge.",
    # l.r. Friuli-Venezia Giulia 25/2020, art. 3
    "I Piani distrettuali di cui all'articolo 13 della legge regionale 11 agosto 2014, n. 16, di seguito FUS, restano validi.",
    # a name of another kind than the act's
    "Il regolamento della legge regionale 11 agosto 2014, n. 16, di seguito denominato regolamento, \u00e8 abrogato."])
def test_a_name_that_is_not_of_the_act_beside_it(words, read):
    rows = read(words, USE.format("della legge"), USE.format("del regolamento"), USE.format("del FUS"))
    assert not {LR16, D152} & {k for _, d, k in rows if d == 21}


@pytest.mark.parametrize("words, name", [
    # d.lgs. 43/2020: the convention; d.P.C.M. 156/2026: the office; l. 225/2016: the post, not the decree that rules it
    ("Convenzione del 1974, resa esecutiva con legge 7 agosto 1990, n. 241, di seguito denominata «SOLAS»", "della SOLAS"),
    ("Direzione istituita nell'ambito del Dipartimento della pubblica sicurezza del Ministero dell'interno e delle sue articolazioni con la legge"
     " 7 agosto 1990, n. 241, di seguito denominata «DCSA»", "della DCSA"),
    ("posta certificata di cui all'articolo 1, comma 2, lettera g), del regolamento di cui al decreto legislativo 3 aprile 2006, n. 152, di seguito denominata PEC", "della PEC")])
def test_letters_that_name_a_thing_the_act_rules(words, name, read):
    assert not {L241, D152} & {k for _, d, k in read(f"Si applica la {words}, e resta in vigore.", USE.format(name)) if d == 21}


def test_what_follows_an_event_is_no_name(read):
    # d.l. 200/2008, annex: "PROVVEDIMENTI PER I DANNI IN SEGUITO ALLE ALLUVIONI"
    words = "LEGGE 7 agosto 1990, n. 241, CONCERNENTE PROVVEDIMENTI IN SEGUITO ALLE, ALLUVIONI"
    assert S.given(words, lambda t, w: (L241, ("text",), 27) if w == 0 else None) == []


@pytest.mark.parametrize("words, name", [
    ("di seguito denominato 'codice dell'ordinamento militare'", "codice dell'ordinamento militare"),
    ("di seguito denominato ‘codice dell’ordinamento’", "codice dell'ordinamento"),
    # "d'ora in avanti indicato come decreto legislativo n. 7", "indicato brevemente Codice P.T.": the first is read by its number, the second is cut
    ("d'ora in avanti indicato come decreto legislativo n. 7", None), ("d'ora innanzi indicato brevemente Codice P.T.", None)])
def test_the_whole_name_is_read(words, name):
    text = f"decreto legislativo 3 aprile 2006, n. 152, {words}, si applica."
    assert [n for _, n, _, _ in S.given(text, lambda t, w: (D152, ("text",), 41) if w == 0 else None)] == ([name] if name else [])


def test_a_name_given_to_an_act_with_the_wrong_day_is_of_no_act(read):
    # r.r. Piemonte 1/2022, art. 7: "regolamento regionale 20 settembre 2011, n. 11 (Regolamento forestale ...)": it is n. 8
    words = "Si applica la legge regionale 12 agosto 2014, n. 16 (Norme), di seguito denominata legge."
    assert read(words, USE.format("della legge"))[-1] == (2, 21, R.UNRES)


@pytest.mark.parametrize("words", ["della legge stessa", "della citata legge", "della medesima legge"])
def test_a_word_that_points_back_points_to_the_act_named_last(words, read):
    # d.m. 214/2004, art. 5: "gli obblighi della legge 7 agosto 1990, n. 241, ... i soggetti indicati negli articoli 7, 9 e 10 della legge stessa"
    near = f"Restano fermi gli obblighi della legge 7 agosto 1990, n. 241; i soggetti di cui all'articolo 21 {words} hanno accesso."
    assert LR16 not in [k for _, d, k in read(GIVEN, near) if d == 21]
    same = f"Il contributo previsto dall'articolo 25 della legge, richiamato dall'articolo 21 {words}, \u00e8 concesso."
    assert read(GIVEN, same) == [(2, 25, LR16), (2, 21, LR16)]


def test_the_name_wins_over_a_link_to_another_act(read):
    # l.r. Toscana 40/2005, art. 16: the site links "articolo 14, comma 4," of "del decreto delegato" to the law that says it
    use = USE.format("della legge")
    link = [[use.index("articolo 21"), use.index("articolo 21") + 11, "/akn/it/act/legge/stato/1990-08-07/241/!main#art_21"]]
    assert read(GIVEN, use, links={use: link})[-1] == (2, 21, LR16)
    assert read(GIVEN, use, links={use: link}, every=True)[-1][3] == "words>tag"


def test_a_name_after_and_is_a_second_thing(read):
    # "ai sensi dell'articolo 1 e della legge": the article is of the act before
    assert read(GIVEN, "Si provvede ai sensi dell'articolo 21 e della legge.")[-1] != (2, 21, LR16)


def test_an_annex_uses_the_names_of_the_act(read):
    assert read(GIVEN, annex=["I criteri sono questi.", USE.format("della legge")])[-1] == (2, 21, LR16)


def test_an_act_that_is_not_held_keeps_its_name_too(read):
    # "decreto ministeriale 1 agosto 1996, di seguito denominato decreto": the article is of that decree, not of an act held here
    words = "Si applica la legge 5 gennaio 1994, n. 36 (Disposizioni in materia di risorse idriche), di seguito denominata legge."
    assert read(words, USE.format("della legge"))[-1] == (2, 21, OUT)


def test_a_law_of_the_state_gives_names_too(read):
    words = "Al decreto legislativo 3 aprile 2006, n. 152, di seguito denominato \u00abdecreto\u00bb, si applicano le norme seguenti."
    assert read(words, USE.format("del decreto"), region=None, kind="legge")[-1] == (2, 21, D152)


DPR = {"region": None, "kind": "decreto.del.presidente.della.repubblica"}


@pytest.mark.parametrize("title, name, key", [
    # d.P.R. 177/1988; d.P.R. 172/1954; d.m. 373/1990; d.P.R. 916/1958; d.P.R. 1269/1971; r.d. 1101/1939; d.P.R. 207/2010
    ("Approvazione del regolamento di esecuzione della legge 7 agosto 1990, n. 241, sulla disciplina della cooperazione.", "della legge", L241),
    ("Approvazione delle norme di esecuzione del titolo I della legge 7 agosto 1990, n. 241, sull'assicurazione dei crediti.", "della legge", L241),
    ("Regolamento recante disposizioni applicative della legge 7 agosto 1990, n. 241, in materia di industria.", "della legge", L241),
    ("Disposizioni di attuazione e di coordinamento della legge 7 agosto 1990, n. 241, concernente la costituzione.", "della legge", L241),
    ("Norme per l'esecuzione dell'art. 16 del decreto-legge 26 ottobre 1970, n. 745, convertito in legge.", "del decreto-legge", DL745),
    ("Approvazione del regolamento per l'applicazione del decreto-legge 26 ottobre 1970, n. 745, che reca provvedimenti.", "del decreto-legge", DL745),
    ("Regolamento di esecuzione ed attuazione del decreto legislativo 5 febbraio 1997, n. 22, recante \u00abCodice dei rifiuti\u00bb.", "del decreto legislativo", D22),
    # d.P.R. 495/1992; r.d. 635/1940
    ("Regolamento di esecuzione e di attuazione del nuovo codice della strada.", "del codice", CDS),
    ("Approvazione del regolamento per l'esecuzione del testo unico 18 giugno 1931-IX, n. 773, delle leggi di pubblica sicurezza.", "del testo unico", TULPS),
])
def test_a_regulation_calls_the_act_that_it_carries_out_by_its_kind(read, title, name, key):
    assert read(USE.format(name), title=title, **DPR) == [(1, 21, key)]


def test_the_transitional_rules_of_a_code_call_it_the_code(read):
    title = "Norme di attuazione, di coordinamento e transitorie del codice di procedura penale."  # d.lgs. 271/1989
    assert read(USE.format("del codice"), title=title, region=None, kind="decreto.legislativo") == [(1, 21, CPP)]


def test_the_rules_for_a_code_not_yet_in_force_mean_that_code(read):
    title = "Regolamento per l'esecuzione del codice di procedura penale."  # d.m. 334/1989, made before 24 October 1989
    said = USE.format("del codice"), USE.format("del codice di procedura penale")
    assert read(*said, title=title, region=None, kind="decreto", date="1989-09-30") == [(1, 21, CPP), (2, 21, CPP)]


def test_a_regulation_of_a_region_calls_the_law_that_it_carries_out_the_law(read):
    title = "Regolamento di attuazione della legge regionale 11 agosto 2014, n. 16 (Norme in materia di cooperative)."
    assert read(USE.format("della legge"), USE.format("della legge regionale"), title=title) == [(1, 21, LR16), (2, 21, LR16)]


@pytest.mark.parametrize("title, name, kind", [
    # the title names two laws; a law that only gives the power to make the act; the law that delegates the Government (d.lgs. 150/2022);
    # an act that amends the regulation; a title with no act that can be called so
    ("Regolamento di esecuzione della legge 7 agosto 1990, n. 241, e della legge 23 agosto 1988, n. 400.", "della legge", "decreto.del.presidente.della.repubblica"),
    ("Regolamento di organizzazione, ai sensi dell'articolo 17 della legge 23 agosto 1988, n. 400.", "della legge", "decreto.del.presidente.della.repubblica"),
    ("Attuazione della legge 7 agosto 1990, n. 241, recante delega al Governo per l'efficienza del processo.", "della legge", "decreto.legislativo"),
    ("Modificazioni al regolamento di esecuzione della legge 7 agosto 1990, n. 241.", "della legge", "decreto.del.presidente.della.repubblica"),
    ("Regolamento di attuazione della direttiva 2009/138/CE in materia di accesso alle attivita'.", "della legge", "decreto.del.presidente.della.repubblica"),
    ("Regolamento di esecuzione della legge 7 agosto 1990, n. 241.", "della legge di stabilita'", "decreto.del.presidente.della.repubblica"),
    # a law and a decree-law have many subjects: d.l. 45/1996; and a law may only change what it names
    ("Disposizioni urgenti per i centri urbani e per l'esecuzione della legge 7 agosto 1990, n. 241.", "della legge", "decreto.legge"),
    ("Disposizioni urgenti per l'attuazione del nuovo codice della strada.", "del codice", "legge"),
])
def test_a_title_that_does_not_say_which_act_is_carried_out_gives_no_name(read, title, name, kind):
    assert [x[2] for x in read(USE.format(name), title=title, region=None, kind=kind)] == [R.UNRES]


@pytest.mark.parametrize("title, name, key", [
    # r.d. 635/1940 says "l'articolo 17-ter della legge" of the testo unico; d.P.R. 207/2010 says "del codice" of the decree that has the code
    ("Approvazione del regolamento per l'esecuzione del testo unico 18 giugno 1931-IX, n. 773, delle leggi di pubblica sicurezza.", "della legge", TULPS),
    ("Regolamento di esecuzione ed attuazione del decreto legislativo 30 aprile 1992, n. 285.", "del codice", CDS),
    # d.P.R. 394/1999: the testo unico is named by its subject, and the decree stands after it
    ("Regolamento recante norme di attuazione del testo unico delle norme sui rifiuti e sulla tutela dell'ambiente, a norma dell'articolo 1, comma 6, "
     "del decreto legislativo 5 febbraio 1997, n. 22.", "del testo unico", D22),
])
def test_the_act_that_is_carried_out_has_the_names_of_what_it_is(read, title, name, key):
    assert read(USE.format(name), title=title, **DPR) == [(1, 21, key)]


@pytest.mark.parametrize("said", ["del citato testo unico", "del medesimo testo unico", "del testo unico medesimo"])
def test_an_act_does_not_call_itself_the_one_cited(read, said):
    # d.lgs. 173/2024, art. 69-vicies: "ai sensi dell'articolo 346, comma 5, del citato testo unico", which is another one
    rows = read([f"Si applica l'articolo 2, comma 1, {said}."], "Il responsabile e' nominato.", region=None, kind="decreto.legislativo",
                title="Testo unico delle sanzioni tributarie.")
    assert rows == [(1, 2, "@unresolved")]


def test_the_act_that_speaks_can_have_a_name_too(read):
    # d.lgs. 36/2023, art. 1, comma 2
    first = "Le regole del presente decreto, di seguito denominato \u00abcodice\u00bb, assicurano la concorrenza."
    rows = read([first, "Si applica l'articolo 2, comma 1, del codice."], "Il responsabile e' nominato.", region=None, kind="decreto.legislativo")
    assert rows == [(1, 2, "decreto.legislativo:2022-02-02;7")]


def test_a_code_that_says_it_is_called_the_code_is_the_same_code(read):
    # d.lgs. 36/2023, art. 1: the words before the name do not say which act it is, and the title does
    first = "E' approvato il codice dei contratti pubblici, di seguito denominato \u00abcodice\u00bb, che attua la delega."
    rows = read([first, "Si applica l'articolo 2, comma 1, del codice."], "Il responsabile e' nominato.", region=None, kind="decreto.legislativo",
                title="Codice dei contratti pubblici in attuazione della legge 23 agosto 1988, n. 400.")
    assert rows == [(1, 2, "decreto.legislativo:2022-02-02;7")]


def test_the_act_that_a_title_names_is_not_one_made_later(read):
    # r.d. 62/1929 carries out the testo unico of 1926, not the one of 1931 that has its name today
    title = "Approvazione del regolamento per l'esecuzione del testo unico delle leggi di pubblica sicurezza, {}."
    old = read(USE.format("della legge"), title=title.format("6 novembre 1926, n. 1848"), region=None, kind="regio.decreto", date="1929-01-21")
    assert old == [(1, 21, TULPS26)]
    assert read(USE.format("della legge"), title=title.format("9 novembre 1926"), region=None, kind="regio.decreto", date="1929-01-21") == [(1, 21, R.UNRES)]


def test_a_list_that_gives_the_name_after_the_word_per(read):
    # d.P.R. 198/2000, art. 1: the law amended, not the one that the title names
    said = 'Ai sensi del presente regolamento si intendono:\n\na)\n\nper "legge" la legge 23 agosto 1988, n. 400, e successive modificazioni;\n\nb) per "Ministro" il Ministro.'
    title = "Regolamento recante norme di coordinamento e di attuazione del capo I della legge 7 agosto 1990, n. 241, concernente il giudice di pace."
    assert read(["Il regolamento attua la legge.", said], USE.format("della legge"), title=title, **DPR)[-1] == (2, 21, L400)


def test_a_code_calls_itself_the_code(read):
    # d.lgs. 36/2023, allegato I.2: "ai sensi dell'articolo 15, comma 6, del codice"
    said = "La stazione appaltante provvede ai sensi dell'articolo 2, comma 1, {}."
    rows = read(said.format("del codice"), "Il responsabile e' nominato.", annex=[said.format("del codice")], region=None, kind="decreto.legislativo",
                date="2023-03-31", title="Codice dei contratti pubblici in attuazione dell'articolo 1 della legge 23 agosto 1988, n. 400.")
    assert rows == [(1, 2, "decreto.legislativo:2023-03-31;7")] * 2
    rows = read(said.format("del codice"), "Il responsabile e' nominato.", region=None, kind="decreto.legislativo", title="Disposizioni correttive del codice.")
    assert [x[2] for x in rows] == [R.UNRES]


def test_a_law_of_a_region_has_many_subjects_too(read):
    title = "Norme sulla ripartizione delle funzioni amministrative, in attuazione dell'articolo 3 della legge 7 agosto 1990, n. 241."
    assert read(USE.format("della legge"), title=title, kind="legge.regionale") == [(1, 21, R.UNRES)]


def test_the_law_that_the_title_says_was_changed_is_not_another_law_carried_out(read):
    # d.P.R. 86/1991; r.d. 289/1930
    for more in ("recante norme di modifica ed integrative della legge 23 agosto 1988, n. 400, sui comitati", "e per il coordinamento di essa con le altre leggi dello Stato"):
        assert read(USE.format("della legge"), title=f"Regolamento di attuazione della legge 7 agosto 1990, n. 241, {more}.", **DPR) == [(1, 21, L241)]


def test_the_name_from_the_title_yields_to_the_words_of_the_act(read):
    title = "Regolamento di esecuzione della legge 7 agosto 1990, n. 241."
    said = "Per l'attuazione della legge 23 agosto 1988, n. 400, di seguito denominata legge, il Ministro provvede."
    assert read([USE.format("della legge"), said, USE.format("della legge")], title=title, **DPR) == [(1, 21, L241), (1, 21, L400)]
    # another law named before in the same comma: "la legge" may be that one
    assert [x for x in read("Resta ferma la legge 23 agosto 1988, n. 400. " + USE.format("della legge"), title=title, **DPR) if x[1] == 21] == [(1, 21, R.UNRES)]
    # words written into another act
    quoted = "All'articolo 3 della legge 23 agosto 1988, n. 400, e' aggiunto il seguente comma: \u00abSi applica l'articolo 21 della legge.\u00bb"
    assert [x[2] for x in read(quoted, title=title, **DPR) if x[1] == 21] == [R.UNRES]
