"""What the independent re-check of the regional findings added: the reviewed regional saving
clauses (data/region-cures.json), the tier of spent budget provisions (tools/regions/spent.py), the
repeals the source's own note makes partial or conditional (data/region-repeal-reviews.json), and
the regional wordings of a redirect clause, whose old references are named on purpose."""
import gzip
import json
import os
import sys
import types

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "regions"))
sys.path.insert(0, os.path.join(ROOT, "tools", "state"))

import region_findings as RF  # noqa: E402
import region_refs as RR  # noqa: E402
import spent  # noqa: E402

F = RF.F
UMBRIA_TU = "legge.regionale.umbria:2015-04-09;11"
LAZIO_2001 = "legge.regionale.lazio:2001-11-20;25"


def fault(**kw) -> dict:
    f = {"citing": "legge.regionale.umbria:1999-03-02;3", "article": "Art. 4", "comma": "1.", "art_e": "art4",
         "comma_e": "art4-com1", "target": "legge.regionale.umbria:1979-12-19;65", "d": None, "target_comma": None,
         "result": "act-repealed", "detail": "", "repealer": UMBRIA_TU}
    f.update(kw)
    return f


# --- the reviewed regional saving clauses ---

def write(tmp_path, name: str, doc: dict) -> str:
    p = tmp_path / name
    p.write_text(json.dumps(doc), encoding="utf-8")
    return str(p)


def test_a_regional_general_clause_cures_what_its_law_repealed(tmp_path):
    state = write(tmp_path, "state.json", {"general": [
        {"repealed_by": "decreto.legislativo:2000-08-18;267", "clause": ["decreto.legislativo:2000-08-18;267", "art_275"],
         "covers": "all", "words": "..."}]})
    regional = write(tmp_path, "regional.json", {"general": [
        {"repealed_by": UMBRIA_TU, "clause": [UMBRIA_TU, "art410"], "covers": "all", "words": "..."}]})
    cures = RF.load_cures(state, regional)
    assert F.cure_of(fault(), [], cures) == ([UMBRIA_TU, "art410"], "covered")
    # the state readings still hold beside the regional ones
    tuel = fault(target="legge:1990-06-08;142", repealer="decreto.legislativo:2000-08-18;267")
    assert F.cure_of(tuel, [], cures) == (["decreto.legislativo:2000-08-18;267", "art_275"], "covered")
    # a law repealed by another act is not covered by this clause
    assert F.cure_of(fault(repealer="legge.regionale.umbria:2018-02-14;1"), [], cures) == (None, None)


def test_a_clause_for_what_one_comma_repealed_leaves_the_rest_of_the_repeals_alone(tmp_path):
    taa = "legge.regionale.trentino.alto.adige:2018-05-03;2"
    regional = write(tmp_path, "regional.json", {"general": [
        {"repealed_by": taa, "clause": [taa, "art_338"], "covers": "all", "note": ["337, comma 1"], "words": "..."},
        {"repealed_by": taa, "clause": [taa, "art_338"], "covers": "uncertain", "note": ["337, comma 2"], "words": "...", "why": "..."}]})
    cures = RF.load_cures(write(tmp_path, "state.json", {}), regional)
    first = fault(repealer=taa, detail="Articolo abrogato dall’art. 337, comma 1, della l.r. 3 maggio 2018, n. 2.")
    assert F.cure_of(first, [], cures) == ([taa, "art_338"], "covered")
    second = fault(repealer=taa, detail="Articolo abrogato dall’art. 337, comma 2, lett. p), della l.r. 3 maggio 2018, n. 2.")
    assert F.cure_of(second, [], cures) == ([taa, "art_338"], "uncertain")
    other = fault(repealer=taa, detail="Articolo abrogato dall’art. 340 della l.r. 3 maggio 2018, n. 2.")
    assert F.cure_of(other, [], cures) == (None, "not covered")


