"""Regional rules that have run their course by their own words (tools/regions/expired.py): the rules of state law find
the sentence, a reading decides it (data/region-expired-reviews.json)."""
import collections
import csv
import difflib
import json
import os
import sys
import types

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "regions"))
sys.path.insert(0, os.path.join(ROOT, "tools", "state"))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import expired as EX  # noqa: E402
import readme  # noqa: E402
import region_findings as RF  # noqa: E402
import region_report as REP  # noqa: E402

TRENTO = "legge.provinciale.provincia.trento:1988-07-06;21"
EXTENSION = ("La durata delle utenze d'acqua pubblica aventi ad oggetto piccole derivazioni che hanno usufruito delle proroghe "
             "concesse con leggi 8 gennaio 1952, n. 42, 2 febbraio 1968, n. 53 e 24 maggio 1978, n. 228, è prorogata senza "
             "soluzione di continuità, ivi compresa quella delle utenze eventualmente scadute alla data di entrata in vigore "
             "della presente legge, fino al 31 dicembre 1998.")
BASILICATA = "legge.regionale.basilicata:1998-09-08;29"
BODY = ("Entro sei mesi dall’entrata in vigore della presente legge le province istituiscono altresì il sottocomitato permanente "
        "tripartito per l'agricoltura, unico per ciascuna provincia, quale organo di concertazione e consultazione delle parti "
        "sociali agricole, ai sensi dell'art. 6 comma 1 lettera d) D.Lgs. n. 469/1997.")
LEDRO = "legge.regionale.trentino.alto.adige:2015-07-24;10"
FOUNDED = ("Ai sensi dell'articolo 8 della legge regionale 21 ottobre 1963, n. 29 e successive modificazioni è istituito a decorrere "
           "dal 1° gennaio 2016 il Comune di Borgo Lares mediante la fusione dei Comuni di Bolbeno e Zuclo.")
SARDEGNA = "legge.regionale.sardegna:1957-02-22;3"
CRAFTS = ("Fino a quando non sarà diversamente disposto con successiva legge regionale, si applicano nel territorio della Sardegna "
          "le disposizioni contenute nella legge 25 luglio 1956, n. 860.")
MARCHE = "legge.regionale.marche:2003-06-03;11"
FISHING = ("Nelle more dell'approvazione della carta ittica regionale di cui all'articolo 7 ed entro tre mesi dall'entrata in vigore "
           "della presente legge, le Province provvedono alla classificazione provvisoria delle acque interne, in conformità alle "
           "disposizioni del d.lgs. 152/1999.")


# --- what the rules propose ---

@pytest.mark.parametrize("title", [
    "Ricostituzione dei Comuni di Cagnò e Romallo",  # the state's own pattern
    "Ricostituzione della frazione di Campitello del Comune di Canazei (Provincia di Trento) in Comune autonomo",
    "Ricostituzione degli ex Comuni di Grigno e di Ospedaletto (Provincia di Trento) in Comuni autonomi",
    "Ricostituzione in Comune autonomo della frazione di Rodengo del Comune di Rio di Pusteria in Provincia di Bolzano”",
    "Distacco della frazione di Seio dal Comune di Cavareno e sua aggregazione al Comune di Sarnonico",
    "DISTACCO DELLA LOCALITÀ \"TAGLIO FIUME\" DAL COMUNE DI FAENZA E SUA AGGREGAZIONE AL COMUNE DI RIOLO TERME, IN PROVINCIA DI RAVENNA",
    "Distacco di porzione di territorio dal Comune di Pieve Ligure, in provincia di Genova, e relativa aggregazione al Comune di Sori",
    "AGGREGAZIONE AL COMUNE DI RUSSI DELLA BORGATA DI GODO IN COMUNE DI RAVENNA - CONSEGUENTE RETTIFICA DEL CONFINE",
    "Fusione per aggregazione del Comune di Faedo nel Comune di San Michele all’Adige",
    "RETTIFICA DEI CONFINI TRA I COMUNI DI OSTELLATO E MIGLIARINO, IN PROVINCIA DI FERRARA",
    "Costituzione in Comune autonomo con denominazione «Lodine» della frazione di Lodine, del Comune di Gavoi",
    "Costituzione del nuovo Comune di “Senale-S. Felice”",
    "Istituzione del nuovo Comune di Borgo Lares mediante la fusione dei Comuni di Bolbeno e Zuclo",
    "Istituzione del Comune di Avigliano Umbro.",
    "Mutamento della denominazione del Comune di Sant'Antonio Ruinas in provincia di Oristano in quella di Villa Sant'Antonio",
    "OMAGGIO A GIORGIO MORANDI - AGGIUNTA DEL NOME DI \"MORANDI\" ALLA DENOMINAZIONE DEL COMUNE DI GRIZZANA, IN PROVINCIA DI BOLOGNA",
    "Costituzione dei Comuni di Concei e Pieve di Ledro",
    "Modifica delle circoscrizioni territoriali dei comuni di Melito di Porto Salvo e di Roghudi.",
    "Modifiche alle circoscrizioni territoriali dei Comuni Castelbello-Ciardes e Naturno",
    "Convalidazione del decreto del Presidente della Giunta regionale n. 51 del 24 febbraio 1976 relativo al prelevamento della "
    "somma di lire 150.000.000 dal fondo di riserva",
    "Convalidazione del D.P.G.R. 7 dicembre 1993, n. 347, relativo al prelevamento della somma di lire 20.000.000 dal fondo di riserva",
])
def test_a_law_about_one_municipality_or_one_decree_is_a_law_about_one_case(title):
    assert EX.proposed(title, "1980-01-01", "", 2026) == "one-off"


