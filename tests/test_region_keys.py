"""An act of a Region under its own day and number, where its source gives others."""
import datetime as dt
import gzip
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "regions"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import common  # noqa: E402
import cs_common  # noqa: E402
import harvest  # noqa: E402
import lombardia  # noqa: E402
import nordovest  # noqa: E402
import region_keys  # noqa: E402
import southcommon  # noqa: E402

SICILY = "legge.regionale.sicilia:2000-10-23;30"


def law(key=SICILY, **more):
    kind, rest = key.split(":")
    date, number = rest.split(";")
    return {"key": key, "issuer": "regione.sicilia", "kind": "legge.regionale", "date": date, "number": number,
            "title": "Norme sull'ordinamento degli enti locali", "pub": "2000-12-23", "version": date, "status": "",
            "parts": [{"name": "", "articles": [{"e": "art_1", "n": "Art. 1", "d": [1, 0, 0, 0], "h": "",
                                                 "c": [{"n": "1.", "e": "com_1", "t": "Testo.", "r": []}]}]}], **more}


def test_the_key_of_the_table_takes_the_place_of_the_key_of_the_source():
    a = region_keys.right_act(law())
    assert (a["key"], a["date"], a["number"]) == ("legge.regionale.sicilia:2000-12-23;30", "2000-12-23", "30")
    assert a["source_key"] == SICILY  # what the source says stays on record
    assert a["version"] == "2000-12-23"  # a text of the day of the law


def test_a_number_can_be_wrong_too():
    a = region_keys.right_act(law("legge.regionale.molise:1991-07-22;3"))
    assert (a["key"], a["date"], a["number"]) == ("legge.regionale.molise:1991-07-22;13", "1991-07-22", "13")


def test_the_day_of_a_later_version_stays():
    assert region_keys.right_act(law(version="2008-06-19"))["version"] == "2008-06-19"


def test_an_act_that_is_not_in_the_table_stays_as_it_is():
    a = law("legge.regionale.sicilia:2000-12-22;28")
    assert region_keys.right_act(a) == a


def test_a_text_of_another_act_is_not_taken():
    a = region_keys.right_act(law("legge.regionale.lazio:1982-02-26;22"))
    assert a["key"] == "legge.regionale.lazio:1982-02-26;22" and a["parts"] == [] and "22/1982" in a["text_missing"]


def test_two_copies_of_an_act_become_one():
    right = law("legge.regionale.sicilia:2000-12-23;30")
    assert region_keys.right_acts([law(), right]) == [right]
    assert region_keys.right_acts([right, law()]) == [right]
    # an entry of the list with no text takes the text that stood under the wrong key
    bare = {**right, "title": "Il titolo giusto", "parts": [{"name": "", "articles": []}], "source": "elenco"}
    one, = region_keys.right_acts([law(source="pagina"), bare])
    assert one["title"] == "Il titolo giusto" and one["parts"] == law()["parts"]
    assert (one["source"], one["source_key"]) == ("pagina", SICILY)


def test_two_pages_with_one_wrong_key_that_differ_in_status_both_stay():
    # l.r. Lazio 60/1982 has two pages under 10 January, and one of them says that it was repealed: region_index weighs them
    a, b = law(status="live"), law(status="repealed")
    assert [x["status"] for x in region_keys.right_acts([a, b])] == ["live", "repealed"]
    assert len(region_keys.right_acts([a, dict(a)])) == 1


def test_the_same_act_given_twice_is_one_and_its_two_halves_stay():
    a = law("legge.regionale.lazio:1999-08-06;14")
    assert region_keys.right_acts([a, dict(a)]) == [a]
    half = {**a, "parts": [{"name": "", "articles": [{"e": "art_2", "n": "Art. 2", "d": [2, 0, 0, 0], "h": "", "c": []}]}]}
    assert region_keys.right_acts([a, half]) == [a, half]


@pytest.mark.parametrize("write", [
    lambda d, a, mp: (mp.setattr(common, "MODEL", d), common.write_model("sicilia", a)),
    lambda d, a, mp: cs_common.write_model("sicilia", a, d),
    lambda d, a, mp: (mp.setattr(harvest, "MODEL", d), harvest.write_model("sicilia", a, also_shared=False)),
    lambda d, a, mp: nordovest.write_model("sicilia", a, d),
    lambda d, a, mp: (mp.setattr(southcommon, "SHARED", os.path.dirname(d)), southcommon.write_model("sicilia", a)),
], ids=["common", "cs_common", "harvest", "nordovest", "southcommon"])
def test_every_converter_writes_the_right_key(tmp_path, monkeypatch, write):
    write(str(tmp_path / "model"), [law(), law("legge.regionale.sicilia:2000-12-22;28")], monkeypatch)
    with gzip.open(tmp_path / "model" / "sicilia.jsonl.gz", "rt", encoding="utf-8") as f:
        keys = [json.loads(line)["key"] for line in f]
    assert sorted(keys) == ["legge.regionale.sicilia:2000-12-22;28", "legge.regionale.sicilia:2000-12-23;30"]


