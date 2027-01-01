"""The day on which a regional act came into force (tools/regions/in_force.py): what it repeals is repealed from that day, not from its date."""
import gzip
import json
import os
import re
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for folder in ("regions", "state", ""):
    sys.path.insert(0, os.path.join(ROOT, "tools", folder))

import in_force  # noqa: E402
import region_index as RI  # noqa: E402

LAW, REGULATION = "legge.regionale.", "regolamento.regionale."
LAST = "All’onere si provvede con lo stanziamento del bilancio."  # a last comma that says nothing of it
LOADED = in_force.READ


@pytest.fixture(autouse=True)
def nothing_read_by_hand(monkeypatch):
    """The acts of these tests are true ones, and some have a reading."""
    monkeypatch.setattr(in_force, "READ", {})


def act(key: str, *texts, pub="", note="", files=(), heading="") -> dict:
    """An act as the model has it, one article to a text. heading: of its last article."""
    arts = [{"n": f"Art. {i}", "h": heading if i == len(texts) else "", "c": [{"n": "1.", "t": t}]} for i, t in enumerate(texts, 1)]
    return {"key": key, "date": key.split(":")[1].split(";")[0], "pub": pub, "status_note": note, "files": [{"name": n} for n in files],
            "parts": [{"name": "", "articles": arts}]}


@pytest.mark.parametrize("key, pub, words, day", [
    ("lazio:2001-09-06;24", "2001-09-10", "La presente legge è dichiarata urgente ai sensi dell’articolo 127 della Costituzione e dell’articolo 31 dello Statuto "
     "regionale ed entra in vigore il giorno successivo a quello della sua pubblicazione sul Bollettino Ufficiale della Regione Lazio.", "2001-09-11"),
    ("sardegna:1980-01-25;2", "1980-01-30", "[La presente legge entra in vigore nel giorno della sua pubblicazione.]", "1980-01-30"),
    ("campania:2007-02-27;3", "2007-03-19", "La presente legge è pubblicata nel bollettino ufficiale della regione Campania ed entra in vigore centottanta giorni "
     "dopo la sua pubblicazione.", "2007-09-15"),
    ("toscana:2007-07-13;38", "2007-07-18", "La presente legge entra in vigore il sessantesimo giorno dalla data di pubblicazione sul Bollettino ufficiale della "
     "Regione Toscana.", "2007-09-16"),
    ("piemonte:2024-04-09;17", "2024-04-11", "La presente legge, ai sensi dell' articolo 47 dello Statuto , entra in vigore novanta giorni dalla sua pubblicazione "
     "sul Bollettino ufficiale della Regione Piemonte.", "2024-07-10"),
    ("basilicata:2014-11-12;34", "2014-11-16", "La presente legge è pubblicata sul Bollettino ufficiale della Regione Basilicata ed entra in vigore il 15° giorno "
     "successivo alla sua pubblicazione.", "2014-12-01"),
    ("calabria:2011-04-06;11", "2011-04-13", "La presente legge entra in vigore dopo 45 giorni dalla sua pubblicazione sul Bollettino ufficiale della Regione "
     "Calabria.", "2011-05-28"),
    ("liguria:2016-12-27;33", "2016-12-30", "La presente legge regionale è dichiarata urgente ed entra in vigore il 1° gennaio 2017.", "2017-01-01"),
    ("puglia:2020-12-30;35", "", "La presente legge entra in vigore il 1° gennaio 2021 a eccezione delle disposizioni di cui agli articoli 12,16 e 48 che entrano "
     "in vigore dalla data di pubblicazione sul Bollettino ufficiale della Regione Puglia.", "2021-01-01"),
    ("piemonte:2012-12-27;16", "2012-12-27", "Le disposizioni della presente legge entrano in vigore il 1 gennaio 2013, fermo restando quanto disposto "
     "dall'articolo 12 e salvo quanto previsto dai commi 2 e 3.", "2013-01-01"),
    ("veneto:2026-05-05;6", "2026-05-08", "La presente legge entra in vigore in data 1° novembre 2026.", "2026-11-01"),
    ("piemonte:2010-10-12;22", "2010-10-21", "La presente legge entra in vigore il 1. febbraio 2011.", "2011-02-01"),
    ("piemonte:1995-01-18;8", "1995-01-25", "La legge è dichiarata urgente ai sensi dell' articolo 127 della Costituzione e dell' articolo 45 dello Statuto ed "
     "entra in vigore il giorno della sua pubblicazione sul Bollettino Ufficiale della Regione Piemonte (B.U.R.).", "1995-01-25"),
    ("campania:2005-12-05;21", "2005-12-13", "La presente legge è dichiarata urgente a norma degli articoli 43 e 45 dello Statuto vigente ed entra invigore il "
     "giorno successivo alla sua pubblicazione nel Bollettino Ufficiale della Regione Campania.", "2005-12-14"),
    ("campania:2017-03-31;10", "2017-03-31", "La presenta legge entra in vigore il giorno successivo alla sua pubblicazione sul Bollettino Ufficiale della "
     "Regione Campania.", "2017-04-01"),
    ("abruzzo:2004-08-11;25", "2004-08-27", "La presente legge entra in vigore il giorno succesivo a quello della sua pubblicazione nel Bollettino ufficiale "
     "della Regione Abruzzo.", "2004-08-28")])