@pytest.mark.parametrize("title", [
    "Ricostituzione delle Casse Mutue Provinciali di Malattia di Trento e di Bolzano",
    "Fusione dei Consorzi di Bonifica dell'Aso, del Tenna e del Tronto.",
    "Norme in materia di circoscrizioni comunali",
    "Istituzione del Parco naturale regionale dell'Antola",
    "Norme per la tutela dei boschi. Distacco della frazione di Seio dal Comune di Cavareno",  # not what the law is called after
])
def test_a_law_about_a_body_a_park_or_a_subject_is_not(title):
    assert EX.proposed(title, "1980-01-01", "", 2026) is None


def test_the_rules_of_state_law_propose_the_other_sentences():
    assert EX.proposed("Proroga della durata di utenze d'acqua pubblica per piccole derivazioni", "1988-07-06", EXTENSION, 2026) == "deadline"
    # a term for setting up a body has gone by too: the rules cannot tell that the body lasts, the reading does
    assert EX.proposed("Norme in materia di politiche regionali per il lavoro", "1998-09-08", BODY, 2026) == "deadline"
    assert EX.proposed("Norme sul turismo", "1998-09-08", "La Giunta applica la legge regionale 5 marzo 1970, n. 5.", 2026) is None


@pytest.mark.parametrize("sentence", [
    "Per l'anno 1998 le scadenze di cui agli articoli 3 e 4 della l.r. 20 gennaio 1997, n. 11 sono prorogate di sessanta giorni.",  # l.r. Marche 12/1998
    "Per il solo anno 2012, il termine previsto dall'articolo 14, comma 1, della l.r. 40/2009 è prorogato di trenta giorni.",
    "Nell'esercizio finanziario 1988 si applica l'articolo 3 della legge regionale 5 marzo 1970, n. 5.",
    "Limitatamente agli anni scolastici 1985/86 e 1986/87 restano fermi i criteri della legge regionale 5 marzo 1970, n. 5.",
    "È approvato l'elenco dei progetti di cui all'articolo 3 della L.R. 27 aprile 1990, n. 51, da realizzare entro il 1994.",
    "Per l'anno 1982 si provvede a norma della L.R. 30 aprile 1980, n. 25 (Norme per gli anni 2027 e 2028).",  # a title says nothing
])
def test_a_rule_for_years_gone_by_is_proposed(sentence):
    assert EX.proposed("Norme sul turismo", "1982-09-08", sentence, 2026) == "years gone by"


@pytest.mark.parametrize("sentence", [
    "Per gli anni 2024, 2025 e 2026 si applica la legge regionale 5 marzo 1970, n. 5.",  # the last year is not over
    "Per gli anni 1998 e 2026 si applica la legge regionale 5 marzo 1970, n. 5.",
    "Negli anni finanziari dal 2021 al 2030 si applica la legge regionale 5 marzo 1970, n. 5.",
    "Si applica la legge regionale 5 marzo 1970, n. 5 (Interventi per l'anno 1970).",  # the year of the law cited
    "Si applica la legge regionale 5 marzo 1970, n. 5 «Interventi per l'anno 1970».",
    "A decorrere dal 1994 si applica la legge regionale 5 marzo 1970, n. 5.",
    "La Giunta provvede nel termine di cui al decreto 5 marzo 1970, n. 5.",
])
def test_a_year_to_come_a_first_year_and_the_year_of_a_cited_law_propose_nothing(sentence):
    assert EX.proposed("Norme sul turismo", "1982-09-08", sentence, 2026) is None