def test_the_rows_of_the_table():
    rows = region_keys.table()["acts"]
    right = {r["key"]: r["right"] for r in rows}
    assert len(right) == len(rows)  # an act once
    for r in rows + region_keys.table()["other_text"]:
        kind, rest = r["key"].split(":")
        assert dt.date.fromisoformat(rest.split(";")[0]) and r["why"], r
    for key, to in right.items():
        assert to != key and dt.date.fromisoformat(to.split(":")[1].split(";")[0]), key
        assert to.split(":")[0].split(".")[-1] == key.split(":")[0].split(".")[-1], key  # the same Region
        assert to not in right, key  # no act is put right twice


def test_which_day_the_other_laws_give():
    said = region_keys.days_cited("sicilia", [
        law("legge.regionale.sicilia:2001-01-01;1", title="Modifiche alla legge regionale 23 dicembre 2000, n. 30"),
        law("legge.regionale.sicilia:2001-01-02;2", title="Modifiche all'art. 1 della l.r. 23 dicembre 2000 n. 30 e alla l.r. 23/12/2000, n. 30"),
        law("legge.regionale.sicilia:2001-01-03;3", title="Modifiche alla legge regionale 23 ottobre 2000, n. 30"),
        law("legge.regionale.sicilia:2001-01-04;4", title="Attuazione della legge 23 novembre 2000, n. 30 e della legge provinciale 24 dicembre 2000, n. 30"),
        law(title="La legge regionale 23 ottobre 2000, n. 30")])
    # a law counts once however often it cites, a law does not count for itself, and the laws of the
    # State and of a Province have days of their own
    assert said["legge", "2000", "30"] == {"2000-12-23": 2, "2000-10-23": 1}


def test_a_province_is_cited_as_a_province():
    said = region_keys.days_cited("provincia.trento", [
        law("legge.provinciale.provincia.trento:2019-01-01;1", title="Modifiche alla legge provinciale 3 aprile 2018, n. 2, e alla legge regionale 3 maggio 2018, n. 2")])
    assert said["legge", "2018", "2"] == {"2018-04-03": 1}


def test_a_day_breaks_the_order_of_the_numbers():
    days = {28: "2000-12-22", 29: "2000-12-22", 30: "2000-10-23", 31: "2000-12-23", 32: "2000-12-23"}
    assert region_keys.out_of_order(days, 30, "2000-10-23") == 2
    assert region_keys.out_of_order(days, 30, "2000-12-23") == 0


def test_a_day_is_doubted_when_the_laws_that_cite_it_give_another():
    laws = [law("legge.regionale.sicilia:2000-12-22;28"), law("legge.regionale.sicilia:2000-12-22;29"), law(),
            law("legge.regionale.sicilia:2000-12-23;31")]
    laws += [law(f"legge.regionale.sicilia:2001-01-0{i};{i}", title="Modifiche alla legge regionale 23 dicembre 2000, n. 30") for i in (1, 2, 3)]
    found, = region_keys.doubtful("sicilia", laws, {})
    assert (found["key"], found["right"], found["cited"], found["cited_as_source"]) == (SICILY, "legge.regionale.sicilia:2000-12-23;30", 3, 0)
    assert (found["out_of_order"], found["out_of_order_then"]) == (2, 0)


def test_a_day_is_doubted_when_the_gazzetta_gives_another_to_the_same_title():
    gu = {("legge", "2000", "30"): [("2000-12-23", "001R0060", "Norme sull'ordinamento degli enti locali.")]}
    found, = region_keys.doubtful("sicilia", [law()], gu)
    assert (found["right"], found["gazzetta"]) == ("legge.regionale.sicilia:2000-12-23;30", "001R0060")
    # the law of another Region that has the same number that year is no witness
    other = {("legge", "2000", "30"): [("2000-12-20", "001R0099", "Promozione della cooperazione agricola.")]}
    assert region_keys.doubtful("sicilia", [law()], other) == []


def test_the_gazzetta_is_no_witness_for_a_law_read_from_it():
    page = "https://www.gazzettaufficiale.it/atto/regioni/caricaDettaglioAtto/originario?atto.dataPubblicazioneGazzetta=2001-01-01&atto.codiceRedazionale=001R0060"
    gu = {("legge", "2000", "30"): [("2000-10-23", "001R0060", "Norme sull'ordinamento degli enti locali.")]}
    citing = [law(f"legge.regionale.sicilia:2001-01-0{i};{i}", title="Modifiche alla legge regionale 23 dicembre 2000, n. 30") for i in (1, 2, 3)]
    assert region_keys.doubtful("sicilia", [law()] + citing, gu) == []  # the source and the Gazzetta agree
    found, = region_keys.doubtful("sicilia", [law(source=page)] + citing, gu)
    assert found["right"] == "legge.regionale.sicilia:2000-12-23;30"


