"""The sample of the state fault tier read against the text in force (tools/state/sample.py)."""
import json
import os
import re
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "state"))

import sample as S  # noqa: E402


def test_wilson_interval():
    p, lo, hi = S.wilson(93, 200)
    assert p == 0.465
    assert abs(lo - 0.3972) < 1e-4 and abs(hi - 0.5341) < 1e-4
    assert S.wilson(0, 0) == (0.0, 0.0, 0.0)
    p, lo, hi = S.wilson(0, 200)
    assert (p, lo) == (0.0, 0.0) and abs(hi - 0.0188) < 1e-4
    p, lo, hi = S.wilson(200, 200)
    assert hi == 1.0 and lo > 0.98


def test_allocation_is_proportional_with_the_largest_remainders():
    pop = {"act-repealed": 19339, "article-repealed": 5318, "comma-repealed": 929, "comma-missing": 172,
           "article-missing": 25}
    assert S.allocate(pop, 200) == {"act-repealed": 150, "article-repealed": 41, "comma-repealed": 7,
                                    "comma-missing": 2, "article-missing": 0}
    assert sum(S.allocate({"a": 1, "b": 1, "c": 1}, 2).values()) == 2


def row(i, result="act-repealed", tier="fault"):
    return {"id": f"S{i:06d}", "key": f"legge:2000-01-01;{i}->legge:1990-01-01;1", "tier": tier, "result": result}


def test_draw_takes_only_the_fault_tier_and_does_not_depend_on_the_order_of_the_rows():
    rows = [row(i) for i in range(1, 91)] + [row(i, "article-repealed") for i in range(91, 101)]
    rows += [row(i, tier="spent") for i in range(101, 200)]
    a = S.draw(rows, "seed", 10)
    b = S.draw(list(reversed(rows)), "seed", 10)
    assert a == b
    assert [r["result"] for r in a].count("act-repealed") == 9
    assert all(r["tier"] == "fault" for r in a)
    assert S.draw(rows, "another seed", 10) != a


def doc(rows):
    return {"seed": "s", "drawn_at": "abc", "read_on": "2026-12-16", "population": {"act-repealed": 1000}, "rows": rows}


def reading(i, verdict, kind="", pattern="", reason="why"):
    return {"key": f"legge:{1950 + i}-01-01;{i}->legge:1900-01-01;1", "id": f"S{i:06d}", "result": "act-repealed",
            "verdict": verdict, "kind": kind, "pattern": pattern, "reason": reason}


def test_summarize_counts_the_verdicts_and_scales_to_the_population():
    rows = [reading(1, "confirmed"), reading(2, "confirmed", "obsolete"),
            reading(3, "false positive", "spent", "deadline"), reading(4, "false positive", "misread"),
            reading(5, "false positive", "enacting formula"), reading(6, "false positive", "delegation exercised"),
            reading(7, "false positive", "descriptive"), reading(8, "false positive", "spent", "one-off")]
    s = S.summarize(doc(rows))
    assert s["verdicts"]["confirmed"] == 2 and s["verdicts"]["false positive"] == 6
    assert s["shares"]["confirmed"]["estimate"] == 250
    assert s["shares"]["confirmed, rule still applied"]["k"] == 1
    assert s["shares"]["false positive, spent rule"]["k"] == 2
    assert s["patterns"]["deadline"] == 1 and s["patterns"]["one-off"] == 1
    # a misread, an enacting formula and a description are failures of the tools' own checks; a spent rule
    # and a delegation already exercised are not
    assert s["shares"]["mechanical checks hold"]["k"] == 5
    assert s["by_era"]["1946-1969"]["read"] == 8


def test_the_weighted_estimate_uses_each_result_s_own_size():
    rows = [reading(1, "confirmed"), reading(2, "false positive", "misread"), reading(3, "confirmed")]
    rows[2]["result"] = "comma-missing"
    d = doc(rows)
    d["population"] = {"act-repealed": 1000, "comma-missing": 10, "article-missing": 1}
    s = S.summarize(d)
    assert s["weighted"]["confirmed"] == 510  # 1000 * 1/2 + 10 * 1/1
    assert s["weighted"]["confirmed, rule still applied"] == 510
    assert s["weighted"]["left_out"] == {"article-missing": 1}