@pytest.mark.parametrize("sentence", [
    "La spesa è stabilita, per l'anno 1999 e successivi, a norma dell'articolo 22 della l.r. 30 aprile 1980, n. 25.",
    "Si provvede, per l'anno 1994, con il capitolo 1340128, per gli anni successivi con i capitoli corrispondenti (l.r. 5 marzo 1970, n. 5).",
    "Gli oneri della legge regionale 5 marzo 1970, n. 5 gravano sul bilancio per l'anno 1974 e su quelli degli esercizi finanziari successivi.",
    "Per gli esercizi successivi al 1983, lo stanziamento è disposto a norma della legge regionale 12 aprile 1977, n. 15.",
    "La Regione provvede, nell'anno 1987 ed in quelli successivi, ai sensi della L.R. 15 giugno 1978, n. 36.",
    "Si applica la L.R. 15 giugno 1978, n. 36 per gli anni 1984 e seguenti.",
])
def test_a_rule_that_goes_on_after_its_first_year_is_not_proposed(sentence):
    assert EX.proposed("Norme sul turismo", "1974-09-08", sentence, 2026) is None


@pytest.mark.parametrize("sentence", [
    "Gli oneri della l.r. 5 marzo 1970, n. 5 sono di lire 400 milioni per l'anno 1995 e 350 per ciascuno dei due esercizi successivi.",
    "La spesa della l.r. 5 marzo 1970, n. 5 è di lire 100 per l'esercizio finanziario 2000 e 130 per i successivi esercizi 2001 e 2002.",
    "Per l'anno 1998 si applica la l.r. 5 marzo 1970, n. 5 e successive modificazioni.",
])
def test_later_years_that_are_counted_or_named_are_over_too(sentence):
    assert EX.proposed("Norme sul turismo", "1974-09-08", sentence, 2026) == "years gone by"


# --- the rules for a time ---

