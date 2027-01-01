"""What a Region's own later laws repealed, where its source gives no status (tools/regions/own_repeals.py)."""
import gzip
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ("tools", os.path.join("tools", "state"), os.path.join("tools", "regions")):
    sys.path.insert(0, os.path.join(ROOT, d))
import own_repeals as OR  # noqa: E402
import region_index as RI  # noqa: E402
import region_refs as RR  # noqa: E402
from test_regions import set_up  # noqa: E402

V = "legge.regionale.veneto:"


@pytest.fixture
def read(monkeypatch):
    set_up(monkeypatch)
    laws = ["1985-04-18;47", "1999-09-09;40", "1998-07-20;30", "1999-02-15;6", "2002-03-27;10", "1995-11-07;81", "2001-04-13;11"]
    acts = {V + k: RI.stix.Act("legge.regionale", k[:10], k[11:], "", "", "", []) for k in laws}
    monkeypatch.setattr(RR.R, "IX", {"acts": acts, "by_dn": {}, "by_kyn": {}, "src": {}})
    monkeypatch.setattr(RR, "REG", {"acts": acts, "dn": {("veneto", k[:10], k[11:]): V + k for k in laws},
                                    "yn": {("veneto", k[:4], k[11:]): [V + k] for k in laws}, "rdn": {}, "ryn": {}, "in_force": {}})

    def go(*commi, every=False):
        act = {"key": V + "2010-02-16;11", "date": "2010-02-16", "status": "", "title": "", "parts": [{"name": "", "articles": [
            {"n": "Art. 30", "d": [30, 0, 0, 0], "h": "Abrogazioni", "c": [{"n": f"{i}.", "t": t, "r": []} for i, t in enumerate(commi, 1)]}]}]}
        got = OR.clauses(act)
        assert all(c["by"] == act["key"] and c["article"] == "Art. 30" for c in got)
        return [(c["target"].split(":")[1], c["d"] and c["d"][0], c["commi"]) + ((c["when"],) if every else ()) for c in got]
    return go