def test_the_confirmed_rows_still_in_the_fault_tier_are_counted_against_the_tier_as_it_is_now():
    """The tier shrinks when a rule sets more rows apart. A rule written from the sample's own readings takes out
    rows that are not independent of it, so the share among the rows left would flatter the result: the count is
    estimated over the tier the sample was drawn from, from the confirmed rows still in the fault tier, and set
    against the size of the tier now."""
    rows = [reading(1, "confirmed"), reading(2, "confirmed", "obsolete"),
            reading(3, "false positive", "spent", "deadline"), reading(4, "false positive", "misread")]
    tier = {1: "fault", 2: "expired", 3: "expired", 4: "fault"}
    findings = [{"key": r["key"], "tier": tier[i], "result": "act-repealed"} for i, r in enumerate(rows, 1)]
    findings += [{"key": f"other {i}", "tier": "fault", "result": "act-repealed"} for i in range(498)]
    findings += [{"key": "elsewhere", "tier": "fault", "result": "act-lapsed"}]  # not a result of the population
    now = S.summarize(doc(rows), findings)["now"]
    assert now["fault_total"] == 500 and now["rows_in_tier"] == 2 and now["n"] == 4
    assert now["in_tier"] == {"expired": 2, "fault": 2} and now["no_longer_found"] == []
    c = now["shares"]["confirmed"]
    assert c["k"] == 1 and c["estimate"] == 250 and c["of_tier"] == 0.5  # 1/4 of the 1,000 drawn from, of 500 now
    assert c["of_tier_low"] == round(c["estimate_low"] / 500, 4) and c["of_tier_high"] == round(c["estimate_high"] / 500, 4)
    assert now["shares"]["confirmed, rule still applied"]["estimate"] == 250
    assert now["confirmed_moved"] == 1
    assert now["weighted"]["confirmed"] == 250 and now["weighted"]["left_out"] == {}
    assert now["moved"] == {"confirmed: obsolete": 1, "false positive: spent": 1}
    assert "now" not in S.summarize(doc(rows))


@pytest.mark.parametrize("bad", [
    reading(1, "maybe"),
    reading(1, "confirmed", "spent", "deadline"),
    reading(1, "false positive", "spent"),
    reading(1, "false positive", "misread", "deadline"),
    reading(1, "false positive", "spent", "someday"),
    reading(1, "false positive", "misread", reason=""),
    reading(1, "false positive", "misread", reason='"a reason ""quoted"" as in a CSV file"'),
])
def test_a_reading_that_does_not_fit_the_grid_is_refused(bad):
    with pytest.raises(ValueError):
        S.summarize(doc([bad]))


def test_the_committed_readings_fit_the_grid_and_the_allocation():
    # the draw itself is checked against the findings of the commit it was made on:
    # python3 -I tools/state/sample.py --draw <findings.csv of that commit> (docs/state.md)
    with open(S.READINGS, encoding="utf-8") as f:
        d = json.load(f)
    S.check_readings(d)
    assert len({r["key"] for r in d["rows"]}) == len(d["rows"])
    alloc = S.allocate(d["population"], len(d["rows"]))
    got = {}
    for r in d["rows"]:
        got[r["result"]] = got.get(r["result"], 0) + 1
    assert got == {k: v for k, v in alloc.items() if v}


def test_no_reading_names_its_row_by_the_key_it_had_before_the_text_of_the_target_was_in_it():
    # a reading is joined to its row by the key, and one whose key names no row is counted as gone from the tier
    # (now.no_longer_found): the estimate over the tier falls with it. Since #14 the key says in which text of the
    # cited act the article stands. A reading that kept the key without it would be counted as gone though its row
    # is there; a row that is gone because the tools no longer report it is another matter, and is not looked at here
    with open(S.READINGS, encoding="utf-8") as f:
        rows = json.load(f)["rows"]
    keys = {r["key"] for r in S.load_findings()}
    before = {re.sub(r"(->[^~#]*)~ann\d+", r"\1", k) for k in keys}
    stale = [r["key"] for r in rows if r["key"] not in keys and r["key"] in before]
    assert not stale, f"{len(stale)} readings name a row by its key before #14, e.g. {stale[:3]}"


def test_results_sample_is_current():
    with open(S.OUT, encoding="utf-8") as f:
        assert f.read() == S.render(), "results/state/sample.json is out of date: run python3 -I tools/state/sample.py"


def test_the_state_page_reports_the_sample():
    import report
    doc_ = open(report.DOC, encoding="utf-8").read()
    a, b = doc_.index(report.SAMPLE_START) + len(report.SAMPLE_START), doc_.index(report.SAMPLE_END)
    assert doc_[a:b].strip() == report.sample_block().strip()


def test_every_act_of_the_readings_has_a_download_record():
    with open(S.READINGS, encoding="utf-8") as f:
        rows = json.load(f)["rows"]
    with open(os.path.join(ROOT, "data", "sources-state-sample.json"), encoding="utf-8") as f:
        src = json.load(f)
    held = {a["key"] for a in src["acts"]}
    assert all(len(a["sha256"]) == 64 and a["url"].startswith("https://www.normattiva.it/") for a in src["acts"])
    for r in rows:
        citing, target = r["key"].split("->")
        for act in (citing.split("~")[0], target.split("~")[0].split("#")[0]):
            assert act in held, f"{r['key']}: no download record for {act}"