def test_a_clause_whose_own_law_is_repealed_is_read_as_covering_nothing(tmp_path):
    regional = write(tmp_path, "regional.json", {"general": [
        {"repealed_by": LAZIO_2001, "clause": [LAZIO_2001, "art_64"], "covers": "none", "words": "..."}]})
    cures = RF.load_cures(write(tmp_path, "state.json", {}), regional)
    f = fault(citing="legge.regionale.lazio:1990-01-01;1", target="legge.regionale.lazio:1977-04-12;15", repealer=LAZIO_2001)
    assert F.cure_of(f, [], cures) == (None, "not covered")


def test_a_clause_for_one_acts_references_cures_those_only(tmp_path):
    er = "legge.regionale.emilia.romagna:"
    regional = write(tmp_path, "regional.json", {"clauses": [
        {"target": er + "1998-03-04;7", "clause": [er + "2016-03-25;4", "art18"], "covers": "all", "added": True,
         "articles": [[5, 0], [14, 0]], "citing": [er + "2003-03-31;7"], "words": "..."}]})
    cures = RF.load_cures(write(tmp_path, "state.json", {}), regional)
    inside = fault(citing=er + "2003-03-31;7", target=er + "1998-03-04;7", d=[14, 0, 0, 0], repealer=er + "2016-03-25;4")
    assert F.cure_of(inside, [], cures) == ([er + "2016-03-25;4", "art18"], "covered")
    assert F.cure_of(dict(inside, d=[13, 0, 0, 0]), [], cures) == (None, "not covered")
    assert F.cure_of(dict(inside, citing=er + "2000-04-07;23"), [], cures) == (None, "not covered")


def test_the_regional_registry_is_well_formed():
    doc = json.load(open(os.path.join(ROOT, "data", "region-cures.json"), encoding="utf-8"))
    assert doc["general"] and doc["clauses"]
    for c in doc["general"] + doc["clauses"]:
        assert c["covers"] in ("all", "none", "uncertain") and c["words"].strip() and len(c["clause"]) == 2
        assert c["covers"] == "all" or c.get("why"), c["clause"]  # a doubt or a refusal says why
    for c in doc["general"]:
        assert ":" in c["repealed_by"]
    for c in doc["clauses"]:
        assert c["added"] is True and ":" in c["target"]
    cures = RF.load_cures()
    assert [UMBRIA_TU, "art410"] in [g["clause"] for g in cures["general"][UMBRIA_TU]]
    assert cures["general"]["decreto.legislativo:2000-08-18;267"]  # art. 275 of the TUEL, from the state readings


# --- spent budget provisions ---

@pytest.mark.parametrize("title, spent_", [
    ("Approvazione del bilancio di previsione per l'anno 1995 e adozione del bilancio pluriennale per il triennio 1995/1997", True),
    ("Bilancio di previsione della Regione Liguria per l'anno finanziario 1987.", True),
    ("Assestamento del bilancio per l'anno 2004.", True),
    ("Rendiconto generale dell'amministrazione della Regione Umbria per l'esercizio finanziario 1990", True),
    ("Autorizzazione all'esercizio provvisorio del bilancio per l'anno finanziario 1999", True),
    ("Variazione al bilancio di previsione per l'esercizio finanziario 2001.", True),
    ("\"Bilancio di previsione per l'esercizio finanziario 1993 e bilancio pluriennale 1993-1995\"", True),
    ("Bilancio di previsione finanziario della Regione Lazio 2026-2028", False),  # its years are not over
    ("Norme in materia di programmazione, bilancio e contabilità della Regione.", False),  # the accounting law itself
    ("Disposizioni per la formazione del bilancio annuale e pluriennale della Regione (legge finanziaria 2007)", False),
    ("Legge finanziaria per l'anno 2003.", False),  # a finance law holds lasting rules too: judged comma by comma
    ("Assestamento al bilancio di previsione per l'anno finanziario 2012 e disposizioni in materia di sanità", False),
    ("Norme per l'esercizio delle funzioni in materia di igiene e sanità pubblica", False),
])
def test_an_annual_budget_law_of_a_year_gone_by(title, spent_):
    assert spent.budget_act(title, "2000-01-01", now=2026) is spent_


