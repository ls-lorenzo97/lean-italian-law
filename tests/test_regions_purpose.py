"""Regional references that name an old law on purpose (tools/regions/purpose.py): the day of the repeal or the words of
the sentence propose it, a reading of it decides, law by law (data/region-purpose-reviews.json)."""
import collections
import csv
import difflib
import gzip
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
import purpose as PU  # noqa: E402
import readme  # noqa: E402
import region_findings as RF  # noqa: E402
import region_report as REP  # noqa: E402
import region_verdicts as RV  # noqa: E402

TIER = "named on purpose"
# l.r. Marche 21/2011, art. 48, comma 3 ter: l.r. 25/1987 went in 1999
MARCHE, CRAFTS = "legge.regionale.marche:2011-11-14;21", "legge.regionale.marche:1987-06-06;25"
WORKS = ("Nel caso di trasformazioni ai sensi del comma 3 bis, le aziende non sono tenute ad alcun versamento degli oneri di "
         "urbanizzazione per le opere realizzate ai sensi della l.r. 3/2002 e della l.r. 25/1987.")
# l.r. Campania 7/2006, art. 3, comma 1: art. 27 of d.lgs. 228/2001 went in 2005, and the Region did not see it
CAMPANIA, FARMS = "legge.regionale.campania:2006-03-29;7", "decreto.legislativo:2001-05-18;228"
GROUPS = ("Gli apicoltori possono costituire organizzazioni di produttori apistici, riconosciute ai sensi del decreto legislativo "
          "18 maggio 2001, n. 228, articolo 27, come modificato dal decreto legislativo n. 99/04.")
# l.p. Trento 7/1986, art. 7, comma 1: art. 171 of l.p. 8/1963 went in 1998
TRENTO, STAFF = "legge.provinciale.provincia.trento:1986-03-10;7", "legge.provinciale.provincia.trento:1963-08-23;8"
SENSE = ("Il primo comma dell'articolo 171 della legge provinciale 23 agosto 1963, n. 8, come sostituito dall'articolo 1 della legge "
         "provinciale 18 novembre 1978, n. 46, ed il primo comma dell'articolo 197 della legge provinciale 29 aprile 1983, n. 12, "
         "vanno intesi nel senso che dal computo degli emolumenti ivi previsti rimangono escluse le mensilità aggiuntive.")
KEPT = ("Fino all'entrata in vigore delle norme regolamentari di cui al comma 1, continuano ad applicarsi le norme dei regolamenti "
        "regionali 22 dicembre 1999, n. 39, 27 ottobre 2003, n. 12 e 5 luglio 2006, n. 9, in quanto compatibili con il presente testo unico.")


# --- what proposes a sentence ---

def test_a_text_that_was_gone_on_the_day_of_the_citing_act_proposes_its_sentence():
    assert PU.proposed(WORKS, "2011-11-14", "1999-10-28") == "before"
    assert PU.proposed(GROUPS, "2006-03-29", "2006-03-29") == "before"  # the same day
    assert PU.proposed(WORKS, "1999-10-27", "1999-10-28") is None
    assert PU.proposed(WORKS, "2011-11-14", None) is None  # nobody knows from when


@pytest.mark.parametrize("sentence, why", [
    ("per le agevolazioni tariffarie concesse sino al 31 dicembre 1998 in base alle norme abrogate di cui all’articolo 8 della legge "
     "regionale 3 dicembre 1982, n. 52", "gone"),
    ("L'abrogazione di cui al comma 1 ha efficacia anche relativamente alle domande dei comuni", "gone"),
    ("costituito in base alla normativa previgente", "gone"),
    ("alle soppresse autorità d’ambito territoriale ottimale di cui agli articoli 148 e 201", "gone"),
    ("sono aboliti l'obbligo della visita veterinaria e l'obbligo del rilascio del certificato", "gone"),
    ("le norme non più in vigore", "gone"),
    ("nel testo vigente prima della legge regionale 5 marzo 1970, n. 5", "gone"),
    (KEPT, "kept"),
    ("L' articolo 3 della l.r. 9/2001 rimane in vigore per i beneficiari che non possono usufruire dello sconto", "kept"),
    (SENSE, "explained"),
    ("L'articolo 9, comma 3, della legge regionale 12 settembre 1994, n. 39 va interpretato nel senso che i posti vacanti", "explained"),
    ("devono intendersi trasferiti ai responsabili pro-tempore delle strutture", "explained"),
])
def test_words_of_a_repeal_of_a_law_that_goes_on_or_of_an_explanation_propose_it_too(sentence, why):
    # the text that it names may have gone after the citing act
    assert PU.proposed(sentence, "1986-03-10", "1998-12-09") == why
    assert PU.proposed(sentence, "1986-03-10", None) == why


