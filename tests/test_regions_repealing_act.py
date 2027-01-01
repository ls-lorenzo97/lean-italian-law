"""Which act repealed a regional text, and from which day (tools/regions/region_findings.py repealer): what a source's note says of it, and
what the text of the repealing act says where the note is wrong or silent."""
import collections
import csv
import gzip
import json
import os
import re
import sys
import types

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "regions"))
sys.path.insert(0, os.path.join(ROOT, "tools", "state"))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import region_findings as RF  # noqa: E402
import region_index as RI  # noqa: E402
import region_refs as RR  # noqa: E402
import repealing_acts as RA  # noqa: E402

LAW = {"T": "legge.provinciale.provincia.trento"}


def key(short: str) -> str:
    """"sardegna 1998-11-13 31" -> "legge.regionale.sardegna:1998-11-13;31"; a whole key stays."""
    region, day, number = short.split() if " " in short else (None, None, None)
    return f"{LAW.get(region, 'legge.regionale.' + str(region))}:{day};{number}" if region else short


@pytest.fixture
def model(monkeypatch):
    """The acts the model has, and the Region whose notes are read: model("sardegna", "sardegna 1998-11-13 31", ...)(note). An act may come
    with its commi: ("sardegna 1998-11-13 31", "Sono abrogate: ..."). in_force: the days on which they came into force, where a test needs them."""
    def set_up(region, *acts, in_force=()):
        texts = {key(a[0]): a[1:] for a in acts if not isinstance(a, str)}
        keys = [key(a if isinstance(a, str) else a[0]) for a in acts]
        monkeypatch.setattr(RF.F.refs, "_TEXTS", {k: {"texts": [("art_1", f"com_{i}", t) for i, t in enumerate(texts.get(k, ()))]} for k in keys})
        laws = [k for k in keys if k.startswith("legge.")]
        by_day = {(RI.region_of(k), k.split(":")[1].split(";")[0], k.split(";")[1]): k for k in laws}
        by_year = {}
        for (r, day, n), k in by_day.items():
            by_year.setdefault((r, day[:4], n), []).append(k)
        monkeypatch.setattr(RR, "REG", {"acts": dict.fromkeys(keys), "dn": by_day, "yn": by_year, **RI.regulations(dict.fromkeys(keys)),
                                        "in_force": {key(k): day for k, day in dict(in_force).items()}})
        monkeypatch.setattr(RF.F.refs, "IX", {"acts": {k: types.SimpleNamespace(date=k.split(":")[1].split(";")[0], title="", note="") for k in keys},
                                              "year_num": {}, "by_dn": {}, "by_kyn": {}}, raising=False)
        for name in ("_REGULATIONS", "_TN_DECREES", "_BY_REGION"):
            monkeypatch.setattr(RF, name, {})
        monkeypatch.setattr(RF, "_TN_TITLES", [])
        monkeypatch.setattr(RF, "OWN_BY_CITING", {})
        monkeypatch.setattr(RF.F, "REPEALER_HOOK", RF.repealer)

        def read(note, f=None):
            monkeypatch.setattr(RF, "NOTE_REGION", {note: region})
            return RF.F.repealer(note, f and {**f, "detail": note})
        return read
    return set_up


def test_the_reading_of_a_note_is_told_which_finding_it_is_on(tmp_path, monkeypatch, capsys):
    # one note may stand on many provisions, and which act repealed may differ from one to the other
    law, act = key("lazio 1980-05-02 30"), key("lazio 2013-04-29 2")
    f = {"citing": key("lazio 2000-01-01 1"), "target": law, "d": [5, 0, 0, 0], "result": "article-repealed", "detail": "Abrogato.", "historical": "",
         "key": "k", "article": "Art. 1", "comma": "1", "target_comma": None}
    for folder in ("refs", "model"):
        (tmp_path / folder).mkdir()
    with gzip.open(tmp_path / "refs" / "lazio.findings.jsonl.gz", "wt", encoding="utf-8") as o:
        o.write(json.dumps(f) + "\n")
    monkeypatch.setattr(RF.F, "REPEALER_HOOK", lambda note, f=None: (act, "2013-04-29", False) if f and f["target"] == law and f["d"][0] == 5 else None)
    ix = {"acts": {k: types.SimpleNamespace(date=k.split(":")[1][:10], title="") for k in (f["citing"], law, act)}}
    RF.F.run(ix, str(tmp_path / "refs"), str(tmp_path / "model"), {}, "R", cure_readings=RF.F.load_cures(path=""))
    with gzip.open(tmp_path / "model" / "findings.jsonl.gz", "rt", encoding="utf-8") as rows:
        row = json.loads(rows.read())
    assert (row["repealer"], row["repeal_date"], row["timing"]) == (act, "2013-04-29", "broken later")
    assert RF.F.repealer("Abrogato.") == (None, None, False)


# --- a note that tells of no repeal ---

@pytest.mark.parametrize("region, note", [
    # the source marks the article as repealed, and its note is on another change: l.r. Trentino-Alto Adige 29/1963 and 5/1956, l.r. Calabria
    # 22/2010
    ("trentino.alto.adige", "Articolo così sostituito dall'art. 6 della l.r. 31 marzo 1971, n. 6."),
    ("trentino.alto.adige", "Articolo introdotto dall'art. 4 della l.r. 26 febbraio 1990, n. 4."),
    ("calabria", "Comma dapprima interpretato autenticamente dall’art. 2, comma 2, l.r. 23 dicembre 2011, n. 47, che deve essere inteso nel senso "
                 "che “esso si applica anche agli"),
    # what an article of the act itself repealed: l.r. Trentino-Alto Adige 4/1993, art. 69
    ("trentino.alto.adige", " presente legge. L’art. 74 ha abrogato, con effetto dalla data di entrata in vigore della presente legge, tutte le norme "
                            "contenute nelle ll.rr. 11 dicembre 1975")])
def test_a_note_that_tells_of_no_repeal_gives_no_act_and_no_day(model, region, note):
    assert model(region, "trentino.alto.adige 1971-03-31 6", "trentino.alto.adige 1990-02-26 4", "calabria 2011-12-23 47")(note) == (None, None, False)


@pytest.mark.parametrize("region, act, note", [
    # slips in the name of the act: l.r. Puglia 10/2009 and 5/1990, l.r. Lazio 46/1985
    ("puglia", "puglia 2010-08-02 9", "Articolo abrogato dalla l.r.. 2 agosto 2010, n. 9, art. 16,"),
    ("puglia", "puglia 1995-02-27 7", "articoli abrogati nelle note: Abrogata dalla l.r. . 27 febbraio 1995, n. 7. art. 19,]"),
    ("lazio", "lazio 1997-12-04 44", "(2) Legge abrogata dall'articolo 12 della legge regionale del 4 dicembre 1997, n. 44 , poi a sua volta abrogata "
                                     "dall'articolo 32 della legge regionale del 7 agosto 1998, n. 38"),
    # words between the repeal and the act: l.r. Basilicata 21/1983 and 7/1995, l.r. Sardegna 25/1991 and 15/1965
    ("basilicata", "basilicata 1998-07-27 22", "legge totalmente abrogata in modo tacito unitamente alla L.R. 10 luglio 1981, n. 19 ed alla L.R. 25 agosto "
                                               "1981, n. 29 dall’art. 35, L.R. 27 luglio 1998, n. 22."),
    ("basilicata", "basilicata 1998-09-08 29", "legge abrogata - unitamente alla L.R. 13 giugno 1994, n. 20 - dall'art. 15, L.R. 8 settembre 1998, n. 29."),
    ("sardegna", "sardegna 1998-12-22 34", "Articolo abrogato in seguito all'abrogazione dell'intero Capo I dall'art. 1, comma 8, legge regionale 22 "
                                           "dicembre 1998, n. 34."),
    ("sardegna", "sardegna 2005-04-21 7", "Articolo abrogato, agli effetti dell'art. 59, legge 27 dicembre 1997, n. 449, dall'art. 20, comma 2, legge "
                                          "regionale 21 aprile 2005, n. 7."),
    # the act before the verb: l.r. Calabria 3/1987
    ("calabria", "calabria 2013-01-10 1", "Comma così modificato dall’art. 8, comma 14, della L.R. 9 novembre 1989, n. 2. L’art. 7, comma 2 della L.R. "
                                          "10 gennaio 2013, n. 1 abroga l’intero articolo che precedentemente così recitava:"),
    # Emilia-Romagna: a colon alone (l.r. 14/1988), "LR" (l.r. 11/2003), and in one note what an earlier act changed (l.r. 13/1978) or what the act
    # repealed besides (l.r. 35/1974)
    ("emilia.romagna", "emilia.romagna 2013-12-20 27", "Legge abrogata: art. 2 L.R. 20 dicembre 2013, n. 27"),
    ("emilia.romagna", "emilia.romagna 2025-07-25 9", "Legge abrogata da: art. 2 LR 25 luglio 2025, n. 9"),
    ("emilia.romagna", "emilia.romagna 1991-07-18 17", "(Già modificati articoli 18 e 21 e abrogato art. 19 da art. 45 L.R. 27 febbraio 1984 n. 6; legge infine "
                                                       "abrogata da art. 35 L.R. 18 luglio 1991 n. 17)"),
    ("emilia.romagna", "emilia.romagna 1993-01-05 1", "(Legge abrogata dall'art. 48 della L.R. 5 gennaio 1993 n. 1 che abroga la L.R. 17 agosto 1973 n. 30 a cui "
                                                      "la presente legge si riferisce)"),
    ("emilia.romagna", "emilia.romagna 2005-02-17 6", "(modificato comma 3 da art. 8 L.R. 12 novembre 1992 n. 40; infine abrogato intero articolo da art. 71 L.R. "
                                                      "17 febbraio 2005 n. 6)")])  # l.r. 11/1988, art. 12
def test_more_ways_to_write_the_repealing_act(model, region, act, note):
    others = {"lazio": ["lazio 1998-08-07 38"], "basilicata": ["basilicata 1981-07-10 19", "basilicata 1981-08-25 29", "basilicata 1994-06-13 20"],
              "calabria": ["calabria 1989-11-09 2"], "emilia.romagna": ["emilia.romagna 1984-02-27 6", "emilia.romagna 1973-08-17 30", "emilia.romagna 1992-11-12 40"]}.get(region, [])
    assert model(region, act, *others)(note) == (key(act), act.split()[1], False)