def test_a_budget_law_that_names_no_year_is_dated_by_its_own():
    assert spent.budget_act("Assestamento del bilancio", "1992-10-05", now=2026) is True
    assert spent.budget_act("Assestamento del bilancio", "2026-10-05", now=2026) is False


@pytest.mark.parametrize("t, spent_", [
    ("Per l'anno 2003 è autorizzata la spesa di euro 100.000,00 per le finalità di cui alla legge regionale 5 marzo 1990, n. 12.", True),
    ("Per le finalità di cui alla l.r. 17/1986 è autorizzata, per l'esercizio finanziario 1989, la spesa di lire 500 milioni.", True),
    ("Per l'attuazione della l.r. 4/1985 è autorizzato per gli anni 1996 e 1997 lo stanziamento di lire 2 miliardi a carico del capitolo 3120.", True),
    ("L'onere derivante dalla presente legge, valutato per l'anno 2001 in lire 300 milioni, fa carico al capitolo 1520 del bilancio "
     "regionale per il medesimo anno ai sensi della l.r. 15/1977.", True),
    ("Le finalità di cui all'articolo 66 della legge regionale 1° agosto 1996, n. 3 sono rifinanziate per l'anno 2003 con una "
     "somma di euro 25.823.000,00.", True),
    ("Il limite di impegno di cui al comma 1, art. 10, della legge regionale 19 aprile 1994, n. 12, è fissato per l'anno 1997 in "
     "lire 2.027.000.000.", True),
    ("Il livello massimo di indebitamento, ai sensi dell'articolo 56 della legge regionale 26 marzo 2002 n. 15, è fissato per "
     "l'anno 2005 in euro 250.000.000,00.", True),
    # a rule for the years to come is not spent
    ("A decorrere dall'anno 2003 è autorizzata la spesa annua di euro 100.000,00 per le finalità di cui alla l.r. 12/1990.", False),
    ("Per l'anno 2003 e per gli anni successivi è autorizzata la spesa di euro 100.000,00 di cui alla l.r. 12/1990.", False),
    ("Per l'anno 2027 è autorizzata la spesa di euro 100.000,00 per le finalità di cui alla l.r. 12/1990.", False),
    ("Per ciascuno degli anni 2025, 2026 e 2027 è autorizzata la spesa di euro 50.000 di cui alla l.r. 12/1990.", False),
    # a year without a spending rule, and a spending rule without a year
    ("Le domande presentate nell'anno 2003 ai sensi della l.r. 12/1990 sono istruite dalla Giunta regionale.", False),
    ("Per le finalità di cui alla l.r. 12/1990 è autorizzata la spesa di euro 100.000,00.", False),
    # a sum that is a threshold, and a law cited as "L. 10 agosto 1964", are not spending
    ("I dispensari farmaceutici sono trasformati in proiezioni delle farmacie qualora il relativo fatturato non abbia superato "
     "nell'anno 2004 il valore di euro 200.000,00, con le procedure di cui all'articolo 17.", False),
    ("Le prime elezioni regionali avranno luogo contemporaneamente alle elezioni provinciali e comunali da effettuarsi entro "
     "l'anno 1969 ai sensi dell'art. 2 della L. 10 agosto 1964, n. 663.", False),
    ("Gli oneri di vigilanza restano a carico delle società, ai sensi dell'articolo 25 della legge regionale 9 dicembre 2013, "
     "n. 26 (Assestamento e prima variazione al bilancio di previsione per l'esercizio finanziario 2013).", False),
    # the sum in euro beside the one in lire, and the chapter in brackets, are the comma's own
    ("Per l'anno 2001 è autorizzata la spesa di lire 100.000.000 (euro 51.645,69) per le finalità della l.r. 12/1990 (cap. 3120).", True),
])
def test_a_spending_rule_for_years_gone_by(t, spent_):
    assert spent.spending_comma(t, now=2026) is spent_


