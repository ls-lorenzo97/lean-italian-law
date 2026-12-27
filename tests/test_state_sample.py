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
    assert c["of_tier_low"] == c["estimate_low"] / 500 and c["of_tier_high"] == c["estimate_high"] / 500
    assert now["shares"]["confirmed, rule still applied"]["estimate"] == 250
    assert now["confirmed_moved"] == 1
    assert now["weighted"]["confirmed"] == 250 and now["weighted"]["left_out"] == {}
    assert now["moved"] == {"confirmed: obsolete": 1, "false positive: spent": 1}
    assert "now" not in S.summarize(doc(rows))


def _now(tiers: dict) -> dict:
    """The summary of six readings whose rows sit in these tiers now (a row with no tier is no longer a finding)."""
    rows = [reading(1, "confirmed"), reading(2, "confirmed", "obsolete"), reading(3, "false positive", "spent", "deadline"),
            reading(4, "false positive", "misread"), reading(5, "false positive", "misread"), reading(6, "confirmed")]
    findings = [{"key": r["key"], "tier": tiers[i], "result": "act-repealed"} for i, r in enumerate(rows, 1) if i in tiers]
    findings += [{"key": f"other {i}", "tier": "fault", "result": "act-repealed"} for i in range(500 - len(findings))]
    for i, r in enumerate(rows, 1):
        if i not in tiers:
            r["gone"] = "the tools no longer report it"
    return S.summarize(doc(rows), findings)


def test_a_row_the_tools_no_longer_report_is_told_apart_from_a_row_a_rule_set_apart():
    # #18: "art. 29, 2° comma" had been read as art. 2, and the row went when the reading was corrected. No rule
    # set it apart: it is not one of the rows the expired tier took, and its reading says what it was
    now = _now({1: "fault", 2: "expired", 3: "expired", 5: "fault"})["now"]
    assert now["rows_in_tier"] == 2 and now["in_tier"] == {"expired": 2, "fault": 2}
    assert now["no_longer_found"] == [reading(4, "")["key"], reading(6, "")["key"]]
    assert now["moved"] == {"confirmed: obsolete": 1, "false positive: spent": 1}
    assert now["gone"] == {"confirmed: -": 1, "false positive: misread": 1}
    assert now["confirmed_moved"] == 1
    assert _now({i: "fault" for i in range(1, 7)})["now"]["gone"] == {}


def test_a_reading_names_a_row_of_the_findings_or_says_that_its_row_is_gone():
    # a row the tools no longer report and a row that is there under another key (its comma came into the key)
    # look the same from here: no row has the reading's key. The reading says which, and the summary is not written
    # until it does: the page would say of a row still among the findings that the tools no longer report it
    rows = [reading(1, "confirmed"), reading(2, "false positive", "misread")]
    findings = [{"key": rows[0]["key"], "tier": "fault", "result": "act-repealed"}]
    with pytest.raises(ValueError, match="names no row of the findings: if its row is there under another key"):
        S.summarize(doc(rows), findings)
    rows[1]["gone"] = '"art. 29, 2° comma" was read as art. 2'
    now = S.summarize(doc(rows), findings)["now"]
    assert now["no_longer_found"] == [rows[1]["key"]] and now["gone"] == {"false positive: misread": 1}
    # the row comes back, or the reading was written by the key of a row: what it says no longer holds
    back = findings + [{"key": rows[1]["key"], "tier": "expired", "result": "act-repealed"}]
    with pytest.raises(ValueError, match="is said to be gone, and it is a row of the findings"):
        S.summarize(doc(rows), back)
    # a row is among the findings whatever its tier says, an empty one too
    del rows[1]["gone"]
    now = S.summarize(doc(rows), findings + [{"key": rows[1]["key"], "tier": "", "result": "act-repealed"}])["now"]
    assert now["no_longer_found"] == [] and now["gone"] == {}
    assert "now" not in S.summarize(doc(rows))  # with no findings at hand nothing is asked of the readings


def test_the_tool_names_every_reading_it_cannot_take_and_stops_with_no_traceback(tmp_path, monkeypatch):
    # --tiers is what one runs after the findings are made again, to see where the sample's rows are now
    rows = [reading(1, "confirmed"), reading(2, "false positive", "misread"), reading(3, "confirmed")]
    (tmp_path / "readings.json").write_text(json.dumps(doc(rows)))
    monkeypatch.setattr(S, "READINGS", str(tmp_path / "readings.json"))
    monkeypatch.setattr(S, "load_findings", lambda: [{"key": rows[0]["key"], "tier": "fault", "result": "act-repealed"}])
    for args in (["--tiers"], ["--check"], []):
        monkeypatch.setattr(S, "OUT", str(tmp_path / "out.json"))
        monkeypatch.setattr(sys, "argv", ["sample.py", *args])
        with pytest.raises(SystemExit) as e:
            S.main()
        said = str(e.value).splitlines()
        assert [x.split(" names no row")[0] for x in said] == ["data/state-sample.json: " + rows[1]["key"],
                                                              "data/state-sample.json: " + rows[2]["key"]]
        assert not os.path.exists(tmp_path / "out.json")