@pytest.mark.parametrize("region, act, note, day", [
    # slips: l.r. Umbria 45/1977, l.r. Marche 40/1991, r.r. Marche 3/2002, l.r. Sardegna 45/1976, l.r. Puglia 36/2009, l.r. Calabria 17/2005
    ("umbria", "umbria 1984-08-17 41", "Abrogata. dalla L.R. 17 agosto 1984, n. 41, art. 90, comma 1", ""),
    ("marche", "marche 2003-06-03 11", "Abrogata implicitamente dall'aart. 33, l.r. 3 giugno 2003, n. 11, che ha abrogato la l.r. 12 giungo 1986, n. 13..", ""),
    ("marche", "regolamento.regionale.marche:2004-05-13;2", "Abrogato dall'art. 11, r.r 13 maggio 2004, n. 2.", ""),
    ("sardegna", "sardegna 1985-10-11 23", "Articolo abrogato dall'art. 23, comma 1, legge regionale, 11 ottobre 1985, n. 23, a decorrere dal 15 ottobre 1985",
     "1985-10-15"),
    ("puglia", "puglia 2012-08-20 24", "Comma abrogato dall’art. 25, comma 1, L.R: 20 agosto 2012, n. 24, a decorrere dal giorno stesso della sua "
                                       "pubblicazione.", ""),
    ("calabria", "calabria 2017-05-09 16", "Comma inserito dall’art. 1, comma 1, l.r. 6 aprile 2017, n. 7 e successivamente abrogato dall’art. 1, comma 3, l.r, 9 "
                                           "maggio 2017, n. 16.", ""),
    # a regulation "del": r.r. Puglia 6/2009; no word before the act: l.r. Puglia 32/1974
    ("puglia", "regolamento.regionale.puglia:2012-07-24;17", "Il presente regolamento è stato abrogato dal Regolamento Regionale del 24 luglio 2012, n. 17", ""),
    ("puglia", "puglia 1998-08-13 28", "Articolo abrogato l.r. 13 agosto 1998, n. 28, allegato C, n. 15)", ""),
    # words between: l.r. Basilicata 15/1994, l.r. Marche 8/1996, l.r. Trentino-Alto Adige 1/1993, l.r. Basilicata 23/1976, l.r. Liguria 19/1994, with
    # the day of what the repeal waited for
    ("basilicata", "basilicata 2000-04-05 28", "suddette leggi sono state poi abrogate, al pari della presente legge, dall'art. 17, L.R. 5 aprile 2000, n. 28;", ""),
    ("marche", "marche 1996-11-05 45", "Abrogato, ai sensi e per gli effetti della l.r. 17 luglio 1996 n. 26, dall'art. 17, l.r. 5 novembre 1996, n. 45.", ""),
    ("trentino.alto.adige", "trentino.alto.adige 1998-10-23 10", "Articolo abrogato, ad eccezione dei commi 13 e 14, dell'art. 19 dal comma 9 lettera v) della "
                                                                 "l.r. 23 ottobre 1998, n. 10.", ""),
    ("basilicata", "basilicata 1988-03-14 11", "legge totalmente abrogata in quanto incompatibile, come disposto dall’art.36, comma 2, L.R. 14 marzo 1988, n. "
                                               "11.", ""),
    ("liguria", "liguria 2017-05-11 9", "Articolo abrogato, così come previsto dall'art. 20, comma 2, della L.R. 9/2017, a seguito dell'approvazione della d.G.R. "
                                        "28 dicembre 2017, n. 1188.", "2017-12-28"),
    # the repeal of something else that took this one with it: l.r. Calabria 22/1984, l.r. Sardegna 37/1998
    ("calabria", "calabria 1994-02-18 6", ". 27 e n. 28/1990, sono stati abrogati per effetto dell’abrogazione delle citate leggi operata dall’art. 13 della L.R. 18 "
                                          "febbraio 1994, n. 6.", ""),
    ("sardegna", "sardegna 2004-05-11 6", "Comma abrogato per effetto della sostituzione dei commi 5, 6, e 8 disposta dall'art. 9, comma 7, legge regionale 11 maggio "
                                          "2004, n. 6, a decorrere dal 12 maggio 2004", "2004-05-12"),
    # l.r. Sardegna 19/2000; a day told by another article: l.r. Liguria 5/1999; a repeal that another repeal brought: l.r. Liguria 1/2014
    ("sardegna", "sardegna 2014-12-15 31", "Legge abrogata dall'art. 1, comma 2, lettera a), legge regionale 15 dicembre 2014, n . 31, a decorrere dal 2 febbraio "
                                           "2015.", "2015-02-02"),
    ("liguria", "liguria 2012-12-06 42", "Articolo abrogato dall'art. 44, a decorrere da quanto previsto dall'art. 45, comma 4, della L.R. 6 dicembre 2012, n. 42 . "
                                         "Modifica l' art. 20 della L.R. 1 giugn", ""),
    ("liguria", "liguria 2014-11-19 35", "Articolo abrogato a seguito dell'entrata in vigore dell'art. 1 della L.R. 19 novembre 2014, n. 35 che ha disposto "
                                         "l'abrogazione dell'art. 5 della l.r. 5 agosto ", ""),
    # of several repeals of the whole the first counts: l.r. Puglia 26/1994, l.r. Basilicata 17/1973, 27/1981 and 19/1986
    ("puglia", "puglia 1996-12-18 27", "Articolo abrogato sia dal quinto comma dell'art. 14, l.r. 18 dicembre 1996, n. 27 che dall'art. 36, l.r. 7 agosto 2002, "
                                       "n. 15.", ""),
    ("basilicata", "basilicata 1983-08-29 26", "legge abrogata dapprima dall’art. 6, L.R. 29 agosto 1983, n. 26, poi dall’art. 23, L.R. 2 settembre 1983, n. 30 ed "
                                               "infine dall’art. 20, L.R. 29 ottobre 2002, n. 38.", ""),
    ("basilicata", "basilicata 1985-04-27 21", "legge totalmente abrogata (unitamente alla L.R. 23 agosto 1977, n. 32) prima dall’art. 19, L.R. 27 aprile 1985, n. 21, "
                                               "in seguito dall’art.12, L.R. 12 agosto 1986, n. 16 ed infine dall’art. 12, L.R. 25 gennaio 1993, n. 5.", ""),
    ("basilicata", "basilicata 1996-02-26 11", "legge totalmente abrogata dalle seguenti LL.RR.: art. 2, L.R. 26 febbraio 1996, n. 11; art.2, L.R. 9 settembre 1996, "
                                               "n. 50 ed art. 20, L.R. 29 ottobre 2002, n. 38.", ""),
    # l.r. Toscana 82/1998, l.r. Sardegna 8/1953 ("legge" for "legge regionale"; the State has no law of that day and number)
    ("toscana", "toscana 2006-04-03 12", "[Abrogata dalla data di entrata in vigore del Dpgr 2 marzo 2009, n. 6/R, in base alle disposizioni della l.r. 3 aprile 2006, "
                                         "n. 12, art. 25 ]", "2009-03-02"),
    ("sardegna", "sardegna 2006-08-08 13", "Legge abrogata, unitamente alle sue successive modificazioni ed integrazioni, dall'art. 40, comma 1, lettera a), legge 8 "
                                           "agosto 2006, n. 13, a decorrere dal 31 maggio 2007, data di entrata in vigore della legge finanziaria regionale per "
                                           "l'anno 2007.", "2007-05-31")])
def test_slips_and_rarer_words_that_lead_to_the_act(model, region, act, note, day):
    # every act of the Region that the note names is in the model: the words tell which of them repealed
    others = {"basilicata": ["basilicata 1983-09-02 30", "basilicata 2002-10-29 38", "basilicata 1986-08-12 16", "basilicata 1993-01-25 5",
                             "basilicata 1996-09-09 50", "basilicata 1977-08-23 32"],
              "marche": ["marche 1996-07-17 26"], "calabria": ["calabria 2017-04-06 7"], "puglia": ["puglia 2002-08-07 15"]}.get(region, [])
    k = key(act)
    assert model(region, act, *others)(note) == (k, day or k.split(":")[1].split(";")[0], False)


def test_a_repeal_that_names_no_act_keeps_its_day(model):
    # l.r. Toscana 74/1994: the decree of the President is not an act the model has
    assert model("toscana")("[Abrogata dalla data di entrata in vigore del Dpgr 2 ottobre 2007, n. 47/R]") == (None, "2007-10-02", False)


# --- the day a repeal takes effect, written after the act ---