@pytest.mark.parametrize("t, spent_", [
    # the year's own figures and lists
    ("Ai sensi dell'articolo 11 della L.R. 12 marzo 1979, n. 16 è autorizzata, per l'anno 1989, la spesa di lire 500 milioni.", True),
    ("Per gli effetti di cui all'articolo 23 della legge regionale 5 maggio 1983, n. 11, sono considerate spese obbligatorie e "
     "d'ordine quelle iscritte nell'elenco n. 1 annesso alla presente legge.", True),
    ("Lo stanziamento iscritto a carico della UPB 4.27.01, di cui alla l.r. 5 maggio 1997, n. 27, è ridotto.", True),
    ("Alla contrazione dei mutui di cui al comma 1 si provvede ai sensi dell'articolo 67, settimo comma, della l.r. 25/1980.", True),
    # a lasting rule that a budget law carries along is judged like any other rule
    ("I farmacisti e i dipendenti delle farmacie sono esonerati dall'obbligo del possesso del libretto di idoneità sanitaria ex "
     "articolo 14 della legge 30 aprile 1962, n. 283.", False),
    ("Il personale dello Stato già comandato ai sensi della legge regionale 12 aprile 1994, n. 14 è inquadrato, su istanza, nei "
     "ruoli regionali.", False),
    ("Per le finalità previste dall'articolo 25 della legge regionale 26 aprile 1972, n. 10, è autorizzata, a decorrere "
     "dall'esercizio 1981 la spesa annua di lire 100 milioni che si iscrive al capitolo n. 355.", False),
    ("La Regione concorre, con il fondo annualmente stanziato al cap. 2640 del bilancio regionale, nelle spese dei Comuni associati "
     "ai sensi della legge regionale 14 novembre 1974, n. 57.", False),
    ("Per l'anno 2027 è autorizzata la spesa di euro 100.000,00 per le finalità di cui alla l.r. 12/1990.", False),
    # the year and the budget in the title of a law it cites are not its own
    ("Le società controllate sono tenute a fornire dettagliata informativa, ai sensi dell'articolo 25 della legge regionale "
     "9 dicembre 2013, n. 26 (Assestamento e prima variazione al bilancio di previsione per l'esercizio finanziario 2013), e "
     "delle relative linee di indirizzo applicative.", False),
])
def test_a_comma_of_a_budget_law_that_speaks_of_its_year(t, spent_):
    assert spent.budget_comma(t, now=2026) is spent_


def test_spent_is_the_budget_law_or_the_spending_comma():
    budget = "Approvazione del bilancio di previsione per l'anno 1995"
    assert spent.spent(budget, "1995-02-01", "Lo stanziamento del capitolo 3120, di cui alla l.r. 5/1970, è ridotto.", now=2026) == "budget law"
    assert spent.spent(budget, "1995-02-01", "La Giunta applica la l.r. 5/1970.", now=2026) is None
    assert spent.spent("Interventi per lo sport", "2003-02-01",
                       "Per l'anno 2003 è autorizzata la spesa di euro 10.000 di cui alla l.r. 5/1970.", now=2026) == "spending comma"
    assert spent.spent("Interventi per lo sport", "2003-02-01", "La Giunta applica la l.r. 5/1970.", now=2026) is None


@pytest.fixture
def index(monkeypatch):
    acts = {"legge.regionale.marche:1990-03-05;10": types.SimpleNamespace(
                status="live", date="1990-03-05", title="Bilancio di previsione per l'anno 1990", parts=[1]),
            "legge.regionale.marche:2010-03-05;10": types.SimpleNamespace(
                status="live", date="2010-03-05", title="Norme sul turismo", parts=[1]),
            "legge.regionale.abruzzo:1990-03-05;10": types.SimpleNamespace(
                status="", date="1990-03-05", title="Bilancio di previsione per l'anno 1990", parts=[1])}
    monkeypatch.setattr(F.refs, "IX", {"acts": acts}, raising=False)
    monkeypatch.setattr(RF, "OWN_BY_CITING", {})
    monkeypatch.setattr(RF, "ORIGINAL", set())
    monkeypatch.setattr(RF, "NOW", 2026)
    monkeypatch.setattr(RF, "comma_text", lambda f: "La Giunta applica la legge regionale 5 marzo 1970, n. 5.")
    monkeypatch.setattr(RF, "REPEALS", {"partial": {}, "conditional": {}})
    return acts


