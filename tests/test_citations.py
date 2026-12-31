"""The table of who cites whom (tools/citations.py) and the command that reads it (tools/who_cites.py)."""
import csv
import gzip
import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "state"))

import citations as C  # noqa: E402
import recall as M  # noqa: E402
import refkey as K  # noqa: E402
import who_cites as W  # noqa: E402

L400 = "legge:1988-08-23;400"
L241 = "legge:1990-08-07;241"
DL1 = "decreto.legge:2015-01-05;1"
D17 = [17, 0, 0, 0]
F = "in force"
LAZIO = "legge.regionale.lazio:2001-01-01;9"


def ref(target=L400, result="ok", article="Art. 2.", comma="1.", part=0, d=D17, c=None, tpart=0, src=DL1, how="tag+text",
        around=""):
    return [src, part, "art_2", "art_2__para_1", target, tpart, d, c, how, result, article, comma, around]


def test_a_row_says_the_citing_and_the_cited_provision():
    assert C.row(ref(c=[3, 1])) == (DL1, "2", "1", L400, "17", "3", "ok", "rule")


def test_the_comma_is_the_label_the_text_prints_not_its_place():
    """Normattiva numbers the ids of the commi in order: the second comma can be 1-bis."""
    assert C.row(ref(comma="1-bis."))[2] == "1-bis"


def test_an_annexed_text_is_told_from_the_act():
    r = C.row(ref(part=1, tpart=2, article="Art. 2 bis"))
    assert r[:2] == (DL1 + "~ann1", "2-bis") and r[3] == L400 + "~ann2"


def test_a_row_is_the_key_a_finding_has():
    f = {"citing": DL1, "part": 1, "article": "Art. 2 bis", "comma": "1.", "target": L400, "target_part": 0,
         "d": D17, "target_comma": [3, 2]}
    assert C.key_of(C.row(ref(part=1, c=[3, 2], article="Art. 2 bis"))) == K.reference_key(f)


def test_a_place_with_no_label_is_left_empty():
    assert C.row(ref(article=None, comma=""))[:3] == (DL1, "", "")


def test_a_reference_to_a_whole_act_has_no_article():
    assert C.row(ref(d=None, tpart=None, result="ok-act")) == (DL1, "2", "1", L400, "", "", "ok-act", "rule")


@pytest.mark.parametrize("target, result", [("@outside", "outside"), ("@unresolved", "unresolved"), (L400, "unresolved")])
def test_a_reference_whose_act_is_not_known_or_not_trusted_is_no_row(target, result):
    assert C.row(ref(target=target, result=result)) is None


@pytest.mark.parametrize("around, where", [
    ("", "rule"), ("quoted text", "quoted"), ("amending comma", "amendment"), ("repealing comma", "amendment"),
    ("list under a repealing lead-in", "amendment"), ("the act that repealed it", "amendment"), ("recital", "recital"),
    ("source note", "note"), ("saving clause", "past"), ("date of the act", "past"), ("other act named", "unsure"),
    ("regional amending comma", "amendment"), ("repeal list annex", "amendment"), ("regional redirect clause", "amendment"),
    ("title of another act", "title")])
def test_a_row_says_what_the_words_around_it_are(around, where):
    assert C.row(ref(around=around))[7] == where


def test_a_bare_number_in_an_amending_comma_that_names_no_other_act_may_be_of_the_act_amended():
    """D.P.R. 739/1981, art. 8: "L'art. 17 e' sostituito dal seguente" is article 17 of d.P.R. 636/1972, named in article 1."""
    assert C.row(ref(target=DL1, how="bare", around="amending comma"))[7] == "unsure"
    assert C.row(ref(target=DL1, how="named", around="amending comma"))[7] == "amendment"


def test_words_around_a_reference_the_tool_does_not_know_stop_it():
    with pytest.raises(KeyError):
        C.row(ref(around="something new"))


@pytest.mark.parametrize("around, how, aside", [
    ("quoted text", "bare", True), ("quoted text", "named", True), ("heading", "bare", True), ("quoted text", "tag+text", False),
    ("other act named", "bare", False), ("", "bare", False)])
def test_an_article_number_in_words_written_into_another_act_is_not_the_act_s_own(around, how, aside):
    """L. 151/1975, art. 23, writes "il divieto dell'articolo 89" into the Codice civile: art. 89 of the code."""
    assert C.misread(ref(target=DL1, around=around, how=how)) is aside
    assert not C.misread(ref(target=L400, around="quoted text", how=how))