def test_what_an_act_says_of_its_own_entry_into_force(key, pub, words, day):
    assert in_force.day(act(LAW + key, "Sono abrogate le norme incompatibili.", words, pub=pub)) == day


@pytest.mark.parametrize("key, pub, words, day", [
    ("legge.regionale.abruzzo:1997-04-22;38", "1997-05-20", "La presente legge e' dichiarata urgente. Essa entra in vigore il giorno successivo alla sua pubblicazione sul "
     "Bollettino ufficiale della Regione Abruzzo.", "1997-05-21"),
    ("legge.regionale.calabria:1994-12-22;29", "1994-12-27", "Le presente legge è dichiarata urgente ed entra in vigore nel giorno successivo alla sua pubblicazione nel "
     "Bollettino Ufficiale della Regione.", "1994-12-28"),
    # the accent is lost, or an apostrophe stands for it
    ("legge.regionale.puglia:1973-01-29;1", "1973-01-31", "[La presente legge e dichiarata urgente ai sensi dell art. 127 della Costituzione e dell art . 60 dello "
     "Statuto regionale ed entrera in vigore il giorno della sua pubblicazione nel Bollettino Ufficiale della Regione.]", "1973-01-31"),
    ("legge.provinciale.provincia.bolzano:1988-11-14;45", "1988-11-29", "La presente legge e' dichiarata urgente ai sensi dell'art. 55 dello statuto speciale per la "
     "regione Trentino-Alto Adige ed entrera' in vigore il giorno successivo a quello della sua pubblicazione nel Bollettino ufficiale della Regione.", "1988-11-30"),
    # urgent, and no day: it does not wait for the fifteenth
    ("legge.regionale.puglia:1973-12-20;27", "1973-12-21", "La presente legge è dichiarata urgente ai sensi e per gli effetti del combinato disposto degli articoli 127, "
     "secondo comma, della Costituzione e 60 dello statuto.", "1973-12-21"),
    # a word is missing or misspelt
    ("legge.regionale.toscana:2013-06-18;31", "2013-06-26", "La presente legge entra il vigore il giorno successivo alla data di pubblicazione sul Bollettino ufficiale della "
     "Regione Toscana.", "2013-06-27"),
    ("legge.regionale.piemonte:1995-10-24;75", "1995-10-31", "La legge regionale è dichiarata urgente ai sensi dell' articolo 127 della Costituzione e dell' articolo 45 dello "
     "Statuto ed entra in vigore il giorno della sua pubblicazione sul Bollettino Ufficiale della Regione (BUR).", "1995-10-31"),
    ("legge.regionale.sardegna:2013-04-10;8", "2013-04-18", "La presente entra in vigore il giorno della sua pubblicazione nel Bollettino ufficiale della Regione autonoma della "
     "Sardegna (BURAS).", "2013-04-18"),
    ("legge.regionale.liguria:2001-09-03;28", "2001-09-05", "La presente regionale è dichiarata urgente ed entra in vigore il giorno successivo a quello della sua pubblicazione "
     "nel Bollettino Ufficiale della Regione.", "2001-09-06"),
    ("regolamento.regionale.puglia:2006-11-28;20", "2006-12-01", "Le disposizioni recate dal presente regolamento entrano in vigore il trentesimo giorno successivo "
     "alla loro pubblicazione sul Bollettino Ufficiale della Regione Puglia.", "2006-12-31"),
    ("regolamento.regionale.marche:1989-05-26;22", "1989-06-05", "II presente regolamento entra in vigore il sessantesimo giorno dalla sua pubblicazione nel Bollettino "
     "Ufficiale della Regione Marche.", "1989-08-04")])
def test_other_ways_to_say_it(key, pub, words, day):
    assert in_force.day(act(key, "Sono abrogate le norme incompatibili.", words, pub=pub)) == day


@pytest.mark.parametrize("key, pub, closing, day", [
    ("puglia:1999-12-13;32", "1999-12-14", "La presente legge e dichiarata urgente ai sensi e per gli effetti del combinato disposto degli artt. 127 della Costituzione "
     "e 60 dello Statuto ed entrera in vigore il giorno stesso della sua pubblicazione.", "1999-12-14"),
    ("umbria:2017-07-10;8", "2017-07-12", "La presente legge è dichiarata urgente ai sensi dell' articolo 38, comma 1 dello Statuto regionale ed entra in vigore il "
     "giorno successivo a quello della sua pubblicazione.", "2017-07-13"),
    ("umbria:1998-12-02;44", "1998-12-11", "La presente legge entra in vigore il 1° gennaio 1999.", "1999-01-01")])
def test_the_formula_after_the_last_article_counts_too(key, pub, closing, day):
    assert in_force.day({**act(LAW + key, "Primo.", "Secondo.", pub=pub), "closing": [closing]}) == day