@pytest.mark.parametrize("region, act, note, day", [
    # l.r. Sardegna 51/1978, 35/1991 (after an exception) and 11/2006 (two days: the repeal's own), l.r. Marche 22/2011, l.r. Liguria 5/1983,
    # r.r. Liguria 2/1974, l.r. Umbria 39/1977
    ("sardegna", "sardegna 1998-11-13 31", "Articolo abrogato dall'art. 80, comma 1, lettera a), legge regionale 13 novembre 1998, n. 31, a decorrere dal 2 "
                                           "dicembre 1998.", "1998-12-02"),
    ("sardegna", "sardegna 2006-05-18 5", "Legge abrogata dall'art. 43, comma 1, legge regionale 18 maggio 2006, n. 5, ad esclusione degli articoli 33, 34, "
                                          "35 e 36, a decorrere dal 07 giugno 2006, ai sensi", "2006-06-07"),
    ("sardegna", "sardegna 2026-02-06 1", "Comma abrogato dall'articolo 1, comma 3, legge regionale 6 febbraio 2026, n. 1, a decorrere dal 9 febbraio 2026 e "
                                          "con effetti finanziari dal 1° gennaio 2026", "2026-02-09"),
    ("marche", "marche 2023-11-30 19", "Abrogata per il combinato disposto degli artt. 35 e 36, l.r. 30 novembre 2023, n. 19, dall'1 gennaio 2024. Prima "
                                       "modificata dall'art. 29, l.r. 27 dicembre 2012, n. 45", "2024-01-01"),
    ("liguria", "liguria 1998-09-09 31", "(Abrogata dall' art. 20 della L.R. 9 settembre 1998, n. 31 , a far data dall'1 gennaio 1999).", "1999-01-01"),
    ("liguria", "liguria 1988-12-28 75", "(Abrogato dall' art. 17 della L.R. 28 dicembre 1988, n. 75 , a decorrere dal 1 gennaio 1989)", "1989-01-01"),
    ("umbria", "umbria 1980-04-23 32", "Abrogata dalla L.R. 23 aprile 1980, n. 32, art. 17, comma 2, a partire dal 1° gennaio 1981", "1981-01-01"),
    # the day of what the repeal waits for: l.r. Lazio 34/1973 and 27/1989, l.r. Toscana 75/1984, l.r. Campania 25/1996
    ("lazio", "lazio 1996-09-09 38", "(2) Legge abrogata dall'articolo 68, comma 1, lettera a) della legge regionale 9 settembre 1996, n. 38, con decorrenza, "
                                     "dalla data di entrata in vigore del primo piano socio-assistenziale adottato con deliberazione del Consiglio regionale "
                                     "il 1 dicembre 1999, n. 591 (BUR 10 febbraio 2000, n. 4, S.O. 1)", "1999-12-01"),
    ("lazio", "lazio 2008-02-01 1", "(2) Legge abrogata dall'articolo 9, comma 1, lettera a), della legge regionale 1° febbraio 2008, n. 1; ai sensi del comma "
                                    "2 del medesimo articolo 9, l'abrogazione decorre dalla data di entrata in vigore del regolamento regionale del 30 "
                                    "ottobre 2008, n. 20, pubblicato sul BUR del 7 novembre 2008, n. 41, s.o. 129", "2008-10-30"),
    ("toscana", "toscana 2010-02-25 21", "[Abrogata dall' art. 55 della l.r. 25 febbraio 2010, n. 21, a decorrere dalla data di approvazione del piano della "
                                         "cultura, deliberazione Consiglio regionale n. 55 dell'11 luglio 2012].", "2012-07-11"),
    ("campania", "campania 2011-03-15 4", "è stata abrogata dall'articolo 1, comma 245, della legge regionale 15 marzo 2011, n. 4: \"Disposizioni per la "
                                          "formazione del bilancio annuale 2011 e pluriennale 2011-2013 della Regione Campania (Legge finanziaria regionale "
                                          "2011)\" a decorrere dalla data di entrata in vigore delle norme regolamentari di cui al comma 244 approvate con "
                                          "l'articolo 33 del Regolamento Regionale 15 dicembre 2011, n. 12", "2011-12-15"),
    # in a statement of its own: l.r. Sardegna 6/1951, l.r. Piemonte 54/1979, 31/1985, 14/1995, 29/1978 and 16/1999, r.r. Piemonte
    # 5/1982, l.r. Lazio 53/1984 and 27/1993, l.r. Marche 47/1997, l.r. Liguria 50/1988, l.r. Sardegna 12/2012
    ("sardegna", "sardegna 1979-06-01 47", "Legge abrogata dall'art. 28, secondo comma e dall'art. 35, secondo comma, legge regionale 1° giugno 1979, n. 47. "
                                           "L'abrogazione decorre dal 1° gennaio 1980.", "1980-01-01"),
    # two articles of one act are one repeal: l.r. Sardegna 35/1956
    ("sardegna", "sardegna 1979-06-01 47", "Legge abrogata dall'art. 28, secondo comma e dall'art. 35, primo comma, legge regionale 1° giugno 1979, n. 47 a "
                                           "decorrere dal 1° gennaio 1980.", "1980-01-01"),
    ("piemonte", "piemonte 2019-02-22 5", "La legge è stata abrogata dalla lettera a) del comma 2 dell'articolo 27 della legge regionale 5 del 2019. "
                                          "L'abrogazione della l.r. 54/1979 entra in vigore il 13/01/2023 data di entrata in vigore del r.r. 11/2022 secondo "
                                          "quanto disposto dal comma 2 dell'art. 27 della l.r. 5/2019", "2023-01-13"),
    ("piemonte", "piemonte 2017-08-03 13", "La legge è stata abrogata dalla lettera a) del comma 3 dell'articolo 28 della legge regionale 13 del 2017. Tale "
                                           "abrogazione entra in vigore il 14/06/2018 data di entrata in vigore del r.r. 4/2018.", "2018-06-14"),
    ("piemonte", "piemonte 2015-03-11 3", "La legge è stata abrogata dalla lettera b) del comma 1 dell'articolo 21 della legge regionale 3 del 2015. "
                                          "L'abrogazione è stata differita al 18 maggio 2017 data di entrata in vigore del r.r. 9/2017", "2017-05-18"),
    ("piemonte", "piemonte 2009-06-29 19", "La legge è stata abrogata dal numero 1) della lettera a) del comma 1 dell'articolo 63 della legge regionale 19 del "
                                           "2009. L'entrata in vigore dell'articolo 63 è stata differita inizialmente dall'articolo 65 della l.r. 19/2009, "
                                           "nuovamente differita dall'articolo 10 della l.r. 14/2010 e infine stabilita all'1/1/2012 dall'articolo 1 della "
                                           "l.r. 2/2011.", "2012-01-01"),
    ("piemonte", "piemonte 2018-08-01 11", "Questo regolamento è stato abrogato dalla lettera a) del comma 2 dell'articolo 45 della legge regionale 11/2018. "
                                           "L'art 48 della l.r. 11/ 2018 differisce l'entrata in vigore all' 1/01/2019", "2019-01-01"),
    ("piemonte", "piemonte 2014-03-14 3", "La legge è stata abrogata dalla lettera a) del comma 2 dell'articolo 15 della legge regionale 3 del 2014. Il comma 2 "
                                          "dell'art. 15 della l.r. 3/2014 ha disposto l'entrata in vigore dell'abrogazione al 31 /12/2014, il comma 1 dell' "
                                          "art. 2 della l.r 20/2014 ha spostato l'entrata in vigore al 31/12/2015 e il comma 1 dell' art. 32 della l.r. "
                                          "26/2015 ha spostato ulteriormente l'entrata in vigore al 31/12/2016.", "2016-12-31"),
    ("lazio", "lazio 2007-08-06 13", "(2) Legge abrogata dall'articolo 59, comma 1, lettera b), della legge regionale 6 agosto 2007, n. 13, a decorrere, ai "
                                     "sensi del comma 1bis del medesimo articolo 59, dalla data di entrata in vigore del regolamento riguardante la materia "
                                     "disciplinata dalla presente legge. Ciò si è verificato con l'emanazione del regolamento 24 ottobre 2008, n. 17, il "
                                     "cui articolo 14 comma 1, lettera a), ha espressamene disposto l'abrogazione della presente legge.", "2008-10-24"),
    ("lazio", "lazio 2004-12-06 17", "(2) Legge abrogata dalla data di entrata in vigore del regolamento di cui all'articolo 7 della legge regionale 6 dicembre "
                                     "2004, n. 17 , fatto salvo quanto previsto dall'articolo 39, comma 2 della medesima legge regionale. (vedi regolamento "
                                     "del 14 aprile 2005, n. 5)", "2005-04-14"),
    ("marche", "marche 2012-04-02 5", "Abrogata dall'art. 28, l.r. 2 aprile 2012, n. 5. Ai sensi delle norme transitorie di cui all'art. 27 della l.r. 5/2012 "
                                      "la presente legge è abrogata a decorrere dal 1° gennaio 2013, inoltre fino all'adozione degli atti", "2013-01-01"),
    ("liguria", "liguria 2006-10-04 28", "abrogata dall' art. 32 della L.R. 4 ottobre 2006, n. 28 alla data di soppressione delle APT. Tale data è stata "
                                         "fissata al 31 dicembre 2006 dall'articolo 3 della l.r. 18/2005. Vedi anche la l.r. 24/2019.", "2006-12-31"),
    # the day of the approval that the repeal waited for: l.r. Piemonte 37/1980, l.r. Emilia-Romagna 4/1994
    ("piemonte", "piemonte 2019-01-22 1", "La legge è stata abrogata, come disposto dal comma 7 dell'articolo 110 della legge regionale 1 del 2019, "
                                          "dall'approvazione della DGR n. 24-2775 del 15/01/2021.", "2021-01-15"),
    ("emilia.romagna", "emilia.romagna 2002-06-24 12", "(Legge abrogata da art. 15 L.R. 24 giugno 2002, n. 12 a decorrere dall'approvazione del primo programma "
                                                       "triennale previsto dall'art. 10 della stessa legge. Il primo programma triennale e' stato approvato con "
                                                       "delibera n. 516 dell'11 aprile 2003)", "2003-04-11"),
    # put off by a later law: l.r. Sardegna 6/1992
    ("sardegna", "sardegna 1993-04-20 17", "Articolo abrogato dall'art. 26, comma 2, legge regionale 20 aprile 1993, n. 17, a decorrere dal 1° gennaio 1995, "
                                           "successivamente posticipato al al 1° giugno 1996, come stabilito dall'art. 10, legge regionale 5 dicembre 1995, n. "
                                           "33", "1996-06-01"),
    ("sardegna", "sardegna 2014-01-09 2", "Articolo abrogato dall'art. 12, comma 1, lettera c), legge regionale 9 gennaio 2014, n. 2, a decorrere dalla XV "
                                          "legislatura (ai sensi di quanto stabilito dall'art. 13, comma 1, della medesima legge). La XV legislatura ha avuto "
                                          "inizio il 20 marzo 2014", "2014-03-20"),
    # l.r. Piemonte 10/1972, art. 1.4
    ("piemonte", "piemonte 2016-01-21 1", "L'articolo 1.4 è stato abrogato dal comma 2 dell'articolo 5 della legge regionale 1 del 2016. Il comma 1 dell'art. 12 "
                                          "della l.r. 1/2016 ha disposto l'entrata in vigore di questa disposizione a decorrere dal 1/02/2016.", "2016-02-01")])
def test_the_day_a_repeal_takes_effect_is_read_after_the_act(model, region, act, note, day):
    assert model(region, act)(note) == (key(act), day, False)


@pytest.mark.parametrize("region, act, note, day", [
    # the day of the later act: l.r. Lazio 21/1982, l.r. Puglia 34/1978, l.r. Calabria 43/2016, art. 5
    ("lazio", "lazio 2015-11-16 15", "(2) Legge abrogata dall'articolo 2, comma 9ter, della legge regionale 16 novembre 2015, n. 15, come inserito dall'articolo "
                                     "17, comma 84 della legge regionale 14 agosto 2017, n. 9", "2017-08-14"),
    ("puglia", "puglia 1999-12-13 32", "La presente legge è stata abrogata dall'art. 12, comma 1-bis, numero 1), L.R. 13 dicembre 1999, n. 32, aggiunto dall'art. "
                                       "39, L.R. 12 aprile 2000, n. 9 La presente legge è stata abrogata dall'art. 12, comma 1-bis, numero 1), L.R. 13 dicembre "
                                       "1999, n. 32, aggiunto dall'art. 39, L.R. 12 aprile 2000, n. 9.", "2000-04-12"),
    ("calabria", "calabria 2023-12-27 62", "Articolo abrogato dall’articolo 4-bis, l.r. 27 dicembre 2023, n. 62, introdotto dall’art. 10, comma 1, lettera b), "
                                           "l.r. 18 marzo 2024, n. 14.", "2024-03-18"),
    # the day that the note gives for the later act, eighteen years after the first in the second note: l.r. Sardegna 2/2007, art. 25, and 6/2004, art. 18
    ("sardegna", "sardegna 2010-06-30 13", "Articolo abrogato dall’art. 16-ter, comma 7, legge regionale 30 giugno 2010, n. 13, come aggiunto dall’art. 15, comma 1, "
                                           "legge regionale 2 agosto 2018, n. 30, a decorrere dal 10 agosto 2018 (ai sensi di quanto stabilito dall’art. 19, comma "
                                           "1, della medesima legge).", "2018-08-10"),
    ("sardegna", "sardegna 1998-07-03 21", "Comma abrogato dall’art. 2 bis, comma 5, legge regionale 3 luglio 1998, n. 21, aggiunto dall’art. 42, comma 1, legge "
                                           "regionale 4 febbraio 2016, n. 2, a decorrere dal 12 febbraio 2016 (ai sensi dell’art. 77, comma 1, della medesima "
                                           "legge).", "2016-02-12"),
    # the later act changed the clause, and the note gives the day: l.r. Sardegna 7/1979, art. 21
    ("sardegna", "sardegna 2013-07-26 16", "Articolo abrogato dall'art. 21, comma 1, legge regionale 26 luglio 2013, n. 16, come modificato dall'art. 5, comma 1, "
                                           "lettera a), legge regionale 5 novembre 2013, n. 29, a decorrere dal 22 novembre 2013 (ai sensi dell'art. 16, comma 1, "
                                           "della medesima legge).", "2013-11-22"),
    # the clause changed another act, and the day is its own: l.r. Sardegna 23/1985, art. 15 bis
    ("sardegna", "sardegna 2016-10-20 24", "Articolo abrogato dall’art. 29, comma 5, legge regionale 20 ottobre 2016, n. 24, che ha sostituito l'art. 10 della legge "
                                           "regionale n. 8 del 2015, a decorrere dall’11 novembre 2016.", "2016-11-11"),
    # the commi that the clause stands beside were added before it: l.r. Campania 28/2003, art. 6
    ("campania", "campania 2011-03-15 4", "Comma abrogato dall'articolo 1, comma 225, della legge regionale 15 marzo 2011, n. 4 come aggiunto dall'articolo 2, comma "
                                          "1, della legge regionale 29 dicembre 2005, n. 24.", "2011-03-15")])
def test_a_repeal_that_a_later_act_put_into_an_older_one_counts_from_the_later_act(model, region, act, note, day):
    assert model(region, act)(note) == (key(act), day, False)


def test_the_later_act_may_stand_after_the_name_of_a_letter(model):
    # l.r. Puglia 20/1999, l.r. Puglia 37/2014
    read = model("puglia", "puglia 2013-02-05 4", "puglia 2018-06-11 23")
    assert read("Abrogata dalla l.r.4/2013, art.27, comma 1, lett. ì bis, aggiunta dalla l.r. 23/2018, art. 5, comma 1.") == (key("puglia 2013-02-05 4"), "2018-06-11", False)
    assert read("Articolo abrogato dalla l.r.4/2013, art.27, comma 1, lett. ì undecies, aggiunta dalla l.r. 23/2018, art. 5, comma 1.") == (key("puglia 2013-02-05 4"), "2018-06-11", False)


