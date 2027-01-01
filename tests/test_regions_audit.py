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
        assert c.get("added", True) is True and ":" in c["target"]
        # every Region cites the acts of the State: a clause of one Region says which of its laws it covers
        assert "added" not in c or RF.region_of_key(c["target"]) or c["citing"], c["clause"]
    for r in doc["rows"]:
        assert r["verdict"] in ("covered", "not covered", "uncertain") and r["why"].strip()
        assert any((c["target"], c["clause"]) == (r["target"], r["clause"]) for c in doc["clauses"]), r["citing"]
    docs = " ".join(open(os.path.join(ROOT, "docs", "regions.md"), encoding="utf-8").read().split())
    assert f"{len(doc['general'])} general clauses and {len(doc['clauses'])} clauses for one act" in docs
    cures = RF.load_cures()
    assert [UMBRIA_TU, "art410"] in [g["clause"] for g in cures["general"][UMBRIA_TU]]
    assert cures["general"]["decreto.legislativo:2000-08-18;267"]  # art. 275 of the TUEL, from the state readings


MARCHE, LAZIO, TAA = "legge.regionale.marche:", "legge.regionale.lazio:", "legge.regionale.trentino.alto.adige:"
LIGURIA, ER, TOSCANA = "legge.regionale.liguria:", "legge.regionale.emilia.romagna:", "legge.regionale.toscana:"
TN, CALABRIA = "legge.provinciale.provincia.trento:", "legge.regionale.calabria:"
REGISTERS, CRUC = [MARCHE + "2025-08-07;23", "art25"], [LAZIO + "2016-05-25;6", "art_13"]
ADDED = {LAZIO + "1992-11-10;44": CRUC, LIGURIA + "1999-07-30;20": [LIGURIA + "2012-08-09;29", "art18"],  # clauses that no search lists
         TOSCANA + "2004-07-27;39": [TOSCANA + "2011-12-27;68", "art116"], TN + "1976-11-26;39": [TN + "2000-09-04;11", "2001-10-17-13-06-35"],
         "legge:1977-12-27;968": [TN + "1991-12-09;24", "2000-07-21-13-11-22"], CALABRIA + "2001-09-04;19": [CALABRIA + "2017-07-05;29", "art_36"],
         TN + "2008-03-04;1": [TN + "2015-08-04;15", "2015-08-06-11-09-17"], TN + "2001-12-19;10": [TN + "2019-10-30;10", "2019-11-05-11-01-32~8"]}
BZ = "legge.provinciale.provincia.bolzano:"
EXPROPRIATION, CARE = [BZ + "1991-04-15;10", "art_31"], [BZ + "2016-05-24;10", "art_20"]
TOURISM, COMMERCE = [BZ + "2017-09-19;15", "art_16"], [BZ + "2019-12-02;12", "art_73"]
FARMING, COLLECTION = [ER + "2021-11-15;15", "art16"], [TN + "2026-08-07;6", "2026-08-13-16-15-53"]