def test_an_article_goes_before_the_formula():
    """L.r. Puglia 55/2019, art. 9: the site closes every law with the same words."""
    budget = act(LAW + "puglia:2019-12-30;55", "La presente legge regionale, salvo quanto diversamente disposto, entra in vigore il 1° gennaio 2020.", pub="2019-12-30")
    assert in_force.day({**budget, "closing": ["La presente legge è dichiarata urgente ed entrerà in vigore il giorno stesso della sua pubblicazione."]}) == "2020-01-01"


@pytest.mark.parametrize("key, pub, given, words, day", [
    ("umbria:1972-03-08;1", "1972-03-10", "1972-03-25", "", "1972-03-25"),
    ("umbria:1997-02-19;5", "1997-02-26", "1997-03-28", "", "1997-03-28"),
    # a slip: fifteen days before the publication; the year of the act's repeal; two years later
    ("umbria:2004-11-16;22", "2004-11-24", "2004-11-09", "", "2004-12-09"),
    ("umbria:2012-06-26;9", "2012-06-29", "2013-07-14", "", "2012-07-14"),
    # what the act says goes first
    ("umbria:1980-10-28;66", "1980-10-29", "1982-12-30", "La presente legge è dichiarata urgente ed entra in vigore il giorno successivo a quello della sua pubblicazione.", "1980-10-30")])
def test_the_day_that_the_source_gives(key, pub, given, words, day):
    """In the files of Umbria a field of its own, "entratainvigore"."""
    assert in_force.day({**act(LAW + key, "Primo.", words or "Secondo.", pub=pub), "in_force": given}) == day


def test_a_regulation_may_call_itself_the_regulation():
    words = "Il presente Regolamento è pubblicato sul Bollettino Ufficiale della Regione Campania ed entra in vigore il giorno 1° (primo) gennaio 2018."
    assert in_force.day(act(REGULATION + "campania:2017-09-28;3", words, pub="2017-10-02")) == "2018-01-01"
    words = "Il regolamento entra in vigore il giorno successivo alla sua pubblicazione nel Bollettino Ufficiale della Regione Umbria."
    assert in_force.day(act(REGULATION + "umbria:2024-05-27;6", words, pub="2024-05-29")) == "2024-05-30"
    # l.r. Lazio 13/2016, art. 17, speaks of a regulation to come
    words = "Il regolamento entra in vigore il giorno successivo a quello della pubblicazione."
    assert in_force.day(act(LAW + "lazio:2016-10-28;13", words, pub="2016-11-02")) == "2016-11-17"


def test_an_act_that_says_nothing_comes_into_force_on_the_fifteenth_day_after_its_publication():
    words = "Dall’articolo 171 non derivano entrate aggiuntive rispetto alla legislazione previgente all’entrata in vigore della presente legge."
    assert in_force.day(act(LAW + "toscana:2014-11-10;65", words, pub="2014-11-12")) == "2014-11-27"


@pytest.mark.parametrize("key, pub, texts, day", [
    # the words that l.r. Calabria 52/2009 puts into another law, and those that l.r. Calabria 35/2009 had before
    ("calabria:2009-12-28;52", "2009-12-29", ["Dopo l'articolo 4 della legge regionale 19 ottobre 2009, n. 31, è aggiunto il seguente articolo: «Art. 5 (Entrata in "
     "vigore) La presente legge entra in vigore il giorno successivo a quello della sua pubblicazione nel Bollettino Ufficiale della Regione»."], "2010-01-13"),
    ("calabria:2009-10-19;35", "2009-10-26", ["La presente legge entra in vigore il 1° luglio 2012. (Il comma precedentemente così recitava: « La presente legge "
     "entra in vigore il novantesimo giorno successivo a quello della sua pubblicazione nel Bollettino Ufficiale della Regione»)."], "2012-07-01"),
    # the statute that a law approves may have a day of its own (l.r. Sardegna 17/1982; the thirty days are made up)
    ("sardegna:1982-08-27;17", "1982-09-03", ["La presente legge entra in vigore nel giorno della sua pubblicazione.",
     "Il presente Statuto entra in vigore decorsi trenta giorni dalla data di pubblicazione nel Bollettino Ufficiale della Regione Sarda."], "1982-09-03"),
    ("liguria:1997-09-04;36", "1997-09-17", ["Il provvedimento regionale di cui al comma 9 è, altresì, pubblicato, a cura della Regione, nel BURL, nonché inserito "
     "nel relativo sito informatico regionale ed entra in vigore dalla data dell’ultima di tali pubblicazioni."], "1997-10-02"),
    # some of its rules
    ("piemonte:2013-03-25;3", "2013-03-28", ["Le disposizioni della presente legge concernenti il PTCM entrano in vigore dalla individuazione dell'area e dalla "
     "istituzione dell'autorità della città metropolitana."], "2013-04-12"),
    ("piemonte:2001-12-19;10", "2002-01-02", ["I capi II, III e IV di questa legge entrano in vigore con l'entrata in vigore dei relativi regolamenti di esecuzione."],
     "2002-01-17")])  # l.p. Trento 10/2001, art. 26