def test_what_a_later_act_repeals_again_was_repealed_before(model):
    # l.r. Puglia 5/2010, art. 1: letter h) stood there from the start
    read = model("puglia", "puglia 2013-02-05 4", "puglia 2018-06-11 23")
    assert read("Articolo abrogato dall'art. 27 comma 1, lettera h), della Legge regionale 5 febbraio 2013, n. 4. successivamente è nuovamente abrogato dalla "
                "l.r.4/2013, art.27, comma 1, lett. ì nonies, aggiunta dalla l.r. 23/2018, art. 5, comma 1.") == (key("puglia 2013-02-05 4"), "2013-02-05", False)


@pytest.mark.parametrize("region, act, note", [
    # another rule's day: l.r. Lazio 30/1980; a term, and what the law still says: l.r. Lazio 4/1996, l.r. Marche 15/1984
    ("lazio", "lazio 2013-04-29 2", "(2) Legge abrogata dall'articolo 7, comma 14, lettera a), della legge regionale 29 aprile 2013, n. 2; al riguardo vedi il "
                                    "comma 1 del medesimo articolo 7 che istituisce le tasse sulle concessioni regionali (TCR) a decorrere dal 1° gennaio "
                                    "2014."),
    ("lazio", "lazio 2011-08-13 12", "(1a) Legge abrogata dall'articolo 1, comma 121, lettera a) della legge regionale 13 agosto 2011, n. 12; l'abrogazione "
                                     "decorre, ai sensi del comma 122 del medesimo articolo 1, dalla data di pubblicazione del primo BUR telematico ai sensi "
                                     "del presente articolo e comunque non oltre la data del 30 giugno 2012."),
    ("marche", "marche 2017-04-28 15", "ticoli 3 e 4 di questa legge, abrogata dalla l.r. 28 aprile 2017, n. 15, nel periodo intercorrente tra l'abrogazione "
                                       "medesima e l'entrata in vigore dei nuovi livelli essenziali di assistenza di cui alla deliberazione della Giunta "
                                       "regionale 26 giugno 2017, n. 716, segue i criteri e le modalità stabiliti da questa legge.\""),
    # the day of what the repeal leaves out, and of the repeal of one article: l.r. Piemonte 69/1978 and 16/1995
    ("piemonte", "piemonte 2016-11-17 23", "La legge è stata abrogata dalla lettera a) del comma 1 dell'articolo 44 della legge regionale 23 del 2016 ad "
                                           "esclusione dell'articolo 5 la cui abrogazione decorre dal 20/10/2017 data di entrata in vigore del r.r. 11/2017."),
    ("piemonte", "piemonte 2019-03-01 6", "La legge è stata abrogata dal comma 2 dell'articolo 22 della legge regionale 6 del 2019.L'abrogazione dell' art. 4 è "
                                          "differita al 1° luglio 2019 data di inizio della XI Legislatura"),
    # the day of the second act: l.r. Marche 35/1974 and 39/1982; a slip of the source, thirty years on: l.r. Sardegna 2/1949
    ("marche", "marche 1995-01-16 12", "Abrogata dall'art. 31, l.r. 16 gennaio 1995, n. 12, con effetto dalla data di entrata in vigore del nuovo Statuto della "
                                       "comunità montana, e dall'art. 1, l.r. 12 maggio 2003, n. 7."),
    ("marche", "marche 1995-04-13 52", "Abrogata dall'art. 20, l.r. 13 aprile 1995, n. 52, a far data dal giorno di entrata in vigore del nuovo statuto dell'ente "
                                       "regionale per le manifestazioni fieristiche e dall'art. 19, l.r. 24 novembre 2004, n. 24."),
    ("sardegna", "sardegna 1966-04-07 2", "Articolo abrogato dall'art. 4, primo comma, legge regionale 7 aprile 1966, n. 2, a decorrere dall'8 aprile 1996"),
    # a repeal that reaches back: the law was there until the act came: l.p. Trento 22/2021, l.r. Liguria 2/2006
    ("provincia.trento", "T 2024-08-05 9", "Articolo abrogato dall’art. 6 della l.p. 5 agosto 2024, n. 9 (che ha fatto retroagire l’abrogazione alla data del 1° "
                                           "gennaio 2024)."),
    ("liguria", "liguria 2021-02-24 1", "Articolo abrogato dall'art. 3 della L.R. 24 febbraio 2021, n. 1 a partire dal 1° gennaio 2021."),
    # no day at all: l.r. Campania 65/1980, l.r. Liguria 11/1982, l.r. Marche 41/1994
    ("campania", "campania 2007-10-23 11", "è abrogata dall'articolo 60, comma 1, lettera c) della legge regionale 23 ottobre 2007, n. 11: \"Legge per la "
                                           "dignità e la cittadinanza sociale. Attuazione della legge 8 novembre 2000, n. 328\" con decorrenza dall'entrata in "
                                           "vigore dei regolamenti di attuazione della medesima legge."),
    ("liguria", "liguria 2008-02-07 2", "Abrogata dall' art. 74 della L.R. 7 febbraio 2008, n. 2 , a decorrere dalla data di entrata in vigore di ogni singolo "
                                        "regolamento, in relazione alle materie in esso disciplinate. Tali regolamenti sono il n. 2 del 30 gennaio 2009, il n. "
                                        "3 del 13 marzo 2009"),
    ("marche", "marche 2012-07-23 23", "Abrogata dall'art. 21, l.r. 23 luglio 2012, n. 23. Ai sensi del comma 1 dell'art. 20, l.r. 23 luglio 2012, n. 23, le "
                                       "disposizioni della predetta legge si applicano a decorrere dall’anno 2013")])
def test_the_day_of_something_else_is_not_the_repeals(model, region, act, note):
    assert model(region, act)(note) == (key(act), act.split()[1], False)


# --- the day on which the act came into force: it repeals nothing before (tools/regions/in_force.py) ---

@pytest.mark.parametrize("region, act, in_force, note", [
    # a hundred and eighty days after its publication: l.r. Campania 51/1978
    ("campania", "campania 2007-02-27 3", "2007-09-15", "del 14 novembre 1978, è stato abrogata dall'articolo 87, comma 1, lettera a) della legge regionale 27 "
                                                        "febbraio 2007, n. 3: \"Disciplina dei lavori pubblici, dei servizi e delle forniture in Campania\"."),
    # its text says nothing, and was published on 13 April: l.r. Puglia 54/1981
    ("puglia", "puglia 2000-04-12 9", "2000-04-28", "Legge abrogata dalla l.r. 9/2000, art. 39"),
    # the act named before the words: l.r. Puglia 29/1990
    ("puglia", "puglia 2000-12-15 26", "2000-12-30", "L'art. 13, della l.r. 26/2000, ha abrogato la presente legge, con eccezione dell'art. 15. L'art. 15 è da "
                                                     "intendersi abrogato dall' art. 14 della l.r.23/2000."),
    # a repeal that reaches back: l.p. Trento 22/2021
    ("provincia.trento", "T 2024-08-05 9", "2024-08-06", "Articolo abrogato dall’art. 6 della l.p. 5 agosto 2024, n. 9 (che ha fatto retroagire l’abrogazione "
                                                         "alla data del 1° gennaio 2024).")])
def test_a_repeal_counts_from_the_day_on_which_its_act_came_into_force(model, region, act, in_force, note):
    assert model(region, act, in_force={act: in_force})(note) == (key(act), in_force, False)


@pytest.mark.parametrize("act, in_force, note, day", [
    # l.r. Sardegna 35/1956
    ("sardegna 1979-06-01 47", "1979-06-15", "Legge abrogata dall'art. 28, secondo comma e dall'art. 35, primo comma, legge regionale 1° giugno 1979, n. 47 a decorrere "
                                             "dal 1° gennaio 1980.", "1980-01-01"),
    # l.r. Sardegna 14/1986: on that day the act was published. It says "Con l'entrata in vigore della presente legge, sono abrogati", and not when that is
    ("sardegna 1991-07-23 26", "1991-08-09", "Legge abrogata dall'art. 30, comma 1, legge regionale 23 luglio 1991, n. 26, a decorrere dal 25 luglio 1991 (ai sensi "
                                             "dell'art. 30, comma 1, della medesima legge).", "1991-08-09")])
def test_the_day_that_a_note_gives_counts_where_the_act_was_in_force(model, act, in_force, note, day):
    assert model("sardegna", act, in_force={act: in_force})(note) == (key(act), day, False)


def test_a_repeal_put_into_an_older_act_counts_from_the_entry_into_force_of_the_later_one(model):
    # l.r. Lazio 21/1982
    act, later = "lazio 2015-11-16 15", "lazio 2017-08-14 9"
    read = model("lazio", act, later, in_force={act: "2015-11-18", later: "2017-08-17"})
    assert read("(2) Legge abrogata dall'articolo 2, comma 9ter, della legge regionale 16 novembre 2015, n. 15, come inserito dall'articolo 17, comma 84 della legge "
                "regionale 14 agosto 2017, n. 9") == (key(act), "2017-08-17", False)
    # nor does it count from a day before that one, whatever the note gives: l.r. Sardegna 2/2007, art. 25 (the second day of the later act is made up)
    act, later = "sardegna 2010-06-30 13", "sardegna 2018-08-02 30"
    for day in ("2018-08-10", "2018-08-24"):
        read = model("sardegna", act, later, in_force={act: "2010-07-03", later: day})
        assert read("Articolo abrogato dall’art. 16-ter, comma 7, legge regionale 30 giugno 2010, n. 13, come aggiunto dall’art. 15, comma 1, legge regionale 2 agosto "
                    "2018, n. 30, a decorrere dal 10 agosto 2018 (ai sensi di quanto stabilito dall’art. 19, comma 1, della medesima legge).") == (key(act), day, False)


def test_an_older_act_named_after_the_repeal_does_not_hide_the_day_of_the_reading(model, readings):
    # l.r. Campania 1/2000: the comma that l.r. 4/2011 repealed had been put in by l.r. 24/2005 (the reading and its day are made up)
    law, act, before = (key("campania " + x) for x in ("2000-01-07 1", "2011-03-15 4", "2005-12-29 24"))
    read = model("campania", law, act, before, in_force={act: "2011-03-17"})
    note = ("Comma abrogato dall'articolo 1, comma 225, della legge regionale 15 marzo 2011, n. 4 come aggiunto dall'articolo 2, comma 1, della legge regionale "
            "29 dicembre 2005, n. 24.")
    assert read(note, on(law, 2, "act-repealed")) == (act, "2011-03-17", False)
    readings({"law": law, "by": act, "clause": ["art_1", "com_225"], "words": "...", "from": "2012-01-01"})
    assert read(note, on(law, 2, "act-repealed")) == (act, "2012-01-01", False)


@pytest.mark.parametrize("act, waited, day, note", [
    # l.r. Lazio 21/1993, art. 27, and l.r. Lazio 27/1993
    ("lazio 2008-02-01 1", "regolamento.regionale.lazio:2008-04-23;6", "2008-05-08",
     "Articolo abrogato dall'articolo 9, comma 1, lettera b) della legge regionale 1° febbraio 2008, n. 1; ai sensi del comma 2 del medesimo articolo 9 l'abrogazione decorre "
     "dalla data di entrata in vigore del regolamento regionale del 23 aprile 2008, n. 6, pubblicato sul BUR del 7 maggio 2008, n. 17"),
    ("lazio 2004-12-06 17", "regolamento.regionale.lazio:2005-04-14;5", "2005-05-01",
     "(2) Legge abrogata dalla data di entrata in vigore del regolamento di cui all'articolo 7 della legge regionale 6 dicembre 2004, n. 17 , fatto salvo quanto previsto "
     "dall'articolo 39, comma 2 della medesima legge regionale. (vedi regolamento del 14 aprile 2005, n. 5)")])
