"""State faults reported apart from the count (tools/state/apart.py): a reference to a provision whose
repeal the source's own note leaves in doubt (data/state-repeal-reviews.json), and a reference inside
an annual budget act or a spending comma of years gone by."""
import csv
import json
import os
import re
import sys
import types

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "regions"))
sys.path.insert(0, os.path.join(ROOT, "tools", "state"))

import apart as AP  # noqa: E402
import region_findings as RF  # noqa: E402

ACT = "decreto.legislativo:1992-01-27;88"


def fault(**kw) -> dict:
    f = {"citing": "legge:2001-03-07;62", "article": "Art. 4", "comma": "1.", "art_e": "art_4", "comma_e": "art_4__para_1",
         "target": ACT, "d": None, "target_comma": None, "result": "act-repealed", "detail": ""}
    f.update(kw)
    return f


def repeals(tmp_path, **doc) -> dict:
    p = tmp_path / "repeals.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    return AP.load_repeals(str(p))


# --- a repeal the source's note leaves in doubt ---

def test_every_reference_to_an_act_repealed_from_an_undated_event_is_in_doubt(tmp_path):
    r = repeals(tmp_path, conditional=[{"target": ACT, "why": "...", "note": "..."}])
    assert AP.repeal_in_doubt(fault(), r)
    assert AP.repeal_in_doubt(fault(d=[5, 0, 0, 0]), r)
    assert not AP.repeal_in_doubt(fault(target="legge:1970-01-01;1"), r)
    assert not AP.repeal_in_doubt(fault(result="article-missing"), r)  # only a repeal can be in doubt


def test_a_partial_repeal_puts_in_doubt_the_articles_left_standing_and_the_act_as_a_whole(tmp_path):
    r = repeals(tmp_path, partial=[{"target": ACT, "kept": [[8, 0], [3, 2]], "why": "...", "note": "..."}])
    assert AP.repeal_in_doubt(fault(), r)
    assert AP.repeal_in_doubt(fault(d=[8, 0, 0, 0]), r)
    assert AP.repeal_in_doubt(fault(d=[3, 2, 0, 0]), r)
    assert not AP.repeal_in_doubt(fault(d=[3, 0, 0, 0]), r)  # article 3, not 3-bis: the repeal did reach it


def test_an_article_repealed_from_an_undated_event_is_in_doubt_and_its_neighbours_are_not(tmp_path):
    r = repeals(tmp_path, provisions=[{"target": ACT, "article": [161, 0], "why": "...", "note": "..."}])
    assert AP.repeal_in_doubt(fault(result="article-repealed", d=[161, 0, 0, 0]), r)
    assert AP.repeal_in_doubt(fault(result="article-repealed", d=[161, 0, 0, 0], target_comma=[2, 1]), r)
    assert not AP.repeal_in_doubt(fault(result="article-repealed", d=[162, 0, 0, 0]), r)
    # the act as a whole was later repealed for good: the old doubt about one article no longer matters
    assert not AP.repeal_in_doubt(fault(result="act-repealed", d=[161, 0, 0, 0]), r)


def test_a_doubt_about_some_commi_reaches_those_commi_and_the_article_as_a_whole(tmp_path):
    r = repeals(tmp_path, provisions=[{"target": ACT, "article": [31, 0], "commas": [[2, 1], [3, 1]], "why": "...", "note": "..."}])
    assert AP.repeal_in_doubt(fault(result="comma-repealed", d=[31, 0, 0, 0], target_comma=[3, 1]), r)
    assert AP.repeal_in_doubt(fault(result="article-repealed", d=[31, 0, 0, 0]), r)
    assert not AP.repeal_in_doubt(fault(result="comma-repealed", d=[31, 0, 0, 0], target_comma=[4, 1]), r)
    assert not AP.repeal_in_doubt(fault(result="comma-repealed", d=[31, 0, 0, 0], target_comma=[3, 2]), r)  # comma 3-bis


def test_an_article_whose_repeal_the_constitutional_court_struck_down_is_in_doubt(tmp_path):
    r = repeals(tmp_path, struck=[{"target": ACT, "article": [22, 0], "why": "...", "note": "..."}])
    assert AP.repeal_in_doubt(fault(result="article-repealed", d=[22, 0, 0, 0]), r)
    assert not AP.repeal_in_doubt(fault(result="article-repealed", d=[24, 0, 0, 0]), r)


def test_the_state_repeal_reviews_are_well_formed():
    doc = json.load(open(os.path.join(ROOT, "data", "state-repeal-reviews.json"), encoding="utf-8"))
    assert doc["about"].strip() and "conditional" in doc and doc["partial"] and doc["provisions"] and doc["struck"]
    for kind in ("conditional", "partial", "provisions", "struck"):
        for r in doc[kind]:
            assert ":" in r["target"] and r["why"].strip() and "ABROGA" in r["note"].upper(), r["target"]
    assert all(r["kept"] and all(len(a) == 2 for a in r["kept"]) for r in doc["partial"])
    for r in doc["provisions"] + doc["struck"]:
        assert len(r["article"]) == 2 and all(len(c) == 2 for c in r.get("commas", []))
    assert all("Corte Costituzionale" in r["note"] for r in doc["struck"])
    seen = [(r["target"], tuple(r["article"])) for r in doc["provisions"] + doc["struck"]]
    assert len(seen) == len(set(seen))
    loaded = AP.load_repeals()
    assert len(loaded["conditional"]) == len(doc["conditional"]) and len(loaded["partial"]) == len(doc["partial"])
    assert len(loaded["provisions"]) == len(seen)


def test_a_text_repealed_but_kept_applied_until_an_undated_measure_stays_a_fault_as_for_the_regions():
    """Normattiva: "e' abrogato, ma continua ad essere applicato fino alla data di entrata in vigore dei
    regolamenti". The repeal itself is sure, and a rule that keeps the old text applied for a while does
    not put it in doubt: docs/regions.md says so of the regional "continuano ad applicarsi fino a"."""
    r = AP.load_repeals()
    assert not AP.repeal_in_doubt(fault(), r)  # the 1992 decree on auditors
    assert not AP.repeal_in_doubt(fault(target="decreto.legislativo:1998-02-24;58", result="article-repealed",
                                        d=[161, 0, 0, 0]), r)
    # kept applied by a clause of the repealing act that the note does not report
    assert not AP.repeal_in_doubt(fault(target="decreto.legislativo:2005-08-19;214"), r)
    assert not AP.repeal_in_doubt(fault(target="decreto.legislativo:1998-03-31;112", result="article-repealed",
                                        d=[108, 0, 0, 0]), r)
    assert not AP.repeal_in_doubt(fault(target="legge:1991-03-28;112", d=[3, 0, 0, 0]), r)
    # a repeal that starts from an event the note does not date is another matter
    assert AP.repeal_in_doubt(fault(target="legge:1988-08-23;400", result="article-repealed", d=[37, 0, 0, 0]), r)
    assert AP.repeal_in_doubt(fault(target="decreto.del.presidente.della.repubblica:1973-09-29;601",
                                    result="article-repealed", d=[6, 0, 0, 0]), r)