@pytest.mark.parametrize("citing, article, comma, target, d, listed, want", [
    # "iscritte nel registro di cui all'articolo 4 della legge regionale 30 maggio 2012, n. 15"
    (MARCHE + "2014-02-17;1", "Art. 4", "1.", MARCHE + "2012-05-30;15", [4, 0, 0, 0], REGISTERS, "covered"),
    # "rapporti convenzionali stipulati ai sensi dell'articolo 5 della l.r. 15/2012 ovvero ai sensi dell'articolo 13 della l.r. 9/2004"
    ("regolamento.regionale.marche:2014-09-18;4", "Art. 2", "3.", MARCHE + "2012-05-30;15", [5, 0, 0, 0], REGISTERS, "not covered"),
    ("regolamento.regionale.marche:2014-09-18;4", "Art. 2", "3.", MARCHE + "2004-04-28;9", [13, 0, 0, 0], REGISTERS, "not covered"),
    # "per il finanziamento: 1) della legge regionale 28 aprile 2004, n. 9", "3) della legge regionale 30 maggio 2012, n. 15"
    (MARCHE + "2014-12-01;32", "Art. 27", "1.", MARCHE + "2004-04-28;9", None, REGISTERS, "not covered"),
    (MARCHE + "2014-12-01;32", "Art. 27", "1.", MARCHE + "2012-05-30;15", None, REGISTERS, "not covered"),
    # "le organizzazioni di volontariato e le associazioni di promozione sociale indicate alla legge regionale 30 maggio 2012, n. 15"
    (MARCHE + "2017-08-07;27", "Art. 7", "1.", MARCHE + "2012-05-30;15", None, REGISTERS, "not covered"),
    (MARCHE + "2017-08-07;27", "Art. 7", "1.", MARCHE + "2004-04-28;9", None, REGISTERS, "not covered"),
    # "comitato regionale utenti e consumatori di cui alla legge regionale n. 44 del 1992": the clause names it by its article
    (LAZIO + "1998-07-09;26", "Art. 10", "5.", LAZIO + "1992-11-10;44", None, None, "covered"),
    (LAZIO + "2011-03-16;1", "Art. 11", "2.", LAZIO + "1992-11-10;44", None, None, "covered"),
    (LAZIO + "2006-10-23;13", "Art. 2", "1.", LAZIO + "1992-11-10;44", [3, 0, 0, 0], CRUC, "covered"),
    # "INTERVENTI FINANZIARI A SOSTEGNO DELLE ATTIVITA' DELLE ASSOCIAZIONI DI CUI ALL'ART. 3 DELLA L.R. 44/92"
    (LAZIO + "2007-07-26;12", "", "", LAZIO + "1992-11-10;44", [3, 0, 0, 0], CRUC, "not covered"),
    (LAZIO + "2008-03-19;4", "Art. 8", "1.", LAZIO + "1992-11-10;44", None, None, "not covered"),
    # "i richiami ... contenuti nel decreto [legislativo 14 marzo 2013, n. 33] ... e quelli alla legge 7 agosto 1990, n. 241"
    (TAA + "1993-07-31;13", "Art. 6", "9.", "legge:1990-08-07;241", [11, 0, 0, 0], [TAA + "2014-10-29;10", "art_1"], "not covered"),
    # "Commissione tecnica di cui all'articolo 13 della legge regionale 30 luglio 1999, n. 20": "Qualsiasi rinvio alla Commissione ... si intende
    # riferito all'ARS"; "esperti già nominati ai sensi dell'articolo 13, comma 2 lettera a) della l.r. 20/1999" is no reference to it
    (LIGURIA + "2010-12-29;23", "Art. 4.", "1.", LIGURIA + "1999-07-30;20", [13, 0, 0, 0], None, "covered"),
    (LIGURIA + "2006-05-24;12", "Art. 62.", "3.", LIGURIA + "1999-07-30;20", [13, 0, 0, 0], None, "not covered"),
    # "dall'elenco di cui all'articolo 2, comma 3 della legge regionale 27 luglio 2004, n. 39": "Le disposizioni della l.r. 39/2004, cui si fa
    # riferimento nelle leggi e negli atti regionali, si intendono riferite alle corrispondenti disposizioni degli articoli da 79 a 82"
    (TOSCANA + "2008-10-22;53", "Art. 18", "2.", TOSCANA + "2004-07-27;39", [2, 0, 0, 0], None, "covered"),
    # "nella sezione prima dell'albo di cui all'articolo 76 della legge provinciale 26 novembre 1976, n. 39": "i riferimenti ... all'albo degli
    # imprenditori agricoli"; not the committees ("i compiti di cui all'articolo 82, decimo comma")
    (TN + "1992-11-13;21", "Art. 53", "4 bis.", TN + "1976-11-26;39", [76, 0, 0, 0], None, "covered"),
    (TN + "1997-07-07;10", "Art. 8", "2.", TN + "1976-11-26;39", [82, 0, 0, 0], None, "not covered"),
    # "Il rinvio ... in merito all'esercizio delle funzioni amministrative in materia di agricoltura": "personale regionale posto in comando
    # presso le Province ai sensi dell'art. 24"
    (ER + "1998-08-11;28", "Art. 2", "3.", ER + "1997-05-30;15", [11, 0, 0, 0], FARMING, "covered"),
    (ER + "2001-02-22;5", "Art. 2", "1.", ER + "1997-05-30;15", [24, 0, 0, 0], FARMING, "uncertain"),
    # "i commi 5 ter e 5 quater dell'articolo 51 della legge provinciale di contabilità 1979 ...; i relativi rinvii agli articoli 19 e 20 del
    # decreto legislativo 13 aprile 1999, n. 112 (... in attuazione della delega prevista dalla legge 28 settembre 1998, n. 337)"
    (TN + "1979-09-14;7", "Art. 51", "5 ter.", "decreto.legislativo:1999-04-13;112", [19, 0, 0, 0], COLLECTION, "covered"),
    (TN + "2026-08-07;6", "Art. 7", "4.", "decreto.legislativo:1999-04-13;112", [19, 0, 0, 0], COLLECTION, "not covered"),
    (TN + "1979-09-14;7", "Art. 51", "5 ter.", "legge:1998-09-28;337", None, COLLECTION, "not covered"),
    # "Con successivi provvedimenti normativi verranno apportate le necessarie modifiche alla legge regionale n. 15 del 1997"; and the clause's
    # own law ("disposto in altre leggi regionali")
    (ER + "2015-07-30;13", "Art. 43", "1.", ER + "1997-05-30;15", None, FARMING, "uncertain"),
    (ER + "2021-11-15;15", "Art. 16", "1.", ER + "1997-05-30;15", None, FARMING, "not covered"),
    # "I riferimenti contenuti nella presente legge alle disposizioni della legge 27 dicembre 1977, n. 968": in that law, and no other
    (TN + "1991-12-09;24", "Art. 5", "3.", "legge:1977-12-27;968", [29, 0, 0, 0], None, "covered"),
    (TN + "1997-07-07;10", "Art. 8", "2.", "legge:1977-12-27;968", [29, 0, 0, 0], None, "not covered"),
    # "I rinvii operati dalle disposizioni vigenti alle norme della l.r. 19/2001 si intendono riferiti alle disposizioni di cui alla medesima, per
    # come modificati dalla presente legge": the conference of services of article 24 is in article 11, and nothing takes the place of article 17
    (CALABRIA + "2003-10-30;16", "Art. 4", "2.", CALABRIA + "2001-09-04;19", [24, 0, 0, 0], None, "covered"),
    (CALABRIA + "2003-10-30;16", "Art. 4", "2.", CALABRIA + "2001-09-04;19", [17, 0, 0, 0], None, "not covered"),
    (CALABRIA + "2017-07-05;29", "Art. 35", "1.", CALABRIA + "2001-09-04;19", [24, 0, 0, 0], None, "not covered"),
    # "continuano ad applicarsi gli articoli da 123 a 138 della legge urbanistica provinciale 2008 ... Con deliberazione della Giunta provinciale è
    # indicata, a mero titolo ricognitivo, la corrispondenza fra le disposizioni richiamate dagli articoli da 123 a 138 ... e quelle della presente legge"
    (TN + "2008-03-04;1", "Art. 134", "5.", TN + "2008-03-04;1", [101, 0, 0, 0], None, "uncertain"),
    (TN + "2008-03-04;1", "Art. 83", "1.", TN + "2008-03-04;1", [99, 0, 0, 0], None, "not covered"),
    (TN + "2010-03-03;4", "Art. 37", "2.", TN + "2008-03-04;1", [61, 0, 0, 0], None, "not covered"),
    # "I rinvii alla legge provinciale sull'agriturismo 2001 relativi alle attività agrituristiche si intendono rivolti alle corrispondenti
    # disposizioni della presente legge": the new law has no "nulla osta previsto dall'articolo 4", and its own article 18 speaks of the old law
    (TN + "2003-03-28;4", "Art. 64 bis", "4.", TN + "2001-12-19;10", [11, 0, 0, 0], None, "covered"),
    (TN + "2003-03-28;4", "Art. 27", "1.", TN + "2001-12-19;10", [4, 0, 0, 0], None, "uncertain"),
    (TN + "2019-10-30;10", "Art. 18", "3.", TN + "2001-12-19;10", [4, 0, 0, 0], None, "not covered"),
    # "ogni riferimento alle disposizioni in materia di espropriazioni ... relativo alla legge provinciale 20 agosto 1972, n. 15": "i criteri
    # valutativi di cui agli articoli 12 e 13", and not "soggetti aventi diritto di cui all'articolo 26" of the same housing law
    (BZ + "1975-02-13;16", "Art. 16", "3.", BZ + "1972-08-20;15", [12, 0, 0, 0], EXPROPRIATION, "covered"),
    (BZ + "1993-12-20;27", "Art. 42", "5.", BZ + "1972-08-20;15", [26, 0, 0, 0], EXPROPRIATION, "not covered"),
    # "disposizioni in materia di case di riposo e centri di degenza di cui alla l.p. 77/1973 [e] alla l.p. 33/1988 ... nonché ... in materia di
    # assistenza di base di cui alla l.p. 69/1973": not the medicine of work, nor the help at home
    (BZ + "1998-12-17;13", "Art. 32", "1.", BZ + "1973-10-26;69", None, CARE, "covered"),
    (BZ + "1988-08-18;32", "Art. 22.", "1.", BZ + "1973-10-30;77", [20, 0, 0, 0], CARE, "covered"),
    (BZ + "1992-07-07;26", "Art. 2", "1.", BZ + "1973-10-30;77", None, CARE, "not covered"),
    (BZ + "1991-04-30;13", "Art. 10", "1.", BZ + "1973-10-30;77", [40, 2, 0, 0], CARE, "uncertain"),
    (BZ + "1991-04-30;13", "Art. 10", "1.", BZ + "1988-08-18;33", [22, 0, 0, 0], CARE, "covered"),
    (BZ + "1984-01-20;2", "Art. 10", "2.", BZ + "1988-08-18;33", [25, 0, 0, 0], CARE, "not covered"),
    # "I richiami alla legge provinciale 18 agosto 1992, n. 33, ... contenuti nelle leggi provinciali"; "Le organizzazioni turistiche già iscritte
    # nel elenco di cui all'articolo 16" in the law that repeals it
    (BZ + "1992-08-18;33", "Art. 23", "2.", BZ + "1992-08-18;33", [16, 0, 0, 0], TOURISM, "covered"),
    (BZ + "2017-09-19;15", "Art. 15", "1.", BZ + "1992-08-18;33", [16, 0, 0, 0], TOURISM, "not covered"),
    # "tutti i riferimenti alla legge provinciale 11 agosto 1997, n. 13, ... contenute nella presente legge": in the commerce code, and no other
    (BZ + "2019-12-02;12", "Art. 20", "1.", BZ + "1997-08-11;13", [75, 0, 0, 0], COMMERCE, "covered"),
    (BZ + "1998-11-06;33", "Art. 1", "1.", BZ + "1997-08-11;13", [59, 0, 0, 0], COMMERCE, "not covered"),
])
def test_a_regional_clause_that_was_read_covers_what_its_reading_says(citing, article, comma, target, d, listed, want):
    f = fault(citing=citing, article=article, comma=comma, target=target, d=d, repealer=None)
    clause, verdict = F.cure_of(f, [listed] if listed else [], RF.load_cures())
    assert (clause, verdict) == (None if want == "not covered" else listed or ADDED[target], want)