def test_a_fault_in_a_spent_budget_law_is_reported_apart(index, monkeypatch):
    f = fault(citing="legge.regionale.marche:1990-03-05;10", target="legge.regionale.marche:1970-03-05;5", repealer=None)
    # a lasting rule inside the budget law stays a fault
    assert RF.status_tier(dict(f), "fault") == "fault"
    monkeypatch.setattr(RF, "comma_text", lambda f: "Lo stanziamento del capitolo 3120 di cui alla legge regionale 5 marzo 1970, n. 5 è ridotto.")
    assert RF.status_tier(f, "fault") == "spent" and f["spent"] == "budget law"
    live = fault(citing="legge.regionale.marche:2010-03-05;10", target="legge.regionale.marche:1970-03-05;5", repealer=None)
    assert RF.status_tier(live, "fault") == "fault" and "spent" not in live
    # a law whose status the source does not give stays where it was
    unknown = fault(citing="legge.regionale.abruzzo:1990-03-05;10", target="legge.regionale.abruzzo:1970-03-05;5", repealer=None)
    assert RF.status_tier(unknown, "fault") == "status not given"
    assert RF.status_tier(dict(f), "cured") == "cured"


# --- repeals the source's note makes partial or conditional ---

def test_a_reference_to_an_article_the_repeal_left_standing_is_not_a_fault(index, monkeypatch):
    target = "legge.regionale.sardegna:1991-10-31;35"
    monkeypatch.setattr(RF, "REPEALS", {"partial": {target: {"kept": [[33, 0], [34, 0], [35, 0], [36, 0]]}}, "conditional": {}})
    base = dict(citing="legge.regionale.marche:2010-03-05;10", target=target, repealer=None)
    assert RF.status_tier(fault(d=[34, 0, 0, 0], **base), "fault") == "repeal in doubt"
    assert RF.status_tier(fault(d=None, **base), "fault") == "repeal in doubt"  # the law as a whole still stands in part
    assert RF.status_tier(fault(d=[12, 0, 0, 0], **base), "fault") == "fault"  # an article the repeal did reach


def test_a_partial_repeal_whose_kept_part_names_no_articles_puts_every_reference_in_doubt(index, monkeypatch):
    target = "legge.regionale.calabria:1985-03-28;13"
    monkeypatch.setattr(RF, "REPEALS", {"partial": {target: {"kept": None}}, "conditional": {}})
    f = fault(citing="legge.regionale.marche:2010-03-05;10", target=target, d=[23, 0, 0, 0], repealer=None)
    assert RF.status_tier(f, "fault") == "repeal in doubt"


def test_a_repeal_from_an_event_the_note_does_not_date_is_in_doubt(index, monkeypatch):
    target = "legge.regionale.marche:1974-11-21;42"
    monkeypatch.setattr(RF, "REPEALS", {"partial": {}, "conditional": {target: {"condition": "..."}}})
    f = fault(citing="legge.regionale.marche:2010-03-05;10", target=target, d=[2, 0, 0, 0], repealer=None)
    assert RF.status_tier(f, "fault") == "repeal in doubt"
    assert RF.status_tier(dict(f, result="article-missing"), "fault") == "fault"  # only a repeal can be in doubt


