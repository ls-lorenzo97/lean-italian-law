"""The key of a finding (tools/state/refkey.py, #3): the reference itself, so that a row keeps its name when
the findings are generated again. The id is a row number and moves at every run."""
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
    wrong = []
    for r in rows:
        # the columns leave out the part of the citing act and the place among equal references
        said = K.reference_key({"citing": r["citing"], "article": r["article"], "comma": r["comma"], "target": r["target"],
                                "d": json.loads(r["d"] or "null"), "target_comma": json.loads(r["target_comma"] or "null")})
        if re.sub(r"#\d+$", "", re.sub(r"^([^~]*)~ann\d+", r"\1", r["key"])) != said:
            wrong.append((r["id"], r["key"], said))
    assert not wrong, f"{len(wrong)} keys that do not name their row, e.g. {wrong[:3]}"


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
         "comma_e": "art_15__para_13", "target": "legge:1997-12-27;449", "d": [51, 0, 0, 0], "target_comma": [6, 1],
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


def test_designations_are_written_as_the_tools_show_them():
    key = K.reference_key(_finding(article="Art. 3 bis", comma="1-ter.", d=[648, 3, 1, 0], target_comma=[25, 2]))
    assert key == "decreto:2010-09-10;249~art3-bis~com1-ter->legge:1997-12-27;449~art648-ter.1~com25-bis"
    assert K.reference_key(_finding(article="ARTICOLO 16-bis.1.", comma="")).startswith("decreto:2010-09-10;249~art16-bis.1->")
    assert K.reference_key(_finding(comma="5bis)")).startswith("decreto:2010-09-10;249~art15~com5-bis->")


def test_comma_01_is_not_comma_1():
    # an amendment puts comma 01 before comma 1, and art. 01 before art. 1: they are two provisions
    assert K.reference_key(_finding(comma="01.")).startswith("decreto:2010-09-10;249~art15~com01->")
    assert K.reference_key(_finding(comma="1.")).startswith("decreto:2010-09-10;249~art15~com1->")
    assert K.reference_key(_finding(article="Art. 01.", comma="")).startswith("decreto:2010-09-10;249~art01->")
    assert K.reference_key(_finding(article="Art. 03-bis.", comma="02-ter.")).startswith("decreto:2010-09-10;249~art03-bis~com02-ter->")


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
        arts.append({"e": e, "n": label, "c": [{"e": "%s__para_%s" % (e, n.strip(".")) if n else "", "n": n, "t": t, "r": []}
                                               for n, t in commi]})
    return {"key": key, "title": "Disposizioni varie", "date": key.split(":")[1][:10], "mods": [],
            "parts": [{"name": "", "articles": arts}]}


def _process(tmp_path, monkeypatch, acts: list) -> list:
    """The findings refs.process writes for a window of parsed acts that cite l. 9/1990, whose articles 5 and 7
    are repealed."""
    live, gone = (False, {}, "", {}), (True, {}, "ARTICOLO ABROGATO DALLA L. 2 FEBBRAIO 1995, N. 3", {})
    law9 = {(n, 0, 0, 0): gone if n in (5, 7) else live for n in range(1, 9)}
    known = {LAW9: ixm.Act("legge", "1990-01-01", "9", "", "live", "", [("", law9, 8, 0)])}
    for a in acts:
        own = {(i + 1, 0, 0, 0): live for i in range(len(a["parts"][0]["articles"]))}
        known[a["key"]] = ixm.Act("legge", a["date"], a["key"].split(";")[1], "", "live", "", [("", own, len(own), 0)])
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


# --- findings.py carries the key, and the generator publishes it ---

def _run(tmp_path, records) -> list:
    refs_dir, model = tmp_path / "refs", tmp_path / "model"
    refs_dir.mkdir()
    model.mkdir()
    with gzip.open(refs_dir / "w.findings.jsonl.gz", "wt", encoding="utf-8") as o:
        for r in records:
            o.write(json.dumps(r) + "\n")
    ix = {"acts": {"decreto:2010-09-10;249": types.SimpleNamespace(date="2010-09-10", title="")}}
    F.run(ix, str(refs_dir), str(model), {}, "S", cure_readings=F.load_cures(path=""))
    with gzip.open(model / "findings.jsonl.gz", "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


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


def test_the_generator_refuses_rows_that_share_a_key_or_have_none():
    row = dict(_finding(), id="S000001", tier="unconfirmed", timing="")
    G.check_keys([row, dict(row, id="S000002", key=row["key"] + "#2")])
    with pytest.raises(SystemExit, match="1 key shared by 2 findings"):
        G.check_keys([row, dict(row, id="S000002")])
    with pytest.raises(SystemExit, match="1 finding without a key"):
        G.check_keys([row, dict(row, id="S000002", key="")])