def test_other_words_propose_nothing():
    assert PU.proposed(GROUPS, "2004-01-01", "2005-05-27") is None
    assert PU.proposed("La Giunta deroga ai limiti dell'articolo 5 e ne applica gli altri commi.", "2004-01-01", "2005-05-27") is None


# --- the reading decides, law by law ---

@pytest.fixture
def index(monkeypatch):
    acts = {k: types.SimpleNamespace(status="live", date=k.split(":")[1][:10], title="Norme", parts=[1]) for k in (MARCHE, CAMPANIA, TRENTO)}
    monkeypatch.setattr(RF.F.refs, "IX", {"acts": acts}, raising=False)
    monkeypatch.setattr(RF, "OWN_BY_CITING", {})
    monkeypatch.setattr(RF, "ORIGINAL", set())
    monkeypatch.setattr(RF, "NOW", 2026)
    monkeypatch.setattr(RF, "REPEALS", {"partial": {}, "conditional": {}})
    monkeypatch.setattr(RF, "comma_text", lambda f: {MARCHE: WORKS, CAMPANIA: GROUPS, TRENTO: SENSE}[f["citing"]])
    monkeypatch.setattr(RF.expired, "READ", {})
    monkeypatch.setattr(RF.expired, "UNREAD", {})
    monkeypatch.setattr(PU, "READ", {(MARCHE, "Art. 1", "1.", WORKS): {CRAFTS: "past"}, (CAMPANIA, "Art. 1", "1.", GROUPS): {FARMS: "fault"},
                                     (TRENTO, "Art. 1", "1.", SENSE): {STAFF: "explained"}})
    monkeypatch.setattr(PU, "UNREAD", {})
    return acts


def fault(citing: str, **kw) -> dict:
    target, day = {MARCHE: (CRAFTS, "1999-10-28"), CAMPANIA: (FARMS, "2005-05-27"), TRENTO: (STAFF, "1998-12-09")}[citing]
    return {"citing": citing, "article": "Art. 1", "comma": "1.", "art_e": "art1", "comma_e": "art1-com1", "target": target, "d": None,
            "target_comma": None, "result": "act-repealed", "detail": "", "context": "", "repealer": None, "repeal_date": day, **kw}


def test_a_fault_that_was_read_as_named_on_purpose_is_reported_apart_with_the_reading(index):
    f = fault(MARCHE)
    assert RF.status_tier(f, "fault") == TIER and f["purpose"] == "past"
    f = fault(TRENTO)
    assert RF.status_tier(f, "fault") == TIER and f["purpose"] == "explained"
    assert PU.UNREAD == {}


@pytest.mark.parametrize("verdict", ["past", "gone", "kept", "explained"])
def test_each_way_of_naming_it_on_purpose_sets_it_apart(index, monkeypatch, verdict):
    monkeypatch.setitem(PU.READ, (MARCHE, "Art. 1", "1.", WORKS), {CRAFTS: verdict})
    f = fault(MARCHE)
    assert RF.status_tier(f, "fault") == TIER and f["purpose"] == verdict


def test_a_dead_law_named_as_if_it_were_law_stays_a_fault(index):
    f = fault(CAMPANIA)
    assert RF.status_tier(f, "fault") == "fault" and "purpose" not in f
    assert PU.UNREAD == {}