def test_a_clause_on_two_commi_covers_the_references_to_them():
    # "In luogo delle disposizioni di cui all'articolo 3, commi 4 e 5, della l. 287/1991, ove richiamate, si applicano le disposizioni ... di cui all'articolo 55"
    f = fault(citing=LIGURIA + "2007-01-02;1", article="Art. 154.", comma="7.", target="legge:1991-08-25;287", d=[3, 0, 0, 0], target_comma=[4, 1],
              result="comma-repealed", repealer="decreto.legislativo:2010-03-26;59")
    assert F.cure_of(f, [], RF.load_cures()) == ([LIGURIA + "2007-01-02;1", "art154"], "covered")
    assert F.cure_of(dict(f, target_comma=[1, 1]), [], RF.load_cures()) == (None, "not covered")
    assert F.cure_of(dict(f, citing="legge.regionale.friuli.venezia.giulia:1992-03-27;13"), [], RF.load_cures()) == (None, "not covered")  # another Region


def test_a_clause_for_what_a_provincial_law_repeals_covers_the_references_to_it():
    # "qualsiasi rinvio di disposizioni di legge o regolamentari alle disposizioni abrogate dalla presente legge si intende riferito alle
    # corrispondenti disposizioni della presente legge": not the references to what another law repealed
    f = fault(citing=BZ + "2001-08-10;8", article="Art. 49", comma="1.", target=BZ + "1998-12-17;13", d=[22, 0, 0, 0], result="article-repealed",
              repealer=BZ + "2022-07-21;5")
    assert F.cure_of(f, [], RF.load_cures()) == ([BZ + "2022-07-21;5", "art_22"], "covered")
    assert F.cure_of(dict(f, repealer=BZ + "2013-09-17;14"), [], RF.load_cures()) == (None, None)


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