def write_refs(folder, refs):
    os.makedirs(folder, exist_ok=True)
    with gzip.open(folder / "w.jsonl.gz", "wt") as f:
        f.writelines(json.dumps(r) + "\n" for r in refs)
    for other in ("w.findings.jsonl.gz", "w.redirects.jsonl.gz"):
        with gzip.open(folder / other, "wt") as f:
            f.write("not a reference\n")
    return str(folder)


def test_the_tables_count_repeated_references_and_keep_an_act_s_own_apart(tmp_path):
    folder = write_refs(tmp_path, [ref(), ref(), ref(result="article-repealed"), ref(target=DL1, d=[5, 0, 0, 0]),
                                   ref(target="@outside", result="outside"), ref(target=DL1, how="bare", around="quoted text")])
    others, own, aside = C.tables(folder)
    assert others == [(DL1, "2", "1", L400, "17", "", "article-repealed", "rule", F, 1), (DL1, "2", "1", L400, "17", "", "ok", "rule", F, 2)]
    assert own == [(DL1, "2", "1", DL1, "5", "", "ok", "rule", F, 1)]
    assert aside == {"ok": 1}


def test_a_row_says_when_the_citing_act_is_not_known_to_be_in_force(tmp_path):
    """Some Regions publish a law as it was first printed, and do not say whether it is in force."""
    folder = write_refs(tmp_path, [ref(src=LAZIO), ref(src=LAZIO, part=1), ref()])
    others, _, _ = C.tables(folder, doubts={LAZIO: "status not given"})
    assert {(r[0], r[8]) for r in others} == {(LAZIO, "status not given"), (LAZIO + "~ann1", "status not given"), (DL1, F)}
    assert len(C.COLUMNS) == len(others[0]) and C.COLUMNS[8] == "citing_act"


def test_the_acts_in_doubt_are_those_the_findings_report_apart(tmp_path):
    """As in tools/regions/region_findings.py: no status comes before an original text."""
    path = tmp_path / "lazio.jsonl.gz"
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for key, text in (("a", "originale (BUR)"), ("b", "vigente"), ("c", "original"), ("d", None), (None, "original")):
            f.write(json.dumps({"key": key, "text": text}) + "\n")
    status = {"a": "live", "b": "", "c": "", "d": "repeal-listed", "e": "live"}
    assert C.acts_in_doubt(status, [str(path)]) == {"a": "original text", "b": "status not given", "c": "status not given"}


def test_a_published_finding_is_never_left_out():
    with pytest.raises(SystemExit, match="S: article-repealed: 1 left out"):
        C.check(([], [], {"ok": 1, "article-repealed": 1}), {"judged:ok": 1, "judged:article-repealed": 1}, "S")


def test_a_bare_number_in_a_comma_that_amends_another_act_is_not_the_act_s_own(tmp_path):
    """L. 42/1999, art. 3: "Alla legge 5 febbraio 1992, n. 175, sono apportate ...: a) all'articolo 1, comma 1, dopo le parole"."""
    own = dict(target=DL1, how="bare", around="other act named")
    folder = write_refs(tmp_path, [ref(comma="1."), ref(comma="1.", **own), ref(comma="2.", around="amending comma"), ref(comma="2.", **own),
                                   ref(comma="3.", around="regional amending comma"), ref(comma="3.", **own)])
    others, own, aside = C.tables(folder)
    assert [r[2] for r in own] == ["1"] and own[0][7] == "unsure" and aside == {"ok": 2}
    assert [r[7] for r in others] == ["rule", "amendment", "amendment"]


def test_references_read_before_the_labels_were_kept_stop_the_tool(tmp_path):
    with pytest.raises(SystemExit, match="refs.py"):
        C.tables(write_refs(tmp_path, [ref()[:10]]))


def test_the_tables_are_held_to_the_counts_of_the_proofs():
    """The references left out were judged too: they are in the count."""
    made = ([(DL1, "2", "1", L400, "17", "", "ok", "rule", F, 2), (DL1, "2", "1", L400, "17", "", "historical:act-repealed", "note", F, 9)],
            [(DL1, "2", "1", DL1, "17", "", "unknown", "rule", F, 4)], {"ok": 3})
    C.check(made, {"judged:ok": 5, "judged:all": 5, "judged:act-repealed": 0, "fault:x": 7}, "S")
    with pytest.raises(SystemExit, match="S: ok: 5 in the table, 6 in counts.json"):
        C.check(made, {"judged:ok": 6, "judged:all": 6}, "S")
    with pytest.raises(SystemExit, match="act-repealed: 0 in the table, 1 in counts.json"):
        C.check(made, {"judged:ok": 5, "judged:act-repealed": 1}, "S")


