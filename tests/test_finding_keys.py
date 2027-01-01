"""The key of a finding (tools/state/refkey.py, #3): the reference itself, so that a row keeps its name when
the findings are generated again. The id is a row number and moves at every run."""
import collections
import csv
import gzip
import json
import os
import pickle
import re
import sys
import types

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "state"))

import findings as F  # noqa: E402
import gen_lean as G  # noqa: E402
import index as ixm  # noqa: E402
import refkey as K  # noqa: E402
import refs as R  # noqa: E402

PUBLISHED = {"state": os.path.join(ROOT, "results", "state", "findings.csv"),
             "regions": os.path.join(ROOT, "results", "regions", "findings.csv")}


def check_keys(path: str) -> None:
    """Fail when a row of a findings file has no key, when two rows share one, or when a key does not say
    what the columns of its row say."""
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert rows and "key" in rows[0], f"{path} has no key column"
    none = [r["id"] for r in rows if not r["key"]]
    assert not none, f"{len(none)} rows without a key, e.g. {none[:5]}"
    twice = [k for k, n in collections.Counter(r["key"] for r in rows).items() if n > 1]
    assert not twice, f"{len(twice)} keys shared by two or more rows, e.g. {twice[:5]}"
    if "citing" not in rows[0]:
        return
    assert "target_part" in rows[0], f"{path} has no target_part column"
    wrong = []
    for r in rows:
        # the columns leave out the part of the citing act and the place among equal references
        said = K.reference_key({"citing": r["citing"], "article": r["article"], "comma": r["comma"], "target": r["target"],
                                "target_part": int(r["target_part"]) if r["target_part"] else None,
                                "d": json.loads(r["d"] or "null"), "target_comma": json.loads(r["target_comma"] or "null")})
        if re.sub(r"#\d+$", "", re.sub(r"^([^~]*)~ann\d+", r"\1", r["key"])) != said:
            wrong.append((r["id"], r["key"], said))
    assert not wrong, f"{len(wrong)} keys that do not name their row, e.g. {wrong[:3]}"
    # the text of the target is said for an article the tools found, and for no other row
    odd = [r["id"] for r in rows if r["target_part"] and (not r["d"] or r["result"] == "article-missing")]
    assert not odd, f"{len(odd)} rows that place an article they do not name or did not find, e.g. {odd[:5]}"
    lost = [r["id"] for r in rows if not r["target_part"] and r["result"] in ("article-repealed", "comma-missing", "comma-repealed")]
    assert not lost, f"{len(lost)} rows about an article the tools read that do not say in which text, e.g. {lost[:5]}"
    if "unplaced" not in rows[0]:
        return  # the regional file: the column is for the dates, which are of state law
    # an article is in a text of the act, or the row says why it is in none (#30)
    mute = [r["id"] for r in rows if bool(r["unplaced"]) != bool(r["d"] and not r["target_part"])]
    assert not mute, f"{len(mute)} rows that do not say why their article is in no text, or say it of another, e.g. {mute[:5]}"
    assert {r["unplaced"] for r in rows if r["result"] == "article-missing"} <= {"missing"}
    assert {r["unplaced"] for r in rows} <= {"", "ambiguous", "annexed", "unknown", "missing", "no articles"}


def _file(tmp_path, keys) -> str:
    p = tmp_path / "findings.csv"
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "key"])
        w.writerows(["S%06d" % (i + 1), k] for i, k in enumerate(keys))
    return str(p)


def test_two_rows_that_share_a_key_fail_the_check(tmp_path):
    with pytest.raises(AssertionError, match="shared by two or more rows"):
        check_keys(_file(tmp_path, ["legge:2000-01-01;1~art1->legge:1990-01-01;9", "legge:2000-01-01;1~art1->legge:1990-01-01;9"]))
    with pytest.raises(AssertionError, match="without a key"):
        check_keys(_file(tmp_path, ["legge:2000-01-01;1~art1->legge:1990-01-01;9", ""]))
    check_keys(_file(tmp_path, ["legge:2000-01-01;1~art1->legge:1990-01-01;9#1", "legge:2000-01-01;1~art1->legge:1990-01-01;9#2"]))


@pytest.mark.parametrize("corpus", sorted(PUBLISHED))
def test_every_published_row_has_a_key_of_its_own_that_names_it(corpus):
    if not os.path.exists(PUBLISHED[corpus]):
        pytest.skip("no published findings")
    check_keys(PUBLISHED[corpus])


# --- the key is the reference: citing act, part, article and comma, and what they name ---

def _finding(**over) -> dict:
    f = {"citing": "decreto:2010-09-10;249", "part": 0, "article": "Art. 15.", "art_e": "art_15", "comma": "13.",
         "comma_e": "art_15__para_13", "target": "legge:1997-12-27;449", "target_part": 0, "d": [51, 0, 0, 0],
         "target_comma": [6, 1],
         "result": "comma-missing", "detail": "", "historical": None, "how": ["text", ""], "context": "",
         "key": "decreto:2010-09-10;249~art15~com13->legge:1997-12-27;449~art51~com6"}
    return dict(f, **over)


def test_the_key_names_the_citing_provision_and_the_provision_it_cites():
    assert K.reference_key(_finding()) == "decreto:2010-09-10;249~art15~com13->legge:1997-12-27;449~art51~com6"
    # a reference to an article, and one to a whole act, end where the words end
    assert K.reference_key(_finding(target_comma=None)) == "decreto:2010-09-10;249~art15~com13->legge:1997-12-27;449~art51"
    assert K.reference_key(_finding(d=None, target_comma=None)) == "decreto:2010-09-10;249~art15~com13->legge:1997-12-27;449"


def test_the_key_tells_an_annexed_text_from_the_acts_own_articles():
    # art. 30 of the second text annexed to a decree is not art. 30 of the decree
    own = K.reference_key(_finding(citing="regio.decreto:1902-03-27;81", article="Art. 30", comma=""))
    annexed = K.reference_key(_finding(citing="regio.decreto:1902-03-27;81", article="Art. 30", comma="", part=2))
    assert own == "regio.decreto:1902-03-27;81~art30->legge:1997-12-27;449~art51~com6"
    assert annexed == "regio.decreto:1902-03-27;81~ann2~art30->legge:1997-12-27;449~art51~com6"


def test_the_key_tells_the_cited_article_of_an_annexed_text_from_the_acts_own():
    # art. 5 of the civil code is art. 5 of the second text annexed to r.d. 262/1942: not art. 5 of the decree, and
    # not art. 5 of the first text annexed to it (#14)
    code = {"target": "regio.decreto:1942-03-16;262", "d": [5, 0, 0, 0], "target_comma": None}
    left = "decreto:2010-09-10;249~art15~com13->regio.decreto:1942-03-16;262"
    assert K.reference_key(_finding(**code, target_part=2)) == left + "~ann2~art5"
    assert K.reference_key(_finding(**code, target_part=1)) == left + "~ann1~art5"
    assert K.reference_key(_finding(**code, target_part=0)) == left + "~art5"
    # an article the tools placed in no text is written as the act's own: the column tells the two apart
    assert K.reference_key(_finding(**code, target_part=None)) == left + "~art5"
    assert K.reference_key({k: v for k, v in _finding(**code).items() if k != "target_part"}) == left + "~art5"
    # the comma follows the article, and each side of the arrow says its own text
    assert K.reference_key(_finding(part=1, target_part=2)) == (
        "decreto:2010-09-10;249~ann1~art15~com13->legge:1997-12-27;449~ann2~art51~com6")
    # a reference to a whole act names no article, so no text of it
    assert K.reference_key(_finding(d=None, target_comma=None, target_part=2)) == (
        "decreto:2010-09-10;249~art15~com13->legge:1997-12-27;449")


def test_designations_are_written_as_the_tools_show_them():
    key = K.reference_key(_finding(article="Art. 3 bis", comma="1-ter.", d=[648, 3, 1, 0], target_comma=[25, 2]))
    assert key == "decreto:2010-09-10;249~art3-bis~com1-ter->legge:1997-12-27;449~art648-ter.1~com25-bis"
    assert K.reference_key(_finding(article="ARTICOLO 16-bis.1.", comma="")).startswith("decreto:2010-09-10;249~art16-bis.1->")
    assert K.reference_key(_finding(comma="5bis)")).startswith("decreto:2010-09-10;249~art15~com5-bis->")


