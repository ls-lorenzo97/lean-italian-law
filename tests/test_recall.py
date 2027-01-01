"""How many of the citations a reader finds in the texts are in the tables of who cites whom (tools/recall.py)."""
import csv
import json
import os

import pytest

import citations as C
import recall as M

A, B, REG = "legge:2001-01-01;9", "legge:1988-08-23;400", "legge.regionale.lazio:2001-01-01;9"


def made(*rows, regions=()):
    full = [[(*r, "", "ok", "rule", "in force", 1) for r in part] for part in (rows, regions)]
    return {"state": (full[0], [], {}), "regions": ([], full[1], {})}


def piece(*cites, corpus="state", citing=A, article="1", comma="2"):
    return {"corpus": corpus, "citing": citing, "article": article, "comma": comma, "from": 0,
            "cites": [dict(zip(("act", "article", "why"), c)) for c in cites]}


def test_a_text_is_cut_into_pieces_and_those_that_can_hold_a_citation_are_kept():
    text = "a" * 400 + "di cui all'articolo 5".ljust(400) + "la legge dello Stato".ljust(400) + "euro 5".ljust(400) + "L. 5"
    assert [(k, len(p)) for k, p in M.pieces(text)] == [(400, 400), (1600, 4)]


def test_the_draw_takes_the_same_pieces_whatever_the_order_they_come_in():
    pool = [(A, (0, i, 0), k) for i in range(30) for k in (0, 400)]
    drawn = M.first(pool, 5, seed=1)
    assert len(drawn) == 5 and M.first(pool[::-1], 5, seed=1) == drawn and M.first(pool, 5, seed=2) != drawn
    assert M.first([p for p in pool if p in drawn or p[2]], 5, seed=1) == drawn


def test_a_citation_is_found_when_its_comma_has_a_row_with_that_act_and_article():
    rows = made((A, "1", "2", B, "17"), (A, "1", "3", B, "18"), (A, "1", "2", B + "~ann1", "4"))
    n = M.found([piece((B, "17"), (B, "18"), (B, ""), (B, "4"))], rows)
    assert n["state"]["article"][:2] == (2, 3) and n["state"]["act"][:2] == (0, 1)
    assert n["regions"]["article"][:2] == (0, 0)


def test_an_article_of_an_annexed_text_is_looked_for_in_the_commi_of_that_text():
    rows = made((A + "~ann1", "1", "2", B, "17"))
    assert M.found([piece((B, "17"))], rows)["state"]["article"][:2] == (0, 1)
    assert M.found([piece((B, "17"), citing=A + "~ann1")], rows)["state"]["article"][:2] == (1, 1)


def test_the_interval_is_wider_when_the_misses_stand_together():
    """Ten missed out of forty: one to a piece, or all in the same one."""
    apart = [(3, 4)] * 10
    together = [(4, 4)] * 7 + [(2, 4)] + [(0, 4)] * 2
    low, high = M.interval(apart)
    assert low == high == 0.75
    low, high = M.interval(together)
    assert low < 0.6 and high > 0.95 and high <= 1


def test_the_interval_of_a_known_case():
    """Ratio of two sums over the pieces, by its linear form: pieces (1,1), (1,1), (0,1), (1,1): p = 3/4, the residuals are
    1/4, 1/4, -3/4, 1/4, their squares sum to 3/4, times 4/3 is 1, over 4 squared: standard error 1/4."""
    low, high = M.interval([(1, 1), (1, 1), (0, 1), (1, 1)])
    assert low == pytest.approx(0.75 - 1.96 / 4) and high == 1


def test_a_missed_citation_must_say_why():
    with pytest.raises(SystemExit, match="17"):
        M.lines({"read": "today", "seed": 1, "pieces": [piece((B, "17"))]}, made())


def test_the_page_gives_the_shares_and_the_reasons():
    readings = {"read": "31 December 2026", "seed": 7, "pieces": [
        piece((B, "17"), (B, "18", "quoted")), piece((B, "", "form")), piece(),
        piece((B, "", "form"), (B, "3"), corpus="regions", citing=REG)]}
    text = "\n".join(M.lines(readings, made((A, "1", "2", B, "17"), regions=[(REG, "1", "2", B, "3")])))
    assert "3 pieces of state law and 1 of regional law" in text and "seed 7" in text and "31 December 2026" in text
    assert "| state law, an article | 2 | 1 | 50% (" in text
    assert "| regional law, an article | 1 | 1 | 100%" in text
    assert "| state law, a whole act | 1 | 0 | 0%" in text
    assert f"- {M.WHY['form']}: 1 in state law, 1 in regional law." in text
    assert f"- {M.WHY['quoted']}: 1 in state law." in text
    assert M.WHY["own"] not in text