def test_the_most_cited_count_acts_in_force_not_repeated_references():
    rows = [("legge:2001-01-01;1", "1", "", L400, "17", "3", "ok", "rule", F, 50), ("legge:2001-01-01;2", "1", "", L241, "2", "", "ok", "rule", F, 1),
            ("legge:2001-01-01;3~ann1", "1", "", L241, "2", "1", "ok", "rule", F, 1),
            ("legge:2001-01-01;3", "4", "", L241, "", "", "ok-act", "recital", F, 1),
            ("legge:2001-01-01;4", "1", "", L400, "17", "", "article-repealed", "rule", F, 1),
            ("legge:2001-01-01;4", "1", "", L400, "17", "", "unknown", "rule", F, 1)]
    assert C.most(rows, 5) == [(L241, "", 2, 3), (L400, "", 1, 50)]
    assert C.most(rows, 5, articles=True) == [(L241, "2", 2, 2), (L400, "17", 1, 50)]
    assert len(C.most(rows, 1)) == 1


def test_a_sample_is_the_same_each_time_and_takes_references_that_hold():
    rows = [(DL1, str(i), "1", L400, "17", "", "ok" if i % 2 else "act-repealed", "rule", F, 1) for i in range(60)]
    drawn = C.draw(rows, 10, 1)
    assert drawn == C.draw(list(reversed(rows)), 10, 1) != C.draw(rows, 10, 2)
    assert len(set(drawn)) == 10 and {r[6] for r in drawn} == {"ok"}
    assert len(C.draw(rows, 100, 1)) == 30


def test_a_sample_stays_when_other_rows_come_and_go():
    """The readings of a sample are kept: a table made again must not draw all of it anew."""
    rows = [(DL1, str(i), "1", L400, "17", "", "ok", "rule", F, 1) for i in range(60)]
    drawn = C.draw(rows, 10, 1)
    gone = next(r for r in rows if r not in drawn)
    assert C.draw([r for r in rows if r != gone], 10, 1) == drawn
    assert [r[:7] for r in C.draw([(*r[:7], "unsure", F, 2) for r in rows], 10, 1)] == [r[:7] for r in drawn]
    twice = rows + [(*r[:7], "unsure", F, 1) for r in rows]
    assert [r[:7] for r in C.draw(twice, 10, 1)] == [r[:7] for r in drawn]


def test_the_page_gives_the_counts_and_the_sample():
    made = {"state": ([(DL1, "2", "1", L400, "17", "3", "ok", "rule", F, 2), (DL1, "2", "1", L400, "17", "", "act-repealed", "rule", F, 1)],
                      [(DL1, "2", "1", DL1, "1", "", "ok", "unsure", F, 4)], {"ok": 1234}),
            "regions": ([(LAZIO, "", "", L400, "", "", "unknown", "rule", "status not given", 5),
                         (LAZIO, "", "2", L400, "", "", "unknown", "rule", "original text", 1003)], [], {})}
    readings = {"read": "27 December 2026", "seed": 1, "rows": [
        {"corpus": "state", "reading": "right"}, {"corpus": "state", "key": "a->b", "reading": "wrong", "note": "it cites article 18"},
        {"corpus": "regions", "reading": "right"}]}
    recall = {"read": "31 December 2026", "seed": 7, "pieces": [
        {"corpus": "state", "citing": DL1, "article": "2", "comma": "1", "from": 0,
         "cites": [{"act": L400, "article": "17"}, {"act": L241, "article": "", "why": "no link"}]}]}
    page = C.page(made, readings, recall)
    assert "| state law, an article | 1 | 1 | 100%" in page and "| state law, a whole act | 1 | 0 | 0%" in page
    assert "has not been measured" not in page
    assert "| state law | 7 | 6 | 1 | 0 | 0 |" in page
    assert "| regional law | 1,008 | 0 | 0 | 0 | 1,008 |" in page
    assert "5 references are in regional acts whose source does not say" in page and "1,003 in acts" in page
    assert "| state law | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 4 |" in page
    assert "1,234 in state law" in page
    assert "| `legge:1988-08-23;400` | 17 | 1 | 2 |" in page
    assert "State law: 2 rows read, 1 right, 1 wrong" in page and "Wrong: `a->b`: it cites article 18" in page