def test_a_repeal_that_waits_for_an_act_counts_from_its_entry_into_force(model, act, waited, day, note):
    assert model("lazio", act, waited, in_force={act: act.split()[1], waited: day})(note) == (key(act), day, False)


def test_a_repeal_that_waits_for_an_act_named_by_number_and_day_counts_from_its_entry_into_force(model):
    # l.r. Calabria 37/2015, art. 1 (the day on which the regulation came into force is made up: the source does not hold it)
    act, waited = "calabria 2020-09-17 16", "regolamento.regionale.calabria:2021-01-04;1"
    note = "Articolo abrogato dall’art. 18, comma 2, l.r. 17 settembre 2020, n. 16, a decorrere dalla data di entrata in vigore del regolamento regionale di attuazione n. 1 del 04 gennaio 2021"
    assert model("calabria", act, waited, in_force={waited: "2021-01-05"})(note) == (key(act), "2021-01-05", False)


def test_the_citing_words_stand_from_the_day_on_which_the_act_that_wrote_them_came_into_force(model, tmp_path, monkeypatch):
    # l.r. Marche 15/2013, art. 9, comma 4: l.r. 35/2020 changed it, and repealed art. 3, which it cites. They did not break later for certain
    law, act = key("marche 2013-06-25 15"), key("marche 2020-07-30 35")
    commi = [{"e": "c4", "notes": ["Così modificato dall'art. 6, l.r. 30 luglio 2020, n. 35."]}, {"e": "c5"}]
    with gzip.open(tmp_path / "marche.jsonl.gz", "wt", encoding="utf-8") as o:
        o.write(json.dumps({"key": law, "parts": [{"articles": [{"e": "art9", "c": commi}]}]}) + "\n")
    monkeypatch.setattr(RF.common, "models", lambda: [str(tmp_path / "marche.jsonl.gz")])
    model("marche", law, act, in_force={law: "2013-07-19", act: "2020-08-21"})
    dates = RF.note_dates()
    assert RF.written(dict(citing=law, art_e="art9", comma_e="c4", target=law), dates) == "2020-08-21"
    assert RF.written(dict(citing=law, art_e="art9", comma_e="c5", target=law), dates) == "2013-07-19"
    # the repeal of a state act counts from the date of the act that repealed it, and so do the words that cite it
    assert RF.written(dict(citing=law, art_e="art9", comma_e="c4", target="legge:1990-08-07;241"), dates) == "2020-07-30"
    assert RF.written(dict(citing=law, art_e="art9", comma_e="c5", target="legge:1990-08-07;241"), dates) == "2013-06-25"


def test_a_day_that_does_not_exist_is_no_day(model):
    # a slip of the note on l.r. Emilia-Romagna 24/2003, art. 19 ter
    model("emilia.romagna", "emilia.romagna 2018-07-27 13")
    assert RF.day_of(RF._DATE.search("(aggiunto da art. 32 L.R. 32 luglio 2018, n. 13)"), "emilia.romagna") is None


def test_a_decree_of_trento_that_wrote_the_citing_words_counts_from_its_entry_into_force(model, tmp_path, monkeypatch):
    # d.P.G.P. 13-31/Leg of 2000, art. 1, and its art. 11 (a made-up note: one date and number may stand for a law and for a decree)
    law, act = "decreto.presidente.giunta.provinciale.provincia.trento:2000-06-29;13-31/Leg", "decreto.presidente.provincia.provincia.trento:2012-12-20;25-100/Leg"
    commi = [{"e": "c1", "notes": ["Articolo così modificato dall'art. 11 del d.p.p. 20 dicembre 2012, n. 25-100/Leg."]},
             {"e": "c2", "notes": ["Articolo così modificato dall'art. 11 della l.p. 20 dicembre 2012, n. 25."]}]
    with gzip.open(tmp_path / "provincia.trento.jsonl.gz", "wt", encoding="utf-8") as o:
        o.write(json.dumps({"key": law, "parts": [{"articles": [{"e": "art1", "c": commi}]}]}) + "\n")
    monkeypatch.setattr(RF.common, "models", lambda: [str(tmp_path / "provincia.trento.jsonl.gz")])
    model("provincia.trento", law, act, "T 2012-12-20 25", in_force={law: "2000-08-02", act: "2013-01-11", "T 2012-12-20 25": "2012-12-21"})
    dates = RF.note_dates()
    assert [RF.written(dict(citing=law, art_e="art1", comma_e=c, target=law), dates) for c in ("c1", "c2")] == ["2013-01-11", "2012-12-21"]


# --- Trento ---

def test_a_decree_of_trento_with_a_plain_number(model):
    # since 2026 its decrees have no second number: d.p.p. 17-124/Leg of 2008, and art. 7 of 15-68/Leg of 2017
    school, homes = ("decreto.presidente.provincia.provincia.trento:" + x for x in ("2026-11-30;66", "2026-04-27;10"))
    read = model("provincia.trento", school, homes, "decreto.presidente.provincia.provincia.trento:2008-10-01;42-149/Leg")
    assert read("Regolamento abrogato dall’art. 23 del d.p.p. 30 novembre 2026, n. 66. Il richiamo a tale regolamento nella normativa provinciale si intende "
                "riferito al corrispondente contenuto del nuovo decreto.") == (school, "2026-11-30", False)
    assert read("Articolo abrogato dall’art. 7 del d.p.p. 27 aprile 2026, n. 10.") == (homes, "2026-04-27", False)
    # the first number alone is not the decree's name: "n. 42-149/Leg" is not decree 42
    assert read("Articoli abrogati dall'art. 39 del d.p.p. 1 ottobre 2008, n. 42.") == (None, "2008-10-01", False)


# --- a note with a wrong day or number: the act whose own text repeals the law ---

def on(target, n, result="article-repealed"):
    """A finding on the article n of a law, or on a law that is repealed whole."""
    return {"target": key(target), "d": [n, 0, 0, 0] if n else None, "result": result}


FINPUGLIA = ("puglia 2008-05-21 7", "Sono abrogate le seguenti disposizioni: a) il comma 51, relativo alla razionalizzazione delle partecipazioni regionali, dellarticolo 3 "
             "della legge regionale 31 dicembre 2007, n. 40; b) larticolo 34 (Disposizioni per il personale della FINPUGLIA s.p.a.) della legge regionale 19 febbraio "
             "2008, n. 1 (Disposizioni integrative e modifiche della l.r. 40/2007 e prima variazione al bilancio di previsione per l\u2019esercizio finanziario 2008).")
FINPUGLIA_NOTE = "articolo abrogato dall\u2019art. 2 , lettera b), l.r. 25 maggio 2008, n. 7"
STUDY = ("toscana 2002-07-26 32", "Dalla data di entrata in vigore del regolamento di cui all' articolo 32, sono abrogate le seguenti disposizioni e leggi:"
         "\na)\nlegge regionale 19 giugno 1981, n. 53 (Interventi per il diritto allo studio);")


@pytest.mark.parametrize("region, target, acts, note, day", [
    # the law is of 21 May (its bulletin is of the 23rd), and it is the only one of its number and year
    ("puglia", "puglia 2008-02-19 1", [FINPUGLIA], FINPUGLIA_NOTE, "2008-05-21"),
    ("toscana", "toscana 1981-06-19 53", [STUDY], "[Abrogata con l.r. 22 luglio 2002, n. 32, art.33 ]", "2002-07-26"),
    # the number is another's
    ("umbria", "umbria 1998-11-25 41", [("umbria 2018-02-14 1", "Salvo quanto previsto all'articolo 49, comma 9, sono e restano abrogate le norme contrarie e "
     "incompatibili con la presente legge, quali:\ng) legge regionale 25 novembre 1998, n. 41 (Norme in materia di politiche regionali del lavoro")],
     "Abrogazione da: Articolo 50 Comma 1 Lettera g legge Regione Umbria 14 febbraio 2018, n. 2", "2018-02-14"),
    # another law of that day repeals other texts
    ("calabria", "calabria 1985-04-05 15", [("calabria 2002-03-15 13", "Sono abrogate la legge regionale 13 marzo 1979, n. 4, la legge 5 aprile 1985, n. 15 e "
     "la legge regionale 12 agosto 1996, n. 23 e loro successive modificazioni e integrazioni."), "calabria 2002-03-15 14"],
     "Legge abrogata dall\u2019art. 13 della L.R. 15 marzo 2002, n. 10", "2002-03-15"),
    # the day is of one law and the number of another
    ("lazio", "lazio 1978-05-29 22", [("lazio 2019-02-22 2", "Sono o restano abrogate le seguenti disposizioni:\na) la legge regionale 29 maggio 1978, n. 22 (Norme"),
     "lazio 2019-11-06 22"],
     "(2) Legge abrogata dall'articolo 24, comma 1, lettera a), della legge regionale 22 febbraio 2019, n. 22", "2019-02-22"),
    # an act with its year and no day, one that no word of the kind leads to, and a misspelt repeal
    ("lazio", "lazio 1991-10-21 68", [("lazio 2003-07-31 23", "Dalla data di entrata in vigore della presente legge \u00e8 abrogata la legge regionale 21 ottobre "
     "1991, n. 68 (Interventi regionali nel settore dell\u2019emigrazione) e successive modifiche, fatto salvo quanto previsto in via transitoria dall\u2019articolo 14.")],
     "(2) Legge abrogata dall'articolo 14 della legge regionale 2003, n. 23. L'articolo 14 della medesima l.r. 23/2003 prevede", "2003-07-31"),
    ("puglia", "puglia 1995-02-20 3", [("puglia 2000-09-25 13", "La legge regionale 20 febbraio 1995, n. 3 \u00abProcedure per lattuazione del Programma Operativo "
     "1994-1999\u00bb \u00e8 abrogata. Resta applicabile ai rapporti sorti nel periodo della sua vigenza e per lesecuzione dei relativi impegni di spesa.")],
     "Pubblicata nel B.U. R. Puglia 6 marzo 1995, n. 26 Abrogata dalla 13/2000, art. 57", "2000-09-25"),
    ("lazio", "lazio 1990-02-16 17", [("lazio 2008-07-14 10", "Sono o restano abrogate le seguenti disposizioni:\na) la legge regionale 16 febbraio 1990, n. 17 "
     "(Provvidenze a favore degli immigrati da paesi extracomunitari);")],
     "(2) Legge abroagata dall'articolo 29, comma 1, lettera a) della legge regionale 14 luglio 2008, n. 10.", "2008-07-14"),
    # a regulation and a law of the same day and number
    ("puglia", "regolamento.regionale.puglia:2006-10-16;17", [("regolamento.regionale.puglia:2025-03-10;1", "E\u2019 abrogato il Regolamento Regionale n. 17 del 16 "
     "ottobre 2006 denominato"), "puglia 2025-03-10 1"],
     " nota sul titolo: Regolamento abrogato in seguito all'emanazione del regolamento n. 1 del 10 marzo 2025]", "2025-03-10"),
    # the day that the note gives for the repeal stays
    ("sardegna", "sardegna 1963-07-05 14", [("sardegna 2021-06-21 14", "Sono abrogate:\na) la legge regionale 5 luglio 1963, n. 14 (Istituzione")],
     "Legge abrogata all\u2019art. 3, comma 1, lettera a), legge regionale 21 giugno 2021, n. 14, a decorrere dal 22 giugno 2021 (ai sensi dell\u2019art. 4, "
     "comma 1, della medesima legge).", "2021-06-22"),
    # a slip in the year, which the day of the repeal gives away
    ("sardegna", "sardegna 1998-06-23 18", [("sardegna 2015-05-11 11", "\u00c8 abrogata la legge regionale 23 luglio 1998, n. 18 (Nuove norme per l'esercizio "
     "dell'agriturismo - Abrogazione della legge regionale 20 giugno 1986, n. 32")],
     "Il presente provvedimento \u00e8 stato abrogato dall'art. 33, comma 1, L.R. 1 maggio 2016, n. 11, a decorrere dal 12 agosto 2015 (ai sensi di quanto stabilito "
     "dall'art. 36, comma , della medesima legge).", "2015-08-12"),
])
def test_a_note_with_a_slip_is_settled_by_the_text_of_the_repealing_act(model, region, target, acts, note, day):
    read = model(region, target, *acts)
    assert read(note, on(target, 34) if note.startswith("articolo") else on(target, None, "act-repealed")) == (key(acts[0][0]), day, False)