@pytest.mark.parametrize("text, told", [
    ("La legge regionale 9 settembre 1999, n. 40 è abrogata.", [("1999-09-09;40", None, None)]),
    ("Gli articoli da 18 a 21 della legge regionale 13 aprile 2001, n. 11 sono abrogati.", [("2001-04-13;11", n, None) for n in (18, 19, 20, 21)]),
    ("Sono abrogati:\na) gli articoli 2 e da 5 a 7 della legge regionale 13 aprile 2001, n. 11;\nb) l'articolo 3, comma 2, della legge regionale 9 settembre 1999, n. 40.",
     [("2001-04-13;11", n, None) for n in (2, 5, 6, 7)] + [("1999-09-09;40", 3, ["2"])]),
    ("E' abrogata la legge regionale 9 settembre 1999, n. 40 \"Norme ai sensi dell'articolo 57, comma 3 della legge regionale 20 luglio 1998, n. 30\".",
     [("1999-09-09;40", None, None)]),
    ("Sono abrogati l'articolo 4 della legge regionale 7 novembre 1995, n. 81 e la legge regionale 15 febbraio 1999, n. 6;",
     [("1995-11-07;81", 4, None), ("1999-02-15;6", None, None)]),
    ("Gli articoli 2, 3 e 5 della legge regionale 7 novembre 1995, n. 81 sono abrogati.", [("1995-11-07;81", n, None) for n in (2, 3, 5)]),
    ("Il comma 6 dell'articolo 2 della legge regionale 7 novembre 1995, n. 81 è abrogato.", [("1995-11-07;81", 2, ["6"])]),
    ("I commi 1, 2 bis e 4 dell'articolo 2 della legge regionale 7 novembre 1995, n. 81 sono abrogati.", [("1995-11-07;81", 2, ["1", "2-bis", "4"])]),
    ("Il secondo e terzo comma dell'articolo 2 della legge regionale 7 novembre 1995, n. 81 sono abrogati.", [("1995-11-07;81", 2, ["2", "3"])]),
    ("All'entrata in vigore della presente legge sono abrogate:\na) la legge regionale 9 settembre 1999, n. 40;\nb) la legge regionale 15 febbraio 1999, n. 6 (Norme);\n"
     "c) gli articoli 1 e 2 e il comma 3 dell'articolo 5 della legge regionale 13 aprile 2001, n. 11.",
     [("1999-09-09;40", None, None), ("1999-02-15;6", None, None), ("2001-04-13;11", 1, None), ("2001-04-13;11", 2, None), ("2001-04-13;11", 5, ["3"])]),
    # the commi after an article are of that article only
    ("Sono abrogati l'articolo 40, commi da 3 a 5, e l'articolo 41 della legge regionale 13 aprile 2001, n. 11.",
     [("2001-04-13;11", 40, ["3", "4", "5"]), ("2001-04-13;11", 41, None)]),
    ("Sono abrogati gli articoli 17, commi 4 e 5, 18 e 19 della legge regionale 13 aprile 2001, n. 11.",
     [("2001-04-13;11", 17, ["4", "5"]), ("2001-04-13;11", 18, None), ("2001-04-13;11", 19, None)]),
    # and those before "dell'articolo" are of the next (l.r. Veneto 17/2015, art. 2)
    ("Sono abrogati l'articolo 5, l'articolo 6, i commi 4 e 6 dell'articolo 8, l'articolo 11 della legge regionale 13 aprile 2001, n. 11.",
     [("2001-04-13;11", 5, None), ("2001-04-13;11", 6, None), ("2001-04-13;11", 8, ["4", "6"]), ("2001-04-13;11", 11, None)]),
    ("Sono abrogati l'articolo 14 e il comma 2 e il comma 3 dell'art. 15 della legge regionale 13 aprile 2001, n. 11.",
     [("2001-04-13;11", 14, None), ("2001-04-13;11", 15, ["2", "3"])]),
    ("Sono abrogati l'articolo 14, comma 1, e il comma 2 dell'articolo 15 della legge regionale 13 aprile 2001, n. 11.",
     [("2001-04-13;11", 14, ["1"]), ("2001-04-13;11", 15, ["2"])]),
    # the acts that had changed the text are not repealed
    ("Il comma 3 bis dell'articolo 31 della legge regionale 20 luglio 1998, n. 30, aggiunto dall'articolo 37, comma 3 della legge regionale 15 febbraio 1999, n. 6 è abrogato.",
     [("1998-07-20;30", 31, ["3-bis"])]),
    ("E' abrogata la legge regionale 9 settembre 1999, n. 40, come modificata dalla legge regionale 15 febbraio 1999, n. 6.", [("1999-09-09;40", None, None)]),
    ("Sono abrogate: la legge regionale 9 settembre 1999, n. 40, e successive modifiche ed integrazioni; la legge regionale 15 febbraio 1999, n. 6.",
     [("1999-09-09;40", None, None), ("1999-02-15;6", None, None)]),
    ("Sono abrogate tutte le disposizioni incompatibili con la presente legge e in particolare: la legge regionale 9 settembre 1999, n. 40.", [("1999-09-09;40", None, None)]),
    ("A decorrere dalla data di entrata in vigore della presente legge, i commi 4 e 5 dell'articolo 36 della legge regionale 13 aprile 2001, n. 11 sono abrogati.\n_______",
     [("2001-04-13;11", 36, ["4", "5"])]),
    ("Sono abrogati l'articolo 3 della legge regionale 13 aprile 2001, n. 11, la legge regionale 15 febbraio 1999, n. 6, nonché ogni altra disposizione di legge in contrasto "
     "con il presente articolo.", [("2001-04-13;11", 3, None), ("1999-02-15;6", None, None)]),
    ("Le leggi regionali 9 settembre 1999, n. 40, 15 febbraio 1999, n. 6 e 20 luglio 1998, n. 30 sono abrogate.",
     [("1999-09-09;40", None, None), ("1999-02-15;6", None, None), ("1998-07-20;30", None, None)]),
    ("Dalla data di entrata in vigore della presente legge sono abrogate le seguenti leggi regionali:\na) 9 settembre 1999, n. 40;\nb) 15 febbraio 1999, n. 6 (Norme).",
     [("1999-09-09;40", None, None), ("1999-02-15;6", None, None)]),
    # a title may hold a full stop, and words that lead to it
    ("E' abrogata la legge regionale 9 settembre 1999, n. 40 (Norme urgenti. Modifiche alla legge regionale 20 luglio 1998, n. 30).", [("1999-09-09;40", None, None)]),
    ("L'articolo 20 della legge regionale 13 aprile 2001, n. 11, recante \"Interventi vari\", è abrogato.", [("2001-04-13;11", 20, None)]),
    ("Norme abrogate Sono abrogati l'art. 2 della legge regionale 13 aprile 2001, n. 11, e gli articoli 3 e 4 della legge regionale 15 febbraio 1999, n. 6.",
     [("2001-04-13;11", 2, None), ("1999-02-15;6", 3, None), ("1999-02-15;6", 4, None)]),
    ("Sono altresì abrogati l'articolo 7, comma secondo, della legge regionale 13 aprile 2001, n. 11 e l'articolo 8, comma 1, della legge regionale 15 febbraio 1999, n. 6.",
     [("2001-04-13;11", 7, ["2"]), ("1999-02-15;6", 8, ["1"])]),
    ("L'articolo 38 della legge regionale 13 aprile 2001, n. 11, come inserito dall'articolo 2 della legge regionale 27 marzo 2002, n. 10 e modificato dall'articolo 5 della "
     "legge regionale 15 febbraio 1999, n. 6, è abrogato.", [("2001-04-13;11", 38, None)]),
    ("Sono abrogate le disposizioni incompatibili con la presente legge e, in particolare, il comma 3 dell'art. 9 della legge regionale 13 aprile 2001, n. 11.",
     [("2001-04-13;11", 9, ["3"])]),
    # a law that changes another, point by point
    ("All'articolo 34 della legge regionale 13 aprile 2001, n. 11 sono apportate le seguenti modifiche:\na) i commi 1 e 4 sono abrogati;\n"
     "b) il comma 2 è così sostituito: \"2. E' abrogato il comma 7.\";\nc) la lettera a) del comma 3 è abrogata;\nd) il comma 5 è abrogato.",
     [("2001-04-13;11", 34, ["1", "4"]), ("2001-04-13;11", 34, ["5"])]),
    ("Alla legge regionale 13 aprile 2001, n. 11 (Norme) sono apportate le seguenti modificazioni:\na) l'articolo 5 è abrogato;\nb) i commi 2 e 3 dell'articolo 7 sono abrogati;\n"
     "c) all'articolo 9, il comma 4 è sostituito dal seguente: \"4. Norme\".", [("2001-04-13;11", 5, None), ("2001-04-13;11", 7, ["2", "3"])]),
    # a bracket that the bulletin does not close spoils its own line and no other
    ("Sono o restano abrogate:\na) le seguenti leggi regionali in materia di ambiente:\n1) legge regionale 9 settembre 1999, n. 40 (Norme sull'ambiente;\n"
     "2) legge regionale 15 febbraio 1999, n. 6 (Altre norme).", [("1999-09-09;40", None, None), ("1999-02-15;6", None, None)]),
    ("Sono abrogate le disposizioni della legge regionale 13 aprile 2001, n. 11 di seguito indicate:\na) l'articolo 3;", []),
    ("Sono abrogate le seguenti disposizioni della legge regionale 13 aprile 2001, n. 11:\na) i commi 1 e 4 dell'articolo 3;\nb) l'articolo 7;\nc) la lettera a) del comma 1 dell'articolo 9.",
     [("2001-04-13;11", 3, ["1", "4"]), ("2001-04-13;11", 7, None)]),
    ("Sono apportate le seguenti modifiche all'art. 34 della legge regionale 13 aprile 2001, n. 11:\na) il comma 1 è sostituito dal seguente: \"1. Norme.\";\nb) il comma 2 è abrogato.",
     [("2001-04-13;11", 34, ["2"])]),
    ("Sono abrogate le disposizioni di cui ai commi 2 e 3 dell'articolo 7 e all'articolo 9 della legge regionale 13 aprile 2001, n. 11.",
     [("2001-04-13;11", 7, ["2", "3"]), ("2001-04-13;11", 9, None)]),
    ("Gli articoli 1, 2 e 3 della legge regionale 13 aprile 2001, n. 11, come introdotti dagli articoli 4, 5 e 6 della legge regionale 15 febbraio 1999, n. 6, sono abrogati.",
     [("2001-04-13;11", n, None) for n in (1, 2, 3)]),
    ("Sono abrogate con decorrenza dall'entrata in vigore della presente legge le seguenti disposizioni:\na) la legge regionale 9 settembre 1999, n. 40 e seguenti modifiche ed integrazioni.",
     [("1999-09-09;40", None, None)]),
    # a bracket that is no title spoils its own line too, and a title is one whatever its first word
    ("Sono abrogate:\na) la legge regionale 9 settembre 1999, n. 40 (Partecipazione della Regione);\nb) la legge regionale 27 marzo 2002, n. 10 (ad eccezione dell'articolo 5);\n"
     "c) la legge regionale 15 febbraio 1999, n. 6 (Salvaguardia delle acque).", [("1999-09-09;40", None, None), ("1999-02-15;6", None, None)]),
    ("Gli articoli 1 e 2 della legge regionale 13 aprile 2001, n. 11 (Modificazioni alla legge regionale 15 febbraio 1999, n. 6 (Istituzione dell'agenzia), sono abrogati.",
     [("2001-04-13;11", 1, None), ("2001-04-13;11", 2, None)]),
])
def test_what_a_clause_repeals(read, text, told):
    assert read(text) == told