def test_a_piece_that_changed_the_tools_is_not_part_of_the_measure():
    """The tools were made to read what the first pieces of regional law showed they did not: those cannot say how much is missed
    in the others."""
    taught = {**piece((B, "3"), (B, "", "form"), corpus="regions", citing=REG), "taught": True}
    fresh = piece((B, "3"), (B, "5", "quoted"), corpus="regions", citing=REG)
    rows = made(regions=[(REG, "1", "2", B, "3")])
    text = "\n".join(M.lines({"read": "today", "seed": 7, "pieces": [taught, fresh, piece((B, "17", "own"))]}, rows))
    assert "| regional law, an article | 2 | 1 | 50% (" in text and "regional law, a whole act | 0" in text
    assert "1 of state law and 1 of regional law" in text.replace(" pieces", "")
    assert "1 other piece of regional law" in text and "1 of the 1 articles and 0 of the 1 whole acts" in text
    assert f"- {M.WHY['form']}: 1 in regional law." in text  # the reasons are those of every piece
    assert [p for p in M.measured([taught, fresh])] == [fresh]


def test_a_citation_that_was_missed_and_is_now_in_the_tables_is_counted_as_found():
    text = "\n".join(M.lines({"read": "today", "seed": 7, "pieces": [piece((B, "", "form"))]}, made((A, "1", "2", B, ""))))
    assert "| state law, a whole act | 1 | 1 | 100%" in text and M.WHY["form"] not in text


def test_a_citation_found_by_a_rule_that_the_readings_led_to_is_said_to_be():
    """The rule was written after these pieces had shown the form: the share now says a little more than chance would give."""
    cites = [(B, "17"), (B, "18"), (B, "19", "quoted")]
    one = piece(*cites, corpus="regions", citing=REG)
    one["cites"][1]["taught"] = True
    rows = made(regions=[(REG, "1", "2", B, "17"), (REG, "1", "2", B, "18")])
    text = "\n".join(M.lines({"read": "today", "seed": 7, "pieces": [one]}, rows))
    assert "| regional law, an article | 3 | 2 |" in text
    assert "1 of the citations found was missed when the pieces were read: a rule written since, for the form they showed, reads it." in text
    del one["cites"][1]["taught"]
    assert "was missed when" not in "\n".join(M.lines({"read": "today", "seed": 7, "pieces": [one]}, rows))


def test_what_a_later_law_repealed_is_not_missed():
    """The pieces were read when nothing said that the article they are of was gone. The tables have the references of the law in force."""
    gone = [piece((B, "17", "repealed"), corpus="regions", citing=REG), piece((B, "3"), corpus="regions", citing=REG)]
    tables = made(regions=[(REG, "1", "2", B, "3")])
    assert M.found(gone, tables)["regions"]["article"][:2] == (1, 1)
    text = "\n".join(M.lines({"read": "today", "seed": 1, "pieces": [piece((B, "", "form")), *gone]}, tables))
    assert f"- {M.WHY['repealed']}: 1 in regional law." in text


def test_what_is_said_to_be_repealed_is_in_the_table_of_repeals():
    with open(M.READINGS, encoding="utf-8") as f:
        said = {(p["citing"], p["article"], p["comma"]) for p in json.load(f)["pieces"] for c in p["cites"] if c.get("why") == "repealed"}
    with open(os.path.join(M.ROOT, "results", "regions", "repeal-clauses.csv"), encoding="utf-8", newline="") as f:
        gone = {(r["target"], r["article"], r["comma"]) for r in csv.DictReader(f)}
    assert said and all({(act, "", ""), (act, article, ""), (act, article, comma)} & gone for act, article, comma in said)


def test_the_readings_are_well_formed():
    with open(M.READINGS, encoding="utf-8") as f:
        readings = json.load(f)
    # 90 of each were drawn; 2 more took the place of pieces that Bolzano's own database does not have
    assert {corpus: sum(p["corpus"] == corpus for p in M.measured(readings["pieces"])) for corpus in C.CORPORA} == {"state": 90, "regions": 92}
    seen = set()
    for p in readings["pieces"]:
        place = (p["citing"], p["article"], p["comma"], p["from"])
        assert p["from"] % M.SIZE == 0 and place not in seen, place
        seen.add(place)
        for c in p["cites"]:
            assert c["act"] and "~" not in c["act"] and c.get("why", "own") in M.WHY, place