@pytest.mark.parametrize("verdict, by_words_alone", [("past", False), ("kept", False), ("gone", True), ("explained", True)])
def test_what_was_done_under_a_law_or_goes_on_under_it_counts_only_where_the_law_was_gone_by_then(index, monkeypatch, verdict, by_words_alone):
    # a day corrected later: the law still stood when these words were written, so they name a law in force
    monkeypatch.setitem(PU.READ, (MARCHE, "Art. 1", "1.", KEPT), {CRAFTS: verdict})
    monkeypatch.setattr(RF, "comma_text", lambda f: KEPT)  # words that propose the sentence whatever the day
    assert RF.status_tier(fault(MARCHE, repeal_date="2011-11-14"), "fault") == TIER
    for day in ("2011-11-15", None):
        f = fault(MARCHE, repeal_date=day)
        assert RF.status_tier(f, "fault") == (TIER if by_words_alone else "fault"), day
        assert ("purpose" in f) == by_words_alone
    assert PU.UNREAD == {}


def test_a_sentence_nobody_has_read_stays_a_fault_and_is_put_on_the_list_to_read(index, monkeypatch):
    later = WORKS.replace("25/1987", "25/1987 e successive modificazioni")  # the reading was made on other words
    monkeypatch.setattr(RF, "comma_text", lambda f: later)
    f = fault(MARCHE)
    assert RF.status_tier(f, "fault") == "fault" and "purpose" not in f
    assert PU.UNREAD == {(MARCHE, "Art. 1", "1.", later): {"act": MARCHE, "article": "Art. 1", "comma": "1.", "laws": {CRAFTS: ""},
                                                            "sentence": later}}
    # nothing proposes it where the law went later and the words say nothing
    monkeypatch.setattr(PU, "UNREAD", {})
    assert RF.status_tier(fault(MARCHE, repeal_date="2012-01-01"), "fault") == "fault" and PU.UNREAD == {}


def test_a_reading_holds_for_the_law_it_was_made_on(index):
    other = "legge.regionale.marche:2002-04-11;3"
    f = fault(MARCHE, target=other)
    assert RF.status_tier(f, "fault") == "fault"
    assert [r["laws"] for r in PU.UNREAD.values()] == [{other: ""}]  # the law that was read is not asked for again


def test_two_laws_of_one_sentence_are_read_together(index, monkeypatch):
    monkeypatch.setattr(PU, "READ", {})
    other = "legge.regionale.marche:2002-04-11;3"
    RF.status_tier(fault(MARCHE), "fault")
    RF.status_tier(fault(MARCHE, target=other), "fault")
    assert [r["laws"] for r in PU.UNREAD.values()] == [{CRAFTS: "", other: ""}]


@pytest.mark.parametrize("elsewhere", [{"article": "Art. 2"}, {"comma": "2."}])
def test_a_reading_holds_for_its_place_alone(index, elsewhere):
    f = fault(MARCHE, **elsewhere)
    assert RF.status_tier(f, "fault") == "fault"
    assert [(r["act"], r["article"], r["comma"]) for r in PU.UNREAD.values()] == [(MARCHE, f["article"], f["comma"])]


def test_the_sentences_to_read_come_out_ready_for_the_file(index, monkeypatch):
    monkeypatch.setattr(PU, "READ", {})
    RF.status_tier(fault(TRENTO), "fault")
    RF.status_tier(fault(CAMPANIA), "fault")
    assert [json.loads(line) for line in PU.to_read()] == [
        {"act": TRENTO, "article": "Art. 1", "comma": "1.", "laws": {STAFF: ""}, "sentence": SENSE},
        {"act": CAMPANIA, "article": "Art. 1", "comma": "1.", "laws": {FARMS: ""}, "sentence": GROUPS}]


@pytest.mark.parametrize("verdict", ["Past", "fualt", "", None])
def test_a_verdict_that_is_none_of_the_five_is_refused(tmp_path, verdict):
    """An unknown word would count as a way of naming the law on purpose, and a line that the run printed still has its verdict open."""
    file = tmp_path / "readings.json"
    file.write_text(json.dumps({"sentences": [{"act": MARCHE, "article": "Art. 1", "comma": "1.", "laws": {CRAFTS: verdict}, "sentence": WORKS}]}))
    with pytest.raises(ValueError, match="Art. 1"):
        PU.load(str(file))