@pytest.mark.parametrize("text", [
    # words of a comma, and no comma
    "Al comma 1 dell'articolo 24 della legge regionale 27 marzo 2002, n. 10 le lettere b) e c) sono abrogate.",
    "La lettera a) del comma 2 dell'articolo 24 della legge regionale 27 marzo 2002, n. 10 è abrogata.",
    "Al comma 2 dell'articolo 24 della legge regionale 27 marzo 2002, n. 10 le parole: \"e delle\" sono abrogate.",
    "Sono abrogati: il secondo periodo del comma 2 dell'articolo 24 della legge regionale 27 marzo 2002, n. 10;",
    "All'articolo 24, comma 1, della legge regionale 27 marzo 2002, n. 10, il punto 2 è abrogato.",
    "Il titolo VII della legge regionale 27 marzo 2002, n. 10 è abrogato.",
    # with an exception, or a condition
    "Salvo quanto previsto dalla presente legge, è abrogata la legge regionale 27 marzo 2002, n. 10.",
    "E' abrogata la legge regionale 27 marzo 2002, n. 10, ad eccezione dell'articolo 5.",
    "Sono abrogate le disposizioni della legge regionale 27 marzo 2002, n. 10, in contrasto con la presente legge.",
    "La legge regionale 27 marzo 2002, n. 10 è abrogata a decorrere dalla data di entrata in vigore del regolamento di cui all'articolo 3.",
    "La legge regionale 27 marzo 2002, n. 10 è abrogata limitatamente alle parti incompatibili.",
    "E' abrogata la legge regionale 27 marzo 2002, n. 10 (ad eccezione dell'articolo 5).",
    "E' abrogata la legge regionale 27 marzo 2002, n. 10 relativamente agli articoli da 1 a 17.",
    "L'articolo 5 della legge regionale 27 marzo 2002, n. 10 è abrogato e sostituito dal seguente: \"Art. 5. Norme\".",
    "La legge regionale 27 marzo 2002, n. 10 (Norme (urgenti), ad eccezione dell'articolo 5 (Organi), è abrogata.",
    "Sono abrogate:\na) la legge regionale 27 marzo 2002, n. 10 (Norme (urgenti), ad eccezione dell'articolo 5;",
    "L'articolo 5, ultimo comma, della legge regionale 27 marzo 2002, n. 10 è abrogato.",
    # it speaks of a repeal and makes none
    "Le disposizioni abrogate dalla legge regionale 27 marzo 2002, n. 10 continuano ad applicarsi.",
    "Continuano ad applicarsi i regolamenti della legge regionale 27 marzo 2002, n. 10, che è abrogata.",
    "I riferimenti alla legge regionale 27 marzo 2002, n. 10, abrogata, si intendono fatti alla presente legge.",
    # the new words of another law
    "Le parole \"L'articolo 5 della legge regionale 7 novembre 1995, n. 81 è abrogato.\" sono soppresse.",
])
def test_what_repeals_no_law_article_or_comma(read, text):
    assert read(text) == []


