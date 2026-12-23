import collections
import csv
import json
import os

import readme_cited
from generate_cited import build_refs


def _act(key, desigs):
    return {"key": key, "base": key, "main": True, "articles": [{"desig": list(d)} for d in desigs]}


def _row(act_key, art):
    return {"status": "resolved", "act_key": act_key, "article": list(art), "text": "t", "citing_act": "cp",
            "citing_label": "1"}


def test_citation_of_an_act_that_could_not_be_downloaded_is_not_checked():
    acts = [_act("legge:1981-11-24;689", [(16, 0, 0, 0)])]
    sources = {"legge:1981-11-24;689": {"key": "legge:1981-11-24;689"},
               "legge:1990-01-01;1": {"requested": "legge:1990-01-01;1", "error": "no single act"}}
    refs, missing = build_refs(acts, [_row("legge:1981-11-24;689", (16, 0, 0, 0)),
                                      _row("legge:1990-01-01;1", (2, 0, 0, 0))], sources)
    assert [r["act_key"] for r in refs] == ["legge:1981-11-24;689"]
    assert [(m["status"], m["act_key"]) for m in missing] == [("not_found", "legge:1990-01-01;1")]
    assert missing[0]["reason"] == "act not found on Normattiva: no single act"


def test_citation_of_the_testo_unico_means_its_annexed_text():
    key = "regio.decreto:1933-12-11;1775"
    acts = [_act(key, [(1, 0, 0, 0)]), dict(_act(key + "#Testo unico", [(7, 0, 0, 0)]), base=key, main=False)]
    sources = {key: {"key": key}}
    by_text = dict(_row(key, (7, 0, 0, 0)), target_raw="del testo unico delle disposizioni di legge sulle acque")
    by_decree = dict(_row(key, (7, 0, 0, 0)), target_raw="del regio decreto 11 dicembre 1933, n. 1775")
    refs, _ = build_refs(acts, [by_text, by_decree], sources)
    assert [(r["target"], r["twin"]) for r in refs] == [(1, None), (0, 2), (1, 1)]


def test_article_the_citing_code_itself_repealed_is_a_transitional_reference():
    key = "decreto.legislativo:1995-03-17;174"
    stub = "PROVVEDIMENTO ABROGATO DAL D.LGS. 7 SETTEMBRE 2005, N. 209"
    acts = [{"key": key, "base": key, "main": True,
             "articles": [{"desig": [7, 0, 0, 0], "repealed": True, "text": stub},
                          {"desig": [8, 0, 0, 0], "repealed": True, "text": "ARTICOLO ABROGATO DALLA L. 5 MARZO 2024, N. 21"}]}]
    own = dict(_row(key, (7, 0, 0, 0)), citing_urn="urn:nir:stato:decreto.legislativo:2005-09-07;209~art338")
    other = dict(_row(key, (8, 0, 0, 0)), citing_urn="urn:nir:stato:decreto.legislativo:2005-09-07;209~art338")
    refs, missing = build_refs(acts, [own, other], {key: {"key": key}})
    assert [tuple(r["article"]) for r in refs] == [(8, 0, 0, 0)]
    assert [(m["status"], m["reason"]) for m in missing] == [("historical", "repealed by the citing act itself")]


def test_article_inside_the_single_article_of_a_conversion_law_is_not_checked():
    # L. 1766/1927: "Articolo unico. Sono convertiti in legge ... dal testo seguente: ... Art. 12. ..."
    key = "legge:1927-06-16;1766"
    text = "Sono convertiti in legge colle modificazioni risultanti dal testo seguente:\n\nArt. 12.\n\nI Comuni ..."
    acts = [{"key": key, "base": key, "main": True, "articles": [{"desig": [1, 0, 0, 0], "text": text}]}]
    refs, missing = build_refs(acts, [_row(key, (12, 0, 0, 0)), _row(key, (99, 0, 0, 0))], {key: {"key": key}})
    assert [tuple(r["article"]) for r in refs] == [(99, 0, 0, 0)]
    assert [(m["status"], tuple(m["article"])) for m in missing] == [("set_aside", (12, 0, 0, 0))]
    assert "single article" in missing[0]["reason"]