@pytest.mark.parametrize("sentence", [
    "Fino a quando non sarà diversamente disposto con successiva legge regionale",  # Sardegna 3/1957, art. 1
    "Fino ad una diversa disciplina della materia, gli enti provinciali per il turismo continueranno ad esercitare",  # Basilicata 7/1973, art. 7
    "Fino alla totale estinzione del mutuo di cui al comma 3",  # Puglia 37/1995, art. 3
    "Sino all´approvazione della legge regionale di riordino delle funzioni socio assistenziali",  # Sardegna 6/2004, art. 14
    "Sino allentrata in vigore della legge regionale in materia di tutela ed uso delle risorse idriche",  # Puglia 15/1980, art. 1: no apostrophe
    "Sino all approvazione del piano globale sulla cooperazione",  # Puglia 4/1983, art. 5
    "sino a tale data, in materia, si applicano le norme vigenti",  # Sardegna 26/1984, art. 55
    "finché i comuni non adeguano i propri strumenti",  # Umbria 15/2010, art. 112
    "fintanto che la Regione non avrà adottato una autonoma normativa",  # Puglia 24/1973, art. 4
    "sin tanto che non siano state completate le operazioni di adeguamento",  # Bolzano 8/2004, art. 3
    "In attesa della completa attuazione delle procedure previste dallart. 14",  # r.r. Puglia 2/2002, art. 4
    "In attesa che si provveda alla nuova disciplina prevista dall’articolo 10",  # Sardegna 26/1985, art. 4
    "può essere corrisposto dall'espropriante, in attesa, rispettivamente, della stipula dell'atto di cessione",  # Lazio 79/1978, art. 9
    "si procede anche in pendenza della elaborazione del piano generale dei trasporti",  # Lazio 64/1990, art. 2
    "Nelle more della individuazione delle modalità di presentazione delle istanze",  # Liguria 22/2007, art. 35
    "Nel frattempo, a tale scopo, la Regione puo' avvalersi degli uffici",  # Lazio 16/1985, art. 15
    "Si applicano in via transitoria il bilancio e la contabilità finanziaria",  # Calabria 43/1996, art. 68
    "Nel periodo transitorio le informazioni di cui all’articolo 4, comma 2",  # Toscana 66/2011, art. 53
    "per la gestione nel periodo di transizione del servizio idrico integrato",  # Emilia-Romagna 25/1999, art. 10
    "In fase di prima applicazione, la comunicazione e la richiesta",  # Marche 16/2010, art. 24
    "Nella fase di prima applicazione, entro centottanta giorni dall'approvazione della presente legge",  # Emilia-Romagna 7/2003, art. 25
    "in sede di prima attuazione della legge citata sono istituiti i distretti sanitari",  # Sardegna 2/1996, art. 2
    "In prima applicazione di questo articolo sono riconosciuti gli ecomusei",  # Trento 15/2007, art. 20
    "In sede di prima nomina dei Direttori dei Dipartimenti ad attività integrata",  # Liguria 2/2011, art. 3
    "Nella prima fase d'attuazione, allo scopo di favorire la costituzione ed il funzionamento dei sistemi",  # Calabria 17/1985, art. 22
    "Alla prima formazione dell'elenco ufficiale previsto dall'articolo 23 n. 1",  # Bolzano 42/1960, art. 5
    # a day or a year gone by, a term in days from a day gone by
    "a decorrere dall'entrata in vigore della presente legge e fino al 31 dicembre 1995",  # Trento 1/1995, art. 44
    "a decorrere dal 1° gennaio 1952 e sino alla data del 31.12.1953",  # Trentino-Alto Adige 38/1952, art. 1
    "Fino alla stessa data del 31/12/1999 di cui al precedente comma",  # Calabria 10/1998, art. 7
    "graveranno a partire dal Bilancio per l esercizio 1979 fino al 2013",  # Puglia 14/1978, art. 14
    "a partire dall anno 1996 e fino all anno 2008",  # Puglia 6/1996, art. 26
    "è incrementato di E. 200.000,00 fino a tutto il 2015",  # Basilicata 18/2006, art. 8
    "è prorogato fino a 60 giorni decorrenti dalla data di entrata in vigore della presente legge",  # Lazio 30/1993, art. 2
    "è prorogato sino al 15° giorno successivo all entrata in vigore della presente legge",  # Puglia 4/1983, art. 4
    "fino a tre mesi dopo il termine del periodo transitorio",  # Emilia-Romagna 23/2011, art. 21
])
def test_words_that_set_a_time_to_a_rule(sentence):
    assert EX.sets_a_time(sentence, 2026)


@pytest.mark.parametrize("sentence", [
    "nella misura del 3 per cento della spesa, in base alla legge regionale 5 marzo 1970, n. 5",
    "un contributo fino all’80 per cento della spesa",  # an amount
    "sino alla concorrenza di lire 500.000.000",
    "di uno o più prestiti sino all’importo di lire 150.000.000.000",
    "per un valore complessivo nominale fino al L. 700 milioni",
    "sino ad un massimo di trenta ore mensili",
    "con la riduzione del 30 per cento fino a mq. 500",
    "fino al limite massimo dell'80 per cento delle spese ammissibili",
    "fino alla misura massima del 75 per cento",
    "fino all'ammontare complessivo di lire 150.000.000",
    "con facoltà di ridurre fino al venti per cento la misura degli oneri",
    "nei comuni con popolazione fino a quindicimila abitanti",
    "in cui la capienza complessiva della struttura sia fino a cinquecento posti",
    "contributi in conto interessi per mutui fino a dieci anni",  # how long a loan runs
    "opere elettriche costruite dall'ENEL fino alla tensione di 150.000 volts",
    "fino al livello compatibile con le caratteristiche ambientali",
    "fino al raggiungimento del contingente numerico",
    "purchè studenti, sino al compimento del ventiseiesimo anno di età",  # an age
    "dal territorio del Comune di Orte fino al Comune di Campagnano di Roma",  # a place
    "dall'approvvigionamento idrico fino al recapito finale degli scarichi liquidi",
    "posti su terreni in pendenza a quote diverse",  # a slope: r.r. Umbria 2/2015, art. 18
    "sono prorogate fino al 31 dicembre 2026",  # the day is still to come
    "a decorrere dall'anno 2012 e fino al 2030",
])
def test_an_amount_an_age_a_place_or_a_day_to_come_sets_none(sentence):
    assert not EX.sets_a_time(sentence, 2026)


# --- the words a reading is made on ---

def test_the_words_are_the_sentence_that_holds_the_reference_with_single_blanks():
    comma = "Le province provvedono.\n" + EXTENSION.replace("n. 42, ", "n. 42,  ") + " La Giunta determina i canoni."
    at = comma.index("2 febbraio 1968")
    context = comma[at - 160:at + 200]
    assert EX.words(comma, context) == EXTENSION