@pytest.mark.parametrize("text, when", [
    ("A decorrere dal 1° gennaio 2012 è abrogata la legge regionale 27 marzo 2002, n. 10.", "2012-01-01"),
    ("La legge regionale 27 marzo 2002, n. 10 è abrogata con effetto dal 31 dicembre 2011.", "2011-12-31"),
    ("La legge regionale 27 marzo 2002, n. 10 è abrogata con decorrenza 1 gennaio 1995.", "1995-01-01"),
    ("A decorrere dall'esercizio finanziario 2023 è abrogata la legge regionale 27 marzo 2002, n. 10.", "2023-01-01"),
    ("Dalla data di entrata in vigore della presente legge è abrogata la legge regionale 27 marzo 2002, n. 10.", None),
    ("E' abrogata la legge regionale 27 marzo 2002, n. 10 a decorrere dalla data di entrata in vigore della presente legge.", None),
])
def test_the_day_that_a_clause_gives(read, text, when):
    assert read(text, every=True) == [("2002-03-27;10", None, None, when)]


def test_each_sentence_and_each_comma_stands_alone(read):
    assert read("La Giunta approva il piano di cui alla legge regionale 15 febbraio 1999, n. 6. E' abrogata la legge regionale 27 marzo 2002, n. 10. "
                "Restano ferme le disposizioni della legge regionale 20 luglio 1998, n. 30.", "L'articolo 3 della legge regionale 20 luglio 1998, n. 30 è abrogato.") == [
        ("2002-03-27;10", None, None), ("1998-07-20;30", 3, None)]


@pytest.mark.parametrize("text, told", [
    # l.r. Sicilia 7/2003, art. 30, which writes art. 42 of l.r. 7/2002 again
    ("L'articolo 42 della legge regionale 13 aprile 2001, n. 11 è sostituito dal seguente:\n«Art. 42\nAbrogazioni\n1. Sono abrogati:\n"
     "a) l'articolo 5 della legge regionale 7 novembre 1995, n. 81;\nb) la legge regionale 15 febbraio 1999, n. 6.\n2. Restano ferme le altre norme.».",
     [("1995-11-07;81", 5, None), ("1999-02-15;6", None, None)]),
    # l.r. Sicilia 9/2004, art. 29: the number of the next comma is no word of this one
    ("L'articolo 14 della legge regionale 13 aprile 2001, n. 11 è sostituito dal seguente:\n«Art. 14 (Norme)\n1. L'articolo 5 della legge regionale "
     "7 novembre 1995, n. 81 è abrogato.\n2. Restano ferme le altre norme.».", [("1995-11-07;81", 5, None)]),
    # l.r. Abruzzo 20/2013, art. 3: on one line
    ("Dopo l'articolo 28 della legge regionale 13 aprile 2001, n. 11 è aggiunto il seguente: «Art. 28-bis (Fondo). - 1. E' istituito il Fondo. "
     "2. L'articolo 5 della legge regionale 7 novembre 1995, n. 81 è abrogato.».", [("1995-11-07;81", 5, None)]),
    ("L'articolo 5 della legge regionale 20 luglio 1998, n. 30 è così sostituito: \"Art. 5. E' abrogata la legge regionale 27 marzo 2002, n. 10.\".", [("2002-03-27;10", None, None)]),
])
def test_what_an_article_written_into_another_law_repeals(read, text, told):
    assert read(text) == told


def test_a_link_that_holds_the_article_too_is_not_the_whole_act():
    t = "Il comma 2 dell'articolo 15 della l.r. 18/2011 è abrogato."
    at = t.index(" è")
    assert OR.signs(t, 0, len(t), [], [(0, at, V + "2011-12-23;18")]) is None
    assert OR.read(t, [], [], [(t.index("l.r."), at, V + "2011-12-23;18")]) == []