def test_the_counts_say_how_many_rows_and_references_there_are():
    made = {"state": ([(DL1, "2", "1", L400, "17", "3", "ok", "rule", F, 2), (DL1, "2", "1", L400, "17", "", "act-repealed", "rule", F, 1),
                       (DL1, "2", "2", L400, "17", "", "historical:act-repealed", "past", F, 3)],
                      [(DL1, "2", "1", DL1, "1", "", "ok", "unsure", F, 4)], {"ok": 7}),
            "regions": ([(LAZIO, "", "", L400, "", "", "unknown", "rule", "status not given", 5)], [], {})}
    recall = {"pieces": [{"corpus": "state", "citing": DL1, "article": "2", "comma": "1", "from": 0, "cites": [
        {"act": L400, "article": "17"}, {"act": L400, "article": "18"}, {"act": L241, "article": ""}]}]}
    n = C.counts(made, recall)
    assert n["state"].pop("named in the texts read") == {"article": {"named": 2, "found": 1}, "act": {"named": 1, "found": 0}}
    assert n["state"] == {"rows": {"state.csv": 3, "state-own.csv": 1}, "references": 10, "in force": 6, "already dead": 1,
                          "named as it was": 3, "not judged": 0, "left out": {"ok": 7},
                          "citing act": {F: 10, "status not given": 0, "original text": 0},
                          "most cited": {"act": L400, "article": "17", "acts": 1, "references": 2}}
    assert n["regions"]["not judged"] == 5 and n["regions"]["most cited"] is None
    assert n["regions"]["citing act"]["status not given"] == 5


def test_the_published_tables_count_what_the_proofs_count():
    """The tables, their counts and docs/citations.md are of the same day as the counts of the proofs. A change of the results
    that does not make them again stops here: run tools/citations.py."""
    with open(os.path.join(C.OUT, "counts.json"), encoding="utf-8") as f:
        said = json.load(f)
    made = {}
    for corpus in C.CORPORA:
        made[corpus] = tuple([(*r[:-1], int(r[-1])) for r in _rows(name)] for name in (f"{corpus}.csv", f"{corpus}-own.csv")) + (
            said[corpus]["left out"],)
        with open(os.path.join(ROOT, "results", corpus, "counts.json"), encoding="utf-8") as f:
            C.check(made[corpus], json.load(f), corpus)
    with open(C.READINGS, encoding="utf-8") as f, open(M.READINGS, encoding="utf-8") as g:
        readings, recall = json.load(f), json.load(g)
    assert C.counts(made, recall) == said
    text = C.page(made, readings, recall)
    with open(C.PAGE, encoding="utf-8") as f:
        assert f.read() == text


def _rows(name):
    with open(os.path.join(C.OUT, name), encoding="utf-8", newline="") as f:
        rows = csv.reader(f)
        assert next(rows) == C.COLUMNS
        return list(rows)


ROWS = [(DL1, "2", "1", L400, "17", "3", "ok", "rule", F, 2), (DL1, "2", "1", L400, "17", "", "article-repealed", "rule", F, 1),
        (DL1, "2", "1", L400, "", "", "ok-act", "rule", F, 1), (DL1, "2", "1", L400, "17-bis", "", "ok", "rule", F, 1),
        ("legge:2001-01-01;9", "1", "", L400, "17", "1", "historical:article-repealed", "rule", F, 1),
        ("legge:2001-01-01;9", "1", "", "legge:1988-08-24;401", "17", "", "unknown", "rule", F, 1)]


def table(folder, rows=ROWS):
    for name in C.FILES:
        with open(folder / name, "w", encoding="utf-8") as f:
            C.write(f, rows if name == "state.csv" else [])
    return str(folder)


def test_the_table_is_read_as_it_was_written(tmp_path):
    assert list(W.read(table(tmp_path))) == ROWS


def test_who_cites_an_article_leaves_the_others_out(tmp_path):
    hits = W.cites(W.read(table(tmp_path)), L400, "17")
    assert [h[6] for h in hits] == ["ok", "article-repealed", "historical:article-repealed"]