def test_a_key_says_the_provision_it_names_as_a_finding_writes_it():
    # the other way round of reference_key: a reading whose row is no longer a finding still says, by its key,
    # which provision it was about (the act, the article's designation and the comma's, as the columns write them)
    assert K.named("decreto:2010-09-10;249~art15~com13->legge:1997-12-27;449~art51~com6") == (
        "legge:1997-12-27;449", "[51, 0, 0, 0]", "[6, 1]")
    assert K.named("legge:2006-02-08;54~art4~com1->regio.decreto:1940-10-28;1443~ann1~art710") == (
        "regio.decreto:1940-10-28;1443", "[710, 0, 0, 0]", "")
    assert K.named("decreto:2010-09-10;249~ann2~art3-bis~com1-ter->legge:1997-12-27;449~art648-ter.1~com25-bis#2") == (
        "legge:1997-12-27;449", "[648, 3, 1, 0]", "[25, 2]")
    # a reference to a whole act names no article; the place among equal references is not part of the provision
    assert K.named("decreto:2010-09-10;249~art15->legge:1997-12-27;449") == ("legge:1997-12-27;449", "", "")
    assert K.named("decreto:2010-09-10;249->legge:1997-12-27;449#3") == ("legge:1997-12-27;449", "", "")
    for over in ({}, {"target_comma": None}, {"d": None, "target_comma": None}, {"target_part": 2}, {"part": 3},
                 {"d": [648, 3, 1, 0], "target_comma": [25, 2]}, {"d": [3, 0, 0, 2], "target_comma": [1, 1]}):
        f = _finding(**over)
        assert K.named(K.reference_key(f)) == (f["target"], json.dumps(f["d"]) if f["d"] else "",
                                               json.dumps(f["target_comma"]) if f["target_comma"] else "")
    for not_a_key in ("gone", "S004115", "decreto:2010-09-10;249~art15", "decreto:2010-09-10;249~art15->",
                      "decreto:2010-09-10;249~art15->legge:1997-12-27;449~artunico",
                      "decreto:2010-09-10;249|Art. 15.||legge:1997-12-27;449|||act-repealed"):
        with pytest.raises(ValueError):
            K.named(not_a_key)


@pytest.mark.parametrize("corpus", sorted(PUBLISHED))
def test_every_published_key_says_the_provision_its_row_names(corpus):
    if not os.path.exists(PUBLISHED[corpus]):
        pytest.skip("no published findings")
    with open(PUBLISHED[corpus], newline="", encoding="utf-8") as f:
        wrong = [(r["id"], r["key"]) for r in csv.DictReader(f) if K.named(r["key"]) != (r["target"], r["d"], r["target_comma"])]
    assert not wrong, f"{len(wrong)} keys that do not say the provision of their row, e.g. {wrong[:3]}"


def test_comma_01_is_not_comma_1():
    # an amendment puts comma 01 before comma 1, and art. 01 before art. 1: they are two provisions
    assert K.reference_key(_finding(comma="01.")).startswith("decreto:2010-09-10;249~art15~com01->")
    assert K.reference_key(_finding(comma="1.")).startswith("decreto:2010-09-10;249~art15~com1->")
    assert K.reference_key(_finding(article="Art. 01.", comma="")).startswith("decreto:2010-09-10;249~art01->")
    assert K.reference_key(_finding(article="Art. 03-bis.", comma="02-ter.")).startswith("decreto:2010-09-10;249~art03-bis~com02-ter->")
    # the comma named: [0, 1] is comma 01 and [1, 1] comma 1 (#11)
    assert K.reference_key(_finding(target_comma=[0, 1])).endswith("->legge:1997-12-27;449~art51~com01")
    assert K.reference_key(_finding(target_comma=[1, 1])).endswith("->legge:1997-12-27;449~art51~com1")
    for tc in ([0, 1], [0, 2], [1, 1], [1, 2]):
        assert K.named(K.reference_key(_finding(target_comma=tc))) == ("legge:1997-12-27;449", "[51, 0, 0, 0]", json.dumps(tc))
    for label in ("0", "001", "01-bis", "0.1"):  # no key writes these for a comma named
        with pytest.raises(ValueError):
            K.named(f"decreto:2010-09-10;249~art15->legge:1997-12-27;449~art51~com{label}")


def test_a_label_that_is_not_a_designation_is_kept_in_plain_signs():
    assert K.reference_key(_finding(article="Articolo unico.", comma="")).startswith("decreto:2010-09-10;249~artunico->")
    assert K.reference_key(_finding(article="Artiicolo unico", comma="")).startswith("decreto:2010-09-10;249~artunico->")
    assert K.reference_key(_finding(article="Art. 39-vicessemel.", comma="(2.)")).startswith(
        "decreto:2010-09-10;249~art39-vicessemel~com2->")
    # the number of a footnote after the label is not part of it; a number in brackets alone is the label
    assert K.reference_key(_finding(article="Art. 133 (15)", comma="")).startswith("decreto:2010-09-10;249~art133->")
    assert K.reference_key(_finding(article="Art. 133(15)", comma="")).startswith("decreto:2010-09-10;249~art133->")
    assert K.reference_key(_finding(comma="(1)")).startswith("decreto:2010-09-10;249~art15~com1->")
    assert K.reference_key(_finding(comma="3. (2)")).startswith("decreto:2010-09-10;249~art15~com3->")
    # a letter is a letter, not a Roman numeral; an annex without articles has neither label
    assert K.reference_key(_finding(comma="C.")).startswith("decreto:2010-09-10;249~art15~comc->")
    assert K.reference_key(_finding(article="", comma="", part=4)).startswith("decreto:2010-09-10;249~ann4->")
    for label in ("Art. 3 bis", "Articolo unico.", "(2.)", "A)", "1 bis 5", "Art. 8-quiqnuies.1.", '"6.', "''20 bis)"):
        key = K.reference_key(_finding(article=label, comma=label))
        assert not set(key) & set(' ,"\'#|()\n'), key


def test_the_place_is_written_only_where_a_reference_stands_more_than_once():
    a, b = "legge:2000-01-01;1~art1->legge:1990-01-01;9", "legge:2000-01-01;1~art2->legge:1990-01-01;9"
    assert K.number_keys([a, b, a, a]) == [a + "#1", b, a + "#2", a + "#3"]
    assert K.number_keys([]) == []


# --- the reference tool gives every finding its key (tools/state/refs.py, which the regions use too) ---

LAW9, CITING = "legge:1990-01-01;9", "legge:2000-01-01;1"
ART5 = "l'articolo 5 della legge 1 gennaio 1990, n. 9"  # repealed
ART7 = "l'articolo 7 della legge 1 gennaio 1990, n. 9"  # repealed


def _act(key: str, articles: list) -> dict:
    """A parsed act: articles is [(label, [(comma label, text), ...]), ...]."""
    arts = []
    for i, (label, commi) in enumerate(articles):
        e = "art_%d" % (i + 1)
        arts.append({"e": e, "n": label, "d": [i + 1, 0, 0, 0], "c": [{"e": "%s__para_%s" % (e, n.strip(".")) if n else "", "n": n, "t": t, "r": []}
                                               for n, t in commi]})
    return {"key": key, "title": "Disposizioni varie", "date": key.split(":")[1][:10], "mods": [],
            "parts": [{"name": "", "articles": arts}]}