def test_an_act_found_by_its_clause_repeals_from_the_day_on_which_it_came_into_force(model):
    # l.r. Puglia 1/2008, art. 34: published on 23 May
    read = model("puglia", "puglia 2008-02-19 1", FINPUGLIA, in_force={FINPUGLIA[0]: "2008-06-07"})
    assert read(FINPUGLIA_NOTE, on("puglia 2008-02-19 1", 34)) == (key(FINPUGLIA[0]), "2008-06-07", False)


def test_the_acts_named_before_the_last_repeal_do_not_count(model):
    # l.r. Lazio 17/1995, art. 42 bis: the number of the second act is cut. The clause of the first is made up
    note = "Articolo dapprima aggiunto dall'art. 2, L.R. 13 febbraio 2009, n. 1 e poi abrogato dall'art. 11, comma 2, lettera a), L.R. 16 marzo 2015, n."
    before = "lazio 2009-02-13 1", "L\u2019articolo 42bis della l.r. 17/1995 \u00e8 abrogato."
    now = ("lazio 2015-03-16 4", "Fatto salvo quanto disposto dall\u2019articolo 10, comma 2, dalla data di esecutivit\u00e0 della deliberazione di cui all\u2019articolo 8, sono o "
           "restano abrogate le disposizioni e gli atti incompatibili con le disposizioni di cui alla presente legge ed, in particolare: a) gli articoli 42 e 42bis "
           "della l.r. 17/1995 e successive modifiche;")
    read = model("lazio", "statuto.regionale.liguria:1971-05-22", "lazio 1995-05-02 17", before, now)  # the statute's key has no number
    assert read(note, on("lazio 1995-05-02 17", 42)) == (key("lazio 2015-03-16 4"), "2015-03-16", False)


@pytest.mark.parametrize("acts, note, day", [
    # no act of that number or day names the law in a comma that repeals (made up)
    ([("puglia 2008-05-21 7", "Al comma 2 dell\u2019articolo 34 della l.r. 1/2008, le parole: \u201cai sensi dell\u2019articolo 2\u201d, sono soppresse.")],
     FINPUGLIA_NOTE, "2008-05-25"),
    # the "l.r. 1/2008" of another Region's law (made up)
    ([("basilicata 2008-05-21 7", FINPUGLIA[1])], FINPUGLIA_NOTE, "2008-05-25"),
    # two acts fit (the second made up)
    ([FINPUGLIA, ("puglia 2008-05-25 6", "L\u2019articolo 34 della l.r. 1/2008 \u00e8 abrogato.")], FINPUGLIA_NOTE, "2008-05-25"),
    # the note tells of no repeal, or of that of another law (both made up)
    ([FINPUGLIA], FINPUGLIA_NOTE.replace("abrogato", "sostituito"), None),
    ([FINPUGLIA], "Vedi l'art. 2 della L.R. 25 maggio 2008, n. 6, il quale ha in pari tempo abrogato la citata L.R. n. 7/2008).", None),
])
def test_a_slip_that_no_text_settles_leaves_the_act_unnamed(model, acts, note, day):
    read = model("puglia", "puglia 2008-02-19 1", *acts)
    assert read(note, on("puglia 2008-02-19 1", 34)) == (None, day, False)


def test_the_first_of_several_repeals_counts_where_only_a_later_act_is_held(model):
    # l.r. Basilicata 32/1977: the text of l.r. 21/1985 is not held
    note = ("legge totalmente abrogata dapprima dall’art. 19, L.R. 27 aprile 1985, n. 21; in seguito dall’art. 12, L.R. 12 agosto 1986, n. 16 ed infine dall’art. 12, "
            "L.R. 25 gennaio 1993, n. 5.")
    last = ("basilicata 1993-01-25 5", "[Sono abrogate la L.R. 23 agosto 1977, n. 32, la L.R. 14 agosto 1981, n. 27, la L.R. 17 aprile 1985, n. 21 e la L.R. 12 agosto "
            "1986, n. 16.]")
    assert model("basilicata", "basilicata 1977-08-23 32", last)(note, on("basilicata 1977-08-23 32", None, "act-repealed")) == (None, "1985-04-27", False)


def test_a_note_that_names_its_act_well_is_not_searched_again(model):
    # another act of that day repeals the article too (made up): a search by the day would find two acts, and so none
    building = "liguria 2017-06-28 15", "Gli articoli 45, 46, 47, 49, 50 e 51 della l.r. 16/2008 e successive modificazioni e integrazioni, sono abrogati."
    read = model("liguria", "liguria 2008-06-06 16", ("liguria 2017-06-28 14", "L\u2019articolo 45 della l.r. 16/2008 \u00e8 abrogato."), building)
    assert read("Articolo abrogato dall'art. 30 della L.R. 28 giugno 2017, n. 15.", on("liguria 2008-06-06 16", 45)) == (key("liguria 2017-06-28 15"), "2017-06-28", False)


def test_a_law_and_a_regulation_of_one_number_are_two_acts(model):
    # r.r. Lazio 1/2002, art. 559, repeals the regulation of 10 May 2001, n. 10, and the note is on the law of that day and number: neither the "1" of
    # "1 ottobre 2002" nor the clause makes it the act that repealed the law
    note = "Articolo abrogato a decorrere dalla data del 1 ottobre 2002 per il personale regionale in servizio presso la Giunta regionale e dalla data del 15 marzo 2003 per"
    clause = ("Dalla data di entrata in vigore del presente regolamento sono abrogati:\ni) regolamento regionale 10 maggio 2001, n. 10 \u00abRegolamento di attuazione "
              "dell'Art. 22, comma 8, della legge")
    read = model("lazio", "lazio 2001-05-10 10", ("regolamento.regionale.lazio:2002-09-06;1", clause))
    assert read(note, on("lazio 2001-05-10 10", 12))[0] is None
    # a slip in the number (made up): the clause settles it for the regulation, and not for the law
    slip = "abrogat{} dal regolamento regionale 6 settembre 2002, n. 11."
    assert read("Legge " + slip.format("a"), on("lazio 2001-05-10 10", None, "act-repealed")) == (None, "2002-09-06", False)
    assert read("Regolamento " + slip.format("o"), on("regolamento.regionale.lazio:2001-05-10;10", None, "act-repealed")) == (
        "regolamento.regionale.lazio:2002-09-06;1", "2002-09-06", False)


# --- how much of a note is kept ---

STAFF = ("Articolo abrogato a decorrere dalla data del 1 ottobre 2002 per il personale regionale in servizio presso la Giunta regionale e dalla data del 15 marzo 2003 "
         "per il personale regionale in servizio presso il Consiglio regionale, ai sensi dell'articolo 43, comma 1 della legge regionale 18 febbraio 2002, n.6")


@pytest.mark.parametrize("status, where", [("live", "article"), ("repealed", "article"), ("live", "comma"), ("live", "left out")])
def test_the_index_keeps_a_note_as_far_as_the_act_it_names_and_no_longer_than_500_characters(model, status, where):
    def kept(note):
        comma = {"n": "1.", "e": "com_1", "t": "Testo.", "r": [], **({"x": True, "notes": [note]} if where == "comma" else {})}
        art = {"e": "art_12", "n": "Art. 12", "d": [12, 0, 0, 0], "h": "", "c": [comma], **({"x": True, "note": note} if where == "article" else {})}
        part = {"name": "", "articles": [art], **({"gone": [[12, 14, note]]} if where == "left out" else {})}
        a = RI.act_of({"key": key("lazio 1997-05-22 11"), "date": "1997-05-22", "number": "11", "title": "", "status": status, "status_note": "", "parts": [part]})
        articles = a.parts[0][1]
        return {"article": articles[(12, 0, 0, 0)][2], "comma": articles[(12, 0, 0, 0)][3].get((1, 1)), "left out": articles.get((13, 0, 0, 0), (0, 0, ""))[2]}[where]
    # l.r. Lazio 11/1997, art. 12: the act stands 270 characters after the repeal
    assert model("lazio", "lazio 1997-05-22 11", "lazio 2002-02-18 6")(kept(STAFF)) == (key("lazio 2002-02-18 6"), "2003-03-15", False)
    longer = STAFF + " come modificata" * 20
    assert kept(longer) == longer[:500] != longer


def test_the_part_kept_of_a_note_on_two_repeals_is_the_one_that_names_them():
    # r.r. Puglia 1/1983: the last "abrogato" of the note is of another law
    note = ("Vedi anche l'art. 50, comma 2, L.R. 10 luglio 2006, n. 19. Il presente regolamento \u00e8 stato abrogato sia dall'art. 48, comma 2, L.R. 25 agosto 2003, n. 17, a "
            "decorrere dall'entrata in vigore del regolamento previsto dall'art. 43 della stessa legge (vedi anche, per le norme transitorie, il comma 3 del suddetto art. 48), "
            "che dall'art. 70, comma 5, lettera b), L.R. 10 luglio 2006, n. 19, a decorrere dall'entrata in vigore del regolamento previsto dall'art. 64 della stessa legge (vedi "
            "anche, per le norme transitorie, il comma 6 del suddetto art. 70; il comma 3 del medesimo articolo ha in pari tempo abrogato la citata L.R. n. 17/2003).")
    kept = RI.repeal_part(note)
    assert "abrogato sia dall'art. 48" in kept and "dall'art. 70, comma 5" in kept


# --- the clause of the repealing act, for one article ---

@pytest.mark.parametrize("clause, n, result, named", [
    # l.r. Puglia 5/2010, art. 10, c. 1, on l.r. 20/2004: "a esclusione degli articoli 17 e 18"
    ("E\u2019 abrogata la l.r. 20/2004 e successive modifiche e integrazioni, a esclusione degli articoli 17 e 18, nonch\u00e9 tutte le disposizioni incompatibili con le "
     "presenti disposizioni.", 17, "article-repealed", False),
    ("L'articolo 12 della l.r. 4 novembre 2004, n. 20 \u00e8 abrogato.", 10, "article-repealed", False),
    ("L'articolo 12 della l.r. 4 novembre 2004, n. 20 \u00e8 abrogato.", 12, "article-repealed", True),
    ("L'articolo 12 della l.r. 4 novembre 2004, n. 20 \u00e8 abrogato.", 12, "comma-repealed", True),
    ("E\u2019 abrogata la l.r. 20/2004 e successive modifiche e integrazioni.", 10, "article-repealed", True),
    # the note is the law's own, whatever article is cited
    ("E\u2019 abrogata la l.r. 20/2004 e successive modifiche e integrazioni, a esclusione degli articoli 17 e 18, nonch\u00e9 tutte le disposizioni incompatibili con le "
     "presenti disposizioni.", 3, "act-repealed", True),
])
def test_the_clause_must_reach_the_article(model, clause, n, result, named):
    note = "Articolo abrogato dalla l. .r. 5/2010, art. 10, comma 1."
    law, act = "puglia 2004-11-04 20", "puglia 2010-02-25 5"
    assert model("puglia", law, (act, clause))(note, on(law, n, result)) == ((key(act), "2010-02-25", False) if named else (None, None, False))


