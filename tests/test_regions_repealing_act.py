"""Which act repealed a regional text, and from which day (tools/regions/region_findings.py repealer): what a source's note says of it, and
what the text of the repealing act says where the note is wrong or silent."""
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

import region_findings as RF  # noqa: E402
import region_index as RI  # noqa: E402
import region_refs as RR  # noqa: E402

LAW = {"T": "legge.provinciale.provincia.trento"}


def key(short: str) -> str:
    """"sardegna 1998-11-13 31" -> "legge.regionale.sardegna:1998-11-13;31"; a whole key stays."""
    region, day, number = short.split() if " " in short else (None, None, None)
    return f"{LAW.get(region, 'legge.regionale.' + str(region))}:{day};{number}" if region else short


@pytest.fixture
def model(monkeypatch):
    """The acts the model has, and the Region whose notes are read: model("sardegna", "sardegna 1998-11-13 31", ...)(note)."""
    def set_up(region, *acts):
        keys = [key(a) for a in acts]
        laws = [k for k in keys if k.startswith("legge.")]
        by_day = {(RI.region_of(k), k.split(":")[1].split(";")[0], k.split(";")[1]): k for k in laws}
        by_year = {}
        for (r, day, n), k in by_day.items():
            by_year.setdefault((r, day[:4], n), []).append(k)
        monkeypatch.setattr(RR, "REG", {"acts": dict.fromkeys(keys), "dn": by_day, "yn": by_year, **RI.regulations(dict.fromkeys(keys))})
        monkeypatch.setattr(RF.F.refs, "IX", {"acts": {k: types.SimpleNamespace(date=k.split(":")[1].split(";")[0], title="") for k in keys},
                                              "year_num": {}, "by_dn": {}, "by_kyn": {}}, raising=False)
        for name in ("_REGULATIONS", "_TN_DECREES"):
            monkeypatch.setattr(RF, name, {})
        monkeypatch.setattr(RF, "_TN_TITLES", [])
        monkeypatch.setattr(RF, "OWN_BY_CITING", {})
        monkeypatch.setattr(RF.F, "REPEALER_HOOK", RF.repealer)

        def read(note, f=None):
            monkeypatch.setattr(RF, "NOTE_REGION", {note: region})
            return RF.F.repealer(note, f)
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
                                          "10 gennaio 2013, n. 1 abroga l’intero articolo che precedentemente così recitava:")])
def test_more_ways_to_write_the_repealing_act(model, region, act, note):
    others = {"lazio": ["lazio 1998-08-07 38"], "basilicata": ["basilicata 1981-07-10 19", "basilicata 1981-08-25 29", "basilicata 1994-06-13 20"],
              "calabria": ["calabria 1989-11-09 2"]}.get(region, [])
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
                                          "inizio il 20 marzo 2014", "2014-03-20")])
def test_the_day_a_repeal_takes_effect_is_read_after_the_act(model, region, act, note, day):
    assert model(region, act)(note) == (key(act), day, False)


@pytest.mark.parametrize("region, act, note", [
    # another rule's day: l.r. Lazio 30/1980 and 19/1995, l.r. Campania 17/1991 (the last two with a later day than the source's, so that the words
    # alone tell)
    ("lazio", "lazio 2013-04-29 2", "(2) Legge abrogata dall'articolo 7, comma 14, lettera a), della legge regionale 29 aprile 2013, n. 2; al riguardo vedi il "
                                    "comma 1 del medesimo articolo 7 che istituisce le tasse sulle concessioni regionali (TCR) a decorrere dal 1° gennaio "
                                    "2014."),
    ("lazio", "lazio 2013-06-28 4", "(2) Legge abrogata dall'articolo 36, comma 1, lettera q) della legge regionale 28 giugno 2013, n. 4 Lettera così "
                                    "sostituita dall'art. 2 della legge regionale 21 ottobre 1996, n. 43, poi modificata dall'articolo 21, comma 2, lettera "
                                    "d) della legge regionale 6 settembre 2001, n. 24 con decorrenza dal 1° gennaio 2014"),
    ("campania", "campania 2007-10-23 11", "è stata abrogata per effetto dall'articolo 60, comma 1, lettera a), della Legge Regionale 23 ottobre 2007, n. 11: "
                                           "\"Legge per la dignità e la cittadinanza sociale. Attuazione della legge 8 novembre 2020, n. 328\", a decorrere "
                                           "dalla data di entrata in vigore dei regolamenti di attuazione"),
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
    # no day at all: l.r. Liguria 11/1982, l.r. Marche 41/1994
    ("liguria", "liguria 2008-02-07 2", "Abrogata dall' art. 74 della L.R. 7 febbraio 2008, n. 2 , a decorrere dalla data di entrata in vigore di ogni singolo "
                                        "regolamento, in relazione alle materie in esso disciplinate. Tali regolamenti sono il n. 2 del 30 gennaio 2009, il n. "
                                        "3 del 13 marzo 2009"),
    ("marche", "marche 2012-07-23 23", "Abrogata dall'art. 21, l.r. 23 luglio 2012, n. 23. Ai sensi del comma 1 dell'art. 20, l.r. 23 luglio 2012, n. 23, le "
                                       "disposizioni della predetta legge si applicano a decorrere dall’anno 2013")])
def test_the_day_of_something_else_is_not_the_repeals(model, region, act, note):
    assert model(region, act)(note) == (key(act), act.split()[1], False)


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