def test_an_article_repealed_from_an_event_the_note_does_not_date_is_in_doubt(index, monkeypatch, tmp_path):
    target = "legge.regionale.sardegna:2000-07-19;14"
    path = write(tmp_path, "repeals.json", {"provisions": [{"target": target, "article": [10, 0], "why": "...", "note": "..."}]})
    monkeypatch.setattr(RF, "REPEALS", RF.load_repeals(path))
    base = dict(citing="legge.regionale.marche:2010-03-05;10", target=target, repealer=None)
    assert RF.status_tier(fault(**base, result="article-repealed", d=[10, 0, 0, 0]), "fault") == "repeal in doubt"
    assert RF.status_tier(fault(**base, result="comma-repealed", d=[10, 0, 0, 0], target_comma=[2, 1]), "fault") == "repeal in doubt"
    # another article of the same law, repealed for good
    assert RF.status_tier(fault(**base, result="article-repealed", d=[11, 0, 0, 0]), "fault") == "fault"


def test_the_repeal_reviews_are_well_formed():
    doc = json.load(open(os.path.join(ROOT, "data", "region-repeal-reviews.json"), encoding="utf-8"))
    assert doc["partial"] and doc["conditional"]
    for r in doc["partial"] + doc["conditional"] + doc["provisions"]:
        assert ":" in r["target"] and r["note"].strip() and r["why"].strip()
    assert all(len(r["article"]) == 2 for r in doc["provisions"])
    for r in doc["partial"]:
        assert r["kept"] is None or all(len(a) == 2 for a in r["kept"])
    loaded = RF.load_repeals()
    assert set(loaded) == {"partial", "conditional", "provisions"} and len(loaded["partial"]) == len(doc["partial"])
    assert len(loaded["provisions"]) == len(doc["provisions"])


def test_the_documentation_counts_the_repeals_that_were_read():
    """The two sentences with these numbers are written by hand."""
    doc = json.load(open(os.path.join(ROOT, "data", "region-repeal-reviews.json"), encoding="utf-8"))
    n = {kind: len(rows) for kind, rows in doc.items() if isinstance(rows, list)}
    commi = [len(a["commas"]) for a in doc["articles"] if a.get("commas")]
    text = " ".join(open(os.path.join(ROOT, "docs", "regions.md"), encoding="utf-8").read().split())
    assert f"{n['partial']} repeals in part, {n['conditional']} from an event, {n['provisions']} articles)" in text
    assert (f"{n['articles'] - len(commi)} articles, {sum(commi)} commi of others and {n['whole']} laws that were repealed, "
            f"and {n['stands']} laws that stand") in text


# --- the old references of a redirect clause, in the regional wordings ---

@pytest.mark.parametrize("t, inside", [
    ("I riferimenti contenuti nella presente legge alle disposizioni della legge 27 dicembre 1977, n. 968 devono ritenersi "
     "sostituiti con il riferimento alle pertinenti disposizioni della legge 11 febbraio 1992, n. 157.", "n. 968"),
    ("Con l'attivazione dell'archivio i riferimenti della vigente normativa provinciale all'albo di cui al titolo III della "
     "legge provinciale 26 novembre 1976, n. 39 s'intendono sostituiti con il riferimento all'archivio provinciale.", "n. 39"),
    ("I riferimenti alla legge 6 dicembre 1973, n. 853 (Autonomia contabile e funzionale dei consigli regionali), contenuti in "
     "disposizioni riguardanti l'autonomia del Consiglio regionale, in quanto compatibili, si intendono, in applicazione "
     "dell'articolo 67 del d.lgs. 118/2011, riferiti al comma 4 del presente articolo.", "n. 853"),
    ("Nell'ambito della l.r. 26/2009 tutti i riferimenti alla legge 4 febbraio 2005, n. 11 (Norme generali), si intendono "
     "riferimenti alla l. 234/2012.", "n. 11"),
])
def test_a_regional_redirect_clause_names_its_old_references_on_purpose(t, inside):
    at = t.index(inside)
    assert any(a <= at < b for a, b in RR.redirect_spans(t))
    # what the clause redirects to is a live rule, not an old reference
    last = max(t.rfind("n. 157"), t.rfind("archivio provinciale."), t.rfind("presente articolo"), t.rfind("l. 234/2012"))
    assert not any(a <= last < b for a, b in RR.redirect_spans(t))