def test_a_link_over_the_article_and_the_act_gives_way_to_the_words_within_it():
    key = V + "2011-12-23;18"
    t = "Il comma 2 dell'articolo 15 della l.r. 23 dicembre 2011, n. 18 è abrogato."
    act, end, art = t.index("della"), t.index(" è"), t.index("15")
    refs = [{"item": (art, art + 2), "d": (15, 0, 0, 0), "key": key}]
    words = (act, end, key)
    assert OR.read(t, [], refs, [(0, end, key), words]) == [(key, (15, 0, 0, 0), ["2"], None)]
    assert OR.read(t, [], refs, [(0, act + 10, "@outside"), words]) == [(key, (15, 0, 0, 0), ["2"], None)]  # it breaks off in the act
    assert OR.read(t, [], refs, [(0, end, V + "1999-09-09;40"), words]) == []  # the link says another act than the words


def test_a_regulation_that_the_words_describe(read, monkeypatch):
    key = "regolamento.regionale.friuli.venezia.giulia:2002-12-16;391"
    monkeypatch.setitem(RR.R.IX["acts"], key, RI.stix.Act("regolamento.regionale", "2002-12-16", "391", "", "", "", []))
    t = "E' abrogato il regolamento di esecuzione di cui all'articolo 5, comma 4, della legge regionale 13 aprile 2001, n. 11, per il conseguimento della qualifica, emanato con decreto n. 391."
    at, by = t.index("della legge"), t.index("decreto n.")
    said = [(at, t.index("11,", at) + 2, V + "2001-04-13;11"), (by, by + len("decreto n. 391"), key)]
    refs = [{"item": (t.index("5,"), t.index("5,") + 1), "d": (5, 0, 0, 0)}]
    assert OR.read(t, [], refs, said) == [(key, None, None, None)]


def row(target, by="2010-02-16;11", article="", comma="", since="", of="legge.regionale.veneto:", **kw):
    return {"target": of + target, "article": article, "comma": comma, "by": of + by, "by_article": "Art. 30", "by_comma": "1.", "from": since, **kw}


def test_what_is_kept_of_the_clauses_read():
    def clause(target, d=None, commi=None, by="2010-02-16;11", when=None):
        return {"by": V + by, "article": "Art. 30", "comma": "1.", "target": V + target, "d": d and (d, 0, 0, 0), "commi": commi, "when": when}
    def act(status=""):
        return RI.stix.Act("legge.regionale", "", "", "", status, "", [])
    acts = {V + "1999-09-09;40": act(), V + "1998-07-20;30": act("live"), V + "2001-04-13;11": act(), V + "2012-01-01;1": act()}
    kept = lambda clauses, again=(): [(r["target"].split(":")[1], r["article"], r["comma"], r["by"].split(":")[1], r["from"])  # noqa: E731
                                      for r in OR.settle(clauses, [(V + t, d and (d, 0, 0, 0), day) for t, d, day in again], acts, "2027-01-01")]
    assert kept([clause("1999-09-09;40")]) == [("1999-09-09;40", "", "", "2010-02-16;11", "")]
    assert kept([clause("1998-07-20;30")]) == []  # the source of this one says that it is in force
    assert kept([clause("2012-01-01;1")]) == []  # a law does not repeal a later one: a date was read wrong
    assert kept([clause("1999-09-09;40", when="2028-01-01")]) == []  # not yet
    for other in ("legge.regionale.abruzzo:2011-01-01;5", "regolamento.regionale.veneto:2011-01-01;5"):  # nor the law of another Region, nor a regulation a law
        assert OR.settle([{**clause("1999-09-09;40"), "by": other}], [], acts, "2027-01-01") == []
    # the first of two repeals counts, by the day when it took effect
    assert kept([clause("1999-09-09;40", by="2015-01-01;3"), clause("1999-09-09;40", when="2011-01-01")]) == [("1999-09-09;40", "", "", "2010-02-16;11", "2011-01-01")]
    assert kept([clause("2001-04-13;11", 5, ["2", "3-bis"]), clause("2001-04-13;11", 7)]) == [
        ("2001-04-13;11", "5", "2", "2010-02-16;11", ""), ("2001-04-13;11", "5", "3-bis", "2010-02-16;11", ""), ("2001-04-13;11", "7", "", "2010-02-16;11", "")]
    # an article that a later law wrote again, or a law that it brought back
    assert kept([clause("2001-04-13;11", 5)], [("2001-04-13;11", 5, "2012-05-05")]) == []
    assert kept([clause("2001-04-13;11", 5)], [("2001-04-13;11", 5, "2005-05-05"), ("2001-04-13;11", 6, "2012-05-05")]) == [("2001-04-13;11", "5", "", "2010-02-16;11", "")]
    assert kept([clause("1999-09-09;40")], [("1999-09-09;40", None, "2012-05-05")]) == []
    # the words on an article of a law that is gone as a whole say nothing more, unless they came first
    assert kept([clause("1999-09-09;40"), clause("1999-09-09;40", 3, by="2012-02-02;2")]) == [("1999-09-09;40", "", "", "2010-02-16;11", "")]