def test_the_entry_into_force_of_something_else(key, pub, texts, day):
    assert in_force.day(act(LAW + key, *texts, LAST, pub=pub)) == day


@pytest.mark.parametrize("key, pub, text, heading", [
    ("sardegna:2013-07-26;16", "2013-08-01", "La presente legge entra in vigore alla data di entrata in vigore della legge regionale statutaria elettorale.",
     "Entrata in vigore"),
    ("liguria:2006-12-07;41", "2006-12-13", "(Omissis)", "(Dichiarazione d'urgenza)."),
    ("liguria:1995-08-08;40", "1995-08-30", "(Omissis). Allegato A. (Omissis). Allegato B . (Omissis). Allegato C. (Omissis).", "(Dichiarazione d'urgenza)."),
    ("lazio:1998-02-19;7", "1998-03-10", "", "Dichiarazione d’urgenza"),
    # the day of another law is not its own (made up)
    ("sardegna:2013-07-26;99", "2013-08-01", "La presente legge entra in vigore alla data di entrata in vigore della legge regionale 12 novembre 2013, n. 1.", ""),
    ("calabria:1984-08-08;18", "1984-08-17", "Le norme di cui alla presente legge entrano in vigore il primo giorno del mese successivo a quello della "
     "pubblicazione della presente legge.", "")])
def test_an_act_whose_own_words_are_not_held_or_not_read_counts_from_its_publication(key, pub, text, heading):
    assert in_force.day(act(LAW + key, "Sono abrogate le norme incompatibili.", text, pub=pub, heading=heading)) == pub


def test_an_act_without_a_text_at_the_source_counts_from_its_publication():
    assert in_force.day(act(LAW + "toscana:1971-11-18;1", pub="1971-11-19")) == "1971-11-19"


def test_an_act_is_not_in_force_before_its_publication():
    words = "La presente legge entra in vigore il 1° gennaio 1999."  # made up
    assert in_force.day(act(LAW + "lazio:1998-12-28;99", words, pub="1999-01-09")) == "1999-01-09"


@pytest.mark.parametrize("key, fields, day", [
    ("puglia:1993-12-15;25", {"note": "Pubblicata nel B.U.R. Puglia 27 dicembre 1993, n. 181."}, "1993-12-27"),
    ("puglia:2006-08-01;23", {"note": "Pubblicata nel B.U.R.Puglia n. 99 suppl. del 3 agosto 2006"}, "2006-08-03"),
    ("campania:1991-01-15;1", {"files": ["Testo come pubblicato nel Bollettino n. 4 del 28 gennaio 1991 PDF"]}, "1991-01-28"),
    ("campania:2002-03-28;3", {"files": ["Testo vigente PDF", "Testo come pubblicato sul Bollettino n. 19 dell'8 aprile 2002 PDF"]}, "2002-04-08"),
    ("campania:2004-12-22;16", {"files": ["Testo vigente PDF", "Testo storico come pubblicato sul supplemento al Bollettino n. 65 del 28 dicembre 2004 PDF"]},
     "2004-12-28"),
    ("puglia:2005-11-22;14", {"note": "Pubblicata nel B.U.R. Puglia n. 146 del 25/11/2005"}, "2005-11-25"),
    ("puglia:2006-04-03;7", {"note": "Pubblicata nel B.U.R. Puglia n. 44 suppl. del 6.4.2006 Vedi il Reg. reg. 25/2007"}, "2006-04-06"),
    ("puglia:2014-08-01;37", {"note": "Bollettino n° 109 - Volume 1 pubblicato il 08-08-2014"}, "2014-08-08"),
    ("toscana:1977-03-30;21", {"pub": "1977-04-8"}, "1977-04-08"),
    ("toscana:1974-05-27;24", {"pub": ".197-46-05"}, None),
    # a slip of the year: the day and the month stand
    ("toscana:2000-12-28;81", {"pub": "2000-01-05"}, "2001-01-05"),
    ("umbria:2023-10-16;13", {"pub": "2024-10-18"}, "2023-10-18"),
    ("puglia:1980-03-13;16", {"note": "Pubblicata nel B.U.R. Puglia 31 marzo 1981, n. 22, suppl. ord."}, "1980-03-31"),
    # before the act, or more than five months after it
    ("campania:2000-01-07;1", {"note": "pubblicata nel bollettino ufficiale n. 2 del 2 gennaio 2020"}, None),
    ("campania:2013-07-30;8", {"note": "Avvertenze: la presente legge, pubblicata nel bollettino ufficiale n. 2 del 10 gennaio 2014, è stata abrogata "
                                       "dall'articolo 159, comma 2, lettera i) della legge regionale 21 aprile 2020, n. 7"}, None),
    ("emilia.romagna:2017-07-18;16", {}, None)])
def test_the_day_of_publication(key, fields, day):
    assert in_force.published(act(LAW + key, **fields)) == day


