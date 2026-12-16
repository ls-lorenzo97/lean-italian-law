"""The key of a finding (tools/state/findings.py, #3): the reference itself, so that a row keeps its name
when the findings are generated again. The id is a row number and moves at every run."""
import collections
import csv
import gzip
import json
import os
import sys
import types

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "state"))

import findings as F  # noqa: E402
import gen_lean as G  # noqa: E402

PUBLISHED = {"state": os.path.join(ROOT, "results", "state", "findings.csv"),
             "regions": os.path.join(ROOT, "results", "regions", "findings.csv")}


def check_keys(path: str) -> None:
    """Fail when a row of a findings file has no key, or two rows share one."""
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert rows and "key" in rows[0], f"{path} has no key column"
    none = [r["id"] for r in rows if not r["key"]]
    assert not none, f"{len(none)} rows without a key, e.g. {none[:5]}"
    twice = [k for k, n in collections.Counter(r["key"] for r in rows).items() if n > 1]
    assert not twice, f"{len(twice)} keys shared by two or more rows, e.g. {twice[:5]}"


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
def test_no_two_published_rows_share_a_key(corpus):
    if not os.path.exists(PUBLISHED[corpus]):
        pytest.skip("no published findings")
    check_keys(PUBLISHED[corpus])


# --- the key is the reference: citing act, part, article and comma, and what they name ---

def _finding(**over) -> dict:
    f = {"citing": "decreto:2010-09-10;249", "part": 0, "article": "Art. 15.", "art_e": "art_15", "comma": "13.",
         "comma_e": "art_15__para_13", "target": "legge:1997-12-27;449", "d": [51, 0, 0, 0], "target_comma": [6, 1],
         "result": "comma-missing", "detail": "", "historical": None, "how": ["text", ""], "context": ""}
    return dict(f, **over)


def test_the_key_names_the_citing_provision_and_the_provision_it_cites():
    assert F.reference_key(_finding()) == "decreto:2010-09-10;249~art15~com13->legge:1997-12-27;449~art51~com6"
    # a reference to an article, and one to a whole act, end where the words end
    assert F.reference_key(_finding(target_comma=None)) == "decreto:2010-09-10;249~art15~com13->legge:1997-12-27;449~art51"
    assert F.reference_key(_finding(d=None, target_comma=None)) == "decreto:2010-09-10;249~art15~com13->legge:1997-12-27;449"


def test_the_key_tells_an_annexed_text_from_the_acts_own_articles():
    # art. 30 of the second text annexed to a decree is not art. 30 of the decree
    own = F.reference_key(_finding(citing="regio.decreto:1902-03-27;81", article="Art. 30", comma=""))
    annexed = F.reference_key(_finding(citing="regio.decreto:1902-03-27;81", article="Art. 30", comma="", part=2))
    assert own == "regio.decreto:1902-03-27;81~art30->legge:1997-12-27;449~art51~com6"
    assert annexed == "regio.decreto:1902-03-27;81~ann2~art30->legge:1997-12-27;449~art51~com6"


def test_designations_are_written_as_the_tools_show_them():
    key = F.reference_key(_finding(article="Art. 3 bis", comma="1-ter.", d=[648, 3, 1, 0], target_comma=[25, 2]))
    assert key == "decreto:2010-09-10;249~art3-bis~com1-ter->legge:1997-12-27;449~art648-ter.1~com25-bis"
    assert F.reference_key(_finding(article="ARTICOLO 16-bis.1.", comma="")).startswith("decreto:2010-09-10;249~art16-bis.1->")


def test_a_label_that_is_not_a_designation_is_kept_in_plain_signs():
    assert F.reference_key(_finding(article="Articolo unico.", comma="")).startswith("decreto:2010-09-10;249~artunico->")
    assert F.reference_key(_finding(article="Art. 39-vicessemel.", comma="(2.)")).startswith(
        "decreto:2010-09-10;249~art39-vicessemel~com2->")
    # a letter is a letter, not a Roman numeral; an annex without articles has neither label
    assert F.reference_key(_finding(comma="C.")).startswith("decreto:2010-09-10;249~art15~comc->")
    assert F.reference_key(_finding(article="", comma="", part=4)).startswith("decreto:2010-09-10;249~ann4->")
    for label in ("Art. 3 bis", "Articolo unico.", "(2.)", "A)", "1 bis 5", "Art. 8-quiqnuies.1."):
        key = F.reference_key(_finding(article=label, comma=label))
        assert not set(key) & set(' ,"\'#|\n'), key


def test_the_place_is_written_only_where_a_reference_stands_more_than_once():
    a, b = "legge:2000-01-01;1~art1->legge:1990-01-01;9", "legge:2000-01-01;1~art2->legge:1990-01-01;9"
    assert F.number_keys([a, b, a, a]) == [a + "#1", b, a + "#2", a + "#3"]
    assert F.number_keys([]) == []


# --- run() gives every finding its key, and the generator publishes it ---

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


def test_every_finding_gets_its_key_and_equal_references_their_place(tmp_path, capsys):
    base = "decreto:2010-09-10;249~art15~com13->legge:1997-12-27;449~art51~com6"
    rows = _run(tmp_path, [_finding(), _finding(target_comma=[7, 1]), _finding()])
    assert [(r["id"], r["key"]) for r in rows] == [
        ("S000001", base + "#1"), ("S000002", base[:-1] + "7"), ("S000003", base + "#2")]


def test_a_reference_set_aside_as_historical_keeps_its_place(tmp_path, capsys):
    # the comma names the provision three times and the second is historical: it is no row, but the third
    # stays the third, whatever a later run makes of the second
    base = "decreto:2010-09-10;249~art15~com13->legge:1997-12-27;449~art51~com6"
    rows = _run(tmp_path, [_finding(), _finding(historical="quoted text"), _finding()])
    assert [(r["id"], r["key"]) for r in rows] == [("S000001", base + "#1"), ("S000002", base + "#3")]


def test_the_published_file_carries_the_key_after_the_id(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "RESULTS", str(tmp_path))
    row = dict(_finding(), id="S000001", key="decreto:2010-09-10;249~art15~com13->legge:1997-12-27;449~art51~com6",
               tier="unconfirmed", timing="")
    G.write_results([row], [], [], {}, {})
    with open(tmp_path / "findings.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    assert rows[0][:3] == ["id", "key", "tier"]
    assert rows[1][:2] == ["S000001", row["key"]]
    check_keys(str(tmp_path / "findings.csv"))


def test_the_generator_refuses_two_rows_with_one_key(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "RESULTS", str(tmp_path))
    row = dict(_finding(), id="S000001", key="k", tier="unconfirmed", timing="")
    with pytest.raises(SystemExit, match="share a key"):
        G.write_results([row, dict(row, id="S000002")], [], [], {}, {})
    with pytest.raises(SystemExit, match="without a key"):
        G.write_results([dict(row, key="")], [], [], {}, {})