def test_who_cites_a_comma_takes_the_references_to_that_comma(tmp_path):
    assert [h[5] for h in W.cites(W.read(table(tmp_path)), L400, "17", "3")] == ["3"]


def test_who_cites_an_act_takes_every_reference_to_it(tmp_path):
    assert len(W.cites(W.read(table(tmp_path)), L400)) == 5


def test_who_cites_finds_an_article_of_an_annexed_text(tmp_path):
    rows = [(DL1, "2", "1", L400 + "~ann1", "17", "", "ok", "rule", F, 1)]
    assert W.cites(rows, L400, "17") == rows


def test_the_summary_counts_what_a_repeal_would_leave_on_dead_text(tmp_path):
    hits = W.cites(W.read(table(tmp_path)), L400, "17")
    assert W.summary(hits) == {"references": 4, "acts": 2, "in force": 2, "already dead": 1, "named as it was": 1,
                               "not judged": 0,
                               "where": {"rule": 2}, "citing act": {F: 4}}


@pytest.mark.parametrize("words", ["legge 23 agosto 1988, n. 400", "legge n. 400 del 1988", "L. 400/1988", L400,
                                   "urn:nir:stato:legge:1988-08-23;400"])
def test_an_act_is_found_by_its_name(tmp_path, words):
    assert W.find_act(words, {r[3] for r in ROWS}) == L400


def test_a_code_is_found_by_its_name():
    assert W.find_act("codice civile", {"regio.decreto:1942-03-16;262"}) == "regio.decreto:1942-03-16;262"


def test_a_name_two_acts_share_is_refused():
    acts = {"decreto:2001-01-01;5", "legge:2001-02-01;5", "legge:2001-03-01;5"}
    with pytest.raises(SystemExit, match="legge:2001-02-01;5, legge:2001-03-01;5"):
        W.find_act("legge 5/2001", acts)


def test_a_name_no_act_has_is_refused():
    with pytest.raises(SystemExit, match="legge 5/2001"):
        W.find_act("legge 5/2001", {L400})


def test_the_command_prints_the_counts_and_the_places(tmp_path, capsys):
    W.main(["L. 400/1988", "17", "--table", table(tmp_path)])
    out = capsys.readouterr().out
    assert "4 references in 2 acts" in out
    assert f"{DL1}  art. 2 c. 1  -> art. 17 c. 3  (2 times)" in out


def test_the_command_writes_csv(tmp_path, capsys):
    W.main(["L. 400/1988", "17", "--csv", "--table", table(tmp_path)])
    got = list(csv.reader(capsys.readouterr().out.splitlines()))
    assert got[0] == C.COLUMNS and len(got) == 4


def test_the_command_says_when_the_citing_article_is_not_known(tmp_path, capsys):
    W.main(["L. 400/1988", "--table", table(tmp_path, [(DL1, "", "", L400, "", "", "ok-act", "rule", F, 1)])])
    assert f"{DL1}  (no article number)  -> the act" in capsys.readouterr().out


def test_the_command_says_which_citing_acts_may_not_be_in_force(tmp_path, capsys):
    rows = [(DL1, "1", "", L400, "17", "", "ok", "rule", F, 1), (LAZIO, "1", "", L400, "17", "", "ok", "recital", "status not given", 2)]
    W.main(["L. 400/1988", "17", "--table", table(tmp_path, rows)])
    out = capsys.readouterr().out
    assert "2 of the references are in acts whose source does not say whether they are in force" in out
    assert f"{LAZIO}  art. 1  -> art. 17  (2 times)  (recital)  (status not given)\n" in out
    assert f"{DL1}  art. 1  -> art. 17\n" in out
    W.main(["L. 400/1988", "17", "--table", table(tmp_path, rows[:1])])
    assert "does not say" not in capsys.readouterr().out


def test_the_command_ends_quietly_when_its_reader_stops(tmp_path):
    """"python3 -I tools/who_cites.py ... | head": 1,884 places are more than one page."""
    rows = [(DL1, str(i), "", L400, "17", "", "ok", "rule", F, 1) for i in range(20000)]
    p = subprocess.Popen([sys.executable, "-I", os.path.join(ROOT, "tools", "who_cites.py"), "L. 400/1988", "17", "--table",
                          table(tmp_path, rows)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    assert "20000 references" in p.stdout.readline()
    p.stdout.close()
    assert p.stderr.read() == ""
    p.stderr.close()
    p.wait()