def test_the_run_loads_the_readings_on_file_and_prints_what_nobody_has_read(index, monkeypatch, capsys):
    """region_findings.main with one fault: the steps that need the corpus are put aside."""
    later = WORKS.replace("25/1987", "25/1987 e successive modificazioni")
    monkeypatch.setattr(RF, "comma_text", lambda f: later)
    monkeypatch.setattr(RF.region_refs, "setup", lambda: None)
    monkeypatch.setattr(RF.region_refs, "REG", {"acts": index})
    for step, gives in (("note_regions", {}), ("note_dates", {}), ("own_clauses", set()), ("state_redirects", 0)):
        monkeypatch.setattr(RF, step, lambda *a, gives=gives: gives)
    for module, name in ((RF, "REPEALS"), (RF.apart, "REPEALS"), (RF, "NOTE_REGION"), (RF.F, "REPEALER_HOOK"), (PU, "READ")):
        monkeypatch.setattr(module, name, {})  # set by main: put back after the test
    monkeypatch.setattr(RF.repealing_acts, "load", lambda: {})
    monkeypatch.setattr(RF.F, "run", lambda *a, **kw: print(RF.status_tier(fault(MARCHE), "fault")) or [])
    RF.main()
    assert PU.READ == PU.load() != {}
    out = capsys.readouterr().out.splitlines()
    assert out[-3:-1] == ["fault", "sentences that may name an old law on purpose and that nobody has read: 1 (data/region-purpose-reviews.json)"]
    assert json.loads(out[-1])["sentence"] == later


def test_only_a_fault_on_a_repealed_text_moves_and_every_other_reason_is_named_first(index, monkeypatch):
    assert RF.status_tier(fault(MARCHE), "cured") == "cured"
    assert RF.status_tier(fault(MARCHE, result="act-lapsed"), "fault") == "fault"
    monkeypatch.setattr(RF, "OWN_BY_CITING", {MARCHE: [(MARCHE, CRAFTS, None, "art2", "art2-com1")]})
    assert RF.status_tier(fault(MARCHE), "fault") == "own repeal"
    monkeypatch.setattr(RF, "OWN_BY_CITING", {})
    monkeypatch.setattr(RF, "REPEALS", {"partial": {}, "conditional": {CRAFTS: {}}})
    assert RF.status_tier(fault(MARCHE), "fault") == "repeal in doubt"
    monkeypatch.setattr(RF, "REPEALS", {"partial": {}, "conditional": {}})
    monkeypatch.setattr(RF.expired, "ended", lambda *a: "deadline")
    f = fault(MARCHE)
    assert RF.status_tier(f, "fault") == "expired" and "purpose" not in f


def test_the_tier_is_decided_when_the_act_and_the_day_of_the_repeal_are_known(tmp_path):
    act = lambda key: types.SimpleNamespace(date=key.split(":")[1][:10], status="live", title="", note="")  # noqa: E731
    by = "legge:1998-06-08;13"
    ix = {"acts": {k: act(k) for k in ("legge:2003-01-02;1", "legge:1980-05-05;9", by)}, "by_dn": {}, "by_kyn": {("legge", "1998", "13"): [by]}}
    f = {"key": "a", "citing": "legge:2003-01-02;1", "part": 0, "article": "Art. 4.", "comma": "1.", "target": "legge:1980-05-05;9",
         "target_part": 0, "d": None, "target_comma": None, "result": "act-repealed", "detail": "LEGGE ABROGATA DALLA L. 8 GIUGNO 1998, N. 13",
         "historical": None, "inserted": False}
    with gzip.open(tmp_path / "w.findings.jsonl.gz", "wt", encoding="utf-8") as o:
        o.write(json.dumps(f) + "\n")
    seen = []
    rows = RF.F.run(ix, str(tmp_path), str(tmp_path), {}, "S", tier_hook=lambda f, tier: seen.append(dict(f)) or "apart")
    assert [(s["repealer"], s["repeal_date"], s["timing"], s["citing_date"]) for s in seen] == [(by, "1998-06-08", "", "2003-01-02")]
    assert [r["tier"] for r in rows] == ["apart"]


# --- the readings on file ---