# --- the texts whose repealing act was read one by one: data/region-repealing-acts.json ---

EGOV = ("sardegna 1998-12-24 36", "L'articolo 8 della legge regionale 24 ottobre 1988, n. 33, \u00e8 abrogato.")


@pytest.fixture
def readings(tmp_path, monkeypatch):
    """The readings of a file with these entries."""
    def set_up(*entries):
        path = tmp_path / "acts.json"
        path.write_text(json.dumps({"about": "", "acts": list(entries)}), encoding="utf-8")
        monkeypatch.setattr(RA, "READ", RA.load(str(path)))
    return set_up


def test_the_shape_of_the_file():
    doc = json.load(open(RA.ACTS, encoding="utf-8"))
    acts, key_of, day = doc["acts"], re.compile(r"(?:legge|regolamento|decreto)\.[a-z.]+:\d{4}-\d\d-\d\d;\d+(?:-\d+/\w+)?"), re.compile(r"\d{4}-\d\d-\d\d")
    assert len(acts) > 200 and len(doc["about"]) > 500 and doc["judged_by"] == "Claude (AI), not a person" and day.fullmatch(doc["read_on"])
    for e in acts:
        assert set(e) <= {"law", "articles", "commi", "whole", "by", "clause", "words", "from", "why"} and {"law", "by", "clause"} <= set(e), e
        assert all(key_of.fullmatch(k) for k in (e["law"], e["by"]) if k), e
        assert all(isinstance(n, int) and n >= 0 for x in e.get("articles", []) + e.get("commi", []) for n in x) and all(len(c) == 2 for c in e.get("commi", [])), e
        assert all(len(a) == 2 or len(a) == 4 and any(a[2:]) for a in e.get("articles", [])), e
        assert e.get("whole", True) is True and not (e.get("commi") and (len(e["articles"]) > 1 or "whole" in e)), e
        assert "from" not in e or day.fullmatch(e["from"]) and (not e["by"] or e["from"] >= RA._DAY.search(e["by"])[1]), e
        assert bool(e["clause"]) == bool(e.get("words")) and (e["clause"] is None or len(e["clause"]) == 2 and e["by"]), e
        # what no clause shows needs a reason, and so does a day that the words do not give
        assert e.get("why") or e["clause"] and ("from" not in e or e["from"][:4] in e["words"]), e
    order = [(e["law"], e.get("articles", []), e.get("commi", [])) for e in acts]
    assert order == sorted(order)
    assert len(RA.load()) == sum(len(e.get("articles") or [None]) * len(e.get("commi") or [None]) + (e.get("whole", False) and "articles" in e) for e in acts)  # no text twice


def test_a_reading_names_the_act_that_the_note_does_not(model, readings):
    # l.r. Sardegna 33/1988, art. 8: the note says "legge regionale 24 dicembre 1988, n. 36", and the law is of 1998
    note = "Articolo abrogato dall'art. 9, L.R. 24 dicembre 1988, n. 36, a decorrere dalla sua entrata in vigore."
    law, act = key("sardegna 1988-10-24 33"), key(EGOV[0])
    read = model("sardegna", "sardegna 1988-10-24 33", EGOV)
    assert read(note, on("sardegna 1988-10-24 33", 8))[0] is None
    readings({"law": law, "articles": [[8, 0]], "by": act, "clause": ["art_1", "com_0"], "words": "L'articolo 8 della legge regionale 24 ottobre 1988, n. 33, \u00e8 abrogato"})
    assert read(note, on("sardegna 1988-10-24 33", 8)) == (act, "1998-12-24", False)
    assert read(note, on("sardegna 1988-10-24 33", 9))[0] is None  # another article


def test_a_reading_on_a_law_leaves_an_article_repealed_before_it_to_its_own_note(model, readings):
    # l.r. Basilicata 18/1991, art. 7
    law, act, before = (key("basilicata " + x) for x in ("1991-09-09 18", "1998-07-27 22", "1997-09-03 45"))
    read = model("basilicata", law, act, before)
    readings({"law": law, "by": act, "clause": ["art_35", "art_35__com_1"], "words": "..."})
    RF.F.refs.IX["acts"][law].note = "legge abrogata."
    assert read("legge abrogata.", on(law, 8, "act-repealed"))[0] == act
    assert read("articolo abrogato dall'art. 10, L.R. 3 settembre 1997, n. 45;", on(law, 7, "act-repealed"))[0] == before


def test_the_day_of_a_reading_is_the_one_from_which_the_repeal_took_effect(model, readings):
    # l.r. Puglia 49/1981: the act of 2006 repeals it from the entry into force of its regulation
    law, act = key("puglia 1981-08-31 49"), key("puglia 2006-07-10 19")
    readings({"law": law, "by": act, "clause": ["art_70", "com_5"], "words": "...", "from": "2007-01-18"})
    assert model("puglia", law, act)("", on("puglia 1981-08-31 49", None, "act-repealed")) == (act, "2007-01-18", False)


def test_a_reading_counts_from_the_entry_into_force_of_the_act_or_from_a_later_day_of_its_own(model, readings):
    # l.r. Sardegna 33/1988, art. 8 (the days of the other two are made up)
    law, act = key("sardegna 1988-10-24 33"), key(EGOV[0])
    entry = {"law": law, "by": act, "clause": ["art_1", "com_0"], "words": "..."}
    readings({**entry, "articles": [[8, 0]]}, {**entry, "articles": [[9, 0]], "from": "1999-06-30"}, {**entry, "articles": [[10, 0]], "from": "1998-12-01"})
    read = model("sardegna", law, EGOV, in_force={act: "1999-01-08"})
    assert [read("", on(law, n)) for n in (8, 9, 10)] == [(act, "1999-01-08", False), (act, "1999-06-30", False), (act, "1999-01-08", False)]


def test_a_note_on_an_article_that_tells_the_same_repeal_has_the_day_of_the_law(model, readings):
    # l.r. Puglia 17/1977: "Legge abrogata" stands on each article, in other words than on the law. The repeal waits for the budget law of 2002 (the
    # day on which its act came into force is made up: the source does not give it)
    law, act, before = (key("puglia " + x) for x in ("1977-05-30 17", "2001-11-16 28", "1985-04-10 15"))
    read, note = model("puglia", law, act, before, in_force={act: "2002-01-01"}), "Legge abrogata dalla l.r. 28/2001, art. 115"
    assert read(note, on(law, 36, "act-repealed")) == (act, "2002-01-01", False)
    readings({"law": law, "by": act, "clause": ["art_115", "com_1"], "words": "...", "from": "2002-05-21"})
    assert read(note, on(law, 36, "act-repealed")) == (act, "2002-05-21", False)
    assert read(note + ", a decorrere dal 1\u00b0 gennaio 2003", on(law, 36, "act-repealed"))[1] == "2003-01-01"  # a day of its own (made up)
    assert read("Articolo abrogato dalla l.r. 15/85, art. 22", on(law, 36, "act-repealed")) == (before, "1985-04-10", False)  # another act (made up)
    readings({"law": law, "by": act, "clause": ["art_115", "com_1"], "words": "..."})  # one that gives no day leaves the day of the act (made up)
    assert read(note, on(law, 36, "act-repealed")) == (act, "2002-01-01", False)


TOGETHER = ("Legge abrogata dal combinato disposto dell'art. 62 della l.p. 28 marzo 2003, n. 4 e dell'art. 84 e allegato A, n. 23 della l.p. 27 dicembre 2010, n. 27.",
            "1981-08-31;17", ("2003-03-28;4", "2010-12-27;27"))


def test_a_law_that_several_acts_repealed_by_parts(model, readings):
    # l.p. Trento 17/1981: art. 62 of l.p. 4/2003 repealed it but for art. 50, and l.p. 27/2010 art. 50. The note names both, and tells them not apart
    note, law, first, last = TOGETHER[0], *(f"{LAW['T']}:{x}" for x in (TOGETHER[1], *TOGETHER[2]))
    own = "Articolo abrogato dall\u2019art. 12 della l.p. 3 settembre 1993, n. 23."
    read = model("provincia.trento", law, first, last, f"{LAW['T']}:1993-09-03;23")
    RF.F.refs.IX["acts"][law].note = note
    for d in (12, None):
        assert read(note, on(law, d, "act-repealed")) == (None, None, False)
    readings({"law": law, "articles": [[12, 0], [16, 2]], "by": first, "clause": None, "words": "", "from": "2003-12-09"},
             {"law": law, "articles": [[50, 0]], "whole": True, "by": last, "clause": None, "words": ""})
    assert read(note, on(law, 12, "act-repealed")) == (first, "2003-12-09", False)
    assert read(note, on(law, 50, "act-repealed"))[0] == last
    assert read(note, {**on(law, 16, "act-repealed"), "d": [16, 2, 0, 0]})[0] == first
    assert read(note, on(law, None, "act-repealed")) == (last, "2010-12-27", False)
    assert read(note, on(law, 9, "act-repealed"))[0] is None  # nobody has read which of the two it was
    assert read(own, on(law, 7, "act-repealed"))[0] == f"{LAW['T']}:1993-09-03;23"


def test_two_articles_of_one_act_repealed_together(model):
    # l.r. Marche 22/2011
    act = key("marche 2023-11-30 19")
    read = model("marche", "marche 2011-11-23 22", act)
    assert read("Abrogata per il combinato disposto degli artt. 35 e 36, l.r. 30 novembre 2023, n. 19, dall'1 gennaio 2024.", on("marche 2011-11-23 22", 3, "act-repealed")) \
        == (act, "2024-01-01", False)
    act = f"{LAW['T']}:2010-12-27;27"  # the note is made up: Trento writes so where two acts repealed by parts
    assert model("provincia.trento", act)("Legge abrogata dal combinato disposto dell'art. 62 e dell'art. 84 della l.p. 27 dicembre 2010, n. 27.") == (act, "2010-12-27", False)


def test_an_act_that_repealed_a_part_of_the_law_names_it_as_its_own_repeal(model, readings):
    # l.p. Trento 15/2007, art. 28, comma 4: "Le domande per la concessione di agevolazioni presentate ai sensi della legge provinciale n. 12 del 1987 prima
    # della data dell'abrogazione prevista con le modalit\u00e0 di cui al comma 2 ..."
    note = ("Legge abrogata dal combinato disposto dell'art. 12 del d.p.p. 16 ottobre 2012, n. 22-97/Leg, ai sensi dell'art. 28 della l.p. 3 ottobre 2007, n. 15, "
            "e dell'art. 37 della l.p. 19 giugno 2008, n. 6.")
    law, by, power, later = (f"{LAW['T']}:{x}" for x in ("1987-07-30;12", "2008-06-19;6", "2007-10-03;15", "2009-01-01;1"))
    decree = "decreto.presidente.provincia.provincia.trento:2012-10-16;22-97/Leg"
    model("provincia.trento", law, by, power, later, decree)(note)
    readings({"law": law, "whole": True, "by": decree, "clause": None, "words": ""}, {"law": law, "articles": [[2, 0]], "by": decree, "clause": None, "words": ""})
    RF.F.refs.IX["acts"][law].note = note
    for citing, d, own in ((power, None, True), (by, None, True), (decree, None, True), (later, None, False), (by, 2, False)):
        assert RF.own_clause({**on(law, d, "act-repealed"), "citing": citing, "detail": note, "article": "Art. 28", "comma": "4", "art_e": "a", "comma_e": "c"}) == own, (citing, d)