@pytest.mark.parametrize("key, notes, day", [
    ("sardegna:1987-04-22;24", ["Pubblicata nel B.U. Sardegna 29 aprile 1987, n. 17.", "Vedi anche l'art. 26, comma 2, L.R. 11 maggio 2006, n. 4."], "1987-04-29"),
    ("basilicata:2001-08-16;29", ["Titolo così rettificato con avviso di rettifica pubblicato nel B.U. 1 settembre 2001, n. 57;"], None)])
def test_a_note_on_the_act_tells_its_publication_and_not_that_of_a_correction(key, notes, day):
    assert in_force.published({**act(LAW + key), "notes": notes}) == day


def test_a_source_may_give_its_files_by_their_address_alone():
    law = act(LAW + "trentino.alto.adige:1950-11-10;20", pub="1951-01-20")
    law["files"] = ["https://www.regione.taa.it/ocmultibinary/download/5498/211288/13/e1ed45fa0db9e5958be7518eab28f381.pdf/file/LR_1950_20_st.pdf"]
    assert in_force.published(law) == "1951-01-20"


def test_an_act_whose_publication_is_not_known_counts_as_published_on_its_date():
    """It was not published before."""
    words = "La presente legge entra in vigore il giorno successivo a quello della pubblicazione sul Bollettino Ufficiale Telematico della Regione."
    assert in_force.day(act(LAW + "emilia.romagna:2011-12-23;24", words)) == "2011-12-24"
    assert in_force.day(act(LAW + "emilia.romagna:2013-12-20;27", LAST)) == "2014-01-04"  # published on its date indeed (Bollettino ufficiale n. 382)
    assert in_force.day(act(LAW + "emilia.romagna:2000-03-24;20")) == "2000-03-24"  # no text held


def test_an_article_left_out_on_the_entry_into_force_of_a_plan_says_nothing_of_the_act():
    text = act(LAW + "liguria:1997-09-04;36", "(Omissis)", pub="1997-09-17", heading="(Pubblicazione ed entrata in vigore del Piano urbanistico comunale)")
    assert in_force.day(text) == "1997-10-02"


def test_the_index_has_the_day_of_every_act_and_the_words_left_to_read(monkeypatch, tmp_path):
    def row(key, *texts, first=1, **fields):
        record = act(LAW + key, *texts, **fields)
        for i, article in enumerate(record["parts"][0]["articles"], first):
            article.update(n=f"Art. {i}", e=f"art_{i}")
        return {**record, "number": key.split(";")[1], "title": "T", "status": "live"}
    words = "La presente legge entra in vigore il giorno successivo a quello della sua pubblicazione."
    # the source gives l.r. Lazio 14/1999 on two pages, and the last article stands on the second (the clause is made up)
    acts = [row("lazio:1999-08-06;14", "Disposizioni.", pub="1999-08-30"), row("lazio:1999-08-06;14", words, first=91, pub="1999-08-30"),
            row("lazio:1994-07-05;30", "E' abrogata la legge regionale 15 marzo 1978, n. 6.", pub="1994-07-20"),
            row("lazio:1994-07-05;99", "Disposizioni."),
            row("lazio:1999-08-06;11", "Le disposizioni della presente legge si applicano con l’entrata in vigore di entrambe le leggi.", pub="1999-08-30")]
    model = tmp_path / "lazio.jsonl.gz"
    with gzip.open(model, "wt", encoding="utf-8") as f:
        f.writelines(json.dumps(a) + "\n" for a in acts)
    monkeypatch.setattr(RI.common, "models", lambda: [str(model)])
    index = RI.build()
    assert index["in_force"] == {LAW + "lazio:1999-08-06;14": "1999-08-31", LAW + "lazio:1994-07-05;30": "1994-08-04", LAW + "lazio:1994-07-05;99": "1994-07-20",
                                 LAW + "lazio:1999-08-06;11": "1999-09-14"}
    assert index["unread"] == {LAW + "lazio:1999-08-06;11": "Le disposizioni della presente legge si applicano con l’entrata in vigore di entrambe le leggi"}


# --- the days read one by one (data/region-in-force.json) ---

LIGURIA, SARDEGNA = LAW + "liguria:2017-05-11;9", LAW + "sardegna:2005-12-05;20"


def read_as(monkeypatch, *entries):
    monkeypatch.setattr(in_force, "READ", {e["act"]: e for e in entries})


def test_the_day_of_a_reading_goes_first(monkeypatch):
    law = act(LIGURIA, "Sono abrogate le norme incompatibili.", "L’efficacia delle disposizioni contenute nella presente legge decorre dal sessantesimo giorno successivo alla sua "
              "pubblicazione nel Bollettino Ufficiale della Regione.", pub="2017-05-17")
    law["parts"][0]["articles"][1].update(e="art21", c=[{"e": "art21-cla1", "t": law["parts"][0]["articles"][1]["c"][0]["t"]}])
    entry = {"act": LIGURIA, "in_force": "2017-07-16", "clause": ["art21", "art21-cla1"], "words": "decorre dal sessantesimo giorno successivo alla sua pubblicazione"}
    read_as(monkeypatch)
    assert in_force.day(law) == "2017-06-01"
    read_as(monkeypatch, entry)
    assert in_force.day(law) == "2017-07-16"
    read_as(monkeypatch, {**entry, "words": "decorre dal novantesimo giorno"})  # the source has changed the clause, or it was misread
    with pytest.raises(ValueError, match="liguria:2017-05-11;9"):
        in_force.day(law)