def readings() -> list:
    with open(PU.REVIEWS, encoding="utf-8") as fh:
        return json.load(fh)["sentences"]


def place(r: dict) -> tuple:
    return r["act"], r["article"], r["comma"]


def test_every_reading_on_file_judges_each_law_and_says_why_words_of_a_repeal_leave_a_fault():
    rows = readings()
    assert len({(*place(r), r["sentence"]) for r in rows}) == len(rows) > 0
    for r in rows:
        assert set(r) - {"note"} == {"act", "article", "comma", "laws", "sentence"}, r
        assert r["laws"] and set(r["laws"].values()) <= set(PU.VERDICTS), r
        assert r["sentence"] == PU.expired.words(r["sentence"], ""), r
        if "fault" in r["laws"].values() and PU.proposed(r["sentence"], "", None):  # by its words alone
            assert r["note"], r


def test_the_tier_stands_where_a_law_was_read_as_named_on_purpose_and_nowhere_else():
    read = collections.defaultdict(list)
    for r in readings():
        for law, verdict in r["laws"].items():
            read[(*place(r), law)].append((r["sentence"], verdict))
    with open(EX.REVIEWS, encoding="utf-8") as fh:  # a rule for a time is asked after this tier: its rows were faults here, and proposed
        later = {place(r) for r in json.load(fh)["sentences"] if r["why"] == "until"}
    found = collections.defaultdict(list)
    with open(os.path.join(ROOT, "results", "regions", "findings.csv"), newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            asked = row["tier"] in ("fault", TIER) or row["tier"] == "expired" and (row["citing"], row["article"], row["comma"]) in later
            if asked and row["result"] in PU.REPEALED:
                found[row["citing"], row["article"], row["comma"], row["target"]].append(row)
    assert [k for k in read if k not in found] == []  # nobody asks for it any more
    for k, rows in found.items():
        for row in rows:
            if k not in read:
                assert row["tier"] != TIER, row["key"]
                continue
            # a comma has several sentences, and commi without a number are one place: the sentence is the one that shares most words with the row
            sentence, verdict = max(read[k], key=lambda r: difflib.SequenceMatcher(None, row["context"], r[0], autojunk=False)
                                    .find_longest_match(0, len(row["context"]), 0, len(r[0])).size)
            gone = bool(row["repeal_date"]) and row["repeal_date"] <= k[0].split(":")[1][:10]
            if row["tier"] == TIER:
                assert verdict != "fault" and (gone or verdict not in PU.BY_THE_DAY), row["key"]
            elif gone:  # every sentence of the place that names the law was proposed, and read
                assert verdict == "fault", row["key"]


# --- where the tier is told ---

def test_the_report_and_the_front_page_name_the_tier_and_where_its_readings_are():
    tiers = [t for t, _ in REP.APART]
    assert TIER in tiers and tiers == readme.TIERS
    assert all(set(names) == set(tiers) for names in readme.TIER_NAME.values())
    assert "data/region-purpose-reviews.json" in dict(REP.APART)[TIER]
    D = readme.load()
    X = readme.derived(D)
    for lang in ("en", "it"):
        assert "data/region-purpose-reviews.json" in readme.page(D, X, lang), lang


def test_the_sample_says_what_confirmed_means_for_the_tier():
    assert "named-on-purpose row is confirmed when" in RV.METHOD
    with open(os.path.join(ROOT, "results", "regions", "verdicts.json"), encoding="utf-8") as fh:
        assert any(c.startswith(f"{TIER}:") and c.split(":")[1] in PU.REPEALED for c in json.load(fh)["categories"])


def test_the_documentation_counts_the_readings():
    rows = readings()
    count = collections.Counter(v for r in rows for v in r["laws"].values())
    with open(os.path.join(ROOT, "docs", "regions.md"), encoding="utf-8") as fh:
        text = " ".join(fh.read().split())
    assert f"read each of the {len(rows)} sentences that they propose, law by law" in text
    assert (f"Of the {sum(count.values())} laws in them, {count['past']} are named for what was done under them, {count['gone']} as gone, "
            f"{count['kept']} to keep them in force and {count['explained']} to explain them; {count['fault']} are named as if they were law") in text