def test_where_the_comma_cannot_be_told_the_words_are_those_quoted_around_the_reference():
    assert EX.words("", "di cui alla  legge regionale\n16 marzo 1981, n. 13") == "di cui alla legge regionale 16 marzo 1981, n. 13"


# --- the reading decides ---

@pytest.fixture
def index(monkeypatch):
    titles = {TRENTO: "Proroga della durata di utenze d'acqua pubblica per piccole derivazioni",
              BASILICATA: "Norme in materia di politiche regionali per il lavoro e servizi integrati per l'impiego",
              LEDRO: "Istituzione del nuovo Comune di Borgo Lares mediante la fusione dei Comuni di Bolbeno e Zuclo",
              SARDEGNA: "Norme per la disciplina giuridica delle imprese artigiane",
              MARCHE: "Norme per l'incremento e la tutela della fauna ittica e disciplina della pesca nelle acque interne."}
    acts = {k: types.SimpleNamespace(status="live", date=k.split(":")[1][:10], title=t, parts=[1]) for k, t in titles.items()}
    monkeypatch.setattr(RF.F.refs, "IX", {"acts": acts}, raising=False)
    monkeypatch.setattr(RF, "OWN_BY_CITING", {})
    monkeypatch.setattr(RF, "ORIGINAL", set())
    monkeypatch.setattr(RF, "NOW", 2026)
    monkeypatch.setattr(RF, "REPEALS", {"partial": {}, "conditional": {}})
    texts = {TRENTO: EXTENSION, BASILICATA: BODY, LEDRO: FOUNDED, SARDEGNA: CRAFTS, MARCHE: FISHING}
    monkeypatch.setattr(RF, "comma_text", lambda f: texts[f["citing"]])
    monkeypatch.setattr(EX, "READ", {(k, "Art. 1", "1.", t): "lasts" if k == BASILICATA else "ended" for k, t in texts.items()})
    monkeypatch.setattr(EX, "UNREAD", {})
    monkeypatch.setattr(RF.purpose, "READ", {})
    monkeypatch.setattr(RF.purpose, "UNREAD", {})
    return acts


def fault(citing: str, **kw) -> dict:
    return {"citing": citing, "article": "Art. 1", "comma": "1.", "art_e": "art1", "comma_e": "art1-com1", "target": "legge:1968-02-02;53",
            "d": None, "target_comma": None, "result": "act-repealed", "detail": "", "context": "", **kw}


def test_a_fault_in_a_rule_read_as_ended_is_reported_apart_with_the_pattern_that_found_it(index):
    f = fault(TRENTO)
    assert RF.status_tier(f, "fault") == "expired" and f["expired"] == "deadline"
    f = fault(LEDRO, target="legge.regionale.trentino.alto.adige:1963-10-21;29", result="article-repealed", d=[8, 0, 0, 0])
    assert RF.status_tier(f, "fault") == "expired" and f["expired"] == "one-off"
    f = fault(SARDEGNA, target="legge:1956-07-25;860")
    assert RF.status_tier(f, "fault") == "expired" and f["expired"] == "until"
    assert EX.UNREAD == {}


@pytest.mark.parametrize("citing, sentence", [(BASILICATA, BODY), (SARDEGNA, CRAFTS)])
@pytest.mark.parametrize("verdict", ["lasts", "either way"])
def test_a_rule_read_as_lasting_or_as_open_either_way_stays_a_fault(index, monkeypatch, citing, sentence, verdict):
    monkeypatch.setitem(EX.READ, (citing, "Art. 1", "1.", sentence), verdict)
    f = fault(citing)
    assert RF.status_tier(f, "fault") == "fault" and "expired" not in f
    assert EX.UNREAD == {}


def test_a_rule_for_a_time_that_nobody_has_read_stays_a_fault_and_is_put_on_the_list_to_read(index, monkeypatch):
    monkeypatch.setattr(EX, "READ", {})
    f = fault(SARDEGNA)
    assert RF.status_tier(f, "fault") == "fault" and "expired" not in f
    assert list(EX.UNREAD.values()) == [{"act": SARDEGNA, "article": "Art. 1", "comma": "1.", "why": "until", "sentence": CRAFTS}]
    # a sentence that an older rule proposes too is listed once, under that rule
    EX.UNREAD.clear()
    RF.status_tier(fault(MARCHE), "fault")
    assert [r["why"] for r in EX.UNREAD.values()] == ["deadline"]