def test_a_reading_on_a_comma(model, readings):
    law, a, b = key("lazio 2016-12-31 17"), key("lazio 2017-08-14 9"), key("lazio 2024-04-30 4")
    readings({"law": law, "articles": [[3, 0]], "commi": [[2, 1]], "by": a, "clause": None, "words": ""}, {"law": law, "articles": [[3, 0]], "by": b, "clause": None, "words": ""})
    read = model("lazio", law, a, b)
    assert read("", {**on(law, 3, "comma-repealed"), "target_comma": [2, 1]})[0] == a
    assert read("", {**on(law, 3, "comma-repealed"), "target_comma": [4, 1]})[0] == b


def test_a_text_read_with_no_act_found_has_none(model, readings):
    # l.r. Lazio 1/1986, art. 8: annulled by the Constitutional Court
    law = key("lazio 1986-01-03 1")
    note = "Articolo dichiarato costituzionalmente illegittimo con sentenza della Corte Costituzionale del 31 maggio 2018, n. 113"
    readings({"law": law, "articles": [[8, 0]], "by": None, "from": "2018-05-31", "why": "Annulled by the Constitutional Court, judgment no. 113 of 2018."})
    assert model("lazio", law)(note, on(law, 8)) == (None, "2018-05-31", False)


def test_a_reading_whose_words_do_not_stand_in_the_clause_is_not_used(model, readings, monkeypatch, capsys):
    law, act = key("sardegna 1988-10-24 33"), key(EGOV[0])
    good = {"law": law, "articles": [[8, 0]], "by": act, "clause": ["art_1", "com_0"], "words": "L'articolo 8 della legge regionale ... n. 33, \u00e8 abrogato"}
    model("sardegna", law, EGOV)
    for entry, held in ((good, True), ({**good, "words": "L'articolo 9 della legge regionale"}, False), ({**good, "clause": ["art_1", "com_7"]}, False),
                        ({**good, "words": "L'articolo 8 ... L'articolo 8"}, False),
                        ({**good, "clause": None, "words": "", "why": "Its text is not held."}, True), ({**good, "by": key("sardegna 1998-01-01 1")}, False)):
        readings(entry)
        assert [e["law"] for e in RA.broken(RF.F.refs.act_record)] == ([] if held else [law])
        assert bool(RA.READ) == held


def test_the_words_of_a_reading_may_stand_in_any_row_with_the_id_of_its_clause(readings, monkeypatch):
    # l.r. Emilia-Romagna 13/2015, art. 81: the source gives the same id to two rows, and the commi of l.r. 12/2003 are in the second
    law, act = key("emilia.romagna 2003-06-30 12"), key("emilia.romagna 2015-07-30 13")
    rows = [("art81", 'art81-com"4', "4. La Regione svolge le funzioni di programmazione."), ("art81", 'art81-com"4', "e) i commi 2, 3 e 9 sono abrogati;")]
    entry = {"law": law, "articles": [[45, 0]], "commi": [[3, 1]], "by": act, "clause": ["art81", 'art81-com"4']}
    for words, held in (("e) i commi 2, 3 e 9 sono abrogati", True), ("La Regione svolge ... i commi 2, 3 e 9", False)):  # not across two rows
        readings({**entry, "words": words})
        assert RA.broken({act: {"texts": rows}}.get) == ([] if held else [{**entry, "words": words}])


def test_the_run_prints_the_readings_that_fail_and_what_is_left_to_read(model, readings, monkeypatch, capsys):
    """region_findings.main with two faults: the steps that need the corpus are put aside."""
    law = key("sardegna 1988-10-24 33")
    model("sardegna", law, EGOV, in_force={key(EGOV[0]): "1999-01-08"})
    RR.REG["unread"] = {key(EGOV[0]): "dalla XII legislatura"}  # made up
    fails = {"law": law, "articles": [[9, 0]], "by": key(EGOV[0]), "clause": ["art_1", "com_0"], "words": "L'articolo 9"}
    readings(fails)
    read, row = dict(RA.READ), {"tier": "fault", "result": "article-repealed", "target": law, "d": [9, 0, 0, 0], "target_comma": None, "repealer": None, "detail": "Abrogato."}
    monkeypatch.setattr(RA, "READ", {})
    monkeypatch.setattr(RA, "load", lambda: read)
    monkeypatch.setattr(RR, "setup", lambda: None)
    for step, gives in (("note_regions", {}), ("note_dates", {}), ("own_clauses", set()), ("state_redirects", 0)):
        monkeypatch.setattr(RF, step, lambda *a, gives=gives: gives)
    for module, name in ((RF, "REPEALS"), (RF.apart, "REPEALS"), (RF, "NOTE_REGION"), (RF.expired, "READ"), (RF.purpose, "READ")):
        monkeypatch.setattr(module, name, {})  # set by main: put back after the test
    monkeypatch.setattr(RF.F, "run", lambda *a, **kw: [row, {**row, "repealer": key(EGOV[0]), "repeal_date": "1999-01-08"}])
    RF.main()
    out = capsys.readouterr().out.splitlines()
    assert out[0] == "readings of a repealing act whose words do not stand in its clause, not used: 1 (data/region-repealing-acts.json)"
    assert json.loads(out[1]) == fails
    assert out[-4] == "texts whose repealing act no note names and nobody has read: 1, in 1 published faults (data/region-repealing-acts.json)"
    assert json.loads(out[-3]) == [law, [9, 0], "Abrogato.", 1]
    assert out[-2] == "acts whose words on the day from which they count no rule reads, and nobody has read: 1, in 1 published faults (data/region-in-force.json)"
    assert json.loads(out[-1]) == [key(EGOV[0]), "dalla XII legislatura", 1]


def test_an_article_with_a_second_number_is_not_the_one_with_the_first(readings):
    # l.p. Trento 26/1993: article 58 is in force. L.p. 9/2023 repealed 58.12, and l.p. 21/2021 repealed 58.6
    law, act = "legge.provinciale.provincia.trento:1993-09-10;26", "legge.provinciale.provincia.trento:2023-08-08;9"
    readings({"law": law, "articles": [[58, 0, 12, 0]], "by": act, "clause": None, "from": "2023-09-15", "why": "The note on the article names the act."})

    def told(*d):
        return RA.told({"target": law, "result": "article-repealed", "d": [*d], "target_comma": None, "detail": "Articolo abrogato."}, lambda key: "")
    assert told(58, 0, 12, 0) == (act, "2023-09-15")
    assert told(58, 0, 0, 0) is None and told(58, 0, 6, 0) is None
    row = {"tier": "fault", "result": "article-repealed", "target": law, "target_comma": None, "repealer": None, "detail": "Articolo abrogato."}
    assert RA.to_read([{**row, "d": [58, 0, *d]} for d in ((0, 0), (6, 0), (12, 0))], lambda key: "") == [
        (law, (58, 0), "Articolo abrogato.", 1), (law, (58, 0, 6, 0), "Articolo abrogato.", 1)]


def test_the_texts_left_to_read(readings):
    # one line for each text that a published finding cites; a regional law only, and none that a reading is on
    def row(target, d=None, **more):
        return {"tier": "fault", "result": "article-repealed" if d else "act-repealed", "target": target, "d": d and [d, 0, 0, 0], "target_comma": None, "repealer": None,
                "detail": "Abrogato.", **more}
    law = key("lazio 1986-01-03 1")
    rows = [row(law, 8), row(law, 8), row(law, 9, repealer="x"), row(law, 10, tier="spent"), row("legge:1990-08-07;241", 3), row(key("lazio 1990-01-01 1")), row(law, 12)]
    readings({"law": law, "articles": [[12, 0]], "by": None, "why": "No act held names it."}, {"law": law, "by": None, "why": "The same."})
    assert RA.to_read(rows, lambda key: "Another note.") == [(key("lazio 1986-01-03 1"), (8, 0), "Abrogato.", 2), (key("lazio 1990-01-01 1"), None, "Abrogato.", 1)]


def test_the_documentation_counts_the_readings():
    acts = json.load(open(RA.ACTS, encoding="utf-8"))["acts"]
    text = " ".join(open(os.path.join(ROOT, "docs", "regions.md"), encoding="utf-8").read().split())
    clause, act = sum(bool(e["clause"]) for e in acts), sum(bool(e["by"]) and not e["clause"] for e in acts)
    assert f"{len(acts)} readings on {len({e['law'] for e in acts})} laws and regulations, in data/region-repealing-acts.json. {clause} have the comma" in text
    assert f"{act} have an act whose text the source does not hold" in text and f"{len(acts) - clause - act} have none:" in text
    assert f"{sum(bool(e['by']) and 'from' in e for e in acts)} of those with an act give another day than its date:" in text


# --- the published findings: their acts and days agree with one another ---

@pytest.fixture(scope="module")
def published():
    """The rows of results/regions/findings.csv on a repealed regional text."""
    with open(os.path.join(ROOT, "results", "regions", "findings.csv"), newline="", encoding="utf-8") as fh:
        return [r for r in csv.DictReader(fh) if r["result"].endswith("-repealed") and RA._REGIONAL.match(r["target"])]


def test_the_published_rows_have_the_act_and_the_day_of_their_reading(published):
    # a reading that is changed, and results that were not made again, would tell two days of one repeal
    read = RA.load()

    def reading(r):
        n, comma = RA.article_of({"d": json.loads(r["d"] or "null")}), tuple(json.loads(r["target_comma"] or "[]")[:2]) or None
        return read.get((r["target"], n, comma)) or read.get((r["target"], n, None)) or not n and read.get((r["target"], RA.WHOLE, None))
    told = [(r["key"], (r["repealer"], r["repeal_date"]), (e["by"] or "", e.get("from") or not e["by"] and "")) for r in published for e in [reading(r)] if e]
    assert len(told) > 500
    assert [row for row in told if row[2][1] is not False and row[1] != row[2] or row[1][0] != row[2][0]] == []
    # without a day of its own, a reading gives the day on which the act came into force: one for each act, and not before its date
    days = collections.defaultdict(set)
    for _, (act, day), (_, given) in told:
        if given is False:
            days[act].add(day)
    assert len(days) > 50
    assert [(act, found) for act, found in days.items() if len(found) > 1 or min(found) < RA._DAY.search(act)[1]] == []
    # "Legge abrogata dalla l.r. 28/2001, art. 115", on an article of l.r. Puglia 17/1977: no day before that of the reading on the law
    law = {k[0]: e for k, e in read.items() if k[1] is None and "from" in e}
    rows = [(r, law[r["target"]]) for r in published if r["target"] in law and not reading(r)]
    assert [r["key"] for r, e in rows if r["repealer"] == e["by"] and r["repeal_date"] < e["from"]] == []


def test_a_repeal_is_later_than_the_act_it_repeals(published):
    # l.r. Emilia-Romagna 10/2008, art. 16: the clause stands in l.r. 24/1996, and l.r. 13/2015 put it there
    dated = [r for r in published if r["repeal_date"]]
    assert len(dated) > 20000
    assert [r["key"] for r in dated if r["repeal_date"] <= RA._DAY.search(r["target"])[1]] == []


def test_an_article_is_not_repealed_after_its_whole_law(published):
    whole = {r["target"]: r["repeal_date"] for r in published if r["result"] == "act-repealed" and not r["d"] and r["repeal_date"]}
    later = {(r["target"], *json.loads(r["d"])[:2]) for r in published if r["d"] and r["repeal_date"] > whole.get(r["target"], r["repeal_date"])}
    # the articles that the repeal of the law left standing: a later act repealed them (notes of the sources), or the same
    # clause from a later day (Piemonte)
    assert later == {("legge.provinciale.provincia.trento:1993-04-01;10", 54, 4), ("legge.regionale.marche:1980-04-30;25", 53, 0),
                     ("legge.regionale.marche:1980-04-30;25", 111, 0), ("legge.regionale.piemonte:2002-10-24;24", 16, 0)}