@pytest.mark.parametrize("text, told", [
    ("L'articolo 5 della legge regionale 13 aprile 2001, n. 11 è così sostituito: \"Art. 5. Norme\".", [("2001-04-13;11", 5)]),
    ("Dopo l'articolo 5 della legge regionale 13 aprile 2001, n. 11 è inserito il seguente: \"Art. 5 bis. Norme\".", [("2001-04-13;11", 5)]),
    ("La legge regionale 9 settembre 1999, n. 40 riacquista efficacia dal 1° gennaio 2011.", [("1999-09-09;40", None)]),
    ("Rivive la legge regionale 9 settembre 1999, n. 40.", [("1999-09-09;40", None)]),
    ("L'articolo 5 della legge regionale 13 aprile 2001, n. 11 è abrogato.", []),
])
def test_what_a_law_writes_again_or_brings_back(read, text, told):
    act = {"key": V + "2010-02-16;11", "date": "2010-02-16", "status": "", "title": "", "parts": [{"name": "", "articles": [
        {"n": "Art. 30", "d": [30, 0, 0, 0], "h": "", "c": [{"n": "1.", "t": text, "r": []}]}]}]}
    got = OR.again(act)
    assert sorted({(t.split(":")[1], d and d[0]) for t, d, day in got}) == told and all(day == "2010-02-16" for _, _, day in got)


def test_the_index_with_the_repeals_that_later_laws_wrote():
    def act(status="", kind="legge.regionale", parts=()):
        return RI.stix.Act(kind, "", "", "", status, "", list(parts))
    R1, D1 = "regolamento.regionale.friuli.venezia.giulia:", "legge.regionale.friuli.venezia.giulia:"
    live = [("", {(5, 0, 0, 0): (False, {(1, 1): False}, "", {})}, 1, 0)]
    acts = {V + "1999-09-09;40": act(), V + "2001-04-13;11": act(), V + "1998-07-20;30": act("live", parts=live), R1 + "2001-05-05;150": act(kind="regolamento.regionale")}
    rows = [row("1999-09-09;40"), row("1999-09-09;40", article="3", by="2005-05-05;5"), row("2001-04-13;11", article="5", comma="2"), row("2001-04-13;11", article="5", comma="3-bis"), row("2001-04-13;11", article="6", since="2011-01-01"),
            row("2001-04-13;11", article="6", comma="1"), row("2001-04-13;11", article="6-bis"), row("1998-07-20;30"),
            row("1998-07-20;30", article="5"), {**row("2001-05-05;150", of=R1), "by": R1 + "2012-03-03;60", "by_article": "Art. 9", "by_comma": ""}]
    out = RI.with_clauses(acts, rows)
    a = out[V + "1999-09-09;40"]
    assert (a.status, a.note) == ("repealed", "Abrogata dall'art. 30, comma 1, della l.r. 16 febbraio 2010, n. 11")
    assert a.parts[0][1] == {(3, 0, 0, 0): (True, {}, "Articolo abrogato dall'art. 30, comma 1, della l.r. 5 maggio 2005, n. 5", {})}  # it went before the rest
    b = out[V + "2001-04-13;11"]
    assert b.status == "" and RI.only_ended(b) and RI.only_ended(a) and not any(RI.only_ended(x) for x in acts.values())
    gone, commi, note, cnotes = b.parts[0][1][5, 0, 0, 0]
    said = "Comma abrogato dall'art. 30, comma 1, della l.r. 16 febbraio 2010, n. 11"
    assert not gone and commi == {(2, 1): True, (3, 2): True} and cnotes == {(2, 1): said, (3, 2): said}
    assert b.parts[0][1][6, 0, 0, 0][0] and b.parts[0][1][6, 0, 0, 0][2] == "Articolo abrogato dall'art. 30, comma 1, della l.r. 16 febbraio 2010, n. 11, a decorrere dal 1 gennaio 2011"
    assert b.parts[0][1][6, 2, 0, 0][0]  # an article that a later law had added
    assert out[V + "1998-07-20;30"] == acts[V + "1998-07-20;30"]
    c = out[R1 + "2001-05-05;150"]
    assert (c.status, c.note) == ("repealed", "Abrogato dall'art. 9 del d.p.reg. 3 marzo 2012, n. 60")
    assert acts[V + "1999-09-09;40"].status == "" and not acts[V + "2001-04-13;11"].parts  # the index given is as it was


@pytest.mark.parametrize("by, note", [
    (V + "2010-02-16;11", "Abrogata dall'art. 30, comma 1, della l.r. 16 febbraio 2010, n. 11"),
    (V + "2010-02-16;11", "Articolo abrogato dall'art. 30, comma 1, della l.r. 16 febbraio 2010, n. 11, a decorrere dal 1 gennaio 2011"),
])
def test_the_findings_read_the_note(read, by, note, monkeypatch):
    import region_findings as RF
    monkeypatch.setitem(RR.R.IX["acts"], by, RI.stix.Act("legge.regionale", "2010-02-16", "11", "", "", "", []))
    monkeypatch.setitem(RR.REG["dn"], ("veneto", "2010-02-16", "11"), by)
    monkeypatch.setitem(RR.REG["in_force"], by, "2010-02-20")  # the note gives the act, and the index the day on which it came into force
    monkeypatch.setitem(RF.NOTE_REGION, note, "veneto")
    assert RF.repealer(note)[:2] == (by, "2011-01-01" if "decorrere" in note else "2010-02-20")


@pytest.mark.parametrize("by, words", [("decreto.presidente.provincia", "del d.P.P."), ("decreto.presidente.giunta.provinciale", "del d.P.G.P."),
                                       ("legge.provinciale", "della l.p.")])
def test_the_note_names_the_decrees_of_a_province(by, words):
    said = RI.clause_words(row("1999-09-09;40", by="2022-02-21;7", of=by + ".provincia.bolzano:"))
    assert said == f"dall'art. 30, comma 1, {words} 21 febbraio 2022, n. 7"