def test_a_rule_for_a_time_that_names_an_old_law_on_purpose_is_not_asked_about(index, monkeypatch):
    # l.p. Trento 6/2005, art. 25, comma 2: the regulation was gone since 2003, and the sentence keeps it
    kept = ("Nelle more dell'approvazione del predetto regolamento continuano a trovare applicazione, in quanto compatibili con questa "
            "legge, le disposizioni regolamentari stabilite dai capitoli II, III e IV del decreto del Presidente della Giunta provinciale "
            "11 novembre 1952, n. 4.")
    monkeypatch.setattr(RF, "comma_text", lambda f: kept)
    monkeypatch.setattr(RF.purpose, "READ", {(SARDEGNA, "Art. 1", "1.", kept): {"legge:1968-02-02;53": "kept"}})
    f = fault(SARDEGNA, repeal_date="1950-01-01")
    assert RF.status_tier(f, "fault") == "named on purpose" and "expired" not in f
    assert EX.UNREAD == {}


def test_a_rule_is_not_asked_about_without_the_text_of_its_comma(index, monkeypatch):
    # the words that a finding quotes are cut: they do not tell where the sentence begins and ends
    monkeypatch.setattr(RF, "comma_text", lambda f: "")
    monkeypatch.setattr(EX, "READ", {})
    for sentence in (CRAFTS, EXTENSION):
        assert RF.status_tier(fault(SARDEGNA, context=sentence), "fault") == "fault"
    assert EX.UNREAD == {}


def test_a_sentence_nobody_has_read_stays_a_fault_and_is_put_on_the_list_to_read(index, monkeypatch):
    later = EXTENSION.replace("1998", "2008")  # the reading was made on other words
    monkeypatch.setattr(RF, "comma_text", lambda f: later)
    f = fault(TRENTO)
    assert RF.status_tier(f, "fault") == "fault" and "expired" not in f
    assert EX.UNREAD == {(TRENTO, "Art. 1", "1.", later): {"act": TRENTO, "article": "Art. 1", "comma": "1.", "why": "deadline",
                                                           "sentence": later}}
    # a law about one case is listed with its title, which the rule read
    monkeypatch.setattr(RF, "comma_text", lambda f: "Al Comune di Borgo Lares si applica l'articolo 42 della legge regionale 4 gennaio 1993, n. 1.")
    RF.status_tier(fault(LEDRO), "fault")
    assert [r.get("title") for r in EX.UNREAD.values()] == [None, index[LEDRO].title]


@pytest.mark.parametrize("elsewhere", [{"citing": BASILICATA}, {"article": "Art. 2"}, {"comma": "2."}])
def test_a_reading_holds_for_its_place_alone(index, monkeypatch, elsewhere):
    # the same words in another act, article or comma stand beside other rules: they are read there
    monkeypatch.setattr(RF, "comma_text", lambda f: EXTENSION)
    f = fault(**{"citing": TRENTO, **elsewhere})
    assert RF.status_tier(f, "fault") == "fault" and "expired" not in f
    assert [(r["act"], r["article"], r["comma"]) for r in EX.UNREAD.values()] == [(f["citing"], f["article"], f["comma"])]


def test_the_sentences_to_read_come_out_ready_for_the_file(index, monkeypatch):
    monkeypatch.setattr(EX, "READ", {})
    RF.status_tier(fault(LEDRO), "fault")
    RF.status_tier(fault(TRENTO), "fault")
    rows = [json.loads(line) for line in EX.to_read()]
    assert rows == [
        {"act": TRENTO, "article": "Art. 1", "comma": "1.", "why": "deadline", "verdict": "", "sentence": EXTENSION},
        {"act": LEDRO, "article": "Art. 1", "comma": "1.", "why": "one-off", "title": index[LEDRO].title, "verdict": "", "sentence": FOUNDED}]
    assert [list(r)[-2:] for r in rows] == [["verdict", "sentence"]] * 2