@pytest.mark.parametrize("t, why", [
    # l.r. Campania 14/2011, art. 1
    ("Sono definanziati per il corrente esercizio finanziario gli interventi previsti dall'articolo 1, comma 164, della legge regionale 15 marzo 2011, n. 4.", "spending comma"),
    ("Per l'esercizio finanziario in corso è autorizzata la spesa di euro 10.000 di cui alla l.r. 5/1970.", "spending comma"),
    ("Per il corrente esercizio e per quelli successivi è autorizzata la spesa di euro 10.000 di cui alla l.r. 5/1970.", None),
    ("Per il corrente anno scolastico si applica la l.r. 5/1970.", None),
    # l.r. Lazio 14/1998, art. 13: a rule for every year
    ("La relazione di cui all'articolo 1 della l.r. 15/1977 deve contenere la situazione alla fine dell'anno in corso e gli effetti degli stanziamenti proposti.", None)])
def test_the_year_of_a_spending_comma_can_be_that_of_its_law(t, why):
    assert spent.spent("Disposizioni urgenti", "2011-08-04", t, now=2026) == why
    assert spent.spent("Disposizioni urgenti", "2011-08-04", t, now=2011) is None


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


def test_that_article_is_in_doubt_too_where_the_law_was_repealed_as_a_whole(index, monkeypatch, tmp_path):
    # l.r. Sardegna 11/2006, art. 70, repeals the law; by its comma 9 article 65 applies until the reform of the accounts
    target = "legge.regionale.sardegna:1983-05-05;11"
    path = write(tmp_path, "repeals.json", {"provisions": [{"target": target, "article": [65, 0], "why": "...", "note": "..."}]})
    monkeypatch.setattr(RF, "REPEALS", RF.load_repeals(path))
    tier = lambda d: RF.status_tier(fault(citing="legge.regionale.marche:2010-03-05;10", target=target, repealer=None, d=d), "fault")  # noqa: E731
    assert tier([65, 0, 0, 0]) == "repeal in doubt"
    assert tier([64, 0, 0, 0]) == tier(None) == "fault"  # the law itself is repealed