def test_article_of_a_decree_a_single_article_law_converts_is_not_checked():
    # L. 14/1967: "E' convertito in legge il decreto-legge ..., con le seguenti modificazioni: ... articolo 6"
    key = "legge:1967-02-16;14"
    text = ("E' convertito in legge il decreto-legge 21 dicembre 1966, n. 1090, con le seguenti modificazioni:\n\n"
            "L'articolo 1 e' soppresso, e le relative disposizioni sono assorbite nel nuovo testo dell'articolo 6.")
    acts = [{"key": key, "base": key, "main": True, "articles": [{"desig": [1, 0, 0, 0], "text": text}]}]
    refs, missing = build_refs(acts, [_row(key, (6, 0, 0, 0))], {key: {"key": key}})
    assert refs == [] and [m["status"] for m in missing] == ["set_aside"]


def test_article_of_a_treaty_whose_text_normattiva_does_not_carry_is_not_checked():
    key = "legge:1966-10-04;876"
    acts = [{"key": key, "base": key, "main": True, "articles": [
        {"desig": [1, 0, 0, 0], "text": "Il Presidente della Repubblica e' autorizzato a ratificare la Convenzione ..."},
        {"desig": [2, 0, 0, 0], "text": "Piena ed intera esecuzione e' data alla Convenzione di cui all'articolo precedente"}]}]
    refs, missing = build_refs(acts, [_row(key, (5, 0, 0, 0)), _row(key, (2, 0, 0, 0))], {key: {"key": key}})
    assert [tuple(r["article"]) for r in refs] == [(2, 0, 0, 0)]
    assert [m["status"] for m in missing] == ["set_aside"] and "treaty" in missing[0]["reason"]


def test_wrong_details_compare_the_cited_identity_with_the_act_held_under_its_number():
    # com 2262-bis: "legge 28 marzo 1983, n. 78" is the law of 23 March (28 March is the Gazzetta's date);
    # com 324: "decreto legislativo n. 1199 del 1971" is a D.P.R.; a regio decreto-legge named "decreto-legge" is not
    from generate_cited import details, gen_details
    held = [
        {"cited": "legge:1983-03-28;78", "search": {"hits": 1, "found": ["LEGGE 23 marzo 1983, n. 78"]},
         "held": {"key": "legge:1983-03-23;78", "urn": "urn:nir:stato:legge:1983-03-23;78"}},
        {"cited": "decreto.legislativo:1971;1199", "search": {"hits": 1, "found": ["DECRETO DEL PRESIDENTE DELLA "
                                                                                  "REPUBBLICA 24 novembre 1971, n. 1199"]},
         "held": {"key": "decreto.del.presidente.della.repubblica:1971-11-24;1199",
                  "urn": "urn:nir:stato:decreto.del.presidente.della.repubblica:1971-11-24;1199"}},
        {"cited": "decreto.legge:1936-06-18;1853", "search": {"hits": 1, "found": ["REGIO DECRETO-LEGGE ..."]},
         "held": {"key": "regio.decreto.legge:1936-06-18;1853",
                  "urn": "urn:nir:stato:regio.decreto.legge:1936-06-18;1853"}},
        {"cited": "legge:1990-01-01;5", "search": {"hits": 2, "found": ["LEGGE ...", "DECRETO ..."]},
         "error": "2 acts under n. 5 of 1990"},
    ]
    rows = [dict(_row("legge:1983-03-28;78", (3, 0, 0, 0)), citing_act="com", citing_label="2262-bis"),
            dict(_row("legge:1983-03-28;78", (4, 0, 0, 0)), citing_act="com", citing_label="2262-bis"),
            dict(_row("decreto.legislativo:1971;1199", (1, 0, 0, 0)), citing_act="com", citing_label="324"),
            dict(_row("legge:1990-01-01;5", (1, 0, 0, 0)), citing_act="cc", citing_label="1"),
            dict(_row("legge:1983-03-28;78", (5, 0, 0, 0)), status="historical", citing_act="cc", citing_label="2")]
    named, proved, noted = details(held, rows)
    assert [(d["id"], d["cited"], d["held"], d["mismatch"], d["citing"]) for d in proved] == [
        (0, "L. 78/1983", "L. 78/1983", ["date"], ["com 2262-bis"]),
        (1, "D.Lgs. 1199/1971", "D.P.R. 1199/1971", ["type"], ["com 324"])]
    assert [(n["cited"], n["citing"]) for n in noted] == [("L. 5/1990", ["cc 1"])]
    lean = gen_details(named, proved)
    assert "⟨0, ⟨.legge, 1983, 3, 28, 78⟩, ⟨.legge, 1983, 3, 23, 78⟩, 1⟩" in lean
    assert "⟨1, ⟨.decretoLegislativo, 1971, 0, 0, 1199⟩, ⟨.dpr, 1971, 11, 24, 1199⟩, 1⟩" in lean
    assert "⟨2, ⟨.decretoLegge, 1936, 6, 18, 1853⟩, ⟨.regioDecretoLegge, 1936, 6, 18, 1853⟩, 1⟩" in lean
    assert "theorem wrong : wrongDetails named = [(0, [.date]), (1, [.type])] := by decide +kernel" in lean