def test_the_run_loads_the_readings_on_file_and_prints_what_nobody_has_read(index, monkeypatch, capsys):
    """region_findings.main with one fault: the steps that need the corpus are put aside."""
    later = EXTENSION.replace("1998", "2008")
    monkeypatch.setattr(RF, "comma_text", lambda f: later)
    monkeypatch.setattr(RF.region_refs, "setup", lambda: None)
    monkeypatch.setattr(RF.region_refs, "REG", {"acts": index})
    for step, gives in (("note_regions", {}), ("note_dates", {}), ("own_clauses", set()), ("state_redirects", 0)):
        monkeypatch.setattr(RF, step, lambda *a, gives=gives: gives)
    for module, name in ((RF, "REPEALS"), (RF.apart, "REPEALS"), (RF, "NOTE_REGION"), (RF.F, "REPEALER_HOOK"), (RF.purpose, "READ")):
        monkeypatch.setattr(module, name, {})  # set by main: put back after the test
    monkeypatch.setattr(EX, "READ", {})
    monkeypatch.setattr(RF.repealing_acts, "load", lambda: {})
    monkeypatch.setattr(RF.F, "run", lambda *a, **kw: print(RF.status_tier(fault(TRENTO), "fault")) or [])
    RF.main()
    assert EX.READ == EX.load() != {}
    out = capsys.readouterr().out.splitlines()
    assert out[-3:-1] == ["fault", "sentences that may have run their course and that nobody has read: 1 (data/region-expired-reviews.json)"]
    assert json.loads(out[-1])["sentence"] == later


def test_only_a_fault_moves_and_every_other_reason_to_set_it_apart_is_named_first(index, monkeypatch):
    assert RF.status_tier(fault(TRENTO), "cured") == "cured"
    # another comma of the citing law repeals the law named
    monkeypatch.setattr(RF, "OWN_BY_CITING", {TRENTO: [(TRENTO, "legge:1968-02-02;53", None, "art2", "art2-com1")]})
    assert RF.status_tier(fault(TRENTO), "fault") == "own repeal"
    monkeypatch.setattr(RF, "OWN_BY_CITING", {})
    monkeypatch.setattr(RF, "ORIGINAL", {TRENTO})
    assert RF.status_tier(fault(TRENTO), "fault") == "original text"
    monkeypatch.setattr(RF, "ORIGINAL", set())
    index[TRENTO].status = "unknown"
    assert RF.status_tier(fault(TRENTO), "fault") == "status not given"
    index[TRENTO].status = "live"
    monkeypatch.setattr(RF, "REPEALS", {"partial": {}, "conditional": {"legge:1968-02-02;53": {}}})
    assert RF.status_tier(fault(TRENTO), "fault") == "repeal in doubt"
    monkeypatch.setattr(RF, "REPEALS", {"partial": {}, "conditional": {}})
    monkeypatch.setattr(RF.spent, "spent", lambda *a: "spending comma")
    f = fault(TRENTO)
    assert RF.status_tier(f, "fault") == "spent" and "expired" not in f


# --- the readings on file ---

def readings() -> list:
    with open(EX.REVIEWS, encoding="utf-8") as fh:
        return json.load(fh)["sentences"]


def place(r: dict) -> tuple:
    return r["act"], r["article"], r["comma"]


def test_every_reading_on_file_is_of_a_sentence_that_the_rules_propose():
    rows = readings()
    assert len({(*place(r), r["sentence"]) for r in rows}) == len(rows) > 0
    for r in rows:
        assert r["verdict"] in EX.apart.EXPIRED_VERDICTS and r["sentence"] == EX.words(r["sentence"], ""), r
        assert ("title" in r) == (r["why"] in ("one-off", "past years")), r
        date = r["act"].split(":")[1][:10]
        assert (EX.proposed(r.get("title", ""), date, r["sentence"], 2026) or EX.sets_a_time(r["sentence"], 2026) and "until") == r["why"], r
        # why the rule outlives its term, or how it can be read; for a rule for a time also what shows that the time is over
        assert r["verdict"] == "ended" and r["why"] != "until" or r["note"], r


def test_the_readings_are_loaded_by_place_and_words(tmp_path):
    p = tmp_path / "read.json"
    p.write_text(json.dumps({"sentences": [{"act": TRENTO, "article": "Art. 1", "comma": "1.", "verdict": "ended", "sentence": EXTENSION}]}),
                 encoding="utf-8")
    assert EX.load(str(p)) == {(TRENTO, "Art. 1", "1.", EXTENSION): "ended"}