def test_the_texts_kept_applied_are_listed_with_their_words_and_put_nothing_in_doubt():
    """What was read and left among the faults stays in the file, so the choice can be checked and counted."""
    doc = json.load(open(os.path.join(ROOT, "data", "state-repeal-reviews.json"), encoding="utf-8"))
    kept, used = doc["kept_applied"], AP.load_repeals()
    assert len(kept) > 20
    for e in kept:
        assert ":" in e["target"] and e["why"].strip() and "ABROGA" in e["note"].upper(), e["target"]
        words = e["note"] + " " + e.get("read", "")
        assert re.search(r"continu|fatte\s+salve|trovano\s+applicazione", words, re.I), e["target"]
        assert e["target"] not in used["conditional"] and e["target"] not in used["partial"], e["target"]
        if "article" in e:
            assert (e["target"], tuple(e["article"])) not in used["provisions"], e["target"]


def test_a_doubt_the_note_does_not_spell_out_quotes_the_act_it_comes_from():
    doc = json.load(open(os.path.join(ROOT, "data", "state-repeal-reviews.json"), encoding="utf-8"))
    for kind in ("conditional", "partial", "provisions"):
        for e in doc[kind]:
            assert "AGGIORNAMENTO" in e["note"] or e.get("read", "").strip(), e["target"]  # a bare stub says nothing