def _process(tmp_path, monkeypatch, acts: list, others: dict = None) -> list:
    """The findings refs.process writes for a window of parsed acts that cite l. 9/1990, whose articles 5 and 7
    are repealed. others: more acts of the index by key, in place of the one made here where the key is the same."""
    live, gone = (False, {}, "", {}), (True, {}, "ARTICOLO ABROGATO DALLA L. 2 FEBBRAIO 1995, N. 3", {})
    law9 = {(n, 0, 0, 0): gone if n in (5, 7) else live for n in range(1, 9)}
    known = {LAW9: ixm.Act("legge", "1990-01-01", "9", "", "live", "", [("", law9, 8, 0)])}
    for a in acts:
        own = {(i + 1, 0, 0, 0): live for i in range(len(a["parts"][0]["articles"]))}
        known[a["key"]] = ixm.Act("legge", a["date"], a["key"].split(";")[1], "", "live", "", [("", own, len(own), 0)])
    known.update(others or {})
    by_dn, by_kyn = collections.defaultdict(list), collections.defaultdict(list)
    for k, a in known.items():
        by_dn[(a.date, a.number)].append(k)
        by_kyn[(a.kind, a.date[:4], a.number)].append(k)
    monkeypatch.setattr(R, "IX", {"acts": known, "by_dn": dict(by_dn), "by_kyn": dict(by_kyn), "src": {}})
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "refs").mkdir()
    with gzip.open(tmp_path / "w.jsonl.gz", "wt", encoding="utf-8") as o:
        for a in acts:
            o.write(json.dumps(a) + "\n")
    R.process((str(tmp_path / "w.jsonl.gz"), str(tmp_path / "refs" / "w.jsonl.gz")))
    with gzip.open(tmp_path / "refs" / "w.findings.jsonl.gz", "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def _rows(tmp_path) -> list:
    """The findings tools/state/findings.py makes of the references _process wrote."""
    (tmp_path / "model").mkdir()
    F.run(R.IX, str(tmp_path / "refs"), str(tmp_path / "model"), {}, "S", cure_readings=F.load_cures(path=""))
    with gzip.open(tmp_path / "model" / "findings.jsonl.gz", "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def test_every_finding_gets_its_key_from_the_reference_tool(tmp_path, monkeypatch, capsys):
    found = _process(tmp_path, monkeypatch, [_act(CITING, [("Art. 1.", [("1.", f"Si applica {ART5}."), ("2.", f"Si applica {ART7}.")])])])
    assert [f["key"] for f in found] == [f"{CITING}~art1~com1->{LAW9}~art5", f"{CITING}~art1~com2->{LAW9}~art7"]
    assert [(r["id"], r["key"]) for r in _rows(tmp_path)] == [("S000001", found[0]["key"]), ("S000002", found[1]["key"])]


def test_each_comma_of_a_list_is_judged_and_a_repealed_article_is_one_finding(tmp_path, monkeypatch, capsys):
    # "commi 1, 2 e 3 dell'articolo 4": only comma 1 was looked at, and comma 2 is repealed
    commi = {(1, 1): False, (2, 1): True, (3, 1): False}
    law = ixm.Act("legge", "1990-01-01", "9", "", "live", "", [
        ("", {(4, 0, 0, 0): (False, commi, "", {(2, 1): "COMMA ABROGATO DALLA L. 2 FEBBRAIO 1995, N. 3"}),
              (5, 0, 0, 0): (True, {}, "ARTICOLO ABROGATO DALLA L. 2 FEBBRAIO 1995, N. 3", {})}, 5, 0)])
    found = _process(tmp_path, monkeypatch, [_act(CITING, [("Art. 1.", [
        ("1.", "Si applicano i commi 1, 2 e 3 dell'articolo 4 della legge 1 gennaio 1990, n. 9."),
        ("2.", "Si applicano i commi 1, 2 e 3 dell'articolo 5 della legge 1 gennaio 1990, n. 9.")])])], {LAW9: law})
    assert [(f["key"], f["result"]) for f in found] == [
        (f"{CITING}~art1~com1->{LAW9}~art4~com2", "comma-repealed"), (f"{CITING}~art1~com2->{LAW9}~art5~com1", "article-repealed")]
    with gzip.open(tmp_path / "refs" / "w.jsonl.gz", "rt", encoding="utf-8") as f:
        assert [(r[6][0], r[7], r[9]) for r in map(json.loads, f)] == [
            (4, [1, 1], "ok"), (4, [2, 1], "comma-repealed"), (4, [3, 1], "ok"), (5, [1, 1], "article-repealed")]


def test_an_annexed_text_is_told_from_an_earlier_one_with_its_name(tmp_path, monkeypatch, capsys):
    # two annexed texts named "Allegato": "l'articolo 5" in the second is its own, and was judged in the first (#24)
    live, gone = (False, {}, "", {}), (True, {}, "ARTICOLO ABROGATO DALLA L. 2 FEBBRAIO 1995, N. 3", {})
    whole, broken = {(n, 0, 0, 0): live for n in range(1, 7)}, {(n, 0, 0, 0): gone if n == 5 else live for n in range(1, 7)}
    act = _act(CITING, [("Art. 1.", [("1.", "Sono approvati gli allegati.")])])
    annex = _act(CITING, [("Art. 1.", [("1.", "Si applica l'articolo 5.")])])["parts"][0]["articles"]
    act["parts"] += [{"name": "Allegato", "articles": []}, {"name": "Allegato", "articles": annex}]
    for i, (first, second, want) in enumerate(((broken, whole, []), (whole, broken, [f"{CITING}~ann2~art1~com1->{CITING}~ann2~art5"]))):
        known = ixm.Act("legge", "2000-01-01", "1", "", "live", "",
                        [("", {(1, 0, 0, 0): live}, 1, 0), ("Allegato", first, 6, 0), ("Allegato", second, 6, 0)])
        assert [f["key"] for f in _process(tmp_path / str(i), monkeypatch, [act], {CITING: known})] == want
    # where the index holds the texts in other places than the parsed act, the name gives the place, as it did
    known = ixm.Act("legge", "2000-01-01", "1", "", "live", "", [("", {(1, 0, 0, 0): live}, 1, 0), ("Allegato", broken, 6, 0)])
    act["parts"][1]["name"] = "Tabella"
    assert [f["key"] for f in _process(tmp_path / "joined", monkeypatch, [act], {CITING: known})] == [
        f"{CITING}~ann2~art1~com1->{CITING}~ann1~art5"]
    # and a text whose name the index does not hold is not judged in the text that has its place
    known = ixm.Act("legge", "2000-01-01", "1", "", "live", "", [("", {(1, 0, 0, 0): live}, 1, 0), ("Tabella", whole, 6, 0), ("Nota", broken, 6, 0)])
    assert _process(tmp_path / "unknown", monkeypatch, [act], {CITING: known}) == []
    # the first text of that name, also when the index holds it after the place the text has in the parsed act
    act["parts"] = [act["parts"][0], act["parts"][2]]
    known = ixm.Act("legge", "2000-01-01", "1", "", "live", "",
                    [("", {(1, 0, 0, 0): live}, 1, 0), ("Nota", whole, 6, 0), ("Allegato", broken, 6, 0), ("Allegato", whole, 6, 0)])
    assert [f["key"] for f in _process(tmp_path / "later", monkeypatch, [act], {CITING: known})] == [
        f"{CITING}~ann1~art1~com1->{CITING}~ann2~art5"]


def test_the_second_convention_of_a_ratification_law_has_its_own_articles(tmp_path, monkeypatch, capsys):
    # two texts named "Convenzione": "all'articolo 5" in the second was not judged, as the first has three articles (#24)
    live = (False, {}, "", {})
    act = _act(CITING, [("Art. 1.", [("1.", "E' autorizzata la ratifica.")])])
    act["title"] = "Ratifica ed esecuzione di due convenzioni"
    act["parts"] += [{"name": "Convenzione", "articles": []},
                     {"name": "Convenzione", "articles": _act(CITING, [("Art. 1.", [("1.", "Si provvede in conformita' all'articolo 5.")])])["parts"][0]["articles"]}]
    known = ixm.Act("legge", "2000-01-01", "1", "", "live", "", [("", {(1, 0, 0, 0): live}, 1, 0)] + [
        ("Convenzione", {(n, 0, 0, 0): live for n in range(1, last + 1)}, last, 0) for last in (3, 6)])
    _process(tmp_path, monkeypatch, [act], {CITING: known})
    with gzip.open(tmp_path / "refs" / "w.jsonl.gz", "rt", encoding="utf-8") as f:
        rows = [json.loads(line) for line in f]
    assert [(r[4], r[5], r[6], r[9]) for r in rows] == [(CITING, 2, [5, 0, 0, 0], "ok")]


def test_a_reference_keeps_the_label_of_its_place(tmp_path, monkeypatch, capsys):
    # the articles of an annexed text have no id on Normattiva: only their label tells one from the other
    act = _act(CITING, [("Art. 1.", [("1.", "E' approvato il testo unico.")])])
    texts = _act(CITING, [("Art. 1", [("1.", f"Si applica {ART5}.")]), ("Art. 2 bis", [("", f"Si applica {ART7}.")])])["parts"][0]["articles"]
    act["parts"].append({"name": "Testo unico", "articles": [dict(a, e="", c=[dict(c, e="") for c in a["c"]]) for a in texts]})
    live = (False, {}, "", {})
    known = ixm.Act("legge", "2000-01-01", "1", "", "live", "", [("", {(1, 0, 0, 0): live}, 1, 0),
                                                                 ("Testo unico", {(1, 0, 0, 0): live, (2, 2, 0, 0): live}, 2, 0)])
    _process(tmp_path, monkeypatch, [act], {CITING: known})
    with gzip.open(tmp_path / "refs" / "w.jsonl.gz", "rt", encoding="utf-8") as f:
        rows = [json.loads(line) for line in f]
    assert [(r[1], r[2], r[10], r[11]) for r in rows] == [(1, "", "Art. 1", "1."), (1, "", "Art. 2 bis", "")]


def test_a_reference_says_what_the_words_around_it_are(tmp_path, monkeypatch, capsys):
    # an article number inside the words written into another law is that law's, and the first words of an article can be its
    # own heading; one that stands beside another act may be of either
    commi = [("1.", "Alle imprese di cui alla legge 1 gennaio 1990, n. 9, si applica l'articolo 3."),
             ("2.", "L'articolo 8 della legge 1 gennaio 1990, n. 9, e' sostituito dal seguente: \"Resta fermo l'articolo 3. Si applica "
                    "l'articolo 6 della legge 1 gennaio 1990, n. 9\"."),
             ("3.", "Si applica l'articolo 6 della legge 1 gennaio 1990, n. 9."),
             ("4.", "Si applica l'articolo 3."),
             ("5.", "Visto l'articolo 6 della legge 1 gennaio 1990, n. 9;")]
    live = [(f"Art. {n}.", [("", "Testo.")]) for n in (2, 3, 4)]
    act = _act(CITING, [("Art. 1.", commi)] + live + [("Art. 5.", [("", "Art. 5. Si applica l'articolo 3.")])])
    for n, a in enumerate(act["parts"][0]["articles"], 1):
        a["d"] = [n, 0, 0, 0]
    _process(tmp_path, monkeypatch, [act])
    with gzip.open(tmp_path / "refs" / "w.jsonl.gz", "rt", encoding="utf-8") as f:
        rows = [json.loads(line) for line in f]
    said = {(r[10] + r[11], "own" if r[4] == CITING else "l. 9", r[6][0]): r[12] for r in rows if r[9] != "unresolved" and r[6]}
    assert said == {("Art. 1.1.", "own", 3): "other act named",
                    ("Art. 1.2.", "l. 9", 8): "amending comma", ("Art. 1.2.", "own", 3): "quoted text", ("Art. 1.2.", "l. 9", 6): "quoted text",
                    ("Art. 1.3.", "l. 9", 6): "", ("Art. 1.4.", "own", 3): "", ("Art. 1.5.", "l. 9", 6): "recital",
                    ("Art. 5.", "own", 5): "heading", ("Art. 5.", "own", 3): ""}


def test_the_place_counts_every_time_the_comma_names_the_provision(tmp_path, monkeypatch, capsys):
    # the comma names art. 5 three times. The second time stands in a range that holds ("articoli da 4 a 6") and
    # is no finding, but the third stays the third: its key does not depend on what the tools make of the second
    t = f"Si applicano {ART5}, gli articoli da 4 a 6 della legge 1 gennaio 1990, n. 9, e {ART5}."
    found = _process(tmp_path, monkeypatch, [_act(CITING, [("Art. 1.", [("1.", t)])])])
    assert [f["key"] for f in found] == [f"{CITING}~art1~com1->{LAW9}~art5#1", f"{CITING}~art1~com1->{LAW9}~art5#3"]
    assert [r["key"] for r in _rows(tmp_path)] == [f["key"] for f in found]


def test_a_time_left_unresolved_keeps_its_place(tmp_path, monkeypatch, capsys):
    # "capoverso articolo 5": words another article inserts, which the tools leave unresolved after reading
    # their target. They are the second time the comma names art. 5
    t = f"Si applica {ART5}, e non il capoverso articolo 5 della legge 1 gennaio 1990, n. 9, e si applica {ART5}."
    found = _process(tmp_path, monkeypatch, [_act(CITING, [("Art. 1.", [("1.", t)])])])
    assert [f["key"] for f in found] == [f"{CITING}~art1~com1->{LAW9}~art5#1", f"{CITING}~art1~com1->{LAW9}~art5#3"]


def test_a_time_set_aside_as_historical_keeps_its_place(tmp_path, monkeypatch, capsys):
    t = f"Si applica {ART5}. Non si applica l'abrogato articolo 5 della legge 1 gennaio 1990, n. 9. Si applica {ART5}."
    found = _process(tmp_path, monkeypatch, [_act(CITING, [("Art. 1.", [("1.", t)])])])
    assert [(bool(f["historical"]), f["key"]) for f in found] == [
        (False, f"{CITING}~art1~com1->{LAW9}~art5#1"), (True, f"{CITING}~art1~com1->{LAW9}~art5#2"),
        (False, f"{CITING}~art1~com1->{LAW9}~art5#3")]
    assert [(r["id"], r["key"]) for r in _rows(tmp_path)] == [("S000001", found[0]["key"]), ("S000002", found[2]["key"])]


def test_the_place_follows_the_words_where_a_link_is_read_after_them(tmp_path, monkeypatch, capsys):
    # Normattiva's link on "comma 5" names art. 5 of l. 9/1990. The tools read the links after the words, and
    # leave this one unresolved (a link alone); it stands first in the comma, so the words after it are the
    # second time
    t = f"Come detto al comma 5 citato, si applica {ART5}."
    act = _act(CITING, [("Art. 1.", [("1.", t)])])
    at = t.index("comma 5")
    act["parts"][0]["articles"][0]["c"][0]["r"] = [[at, at + len("comma 5"), "/akn/it/act/legge/stato/1990-01-01/9/!main#art_5"]]
    found = _process(tmp_path, monkeypatch, [act])
    assert [(f["how"][0], f["key"]) for f in found] == [("text", f"{CITING}~art1~com1->{LAW9}~art5#2")]


def test_commi_without_a_number_are_counted_over_the_article_in_the_order_of_the_words(tmp_path, monkeypatch, capsys):
    commi = [("", f"Si applica {ART5}."), ("", "Il Ministro provvede con proprio decreto."), ("", f"Resta applicabile {ART5}.")]
    found = _process(tmp_path, monkeypatch, [_act(CITING, [("Art. 1.", commi), ("Art. 2.", [("", f"Si applica {ART5}.")])])])
    assert [f["key"] for f in found] == [f"{CITING}~art1->{LAW9}~art5#1", f"{CITING}~art1->{LAW9}~art5#2",
                                         f"{CITING}~art2->{LAW9}~art5"]


def test_a_key_stays_when_the_findings_around_it_change(tmp_path, monkeypatch, capsys):
    # the reason for the key (#3): a later run finds more, the ids move, the key of the old row does not
    one = _act(CITING, [("Art. 1.", [("1.", "Il Ministro provvede."), ("2.", f"Si applica {ART5}.")])])
    _process(tmp_path / "first", monkeypatch, [one])
    first = _rows(tmp_path / "first")
    earlier = _act("legge:1999-01-01;8", [("Art. 1.", [("1.", f"Si applica {ART7}.")])])
    more = _act(CITING, [("Art. 1.", [("1.", f"Si applica {ART7}."), ("2.", f"Si applica {ART5}."), ("3.", f"Si applica {ART5}.")])])
    _process(tmp_path / "second", monkeypatch, [earlier, more])
    second = _rows(tmp_path / "second")
    key = f"{CITING}~art1~com2->{LAW9}~art5"
    assert [(r["id"], r["key"]) for r in first] == [("S000001", key)]
    assert [r["id"] for r in second if r["key"] == key] == ["S000003"]
    assert len(second) == 4 and len({r["key"] for r in second}) == 4


# --- the text of the target act the cited article stands in (#14) ---

LAW7, LAW6, LAW4 = "legge:1985-02-02;7", "legge:1980-03-03;6", "legge:1975-04-04;4"
LIVE, GONE = (False, {}, "", {}), (True, {}, "ARTICOLO ABROGATO DALLA L. 2 FEBBRAIO 1995, N. 3", {})
NOTE = "PROVVEDIMENTO ABROGATO DAL D.L. 22 DICEMBRE 2008, N. 200"


def _texts(key: str, own: int, annexed: int = 0, status: str = "live", gone=()) -> ixm.Act:
    """An act of `own` articles with, where `annexed` is given, a regulation of that many articles annexed to it. gone:
    the (part, article number) that are repealed."""
    def arts(pi, n):
        return {(i, 0, 0, 0): GONE if (pi, i) in gone else LIVE for i in range(1, n + 1)}
    parts = [("", arts(0, own), own, 0)] + ([("Regolamento", arts(1, annexed), annexed, 0)] if annexed else [])
    return ixm.Act("legge", key.split(":")[1][:10], key.split(";")[1], "", status, NOTE if status == "repealed" else "", parts)


def test_an_article_read_in_an_annexed_text_says_so_in_the_finding_and_its_key(tmp_path, monkeypatch, capsys):
    # l. 7/1985 has two articles and a regulation annexed to it: its art. 5 is the regulation's
    t = f"Si applicano l'articolo 5 della legge 2 febbraio 1985, n. 7, e {ART5}."
    found = _process(tmp_path, monkeypatch, [_act(CITING, [("Art. 1.", [("1.", t)])])],
                     {LAW7: _texts(LAW7, 2, 8, gone={(1, 5)})})
    assert [(f["result"], f["target_part"], f["key"]) for f in found] == [
        ("article-repealed", 1, f"{CITING}~art1~com1->{LAW7}~ann1~art5"),
        ("article-repealed", 0, f"{CITING}~art1~com1->{LAW9}~art5")]
    assert [(r["target_part"], r["key"]) for r in _rows(tmp_path)] == [(f["target_part"], f["key"]) for f in found]


def test_a_reference_to_a_repealed_act_says_in_which_of_its_texts_the_article_stands(tmp_path, monkeypatch, capsys):
    # the tools do not judge the article of an act repealed as a whole, but the row names it: l. 6/1980 has two
    # articles and a regulation of eight annexed to it, l. 4/1975 has eight articles and nothing annexed
    commi = [("1.", "Si applica l'articolo 5 della legge 3 marzo 1980, n. 6."),
             ("2.", "Si applica l'articolo 2 della legge 3 marzo 1980, n. 6."),  # art. 2 of the law, or of the regulation
             ("3.", "Si applica l'articolo 9 della legge 3 marzo 1980, n. 6."),  # in neither
             ("4.", "Si applica l'articolo 5 della legge 4 aprile 1975, n. 4."),
             ("5.", "Si applica la legge 3 marzo 1980, n. 6.")]  # the act and no article: Normattiva's link
    act = _act(CITING, [("Art. 1.", commi)])
    at = commi[4][1].index("legge")
    act["parts"][0]["articles"][0]["c"][4]["r"] = [[at, len(commi[4][1]) - 1, "/akn/it/act/legge/stato/1980-03-03/6/!main"]]
    found = _process(tmp_path, monkeypatch, [act], {LAW6: _texts(LAW6, 2, 8, "repealed"), LAW4: _texts(LAW4, 8, 0, "repealed")})
    assert [(f["result"], f["target_part"], f["key"]) for f in found] == [
        ("act-repealed", 1, f"{CITING}~art1~com1->{LAW6}~ann1~art5"),
        ("act-repealed", None, f"{CITING}~art1~com2->{LAW6}~art2"),
        ("act-repealed", None, f"{CITING}~art1~com3->{LAW6}~art9"),
        ("act-repealed", 0, f"{CITING}~art1~com4->{LAW4}~art5"),
        ("act-repealed", None, f"{CITING}~art1~com5->{LAW6}")]
    # and why, where it stands in none (#30): the fifth names no article
    assert [f["unplaced"] for f in found] == [None, "ambiguous", "missing", None, None]


@pytest.mark.parametrize("status", ["repealed", "lapsed", "repeal-listed"])
def test_a_reference_to_an_article_in_no_text_of_its_act_says_why(status, tmp_path, monkeypatch, capsys):
    # l. 6/1980 has two articles and no text annexed to it: art. 5 may be one of a text it approves, which the source
    # does not serve. l. 4/1975 has eight: its art. 9 is in no text. l. 7/1985 has no article the tools read
    commi = [("1.", "Si applica l'articolo 5 della legge 3 marzo 1980, n. 6."),
             ("2.", "Si applica l'articolo 9 della legge 4 aprile 1975, n. 4."),
             ("3.", "Si applica l'articolo 1 della legge 2 febbraio 1985, n. 7.")]
    found = _process(tmp_path, monkeypatch, [_act(CITING, [("Art. 1.", commi)])],
                     {LAW6: _texts(LAW6, 2, 0, status), LAW4: _texts(LAW4, 8, 0, status),
                      LAW7: _texts(LAW7, 0, 0, status)._replace(parts=[])})
    assert [(f["result"], f["target_part"], f["unplaced"]) for f in found] == [
        ("act-" + status, None, "unknown"), ("act-" + status, None, "missing"), ("act-" + status, None, "no articles")]


def test_an_article_of_an_annex_only_the_original_text_has_is_not_missing(tmp_path, monkeypatch, capsys):
    # Normattiva's stub of a repealed act often lacks the annexes. l. 6/1980 has two articles and l. 4/1975 eight, and
    # the original of each has a regulation of ten: "art. 9 della legge" is the regulation's, and art. 2 may be either's
    # where the law has three articles or fewer
    ten = frozenset((i, 0, 0, 0) for i in range(1, 11))
    commi = [("%d." % i, f"Si applica l'articolo {n}.") for i, n in enumerate(
        ("9 della legge 3 marzo 1980, n. 6", "2 della legge 3 marzo 1980, n. 6", "9 della legge 4 aprile 1975, n. 4",
         "2 della legge 4 aprile 1975, n. 4", "11 della legge 4 aprile 1975, n. 4"), 1)]
    found = _process(tmp_path, monkeypatch, [_act(CITING, [("Art. 1.", commi)])],
                     {k: _texts(k, own, 0, "repealed")._replace(annexed=ten) for k, own in ((LAW6, 2), (LAW4, 8))})
    assert [(f["target_part"], f["unplaced"]) for f in found] == [
        (None, "annexed"), (None, "ambiguous"), (None, "annexed"), (0, None), (None, "missing")]


def test_the_index_keeps_the_articles_annexed_to_the_original_of_a_repealed_act(tmp_path, monkeypatch):
    def act(key, *parts, x=False):
        return dict(_act(key, []), kind="legge", number=key.split(";")[1], title="", parts=[{"name": "", "articles": [
            {"n": "Art. %d." % n, "d": [n, 0, 0, 0], "x": x, "c": []} for n in p]} for p in parts])
    stub, only = "legge:1980-03-03;6", "legge:1975-04-04;4"
    for window, acts in {"V": [act(stub, [1, 2], x=True), act("legge:1990-01-01;9", [1], [7])],
                         "O3": [act(stub, [1, 2, 3], [1, 9], [10]), act(only, [1], [5])]}.items():
        (tmp_path / window).mkdir()
        with gzip.open(tmp_path / window / "w.jsonl.gz", "wt", encoding="utf-8") as o:
            o.writelines(json.dumps(a) + "\n" for a in acts)
    monkeypatch.setattr(ixm, "MODEL", str(tmp_path))
    monkeypatch.setattr(ixm, "INDEX", str(tmp_path / "index.pkl"))
    monkeypatch.setattr(ixm, "constitution", lambda: ixm.Act("costituzione", "1947-12-27", "", "", "live", "", []))
    ixm.main()
    acts = ixm.load()["acts"]
    assert {k: sorted(d[0] for d in a.annexed) for k, a in acts.items() if k != ixm.COST} == {stub: [1, 9, 10], only: [5], "legge:1990-01-01;9": []}
    assert sorted(d[0] for d in acts[stub].parts[0][1]) == [1, 2, 3]
    # an index made before the field stops the tools: read without it, those articles would be in no text
    with open(ixm.INDEX, "wb") as f:
        pickle.dump({"acts": {k: tuple(a)[:-1] for k, a in acts.items()}}, f)
    with pytest.raises(SystemExit, match="run it again"):
        ixm.load()


def test_an_article_the_act_never_had_is_missing_from_its_texts(tmp_path, monkeypatch, capsys):
    found = _process(tmp_path, monkeypatch, [_act(CITING, [("Art. 1.", [("1.", "Si applica l'articolo 9 della legge 1 gennaio 1990, n. 9.")])])])
    assert [(f["result"], f["target_part"], f["unplaced"]) for f in found] == [("article-missing", None, "missing")]


def test_a_number_with_a_point_is_a_point_of_the_article_the_act_has(tmp_path, monkeypatch, capsys):
    # d.P.R. 503/1996, art. 19, comma 5: "art. 7.2 del decreto del Ministro dei lavori pubblici 14 giugno 1989, n. 236", whose articles have points
    found = _process(tmp_path, monkeypatch, [_act(CITING, [("Art. 1.", [
        ("1.", "Si applica l'articolo 1.2 della legge 1 gennaio 1990, n. 9."), ("2.", "Si applica l'articolo 9.2 della legge 1 gennaio 1990, n. 9.")])])])
    assert [(f["result"], f["comma"]) for f in found] == [("article-missing", "2.")]


@pytest.mark.parametrize("status", ["repealed", "lapsed", "repeal-listed"])
def test_the_article_is_placed_whichever_status_stops_the_tools_at_the_act(status, tmp_path, monkeypatch, capsys):
    found = _process(tmp_path, monkeypatch, [_act(CITING, [("Art. 1.", [("1.", "Si applica l'articolo 5 della legge 3 marzo 1980, n. 6.")])])],
                     {LAW6: _texts(LAW6, 2, 8, status)})
    assert [(f["result"], f["target_part"], f["key"]) for f in found] == [
        ("act-" + status, 1, f"{CITING}~art1~com1->{LAW6}~ann1~art5")]


@pytest.mark.parametrize("status, own, part, target", [("repealed", 2, 1, "~ann1~art3"), ("lapsed", 4, 0, "~art3")])
def test_an_article_read_in_a_decree_that_is_no_longer_law_is_placed_in_the_decree(status, own, part, target, tmp_path, monkeypatch,
                                                                                    capsys):
    # "articolo 3 della legge 19 luglio 1993, n. 236": the law has no art. 3, and the article is the one of the
    # decree-law it converted (refs.check). The decree is repealed or lapsed as a whole: its art. 3 is not judged,
    # but the row names it, in the regulation annexed to the decree or among the decree's own articles
    law = ixm.Act("legge", "1993-07-19", "236", "Conversione in legge, con modificazioni, del decreto-legge 20 maggio "
                  "1993, n. 148, recante interventi urgenti a sostegno dell'occupazione", "live", "",
                  [("", {(i, 0, 0, 0): LIVE for i in (1, 2, 4, 5)}, 4, 0)])
    decree = _texts("decreto.legge:1993-05-20;148", own, 8, status)._replace(kind="decreto.legge")
    t = "Si applica l'articolo 3 della legge 19 luglio 1993, n. 236."
    found = _process(tmp_path, monkeypatch, [_act(CITING, [("Art. 1.", [("1.", t)])])],
                     {"legge:1993-07-19;236": law, "decreto.legge:1993-05-20;148": decree})
    assert [(f["result"], f["target_part"], f["key"]) for f in found] == [
        ("act-" + status, part, f"{CITING}~art1~com1->decreto.legge:1993-05-20;148" + target)]
    assert found[0]["unplaced"] is None  # it was in no text of the law, and is in one of the decree the row names


@pytest.mark.parametrize("said", ["R. decreto 3 marzo 1935, n. 6", "Regio decreto 3 marzo 1935-XIII, n. 6", "R. decreto 3 marzo 1935 - XIII, n. 6"])
def test_an_article_of_a_royal_decree_is_not_the_citing_act_s_own(said, tmp_path, monkeypatch, capsys):
    # "l'articolo 9 del R. decreto ..." was read as article 9 of the act that cites it, and with the year of the
    # fascist era as an article of an act the tools do not know
    rd = "regio.decreto:1935-03-03;6"
    found = _process(tmp_path, monkeypatch, [_act(CITING, [("Art. 1.", [("1.", f"Si applica l'articolo 5 del {said}.")])])],
                     {rd: _texts(rd, 8, 0, gone={(0, 5)})._replace(kind="regio.decreto")})
    assert [(f["result"], f["key"]) for f in found] == [("article-repealed", f"{CITING}~art1~com1->{rd}~art5")]


RDL = "regio.decreto.legge:1930-01-01;5"


@pytest.mark.parametrize("text", [
    # "R. decreto-legge" is read as the kind it is, and "decreto-legge" or "decreto n. 5" after it is still the same act (#57)
    "Visto il R. decreto-legge 1 gennaio 1930, n. 5, si applica l'articolo 7 dello stesso decreto-legge.",
    "Visto il R. decreto-legge 1 gennaio 1930, n. 5, si applica l'articolo 7 del medesimo decreto n. 5.",
    # the act that approved a text, over the words on another one: l. 384/1991, art. 6
    "Si applica l'articolo 7 del regolamento in esecuzione dell'articolo 2 della legge n. 406, approvato con R. decreto-legge 1 gennaio 1930, n. 5.",
    # and not the act of the next item
    "Restano in vigore: Art. 7 testo unico - Art. 5 norme approvate con R. decreto-legge 1 gennaio 1930, n. 5."])
def test_an_act_under_its_old_name_is_found_again_in_the_words_after_it(text, tmp_path, monkeypatch, capsys):
    act = _texts(RDL, 8, gone={(0, 5), (0, 7)})._replace(kind="regio.decreto.legge")
    found = _process(tmp_path, monkeypatch, [_act(CITING, [("Art. 1.", [("1.", text)])])], {RDL: act})
    assert [(f["target"], f["d"][0]) for f in found] == [(RDL, 5 if "norme approvate" in text else 7)]


def test_the_repealer_in_a_note_with_a_slip(monkeypatch):
    # l. 50/1976: "DA L D.L. 25 GIUGNO 2008, N. 112" was passed over, and the conversion law was taken for the repealer
    dl, law = "decreto.legge:2008-06-25;112", "legge:2008-08-06;133"
    acts = {k: ixm.Act(k.split(":")[0], k.split(":")[1][:10], k.split(";")[1], "", "live", "", []) for k in (dl, law)}
    monkeypatch.setattr(R, "IX", {"acts": acts, "by_dn": {(a.date, a.number): [k] for k, a in acts.items()}, "by_kyn": {}, "src": {}})
    note = "PROVVEDIMENTO ABROGATO DA L D.L. 25 GIUGNO 2008, N. 112, CONVERTITO, CON MODIFICAZIONI, DALLA L. 6 AGOSTO 2008, N 133"
    assert R.repealed_by(note) == {dl}
    assert F.repealer(note) == (dl, "2008-06-25", False)


@pytest.mark.parametrize("text, faults, art", [
    # l. 9/1990 is named in the sentence too, but the words say that the article is the act's own
    ("Il contributo della legge 1 gennaio 1990, n. 9, spetta anche per gli atti di cui ai precedenti articoli 2 e 3.", 1, 4),
    ("Il contributo della legge 1 gennaio 1990, n. 9, spetta nei casi previsti dal successivo art. 3.", 1, 1),
    ("Il contributo della legge 1 gennaio 1990, n. 9, spetta nei casi previsti dai seguenti articoli 2 e 3.", 1, 1),
    # article 3 does not come before article 1: it is an article of the text the comma changes
    ("E' modificato il regolamento della legge 1 gennaio 1990, n. 9: la tassa fissata nel precedente articolo 3 e' raddoppiata.", 0, 1),
    # nothing says whose the article is
    ("Il contributo della legge 1 gennaio 1990, n. 9, spetta anche per gli atti di cui agli articoli 2 e 3.", 0, 1),
    # an act that Normattiva names in the note on a number that is gone is not one the comma cites
    ("Sono esenti: 1) NUMERO ABROGATO DALLA L. 1 GENNAIO 1990, N. 9; 2) gli atti di cui all'articolo 3.", 1, 1),
    # the code of commerce of 1882 is another text too: r.d. 204/1910, art. 124
    ("LETTERA ABROGATA DALLA L. 2 FEBBRAIO 1995, N. 3; f) di accertare l'osservanza delle prescrizioni del Codice di commercio, "
     "particolarmente di quelle recate dagli articoli 3 e 4;", 0, 1),
    ("3) non osservino le disposizioni del Codice di commercio; 4) ricusino di presentare i libri ai funzionari di cui agli articoli 2 e 3;", 1, 1),
    # and the words after the note are the comma's
    ("1) NUMERO ABROGATO DALLA L. 2 FEBBRAIO 1995, N. 3; 2) L. 1 gennaio 1990, n. 9, per gli atti di cui all'articolo 3.", 0, 1),
    ("1) NUMERO ABROGATO DALLA L. 2 FEBBRAIO 1995, N. 3; 2) ai sensi della legge 1 gennaio 1990, n. 9, gli atti di cui all'articolo 3.", 0, 1)])
def test_an_article_beside_the_name_of_another_act_is_the_act_s_own_where_the_words_say_so(text, faults, art, tmp_path, monkeypatch, capsys):
    own = {CITING: _texts(CITING, 4, 0, gone={(0, 3)})}
    arts = [("Art. %d." % n, [("1.", text if n == art else "Il Ministro provvede.")]) for n in range(1, 5)]
    found = _process(tmp_path, monkeypatch, [_act(CITING, arts)], own)
    assert [f["key"] for f in found if f["result"] == "article-repealed"] == [f"{CITING}~art{art}~com1->{CITING}~art3"] * faults


@pytest.mark.parametrize("d", [None, [1, 0, 0, 0]])  # state law gives a sole article no number, the regions 1
@pytest.mark.parametrize("beside", ["precedente", "successivo"])
def test_a_sole_article_has_no_other_article_of_its_act_beside_it(beside, d, tmp_path, monkeypatch, capsys):
    # r.d. 1222/1884: the act has one article, which reports a change to article 4 of a regulation
    text = f"E' modificato il regolamento della legge 1 gennaio 1990, n. 9: la tassa fissata nel {beside} articolo 3 e' raddoppiata."
    act = _act(CITING, [("Articolo unico.", [("", text)])])
    act["parts"][0]["articles"][0]["d"] = d
    # an article 3 that is gone, so that the reference shows if it is read as the act's
    found = _process(tmp_path, monkeypatch, [act], {CITING: _texts(CITING, 4, 0, gone={(0, 3)})})
    assert not [f["key"] for f in found if f["target"] == CITING]


@pytest.mark.parametrize("text, n", [("Sono esenti gli atti di cui all'articolo 3. PERIODO SOPPRESSO DAL D.L. 1 GENNAIO 1990, N. 9.", 1),
                                     ("Sono esenti gli atti di cui all'articolo 3. Resta ferma la L. 1 GENNAIO 1990, N. 9.", 0)])
def test_a_link_in_the_note_on_words_that_are_gone_is_not_an_act_the_comma_cites(text, n, tmp_path, monkeypatch, capsys):
    # d.P.R. 633/1972 art. 74-bis: "PERIODO SOPPRESSO DAL D.P.R. 14 OTTOBRE 1999, N. 542", with a link on the act
    act = _act(CITING, [("Art. 1.", [("1.", text)])])
    s = text.index("L. 1 GENNAIO")
    act["parts"][0]["articles"][0]["c"][0]["r"] = [[s, len(text) - 1, "/akn/it/act/legge/stato/1990-01-01/9/!main"]]
    found = _process(tmp_path, monkeypatch, [act], {CITING: _texts(CITING, 4, 0, gone={(0, 3)})})
    assert [f["key"] for f in found if f["result"] == "article-repealed"] == [f"{CITING}~art1~com1->{CITING}~art3"] * n


def test_an_article_beyond_the_last_of_a_short_conversion_law_is_the_decree_s(tmp_path, monkeypatch, capsys):
    # "l'aliquota ... stabilita dall'articolo 7 della legge 19 giugno 1940, n. 762": the law has one article, and converted
    # r.d.l. 2/1940. A law of three articles or fewer may approve a text the tools lack, so its article 7 was "unknown"
    law_key, dl_key = "legge:1940-06-19;762", "regio.decreto.legge:1940-01-09;2"
    law = ixm.Act("legge", "1940-06-19", "762", "Conversione in legge, con modificazioni, del R. decreto-legge 9 gennaio 1940-XVIII, n. 2, "
                  "concernente la istituzione di una imposta generale sull'entrata", "live", "", [("", {(1, 0, 0, 0): LIVE}, 1, 0)])

    def rows(name, law_status, decree_status, n=7):
        decree = _texts(dl_key, 8, 0, decree_status, gone={(0, 7)})._replace(kind="regio.decreto.legge")
        found = _process(tmp_path / name, monkeypatch,
                         [_act(CITING, [("Art. 1.", [("1.", f"Si applica l'articolo {n} della legge 19 giugno 1940, n. 762.")])])],
                         {law_key: law._replace(status=law_status), dl_key: decree})
        return [(f["result"], f["target"], f["target_part"], f["unplaced"]) for f in found]
    assert rows("a", "live", "live") == [("article-repealed", dl_key, 0, None)]
    assert rows("b", "live", "live", 8) == []  # the decree has it in force
    assert rows("c", "live", "live", 9) == []  # the decree does not have it either: not known, as before
    for gone in ("repealed", "lapsed", "repeal-listed"):
        assert rows("d" + gone, "live", gone) == [("act-" + gone, dl_key, 0, None)]
    # the law is repealed as well: the row is on the text the article is in
    assert rows("e", "repealed", "repealed") == [("act-repealed", dl_key, 0, None)]
    assert rows("f", "repealed", "repealed", 1) == [("act-repealed", law_key, 0, None)]  # an article of the law itself
    assert rows("g", "repealed", "repealed", 9) == [("act-repealed", law_key, None, "unknown")]
    # the law is repealed and the decree is not: the act named is gone all the same
    assert rows("h", "repealed", "live") == [("act-repealed", law_key, None, "unknown")]
    # nor does a decree that is only listed as repealed make the repeal of the law less sure: l. 1511/1923 on r.d. 257/1923
    assert rows("i", "repealed", "repeal-listed") == [("act-repealed", law_key, None, "unknown")]
    assert rows("j", "repeal-listed", "repeal-listed") == [("act-repeal-listed", dl_key, 0, None)]


def test_an_article_that_a_conversion_law_in_force_prints_is_not_the_decree_s(tmp_path, monkeypatch, capsys):
    # l. 1766/1927 on the civic uses: "Sono convertiti in legge colle modificazioni risultanti dal testo seguente:", and its 43
    # articles follow, in one comma. The index has one article, and the first of the three decrees is listed as repealed
    law_key, dl_key = "legge:1927-06-16;1766", "regio.decreto.legge:1924-05-22;751"
    law = ixm.Act("legge", "1927-06-16", "1766", "Conversione in legge del R. decreto 22 maggio 1924, n. 751, riguardante il riordinamento degli "
                  "usi civici nel Regno", "live", "", [("", {(1, 0, 0, 0): LIVE}, 1, 0)])

    def rows(name, printed, decree_status, n=12):
        monkeypatch.setitem(R._TEXTS, law_key, {"file": None, "win": "", "texts": [("art_1", "", printed)]})
        decree = _texts(dl_key, 30, 0, decree_status)._replace(kind="regio.decreto.legge")
        found = _process(tmp_path / name, monkeypatch,
                         [_act(CITING, [("Art. 1.", [("1.", f"Si applica l'articolo {n} della legge 16 giugno 1927, n. 1766.")])])],
                         {law_key: law, dl_key: decree})
        return [(f["result"], f["target"]) for f in found]
    said = "Sono convertiti in legge colle modificazioni risultanti dal testo seguente:\n\nArt . 1.\n\nPer l'accertamento ...\n\nArt. 12.\n\nPer i terreni ..."
    for status in ("repeal-listed", "repealed"):
        assert rows("a" + status, said, status) == []
        assert rows("b" + status, said, status, 11) == []  # the source leaves out the heading of article 35
        assert rows("d" + status, said, status, 13) == [("act-" + status, dl_key)]  # an article the law does not print
        # l. 119/1987 prints the articles of the decree as it amends them: they are the decree's
        amends = "Il decreto-legge e' convertito in legge con le seguenti modificazioni:\n\nArt. 12.\n\nAl comma 1 ..."
        assert rows("c" + status, amends, status) == [("act-" + status, dl_key)]


def test_the_article_of_an_act_and_the_article_of_its_annexed_text_are_two_references(tmp_path, monkeypatch, capsys):
    # art. 9 of the regulation annexed to a law names art. 5 of the law and art. 5 of the regulation: both are
    # repealed, and before #14 the two findings had one key and were told apart by "#1" and "#2"
    t = "Restano fermi l'articolo 5 della presente legge e l'articolo 5 del presente regolamento."
    act = _act(CITING, [("Art. %d." % i, [("1.", "Il Ministro provvede.")]) for i in range(1, 7)])
    act["parts"].append({"name": "Regolamento", "articles": [
        {"e": "art_%d" % i, "n": "Art. %d." % i, "c": [{"e": "art_%d__para_1" % i, "n": "1.", "t": t if i == 9 else "Il Ministro provvede.", "r": []}]}
        for i in range(1, 10)]})
    found = _process(tmp_path, monkeypatch, [act], {CITING: _texts(CITING, 6, 9, gone={(0, 5), (1, 5)})})
    assert [(f["part"], f["target_part"], f["key"]) for f in found] == [
        (1, 0, f"{CITING}~ann1~art9~com1->{CITING}~art5"), (1, 1, f"{CITING}~ann1~art9~com1->{CITING}~ann1~art5")]


def test_a_row_on_an_article_of_a_repealed_act_gives_the_repeal_of_that_article(tmp_path, monkeypatch, capsys):
    # l. 610/1952 cites art. 13 of d.lgs.C.p.S. 143/1946: the act went with d.lgs. 212/2010, and art. 13 before it, with
    # l. 274/1991 (#54). The act's note is the one of the first article the source serves as repealed
    own = lambda n: (True, {}, n, {})  # noqa: E731
    whole, before = "PROVVEDIMENTO ABROGATO DAL D.LGS. 13 DICEMBRE 2010, N. 212", "ARTICOLO ABROGATO DALLA L. 8 AGOSTO 1991, N. 274"
    act = lambda kind, date, n, status="live", note="", parts=(): ixm.Act(kind, date, n, "", status, note, list(parts))  # noqa: E731
    gone = act("legge", "1986-01-01", "6", "repealed", whole, [
        ("", {(1, 0, 0, 0): own(whole), (5, 0, 0, 0): own(before), (6, 0, 0, 0): own("ARTICOLO ABROGATO")}, 3, 0),
        ("Regolamento", {(d, 0, 0, 0): own(before.replace("ARTICOLO", "PROVVEDIMENTO")) for d in (6, 9)}, 2, 0)])
    others = {LAW6: gone, "legge:1991-08-08;274": act("legge", "1991-08-08", "274"),
              "decreto.legislativo:2010-12-13;212": act("decreto.legislativo", "2010-12-13", "212")}

    def details(name, words):
        found = _process(tmp_path / name, monkeypatch, [_act(CITING, [("Art. 1.", [("1.", words)])])], others)
        return [(f["d"][0], f["result"], f["detail"]) for f in found]
    law = " della legge 1 gennaio 1986, n. 6"
    t = f"Si applicano l'articolo 1{law}, l'articolo 5{law}, l'articolo 9{law}, l'articolo 6{law} e l'articolo 12{law}."
    assert details("a", t) == [
        (1, "act-repealed", whole), (5, "act-repealed", before), (9, "act-repealed", before.replace("ARTICOLO", "PROVVEDIMENTO")),
        (6, "act-repealed", whole),  # two texts of the act have an article 6
        (12, "act-repealed", whole)]
    others[LAW6] = gone._replace(parts=gone.parts[:1])
    assert details("b", f"Si applica l'articolo 6{law}.") == [(6, "act-repealed", whole)]  # its note names no act
    # r.d. 422/1923: d.P.R. 554/1999 repealed the act, and d.P.R. 327/2001 its articles 32 and 34 again
    again = "ARTICOLO ABROGATO DAL D.P.R. 8 GIUGNO 2011, N. 327"
    others["decreto.del.presidente.della.repubblica:2011-06-08;327"] = act("decreto.del.presidente.della.repubblica", "2011-06-08", "327")
    others[LAW6] = gone._replace(parts=[("", {**gone.parts[0][1], (5, 0, 0, 0): own(again)}, 3, 0)])
    assert details("d", f"Si applica l'articolo 5{law}.") == [(5, "act-repealed", whole)]
    # where the act's note is that of its first article, the act was emptied one article at a time
    others[LAW6] = others[LAW6]._replace(note=before)
    assert details("e", f"Si applica l'articolo 5{law}.") == [(5, "act-repealed", again)]
    # d.P.R. 749/1972, art. 26: an earlier act repealed the article, and the note does not say which
    confirmed = "IL D.P.R. 4 DICEMBRE 1997, N. 465 HA CONFERMATO L'ABROGAZIONE DEL PRESENTE ARTICOLO"
    others[LAW6] = gone._replace(parts=[("", {**gone.parts[0][1], (5, 0, 0, 0): own(confirmed)}, 3, 0)])
    assert details("f", f"Si applica l'articolo 5{law}.") == [(5, "act-repealed", confirmed)]
    # d.P.R. 645/1958, art. 233: the act went with d.P.R. 600/1973, before d.lgs. 33/2025 confirmed it
    since = confirmed.replace("IL D.P.R. 4 DICEMBRE 1997, N. 465", "IL D.LGS. 24 MARZO 2025, N. 33")
    others[LAW6] = gone._replace(parts=[("", {**gone.parts[0][1], (5, 0, 0, 0): own(since)}, 3, 0)])
    assert details("g", f"Si applica l'articolo 5{law}.") == [(5, "act-repealed", whole)]
    # d.P.R. 162/1965, art. 34: the act that repealed the whole act confirmed that the article was gone before it
    same = confirmed.replace("IL D.P.R. 4 DICEMBRE 1997, N. 465", "IL D.LGS. 13 DICEMBRE 2010, N. 212")
    others[LAW6] = gone._replace(parts=[("", {**gone.parts[0][1], (5, 0, 0, 0): own(same)}, 3, 0)])
    assert details("h", f"Si applica l'articolo 5{law}.") == [(5, "act-repealed", same)]
    others[LAW6] = gone._replace(status="lapsed", note="DECRETO DECADUTO")
    assert details("c", f"Si applica l'articolo 5{law}.") == [(5, "act-lapsed", "DECRETO DECADUTO")]


def test_a_comma_read_in_the_decree_a_law_converted_is_placed_in_the_decree(tmp_path, monkeypatch, capsys):
    # "articolo 1, comma 7, della legge 19 luglio 1993, n. 236": art. 1 of the law has two commi, and the tools read
    # the comma in the decree-law it converted, which the row then names as its target (refs.check). Here art. 1
    # of the decree stands in a text annexed to it: the text is the decree's, not the one art. 1 has in the law
    law = ixm.Act("legge", "1993-07-19", "236", "Conversione in legge, con modificazioni, del decreto-legge 20 maggio "
                  "1993, n. 148, recante interventi urgenti a sostegno dell'occupazione", "live", "",
                  [("", {(1, 0, 0, 0): (False, {(1, 1): False, (2, 1): False}, "", {})}, 1, 0)])
    commi = {(i, 1): i == 7 for i in range(1, 9)}
    decree = ixm.Act("decreto.legge", "1993-05-20", "148", "", "live", "",
                     [("", {(9, 0, 0, 0): LIVE}, 1, 0),
                      ("Allegato", {(1, 0, 0, 0): (False, commi, "", {(7, 1): "COMMA ABROGATO DALLA L. 2 FEBBRAIO 1995, N. 3"})}, 1, 0)])
    t = "Si applica l'articolo 1, comma 7, della legge 19 luglio 1993, n. 236."
    found = _process(tmp_path, monkeypatch, [_act(CITING, [("Art. 1.", [("1.", t)])])],
                     {"legge:1993-07-19;236": law, "decreto.legge:1993-05-20;148": decree})
    assert [(f["result"], f["target_part"], f["key"]) for f in found] == [
        ("comma-repealed", 1, f"{CITING}~art1~com1->decreto.legge:1993-05-20;148~ann1~art1~com7")]
    # and where the decree has no art. 1 at all, the reason is the decree's too
    bare = decree._replace(parts=[("", {(i, 0, 0, 0): LIVE for i in range(2, 10)}, 8, 0)])
    found = _process(tmp_path / "bare", monkeypatch, [_act(CITING, [("Art. 1.", [("1.", t)])])],
                     {"legge:1993-07-19;236": law, "decreto.legge:1993-05-20;148": bare})
    assert [(f["result"], f["target"], f["target_part"], f["unplaced"]) for f in found] == [
        ("article-missing", "decreto.legge:1993-05-20;148", None, "missing")]


# --- findings.py carries the key, and the generator publishes it ---

def _run(tmp_path, records, reviews=None, cures=None) -> list:
    refs_dir, model = tmp_path / "refs", tmp_path / "model"
    refs_dir.mkdir()
    model.mkdir()
    with gzip.open(refs_dir / "w.findings.jsonl.gz", "wt", encoding="utf-8") as o:
        for r in records:
            o.write(json.dumps(r) + "\n")
    ix = {"acts": {"decreto:2010-09-10;249": types.SimpleNamespace(date="2010-09-10", title="")}}
    F.run(ix, str(refs_dir), str(model), reviews or {}, "S", cure_readings=cures or F.load_cures(path=""))
    with gzip.open(model / "findings.jsonl.gz", "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def test_a_redirect_clause_cures_a_confirmed_absent_comma_and_no_other(tmp_path, capsys):
    absent = dict(result="comma-missing", detail="")
    rows = [_finding(key="k1", **absent), _finding(key="k2", article="Art. 16.", **absent), _finding(key="k3", citing="legge:2010-01-01;1", **absent)]
    reviews = {F.review_key(r): "confirmed" for r in (rows[0], rows[2])}
    cures = F.load_cures(path="")
    clause = ["legge:2012-01-01;1", "art_1"]
    cures["added"][rows[0]["target"]].append(clause)
    cures["clauses"][(rows[0]["target"], *clause)].append({"covers": "all", "citing": [rows[0]["citing"]]})
    got = {r["key"]: (r["tier"], r["cured_by"]) for r in _run(tmp_path, rows, reviews, cures)}
    assert got == {"k1": ("cured", clause), "k2": ("unconfirmed", None), "k3": ("fault", None)}


def test_a_redirect_clause_cures_a_confirmed_absent_article(tmp_path, capsys):
    row = _finding(key="k1", result="article-missing", detail="")
    cures = F.load_cures(path="")
    clause = ["legge:2012-01-01;1", "art_1"]
    cures["added"][row["target"]].append(clause)
    cures["clauses"][(row["target"], *clause)].append({"covers": "all"})
    assert [r["tier"] for r in _run(tmp_path, [row], {F.review_key(row): "confirmed"}, cures)] == ["cured"]


def test_a_reference_set_aside_as_historical_is_no_row_and_the_others_keep_their_keys(tmp_path, capsys):
    base = "decreto:2010-09-10;249~art15~com13->legge:1997-12-27;449~art51~com6"
    rows = _run(tmp_path, [_finding(key=base + "#1"), _finding(key=base + "#2", historical="quoted text"), _finding(key=base + "#3")])
    assert [(r["id"], r["key"]) for r in rows] == [("S000001", base + "#1"), ("S000002", base + "#3")]


def test_references_written_before_the_key_are_refused(tmp_path, capsys):
    old = _finding()
    del old["key"]
    with pytest.raises(SystemExit, match="without a key"):
        _run(tmp_path, [old])


def test_the_published_file_carries_the_key_after_the_id(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "RESULTS", str(tmp_path))
    row = dict(_finding(), id="S000001", tier="unconfirmed", timing="")
    G.write_results([row], [], [], {}, {})
    with open(tmp_path / "findings.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    assert rows[0][:3] == ["id", "key", "tier"]
    assert rows[1][:2] == ["S000001", row["key"]]
    check_keys(str(tmp_path / "findings.csv"))


def test_the_published_file_says_the_text_of_the_target_beside_the_target(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "RESULTS", str(tmp_path))
    rows = []
    for i, part in enumerate((None, 0, 2), 1):  # three commi of the citing article, so that no two rows share a key
        f = _finding(comma="%d." % i, target_part=part,
                     **({} if part is not None else {"result": "article-missing", "unplaced": "missing"}))
        rows.append(dict(f, key=K.reference_key(f), id="S%06d" % i, tier="unconfirmed", timing=""))
    G.write_results(rows, [], [], {}, {})
    with open(tmp_path / "findings.csv", newline="", encoding="utf-8") as f:
        head, *lines = csv.reader(f)
    at = head.index("target")
    assert head[at:at + 5] == ["target", "target_part", "unplaced", "d", "target_comma"]
    assert [x[at + 2] for x in lines] == ["missing", "", ""]
    # no text where the tools placed the article in none, 0 for the act's own articles, the annexed text's number
    assert [x[at + 1] for x in lines] == ["", "0", "2"]
    assert [x[1].partition("->")[2] for x in lines] == [
        "legge:1997-12-27;449~art51~com6", "legge:1997-12-27;449~art51~com6", "legge:1997-12-27;449~ann2~art51~com6"]
    check_keys(str(tmp_path / "findings.csv"))
    # the regional file takes no dates, and not the column that says for which articles they can be read
    monkeypatch.setattr(G, "DATES", False)
    G.write_results(rows, [], [], {}, {})
    with open(tmp_path / "findings.csv", newline="", encoding="utf-8") as f:
        assert "unplaced" not in next(csv.reader(f))
    check_keys(str(tmp_path / "findings.csv"))


def test_a_row_that_does_not_say_why_its_article_is_in_no_text_fails_the_check(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "RESULTS", str(tmp_path))
    for part, why in ((None, None), (0, "missing")):
        f = _finding(target_part=part, unplaced=why, result="act-repealed")
        G.write_results([dict(f, key=K.reference_key(f), id="S000001", tier="fault", timing="")], [], [], {}, {})
        with pytest.raises(AssertionError, match="why their article is in no text"):
            check_keys(str(tmp_path / "findings.csv"))


def test_the_generator_refuses_rows_that_share_a_key_or_have_none():
    row = dict(_finding(), id="S000001", tier="unconfirmed", timing="")
    G.check_keys([row, dict(row, id="S000002", key=row["key"] + "#2")])
    with pytest.raises(SystemExit, match="1 key shared by 2 findings"):
        G.check_keys([row, dict(row, id="S000002")])
    with pytest.raises(SystemExit, match="1 finding without a key"):
        G.check_keys([row, dict(row, id="S000002", key="")])