def test_a_sentence_that_redirects_nothing_has_no_old_references():
    t = "Le domande devono ritenersi presentate ai sensi della legge 27 dicembre 1977, n. 968."
    assert RR.redirect_spans(t) == []


# --- what each source covers ---

def test_coverage_counts_a_regions_laws_its_empty_years_and_the_gaps_in_their_numbers():
    import coverage as COV
    acts = [("legge.regionale.molise:1988-01-10;1", "molise", True), ("legge.regionale.molise:1988-02-10;2", "molise", True),
            ("legge.regionale.molise:1988-03-10;4", "molise", False),  # number 3 of 1988 is not there
            ("legge.regionale.molise:1990-03-10;2", "molise", True),   # nor number 1 of 1990, nor any law of 1989
            ("regolamento.regionale.molise:1989-01-01;1", "molise", True),   # a regulation is not a law
            ("legge.provinciale.provincia.trento:2001-05-02;1", "provincia.trento", True)]
    cov = COV.coverage(acts)
    assert cov["molise"] == {"laws": 4, "with_text": 3, "first": 1988, "last": 1990, "empty_years": [1989], "missing_numbers": 2}
    assert cov["provincia.trento"] == {"laws": 1, "with_text": 1, "first": 2001, "last": 2001, "empty_years": [], "missing_numbers": 0}


def test_coverage_writes_years_as_ranges():
    import coverage as COV
    assert COV.ranges([2000, 2001, 2002, 2003, 2017, 2019]) == "2000-2003, 2017, 2019"
    assert COV.ranges([]) == ""


def test_the_report_lists_the_spent_tier_the_doubtful_repeals_and_the_coverage(monkeypatch):
    import region_report as REP
    row = dict(citing="legge.regionale.marche:1990-03-05;10", article="Art. 1", comma="1.", target="legge.regionale.marche:1970-03-05;5",
               d="", target_comma="", timing="", result="act-repealed")
    rows = [dict(row, tier="spent"), dict(row, tier="repeal in doubt"), dict(row, tier="fault")]
    monkeypatch.setattr(REP.S, "load", lambda: (rows, [], {"corpus:all": 1, "corpus:marche:all": 1}, {"categories": {}}, {}))
    monkeypatch.setattr(REP, "coverage_rows", lambda: [{"region": "marche", "laws": "2144", "with_text": "2144", "first": "1971",
                                                        "last": "2026", "empty_years": "", "missing_numbers": "0"},
                                                       {"region": "molise", "laws": "800", "with_text": "800", "first": "1987",
                                                        "last": "2013", "empty_years": "1989", "missing_numbers": "52"}])
    block = REP.block()
    assert "| spent: " in block and "| repeal in doubt: " in block
    assert "| Molise | 800 | 800 | 1987 | 2013 | 1989 | 52 |" in block


def test_coverage_reads_each_law_once_from_the_models_and_sees_whether_it_has_text(tmp_path):
    import coverage as COV
    stub = {"key": "legge.regionale.umbria:1972-03-08;1", "parts": [{"name": "", "articles": [{"n": "ARTICOLO 1", "c": [], "x": True}]}]}
    full = {"key": "legge.regionale.umbria:1972-03-08;2", "parts": [{"name": "", "articles": [{"n": "ARTICOLO 1", "c": [{"n": "1.", "t": "Testo."}]}]}]}
    path = tmp_path / "umbria.jsonl.gz"
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for a in (stub, full, full):  # a law the source gives twice is one law
            f.write(json.dumps(a) + "\n")
    assert list(COV.from_models([str(path)])) == [("legge.regionale.umbria:1972-03-08;1", "umbria", False),
                                                  ("legge.regionale.umbria:1972-03-08;2", "umbria", True)]