def test_annexed_texts_whose_labels_differ_only_in_case_get_names_one_disk_can_hold(tmp_path, monkeypatch):
    # R.D. 329/1938 has two annexed texts, "TESTO UNICO" and "Testo unico". RD329_1938_TESTOUNICO.lean and
    # RD329_1938_TestoUnico.lean are one file on macOS and Windows, where the build then fails.
    import json

    import generate_cited

    key = "regio.decreto:1938-02-24;329"
    art = {"desig": [1, 0, 0, 0]}
    (tmp_path / "cited").mkdir()
    (tmp_path / "cited" / "regio.decreto_1938-02-24_329.json").write_text(json.dumps({
        "urn": "urn:nir:stato:" + key, "anomalies": [], "approval_decree": False, "articles": [art],
        "annexes": {"Testo unico": [art], "TESTO UNICO": [art, art]}}))
    (tmp_path / "cited.json").write_text("[]")
    (tmp_path / "sources.json").write_text(json.dumps({"acts": [{"requested": key, "key": key}]}))
    monkeypatch.setattr(generate_cited, "MODEL", str(tmp_path))
    monkeypatch.setattr(generate_cited, "SOURCES", str(tmp_path / "sources.json"))
    acts, _, _ = generate_cited.load()
    assert [(a["name"], a["part"], len(a["articles"])) for a in acts] == [
        ("RD329_1938", None, 1), ("RD329_1938_TESTOUNICO", "TESTO UNICO", 2), ("RD329_1938_TestoUnico_2", "Testo unico", 1)]


def test_the_later_of_names_one_disk_would_hold_as_one_file_takes_the_next_free_number():
    from generate_cited import _apart

    for names, want in [
        (["A", "a", "A"], ["A", "a_2", "A_3"]),                      # three names
        (["X", "x_2", "x"], ["X", "x_2", "x_3"]),                    # the number is taken too
        (["RD1_1900", "RD1_1900"], ["RD1_1900", "RD1_1900_2"]),      # the same name twice
        (["L1_1990", "DL1_1990"], ["L1_1990", "DL1_1990"]),          # different names stay as they are
    ]:
        acts = [{"name": n} for n in names]
        _apart(acts)
        assert [a["name"] for a in acts] == want


def test_the_notes_of_the_readings_follow_their_findings_when_the_numbers_move():
    # a citation added before the others moves every number: each note stood beside another finding (#27)
    faults = [{"id": "3", "kind": "toRepealed", "citing_act": "cc", "citing_article": "2638",
               "cited_act": "D.Lgs. 58/1998", "cited_article": "116"},
              {"id": "4", "kind": "annexOnly", "citing_act": "cc", "citing_article": "2638",
               "cited_act": "D.Lgs. 58/1998", "cited_article": "116"}]
    readings = [{"id": 2, "kind": "toRepealed", "citing": "cc 2638", "cites": "D.Lgs. 58/1998 art. 116", "note": "moved"},
                {"id": 3, "kind": "toRepealed", "citing": "cc 1", "cites": "L. 1/1990 art. 1", "note": "another"}]
    note = readme_cited.notes_of({"faults": {"rows": readings}})
    assert [note(f) for f in faults] == ["moved", ""]
    assert readme_cited.notes_of({})(faults[0]) == ""


def test_every_finding_on_the_cited_acts_has_its_reading():
    results = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
    with open(os.path.join(results, "cited-faults.csv"), encoding="utf-8", newline="") as f:
        faults = list(csv.DictReader(f))
    with open(os.path.join(results, "cited-verdicts.json"), encoding="utf-8") as f:
        read = json.load(f)["faults"]
    assert read["of"] == read["read"] == len(read["rows"]) == len(faults)
    assert collections.Counter((int(r["id"]), r["kind"], r["citing"], r["cites"]) for r in read["rows"]) == \
        collections.Counter((int(f["id"]), *readme_cited.finding(f)) for f in faults)