def test_a_reading_may_give_the_publication_alone(monkeypatch):
    law = act(SARDEGNA, "La presente legge entra in vigore nel giorno della sua pubblicazione nel Bollettino ufficiale della Regione autonoma della Sardegna.")
    read_as(monkeypatch)
    assert in_force.day(law) == "2005-12-05"
    read_as(monkeypatch, {"act": SARDEGNA, "pub": "2005-12-09"})
    assert in_force.day(law) == "2005-12-09"


def test_the_index_has_the_days_read_for_the_acts_that_the_model_lacks(monkeypatch):
    monkeypatch.setattr(RI.common, "models", lambda: [])
    read_as(monkeypatch, {"act": LAW + "toscana:2016-12-20;86", "in_force": "2017-01-12"}, {"act": SARDEGNA, "pub": "2005-12-09"})
    assert RI.build()["in_force"] == {LAW + "toscana:2016-12-20;86": "2017-01-12"}


def test_the_shape_of_the_file():
    doc = json.load(open(in_force.DAYS, encoding="utf-8"))
    acts, day = [e["act"] for e in doc["acts"]], re.compile(r"\d{4}-\d\d-\d\d")
    assert len(doc["about"]) > 300 and doc["judged_by"] == "Claude (AI), not a person" and day.fullmatch(doc["read_on"])
    assert acts == sorted(set(acts)) and set(LOADED) == set(acts) and len(acts) > 10
    for e in doc["acts"]:
        assert set(e) <= {"act", "in_force", "pub", "clause", "words", "source", "why"} and ("in_force" in e) != ("pub" in e), e
        assert re.fullmatch(r"(?:(?:legge|regolamento)\.[a-z.]+:\d{4}-\d\d-\d\d;\d+|decreto\.presidente\.[a-z.]+:\d{4}-\d\d-\d\d;[-/\dLleg]+)", e["act"]), e
        assert e["act"].split(":")[1].split(";")[0] <= e.get("in_force", e.get("pub")) and day.fullmatch(e.get("in_force", e.get("pub"))), e
        # a day of publication comes from a page; a day in force from the act's own words, or from a page and a reason
        assert e["source"].startswith("https://") if "pub" in e or "clause" not in e else len(e["clause"]) == 2 and e["words"], e
        assert "pub" in e or len(e["why"]) > 30, e


def test_a_day_agrees_with_the_publication_that_its_reading_tells():
    """From that publication the tool reads the same day in the words of the act, or counts fifteen days where the reading quotes none. Three laws
    wait for something else that their words name: a regulation (Trento), the budget for 1992."""
    months = "January February March April May June July August September October November December".split()
    told, other = [], []
    for e in LOADED.values():
        m = re.match(r"Published in the B\.U\. of (\d{1,2}) ([A-Z][a-z]+) (\d{4})", e.get("why", ""))
        if m:
            words = e.get("words", LAST)
            itself = "" if re.match("(?:la|le|il|gli) ", words, re.I) else "La presente legge " if e["act"].startswith("legge") else "Il presente regolamento "
            told.append(e["act"])
            if in_force.day(act(e["act"], itself + words, pub=f"{m[3]}-{months.index(m[2]) + 1:02d}-{int(m[1]):02d}")) != e["in_force"]:
                other.append(e["act"])
    assert len(told) > 150 and other == ["legge.provinciale.provincia.trento:2000-05-08;4", "legge.provinciale.provincia.trento:2004-12-17;12",
                                         "legge.regionale.trentino.alto.adige:1991-05-09;10"]


# --- words on the day that no rule reads: they are for someone to read (data/region-in-force.json) ---