# --- the seeded samples of the new tiers ---

def test_the_regional_verdicts_say_what_confirmed_means_for_the_new_tiers():
    import region_verdicts as RV
    assert "spent row is confirmed when" in RV.METHOD and "repeal-in-doubt row is confirmed when" in RV.METHOD
    assert "A group of words written twice is confirmed when" in RV.METHOD
    path = os.path.join(ROOT, "results", "regions", "verdicts.json")
    assert json.load(open(path, encoding="utf-8"))["method"] == RV.METHOD


def test_recording_a_regional_category_keeps_the_regional_method(tmp_path, monkeypatch):
    import region_verdicts as RV
    seen = {}
    monkeypatch.setattr(RV.V, "published", lambda: {"spent:comma-repealed": {"k1": {"id": "R1"}}})
    monkeypatch.setattr(RV.V, "sample", lambda cat, pub: ["k1"])
    monkeypatch.setattr(RV.V, "record", lambda cat, out, method="": seen.update(cat=cat, out=out, method=method))
    RV.record("spent:comma-repealed", write(tmp_path, "v.json", {"R1": ["confirmed", ""]}))
    assert seen == {"cat": "spent:comma-repealed", "out": [("confirmed", "")], "method": RV.METHOD}


# --- how many of the acts indexed come with article text ---

def test_coverage_counts_the_acts_that_come_with_text():
    import coverage
    assert coverage.with_text([("a", "lazio", True), ("b", "lazio", False), ("c", "molise", True)]) == 2


def test_the_results_carry_the_number_of_acts_with_text():
    counts = json.load(open(os.path.join(ROOT, "results", "regions", "counts.json")))
    assert counts["corpus:checked"] <= counts["corpus:text"] <= counts["corpus:all"]


def test_the_report_says_how_many_acts_come_with_text(monkeypatch):
    import region_report as REP
    monkeypatch.setattr(REP.S, "load", lambda: ([], [], {"corpus:all": 10, "corpus:text": 7, "corpus:marche:all": 10}, {"categories": {}}, {}))
    monkeypatch.setattr(REP, "coverage_rows", lambda: [])
    assert "7 of the 10 acts indexed come with article text" in REP.block()


def test_a_regional_comma_that_shares_its_ids_with_another_is_told_by_the_words_around_the_reference(monkeypatch):
    """Some sources give two commi of an article the same id: the citing one holds the words the
    finding quotes; where neither or both do, nothing is guessed. A comma alone under its ids is
    read as it always was."""
    spend = "È autorizzata, per l'anno 1987, la spesa di lire 200 milioni di cui alla legge regionale 5 marzo 1970, n. 5."
    rule = "La Giunta riferisce ogni anno al Consiglio sull'attuazione della legge regionale 9 aprile 1980, n. 12."
    rec = {"texts": [("art_1", "art-c1", spend), ("art_1", "art-c1", rule), ("art_2", "art-c1", rule)]}
    monkeypatch.setattr(RF.F.refs, "act_record", lambda key: rec)
    monkeypatch.setattr(RF, "_TEXTS", {})
    f = dict(citing="legge.regionale.marche:1987-03-05;10", art_e="art_1", comma_e="art-c1",
             context="la spesa di lire 200 milioni  di cui alla legge regionale 5 marzo 1970")
    assert RF.comma_text(f) == spend
    assert RF.comma_text(dict(f, context="riferisce ogni anno al Consiglio")) == rule
    assert RF.comma_text(dict(f, context="legge regionale")) == ""  # in both
    assert RF.comma_text(dict(f, art_e="art_2", context="parole di un altro comma")) == rule  # alone under its ids


def test_the_regions_page_names_the_state_reading_beside_the_regional_one_for_a_repeal_in_doubt():
    # a regional reference to a state provision follows the notes read for state law
    import region_report as REP
    label = dict(REP.APART)["repeal in doubt"]
    assert "data/region-repeal-reviews.json" in label and "data/state-repeal-reviews.json" in label