def test_the_index_is_read_with_the_table_or_without(tmp_path, monkeypatch):
    import pickle
    index, table = tmp_path / "index.pkl", tmp_path / "repeal-clauses.csv"
    act = RI.stix.Act("legge.regionale", "1999-09-09", "40", "", "", "", [])
    index.write_bytes(pickle.dumps({"acts": {V + "1999-09-09;40": tuple(act)}}))
    table.write_text("target,article,comma,by,by_article,by_comma,from\n" + V + "1999-09-09;40,,," + V + "2010-02-16;11,Art. 30,1.,\n")
    monkeypatch.setattr(RI, "INDEX", str(index))
    assert RI.load(str(table))["acts"][V + "1999-09-09;40"].status == "repealed"
    assert RI.load(None)["acts"][V + "1999-09-09;40"].status == ""  # as tools/regions/own_repeals.py reads it: not on what it wrote before


def test_the_laws_that_are_read(read, monkeypatch, tmp_path):
    """Those whose source gives no status; and of Bolzano, whose database gives it and lacks some acts, also the others: l.p. 24/2023, in
    force, repeals articles of l.p. 22/2018, which only the Gazzetta Ufficiale gives."""
    B, acts = "legge.provinciale.provincia.bolzano:", RR.R.IX["acts"]
    acts.update({V + "1998-07-20;30": acts[V + "1998-07-20;30"]._replace(status="live"), B + "2018-12-03;22": acts[V + "1999-09-09;40"],
                 B + "2023-09-26;24": acts[V + "1999-09-09;40"]._replace(status="live")})
    paths = [str(tmp_path / f"{r}.jsonl.gz") for r in ("veneto", "provincia.bolzano")]
    for path, keys in zip(paths, ([V + "1998-07-20;30", V + "1999-09-09;40"], [B + "2018-12-03;22", B + "2023-09-26;24"])):
        with gzip.open(path, "wt", encoding="utf-8") as f:
            f.writelines(json.dumps({"key": k}) + "\n" for k in keys)
    monkeypatch.setattr(RR.common, "models", lambda: paths)
    assert [json.loads(line)["key"] for line in OR.laws()] == [V + "1999-09-09;40", B + "2018-12-03;22", B + "2023-09-26;24"]


def judged(text, own=V + "2012-01-01;1"):
    act = {"key": own, "date": "2012-01-01", "status": "", "title": "", "kind": "legge.regionale", "parts": [{"name": "", "articles": [
        {"n": "Art. 9", "d": [9, 0, 0, 0], "h": "", "c": [{"n": "1.", "t": text, "r": []}]}]}]}
    ctx = RR.R.Ctx(act, 0, act["parts"][0]["articles"][0], set())
    ctx.texts, ctx.names, ctx.place, ctx.quoted = [text], {}, (0, 0), {0: []}
    RR.R.record_mentions(ctx, 0, text, [])
    out = []
    for r in RR.R.extract(ctx, 0, text, []):
        r["_t"], r["ci"] = text, 0
        out.append(RR.R.check(r, ctx))
    return out


def test_of_a_text_as_it_was_published_only_what_a_clause_repealed_is_known(read):
    """The index keeps no articles of an original text: later laws added some, and no mark says which are gone."""
    k = V + "2001-04-13;11"
    acts = {k: RI.stix.Act("legge.regionale", "2001-04-13", "11", "", "", "", []), V + "1999-02-15;6": RI.stix.Act("legge.regionale", "1999-02-15", "6", "", "", "", [])}
    RR.R.IX["acts"].update(RI.with_clauses(acts, [row("2001-04-13;11", article="5", comma="2"), row("2001-04-13;11", article="6")]))

    of = " della legge regionale 13 aprile 2001, n. 11, la Giunta provvede."
    gone = "dall'art. 30, comma 1, della l.r. 16 febbraio 2010, n. 11"
    assert judged("Ai sensi dell'articolo 6" + of) == [("article-repealed", "Articolo abrogato " + gone)]
    assert judged("Ai sensi dell'articolo 5, comma 2," + of) == [("comma-repealed", "Comma abrogato " + gone)]
    for place in ("dell'articolo 5", "dell'articolo 5, comma 1,", "dell'articolo 5, comma 9,", "dell'articolo 5, commi da 2 a 4,", "dell'articolo 7"):
        assert [x[0] for x in judged(f"Ai sensi {place}" + of)] == ["unknown"]
    assert judged("Ai sensi dell'articolo 6 della legge regionale 15 febbraio 1999, n. 6, la Giunta provvede.")[0][0] == "unknown"
    # the law's own articles: number 6 is gone, and of number 7 nothing is known
    assert [x[0] for x in judged("Nei casi previsti dall'articolo 6 la Giunta provvede.", own=k)] == ["article-repealed"]
    assert [x[0] for x in judged("Nei casi previsti dall'articolo 7 la Giunta provvede.", own=k)] == ["unknown"]
    # d.p.reg. Friuli Venezia Giulia 35/2017, art. 32: a comma of an article that lost another one, in words that name a law too
    assert [x[0] for x in judged("I contributi erogati ai sensi dell'art. 5, comma 7, sono restituiti come previsto dall'art. 49 della legge regionale 15 febbraio 1999, n. 6.", own=k)] == ["unknown"] * 2
    assert [x[0] for x in judged("Ai sensi dell'articolo 6, commi da 1 a 3," + of)] == ["article-repealed"]