@pytest.mark.parametrize("key, pub, text, words", [
    ("legge.regionale.sardegna:2014-01-09;2", "2014-01-16", "Le disposizioni della presente legge entrano in vigore dalla XV legislatura.", "dalla XV legislatura."),
    ("legge.regionale.calabria:1984-08-08;18", "1984-08-17", "Le norme di cui alla presente legge entrano in vigore il primo giorno del mese successivo a quello "
     "della pubblicazione della presente legge.", "il primo giorno del mese successivo a quello della pubblicazione della presente legge."),
    # in force before, and without effect until then: its repeals wait too
    ("legge.provinciale.provincia.trento:2015-12-09;18", "2015-12-09", "Salve le modificazioni apportate da questa legge all'articolo 26 della legge provinciale di "
     "contabilità 1979, questa legge si applica dal 1° gennaio 2016, subordinatamente all'emanazione da parte dello Stato dei provvedimenti previsti dall'articolo 79, "
     "comma 4 octies, dello Statuto speciale.", "questa legge si applica dal 1° gennaio 2016, subordinatamente all'emanazione da parte dello Stato dei provvedimenti "
     "previsti dall'articolo 79, comma 4 octies, dello Statuto speciale"),
    ("legge.regionale.umbria:1989-06-12;17", "1989-06-12", "Le disposizioni della presente legge si applicano a decorrere dal 1° gennaio 1990.",
     "Le disposizioni della presente legge si applicano a decorrere dal 1° gennaio 1990"),
    ("legge.regionale.lazio:1982-12-17;56", "1982-12-30", "Gli effetti della presente legge decorrono dal 1° gennaio 1983.",
     "Gli effetti della presente legge decorrono dal 1° gennaio 1983"),
    ("decreto.presidente.provincia.provincia.trento:2009-10-12;20-22/Leg", "2009-12-22", "Le disposizioni contenute in questo regolamento hanno effetto a decorrere dal "
     "primo gennaio 2010. Dalla medesima data è abrogato il decreto del Presidente della Giunta provinciale 19 luglio 2000, n. 18-36/Leg.",
     "Le disposizioni contenute in questo regolamento hanno effetto a decorrere dal primo gennaio 2010"),
    ("legge.provinciale.provincia.trento:2002-08-01;11", "2002-08-13", "Fatto salvo quanto disposto dal comma 2, la presente legge trova applicazione al momento della "
     "pubblicazione della deliberazione prevista dall'articolo 3, comma 5, nel Bollettino ufficiale della regione.", "la presente legge trova applicazione al momento della "
     "pubblicazione della deliberazione prevista dall'articolo 3, comma 5, nel Bollettino ufficiale della regione"),
    ("legge.regionale.puglia:2009-12-04;31", "2009-12-07", "Le norme contenute nella presente legge troveranno applicazione con l’approvazione del bilancio di previsione per "
     "l’esercizio finanziario 2010 nel quale saranno individuati gli stanziamenti necessari.", "Le norme contenute nella presente legge troveranno applicazione con "
     "l’approvazione del bilancio di previsione per l’esercizio finanziario 2010 nel quale saranno individuati gli stanziamenti necessari"),
    # what it applies to stands between the law and the day
    ("legge.regionale.piemonte:1984-03-21;18", "1984-03-28", "La presente legge si applica a tutte le opere pubbliche e lavori pubblici e di interesse pubblico, ivi compresi "
     "quelli per i quali non sia ancora intervenuta l'approvazione dei progetti da parte degli organi regionali già preposti, a decorrere dalla data di entrata in vigore del "
     "Regolamento di attuazione di cui all'art. 32. Sino a tale data continuano ad applicarsi le norme di finanziamento.", "La presente legge si applica a tutte le opere "
     "pubbliche e lavori pubblici e di interesse pubblico, ivi compresi quelli per i quali non sia ancora intervenuta l'approvazione dei progetti da parte degli organi "
     "regionali già preposti, a decorrere dalla data di entrata in vigore del Regolamento di attuazione di cui all'art"),
    # the day on which it comes into force, and then another one
    ("legge.regionale.trentino.alto.adige:2018-05-03;2", "2018-05-10", "La presente legge sarà pubblicata nel bollettino ufficiale della regione ed entrerà in vigore il giorno "
     "successivo a quello della sua pubblicazione, avendo effetto dal 15 giugno 2018.", "il giorno successivo a quello della sua pubblicazione, avendo effetto dal 15 giugno 2018."),
    ("legge.regionale.toscana:2015-12-28;82", "2015-12-29", "La presente legge entra in vigore il giorno successivo alla data di pubblicazione sul Bollettino ufficiale della "
     "Regione Toscana e le sue disposizioni si applicano a decorrere dal 1° gennaio 2016.", "il giorno successivo alla data di pubblicazione sul Bollettino ufficiale della "
     "Regione Toscana e le sue disposizioni si applicano a decorrere dal 1° gennaio 2016."),
    ("legge.regionale.trentino.alto.adige:2008-07-09;5", "2008-07-22", "La presente legge entra in vigore con la pubblicazione nel Bollettino Ufficiale della Regione e la sua "
     "applicazione, fatto salvo quanto previsto dall’articolo 53, è differita alla data della pubblicazione del regolamento regionale di attuazione.",
     "con la pubblicazione nel Bollettino Ufficiale della Regione e la sua applicazione, fatto salvo quanto previsto dall’articolo 53, è differita alla data della "
     "pubblicazione del regolamento regionale di attuazione.")])
def test_words_on_the_day_that_no_rule_reads(key, pub, text, words):
    assert in_force.unread(act(key, text, LAST, pub=pub)) == words