def test_the_tier_stands_where_a_sentence_was_read_as_ended_and_nowhere_else():
    at = collections.defaultdict(list)
    for r in readings():
        at[place(r)].append(r)
    with open(os.path.join(ROOT, "results", "regions", "findings.csv"), newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    apart = [r for r in rows if r["tier"] == "expired"]
    # a sentence that lasts stays a fault, or goes on to the reading that comes after this one
    asked = {(r["citing"], r["article"], r["comma"]) for r in rows if r["tier"] in ("fault", "named on purpose")}
    assert [r for r in readings() if r["verdict"] != "ended" and place(r) not in asked] == []  # nobody asks for it any more
    assert {(r["citing"], r["article"], r["comma"]) for r in apart} == {p for p, there in at.items() if any(
        r["verdict"] == "ended" for r in there)}
    for row in apart:  # commi without a number are one place: the sentence is the one that shares most words with the row
        there = at[row["citing"], row["article"], row["comma"]]
        if len({r["verdict"] for r in there}) > 1:
            assert max(there, key=lambda r: difflib.SequenceMatcher(None, row["context"], r["sentence"], autojunk=False)
                       .find_longest_match(0, len(row["context"]), 0, len(r["sentence"])).size)["verdict"] == "ended", row["key"]


# --- where the tier is told ---

def test_the_report_and_the_front_page_name_the_same_tiers_in_the_same_order():
    tiers = [t for t, _ in REP.APART]
    assert "expired" in tiers and tiers == readme.TIERS
    assert all(set(names) == set(tiers) for names in readme.TIER_NAME.values())
    assert "data/region-expired-reviews.json" in dict(REP.APART)["expired"]


def test_the_documentation_counts_the_readings():
    with open(os.path.join(ROOT, "docs", "regions.md"), encoding="utf-8") as fh:
        text = " ".join(fh.read().split())
    count = collections.Counter(r["verdict"] for r in readings() if r["why"] != "until")
    assert f"read each of the {sum(count.values()):,} sentences" in text
    assert (f"{count['ended']} have nothing left to do, {count['lasts']} order something that holds after the term or name a "
            f"class of cases, and {count['either way']} can be read in both ways") in text
    staff = sum(r["why"] == "past years" and r["verdict"] == "ended" for r in readings())
    assert f"For a staff agreement ({staff} of the {count['ended']}) the years in the title of the law decide" in text
    trento = sum(r["why"] == "past years" and r["verdict"] == "ended" and "trento" in r["act"] for r in readings())
    assert f"Trento, which has {trento} of the {staff}" in text  # d.lgs. 165/2001, art. 69, comma 1, does not decide there
    until = collections.Counter(r["verdict"] for r in readings() if r["why"] == "until")
    assert f"Of the {sum(until.values())} sentences that this rule proposes, {until['ended']} are over" in text
    assert f"{until['lasts']} are not" in text and f"For {until['either way']} nothing was found that shows it" in text


def test_every_tier_of_the_regional_findings_is_told_in_the_report():
    with open(os.path.join(ROOT, "results", "regions", "findings.csv"), newline="", encoding="utf-8") as fh:
        found = {r["tier"] for r in csv.DictReader(fh)}
    assert "expired" in found and found - {"fault"} <= {t for t, _ in REP.APART}


def test_the_report_and_the_front_page_say_that_the_tier_holds_rules_for_a_time():
    D = readme.load()
    X = readme.derived(D)
    assert "a rule for a time that is over" in dict(REP.APART)["expired"]
    for lang, said in (("en", "a rule for a time that is over"), ("it", "una norma temporanea il cui tempo è passato")):
        assert said in readme.TIER_NAME[lang]["expired"] and readme.page(D, X, lang).count(said) == 2, lang  # the table and the limits


def test_the_front_page_says_that_a_reading_decides_the_regional_tier():
    D = readme.load()
    X = readme.derived(D)
    for lang in ("en", "it"):
        assert "data/region-expired-reviews.json" in readme.page(D, X, lang), lang


def test_the_front_page_says_where_the_rules_that_have_run_their_course_are_counted():
    D = readme.load()
    X = readme.derived(D)
    where = "[docs/state.md](docs/state.md#which-faults-are-errors-to-fix)"  # the page has the number, the note under the headline has not
    with open(os.path.join(ROOT, "docs", "state.md"), encoding="utf-8") as fh:
        assert "89 of the 200 rows sit in a rule that has spent it" in " ".join(fh.read().split())
    assert f"The sample in {where} tells how many there are in state law; regional law has no such sample" in readme.page(D, X, "en")
    assert f"Il campione in {where} dice quante sono nelle leggi dello Stato; per le leggi regionali un campione simile non c'è" in readme.page(D, X, "it")