def test_a_share_is_kept_as_it_is_computed_and_a_page_rounds_it_once():
    # 5,028 of 22,804 is 22.049%: kept at four places it was 0.2205, and the page printed 22.1%. Kept at six places
    # 4,595 of 22,804, 20.14997%, would still be printed 20.2%. A share is not rounded before the page rounds it
    import report
    rows = [reading(i, "confirmed") for i in range(1, 40)] + [reading(i, "false positive", "misread") for i in range(40, 201)]
    rows[-1]["gone"] = "the tools no longer report it"
    d = doc(rows)
    d["population"] = {"act-repealed": 25783}
    findings = [{"key": r["key"], "tier": "fault", "result": "act-repealed"} for r in rows[:-1]]
    findings += [{"key": f"other {i}", "tier": "fault", "result": "act-repealed"} for i in range(22804 - len(findings))]
    b = S.summarize(d, findings)["now"]["shares"]["confirmed"]
    assert (b["k"], b["estimate"]) == (39, 5028)
    assert report.pct(b["of_tier"]) == "22.0%" and b["of_tier"] == 5028 / 22804
    assert report.pct(b["share"]) == "19.5%" and report.pct(b["low"]) == "14.6%" and report.pct(b["high"]) == "25.5%"
    # the interval and the shares by era are as computed too: no value of them is one rounded to a few places
    assert (b["share"], b["low"], b["high"]) == S.wilson(39, 200)
    assert b["low"] != round(b["low"], 12) and b["high"] != round(b["high"], 12)
    assert b["of_tier_low"] == b["estimate_low"] / 22804 and b["of_tier_high"] == b["estimate_high"] / 22804
    all_of = S.summarize(d)
    assert all_of["shares"]["confirmed"]["low"] == S.wilson(39, 200)[1]
    era = next(e for e in all_of["by_era"].values() if e["read"])
    assert (era["share"], era["low"], era["high"]) == S.wilson(era["confirmed"], era["read"])
    assert era["low"] != round(era["low"], 12)
    d["population"] = {"act-repealed": 22975}
    rows[39]["verdict"], rows[39]["kind"] = "confirmed", ""
    b = S.summarize(d, findings)["now"]["shares"]["confirmed"]
    assert (b["k"], b["estimate"]) == (40, 4595) and report.pct(b["of_tier"]) == "20.1%"


def test_the_state_page_counts_the_rows_set_apart_and_the_rows_gone_each_on_its_own():
    import report
    text = " ".join(report.now_block(_now({1: "fault", 2: "expired", 3: "expired", 5: "fault"})))
    # two rows went to the expired tier and two are no longer findings: four of the six left the fault tier
    assert "have taken 2 of the 6 rows out of the fault tier: 1 confirmed (obsolete), 1 false positive (spent); 1 of them confirmed." in text
    assert "2 more rows are no longer among the findings, as the tools no longer report them: 1 confirmed, 1 false positive (misread)." in text
    assert "(33.3% of the sample)" in text and "the share among the 2 rows left" in text
    # the size of the tier now does not say how much of the population left it, as rows have come in too: those
    # could not be drawn, so they are in the total and not in the estimate
    assert "of the tier)" not in text and "Rows that entered the tier after the draw could not be drawn" in text
    one = " ".join(report.now_block(_now({1: "fault", 2: "expired", 3: "expired", 5: "fault", 6: "fault"})))
    assert "have taken 2 of the 6 rows out" in one
    assert "1 more row is no longer among the findings, as the tools no longer report it: 1 false positive (misread)." in one
    # no rule set a row apart, and one row is gone: the page does not say that rules took rows out
    only = " ".join(report.now_block(_now({1: "fault", 2: "fault", 3: "fault", 5: "fault", 6: "fault"})))
    assert "rules that set more rows apart" not in only and "have taken" not in only
    assert "Since the draw, 1 of the 6 rows is no longer among the findings, as the tools no longer report it: 1 false positive (misread)." in only
    assert "| **confirmed** | 3 |" in only
    # every row where it was: nothing to say
    assert report.now_block(_now({i: "fault" for i in range(1, 7)})) == []
    nothing_gone = " ".join(report.now_block(_now({1: "fault", 2: "expired", 3: "fault", 4: "fault", 5: "fault", 6: "fault"})))
    assert "have taken 1 of the 6 rows out" in nothing_gone and "no longer among the findings" not in nothing_gone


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
    # a reading is joined to its row by the key. Since #14 the key says in which text of the cited act the article
    # stands. A reading that kept the key without it would name no row though its row is there; the tool stops at
    # such a key (refkey.gone), and this says which keys are of that kind. A row that is gone because the tools no
    # longer report it is another matter (its reading says so), and is not looked at here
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