@pytest.mark.parametrize("key, pub, text", [
    ("legge.regionale.toscana:2011-12-28;69", "2011-12-29", "La presente legge entra in vigore il giorno stesso della data di pubblicazione sul Bollettino ufficiale della "
     "Regione Toscana."),
    ("legge.regionale.lazio:2001-09-06;24", "2001-09-10", "La presente legge entra in vigore il giorno successivo a quello della sua pubblicazione sul Bollettino Ufficiale."),
    ("legge.regionale.liguria:2016-12-27;33", "2016-12-30", "La presente legge regionale è dichiarata urgente ed entra in vigore il 1° gennaio 2017."),
    ("legge.regionale.campania:2007-02-27;3", "2007-03-19", "La presente legge entra in vigore centottanta giorni dopo la sua pubblicazione."),
    ("legge.regionale.toscana:2014-11-10;65", "2014-11-12", LAST),
    ("legge.provinciale.provincia.trento:2015-08-04;15", "2015-08-11", "Le disposizioni di questa legge si applicano a decorrere dalla sua data di entrata in vigore, salvo "
     "quanto diversamente disposto da quest'articolo o da altre disposizioni di questa legge."),
    ("legge.provinciale.provincia.trento:2016-03-09;2", "2016-03-15", "Fatto salvo quanto diversamente disposto da questo articolo, questa legge si applica a decorrere dalla "
     "data di entrata in vigore della medesima."),
    # some of its rules, or those of another act
    ("legge.provinciale.provincia.trento:2020-12-11;14", "2020-12-11", "Gli articoli 13 e 14 di questa legge relativi al canone di concessione si applicano alle predette "
     "concessioni a decorrere dal 1° gennaio 2022."),
    ("legge.regionale.marche:2024-03-28;7", "2024-04-04", "L'articolo 17 della l.r. 14/2003 come modificato da questa legge si applica a decorrere dalla dodicesima legislatura."),
    ("legge.regionale.calabria:2023-05-24;22", "2023-05-24", "Il regolamento acquista efficacia decorsi novanta giorni dalla data di pubblicazione sul BURC."),
    # it reaches back: nothing waits
    ("legge.regionale.trentino.alto.adige:1979-11-23;5", "1979-12-04", "Le disposizioni contenute nella presente legge si applicano con decorrenza dal 1° maggio 1979."),
    ("legge.regionale.friuli.venezia.giulia:1997-01-14;1", "1997-01-15", "La presente legge entra in vigore il giorno della sua pubblicazione sul Bollettino ufficiale della "
     "Regione ed ha effetto dal 1 gennaio 1997."),
    ("legge.regionale.sardegna:2022-03-09;3", "2022-03-10", "La presente legge entra in vigore il giorno della sua pubblicazione sul Bollettino ufficiale della Regione autonoma "
     "della Sardegna (BURAS) con effetti finanziari dal 1° gennaio 2022."),
    # both days are the same
    ("legge.regionale.toscana:2013-12-24;79", "2013-12-31", "La presente legge entra in vigore il giorno successivo alla data di pubblicazione sul Bollettino ufficiale della "
     "Regione Toscana e le sue disposizioni si applicano a decorrere dal 1° gennaio 2014."),
    # what it applies to, and no day
    ("legge.regionale.puglia:2014-04-07;10", "2014-04-10", "Le norme della presente legge si applicano, altresì, agli alloggi residenziali di proprietà pubblica destinati all’uso "
     "provvisorio quali case parcheggio, ricoveri provvisori, non appena siano cessate le cause che ne hanno determinato l’uso provvisorio."),
    # some of its rules again
    ("legge.regionale.campania:2011-01-05;1", "2011-01-10", "La presente legge entra in vigore il giorno successivo a quello della sua pubblicazione nel bollettino ufficiale della "
     "regione Campania, fatte salve le disposizioni di cui all'articolo 2, comma 1, lettera a), e all'articolo 4 che hanno effetto a decorrere dal centocinquantunesimo giorno "
     "successivo alla data di entrata in vigore della presente legge.")])
def test_words_that_leave_nothing_to_read(key, pub, text):
    assert in_force.unread(act(key, text, LAST, pub=pub)) is None


def test_an_act_with_a_reading_is_read(monkeypatch):
    law = act(LAW + "sardegna:2014-01-09;2", "Le disposizioni della presente legge entrano in vigore dalla XV legislatura.", pub="2014-01-16")
    read_as(monkeypatch)
    assert in_force.unread(law)
    read_as(monkeypatch, {"act": law["key"], "in_force": "2014-03-20"})
    assert in_force.unread(law) is None


def test_the_words_left_to_read():
    """One line for each act that published findings count from: not where a note or a reading gives the repeal a day of its own."""
    first, second = LAW + "sardegna:2014-01-09;2", LAW + "umbria:1989-06-12;17"
    index = {"in_force": {first: "2014-01-16", second: "1989-06-27"}, "unread": {first: "dalla XV legislatura.", second: "si applicano a decorrere dal 1° gennaio 1990"}}
    row = {"tier": "fault", "repealer": first, "repeal_date": "2014-01-16"}
    rows = [row, row, {**row, "tier": "spent"}, {**row, "repealer": second, "repeal_date": "1990-01-01"}, {**row, "repealer": None, "repeal_date": None}]
    assert in_force.to_read(rows, index) == [(first, "dalla XV legislatura.", 2)]