def test_a_law_that_the_repealing_act_keeps_for_the_laws_that_cite_it_is_no_fault_in_those(index, monkeypatch, tmp_path):
    # l.r. Lazio 29/1997, art. 39, comma 8: "sono fatte salve le disposizioni contenute nella l.r. 46/1977, espressamente richiamate nelle leggi stesse"
    target, park, other = "legge.regionale.lazio:1977-11-28;46", "legge.regionale.marche:2010-03-05;10", "legge.regionale.umbria:1999-03-02;3"
    path = write(tmp_path, "repeals.json", {"kept_for": [{"target": target, "citing": [park], "not": [other], "why": "...", "note": "..."}]})
    monkeypatch.setattr(RF, "REPEALS", RF.load_repeals(path))
    tier = lambda **kw: RF.status_tier(fault(**{"target": target, "repealer": None, "d": [6, 0, 0, 0], **kw}), "fault")  # noqa: E731
    assert {tier(citing=park, result=r) for r in ("act-repealed", "article-repealed", "comma-repealed")} == {"repeal in doubt"}
    assert tier(citing=park, d=None) == "repeal in doubt"
    assert tier(citing=other) == tier(citing=park, target="legge.regionale.lazio:1980-01-10;2") == tier(citing=park, result="article-missing") == "fault"