def test_what_a_clause_repealed_cites_nothing_any_more():
    act = {"key": V + "2001-04-13;11", "parts": [{"name": "", "articles": [
        {"n": "Art. 5", "d": [5, 0, 0, 0], "c": [{"n": "1.", "t": "Uno."}, {"n": "2.", "t": "Due."}, {"n": "2-bis.", "t": "Tre."}]},
        {"n": "Art. 6", "d": [6, 0, 0, 0], "c": [{"n": "1.", "t": "Quattro."}]}, {"n": "Art. 7", "d": [7, 0, 0, 0], "c": [{"n": "", "t": "Cinque."}]}]},
        {"name": "Allegato", "articles": [{"n": "Art. 6", "d": [6, 0, 0, 0], "c": [{"n": "1.", "t": "Sei."}]}]}]}
    by_law = RI.by_law([row("2001-04-13;11", article="5", comma="2"), row("2001-04-13;11", article="5", comma="2-bis"), row("2001-04-13;11", article="6"), row("2001-04-13;11", article="7", comma="1")])
    left = [(c["t"]) for p in RI.marked(act, by_law)["parts"] for a in p["articles"] if not a.get("x") for c in a["c"] if not c.get("x")]
    assert left == ["Uno.", "Cinque.", "Sei."]  # a comma with no number in the bulletin is left as it is


def test_the_walk_reads_no_reference_in_what_a_clause_repealed(read, monkeypatch, tmp_path):
    k = V + "2001-04-13;11"
    article = lambda n, *commi: {"n": f"Art. {n}", "e": f"art_{n}", "d": [n, 0, 0, 0], "h": "", "c": [{"n": f"{i}.", "t": t, "r": []} for i, t in enumerate(commi, 1)]}  # noqa: E731
    of = "Ai sensi dell'articolo {} della legge regionale 15 febbraio 1999, n. 6, la Giunta provvede."
    act = {"key": k, "date": "2001-04-13", "status": "", "title": "", "kind": "legge.regionale",
           "parts": [{"name": "", "articles": [article(5, of.format(1), of.format(2)), article(6, of.format(3)), article(7, of.format(4))]}]}
    with gzip.open(tmp_path / "veneto.jsonl.gz", "wt", encoding="utf-8") as f:
        f.write(json.dumps(act) + "\n")
    monkeypatch.setitem(RR.R.IX, "src", {k: "veneto"})
    monkeypatch.setattr(RR.R, "CITING", ("",))
    monkeypatch.setattr(RR, "ENDED", RI.by_law([row("2001-04-13;11", article="5", comma="2"), row("2001-04-13;11", article="6")]))
    monkeypatch.setattr(RR.R, "parsed", RR.parsed)
    RR.R.process((str(tmp_path / "veneto.jsonl.gz"), str(tmp_path / "out.jsonl.gz")))
    with gzip.open(tmp_path / "out.jsonl.gz", "rt", encoding="utf-8") as f:
        assert [(x[2], x[6][0], x[9]) for x in map(json.loads, f)] == [("art_5", 1, "unknown"), ("art_7", 4, "unknown")]


def test_of_a_law_that_is_gone_the_article_that_went_before_says_so(read):
    k = V + "2001-04-13;11"
    acts = {k: RI.stix.Act("legge.regionale", "2001-04-13", "11", "", "", "", [])}
    RR.R.IX["acts"].update(RI.with_clauses(acts, [row("2001-04-13;11", by="2015-05-05;7"), row("2001-04-13;11", article="6")]))
    assert judged("Ai sensi dell'articolo 6 della legge regionale 13 aprile 2001, n. 11, la Giunta provvede.") == [
        ("act-repealed", "Articolo abrogato dall'art. 30, comma 1, della l.r. 16 febbraio 2010, n. 11")]
    assert judged("Ai sensi dell'articolo 7 della legge regionale 13 aprile 2001, n. 11, la Giunta provvede.") == [
        ("act-repealed", "Abrogata dall'art. 30, comma 1, della l.r. 5 maggio 2015, n. 7")]
    assert [x[0] for x in judged("Ai sensi dell'articolo 7, commi da 1 a 3, della legge regionale 13 aprile 2001, n. 11, la Giunta provvede.")] == ["act-repealed"]


def test_the_table_of_statuses_leaves_out_an_act_whose_source_gives_none():
    """reg. Lazio 1/2002: a later regulation repealed its article 536, and nothing says whether the rest is in force. The theorem on the article
    says all that is known; the table of Lean has no line for the act."""
    import gen_lean
    acts = {V + "1999-09-09;40": RI.stix.Act("legge.regionale", "1999-09-09", "40", "", "", "", []),
            V + "1998-07-20;30": RI.stix.Act("legge.regionale", "1998-07-20", "30", "", "live", "", [])}
    own, other = V + "1998-07-20;30", V + "1999-09-09;40"
    assert [gen_lean.at_act_level({"citing": c, "target": t}, acts) for c, t in ((own, other), (other, own), (own, own))] == [False, True, False]