def test_the_published_state_table_follows_the_repeal_reviews():
    """Every row published as "repeal in doubt" is one the reviews name, and no row left as a fault is."""
    r = AP.load_repeals()
    doubt = 0
    with open(os.path.join(ROOT, "results", "state", "findings.csv"), encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            f = dict(row, d=json.loads(row["d"]) if row["d"] else None,
                     target_comma=json.loads(row["target_comma"]) if row["target_comma"] else None)
            if row["tier"] == "repeal in doubt":
                doubt += 1
                assert AP.repeal_in_doubt(f, r), row["id"]
            elif row["tier"] in ("fault", "spent"):
                assert not AP.repeal_in_doubt(f, r), row["id"]
    assert doubt


def test_a_regional_reference_to_a_state_provision_of_doubtful_repeal_is_in_doubt_too(monkeypatch, tmp_path):
    monkeypatch.setattr(RF, "REPEALS", {"partial": {}, "conditional": {}, "provisions": set()})
    monkeypatch.setattr(AP, "REPEALS", repeals(tmp_path, conditional=[{"target": ACT, "why": "...", "note": "..."}]))
    f = fault(citing="legge.regionale.marche:2010-03-05;10")
    assert RF.repeal_in_doubt(f)
    assert not RF.repeal_in_doubt(dict(f, target="legge:1970-01-01;1"))


# --- spent budget provisions ---

@pytest.mark.parametrize("title, date, spent_", [
    ("Bilancio di previsione dello Stato per l'anno finanziario 1978.", "1978-04-27", True),
    ("Bilancio di previsione dello Stato per l'anno finanziario 2009 e bilancio pluriennale per il triennio 2009-2011.", "2008-12-22", True),
    ("Bilancio di previsione dello Stato per il periodo 1 luglio 31 dicembre 1964.", "1964-06-28", True),
    # before 1964 each ministry had its own budget law
    ("Stato di previsione della spesa del Ministero dell'interno per l'esercizio finanziario dal 1 luglio 1963 al 30 giugno 1964.",
     "1963-10-31", True),
    ("Stato di previsione dell'entrata e stato di previsione della spesa del Ministero del tesoro per l'esercizio finanziario "
     "dal 1° luglio 1961 al 30 giugno 1962.", "1961-06-27", True),
    ("Stato di previsione dell'entrata e di quello della spesa del Ministero delle finanze per l'esercizio finanziario 1948-49.",
     "1948-10-30", True),
    # the State's adjustment law is called "Disposizioni per l'assestamento"
    ("Disposizioni per l'assestamento del bilancio dello Stato e dei bilanci delle Aziende autonome per l'anno finanziario 1984.",
     "1984-10-11", True),
    ("Rendiconto generale dell'Amministrazione dello Stato per l'esercizio finanziario 1993.", "1994-09-23", True),
    ("Variazioni al bilancio dello Stato ed a quelli delle aziende autonome per l'anno finanziario 1978 (terzo provvedimento).",
     "1978-12-23", True),
    # from the 2017 budget the budget law carries the old stability law in its first section: its commi are rules like any other
    ("Bilancio di previsione dello Stato per l'anno finanziario 2017 e bilancio pluriennale per il triennio 2017-2019. (16G00242)",
     "2016-12-11", False),
    ("Bilancio di previsione dello Stato per l'anno finanziario 2018 e bilancio pluriennale per il triennio 2018-2020. (17G00222)",
     "2017-12-27", False),
    # a finance or stability law is not a budget act
    ("Disposizioni per la formazione del bilancio annuale e pluriennale dello Stato (legge finanziaria 2001).", "2000-12-23", False),
    ("Disposizioni per la formazione del bilancio annuale e pluriennale dello Stato (legge di stabilita' 2015). (14G00203)",
     "2014-12-23", False),
    ("Norme per l'attivita' gestionale e finanziaria degli enti locali per l'anno 1980.", "1980-05-07", False),
    ("Disciplina della soppressione delle gestioni fuori bilancio nell'ambito delle Amministrazioni dello Stato.", "1993-12-23", False),
    # a budget whose last year is not over
    ("Bilancio di previsione dello Stato per l'anno finanziario 2016 e bilancio pluriennale per il triennio 2016-2026.", "2015-12-28", False),
])
def test_a_state_budget_act_of_years_gone_by(title, date, spent_):
    assert AP.budget_act(title, date, now=2026) is spent_


def test_spent_is_a_budget_comma_of_a_budget_act_or_a_spending_comma_anywhere():
    budget = "Stato di previsione della spesa del Ministero dell'interno per l'esercizio finanziario dal 1 luglio 1963 al 30 giugno 1964."
    chapter = "E' autorizzata l'iscrizione al capitolo n. 91 della somma di lire 600.000.000 per gli scopi di cui alla legge 1 marzo 1949, n. 55."
    rule = "Il Ministro applica le disposizioni della legge 1 marzo 1949, n. 55."
    assert AP.spent(budget, "1963-10-31", chapter, now=2026) == "budget law"
    assert AP.spent(budget, "1963-10-31", rule, now=2026) is None
    finance = "Disposizioni per la formazione del bilancio annuale e pluriennale dello Stato (legge finanziaria 2001)."
    year = "Per l'anno 2001 e' autorizzata la spesa di lire 10 miliardi per le finalita' di cui alla legge 1 marzo 1949, n. 55."
    assert AP.spent(finance, "2000-12-23", year, now=2026) == "spending comma"
    assert AP.spent(finance, "2000-12-23", chapter, now=2026) is None  # no year named: in a finance law that is not enough
    assert AP.spent(finance, "2000-12-23", rule, now=2026) is None


# --- the tier ---

@pytest.fixture
def index(monkeypatch):
    acts = {"legge:1963-10-31;1500": types.SimpleNamespace(
                status="live", date="1963-10-31", parts=[1],
                title="Stato di previsione della spesa del Ministero dell'interno per l'esercizio finanziario dal 1 luglio 1963 al 30 giugno 1964."),
            "legge:2001-03-07;62": types.SimpleNamespace(status="live", date="2001-03-07", title="Nuove norme sull'editoria", parts=[1])}
    monkeypatch.setattr(AP.refs, "IX", {"acts": acts}, raising=False)
    monkeypatch.setattr(AP, "NOW", 2026)
    monkeypatch.setattr(AP, "REPEALS", AP.load_repeals(os.devnull))
    monkeypatch.setattr(AP, "comma_text", lambda f: "Lo stanziamento del capitolo 91, di cui alla legge 1 marzo 1949, n. 55, e' ridotto.")
    return acts


def test_a_fault_in_a_spent_state_budget_law_is_reported_apart(index, monkeypatch):
    f = fault(citing="legge:1963-10-31;1500")
    assert AP.status_tier(f, "fault") == "spent" and f["spent"] == "budget law"
    other = fault()  # the same words in a law that is no budget
    assert AP.status_tier(other, "fault") == "fault" and "spent" not in other
    # only a fault moves: a cured or unconfirmed finding stays where it was
    assert AP.status_tier(fault(citing="legge:1963-10-31;1500"), "cured") == "cured"
    assert AP.status_tier(fault(citing="legge:1963-10-31;1500"), "unconfirmed") == "unconfirmed"


def test_a_doubtful_repeal_comes_before_spent(index, monkeypatch, tmp_path):
    monkeypatch.setattr(AP, "REPEALS", repeals(tmp_path, conditional=[{"target": ACT, "why": "...", "note": "..."}]))
    f = fault(citing="legge:1963-10-31;1500")
    assert AP.status_tier(f, "fault") == "repeal in doubt" and "spent" not in f
    assert AP.status_tier(fault(), "fault") == "repeal in doubt"
    assert AP.status_tier(fault(), "cured") == "cured"


def test_the_state_classifier_gives_run_the_hook_the_year_and_the_reviews(monkeypatch):
    import findings as F
    seen = {}
    monkeypatch.setattr(AP, "NOW", 0)
    monkeypatch.setattr(AP, "REPEALS", AP.load_repeals(os.devnull))
    monkeypatch.setattr(AP, "READ", {})
    monkeypatch.setattr(F.ixm, "load", lambda: {"acts": {"a": types.SimpleNamespace(date="2026-12-10"),
                                                         "b": types.SimpleNamespace(date="1865-03-20")}})
    monkeypatch.setattr(F, "run", lambda *a, **kw: seen.update(kw))
    F.main()
    assert seen["tier_hook"] == AP.status_tier and AP.NOW == 2026
    assert ("legge:1988-08-23;400", (37, 0)) in AP.REPEALS["provisions"]


def test_the_words_of_the_citing_comma_are_read_from_its_window_of_the_corpus(monkeypatch, tmp_path):
    import gzip
    os.makedirs(tmp_path / "V")
    with gzip.open(tmp_path / "V" / "1963-01-01_1963-12-31.jsonl.gz", "wt", encoding="utf-8") as o:
        o.write(json.dumps({"key": "legge:1963-01-05;3", "error": "no text"}) + "\n")  # an act the parser could not read
        o.write(json.dumps({"key": "legge:1963-10-31;1500", "parts": [{"articles": [
            {"e": "art_4", "c": [{"e": "art_4__para_1", "t": "Lo stanziamento del capitolo 91 e' ridotto."}]}]}]}) + "\n")
    monkeypatch.setattr(AP.refs, "MODEL", str(tmp_path))
    monkeypatch.setattr(AP.refs, "IX", {"src": {"legge:1963-10-31;1500": "1963-01-01_1963-12-31"}}, raising=False)
    monkeypatch.setattr(AP, "_WINDOW", {"name": None, "texts": {}})
    assert AP.comma_text(fault(citing="legge:1963-10-31;1500")) == "Lo stanziamento del capitolo 91 e' ridotto."
    assert AP.comma_text(fault(citing="legge:1963-10-31;1500", comma_e="art_4__para_9")) == ""
    assert AP.comma_text(fault(citing="legge:1970-01-01;1")) == ""  # an act of no window


def test_a_comma_without_an_id_is_told_from_its_neighbours_by_the_words_around_the_reference(monkeypatch, tmp_path):
    """Old acts have articles of several commi with no number: the citing comma is the one that holds
    the words the finding quotes, and where none does nothing is guessed."""
    import gzip
    os.makedirs(tmp_path / "V")
    first = "E' autorizzata la spesa di lire 10 milioni per l'anno 1948, a norma dell'art. 5 del decreto n. 305."
    second = "Il Ministro riferisce ogni anno al Parlamento."
    with gzip.open(tmp_path / "V" / "1948-01-01_1948-12-31.jsonl.gz", "wt", encoding="utf-8") as o:
        o.write(json.dumps({"key": "legge:1948-03-25;185", "parts": [{"articles": [
            {"e": "art_5", "c": [{"e": "", "t": first}, {"e": "", "t": second}]}]}]}) + "\n")
    monkeypatch.setattr(AP.refs, "MODEL", str(tmp_path))
    monkeypatch.setattr(AP.refs, "IX", {"src": {"legge:1948-03-25;185": "1948-01-01_1948-12-31"}}, raising=False)
    monkeypatch.setattr(AP, "_WINDOW", {"name": None, "texts": {}})
    f = fault(citing="legge:1948-03-25;185", art_e="art_5", comma_e="", context="a norma dell'art. 5  del decreto n. 305.")
    assert AP.comma_text(f) == first
    assert AP.comma_text(dict(f, context="riferisce ogni anno")) == second
    assert AP.comma_text(dict(f, context="parole che nessun comma ha")) == ""


def test_the_quoted_words_are_looked_for_in_the_text_as_the_reader_cleaned_it(monkeypatch, tmp_path):
    """The reader blanks Normattiva's amendment brackets and joins "61- bis" before it cuts the words
    around a reference (tools/state/refs.py clean), and it never reads a note: so does the lookup. The
    part of the act the finding names is the only one searched."""
    import gzip
    os.makedirs(tmp_path / "V")
    stored = "Per l'anno 1989 si applicano ((le disposizioni)) dell'articolo 61- bis del regio decreto n. 2440."
    note = "AGGIORNAMENTO (3) La L. 20 marzo 1981, n. 78 ha disposto che la spesa del regio decreto n. 2440 e' aumentata."
    with gzip.open(tmp_path / "V" / "1988-01-01_1988-12-31.jsonl.gz", "wt", encoding="utf-8") as o:
        o.write(json.dumps({"key": "legge:1988-12-24;542", "parts": [
            {"articles": [{"e": "art_13", "c": [{"e": "", "t": stored}, {"e": "", "t": note, "note": True}]}]},
            {"articles": [{"e": "art_13", "c": [{"e": "", "t": "Un allegato che cita il regio decreto n. 2440."}]}]}]}) + "\n")
    monkeypatch.setattr(AP.refs, "MODEL", str(tmp_path))
    monkeypatch.setattr(AP.refs, "IX", {"src": {"legge:1988-12-24;542": "1988-01-01_1988-12-31"}}, raising=False)
    monkeypatch.setattr(AP, "_WINDOW", {"name": None, "texts": {}})
    f = fault(citing="legge:1988-12-24;542", art_e="art_13", comma_e="", part=0,
              context=AP.refs.clean(stored)[20:])
    assert "61-bis" in f["context"] and "((" not in f["context"]
    assert AP.comma_text(f) == stored
    assert AP.comma_text(dict(f, context="regio decreto n. 2440")) == stored  # not the note, not the annex
    assert AP.comma_text(dict(f, part=1, context="regio decreto n. 2440")) == "Un allegato che cita il regio decreto n. 2440."


# --- rules that have run their course by their own words ---

@pytest.mark.parametrize("title, one_off", [
    ("Trasferimento all'Ente Nazionale per l'Energia Elettrica dell'impresa \"Ditta Pisano e Mameli\".", True),
    ("Trasferimento in proprieta' all'Ente per la colonizzazione del Delta Padano di terreni di proprieta' di Rossi", True),
    ("Ricostituzione del comune di Sulzano (Brescia).", True),
    ("Riunione dei comuni di Goglione Sopra e di Goglione Sotto in un unico Comune denominato «Prevalle».", True),
    ("Aggregazione del comune di Camo a quello di Santo Stefano Belbo.", True),
    ("Dichiarazione di pubblica utilita' di opere da costruirsi dalla Marina militare nel comune di Crotone", True),
    ("Approvazione del piano particolareggiato di espropriazione compilato dall'Ente per la colonizzazione", True),
    ("Occupazione d'urgenza da parte dell'Ente per la colonizzazione della Maremma tosco-laziale", True),
    ("Norme di esecuzione del 12° censimento generale della popolazione", True),
    # a law about the matter is not one case of it
    ("Testo unico delle disposizioni legislative e regolamentari in materia di espropriazione per pubblica utilita'", False),
    ("Istituzione del comune di Fonte Nuova, in provincia di Roma", False),
    ("Disciplina dei censimenti generali", False),
    ("Nuove norme sull'editoria", False),
])
def test_an_act_about_one_case_is_told_by_its_title(title, one_off):
    assert AP.one_off(title) is one_off


SALES = ("E' istituito l'Ente regionale di sviluppo per il Molise, con i poteri previsti dalla legge 14 luglio 1965, n. "
         "901. Il Ministro provvede con proprio decreto, da emanarsi entro sei mesi dalla entrata in vigore della presente "
         "legge, a quanto occorre per la costituzione dell'ente.")


def quote(text: str, ref: str) -> str:
    """The words refs.py keeps around a reference: 160 characters before it and 200 after."""
    at = text.index(ref)
    return text[max(0, at - 160):at + len(ref) + 200]


LONG = ("Le domande sono presentate entro tre anni dalla data di entrata in vigore del presente decreto, presso "
        "l'ufficio provinciale competente per territorio, con le forme che il Ministro stabilisce.\nIl provvedimento "
        "di reiezione della domanda e' impugnabile con ricorso alla commissione provinciale di cui all'art. 12 della "
        "legge 9 gennaio 1963, n. 9. Avverso la decisione e' ammesso ricorso al Ministro per il lavoro e la previdenza "
        "sociale, il quale decide sentita la commissione centrale, entro novanta giorni dal ricorso stesso.")


def test_the_sentence_of_a_reference_is_found_by_the_words_around_it():
    # the quotation starts 160 characters before the reference
    ref = "legge 9 gennaio 1963, n. 9"
    assert AP.reference_sentence(LONG, quote(LONG, ref)) == (
        "Il provvedimento di reiezione della domanda e' impugnabile con ricorso alla commissione provinciale di cui "
        "all'art. 12 della legge 9 gennaio 1963, n. 9.")
    # a reference near the start of the comma: the quotation ends 200 characters after it
    assert AP.reference_sentence(SALES + " " + "x" * 300, quote(SALES + " " + "x" * 300, "legge 14 luglio 1965, n. 901")) == (
        "E' istituito l'Ente regionale di sviluppo per il Molise, con i poteri previsti dalla legge 14 luglio 1965, n. 901.")
    # the initials of "D. Lgs." do not end a sentence
    two = "Il D. Lgs. 31 marzo 1998, n. 112 si applica alle regioni. Le regioni provvedono entro il 31 dicembre 1999." + " " * 300
    assert AP.reference_sentence(two, quote(two, "D. Lgs. 31 marzo 1998, n. 112")) == (
        "Il D. Lgs. 31 marzo 1998, n. 112 si applica alle regioni.")
    assert AP.reference_sentence(SALES, "") == SALES  # no words to go by: the whole comma
    assert AP.reference_sentence(SALES, quote(SALES, "legge 14 luglio 1965, n. 901")) == SALES  # all of it quoted: no place
    assert AP.reference_sentence(SALES, "words that are not there") == ""


@pytest.mark.parametrize("sentence, date, over", [
    ("Chiunque detiene autoveicoli soggetti a recupero ai sensi dell'art. 1 del decreto legislativo luogotenenziale 21 "
     "gennaio 1945, n. 49, deve farne denuncia nel termine di tre mesi dalla data di entrata in vigore del presente decreto.",
     "1948-01-22", True),
    ("((Sino a tutto l'anno 1951 l'avanzamento nei vari gradi dei sottufficiali continuera' ad effettuarsi ad anzianita', "
     "fermi restando i requisiti di cui agli articoli 7 e 8 della legge 7 giugno 1937, n. 913)).", "1948-05-07", True),
    ("Fino al completamento delle procedure, e comunque non oltre il 31 dicembre 2005, sono prorogate le convenzioni "
     "stipulate ai sensi dell'articolo 20 della legge 24 giugno 1997, n. 196.", "2005-01-31", True),
    ("Il Governo e' delegato ad emanare, entro quattro mesi dalla data di entrata in vigore della presente legge, le norme "
     "per il trasferimento del personale dei ruoli del soppresso Ministero.", "1953-04-29", True),
    # a delegation to legislate ends with its term, even when it names the decrees to make
    ("((Entro il termine del 30 giugno 2003)), il Governo e' delegato ad emanare uno o piu' decreti legislativi volti "
     "ad introdurre nel testo unico di cui al decreto del Presidente della Repubblica n. 327 del 2001 le modifiche "
     "necessarie.", "2002-08-01", True),
    # a regulation or a decree may still be made after its term: the power stands
    ("Entro il 30 giugno 2003 e' adottato, con decreto del Ministro, il regolamento di attuazione dell'articolo 4 della "
     "legge 1 marzo 1975, n. 44.", "2002-08-01", False),
    ("Con apposito regolamento da adottare con decreto del Ministro, entro novanta giorni dalla data di entrata in vigore "
     "della presente legge, sono definite le modalita' di cui all'articolo 26 del decreto legislativo 5 febbraio 1997, n. 22.",
     "2001-03-23", False),
    # a start with no end is a rule that lasts; the words "a decorrere" keep the row even where an end follows
    # (a miss on the safe side)
    ("A decorrere dal 1° gennaio 1990 si applica l'articolo 3 della legge 1 marzo 1975, n. 44.", "1989-12-01", False),
    ("A decorrere dal 1° gennaio 1990 e non oltre il 31 dicembre 1990 si applica l'articolo 3 della legge 1 marzo 1975, n. 44.",
     "1989-12-01", False),
    ("Il suddetto termine di tre anni decorre dall'inizio dell'attivita' per coloro che la iniziano dopo l'emanazione "
     "del presente decreto, entro tre anni dalla data di entrata in vigore del presente decreto.", "1970-12-28", False),
    # a date that names a class (the plants in operation by then, the rights matured by then, the teachers come back
    # by then) is not the end of the rule: the rule lasts for that class, however old the date
    ("Il requisito dell'entrata in esercizio entro il 31 dicembre 2012 si intende riferito anche all'energia termica, "
     "ai fini dell'articolo 25 del decreto legislativo 3 marzo 2011, n. 28.", "2015-12-28", False),
    ("Le disposizioni del comma 2-bis dell'articolo 3 della legge 7 agosto 1990, n. 250, si applicano soltanto alle "
     "imprese che abbiano gia' maturato, entro il 31 dicembre 2005, il diritto ai contributi.", "2005-12-23", False),
    ("I contratti stipulati entro il 31 dicembre 1960 restano regolati dalla legge 1 marzo 1950, n. 44.", "1961-01-01", False),
    ("Le persone nate entro il 31 dicembre 1950 conservano il diritto di cui alla legge 1 marzo 1950, n. 44.", "1990-01-01",
     False),
    ("I redditi dei docenti e dei ricercatori che, in possesso dei requisiti di cui all'articolo 16, comma 1, del decreto "
     "legislativo 14 settembre 2015, n. 147, sono rientrati in Italia entro il 31 dicembre 2019 sono imponibili per il "
     "10 per cento.", "2026-06-19", False),
    ("Le imprese che abbiano stipulato in sede governativa entro il 31 dicembre 2011 accordi di cui alla legge 1 marzo "
     "1975, n. 44 accedono al fondo.", "2012-07-06", False),
    ("L'esenzione di cui alla legge 1 marzo 1975, n. 44 e' concessa alle imprese che si sono costituite entro il 10 "
     "giugno 1988.", "1988-08-03", False),
    ("Il riconoscimento si applica ai titoli di formazione iniziata non oltre il 17 gennaio 2014, ai sensi della legge 1 "
     "marzo 1975, n. 44.", "2016-01-28", False),
    ("Nelle successioni aperte entro il 31 dicembre 1949, l'imposta prevista dall'art. 8 della legge 12 maggio 1949, "
     "n. 206, e' assorbita.", "1949-11-10", False),
    ("Per le infrazioni commesse fino al 31 dicembre 1979 si applicano le sanzioni della legge 1 marzo 1975, n. 44.",
     "1980-01-01", False),
    ("I redditi percepiti fino al 31 dicembre 2020 restano regolati dalla legge 1 marzo 1975, n. 44.", "2021-01-01", False),
    ("I docenti e i ricercatori che sono stabilmente e definitivamente rientrati in Italia entro il 31 dicembre 2019 "
     "godono dei benefici della legge 1 marzo 1975, n. 44.", "2020-01-01", False),
    ("Alle imprese che si  sono costituite entro il 10 giugno 1988 si applica la legge 1 marzo 1975, n. 44.",
     "1988-08-03", False),
    # the participle names the class from up to six words before the date
    ("I contratti stipulati dalle singole amministrazioni dello Stato centrale entro il 31 dicembre 1985 restano "
     "regolati dalla legge 1 marzo 1975, n. 44.", "1986-01-01", False),
    ("Le richieste, inoltrate entro il termine del 28 marzo 1989, di concessione del contributo previsto dalla legge 3 "
     "febbraio 1989, n. 41, sono accolte.", "1989-06-01", False),
    ("La disposizione si applica anche al mercurio metallo prodotto ed immesso entro il 31 gennaio 1959 nei magazzini "
     "di cui al decreto-legge 24 novembre 1954, n. 1068.", "1958-10-01", False),
    # a noun is no participle: "richiesta", "richieste", "prodotto", "prodotti"
    ("Gli enti inviano le richieste entro il 30 giugno 1950, ai sensi della legge 1 marzo 1975, n. 44.", "1950-01-01",
     True),
    ("Le ditte dichiarano il prodotto entro il 30 giugno 1950, ai sensi della legge 1 marzo 1975, n. 44.", "1950-01-01",
     True),
    ("Il contributo non spetta a chi non abbia fatto richiesta di contributo entro il termine del 5 agosto 1965, ai "
     "sensi della legge 1 marzo 1975, n. 44.", "1965-01-01", True),
    ("Gli esportatori presentano la documentazione dei prodotti entro il 30 giugno 1950, ai sensi della legge 1 marzo "
     "1975, n. 44.", "1950-01-01", True),
    # words of a yearly rule
    ("Per il 1988 e per gli anni successivi le domande sono presentate entro il 31 marzo, ai sensi della legge 1 marzo "
     "1975, n. 44, e comunque non oltre il 31 dicembre 1988.", "1988-01-01", False),
    ("Per ciascun anno le domande sono presentate entro il 31 marzo, ai sensi della legge 1 marzo 1975, n. 44, e "
     "comunque non oltre il 31 dicembre 1988.", "1988-01-01", False),
    # a term set for an act of the administration, in the passive, is a term: the participle names no class
    ("Il procedimento per l'istituzione del Parco, avviato ai sensi dell'articolo 35, comma 4, della legge 6 dicembre "
     "1991, n. 394, deve essere perfezionato entro il 31 dicembre 1995.", "1995-03-29", True),
    ("E' prorogato fino al 31 dicembre 1916 il termine stabilito dall'articolo 31 della legge 4 giugno 1896, n. 183.",
     "1910-04-28", True),
    ("I residui possono essere ((utilizzati)) entro il 31 dicembre 2002, in deroga all'articolo 36 del regio decreto 18 "
     "novembre 1923, n. 2440.", "2001-11-23", True),
    # a class date keeps the row even beside a term that ends the rule (a miss on the safe side): the workers who
    # left by one date and met the requirements by another keep their pension
    ("Limitatamente all'anno di imposizione 2016, per gli atti presentati entro il 15 giugno 2016 le rendite hanno "
     "effetto dal 1° gennaio 2016, in deroga all'articolo 13 del decreto-legge 6 dicembre 2011, n. 201.", "2015-12-28",
     False),
    ("Limitatamente all'anno di imposizione 2016, le rendite hanno effetto dal 1° gennaio 2016, in deroga all'articolo "
     "13 del decreto-legge 6 dicembre 2011, n. 201.", "2015-12-28", True),
    ("Le disposizioni si applicano ai lavoratori cessati dal rapporto di lavoro entro il 30 settembre 2012 che abbiano "
     "perfezionato i requisiti entro il 6 dicembre 2011, ai sensi della legge 1 marzo 1975, n. 44.", "2012-12-24", False),
    # "entrata in vigore" names no class; a verb between the participle and the term makes it a term
    ("E' sospesa, dalla data di entrata in vigore del presente decreto fino al 31 dicembre 1971, l'applicazione "
     "dell'imposta di cui alla legge 1 marzo 1950, n. 44.", "1969-07-02", True),
    ("Le disposizioni degli articoli 5 e 6 del decreto legislativo 4 dicembre 1946, n. 439, sull'assegnazione di notai "
     "in esercizio, sono applicabili sino al 24 dicembre 1950.", "1949-07-29", True),
    # a term counted from the entry into force of a comma or an article, which may have been inserted later: no date
    ("Entro sei mesi dalla data di entrata in vigore del presente comma il Ministro provvede ai sensi della legge 1 "
     "marzo 1975, n. 44.", "1997-11-19", False),
    # a term not over yet, or none at all
    ("Le domande sono presentate entro il 31 dicembre 2027 ai sensi della legge 1 marzo 1975, n. 44.", "2025-01-01", False),
    ("Le domande sono presentate entro sei mesi dalla data di entrata in vigore del presente decreto.", "2026-06-01", False),
    ("Le domande sono presentate entro sessanta giorni dalla pubblicazione del bando.", "1980-01-01", False),
])
def test_a_term_gone_by(sentence, date, over):
    assert AP.term_over(sentence, date, 2026) is over


@pytest.mark.parametrize("sentence, date, closed", [
    ("Gli impiegati non di ruolo in servizio alla data del 1 maggio 1948 vengono collocati nel ruolo di cui all'art. 1.",
     "1953-03-11", True),
    ("La pensione spettante agli ufficiali giudiziari cessati dal servizio nel periodo dal 1° gennaio 1924 al 31 dicembre "
     "1929 viene ridotta del 10 per cento.", "1934-07-12", True),
    ("Sara' inquadrato il personale in servizio alla data di entrata in vigore del presente decreto presso gli Uffici.",
     "1937-08-06", True),
    # a class fixed too recently: its members may still be at work
    ("Il personale in servizio alla data di entrata in vigore della presente legge e' inquadrato nel ruolo.", "2005-03-01", False),
    ("Il personale in posizione di comando alla data del 15 marzo 1995 e' inquadrato nei ruoli.", "1997-01-24", False),
    # being enrolled, or holding a title, is no closed class: it lasts
    ("Sono esenti i ministri di culto iscritti alla data del 1 gennaio 1950 alla Cassa per le pensioni.", "1973-12-22", False),
])
def test_a_closed_class_of_past_cases(sentence, date, closed):
    assert AP.closed_class(sentence, date, 2026) is closed


@pytest.mark.parametrize("title, date, past", [
    ("Norme risultanti dalla disciplina prevista dall'accordo per il triennio 1988-1990 del 9 giugno 1988 relativo al "
     "personale del comparto scuola", "1988-08-23", True),
    ("Norme risultanti dalla disciplina prevista dall'accordo sindacale, per il triennio 1985-1987, relativa al comparto "
     "del personale dipendente dal Servizio sanitario nazionale", "1987-05-20", True),
    # since 1993 the terms of public staff are set by collective contracts, which an agreement for past years does not end
    ("Recepimento dell'accordo sindacale per le Forze di polizia ad ordinamento civile per il quadriennio 2002-2005",
     "2004-07-18", False),
    ("Norme sullo stato giuridico del personale della scuola", "1974-05-31", False),
    # the staff the 1993 reform left under public law (D.Lgs. 29/1993, art. 2, comma 4: police, armed forces,
    # magistrates, diplomats, prefects) kept their agreements in law: a later one need not end an earlier one
    ("Copertura per le spese derivanti dall'applicazione dell'accordo per il triennio 1988-1990 relativo al personale "
     "della Polizia di Stato ed estensione agli altri Corpi di polizia", "1990-08-07", False),
    ("Recepimento dell'accordo per il triennio 1988-1990 relativo al personale delle Forze armate", "1990-05-01", False),
])
def test_a_staff_agreement_for_years_gone_by(title, date, past):
    assert AP.past_agreement(title, date, 2026) is past


def test_a_fault_in_a_rule_that_has_run_its_course_is_reported_apart_with_its_pattern(index, monkeypatch):
    acts = index
    acts["decreto.del.presidente.della.repubblica:1963-10-07;1500"] = types.SimpleNamespace(
        status="live", date="1963-10-07", parts=[1],
        title="Trasferimento all'Ente Nazionale per l'Energia Elettrica dell'impresa \"Ditta Pisano e Mameli\".")
    acts["decreto.legislativo:1948-01-22;118"] = types.SimpleNamespace(status="live", date="1948-01-22", parts=[1],
                                                                       title="Norme integrative")
    f = fault(citing="decreto.del.presidente.della.repubblica:1963-10-07;1500")
    assert AP.status_tier(f, "fault") == "expired" and f["expired"] == "one-off" and "spent" not in f
    # a budget entry is spent before anything else is read; only a fault moves
    assert AP.status_tier(fault(citing="legge:1963-10-31;1500"), "fault") == "spent"
    assert AP.status_tier(fault(citing="decreto.del.presidente.della.repubblica:1963-10-07;1500"), "cured") == "cured"
    monkeypatch.setattr(AP, "comma_text", lambda f: "Chiunque detiene autoveicoli ai sensi dell'art. 1 del decreto n. 49 "
                                                    "deve farne denuncia entro tre mesi dalla data di entrata in vigore del "
                                                    "presente decreto.")
    f = fault(citing="decreto.legislativo:1948-01-22;118")
    assert AP.status_tier(f, "fault") == "expired" and f["expired"] == "deadline"
    # the words around the reference name the sentence the rule is read in
    comma = SALES + " Il presidente dell'ente e' nominato dal Ministro e dura in carica tre anni." * 4
    monkeypatch.setattr(AP, "comma_text", lambda f: comma)
    f = fault(citing="decreto.legislativo:1948-01-22;118", context=quote(comma, "legge 14 luglio 1965, n. 901"))
    assert AP.status_tier(f, "fault") == "fault" and "expired" not in f


# --- a rule for named years gone by: the words propose it, a reading decides ---

HOLIDAY = "Per l'anno 1998 le scadenze di cui all'articolo 3 della legge 20 gennaio 1997, n. 11 sono prorogate di sessanta giorni."


@pytest.mark.parametrize("sentence", [
    HOLIDAY,
    "((Per gli anni 2020 e 2021)), le risorse di cui alla legge 20 gennaio 1997, n. 11 non sono soggette ai limiti.",  # words a later act put in
    "E' autorizzata la spesa di lire 85 miliardi nel periodo 1986-1991 per gli edifici di cui alla legge 14 marzo 1968, n. 292.",
    "Per il periodo 2005/2007 il quadro finanziario e' quello della legge 14 marzo 1968, n. 292.",
])
def test_a_rule_for_named_years_gone_by(sentence):
    assert AP.years_gone_by(sentence, 2026)


@pytest.mark.parametrize("sentence", [
    "Nel limite di 0,3 milioni di euro per ciascuno degli anni dal 2014 al 2020 ((e di 0,4 milioni di euro per ciascuno degli anni dal "
    "2021-2030)), si applica l'articolo 19 del decreto legislativo 13 marzo 2013, n. 30.",  # D.Lgs. 102/2014, art. 8, comma 11
    "Fino a 20 milioni di euro per l'anno 2014 e fino a 50 milioni di euro annui per il periodo 2021-2030 a norma della legge 14 marzo 1968, n. 292.",
    "Si applica la legge 14 marzo 1968, n. 292 (Interventi per il periodo 1968-1970).",  # the title of the law cited
])
def test_years_to_come_in_words_put_in_later_and_years_of_a_cited_title(sentence):
    assert not AP.years_gone_by(sentence, 2026)


def test_a_fault_in_a_rule_for_years_gone_by_moves_only_where_a_reading_says_that_it_has_ended(index, monkeypatch):
    act = "legge:1998-02-02;5"
    index[act] = types.SimpleNamespace(status="live", date="1998-02-02", parts=[1], title="Norme sul turismo")
    monkeypatch.setattr(AP, "comma_text", lambda f: HOLIDAY)
    monkeypatch.setattr(AP, "UNREAD", {})
    at = act, "Art. 4", "1.", HOLIDAY
    for verdict, tier in (("ended", "expired"), ("lasts", "fault"), ("either way", "fault")):
        monkeypatch.setattr(AP, "READ", {at: verdict})
        f = fault(citing=act, context=HOLIDAY)
        assert AP.status_tier(f, "fault") == tier
        assert f.get("expired") == ("years gone by" if tier == "expired" else None) and AP.UNREAD == {}
    monkeypatch.setattr(AP, "READ", {})
    assert AP.status_tier(fault(citing=act, context=HOLIDAY), "fault") == "fault"  # nobody has read it
    assert [json.loads(line) for line in AP.to_read(AP.UNREAD)] == [
        {"act": act, "article": "Art. 4", "comma": "1.", "why": "years gone by", "verdict": "", "sentence": HOLIDAY}]


def test_where_the_comma_is_not_found_no_years_are_read_in_the_quoted_words(index, monkeypatch):
    act = "legge:1998-02-02;5"
    index[act] = types.SimpleNamespace(status="live", date="1998-02-02", parts=[1], title="Norme sul turismo")
    monkeypatch.setattr(AP, "comma_text", lambda f: "")
    monkeypatch.setattr(AP, "UNREAD", {})
    assert AP.status_tier(fault(citing=act, context=HOLIDAY), "fault") == "fault" and AP.UNREAD == {}


def test_the_state_classifier_loads_the_readings_and_prints_what_nobody_has_read(index, monkeypatch, capsys):
    import findings as F
    act = "legge:1998-02-02;5"
    index[act] = types.SimpleNamespace(status="live", date="1998-02-02", parts=[1], title="Norme sul turismo")
    monkeypatch.setattr(AP, "comma_text", lambda f: HOLIDAY)
    for name, value in (("NOW", 0), ("REPEALS", {}), ("READ", {}), ("UNREAD", {})):
        monkeypatch.setattr(AP, name, value)  # set by main: put back after the test
    monkeypatch.setattr(F.ixm, "load", lambda: {"acts": {"a": types.SimpleNamespace(date="2026-12-10")}})
    monkeypatch.setattr(F, "run", lambda *a, **kw: print(AP.status_tier(fault(citing=act, context=HOLIDAY), "fault")))
    F.main()
    assert AP.READ == AP.load_expired(AP.EXPIRED_REVIEWS) != {}
    out = capsys.readouterr().out.splitlines()
    assert out[:2] == ["fault", "sentences that may have run their course and that nobody has read: 1 (data/state-expired-reviews.json)"]
    assert json.loads(out[2])["sentence"] == HOLIDAY


def expired_readings() -> list:
    with open(AP.EXPIRED_REVIEWS, encoding="utf-8") as fh:
        return json.load(fh)["sentences"]


def test_every_reading_on_file_is_of_a_sentence_that_the_rule_proposes():
    rows = expired_readings()
    places = [(r["act"], r["article"], r["comma"], r["sentence"]) for r in rows]
    assert places == sorted(set(places)) and rows
    for r in rows:
        assert r["why"] == "years gone by" and AP.years_gone_by(r["sentence"], 2026) and r["sentence"] == AP._squash(r["sentence"]), r
        assert r["verdict"] in AP.EXPIRED_VERDICTS and (r["verdict"] == "ended") == ("note" not in r), r  # why it stays a fault


def test_the_tier_stands_where_a_sentence_was_read_as_ended_and_every_reading_is_asked_for():
    rows = expired_readings()
    with open(os.path.join(ROOT, "results", "state", "findings.csv"), newline="", encoding="utf-8") as fh:
        found = [r for r in csv.DictReader(fh) if r["tier"] in ("fault", "expired")]
    at = {t: {(r["citing"], r["article"], r["comma"]) for r in found if r["tier"] == t} for t in ("fault", "expired")}
    for r in rows:
        assert (r["act"], r["article"], r["comma"]) in at["expired" if r["verdict"] == "ended" else "fault"], r


def test_the_documentation_counts_the_readings_of_years_gone_by():
    import collections
    count = collections.Counter(r["verdict"] for r in expired_readings())
    with open(os.path.join(ROOT, "docs", "state.md"), encoding="utf-8") as fh:
        text = " ".join(fh.read().split())
    assert (f"read each of the {sum(count.values()):,} sentences that it proposes: {count['ended']} have nothing left to do, {count['lasts']} "
            f"order something that goes on, and {count['either way']} can be read in both ways") in text


def test_the_readings_the_expired_rules_were_tuned_on_are_kept_and_their_false_positives_stay_counted():
    with open(os.path.join(ROOT, "data", "state-expired-tuning.json"), encoding="utf-8") as f:
        rows = json.load(f)["rows"]
    with open(os.path.join(ROOT, "results", "state", "findings.csv"), newline="", encoding="utf-8") as f:
        tier = {r["key"]: r["tier"] for r in csv.DictReader(f)}
    assert len(rows) == len({r["key"] for r in rows}) == 70
    for r in rows:
        assert r["pattern"] in ("one-off", "deadline", "closed class", "past years"), r["key"]
        assert r["verdict"] in ("confirmed", "false positive"), r["key"]
        if r.get("gone"):  # the tools no longer report the row, and its reading says so: no rule is tried on it
            assert r["key"] not in tier, f"{r['key']}: said to be gone, and it is a row of the findings"
            continue
        assert r["key"] in tier, f"{r['key']}: no longer a finding"
        if r["verdict"] == "false positive":  # the rules were narrowed on these: none may come back
            assert r["note"] and tier[r["key"]] == "fault", r["key"]


@pytest.mark.parametrize("title, date, sentence", [
    ("Disposizioni in campo ambientale.", "2001-03-23",
     "Al fine di favorire il riciclaggio dei rifiuti e l'utilizzo dei materiali recuperati dai rifiuti, con apposito "
     "regolamento da adottare, ai sensi dell'articolo 17, comma 3, della legge 23 agosto 1988, n. 400, con decreto del "
     "Ministro dell'industria, del commercio e dell'artigianato, di concerto con il Ministro dell'ambiente, entro novanta "
     "giorni dalla data di entrata in vigore della presente legge,"),
    ("Ordinamento dell'Amministrazione degli affari esteri.", "1967-01-05",
     "L'assegnazione agli uffici all'estero di impiegati della carriera di cancelleria con mansioni contabili ai sensi "
     "del primo comma dell'art. 76 ha luogo gradualmente in relazione alle disponibilita' di personale della carriera "
     "stessa idoneo a svolgere le predette mansioni."),
    ("Adeguamento delle circoscrizioni provinciali, degli organi e uffici della pubblica amministrazione.", "1970-02-02",
     "E' istituito l'Ente regionale di sviluppo per il Molise, con sede a Campobasso, con i requisiti, i poteri e i "
     "compiti previsti dalla legge 14 luglio 1965, n. 901, e dal decreto del Presidente della Repubblica 14 febbraio "
     "1966, n. 257."),
    ("Reinserimento, a domanda, dei mezzadri, dei coloni e degli appartenenti ai rispettivi nuclei familiari.", "1970-12-28",
     "Per coloro i quali iniziano l'attivita' soggetta, all'obbligo assicurativo ai sensi della legge 26 ottobre 1957, "
     "n. 1047, e successive modificazioni, dopo l'emanazione del presente decreto, il suddetto termine di tre anni "
     "decorre dall'inizio dell'attivita' stessa."),
    ("Istituzione del Fondo di previdenza del clero e dei ministri di culto delle confessioni religiose diverse dalla "
     "cattolica.", "1973-12-22",
     "Sono esenti dall'obbligo dell'iscrizione al Fondo i rabbini, i vice rabbini e gli altri funzionari di culto ai "
     "quali sia stato assicurato, dalle comunita' israelitiche dalle quali dipendono, il trattamento di quiescenza "
     "stabilito dall'articolo 62 del regio decreto 30 ottobre 1930, n. 1731."),
])
def test_the_rows_the_expired_rules_were_tuned_on_and_found_not_to_have_run_their_course_stay_counted(title, date,
                                                                                                     sentence):
    # the five false positives of data/state-expired-tuning.json, as the rules see them
    assert AP.expired(title, date, sentence, 2026) is None