def test_the_repeal_reviews_are_well_formed():
    doc = json.load(open(os.path.join(ROOT, "data", "region-repeal-reviews.json"), encoding="utf-8"))
    assert doc["partial"] and doc["conditional"]
    for r in doc["partial"] + doc["conditional"] + doc["provisions"] + doc["kept_for"]:
        assert ":" in r["target"] and r["note"].strip() and r["why"].strip()
    assert all(len(r["article"]) == 2 for r in doc["provisions"])
    for r in doc["partial"]:
        assert r["kept"] is None or all(len(a) == 2 for a in r["kept"])
    for r in doc["kept_for"]:
        assert r["citing"] and not set(r["citing"]) & set(r["not"])
    for r in doc["settled"]:  # a clause [act, article, comma], or the repeal of a law or of an article
        assert r["why"].strip() and set(r) <= {"target", "article", "clause", "why"}
        assert len(r["clause"]) == 3 and "article" not in r if "clause" in r else ":" in r["target"] and len(r.get("article", "12")) == 2
    loaded = RF.load_repeals()
    assert set(loaded) == {"partial", "conditional", "provisions", "kept_for"} and len(loaded["partial"]) == len(doc["partial"])
    assert len(loaded["provisions"]) == len(doc["provisions"])
    assert len(loaded["kept_for"]) == sum(len(r["citing"]) for r in doc["kept_for"])
    # a repeal is in one list only: region_findings.py would take the first that fits
    laws = [r["target"] for kind in ("partial", "conditional", "whole", "stands") for r in doc[kind]]
    assert len(laws) == len(set(laws))


def test_the_documentation_counts_the_repeals_that_were_read():
    """The two sentences with these numbers are written by hand."""
    doc = json.load(open(os.path.join(ROOT, "data", "region-repeal-reviews.json"), encoding="utf-8"))
    n = {kind: len(rows) for kind, rows in doc.items() if isinstance(rows, list)}
    commi = [len(a["commas"]) for a in doc["articles"] if a.get("commas")]
    text = " ".join(open(os.path.join(ROOT, "docs", "regions.md"), encoding="utf-8").read().split())
    assert f"{n['partial']} repeals in part, {n['conditional']} from an event, {n['provisions']} articles, {n['kept_for']} laws kept for certain acts)" in text
    words = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"]
    assert f"{words[n['kept_for']]} laws are kept for some of the acts that cite them" in text
    for r in doc["kept_for"]:  # each of them by its number and year
        region, (day, number) = r["target"].split(":")[0].split(".")[-1].title(), r["target"].split(":")[1].split(";")
        assert f"l.r. {region} {number}/{day[:4]}" in text, r["target"]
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
            ("legge.regionale.molise:1991-03-10;1", "molise", False), ("legge.regionale.molise:1991-04-10;2", "molise", False),
            ("legge.provinciale.provincia.trento:2001-05-02;1", "provincia.trento", True)]
    cov = COV.coverage(acts)
    assert cov["molise"] == {"laws": 6, "with_text": 3, "first": 1988, "last": 1991, "empty_years": [1989],
                             "textless_years": [1991], "missing_numbers": 2}
    assert cov["provincia.trento"] == {"laws": 1, "with_text": 1, "first": 2001, "last": 2001, "empty_years": [],
                                       "textless_years": [], "missing_numbers": 0}


def test_coverage_writes_years_as_ranges():
    import coverage as COV
    assert COV.ranges([2000, 2001, 2002, 2003, 2017, 2019]) == "2000-2003, 2017, 2019"
    assert COV.ranges([]) == ""


def test_the_report_lists_the_spent_and_expired_tiers_the_doubtful_repeals_and_the_coverage(monkeypatch):
    import region_report as REP
    row = dict(citing="legge.regionale.marche:1990-03-05;10", article="Art. 1", comma="1.", target="legge.regionale.marche:1970-03-05;5",
               d="", target_comma="", timing="", result="act-repealed")
    rows = [dict(row, tier="spent"), dict(row, tier="expired"), dict(row, tier="repeal in doubt"), dict(row, tier="fault")]
    monkeypatch.setattr(REP.S, "load", lambda: (rows, [], {"corpus:all": 1, "corpus:marche:all": 1}, {"categories": {}}, {}))
    monkeypatch.setattr(REP, "coverage_rows", lambda: [{"region": "marche", "laws": "2144", "with_text": "2144", "first": "1971",
                                                        "last": "2026", "empty_years": "", "textless_years": "", "missing_numbers": "0"},
                                                       {"region": "molise", "laws": "800", "with_text": "800", "first": "1987",
                                                        "last": "2013", "empty_years": "1989", "textless_years": "1990-1991",
                                                        "missing_numbers": "52"}])
    block = REP.block()
    assert "| spent: " in block and "| expired: " in block and "| repeal in doubt: " in block
    assert "| Molise | 800 | 800 | 1987 | 2013 | 1989 | 1990-1991 | 52 |" in block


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
    assert "expired row is confirmed when" in RV.METHOD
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