def test_the_day_of_the_bulletin():
    citing = [law(f"legge.regionale.sicilia:2001-01-0{i};{i}", title="Modifiche alla legge regionale 23 dicembre 2000, n. 30") for i in (1, 2, 3)]
    # a law does not come after its bulletin ...
    assert region_keys.doubtful("sicilia", [law(pub="2000-11-15")] + citing, {}) == []
    # ... but a bulletin that comes before the day of the source too is itself a slip, and says nothing
    found, = region_keys.doubtful("sicilia", [law(pub="2000-02-23")] + citing, {})
    assert found["right"] == "legge.regionale.sicilia:2000-12-23;30"


def test_a_day_that_belongs_to_another_act_held_is_no_doubt():
    # two acts have the number, each with its day: the citations are of the other one
    other = law("legge.regionale.sicilia:2000-12-23;30", title="Norme sugli enti locali")
    citing = [law(f"legge.regionale.sicilia:2001-01-0{i};{i}", title="Modifiche alla legge regionale 23 dicembre 2000, n. 30") for i in (1, 2, 3)]
    assert region_keys.doubtful("sicilia", [law(), other] + citing, {}) == []
    assert region_keys.same_number([law(), other] + citing) == [[SICILY, "legge.regionale.sicilia:2000-12-23;30"]]


def test_a_year_is_doubted_when_the_same_day_and_number_are_cited_in_another():
    a = law("legge.regionale.valle.d.aosta:1988-01-30;6", pub="1998-02-10", title="Interventi volti ad agevolare la formazione di medici specialisti")
    citing = [law(f"legge.regionale.valle.d.aosta:200{i}-01-25;5", title="Modificazioni alla legge regionale 30 gennaio 1998, n. 6") for i in (0, 1)]
    found, = region_keys.doubtful("valle.d.aosta", [a] + citing, {})
    assert found["right"] == "legge.regionale.valle.d.aosta:1998-01-30;6"
    held = law("legge.regionale.valle.d.aosta:1998-01-30;6", title="Altro")
    assert region_keys.doubtful("valle.d.aosta", [a, held] + citing, {}) == []
    # nothing else speaks against 1988: the law of 1998 is another one, that is not held
    assert region_keys.doubtful("valle.d.aosta", [{**a, "pub": "1988-02-10"}] + citing, {}) == []


@pytest.mark.parametrize("issuer, act, region", [
    ("REGIONE SICILIANA", "LEGGE", "sicilia"), ("REGIONE EMILIA-ROMAGNA", "LEGGE REGIONALE", "emilia.romagna"),
    ("REGIONE VALLE D'AOSTA", "LEGGE REGIONALE", "valle.d.aosta"),
    ("REGIONE AUTONOMA FRIULI-VENEZIA GIULIA", "LEGGE REGIONALE", "friuli.venezia.giulia"),
    ("REGIONE TRENTINO-ALTO ADIGE (PROVINCIA DI TRENTO)", "LEGGE PROVINCIALE", "provincia.trento"),
    ("REGIONE TRENTINO-ALTO ADIGE (PROVINCIA DI TRENTO)", "LEGGE REGIONALE", "trentino.alto.adige"),
    ("PROVINCIA AUTONOMA DI BOLZANO", "LEGGE PROVINCIALE", "provincia.bolzano"), ("", "LEGGE REGIONALE", "")])
def test_whose_an_act_of_the_gazzetta_is(issuer, act, region):
    assert region_keys.region_named(issuer, act) == region


def test_lombardia_takes_the_day_of_the_citation():
    row = {"ids": "lr002025073100015", "estremi": "Legge Regionale 8 agosto 2025 n. 15", "tipo_doc": "legger",
           "data_legge": "31/07/2025", "numero_legge": "15", "data_BURL": "13/08/2025", "numero_BURL": "33",
           "titolo": "Valorizzazione", "link_testo_html": "", "link_testo_xml": "", "stato_legge": "vigente",
           "data_ultima_modifica": "15/08/2025"}
    a, = lombardia.convert_rows([row])
    assert (a["key"], a["date"], a["source_key"]) == ("legge.regionale.lombardia:2025-08-08;15", "2025-08-08",
                                                       "legge.regionale.lombardia:2025-07-31;15")
    # the catalogue has a second row for ten of them, with the right day: one law
    same, = lombardia.convert_rows([row, {**row, "data_legge": "08/08/2025"}])
    assert same["key"] == a["key"] and "source_key" not in same


def test_an_act_cannot_be_later_than_the_gazzetta_that_prints_it():
    page = "https://www.gazzettaufficiale.it/atto/regioni/caricaDettaglioAtto/originario?atto.dataPubblicazioneGazzetta="
    a = law("legge.regionale.liguria:2010-11-10;52", source=page + "2010-09-25&atto.codiceRedazionale=010R1040")
    b = law("legge.regionale.liguria:2009-11-10;52", source=page + "2010-09-25&atto.codiceRedazionale=010R1040")
    assert region_keys.printed_before([a, b, law()]) == [(a["key"], "2010-09-25")]
