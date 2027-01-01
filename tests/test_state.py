"""The state corpus pipeline (tools/state): text-check filters, the Lean
generator's encodings, and the published results against the generated
Lean files."""
import csv
import glob
import gzip
import json
import os
import re
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "state"))

import desig as DG  # noqa: E402
import findings as F  # noqa: E402
import gen_lean as G  # noqa: E402
import index as X  # noqa: E402
import parse as P  # noqa: E402
import refkey as K  # noqa: E402
import refs as R  # noqa: E402
import texts as T  # noqa: E402
import verdicts as V  # noqa: E402
import vigenza as VG  # noqa: E402

RESULTS = os.path.join(ROOT, "results", "state")


# --- the corpus: every member of an export is read ---

_AKN_ACT = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<akomaNtoso xmlns="http://docs.oasis-open.org/legaldocml/ns/akn/3.0"><act><meta><identification source="">'
    '<FRBRWork><FRBRalias name="urn:nir" value="urn:nir:stato:legge:{date};{n}"/></FRBRWork>'
    '</identification></meta><body><article eId="art_1"><num>Art. 1.</num>'
    '<paragraph><num>1.</num><content><p>Testo.</p></content></paragraph></article></body></act></akomaNtoso>')


def _parse_members(tmp_path, members):
    import gzip
    import zipfile
    z, out = tmp_path / "w.zip", tmp_path / "w.jsonl.gz"
    with zipfile.ZipFile(z, "w") as f:
        for name, data in members:
            f.writestr(name, data)
    _, n, errs = P.parse_zip((str(z), str(out)))
    with gzip.open(out, "rt", encoding="utf-8") as f:
        return n, errs, [json.loads(line) for line in f]


def test_a_base64_member_is_read_like_any_other(tmp_path):
    # Normattiva's exports hold some acts (the TUF, the TUB, two acts of autumn 2026) as the base64
    # text of the same Akoma Ntoso file: it is an act of the corpus, not an unreadable file
    import base64
    n, errs, acts = _parse_members(tmp_path, [
        ("LEGGE_20260101_1/a.xml", _AKN_ACT.format(date="2026-01-01", n=1)),
        ("LEGGE_20260102_2/b.xml", base64.b64encode(_AKN_ACT.format(date="2026-01-02", n=2).encode())),
        ("LEGGE_20260103_3/c.xml", base64.encodebytes(_AKN_ACT.format(date="2026-01-03", n=3).encode()))])
    assert (n, errs) == (3, 0)
    assert [a["key"] for a in acts] == ["legge:2026-01-01;1", "legge:2026-01-02;2", "legge:2026-01-03;3"]
    assert all(a["parts"][0]["articles"][0]["d"] == [1, 0, 0, 0] for a in acts)


def test_a_member_that_is_neither_xml_nor_base64_is_reported_unreadable(tmp_path):
    n, errs, acts = _parse_members(tmp_path, [("LEGGE_20260101_1/a.xml", "not a document at all <"),
                                              ("LEGGE_20260102_2/b.xml", "<akomaNtoso><act>")])
    assert (n, errs) == (2, 2)
    assert [a["key"] for a in acts] == [None, None] and all(a["error"] for a in acts)


# --- timing: "born broken" is read from the text in force on the citing act's date ---

_AKN_DATED = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<akomaNtoso xmlns="http://docs.oasis-open.org/legaldocml/ns/akn/3.0"><act><meta><identification source="">'
    '<FRBRWork><FRBRalias name="urn:nir" value="urn:nir:stato:decreto.legislativo:1990-11-20;356"/></FRBRWork>'
    '</identification></meta><body>'
    '<article eId="art_1"><num>Art. 1.</num>'
    '<paragraph><num>1.</num><content><p>Testo in vigore.</p></content></paragraph>'
    '<paragraph><num>2.</num><content><p>((COMMA ABROGATO DAL D.LGS. 1 SETTEMBRE 1993, N. 385))</p></content>'
    '</paragraph></article>'
    '<article eId="art_2"><num>Art. 2.</num><paragraph><content>'
    '<p>((ARTICOLO ABROGATO DAL D.LGS. 1 SETTEMBRE 1993, N. 385))</p></content></paragraph></article>'
    '{more}</body></act></akomaNtoso>')
_AKN_GONE = _AKN_DATED.split("<body>")[0] + (
    '<body><article eId="art_1"><num>Art. 1.</num><paragraph><content>'
    '<p>((PROVVEDIMENTO ABROGATO DAL D.L. 22 DICEMBRE 2008, N. 200))</p></content></paragraph></article>'
    '</body></act></akomaNtoso>')


def test_a_repeal_enacted_before_the_citing_act_may_take_effect_after_it():
    # L. 26 novembre 1993, n. 489 cites article 24 of D.Lgs. 356/1990. The banking code of 1 September
    # 1993 repealed it, but from 1 January 1994: on the day the law was made the article was in force.
    # The date of the repealing act alone would call the reference born broken.
    late = dict(res="article-repealed", citing_date="1993-11-26", rdate="1993-09-01", confirmed=False,
                inserted=False)
    assert F.timing_of(in_force=True, **late) == "broken later"
    assert F.timing_of(in_force=False, **late) == "born broken"
    assert F.timing_of(in_force=None, **late) == ""  # not read: unknown, never assumed


def test_timing_needs_no_reading_where_the_dates_decide():
    # a repeal enacted after the citing act cannot have been in effect before it
    assert F.timing_of("act-repealed", "1990-01-01", "2000-01-01", False, False, None) == "broken later"
    assert F.timing_of("act-repealed", "1990-01-01", "2000-01-01", True, False, None) == ""  # repeal only confirmed
    assert F.timing_of("act-repealed", "1990-01-01", "2000-01-01", False, True, None) == ""  # words inserted later
    assert F.timing_of("act-repealed", "", "2000-01-01", False, False, None) == ""
    assert F.timing_of("act-repealed", "1990-01-01", None, False, False, None) == ""
    # a decree-law lapses by itself sixty days after its date: there is no later text to read
    assert F.timing_of("act-lapsed", "1995-06-01", "1995-03-01", False, False, None) == "born broken"


def test_the_day_the_cited_text_ended_decides_the_timing_where_it_was_read():
    # Art. 7 of l. 64/1986 carries today the note of d.l. 83/2012, which repealed the whole act, and
    # "ARTICOLO SOPPRESSO DALLA L. 19 DICEMBRE 1992 N. 488" from 1 May 1993. D.l. 510/1996 cites it: by today's
    # note the reference broke later, and the article was gone when the decree was made (#9)
    note = dict(res="act-repealed", citing_date="1996-10-01", rdate="2012-06-22", confirmed=False, inserted=False,
                in_force=None)
    assert F.timing_of(**note) == "broken later"
    assert F.timing_of(ended="1993-05-01", **note) == "born broken"
    assert F.timing_of(ended="1996-10-01", **note) == "born broken"  # the first day the text is no longer there
    assert F.timing_of(ended="1996-10-02", **note) == "broken later"
    # the day settles what the note leaves open: a repeal a later act only confirmed, one whose act the note does not
    # name, one whose act is older than the citing act
    assert F.timing_of(ended="2005-03-02", **dict(note, confirmed=True)) == "broken later"
    assert F.timing_of(ended="2005-03-02", **dict(note, rdate=None)) == "broken later"
    assert F.timing_of(ended="1997-01-01", **dict(note, rdate="1996-09-01")) == "broken later"
    assert F.timing_of(ended="1996-09-15", **dict(note, rdate="1996-09-01", in_force=True)) == "born broken"
    # a comma that is absent has no note of a repeal: the day says when it went, not that it was there when the citing
    # act was made. L. 400/1988, art. 26, comma 3-ter, cites a comma that came in 2000 and went in 2003
    assert F.timing_of(ended="2003-04-29", **dict(note, res="comma-missing", rdate=None)) == ""
    assert F.timing_of(ended="1993-05-01", **dict(note, res="comma-missing", rdate=None)) == "born broken"
    # words a later act put in: gone before the citing act is gone before them; else their day is not known here
    assert F.timing_of(ended="1993-05-01", **dict(note, inserted=True)) == "born broken"
    assert F.timing_of(ended="2005-03-02", **dict(note, inserted=True)) == ""
    assert F.timing_of(ended="1993-05-01", **dict(note, citing_date="")) == ""


def test_readings_are_keyed_by_provision_and_date(tmp_path):
    p = tmp_path / "v.json"
    p.write_text(json.dumps({"readings": [
        {"target": "decreto.legislativo:1990-11-20;356", "d": [24, 0, 0, 0], "comma": [2, 1], "date": "1993-11-26",
         "in_force": True},
        {"target": "legge:1939-06-29;1054", "d": None, "comma": None, "date": "1944-07-20", "in_force": False}]}))
    v = F.load_vigenza(str(p))
    assert v[F.vigenza_key("decreto.legislativo:1990-11-20;356", [24, 0, 0, 0], [2, 1], "1993-11-26")] is True
    assert v[F.vigenza_key("legge:1939-06-29;1054", None, None, "1944-07-20")] is False
    assert F.load_vigenza(str(tmp_path / "absent.json")) == {}


def test_the_text_of_a_past_date_is_judged_like_todays():
    act = P.parse_xml(_AKN_DATED.format(more="").encode(), "x")
    assert VG.in_force(act, None, None) is True
    assert VG.in_force(act, (1, 0, 0, 0), None) is True
    assert VG.in_force(act, (1, 0, 0, 0), (1, 1)) is True
    assert VG.in_force(act, (1, 0, 0, 0), (2, 1)) is False  # COMMA ABROGATO
    assert VG.in_force(act, (2, 0, 0, 0), None) is False  # ARTICOLO ABROGATO
    assert VG.in_force(act, (2, 0, 0, 0), (1, 1)) is False  # no comma of a repealed article is in force
    # what the text of that date does not show is not a reading
    assert VG.in_force(act, (9, 0, 0, 0), None) is None
    assert VG.in_force(act, (1, 0, 0, 0), (7, 1)) is None
    gone = P.parse_xml(_AKN_GONE.encode(), "x")
    assert VG.in_force(gone, None, None) is False
    assert VG.in_force(gone, (1, 0, 0, 0), None) is False
    assert VG.in_force(gone, (5, 0, 0, 0), (1, 1)) is False  # the whole act was repealed by then


def test_a_number_two_articles_share_is_not_read():
    # "Art. 01" and "Art. 1" share a designation (D.L. 244/1995): which one a reference names is not known
    twice = ('<article eId="art_01"><num>Art. 01.</num><paragraph><num>1.</num><content><p>Altro testo.</p>'
             '</content></paragraph></article>'
             '<article eId="art_1bis"><num>Art. 2.</num><paragraph><num>1.</num><content><p>Altro.</p>'
             '</content></paragraph></article>')
    act = P.parse_xml(_AKN_DATED.format(more=twice).encode(), "x")
    assert VG.in_force(act, (1, 0, 0, 0), None) is True  # both live
    assert VG.in_force(act, (2, 0, 0, 0), None) is None  # one repealed, one live


def test_the_candidates_are_the_repeals_dated_before_the_citing_act():
    rows = [
        {"result": "article-repealed", "citing": "legge:1993-11-26;489", "repeal_date": "1993-09-01",
         "target": "decreto.legislativo:1990-11-20;356", "d": "[24, 0, 0, 0]", "target_comma": ""},
        {"result": "act-repealed", "citing": "legge:1990-01-01;1", "repeal_date": "2000-01-01",
         "target": "legge:1980-01-01;1", "d": "", "target_comma": ""},
        {"result": "act-lapsed", "citing": "legge:1995-06-01;1", "repeal_date": "1995-03-01",
         "target": "decreto.legge:1995-01-01;1", "d": "", "target_comma": ""},
        {"result": "comma-repealed", "citing": "legge:2001-01-01;1", "repeal_date": "2000-01-01",
         "target": "legge:1980-01-01;1", "d": "[3, 0, 0, 0]", "target_comma": "[2, 1]"}]
    assert VG.candidates(rows) == [
        ("decreto.legislativo:1990-11-20;356", (24, 0, 0, 0), None, "1993-11-26"),
        ("legge:1980-01-01;1", (3, 0, 0, 0), (2, 1), "2001-01-01")]


def test_every_published_timing_follows_from_the_readings():
    # the published file does not say whether the citing words were inserted by a later act, so a target
    # read in force may be "broken later" or, for inserted words, unknown; nothing else is left open. Where the
    # file has the day the cited text ended (target_ended), that day decides, whatever the note says
    path = os.path.join(RESULTS, "findings.csv")
    if not os.path.exists(path):
        pytest.skip("no published findings")
    readings = F.load_vigenza()
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    wrong = []
    for key, r in zip(VG.keys_of(rows), rows):
        date = r["citing"].split(":")[1].split(";")[0]
        if r["target_ended"]:
            allowed = {F.timing_of(r["result"], date, r["repeal_date"], False, ins, None, ended=r["target_ended"])
                       for ins in (False, True)}
        elif key is None:
            allowed = {"born broken", "broken later", ""} if r["result"] == "act-lapsed" else {"broken later", ""}
        else:
            allowed = {F.timing_of(r["result"], key[3], r["repeal_date"], False, ins, readings.get(key))
                       for ins in (False, True)}
        if r["timing"] not in allowed:
            wrong.append(r["id"])
    assert not wrong, f"{len(wrong)} published timings do not follow from the readings, e.g. {wrong[:5]}"
    # a provision read both ways, in the act's text of the citing act's date and on its own pages, says one thing
    both = [(r["id"], readings[key], key[3] < r["target_ended"]) for key, r in zip(VG.keys_of(rows), rows)
            if key is not None and r["target_ended"] and readings.get(key) is not None]
    assert both and not [b for b in both if b[1] != b[2]]
    # a day after the citing act leaves few without a timing: words put in by a later act, and absent text
    later = [r for r in rows if r["target_ended"] > r["citing"].split(":")[1].split(";")[0]]
    assert len(later) > 1000 and sum(1 for r in later if not r["timing"]) < len(later) / 10


def test_the_rows_an_earlier_repeal_was_not_seen_in_are_born_broken():
    # the two rows of #9 whose cited article was gone years before the citing act; the third, whose citing act is
    # itself the act that repeals l. 679/1940, is judged on the act's date and has no day: its page numbers no comma
    path = os.path.join(RESULTS, "findings.csv")
    if not os.path.exists(path):
        pytest.skip("no published findings")
    want = {"decreto.legge:1996-10-01;510~art4~com12->legge:1986-03-01;64~art7": ("born broken", "1993-05-01"),
            # two with no reading of their own: another reference to the same article has one
            "decreto.legge:1994-09-23;547~art8-bis~com1->legge:1986-03-01;64~art7": ("born broken", "1993-05-01"),
            "decreto.legge:1995-06-23;244~art17~com1->legge:1986-03-01;64~art1": ("born broken", "1993-05-01"),
            # D.P.R. 469/1999 repealed the third comma of art. 17 of l. 468/1978, and Normattiva's page of the article
            # marks all of it from 30 December 1999: the end of an article is not taken for the end of its comma
            "legge:2007-12-24;244~art1~com4->legge:1978-08-05;468~art17~com1": ("broken later", ""),
            "legge:2000-12-23;388~art53~com18->decreto.legislativo:1993-11-15;507~art25": ("born broken", "1998-01-01"),
            "decreto.legislativo.del.capo.provvisorio.dello.stato:1947-05-12;601~art4->legge:1940-05-30;679~art2~com3":
                ("broken later", "")}
    with open(path, newline="", encoding="utf-8") as f:
        got = {r["key"]: (r["timing"], r["target_ended"]) for r in csv.DictReader(f) if r["key"] in want}
    assert got == want


# --- a missing article or comma counts once it has been read ---

def test_a_missing_comma_counts_once_read_and_confirmed():
    # a comma the model lacks is often a comma the source merged into its neighbour or a bare number
    # that belongs to another text: like a missing article, it is a fault only after a reading
    assert F.tier_of("comma-missing", None, "confirmed") == "fault"
    assert F.tier_of("comma-missing", None, "false positive") == "unconfirmed"
    assert F.tier_of("comma-missing", None, "uncertain") == "unconfirmed"
    assert F.tier_of("comma-missing", None, "not read") == "unconfirmed"
    assert F.tier_of("article-missing", None, "confirmed") == "fault"
    assert F.tier_of("article-missing", None, "not read") == "unconfirmed"


def test_other_tiers_need_no_reading():
    assert F.tier_of("act-repealed", None, None) == "fault"
    assert F.tier_of("comma-repealed", None, None) == "fault"
    assert F.tier_of("article-repealed", ["decreto.legislativo:2023-03-31;36", "Art. 226."], None) == "cured"
    assert F.tier_of("act-lapsed", None, None) == "lapsed"
    assert F.tier_of("act-repeal-listed", ["legge:2000-01-01;1", "Art. 1."], None) == "probable"


def test_a_reading_is_attached_to_the_comma_it_read(tmp_path):
    base = {"citing": "decreto.legge:2014-06-24;90", "article": "Art. 37.", "comma": "5.",
            "target": "decreto.legge:2014-06-24;90", "d": [50, 0, 0, 0]}
    p = tmp_path / "r.json"
    p.write_text(json.dumps({
        "article-missing": [{"citing": "regio.decreto:1909-01-31;242", "part": 2, "article": "Art. 46", "comma": "",
                             "target": "regio.decreto:1909-01-31;242", "d": [165, 0, 0, 0], "verdict": "confirmed"}],
        "comma-missing": [dict(base, target_comma=[1, 2], verdict="false positive"),
                          dict(base, target_comma=[9, 1], verdict="confirmed")]}))
    reviews = F.load_reviews(str(p))
    f = dict(base, part=0, result="comma-missing")
    assert reviews[F.review_key(dict(f, target_comma=[1, 2]))] == "false positive"
    assert reviews[F.review_key(dict(f, target_comma=[9, 1]))] == "confirmed"
    assert F.review_key(dict(f, target_comma=[1, 4])) not in reviews
    assert reviews[F.review_key({"result": "article-missing", "citing": "regio.decreto:1909-01-31;242", "part": 2,
                                 "article": "Art. 46", "comma": "", "target": "regio.decreto:1909-01-31;242",
                                 "d": [165, 0, 0, 0]})] == "confirmed"
    assert F.load_reviews(str(tmp_path / "absent.json")) == {}


def test_every_published_missing_article_or_comma_has_its_reading():
    # the front page and docs/state.md say that each was read
    path = os.path.join(RESULTS, "findings.csv")
    if not os.path.exists(path):
        pytest.skip("no published findings")
    reviews = F.load_reviews()
    part = lambda key: int((re.match(r".*?~ann(\d+)", key.split("->")[0]) or [0, 0])[1])
    with open(path, newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["result"] in F.READ]
    unread = [r["key"] for r in rows if F.review_key(dict(
        r, d=json.loads(r["d"]), part=part(r["key"]), target_comma=json.loads(r["target_comma"] or "null"))) not in reviews]
    assert len(rows) > 200 and not unread


def test_every_published_missing_comma_follows_from_its_reading():
    path = os.path.join(RESULTS, "findings.csv")
    if not os.path.exists(path):
        pytest.skip("no published findings")
    reviews = F.load_reviews()
    with open(path, newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["result"] == "comma-missing"]
    wrong, apart = [], []
    for r in rows:
        want = F.tier_of("comma-missing", json.loads(r["cured_by"] or "null"), reviews.get(F.review_key(
            dict(r, d=json.loads(r["d"]), target_comma=json.loads(r["target_comma"]))), "not read"))
        if want == "fault" and r["tier"] in ("spent", "expired"):  # confirmed, but in a provision that is over
            apart.append(r["id"])
        elif r["tier"] != want:
            wrong.append(r["id"])
    assert not wrong, f"{len(wrong)} missing commi whose tier is not their reading's, e.g. {wrong[:5]}"
    assert len(apart) < len(rows) / 20, "a provision that is over is the exception among the confirmed missing commi"


# --- a redirect clause cures only the references its words cover ---

_CPP = "regio.decreto:1930-10-19;1399"
_REF = {"citing": "legge:1975-07-26;354", "article": "Art. 4.", "comma": "", "target": _CPP, "d": None,
        "target_comma": None, "detail": "PROVVEDIMENTO ABROGATO DAL D.LGS. 13 DICEMBRE 2010, N. 212"}


def _cures(tmp_path, clauses, rows=(), general=()):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"clauses": clauses, "general": list(general), "rows": list(rows)}))
    return F.load_cures(str(p))


def test_a_clause_read_as_general_cures_every_reference_to_its_target(tmp_path):
    c = _cures(tmp_path, [{"target": _CPP, "clause": ["decreto.legislativo:1989-07-28;271", "art_208"], "covers": "all"}])
    assert F.clause_reading(c, _REF, ["decreto.legislativo:1989-07-28;271", "art_208"]) == "covered"


def test_a_clause_that_names_the_act_only_as_the_place_of_other_references_cures_nothing(tmp_path):
    # "I riferimenti al regolamento CEE n. 543/69 contenuti negli articoli 124 e 127 del testo unico ...
    # n. 393": the decree is where the references are, not what they point to
    old_code = "decreto.del.presidente.della.repubblica:1959-06-15;393"
    c = _cures(tmp_path, [{"target": old_code, "clause": ["decreto.legge:1987-02-06;16", "art_11"], "covers": "none"}])
    assert F.clause_reading(c, dict(_REF, target=old_code), ["decreto.legge:1987-02-06;16", "art_11"]) == "not covered"


def test_a_clause_for_one_acts_references_cures_only_that_act(tmp_path):
    # "Ogni riferimento all'organismo di cui all'articolo 6 ... contenuto nella legge n. 68 del 1999"
    t, cl = "decreto.legislativo:1997-12-23;469", ["decreto.legislativo:2015-09-14;151", "art_7"]
    c = _cures(tmp_path, [{"target": t, "clause": cl, "covers": "all", "citing": ["legge:1999-03-12;68"]}])
    assert F.clause_reading(c, dict(_REF, target=t, citing="legge:1999-03-12;68"), cl) == "covered"
    assert F.clause_reading(c, dict(_REF, target=t, citing="legge:2000-01-01;1"), cl) == "not covered"


def test_a_clause_for_some_articles_or_one_comma_cures_only_those(tmp_path):
    t, cl = "regio.decreto:1941-01-30;12", ["legge:2007-07-30;111", "art_1"]
    c = _cures(tmp_path, [{"target": t, "clause": cl, "covers": "all", "articles": [[124, 0]]},
                          {"target": "decreto.legislativo:2000-08-18;267", "clause": ["x:2010-01-01;1", "art_12"],
                           "covers": "all", "articles": [[113, 0]], "comma": 7}])
    assert F.clause_reading(c, dict(_REF, target=t, d=[124, 0, 0, 0]), cl) == "covered"
    assert F.clause_reading(c, dict(_REF, target=t, d=[124, 2, 0, 0]), cl) == "not covered"
    assert F.clause_reading(c, dict(_REF, target=t, d=None), cl) == "not covered"
    tuel = dict(_REF, target="decreto.legislativo:2000-08-18;267", d=[113, 0, 0, 0])
    assert F.clause_reading(c, dict(tuel, target_comma=[7, 1]), ["x:2010-01-01;1", "art_12"]) == "covered"
    assert F.clause_reading(c, dict(tuel, target_comma=[5, 1]), ["x:2010-01-01;1", "art_12"]) == "not covered"
    assert F.clause_reading(c, tuel, ["x:2010-01-01;1", "art_12"]) == "not covered"


def test_a_clause_can_be_limited_by_the_repealing_act_or_the_citing_acts_date(tmp_path):
    t = "decreto.del.presidente.della.repubblica:1973-09-29;602"
    c = _cures(tmp_path, [{"target": t, "clause": ["decreto.legislativo:1999-02-26;46", "art_38"], "covers": "all",
                           "repealed_by": "decreto.legislativo:1999-02-26;46"},
                          {"target": t, "clause": ["decreto.legislativo:2003-12-12;344", "art_2"], "covers": "uncertain",
                           "citing_before": "2004-01-01"}])
    # "i rinvii ... alle disposizioni del decreto n. 602, abrogate dal presente decreto": the act that repealed
    # the provision is the one Normattiva's note names, whatever the spelling of the note
    by46 = dict(_REF, target=t, repealer="decreto.legislativo:1999-02-26;46", detail="ARTICOLO ABROGATO DAL D. LGS. 26 FEBBRAIO 1999 N.46")
    assert F.clause_reading(c, by46, ["decreto.legislativo:1999-02-26;46", "art_38"]) == "covered"
    assert F.clause_reading(c, dict(by46, repealer="decreto.legislativo:1997-12-18;471"),
                            ["decreto.legislativo:1999-02-26;46", "art_38"]) == "not covered"
    assert F.clause_reading(c, dict(by46, repealer=None), ["decreto.legislativo:1999-02-26;46", "art_38"]) == "not covered"
    assert F.clause_reading(c, dict(by46, citing="legge:1991-12-30;413"), ["decreto.legislativo:2003-12-12;344", "art_2"]) == "uncertain"
    assert F.clause_reading(c, dict(by46, citing="legge:2014-12-23;190"), ["decreto.legislativo:2003-12-12;344", "art_2"]) == "not covered"


def test_a_row_read_by_itself_overrides_the_clause_and_an_unread_clause_says_so(tmp_path):
    # "I rinvii al regio decreto n. 267 del 1942 contenuti in leggi speciali in materia di liquidazione
    # coatta amministrativa": which law is one is read row by row
    t, cl = "regio.decreto:1942-03-16;267", ["decreto.legislativo:2019-01-12;14", "art_294"]
    row = dict(_REF, target=t, citing="legge:1950-10-17;840", article="Art. 5.", d=[187, 0, 0, 0])
    c = _cures(tmp_path, [{"target": t, "clause": cl, "covers": "uncertain"}],
               [{k: row[k] for k in ("citing", "article", "comma", "target", "d", "target_comma")} | {"clause": cl, "verdict": "not covered"}])
    assert F.clause_reading(c, row, cl) == "not covered"
    assert F.clause_reading(c, dict(row, article="Art. 6."), cl) == "uncertain"
    assert F.clause_reading(c, row, ["legge:2020-01-01;1", "art_1"]) == "not read"
    assert F.clause_reading(F.load_cures(str(tmp_path / "absent.json")), row, cl) == "not read"


def test_the_cure_is_the_first_clause_whose_words_cover_the_reference(tmp_path):
    named, general = ["decreto.legislativo:1989-07-28;273", ""], ["decreto.legislativo:1989-07-28;271", "art_208"]
    c = _cures(tmp_path, [{"target": _CPP, "clause": named, "covers": "none"},
                          {"target": _CPP, "clause": general, "covers": "all", "added": True}])
    # the clause the extractor names does not cover it; one the reading added does
    assert F.cure_of(_REF, [named], c) == (general, "covered")
    assert F.cure_of(_REF, [], c) == (general, "covered")
    # every clause read, none covers: no cure, the reference is a fault
    only = _cures(tmp_path, [{"target": _CPP, "clause": named, "covers": "none"}])
    assert F.cure_of(_REF, [named], only) == (None, "not covered")
    assert F.tier_of("act-repealed", F.cure_of(_REF, [named], only)[0], None) == "fault"
    # a covering clause wins over an earlier uncertain one; an uncertain or unread clause still cures
    unsure = _cures(tmp_path, [{"target": _CPP, "clause": named, "covers": "uncertain"},
                               {"target": _CPP, "clause": general, "covers": "all"}])
    assert F.cure_of(_REF, [named, general], unsure) == (general, "covered")
    assert F.cure_of(_REF, [named], unsure) == (named, "uncertain")
    assert F.cure_of(_REF, [["legge:2020-01-01;1", "art_1"]], only) == (["legge:2020-01-01;1", "art_1"], "not read")
    assert F.cure_of(_REF, [], only) == (None, None)


def test_a_clause_for_whatever_its_act_repealed_cures_without_naming_the_target(tmp_path):
    # "quando leggi, regolamenti, decreti ... fanno riferimento a disposizioni espressamente abrogate dagli
    # articoli contenuti nel presente capo, il riferimento si intende alle corrispondenti disposizioni del
    # presente testo unico": no act is named, so the extractor lists no clause; the act that repealed the
    # target tells which references the clause means
    tuel = "decreto.legislativo:2000-08-18;267"
    c = _cures(tmp_path, [], general=[{"repealed_by": tuel, "clause": [tuel, "art_275"], "covers": "all"}])
    old = dict(_REF, target="regio.decreto:1934-03-03;383", repealer=tuel)
    assert F.cure_of(old, [], c) == ([tuel, "art_275"], "covered")
    assert F.clause_reading(c, old, [tuel, "art_275"]) == "covered"
    assert F.cure_of(dict(old, repealer="decreto.legge:2008-06-25;112"), [], c) == (None, None)
    assert F.cure_of(dict(old, repealer=None), [], c) == (None, None)
    assert F.cure_of(_REF, [], c) == (None, None)
    # "disposizioni o istituti riprodotti nel presente codice": covered only if the code reproduces the provision
    code = "decreto.legislativo:2010-03-15;66"
    c = _cures(tmp_path, [], general=[{"repealed_by": code, "clause": [code, "art_2115"], "covers": "uncertain"}])
    assert F.cure_of(dict(old, repealer=code), [], c) == ([code, "art_2115"], "uncertain")
    assert F.tier_of("act-repealed", F.cure_of(dict(old, repealer=code), [], c)[0], None) == "cured"


def test_a_clause_is_asked_for_a_confirmed_absent_comma_too():
    # d.lgs. 344/2003 art. 2 c. 4 redirects the references to the income tax code under its old numbers, whether
    # today's article of that number is repealed or has no such comma (#38)
    clause = ["decreto.legislativo:2003-12-12;344", "art_2"]
    for res in ("comma-missing", "article-missing"):
        assert F.tier_of(res, clause, "confirmed") == "cured"
        assert F.tier_of(res, None, "confirmed") == "fault"
        for review in ("not read", "false positive", "uncertain"):
            assert F.tier_of(res, clause, review) == "unconfirmed"
    absent = dict(_REF, citing="decreto.legge:2002-09-24;209", target="decreto.del.presidente.della.repubblica:1986-12-22;917",
                  d=[61, 0, 0, 0], target_comma=[3, 1], detail="", repealer=None)
    assert F.cure_of(absent, [], F.load_cures()) == (clause, "uncertain")
    assert F.cure_of(dict(absent, citing="legge:2014-12-23;190"), [], F.load_cures()) == (None, "not covered")
    # d.l. 331/1993, art. 62 c. 22: comma 6 of article 48 was replaced in 1997, and the clause of 2003 speaks of the
    # provisions in force on 1 January 2004
    old = dict(absent, citing="decreto.legge:1993-08-30;331", article="Art. 62.", comma="22.", d=[48, 0, 0, 0], target_comma=[6, 1])
    assert F.cure_of(old, [], F.load_cures()) == (None, "not covered")
    # d.lgs. 471/1997, art. 8 c. 3-quater, a comma of 2015: the new numbers
    new = dict(absent, citing="decreto.legislativo:1997-12-18;471", article="Art. 8.", comma="3-quater.", d=[167, 0, 0, 0], target_comma=[8, 4])
    assert F.cure_of(new, [], F.load_cures()) == (None, "not covered")


def test_the_clause_on_articles_14_to_14_quinquies_covers_each_of_them():
    # d.lgs. 127/2016 art. 8 c. 1. The extractor lists it for article 14 alone, the first of the range (#38)
    clause = ["decreto.legislativo:2016-06-30;127", "art_8"]
    ref = dict(_REF, citing="decreto.legge:2007-10-01;159", target="legge:1990-08-07;241", d=[14, 3, 0, 0], target_comma=[9, 1],
               detail="", repealer=None)
    assert F.cure_of(ref, [], F.load_cures()) == (clause, "covered")
    assert F.cure_of(dict(ref, d=[15, 0, 0, 0]), [], F.load_cures())[0] != clause
    assert F.cure_of(dict(ref, citing="legge:2016-12-11;232"), [], F.load_cures())[0] != clause  # after it: the new text


def test_the_words_a_repeal_note_must_hold_are_a_list(tmp_path):
    # a remark written in that field was looked up letter by letter in the note of the repeal: it held for any
    # note and never for a reference that has none (#38)
    clause = {"target": _CPP, "clause": ["legge:2020-01-01;1", "art_1"], "covers": "all"}
    c = _cures(tmp_path, [dict(clause, note=["212"])])
    assert F.clause_reading(c, _REF, clause["clause"]) == "covered"
    assert F.clause_reading(c, dict(_REF, detail=""), clause["clause"]) == "not covered"
    with pytest.raises(ValueError, match="note"):
        _cures(tmp_path, [dict(clause, note="read as general")])
    with pytest.raises(ValueError, match="note"):
        _cures(tmp_path, [], general=[{"repealed_by": _CPP, "clause": clause["clause"], "covers": "all", "note": "read as general"}])


def _published(result_filter=None):
    path = os.path.join(RESULTS, "findings.csv")
    if not os.path.exists(path):
        pytest.skip("no published findings")
    with open(path, newline="") as f:
        return [dict(r, d=json.loads(r["d"]) if r["d"] else None,
                     target_comma=json.loads(r["target_comma"]) if r["target_comma"] else None)
                for r in csv.DictReader(f) if result_filter is None or r["result"] in result_filter]


def test_every_published_cure_follows_from_the_reading_of_its_clause():
    cures = F.load_cures()
    wrong, unread = [], []
    for r in _published(("act-repealed", "article-repealed", "comma-repealed", "article-missing", "comma-missing")):
        if r["tier"] == "cured":
            clause = json.loads(r["cured_by"])
            reading = F.clause_reading(cures, r, clause)
            if reading == "not read":
                unread.append(r["id"])
            elif reading == "not covered" or F.cure_of(r, [clause], cures)[0] != clause:
                wrong.append(r["id"])
        elif r["tier"] == "fault" and (r["cured_by"] or F.cure_of(r, [], cures)[0]):
            wrong.append(r["id"])  # a fault names no clause, and no clause the reading added covers it
    assert not unread, f"{len(unread)} published cures rest on a clause nobody read, e.g. {unread[:5]}"
    assert not wrong, f"{len(wrong)} published tiers do not follow from data/state-cures.json, e.g. {wrong[:5]}"


def test_a_clause_for_what_its_act_repeals_leaves_the_later_repeals_out():
    """D.lgs. 101/2018, art. 22, c. 6: "i rinvii alle disposizioni del codice in materia di protezione dei dati personali [...]
    abrogate dal presente decreto". Art. 2-quinquiesdecies of the code came in with that decree and d.l. 139/2021 repealed it."""
    cures, code, decree = F.load_cures(), "decreto.legislativo:2003-06-30;196", "decreto.legislativo:2018-08-10;101"
    row = {"citing": "decreto.legge:2020-04-30;28", "article": "Art. 6", "comma": "2.", "target": code, "detail": ""}
    clause = [decree, "art_22"]
    assert F.clause_reading(cures, dict(row, d=[13, 0], repealer=decree), clause) == "covered"
    assert F.clause_reading(cures, dict(row, d=[2, 15], repealer="decreto.legge:2021-10-08;139"), clause) == "not covered"


@pytest.mark.parametrize("target, d, repealer, citing, clause, covers", [
    # "I riferimenti contenuti nel testo unico [...] n. 43, al regolamento CEE n. 542/69": the act holds the references
    ("decreto.del.presidente.della.repubblica:1973-01-23;43", None, "decreto.legislativo:2024-09-26;141", "legge:1990-12-29;428",
     ["legge:1985-03-07;77", "art_3"], False),
    # "Quando leggi [...] fanno riferimento a disposizioni contenute in articoli del testo unico [...] n. 43"
    ("decreto.del.presidente.della.repubblica:1973-01-23;43", [282, 0], "decreto.legislativo:2024-09-26;141", "legge:1990-12-29;428",
     ["decreto.legislativo:2024-09-26;141", "art_7"], True),
    # "Ove nel decreto [...] n. 378, si faccia riferimento all'articolo 25 del decreto-legge [...] n. 66, [...] od all'articolo 21 del
    # decreto-legge [...] n. 8": that decree only, and those articles only; c. 2 for art. 12-bis of d.l. 6/1991
    ("decreto.legge:1989-03-02;66", [25, 0], "decreto.legislativo:1995-02-25;77", "decreto.del.presidente.della.repubblica:1993-08-24;378",
     ["decreto.legislativo:1995-02-25;77", "art_120"], True),
    ("decreto.legge:1989-03-02;66", [23, 0], "decreto.legislativo:1995-02-25;77", "decreto.del.presidente.della.repubblica:1993-08-24;378",
     ["decreto.legislativo:1995-02-25;77", "art_120"], False),
    ("decreto.legge:1993-01-18;8", [21, 0], "decreto.legislativo:1995-02-25;77", "decreto.del.presidente.della.repubblica:1993-08-24;378",
     ["decreto.legislativo:1995-02-25;77", "art_120"], True),
    ("decreto.legge:1993-01-18;8", [21, 0], "decreto.legislativo:1995-02-25;77", "legge:1994-12-23;724",
     ["decreto.legislativo:1995-02-25;77", "art_120"], False),
    ("decreto.legge:1991-01-12;6", [12, 2], "decreto.legislativo:1995-02-25;77", "decreto.del.presidente.della.repubblica:1993-08-24;378",
     ["decreto.legislativo:1995-02-25;77", "art_120"], True),
    # "all'articolo 42 del decreto legislativo [...] n. 51, il riferimento all'articolo 165 del codice [...] si intende effettuato
    # all'articolo 166, comma 7": of the references of that decree the clause names, the only one to a repealed article
    ("decreto.legislativo:2003-06-30;196", [165, 0], "decreto.legislativo:2018-08-10;101", "decreto.legislativo:2018-05-18;51",
     ["decreto.legislativo:2018-08-10;101", "art_23"], True),
    ("decreto.legislativo:2003-06-30;196", [165, 0], "decreto.legislativo:2018-08-10;101", "legge:2010-08-13;136",
     ["decreto.legislativo:2018-08-10;101", "art_23"], False),
    ("decreto.legislativo:2003-06-30;196", [53, 0], "decreto.legislativo:2018-08-10;101", "decreto.legislativo:2018-05-18;51",
     ["decreto.legislativo:2018-08-10;101", "art_23"], False),
    # "Le disposizioni dell'articolo 17 [...] come sostituite da quelle contenute nell'articolo 5 del nuovo testo del decreto stesso":
    # the reference itself says which article took the place of the one it cites
    ("decreto.legge:1982-12-30;953", [17, 0], "legge:1983-02-28;53", "decreto.legge:1987-11-20;474",
     ["decreto.legge:1987-11-20;474", "art_8"], True),
    ("decreto.legge:1982-12-30;953", [6, 0], "legge:1983-02-28;53", "decreto.legge:1983-12-29;746",
     ["decreto.legge:1987-11-20;474", "art_8"], False),
])
def test_the_clauses_read_for_the_acts_repealed_in_other_words(target, d, repealer, citing, clause, covers):
    row = {"citing": citing, "article": "Art. 1", "comma": "", "target": target, "detail": "", "d": d, "repealer": repealer}
    assert F.clause_reading(F.load_cures(), row, clause) == ("covered" if covers else "not covered")


# --- text checks: what is layout, a list, or old words, not the drafter's slip ---

def _rep(t, w):
    i = t.index(w + " " + w)
    return {"w1": w, "w2": w, "sep": " ", "span": [i, i + 2 * len(w) + 1]}


def test_a_repeated_column_heading_is_a_table():
    t = "come risulta dal dettaglio che segue:\nConto Conto Conto\ndella competenza dei residui della cassa\n(in lire)"
    r = _rep(t, "Conto")
    assert T.tabular(t, *r["span"]) or T.listed(t, r)


def test_a_slip_in_a_sentence_is_kept():
    t = "il Ministero della difesa individua individua beni del demanio militare o a qualunque titolo in uso"
    r = _rep(t, "individua")
    assert not T.tabular(t, *r["span"]) and not T.listed(t, r)


def test_lists_and_acronyms_are_not_slips():
    t = "gli altri invertebrati invertebrati acquatici acquatici utilizzati devono essere"
    assert T.listed(t, _rep(t, "invertebrati"))
    t = "Lagopus lagopus lagopus, scoticus et hibernicus"
    i = t.index("lagopus lagopus")
    assert T.listed(t, {"w1": "lagopus", "w2": "lagopus", "sep": " ", "span": [i, i + 15]})
    t = "in seguito all'iscrizione della SE se: il numero"
    i = t.index("SE se")
    assert T.listed(t, {"w1": "SE", "w2": "se", "sep": " ", "span": [i, i + 5]})


def _slips(raw):
    return [r["w1"] for r in T.repeated_groups(T.strip_brackets(raw), raw)[0]]


def test_a_group_of_words_written_twice_in_a_sentence_is_a_slip():
    # D.Lgs. 82/2005, art. 1, comma 1
    assert _slips("creata su un su un dispositivo per la creazione di una firma elettronica qualificata") == ["su un"]
    # L. 232/1990, and a comma that opens with the slip
    assert _slips("Gli uffici alle cui dipendenze, in linea diretta, l'ufficio l'ufficio di appartenenza operi.") == [
        "l'ufficio"]
    assert _slips("Ai fini ai fini della presente legge si intende per strada l'area ad uso pubblico.") == ["Ai fini"]


def test_the_brackets_of_an_amendment_are_not_the_columns_of_a_table():
    # D.Lgs. 82/2005, art. 1, comma 1, lettera s): the blanks left by "((" and "))" are no column gap
    raw = "firma digitale: un particolare tipo di firma qualificata basata su un su un sistema di chiavi crittografiche, " \
          "che consente al titolare ((di firma elettronica)) tramite la chiave privata"
    t = T.strip_brackets(raw)
    assert _slips(raw) == ["su un"]
    s = t.index("su un su un")
    assert not T.tabular(raw, s, s + 11)


def test_words_around_the_old_words_of_an_amendment_do_not_meet():
    # D.Lgs. 114/2019, art. 58: the old words between the two are blanked, not absent
    raw = "al comma 1, lettera d), dopo le parole \"entro il 31 marzo\" le parole \"del Ministro\" sono soppresse e il resto"
    t = T.blank_old_words(raw)
    assert "le parole                     le parole" in t
    assert T.repeated_groups(t, raw) == ([], [])


def test_the_text_after_an_update_note_is_not_the_laws():
    # D.Lgs. 66/2010: "---- AGGIORNAMENTO (31) Il D.Lgs. ... ha disposto (con l'art. 2) che che la nota ..."
    raw = "La nota della tabella e' sostituita. ---- AGGIORNAMENTO (31) Il D.Lgs. 173/2019 ha disposto che che la nota a)"
    t = T.own_words(raw)
    assert t == "La nota della tabella e' sostituita. "
    assert T.own_words("Tabella\n------\nTotale") == "Tabella\n------\nTotale"


def test_people_put_in_a_post_by_a_date_are_a_class_and_not_a_deadline():
    # D.L. 415/1989, art. 10
    t = "contributi per il personale assunto ed immesso, in applicazione del medesimo articolo 12, nei ruoli speciali ad " \
        "esaurimento entro il 31 dicembre 1988, sono corrisposti"
    assert T.done_by(t, t.index("31 dicembre"))
    t = "gli idonei sono immessi in ruolo entro il 31 dicembre 1988"
    assert not T.done_by(t, t.index("31 dicembre"))


def test_a_group_repeated_by_the_layout_is_not_a_slip():
    # two columns of signatures under a treaty, read across
    t = "in lingua italiana e araba, i due testi facenti egualmente fede.\nper il Governo della per il Governo della " \
        "Repubblica italiana Repubblica Algerina democratica e popolare"
    assert _slips(t) == []
    # a table run into one line: another word or group is written twice next to it
    t = "le emissioni di gas a effetto serra a decorrere dalla notifica dalla notifica della direttiva della direttiva " \
        "per ogni motore della categoria"
    assert _slips(t) == []
    # names, one after the other
    assert _slips("con il concerto del Ministero dell'industria Ministero dell'industria e degli altri enti interessati") == []
    # a pair that ends its line in a sentence that goes on: the line is a row
    assert _slips("Lo studente non puo' sostenere, se non ha superato l'esame di l'esame di\nDiritto commerciale") == []
    # ... but not where the break is the one Normattiva puts before an amended passage
    assert _slips("Entro il termine il Ministero adotta il manuale operativo di cui di cui\n((all'articolo 2, comma 1)), e lo "
                  "pubblica") == ["di cui"]
    # the words an amendment replaces, and a slip the text itself corrects
    assert _slips("e' errata la dizione di cui di cui al comma 1 della medesima legge, che va letta altrimenti") == []


def test_the_cells_of_a_table_and_a_longer_name_are_not_a_group_written_twice():
    # L. 281/1963, D.L. 283/1981: a cell that opens with a capital after a word that carries meaning
    assert _slips("Proteina grezza Sostanze grasse grezze Ceneri grezze Ceneri insolubili in acido, se superiori al 3") == []
    assert _slips("Collaboratore capo settore tecnico Vice dirigente tecnico Vice dirigente amministrativo e contabile") == []
    # ... but not after a preposition or an article
    assert _slips("decreto col quale, sulla proposta del Capo del Capo del Governo, e' approvato lo statuto") == ["del Capo"]
    assert _slips("autorizzata una delegazione d'un Membro d'un Membro dell'Unione a partecipare ai lavori") == ["d'un Membro"]
    assert _slips("intestati alla ditta Lubrano Raffaele fu Francesco fu Francesco, in comune di Genzano") == ["fu Francesco"]
    # D. 403/1992: the table says which columns it has
    assert _slips("per i servizi svolti Personale fuori dell'ufficio fuori dell'ufficio adibito al servizio (colonna 1) "
                  "(colonna 2)") == []
    # d.P.R. 952/1973: Marina di Massa, in the province of Massa Carrara; L. 97/2011: two signatures side by side
    assert _slips("con sede nella localita' Partaccia di Marina di Massa di Massa Carrara, e' eretta in ente morale") == []
    assert _slips("Per il Consiglio dei Ministri, per il Governo della Repubblica della Repubblica Italiana di Albania") == []
    assert _slips("terreni nel comune di Venosa di Venosa (provincia di Potenza), per una superficie di ettari 3") == ["di Venosa"]


def test_a_list_that_grows_and_a_verb_after_its_relative_clause_are_counted_apart():
    t = "un laureato in scienze biologiche o in chimica o in chimica industriale iscritto al relativo albo professionale"
    slips, lists = T.repeated_groups(t, t)
    assert slips == [] and [r["w1"] for r in lists] == ["o in chimica"]
    # L. 87/2006, art. 21: "every State that becomes a Party ... becomes a Party ... as amended"
    t = "ogni Stato che diviene parte del presente Protocollo diviene parte del presente Protocollo come modificato"
    slips, lists = T.repeated_groups(t, t)
    assert slips == [] and [r["w1"] for r in lists] == ["diviene parte del presente Protocollo"]


def test_a_list_that_does_not_grow_is_a_slip():
    # D.L. 243/2016, D.Lgs. 545/1992, D.Lgs. 165/2001: the second time the words end there, as the first
    for t, w in (("su proposta del Ministro per il Sud e la coesione territoriale e la coesione territoriale, di concerto con", "e la coesione territoriale"),
                 ("le corti di giustizia tributaria di primo e secondo grado ((di primo e secondo grado)), in possesso", "di primo e secondo grado"),
                 ("delle Forze armate nonche' del Corpo nazionale dei vigili del fuoco nonche' del Corpo nazionale dei vigili del fuoco", "nonche' del Corpo nazionale dei vigili del fuoco")):
        slips, lists = T.repeated_groups(T.strip_brackets(t), t)
        assert [r["w1"] for r in slips] == [w] and lists == [], t
    # "sia" is a verb here (d.P.R. 1400/1960)
    t = "per gli impiegati di prima e seconda categoria sia stato sia stato espressamente pattuito il diritto dell'azienda"
    slips, lists = T.repeated_groups(t, t)
    assert [r["w1"] for r in slips] == ["sia stato"] and lists == []
    t = "si applicano sia fra i terzi sia fra i terzi e i fornitori del servizio universale"
    slips, lists = T.repeated_groups(t, t)
    assert slips == [] and [r["w1"] for r in lists] == ["sia fra i terzi"]


def test_the_state_and_its_budget_are_two_things():
    # L. 389/2000, art. 2: the office "Ragioneria generale dello Stato", then "dello stato di previsione" (the budget)
    t = "nel centro di responsabilita' \"Ragioneria generale dello Stato dello stato di previsione del Ministero dell'economia"
    assert T.repeated_groups(t, t) == ([], [])
    t = "nel bilancio dello stato dello stato e delle aziende autonome per l'anno finanziario"
    assert [r["w1"] for r in T.repeated_groups(t, t)[0]] == ["dello stato"]


def test_a_date_across_cells_or_split_digits_is_layout():
    t = "0\n\n\naprile 45 0 5"
    assert T.tabular(t, 0, t.index("aprile") + 6)
    t = "una riga di testo lungo abbastanza per non sembrare una cella: 31 aprile 1990, n. 5."
    s = t.index("31")
    assert not T.tabular(t, s, s + 15)


def test_a_date_that_says_when_something_was_done_is_not_a_deadline():
    for t in ["L'estinzione e' effettuata sulla base delle richieste presentate entro il 20 settembre 1993 agli uffici.",
              "Per i mutui concessi entro il 31 dicembre 1977, il termine e' prorogato.",
              "in deroga gia' concessa dalla regione, entro il 30 settembre 1988, secondo le norme",
              "e' concessa alle imprese che si sono costituite entro il 10 giugno 1988.",
              "purche' entro il 5 settembre 1926 siansi iscritti alla Cassa di previdenza",
              "ai soggetti che entro il 31 dicembre 1999 abbiano presentato la domanda"]:
        m = re.search(r"\d+ (?:settembre|dicembre|giugno)", t)
        assert T.done_by(t, m.start()), t
    for t in ["Il consiglio dell'ente delibera, entro il 30 settembre 1987, per",
              "Gli atti sono trasmessi dalle regioni interessate entro il 31 dicembre 1999.",
              "Le domande devono essere presentate entro il 31 dicembre 1999.",
              "in modo che entro il 30 settembre 2001 sia emanato il decreto",
              "entro il 31 dicembre 2001 ha luogo la verifica"]:
        m = re.search(r"\d+ (?:settembre|dicembre)", t)
        assert not T.done_by(t, m.start()), t


def test_old_words_an_amendment_removes_are_not_its_text():
    t = 'all\'articolo 2, le parole: "Tali dati sono comunicati entro il 31 dicembre 2007." sono soppresse.'
    e = t.index("2007") + 4
    assert T._OLD_END.match(t, e)


def test_an_annexed_treaty_keeps_its_own_dates():
    act = {"title": "Ratifica ed esecuzione dell'Accordo tra l'Italia e la Francia", "parts": [{"name": ""}, {"name": "Allegato"}]}
    assert T.foreign(act, 1) and not T.foreign(act, 0)
    act = {"title": "Statizzazione di istituti musicali pareggiati.", "parts": [{"name": ""}, {"name": "Convenzione Liceo musicale"}]}
    assert T.foreign(act, 1)
    act = {"title": "Testo unico in materia di versamenti e di riscossione.", "parts": [{"name": ""}, {"name": "Allegato"}]}
    assert not T.foreign(act, 1)


# --- references: what a missing article is not ---

def _after(t, word):
    return t.index(word) + len(word)


def test_an_article_belongs_to_an_act_after_it_only_through_of():
    t = "dell'art. 30, comma 2, nonche' alla legge 7 agosto 1990, n. 253"
    assert R._NOT_OF.match(t, t.index(" alla legge"))
    t = "dall'articolo 193-bis e dal decreto legislativo 8 novembre 2021, n. 197"
    assert R._NOT_OF.match(t, t.index(" dal decreto"))
    t = "dell'articolo 5 del decreto legislativo 8 novembre 2021, n. 197"
    assert not R._NOT_OF.match(t, t.index(" del decreto"))
    t = "dell'articolo 5 dell'allegato"
    assert not R._NOT_OF.match(t, t.index(" dell'allegato"))


def test_a_bare_number_followed_by_another_text_is_that_texts():
    for t, w, other in [("a norma dell'art. 49 delle vigenti istruzioni di contabilita'", "art. 49", True),
                        ("ai sensi degli articoli 9; 11; 13; comma 1, lettera b); 16, del decreto, sono", "articoli 9", True),
                        ("al capitolo 121 ed art. 13 dell'esercizio 1956-57", "art. 13", True),
                        ("di cui all'articolo 5, comma 2, del presente decreto", "articolo 5", False),
                        ("di cui all'articolo 5, comma 2, dello stesso decreto", "articolo 5", False)]:
        g = R.after_list(t, _after(t, w), R._LISTED_GEN, R._GEN_AFTER)
        assert bool(g and not R._OWN.match(g.group(1))) == other, t


def test_quoted_and_inserted_articles_are_not_citations():
    t = "Dopo l'art. 12 del decreto ministeriale n. 339, e' introdotto il seguente art. 12-bis: "
    assert R._NEW_ART.search(t, 0, t.index("art. 12-bis"))
    t = "Il testo dell'art. 72 e' il seguente: \"Affidamento"
    assert R._SHOWN.match(t, _after(t, "art. 72"))
    t = "nell'ultimo comma dello stesso articolo 15 e della legge 31 dicembre 1962, n. 1845"
    assert R._SAME_ART.search(t, 0, t.index("articolo 15"))
    t = "c) l'articolo 30, come sostituito dall'articolo 1, comma 3, lettera i)"
    assert R._AMENDED.match(t, _after(t, "articolo 30"))
    t = "l'articolo 146-bis del codice della navigazione, introdotto dall'articolo 21 della presente legge"
    assert R._INTRODUCED.match(t, _after(t, "articolo 146-bis"))
    t = "l'articolo 146 del codice della navigazione e' abrogato"
    assert not R._INTRODUCED.match(t, _after(t, "articolo 146"))


def test_merged_commi_split_outside_replacement_text():
    import parse as P
    split = lambda n, t: [c["n"] for c in P.split_merged([{"n": n, "e": "x", "t": t, "r": []}])]
    # the replacement text keeps its own numbers, the next comma of the amending act is split off
    assert split("3-bis.", "e' sostituito dal seguente: \"Art. 4. - 1. Uno.\n2. Due.\n3. Tre.\".\n3-ter. Altro.") == ["3-bis.", "3-ter."]
    assert split("1.", "L'articolo 2 e' sostituito dal seguente: \"Art. 2. - 1. Uno.\n2. Due.\n3. Tre.") == ["1."]
    # Normattiva dropped the closing quote (D.L. 262/2006, art. 2, comma 89): "90." is not the replacement's
    assert split("89.", "a) il comma 5 e' sostituito dal seguente:\n\"5. Il concessionario comunica.\n"
                        "b) i commi 1 e 6 sono abrogati.\n90. Dall'attuazione non derivano oneri.") == ["89.", "90."]
    # the next comma after an update marker, on the same line (disp. att. c.p.p., art. 132-bis)
    assert split("1.", "f-bis) ai delitti del codice penale. (77) 2. I dirigenti adottano i provvedimenti.") == ["1.", "2."]


def test_comma_1_run_into_comma_01_is_split_off():
    import parse as P
    split = lambda n, t: [(c["n"], c["t"]) for c in P.split_merged([{"n": n, "e": "x", "t": t, "r": []}])]
    # d.l. 162/2019 art. 34-bis, d.l. 77/2021 art. 66 ("1." inside "02.")
    assert split("01.", "Il termine e' prorogato.\n1. Il comma 2 e' abrogato.\n2. Altro.") == [
        ("01.", "Il termine e' prorogato."), ("1.", "Il comma 2 e' abrogato."), ("2.", "Altro.")]
    assert split("02.", "Testo.\n((1. Altro testo.))") == [("02.", "Testo."), ("1.", "Altro testo.))")]
    assert split("0.1.", "Testo.\n1. Altro.") == [("0.1.", "Testo."), ("1.", "Altro.")]
    assert split("", "01. Testo.\n02. Altro.\n1. Terzo.") == [("01.", "Testo."), ("02.", "Altro."), ("1.", "Terzo.")]
    # a comma 02 before comma 2, and the numbers of a quoted text, which stay in their comma
    assert [n for n, _ in split("1.", "Testo.\n02. Altro.\n2. Terzo.\n3. Quarto.")] == ["1.", "02.", "2.", "3."]
    assert [n for n, _ in split("01.", "E' sostituito dal seguente: \"Art. 2. - 1. Uno.\n2. Due.\".\n1. Altro.")] == [
        "01.", "1."]
    assert [n for n, _ in split("2.", "Testo:\n01. voce;\n1. altra voce.")] == ["2."]


def test_the_gazettes_notes_are_not_text():
    import parse as P
    out = P.split_notes([{"n": "3.", "e": "", "t": "Il decreto entra in vigore.\nAVVERTENZA:\nIl testo delle note "
                                                    "qui pubblicato e' stato redatto ai sensi dell'art. 10 ...", "r": []},
                         {"n": "", "e": "", "t": "Note all'art. 1: legge 5 agosto 1978, n. 468.", "r": []}])
    assert [(c["t"][:12], bool(c.get("note"))) for c in out] == [
        ("Il decreto e", False), ("AVVERTENZA:\n", True), ("Note all'art", True)]


def _own(texts, numbers=None):
    """What the commi of an article say outside quotation marks, with # for the words in them. The commi are 1., 2. ... if not told."""
    texts, out = [R.clean(t) for t in texts], []
    for t, quoted, carried in zip(texts, *R.quotations(texts, numbers or ["%d." % (i + 1) for i in range(len(texts))])):
        out.append(re.sub("\0+", "#", "".join("\0" if any(a <= i < b for a, b in quoted + carried) else ch for i, ch in enumerate(t))))
    return out


def test_items_under_a_lead_in_and_quoted_replacements_are_not_rules():
    commi = [{"n": "1."}, {"n": ""}, {"n": ""}, {"n": "2."}]
    texts = ["Sono abrogati:", "a) l'articolo 5 della legge 3 marzo 1980, n. 50;",
             "b) la legge 7 aprile 1981, n. 60.", "Le spese sono a carico dello Stato."]
    assert R.list_leads(commi, texts) == [None, "list under a repealing lead-in", "list under a repealing lead-in", None]
    texts[0] = "All'articolo 3 della legge n. 50 sono apportate le seguenti modificazioni:"
    assert R.list_leads(commi, texts)[1] == "list under an amending lead-in"
    texts = ["L'articolo 9 e' sostituito dal seguente: \"Art. 9. - 1. Il fondo e' ripartito.",
             "2. Si applica l'articolo 3, comma 7.", "3. Il decreto e' adottato entro sei mesi.\".",
             "Le spese sono a carico dello Stato."]
    assert _own(texts, ["1.", "", "", "2."]) == ["L'articolo 9 e' sostituito dal seguente: #", "#", "#.", texts[3]]
    assert _own(["L'articolo 9 e' sostituito dal seguente: \"Art. 9. - 1. Il fondo.\".", "2. Altro."])[1] == "2. Altro."
    t = "le parole \"((articolo 21))\" sono sostituite"
    assert R.inserted("al comma 1 ((dopo l'articolo 4 della legge n. 50", 20) and not R.inserted(t, 3)


def test_a_quotation_that_closes_where_its_comma_ends_is_closed():
    # l.r. Lazio 2/2003, art. 38, and d.l. 96/2025, art. 5: all the commi after it were read as quoted
    lead, rule = "Dopo l’articolo 40 della l.r. 53/1998 è inserito il seguente:\n", "I termini di cui all’articolo 8, comma 2, lettera a)"
    assert _own([lead + '"omissis"', rule]) == [lead + "#", rule]
    lead = "per l'organizzazione e lo svolgimento dei XIV Giochi paralimpici invernali "
    assert _own([lead + "«Milano - Cortina 2026»", rule], ["", "1."]) == [lead + "#", rule]


def test_a_quotation_goes_on_after_the_quotations_in_it():
    # l. 146/1994, art. 44: commi 4 and 5 of the new article 14 were read as the law's own
    lead = "L'articolo 14 della legge 4 luglio 1967, n. 580, e' sostituito dal seguente:\n"
    assert _own([lead + '"ART. 14. - 1. E\' denominato "pane" il prodotto ottenuto dalla cottura di una pasta.',
                 'Il prodotto di cui al comma 1 reca la denominazione "pane" completata dalla menzione "parzialmente cotto" o altra.',
                 'Nel caso di prodotto surgelato, l\'etichetta riporta la menzione "surgelato".',
                 "Il pane e' messo in vendita in comparti separati.",
                 "Si applicano le norme stabilite dall'articolo 17 del decreto legislativo 27 gennaio 1992, n. 109\"."]) == [
        lead + "#", "#", "#", "#", "#."]
    # l. 296/2006, art. 1 c. 238: one comma
    t = ('Il comma 59 e\' sostituito dal seguente: "59. Per gli autoveicoli immatricolati come "euro 0" o "euro 1" e\' autorizzata la spesa '
         'di 50 milioni". Resta fermo quanto previsto dall\'articolo 1.')
    assert _own([t]) == ["Il comma 59 e' sostituito dal seguente: #. Resta fermo quanto previsto dall'articolo 1."]


def test_a_quotation_whose_closing_mark_is_lost_ends_before_a_comma_that_cannot_be_in_it():
    # d.l. 262/2006, art. 2: comma 90 does not follow the 5 in the quotation
    lead, rule = "il comma 5 e' sostituito dal seguente:\n", "Dall'attuazione dei commi da 82 a 89 non devono derivare nuovi oneri."
    texts = [lead + '"5. Il concessionario comunica al concedente le variazioni.\nb) i commi 1, 2 e 6 sono abrogati.', rule]
    assert _own(texts, ["89.", "90."]) == [lead + "#", rule]
    assert _own(texts, ["89.", "6."]) == _own(texts, ["89.", "5-bis."]) == [lead + "#", "#"]
    # l. 296/2006, art. 1: the mark that closes comma 314 stands by itself
    lead, rule = "il comma 2 e' sostituito dal seguente:\n", "All'articolo 10-ter della legge 23 marzo 1983, n. 77, sono apportate modificazioni."
    assert _own([lead + "\"2. La lettera e-bis) e' sostituita dalla seguente:\n'e-bis) i contributi versati ai fondi' \".", rule],
                ["314.", "315."]) == [lead + "#.", rule]
    # d.l. 133/2014, art. 40, and d.l. 331/1993, art. 36: no comma in the quotation has a number, and the next is the act's own
    texts = ['le parole "«((, ripartiti)) tra le Regioni" sono ((soppresse))', "il limite di cui all'articolo 3, comma 17, e' incrementato."]
    assert _own(texts, ["3.", "4."]) == ["le parole # sono   soppresse  ", texts[1]]
    lead, rule = "i numeri 24) e 25) sono sostituiti dai seguenti:\n", "Nella tabella A, parte seconda, e' aggiunto il seguente numero."
    assert _own([lead + '"24) beni, escluse le materie prime;\n25) case', rule], ["2.", "2-bis."]) == [lead + "#", rule]


def test_a_quotation_that_never_closes_holds_the_commi_that_can_be_in_it():
    # d.m. 174/2008, art. 2: the article is one comma, and article 9-bis of the other decree is not closed
    lead = "L'articolo 9-bis e' sostituito dal seguente:\n"
    assert _own([lead + "«1. I materiali ed oggetti di cui all'articolo 9 non devono cedere i loro costituenti.",
                 "Il limite di cui al comma 1 e' pari a 10 mg.", "I limiti di cui al comma 2 si applicano anche alle sostanze."]) == [
        lead + "#", "#", "#"]
    # d.P.R. 385/1970, art. 1: a mark lost among others in the same comma
    t = ("il \"Piccolo ospedale civico Domenico Filomusi di Tocco Casauria, e' stato classificato \"Infermeria\", ai sensi del regio decreto 30 "
         "settembre 1938, n. 1631;\nVisto l'articolo 5")
    assert _own([t, "Altro."], ["", ""]) == ["il #, ai sensi del regio decreto 30 settembre 1938, n. 1631;\nVisto l'articolo 5", "Altro."]


def test_a_mark_with_a_space_on_both_sides_opens_or_closes():
    # l.r. Lazio 77/1979, art. 3: the name of a budget chapter
    texts = ["capitolo n. 317560 \" Contributi in capitale, della legge 2 maggio 1976, n. 183 \" L. 650.000.000.",
             "Al suindicato capitolo sara' attribuita una dotazione di L. 325.000.000;"]
    assert _own(texts, ["", ""]) == ["capitolo n. 317560 # L. 650.000.000.", texts[1]]
    # reg. Umbria 4/2022, art. 2, and d.l. 515/1994, art. 2
    t = ('le parole: "e la comunicazione di cui all\'articolo 6 " sono sostitute dalle seguenti: ", la comunicazione di cui all\'articolo 6 e '
         'la dichiarazione". ", la comunicazione di cui all\'articolo 6 e la dichiarazione".')
    assert _own([t]) == ["le parole: # sono sostitute dalle seguenti: #. #."]
    t = 'e\' cosi sostituito:\n" 14. Gli enti locali applicano le disposizioni di cui ai commi da 47 a 52.".'
    assert _own([t]) == ["e' cosi sostituito:\n#."]
    # d.l. 96/1995, art. 3 c. 3: other blanks between the colon and the mark
    t = 'dopo il comma 2 sono inseriti i seguenti:   \n" 2-bis. Il diritto di prelazione non puo\' essere esercitato nei casi di cui al comma 1.".'
    assert _own([t]) == ["dopo il comma 2 sono inseriti i seguenti:   \n#."]


def test_ditto_marks_are_not_quotation_marks():
    # l. 416/1991, art. 13, and l. 409/1989, art. 13
    texts = ["e' fissato come segue:\na) militari specializzati:\n1) Esercito . . . . . n. 21.000 2) Marina . . . . . \" 3.000 3) Aeronautica "
             ". . . . . \" 34.311", "Il numero massimo di cui all'articolo 15 e' stabilito come segue:\na) Esercito n. 110\nb) Marina \" 150."]
    assert _own(texts) == texts
    # l.r. Lazio 12/2007, a table: with no other mark after it in its paragraph, 441 paragraphs were read as quoted
    texts = ['FORMAZIONE DELL\'OBBLIGO FORMATIVO (L.R. 23/92, ART. 25, COMMA ", LETT. D)', "INTERVENTI DI CUI ALL'ARTICOLO 5 DELLA L.R. 6/1992"]
    assert _own(texts, ["", ""]) == texts


def test_a_mark_opens_or_closes_by_its_place_and_not_by_its_kind():
    # l.r. Sardegna 3/2008, for l.r. 20/2005, and l.r. 44/1977, art. 3
    t = ("le parole “provinciale di cui all’articolo 8\" sono sostituite dalle seguenti: ”regionale di cui all’articolo 11\";\nc) nel comma 1 "
         "dell’articolo 35")
    assert _own([t]) == ["le parole # sono sostituite dalle seguenti: #;\nc) nel comma 1 dell’articolo 35"]
    t = "a favore del capitolo 11170 “Fondo a disposizione del Presidente“.\nLa presente legge sarà pubblicata nel Bollettino Ufficiale."
    assert _own([t]) == ["a favore del capitolo 11170 #.\nLa presente legge sarà pubblicata nel Bollettino Ufficiale."]
    # l. 296/2006, art. 1 c. 1293: after an apostrophe, inside a quotation
    lead = "L'articolo 1, comma 556, e' sostituito dal seguente:\n"
    t = lead + ("\"556. E' istituito l'\"Osservatorio per il disagio giovanile legato alle dipendenze\". Con decreto del Ministro ne e' "
                "disciplinata la composizione, ai sensi dell'articolo 5\".")
    assert _own([t]) == [lead + "#."]
    # l.r. Toscana 43/2006, art. 1: with no space before it
    t = 'Modifiche alla legge regionale 17 marzo 2000, n. 26"Riordino della legislazione regionale in materia di personale").'
    assert _own([t]) == ["Modifiche alla legge regionale 17 marzo 2000, n. 26#)."]


def test_a_quotation_may_close_with_another_kind_of_mark():
    # l.r. Lazio 14/2021, art. 3 c. 5
    texts = ['della missione 05 “Tutela e valorizzazione, titolo 1 “Spese correnti", della voce di spesa denominata; "Spese relative '
             'all’Associazione musicale AULOS", la cui autorizzazione è prevista dall’articolo 22, comma 86.', "I commi 84, 85 e 86 sono abrogati."]
    assert _own(texts, ["5.", "6."]) == [
        "della missione 05 #, della voce di spesa denominata; #, la cui autorizzazione è prevista dall’articolo 22, comma 86.", texts[1]]


def test_the_number_of_a_quoted_article_is_not_a_comma_of_the_act():
    # l.r. Friuli-Venezia Giulia 34/1997, art. 67: "Art. 2." is broken after its first word
    lead, rule = "L'articolo 2 della legge regionale 13 maggio 1988, n. 29, e' sostituito dal seguente:\n", "All'articolo 5 le parole sono soppresse."
    assert _own([lead + '"Art.', "Funzioni paesaggistiche del Comitato\n1. Le funzioni sono esercitate dal Comitato.",
                 'La sezione prima e\' integrata dal Sindaco del Comune.".\n2. All\'articolo 3 e\' aggiunto un comma.', rule],
                ["1.", "2.", "2.", "3."]) == [lead + "#", "#", "#.\n2. All'articolo 3 e' aggiunto un comma.", rule]
    # l. 229/2003, art. 22: the number after the heading, and those of the commi after it
    lead = "L'articolo 35 della legge 24 novembre 2000, n. 340, e' sostituito dal seguente:\n"
    assert _own([lead + '"ART. 35. (Controversie in materia di masi chiusi). 1. In tutte le controversie si osservano le norme.',
                 "Chi intende proporre una domanda esperisce il tentativo di conciliazione.", 'Gli atti sono esenti dal contributo unificato".',
                 "All'onere derivante dall'articolo 35 si provvede con lo stanziamento."], ["1.", "2.", "3.", "2."]) == [
        lead + "#", "#", "#.", "All'onere derivante dall'articolo 35 si provvede con lo stanziamento."]


@pytest.mark.parametrize("t, amending", [
    ("Al regolamento approvato con regio decreto 10 febbraio 1927, n. 443, sono apportate le modifiche di cui agli articoli seguenti.", True),
    ("Alla legge 28 agosto 1942, n. 1799, sono apportate le modificazioni indicate negli articoli seguenti.", True),
    ("Alla legge 10 maggio 1990, n. 42, sono apportate le modifiche previste ai commi 2, 2 bis e 3.", True),
    ("Alla legge 17 agosto 1984, n. 41 , sono apportate le modifiche e le integrazioni di cui all'allegato alla presente legge.", True),
    ("Al decreto 4 ottobre 1947, n. 1182, sono apportate le modificazioni di qui ai successivi articoli della presente legge.", True),
    ("alla scheda di Stato, prevista dal decreto 10 marzo 1946, n. 74, siano apportate le modificazioni eventualmente necessarie.", False),
])
def test_a_comma_that_says_where_its_amendments_are_amends(t, amending):
    assert bool(R._NOVELLA2.search(t)) == amending


def test_a_reference_after_a_closed_quotation_is_judged(tmp_path, monkeypatch):
    # with the code of 1930 for the act that is repealed
    refs, _ = _written(tmp_path, monkeypatch, ['Dopo l\'articolo 40 e\' inserito il seguente:\n"omissis"', "Resta fermo il [cpp|codice di "
                                               "procedura penale]; si applica l'articolo 9."], "1980-05-05")
    assert (2, "cpp30", None, None, "tag-act", "act-repealed") in refs


def test_saving_clauses_around_a_lapsed_decree_are_deliberate():
    ctx = R.Ctx({"key": "legge:1985-03-14;101"}, 0, {}, set())

    def why(t, w, tail):
        at, e = t.index(w), t.index(tail)
        return R.historical({"item": (at, e), "span": (at, e), "d": None, "_res": "act-lapsed"}, t, {}, ctx)
    t = ("Gli atti e i provvedimenti adottati in applicazione delle disposizioni recate dal decreto-legge 22 dicembre "
         "1984, n. 902, restano validi.")
    assert why(t, "decreto-legge", ", restano") == "saving clause"
    t = "la dotazione stabilita dal decreto-legge 23 ottobre 1996, n. 540, i cui effetti sono stati fatti salvi dalla legge"
    assert why(t, "decreto-legge", ", i cui") == "saving clause"
    t = "e' a carico, fermi gli effetti gia' verificatisi in applicazione del decreto-legge 9 luglio 1980, n. 301, e"
    assert why(t, "decreto-legge", ", e") == "saving clause"
    t = "La spesa e' coperta con le entrate del decreto-legge 30 luglio 1988, n. 303. Gli effetti restano validi."
    assert why(t, "decreto-legge", ". Gli") is None


def test_recitals_inside_an_old_article_are_not_rules():
    t = "Veduto il regio decreto 1 marzo 1883, n. 868; Veduto l'altro regio decreto 17 maggio 1883, n. 1341, che rese"
    at = t.index("regio decreto 17")
    assert R._RECITAL.match(t, max(t.rfind("\n", 0, at), t.rfind(";", 0, at)) + 1)
    # reg. Puglia 14/2008: "- Visto l’art. 44, comma 3°, della L.R. del 12/05/2004, n. 7": each recital on a line with a dash
    assert R._RECITAL.match("- Visto l'art. 44, comma 3") and R._RECITAL.match(" \u2013 Vista la legge") and not R._RECITAL.match("- il visto")


def test_old_formulas_and_amendment_histories_are_not_rules():
    assert R.repeals("Con l'entrata in vigore della presente legge rimangono abrogati:")
    assert not R.repeals("Le disposizioni rimangono in vigore fino al 31 dicembre.")
    t = ("lo statuto, approvato con il regio decreto 14 ottobre 1926, n. 2319, e modificato con i regi decreti "
         "13 ottobre 1927, n. 2819; 20 settembre 1928, n. 3018; 31 ottobre 1929, n. 2483")
    for w in ("13 ottobre 1927", "31 ottobre 1929"):
        assert R._AMENDER_LIST.search(t, 0, t.index(w)), w
    assert not R._AMENDER_LIST.search(t, 0, t.index("14 ottobre 1926"))
    # l.r. Umbria 14/1981, art. 9: "dal regolamento 23 marzo 1976, n. 16, modificato dalle leggi regionali 25 agosto 1978, n. 50 e ..."
    t = "dal regolamento 23 marzo 1976, n. 16, modificato dalle leggi regionali 25 agosto 1978, n. 50 e 17 maggio 1980, n. 45."
    for w in ("25 agosto", "17 maggio"):
        assert R._AMENDER_LIST.search(t, 0, t.index(w)), w
    assert not R._AMENDER_LIST.search("modificato dalla legge regionale 25 agosto 1978, n. 50 e 17 maggio 1980", 0, 58)


def test_a_code_named_before_it_existed_is_the_earlier_code():
    ctx = R.Ctx({"key": "regio.decreto:1914-09-10;1326", "date": "1914-09-10"}, 0, {}, set())
    t = "a norma degli articoli 914 e seguenti del Codice di procedura civile."
    key, how, _ = R.act_at(t, t.index("del Codice"), [], ctx, 0)
    assert key == R.UNRES and how[0] == "earlier code"
    t = "dagli articoli 174 e 174-bis del Codice penale per l'esercito e 196 del Codice penale militare marittimo"
    assert R.act_at(t, t.index("del Codice"), [], ctx, 0)[0] == R.OUTSIDE  # the military codes of 1869
    on = lambda day: R.Ctx({"key": "x", "date": day}, 0, {}, set())
    assert R.dated_code(R.CPC, on("1950-04-05")) == R.CPC
    assert R.dated_code(R.CPP, on("1975-05-22")) == R.OLD_CPP  # the 1930 code until 24 October 1989
    assert R.dated_code(R.CPP, on("1920-01-01")) == R.UNRES
    assert R.dated_code(R.CP, on("1936-02-27")) == R.CP


_CODES = {"c06": "decreto.legislativo:2006-04-12;163", "c16": "decreto.legislativo:2016-04-18;50",
          "c23": "decreto.legislativo:2023-03-31;36", "cpp": "decreto.del.presidente.della.repubblica:1988-09-22;447",
          "cpp30": "regio.decreto:1930-10-19;1399", "attuazione": "decreto.legislativo:1989-07-28;271",
          "cc": "regio.decreto:1942-03-16;262", "cp": "regio.decreto:1930-10-19;1398", "cpc": "regio.decreto:1940-10-28;1443", "nav": "regio.decreto:1942-03-30;327",
          "strada": "decreto.legislativo:1992-04-30;285", "strada-reg": "decreto.del.presidente.della.repubblica:1992-12-16;495",
          "tuf": "decreto.legislativo:1998-02-24;58", "registro": "decreto.del.presidente.della.repubblica:1986-04-26;131",
          "registro25": "decreto.legislativo:2025-08-01;123", "dpr207": "decreto.del.presidente.della.repubblica:2010-10-05;207",
          "riforma": "decreto.legislativo:2022-10-10;150", "tulps": "regio.decreto:1931-06-18;773",
          "cad": "decreto.legislativo:2005-03-07;82"}


def _linked(text):
    """(t, tags): "[c06|codice ...]" is a link of Normattiva's to that code, "[c06#art_5|articolo 5 ...]" one to its
    article 5."""
    t, tags = "", []
    for piece in re.split(r"(\[[^\]|]+\|[^\]]*\])", text):
        m = re.fullmatch(r"\[([^\]|#]+)(#[^\]|]+)?\|([^\]]*)\]", piece)
        if m:
            kind, rest = _CODES[m.group(1)].split(":")
            tags.append([len(t), len(t) + len(m.group(3)), "/akn/it/act/%s/stato/%s/!main%s" % (
                kind, rest.replace(";", "/"), m.group(2) or "")])
        t += m.group(3) if m else piece
    return t, tags


def _coded(text, day="2021-05-31", show=lambda r, t: (r["d"] and r["d"][0], r["how"][0]), key=None, amended=None, article=None):
    """The references of a comma of an act made on a day, in an article amended for the first and the last time on two
    others: [(the code or None, article, how)]. show: what to say of a reference after the code, from the reference and the
    text."""
    t, tags = _linked(text)
    old = R.IX
    arts = {"cpp": [(n, 0, 0, 0) for n in range(1, 747)] + [(51, 0, 0, 0), (282, 3, 0, 0), (371, 2, 0, 0)],
            "cpp30": [(n, 0, 0, 0) for n in range(1, 676)] + [(165, 3, 0, 0), (304, 2, 0, 0)]}
    acts = {k: R.ixm.Act(*re.split("[:;]", k), "Codice" if name != "riforma" else "Attuazione della legge", "live", "",
                         [("", dict.fromkeys(arts.get(name, ())), 0, 0)]) for name, k in _CODES.items()}
    kyn = {}
    for k in acts:
        kind, date, number = re.split("[:;]", k)
        kyn.setdefault((kind, date[:4], number), []).append(k)
    key = key or "legge:%s;77" % day
    R.IX = {"acts": acts, "by_dn": {}, "by_kyn": kyn, "amended": {key: {("", tuple(article or ())): amended}} if amended else {}}
    try:
        ctx = R.Ctx({"key": key, "date": day}, 0, {"d": article}, set())
        t = ctx.clean([t])[0]
        names = {v: k for k, v in _CODES.items()}
        return [(names.get(r["key"], r["key"]), *show(r, t))
                for r in R.extract(ctx, 0, t, R.coded_links(t, tags, ctx)) if not r.get("also")]
    finally:
        R.IX = old


@pytest.mark.parametrize("text, found", [
    # d.lgs. 231/2007, art. 1: one act, with two links on its name and one on its number
    ("[c06|Codice dei contratti pubblici]: indica il [c16|decreto legislativo 18 aprile 2016, n. 50], recante il "
     "[c06|codice dei contratti pubblici];", ["c16"]),
    # d.P.C.M. 76/2018, art. 2
    ("codice: il [c16|decreto legislativo 18 aprile 2016, n. 50], e successive modificazioni, recante [c06|codice dei contratti pubblici].",
     ["c16"]),
    # another item, and another sentence, name the act again
    ("dei principi del [c16|decreto legislativo 18 aprile 2016, n. 50]; b) del [c06|codice dei contratti pubblici], di cui al decreto "
     "legislativo 18 aprile 2016, n. 50", ["c16", "c16"]),
    # two codes are two acts
    ("[c06|codice dei contratti pubblici], di cui al [c16|decreto legislativo 18 aprile 2016, n. 50], e "
     "[c06|decreto legislativo 12 aprile 2006, n. 163]", ["c06", "c16"])])
def test_a_code_and_the_act_that_says_which_one_it_is_are_one_reference(text, found):
    assert sorted(r[0] for r in _coded(text)) == found


def test_a_code_and_its_act_stand_where_the_act_is_named():
    # d.lgs. 112/2015, art. 1, c. 8: read from the name of the code, "abroga la direttiva" was said of the code
    t = ("la direttiva 2014/25/UE, che abroga la direttiva 2004/17/CE, recepita dal [c06|codice dei contratti pubblici] di cui al "
         "[c16|decreto legislativo 18 aprile 2016, n. 50].")
    assert _coded(t, show=lambda r, t: (t[slice(*r["span"])],)) == [("c16", "decreto legislativo 18 aprile 2016, n. 50")]


def test_the_comma_in_the_words_of_a_link_stays_where_the_link_goes_to_another_code():
    # l. 689/1981, art. 13: the articles are of the code of 1930, and the words say the comma
    t = "Si applicano le disposizioni del [cpp#art_333-com1|primo comma dell'articolo 333] del [cpp|codice di procedura penale]."
    assert _coded(t, "1981-11-24", lambda r, t: (r["d"][0], r["comma"])) == [("cpp30", 333, (1, 1))]
    # the words do not say the comma that the link gives: it is the other code's
    t = "Si applicano le disposizioni dell'[cpp#art_333-com1|articolo 333 del codice di procedura penale]."
    assert _coded(t, "1981-11-24", lambda r, t: (r["d"][0], r["comma"])) == [("cpp30", 333, None)]


def test_a_definition_names_the_code_by_its_act():
    # l. 193/2024, art. 1, c. 3
    t = "\u00ab[c06|codice dei contratti pubblici]\u00bb: il codice di cui al [c23|decreto legislativo 31 marzo 2023, n. 36];"
    assert [r[0] for r in _coded(t, "2024-12-16")] == ["c23"]


def test_the_penal_code_of_the_army_is_not_the_penal_code():
    # r.d.l. 879/1936, art. 8: "per l'esercito" goes on with the name, as "militare" does
    assert _coded("dell'articolo 5 del [cp|codice penale] per l'esercito", "1936-05-04")[0][0] != "cp"
    assert _coded("dell'articolo 5 del [cp|codice penale] per la marina", "1936-05-04")[0][0] != "cp"
    assert _coded("dell'articolo 5 del [cp|codice penale] per la tutela", "1936-05-04")[0][0] == "cp"


def test_a_link_by_year_on_words_that_name_no_act_is_dropped():
    # d.P.R. 1089/1960, art. 11 (lire), d.P.R. 780/1973 (lire), l. 686/1994 (Official Journal), d.m. 488/1997 (collective agreement):
    # Normattiva reads "L." and two numbers as a law (#49)
    old = R.IX
    R.IX = {"acts": {"legge:1932-01-04;2": None}, "by_dn": {}, "by_kyn": {("legge", "1932", "2"): ["legge:1932-01-04;2"]}}
    href = "/akn/it/act/legge/stato/1932/2/!main"
    kept = lambda t, w, h=href: R.coded_links(t, [[t.index(w), t.index(w) + len(w), h]], R.Ctx({"key": "k"}, 0, {}, set()))
    try:
        for t, w in (("............ L. 32 - 2ª Categoria", "L. 32 - 2"), ("da L. 20 - 30 - 40 - 50 - 100", "L. 20 - 30 - 40 - 50"),
                     ("mq. 1132 r.c. L. 4754, 1702/42 via IV Novembre", "L. 4754, 1702/42"), ("DI L. 1300 IN 29 LICEI", "L. 1300 IN 29"),
                     ("(GU n. L 2 del 32 12.1993, pag. 1)", "L 2 del 32"), ("Idem n. L 2/32 77/143/CEE", "L 2/32"),
                     ("sativa L.; - 2/32/CEE", "L.; - 2/32/CEE"), ("tra i cippi 65 L e 2/32, e'", "L e 2/32"),
                     ("articolo 14 C.C.N.L. 1994-1997 personale", "L. 1994-1997"), ("dell'art. 6 del c.c.n.l. 2/32 le parti", "l. 2/32"),
                     ("disposto della legge 17-2-9518 n. 140", "legge 17-2"), ("75/34/CEE (GU L 14 del 1975, pag. 10", "L 14 del 1975"),
                     ("(G.U.C.E. L 213 del 15", "L 213 del 15"), ("(GU [L 213 del 15].", "L 213 del 15")):
            assert kept(t, w) == [], t
        # d.P.R. 605/1987, art. 6: the day was read as the number
        t, dpr = "il decreto del Presidente della Repubblica 31/V/1974, n. 419, e", "/akn/it/act/decretoPresidenteRepubblica/stato/1974/31/!main"
        assert kept(t, t[3:-9], dpr) == [] and len(kept(t.replace("31/V/", ""), "decreto del Presidente della Repubblica 1974", dpr)) == 1
        for t, w in (("Art. 4, L n. 2/1932. Il comune", "L n. 2/1932"), ("L 2/1932 ART. 1, C. 43", "L 2/1932"), ("ai sensi della l. n. 2/32, si", "l. n. 2/32"),
                     ("L. 2/1932, art. 3", "L. 2/1932"), ("dalla legge n. 2 del 1932", "legge n. 2 del 1932"), ("articolo 3, commi 1 e 2, della l.", "articolo 3, commi 1"),
                     ("(Tabella, n. 3 l. 2/1932)", "l. 2/1932"), ("al n. L. 2/1932", "L. 2/1932"), ("GU 3 L. 2/1932", "L. 2/1932")):
            assert len(kept(t, w)) == 1, t
        assert len(kept("legge 4-1-1932, n. 2", "legge 4-1-1932, n. 2", "/akn/it/act/legge/stato/1932-01-04/2/!main")) == 1
    finally:
        R.IX = old


def test_the_source_line_of_a_testo_unico_is_a_note():
    # d.P.R. 218/1978, art. 38 and 87, d.lgs. 76/1990, art. 30, 34 and 91, d.P.R. 1523/1967, art. 165, 190 and 220 (#49)
    def seen(t, title="Testo unico delle leggi sugli interventi nel Mezzogiorno."):
        ctx = R.Ctx({"key": "k", "title": title}, 0, {}, set())
        spans = {}
        return [m[0] for m in re.finditer(r"\d+/\d{2,4}|n\. \d+(?= \*)", t)
                if R.historical({"item": (m.start(), m.end()), "span": (m.start(), m.end()), "d": None, "_res": "x"}, t, spans, ctx) == "source note"]
    t = ("Le tariffe sono ridotte ai sensi della L. n. 5/1960.(1)\nI mutui.(2)\n\n(1) Art. 61, c. 2° e 3°, R.D. n. 215/1933; modificato da art. 5 "
         "D.P.R. n. 947/1962\n\n(2) Idem, c. 3°\n\n(3)Art. 13 bis, D.L. n. 377/1975, conv. con modif. L. n. 493/1975")
    assert seen(t) == ["215/1933", "947/1962", "377/1975", "493/1975"]
    t = ("Art. 1 bis D.L. n. 48/1986, conv. con mod. L.n. 119/1986; Art. 12, c. 1, L.n. 80/1984 norma di coordinamento 1. Le regioni di cui alla "
         "L. n. 6/1980 provvedono.\n\nIdem, lett. e)\ne) le opere di cui all'art. 5, L. n. 7/1980;")
    assert seen(t) == ["48/1986", "119/1986", "80/1984"]
    t = "Mutui\n\nArt. 7, c. 1°, legge n. 1465/1963, che modifica l'art. 16\nc. 1° L. n. 1431/1962.\nI mutui di cui all'art. 3 della legge n. 9/1962 sono"
    assert seen(t) == ["1465/1963", "1431/1962"]
    # d.lgs. 504/1995, art. 29: what the note under the rubric means
    t = "alcole.\n------------\n(*) Il riferimento al D.L. n. 3/1956 riguarda il decreto-legge 11 gennaio 1956, n. 3/56, convertito.\nLa L. n. 5/1960 resta"
    assert seen(t) == ["3/1956", "3/56"]
    # misprints, and a day with its month (d.lgs. 76/1990, art. 9 and 11, d.lgs. 504/1995, art. 29)
    t = "Art. 1 mexies, D.L. n. 48/1986; Art. 1 quarter, D.L. n. 474/1987\n\nArt. 5 D.L. 30 agosto 1968, n. 918, conv. L. n. 1089/1968\nI mutui della L. n. 4/1961 sono"
    assert seen(t) == seen(t, "Approvazione del testo unico delle leggi") == ["48/1986", "474/1987", "1089/1968"]
    # a table of another act that gives the law of each item (d.P.C.M. 178/2011) is no such note
    assert seen("Contributi\nArt. 3, L. n. 1622/1947", "Regolamento di attuazione del testo unico") == []


@pytest.mark.parametrize("t, note", [
    # l.r. Umbria 4/2011, d.P.Reg. Friuli-Venezia Giulia 61/2008, l.r. Friuli-Venezia Giulia 11/2015: the brackets are closed before the act
    ("nel rispetto delle norme sulle risorse (decreto-legge 25 gennaio 2010, n. 2), le funzioni previste dagli articoli 148 e 201 del *D.LGS.* provvede", False),
    ("il regolamento n. 165 (Regolamento di attuazione della l.r. n. 14/2002 in materia di lavori) per i lavori di cui all'art. 125 del *D.LGS.* e", False),
    ("in conformita' (art. 3, comma 2) all'art. 41-bis (legge (statale) n. 4) del *D.LGS.*, provvede", False),
    ("Fondo (legge n. 4/1990).\n\nLe spese dell'art. 3 del *D.LGS.* sono", False),
    # the brackets are still open: a letter or a number of a list closes none
    ("I contributi (articolo 3, comma 1, lettera b), e articolo 4 del *D.LGS.*) sono", True),
    ("I contributi (articolo 3, comma 1, numero 2) e lettera b-bis) del *D.LGS.*) sono", True),
    ("I contributi (articolo 3, lett. a), n. 2), e articolo 4 del *D.LGS.*) sono", True),
    ("I contributi (legge n. 4/1990 (articolo 3) e *D.LGS.*) sono", True),
    ("I contributi (come dice il *D.LGS.*) sono", False),
    # l.r. Friuli-Venezia Giulia 22/2020: a bracket opened long before and never closed makes no note of what follows another one
    ("a) i fondi (articolo 3, lettera b) della l.r. n. 4/2016 (Disposizioni per il riordino), per gli interventi dell'art. 155 del *D.LGS.* e", False)])
def test_a_note_ends_where_its_brackets_close(t, note):
    at = t.index("*D.LGS.*")
    ctx = R.Ctx({"key": "k", "title": "Norme"}, 0, {}, set())
    assert (R.historical({"item": (at, at + 8), "span": (at, at + 8), "d": None, "_res": "x"}, t, {}, ctx) == "source note") == note


@pytest.mark.parametrize("title, t, words", [
    # d.l.lgt. 1399/1917, art. 344: the date in full, and a dash between the acts
    ("Col quale e' approvato il testo unico delle disposizioni di legge emanate in conseguenza del terremoto del 28 dicembre 1908.",
     "Art. 318 testo unico - Art. 11 R. decreto 18 giugno 1914, numero 700 - Decreto Luogotenenziale 4 febbraio 1917, n. 151.\n(Decreto di passaggio).\n\n"
     "Il passaggio di cui all'art. 5 della legge 2 marzo 1910, n. 6, avviene", ["18 giugno 1914", "4 febbraio 1917"]),
    # r.d. 2312/1934, art. 22 and 3
    ("Approvazione del testo unico delle disposizioni legislative sull'ordinamento della Cassa di previdenza.",
     "Articoli 47 e 49 R. decreto 25 giugno 1926, n. 1149; art. 12 R. decreto 28 giugno 1933, n. 704.\n\nSono cumulabili i servizi", ["25 giugno 1926", "28 giugno 1933"]),
    ("Approvazione del testo unico delle disposizioni legislative sull'ordinamento della Cassa di previdenza.",
     "Art. 3 testo unico 2 gennaio 1913, n. 453, libro I e art. 1 R. decreto-legge 26 gennaio 1933, n. 241, convertito nella legge 8 giugno 1933, n. 773.\n\nLa Commissione",
     ["2 gennaio 1913", "26 gennaio 1933", "8 giugno 1933"]),
    # d.P.R. 39/1953, art. 18 and 21: the act before its article, under the rubric
    ("Testo unico delle leggi sulle tasse automobilistiche.",
     "Autocarri costruiti ai sensi dell'art. 1 del regio decreto-legge 14 luglio 1937, n. 1809\n\n\nRegio decreto-legge 10 marzo 1943, n. 94, art. 4, lett. b).\n"
     "Decreto legislativo 7 maggio 1948, numero 1058, art. 8 (1° comma).\n\n((Gli autocarri", ["10 marzo 1943", "7 maggio 1948"]),
    # r.d. 1447/1912, art. 48, d.lgs. 175/2024, art. 65
    ("Col quale viene approvato il testo unico delle disposizioni di legge per le ferrovie concesse all'industria privata",
     "Concessione di nuove ferrovie.\n\n(Art. 11, legge 16 giugno 1907, n. 540).\nLo Stato", ["16 giugno 1907"]),
    ("Che approva l'annesso testo unico delle disposizioni di legge sulla navigazione interna", "Art. 33., legge 2 gennaio 1910, n. 9.\nNulla e' innovato", ["2 gennaio 1910"]),
    # d.l.lgt. 1399/1917, art. 168, 352, 154, 227 and 129: the rubric in brackets on the same line, a line that ends with a semicolon
    ("Col quale e' approvato il testo unico delle disposizioni emanate in conseguenza del terremoto.", "Art. 5 R. decreto 18 aprile 1915, n. 572. (Notifica al delegato e facolta' di appello).\n\nIl delegato",
     ["18 aprile 1915"]),
    ("Col quale e' approvato il testo unico delle disposizioni emanate in conseguenza del terremoto.", "Art. 8 R. decreto 18 giugno 1914, n. 700. (Decreto del prefetto).\nIl delegato",
     ["18 giugno 1914"]),
    ("Col quale e' approvato il testo unico delle disposizioni emanate in conseguenza del terremoto.", "Art. 8 R. decreto 18 giugno 1914, n. 700. - Decreto Luogotenenziale 4 febbraio 1917, n. 151;\n(Mutui).\nLa",
     ["18 giugno 1914", "4 febbraio 1917"]),
    ("Col quale e' approvato il testo unico delle disposizioni emanate in conseguenza del terremoto.", "Art. 14, 3° comma, decreto Luogotenenziale 29 luglio 1915, numero 1295. (Zona falcata).\nLa", ["29 luglio 1915"]),
    ("Col quale e' approvato il testo unico delle disposizioni emanate in conseguenza del terremoto.", "Art. 24 norme approvate con R. decreto 29 aprile 1915, n. 573. - Articoli 1, commi primo, quinto ed ultimo, e 2 decreto "
     "Luogotenenziale 11 maggio 1916, n. 906.\nLa", ["29 aprile 1915", "11 maggio 1916"]),
    ("Col quale e' approvato il testo unico delle disposizioni emanate in conseguenza del terremoto.", "Art. 10 R. decreto 18 giugno 1914, n. 700. - ((...)). (Concorso alla gara dell'Unione).\nLa", ["18 giugno 1914"]),
    # d.P.R. 2109/1962, art. 20
    ("Approvazione del testo unico delle leggi sulla previdenza marinara.",
     "Pensione.\n\nArt. 5 regio decreto-legge 29 marzo 1923, n. 884; decreto ministeriale 15 ottobre 1940; art. 552 Codice della navigazione.\n\nLa", ["29 marzo 1923", "15 ottobre 1940"])])
def test_the_source_line_of_an_old_testo_unico_gives_its_acts_with_the_whole_date(title, t, words):
    ctx, spans = R.Ctx({"key": "k", "title": title}, 0, {}, set()), {}
    seen = [m[0] for m in re.finditer(rf"\d+ (?:{R._MONTHS}) \d{{4}}", t)
            if R.historical({"item": m.span(), "span": m.span(), "d": None, "_res": "x"}, t, spans, ctx) == "source note"]
    assert seen == words


def test_the_source_can_be_an_older_testo_unico_or_an_act_with_a_misprint():
    # d.l.lgt. 1399/1917, art. 3 and 160, r.d. 2312/1934, art. 69, d.P.R. 2109/1962, art. 4 and 7
    for t in ("Art. 3 testo unico.\n(Prima assegnazione).\n\nPer la", "Art. 143 testo unico. - ((...)). (Case economiche).\nLa",
              "Art. 43 R. decreto-legge 19 aprile, 1925, n. 561.\nLa", "Art. 6 decreto legislativo luogotenziale 22 marzo 1946, numero 891.\nLa",
              "Art. 3 decreto legislativo del Capo provvisorio dello Stato 13 maggio 1947, n. 436.\nLa"):
        assert [a for a, _ in R.source_lines(t)] == [0], t
    assert R.source_lines("Mutui\nArt. 3 testo unico\nPer la") == [] == R.source_lines("Art. 3 del testo unico si applica.\nPer la")


@pytest.mark.parametrize("t", [
    # one row of a list, the rest of a sentence, and a line that says something of the act
    "Si applicano:\nart. 4 legge 2 marzo 1910, n. 6;\nart. 5 legge 3 aprile 1911, n. 7.\nIl Ministro provvede.",
    "Le quote sono fissate con\nregio decreto 2 marzo 1910, n. 6.\nIl Ministro provvede.",
    "Le quote sono quelle della\nlegge 2 marzo 1910, n. 6.\nIl Ministro provvede.",
    "Legge 2 marzo 1910, n. 6, art. 4 si applica alle quote.\nIl Ministro provvede.",
    "Le quote sono:\nart. 4 legge 2 marzo 1910, n. 6. (Mutui)\nIl Ministro provvede.", "Art. 4 legge 2 marzo 1910, n. 6 (Mutui) e successive modificazioni.\nIl"])
def test_a_line_that_goes_on_or_is_one_of_a_list_gives_no_source(t):
    assert R.source_lines(t) == []


def test_only_a_testo_unico_prints_sources():
    t = "Art. 44 R. decreto 25 giugno 1926, n. 1149.\n\nL'ufficiale giudiziario provvede."
    at = t.index("25 giugno")
    for title, why in (("Approvazione del testo unico delle leggi sulla Cassa.", "source note"), ("Modifiche al testo unico delle leggi sulla Cassa.", None)):
        ctx = R.Ctx({"key": "k", "title": title}, 0, {}, set())
        assert R.historical({"item": (at, at + 14), "span": (at, at + 14), "d": None, "_res": "x"}, t, {}, ctx) == why


def test_a_link_that_gives_an_act_by_its_year_is_read():
    # d.lgs. 19/2023, art. 16: ".../act/decretoLegislativo/stato/2005/188/!main". The day is missing, and the act was
    # taken for one the corpus does not hold (#49)
    acts = ["legge:1990-01-10;5", "decreto.legge:1990-02-10;5", "legge:1990-03-01;6", "legge:1990-12-01;6"]
    old = R.IX
    R.IX = {"acts": dict.fromkeys(acts), "by_dn": {}, "by_kyn": {("legge", "1990", "5"): acts[:1], ("decreto.legge", "1990", "5"): acts[1:2],
                                                                 ("legge", "1990", "6"): acts[2:], ("direttiva.ue", "1990", "5"): acts[:1]}}
    try:
        href = "/akn/it/act/{}/{}/!main".format
        assert R.href_act(href("legge/stato", "1990/5")) == (acts[0], "", "legge:1990;5")
        assert R.href_act(href("legge/stato", "1990/5") + "#art_3-com2") == (acts[0], "art_3-com2", "legge:1990;5")
        assert R.href_act(href("decretoLegge/stato", "1990/5"))[0] == acts[1]
        # two acts of one year with one number, no act, a directive, an act of a body whose numbers are its own
        for kind, act in (("legge/stato", "1990/6"), ("legge/stato", "1990/7"), ("direttivaUe/eu", "1990/5"), ("legge/ministero.salute", "1990/5")):
            assert R.href_act(href(kind, act))[0] == R.OUTSIDE, (kind, act)
    finally:
        R.IX = old


def test_a_link_on_the_name_of_a_code_means_the_code_of_the_day():
    # r.d. 260/1891, r.d. 827/1924, l. 4/1929: Normattiva links the name of a code to the present one in acts older than it (#44)
    for text, day in (("ai termini del capoverso dell'[cp#art_47|articolo 47 del codice penale]", "1891-02-01"),
                      ("ai termini degli [cc#art_1285|articoli 1285] e [cc#art_1286|1286 del Codice civile]", "1924-05-23"),
                      ("nelle forme stabilite dal [cpp|Codice di procedura penale]", "1929-01-07"),
                      ("ai termini degli articoli 1285 e 1286 del [cc|Codice civile]", "1924-05-23")):
        got = _coded(text, day)
        assert got and {r[0] for r in got} == {R.UNRES}, text
    # an act that names the code by its number means that code
    t = "l'[cp#art_47|articolo 47 del codice penale], approvato con [cp|regio decreto 19 ottobre 1930, n. 1398]"
    assert {r[0] for r in _coded(t, "1929-01-07")} == {"cp"}


def test_an_act_made_since_a_code_was_approved_names_that_code():
    # r.d. 267/1942, of the same day as the civil code, r.d. 601/1931 and r.d. 773/1931: the codes were approved and not yet
    # in force, and the names read in the words were set aside, those with a link were not (#44)
    for name, code, day in (("civile", "cc", "1942-03-16"), ("penale", "cp", "1931-05-28"), ("di procedura civile", "cpc", "1941-01-30"),
                            ("di procedura penale", "cpp30", "1931-06-18")):
        link = {"cpp30": "cpp"}.get(code, code)
        for t in (f"l'articolo 54 del codice {name}", f"l'[{link}#art_54|articolo 54 del codice {name}]"):
            assert [r[:2] for r in _coded(t, day)] == [(code, 54)], t


def test_words_put_in_later_name_the_present_code():
    # r.d. 499/1929, art. 10, and l. 611/1913, art. 8: Normattiva marks what the last act to amend an article put in with
    # "((...))" (#44)
    for t in ("((dell'articolo 847)) del [cc|Codice civile]", "((dell'[cc#art_847|articolo 847 del codice civile]))",
              "((le norme dell'articolo 847 del codice civile))"):
        for days in (("1974-11-30", "1974-11-30"), ("1932-06-30", "1974-11-30")):
            assert _coded(t, "1929-03-28", amended=days, article=[10, 0, 0, 0])[0][:2] == ("cc", 847), t
        # r.d.l. 1357/1919, amended in 1925: the words mean the code of 1865
        for days in (("1925-12-10", "1925-12-10"), None):
            assert _coded(t, "1919-07-31", amended=days, article=[10, 0, 0, 0])[0][0] == R.UNRES, (t, days)
    t = "((comma abrogato)). Si applica l'articolo 27 del [cc|codice civile]"
    assert _coded(t, "1929-03-28", amended=("1974-11-30", "1974-11-30"), article=[10, 0, 0, 0])[0][0] == R.UNRES  # the mark ends before the words
    # l. 89/1913, art. 47-bis, put in in 2010, without marks; not art. 47, nor an article of 1937 amended since
    t = "l'atto di cui all'[cc#art_2700|articolo 2700 del codice civile]"
    for article, days, code in (([47, 2, 0, 0], ("2010-07-02", "2010-07-02"), "cc"), ([50, 0, 5, 0], ("1974-11-30", "2022-10-10"), "cc"),
                                ([47, 0, 0, 0], ("2010-07-02", "2010-07-02"), R.UNRES), ([47, 2, 0, 0], ("1937-10-14", "2010-07-02"), R.UNRES)):
        assert _coded(t.replace("2700", "270"), "1913-02-16", amended=days, article=article)[0][0] == code, (article, days)
    # the texts of the codes are kept up to date: the penal code names the civil code and the procedure of today
    for own, name, link, code in ((R.CP, "civile", "cc", "cc"), (R.CP, "di procedura penale", "cpp", "cpp"), (R.CPC, "civile", "cc", "cc"),
                                  (R.CC, "di procedura civile", "cpc", "cpc"), (R.CC, "di procedura penale", "cpp", "cpp")):
        for t in (f"l'articolo 330 del codice {name}", f"l'[{link}#art_330|articolo 330 del codice {name}]"):
            assert [r[:2] for r in _coded(t, own.split(":")[1][:10], key=own)] == [(code, 330)], (own, t)
    # some of their articles were not brought up to date: c.p.c., art. 118, 227 and 297, c.p., art. 501-bis
    for own, article, n in ((R.CPC, [118, 0, 0, 0], 351), (R.CPC, [227, 0, 0, 0], 481), (R.CPC, [297, 0, 0, 0], 3), (R.CP, [501, 2, 0, 0], 625)):
        for t in (f"previsti nell'articolo {n} del codice di procedura penale", f"di cui all'[cpp#art_{n}|art. {n} del Codice di procedura penale]"):
            assert [r[:2] for r in _coded(t, own.split(":")[1][:10], key=own, article=article)] == [("cpp30", n)], (own, t)
    # that of the code of criminal procedure of 1930 is not
    assert [r[0] for r in _coded("l'articolo 5 del [cpp|codice di procedura penale]", "1930-10-19", key=R.OLD_CPP)] == ["cpp30"]


def test_a_mark_can_hold_several_commi(monkeypatch):
    # l. 633/1941, art. 158: "((", the commi 1, 2 and 3 and "))" are five commi for Normattiva (#44)
    monkeypatch.setattr(R, "IX", {"acts": {}, "amended": {"k": {("", (158, 0, 0, 0)): ("2006-03-16", "2006-03-16")}}})
    words = ("il danno dell'articolo 1223 del codice civile", "il lucro cessante dell'articolo 2056 del codice civile")
    def inside(*commi):
        ctx = R.Ctx({"key": "k"}, 0, {"d": [158, 0, 0, 0]}, set())
        return [w for t in ctx.clean(list(commi)) for w in words if w in t and R.put_in_later(ctx, t, t.index(w) + 20, R.APPROVED[R.CC])]
    assert inside("((", *words, "))") == inside("((1. L'autore", *words, "3. il resto)) o altro") == list(words)
    assert inside("((1. L'autore))", *words) == inside("((", "))", *words, "((3. altro))") == inside("((1. senza fine", *words) == []
    assert inside("((1. L'autore", words[0] + ")).", words[1]) == [words[0]]


def test_an_article_of_an_annex_is_dated_by_the_name_of_its_annex(monkeypatch):
    # r.d. 303/1941: art. 261-bis was put in in 1998 in the code of peace, not in that of war (#44)
    key, names = "regio.decreto:1941-02-20;303", ("", "Codice penale militare di pace", "Codice penale militare di guerra")
    monkeypatch.setattr(R, "IX", {"acts": {key: R.ixm.Act("regio.decreto", "1941-02-20", "303", "", "live", "", [(n, {}, 0, 0) for n in names])},
                                  "amended": {key: {("codice penale militare di pace", (261, 2, 0, 0)): ("1998-12-02", "1998-12-02")}}})
    later = lambda part: R.put_in_later(R.Ctx({"key": key}, part, {"d": [261, 2, 0, 0]}, set()), "il codice", 3, "1989-10-24")
    assert [later(part) for part in range(3)] == [False, True, False]


def test_an_article_that_only_the_present_code_has_is_of_the_present_code():
    # l. 89/1913, art. 47-bis, r.d.l. 1948/1934, art. 18, r.d.l. 1404/1934, art. 25: no mark says that a later act put the words in (#44)
    for t, day, want in (("degli articoli 2700 e 2703 del codice civile", "1913-02-16", ("cc", 2700)), ("ai sensi dell'articolo 2947 del codice civile", "1934-11-08", ("cc", 2947)),
                         ("l'[cpc#art_473bis.8|articolo 473-bis.8 del codice di procedura civile]", "1934-07-20", ("cpc", 473)),
                         ("degli articoli 2817, n. 4, del [cc|codice civile]", "1929-03-28", ("cc", 2817)), ("l'articolo 499 del codice penale", "1929-03-28", ("cp", 499)),
                         ("degli articoli da 2850 a 2854 del codice civile", "1929-03-28", ("cc", 2850)), ("dell'articolo 2643, numero 2-bis), del codice civile", "1929-03-28", ("cc", 2643)),
                         ("dell'articolo 2751, secondo comma, lettera a), del codice civile", "1929-03-28", ("cc", 2751))):
        assert _coded(t, day)[0][:2] == want, t
    # the words inside a link agree with it: the reference rests on both
    assert _coded("l'[cc#art_2700|articolo 2700 del codice civile]", "1913-02-16") == [("cc", 2700, "tag+text")]
    # the codes of 1865 and 1889 end with articles 2147 and 498; the year of a law is no article
    for t, day in (("l'articolo 2147 del codice civile", "1934-11-08"), ("l'articolo 498 del codice penale", "1929-03-28"),
                   ("l'articolo 941 del codice di procedura civile", "1934-11-08")):
        assert _coded(t, day)[-1][0] == R.UNRES, t
    import time
    start = time.perf_counter()
    assert not R.only_now(R.CC, "articolo " + "a n e 2 " * 14 + "§ ", 120) and time.perf_counter() - start < 0.5
    t = "l'articolo 7 della legge 5 aprile 1908, n. 2951, e del codice civile"
    assert not R.only_now(R.CC, t, t.index("codice"))
    # r.d. 148/1931, art. 45: "accidenti nella marcia dei treni" is art. 314 of the code of 1889, which the act still means
    assert _coded("nei casi previsti dall'[cp#art_314|art. 314 del Codice penale]", "1931-01-08", key="regio.decreto:1931-01-08;148")[0][0] == R.UNRES


def test_an_act_older_than_the_code_of_criminal_procedure_of_1988_can_name_it():
    # d.P.R. 448/1988, on trials of minors, was made with the code and d.lgs. 271/1989 carries it out (#50)
    t = "Fermo quanto disposto dall'[cpp#art_97|articolo 97 del codice di procedura penale]"
    for key, code in (*((k, "cpp") for k in sorted(R.WITH_CPP)), ("legge:1989-07-03;257", "cpp30")):
        for words in (t, "l'articolo 97 del codice di procedura penale"):
            assert [r[:2] for r in _coded(words, key.split(":")[1][:10], key=key)] == [(code, 97)], (key, words)
    # l. 354/1975, art. 4-bis, 18-bis, 47 and 69-bis, l. 689/1981, art. 56-ter, l. 121/1981, art. 7: an article, or a comma with a number,
    # that one of the two codes only has
    for words, want in (("articolo 51, comma 3-bis, del", ("cpp", 51)), ("articolo 371-bis del", ("cpp", 371)), ("articolo 678 del", ("cpp", 678)),
                        ("articoli 666 e 678 del", ("cpp", 678)), ("articolo 667, comma 4, del", ("cpp", 667)), ("articolo 666 del", ("cpp30", 666)),
                        ("articolo 667, quarto comma, del", ("cpp30", 667)), ("articolo 165-ter del", ("cpp30", 165)),
                        ("articolo 165-ter, comma 1, del", ("cpp30", 165)), ("articolo 407, comma 2, lettera a), del", ("cpp", 407)),
                        ("articoli 304, 304-bis e 390 del", ("cpp30", 390))):
        assert _coded(f"ai sensi dell'{words} codice di procedura penale", "1975-07-26")[-1][:2] == want, words
    # the other names of the code in the same article (l. 354/1975, art. 47-ter)
    t = "a norma dell'articolo 284 del codice di procedura penale. Per i reati di cui all'articolo 51, comma 3-bis, del codice di procedura penale"
    assert [r[:2] for r in _coded(t, "1975-07-26")] == [("cpp", 284), ("cpp", 51)]
    # an article put in since, or words that the last act put in since (l. 689/1981, art. 103); not an article that the code of 1930 only had
    t = "l'articolo 660 del codice di procedura penale"
    for words, article, days, code in ((t, [103, 4, 0, 0], ("2022-10-10", "2022-10-10"), "cpp"), (f"(({t}))", [103, 0, 0, 0], ("1986-10-10", "2022-10-10"), "cpp"),
                                       (t, [103, 0, 0, 0], ("1986-10-10", "2022-10-10"), "cpp30"), (f"(({t}))", [103, 0, 0, 0], ("1986-10-10", "1986-10-10"), "cpp30"),
                                       (f"(({t}))".replace("660", "304-bis"), [103, 0, 0, 0], ("1986-10-10", "2022-10-10"), "cpp30")):
        assert _coded(words, "1981-11-24", amended=days, article=article)[0][0] == code, (words, article, days)
    # d.l. 629/1982, art. 1-quinquies, put in in November 1988, when the code of 1930 was in force
    t = "al segreto di cui all'articolo 307 del codice di procedura penale"
    assert _coded(t, "1982-09-06", amended=("1988-11-15", "1992-10-29"), article=[1, 5, 0, 0])[0][0] == "cpp30"
    # and the articles read by hand, as l. 742/1969, art. 2, on the taking of evidence before the trial
    t = "atti previsti dall'articolo 360 del codice di procedura penale"
    for key, arts in R.FOR_CPP.items():
        assert {_coded(t, key.split(":")[1][:10], key=key, article=list(d))[0][0] for d in arts} == {"cpp"}, key
        assert _coded(t, key.split(":")[1][:10], key=key, article=[999, 0, 0, 0])[0][0] == "cpp30", key
    assert sum(map(len, R.FOR_CPP.values())) == 26 and len(R.FOR_CPP) == 15  # the figures of docs/state.md


def test_a_code_named_as_the_old_one_is_the_old_one():
    # r.d. 601/1931, art. 47 and 43, r.d. 318/1942, art. 165, l. 517/1955, art. 19: the words say that it is the code before (#44)
    for t, day in (("l'[cp#art_394|articolo 394 del codice penale] abrogato", "1931-05-28"), ("l'articolo 394 del codice penale abrogato;", "1931-05-28"),
                   ("l'[cpp#art_7|articolo 7 del codice di procedura penale] del 1913", "1931-05-28"),
                   ("le disposizioni del [cc|codice civile] del 1865", "1942-03-30"), ("gli articoli 120 e 252 del [cp|codice penale] del 1889", "1955-06-18"),
                   ("l'articolo 120 del codice penale del 1889", "1955-06-18"), ("l'articolo 120 del codice penale 30 giugno 1889", "1955-06-18"),
                   ("l'articolo 7 del codice di procedura penale abrogato", "1955-06-18")):
        got = _coded(t, day)
        assert got and {r[0] for r in got} == {R.UNRES}, t
    # l. 73/1990, art. 4: the code before that of 1988 is the one of 1930, which Normattiva serves
    for t in ("l'[cpp#art_421|articolo 421 del codice di procedura penale] abrogato;", "l'articolo 421 del codice di procedura penale del 1930"):
        assert [r[:2] for r in _coded(t, "1990-04-11")] == [("cpp30", 421)], t
    # d.P.R. 857/1950 says the year of the code itself, and in l. 48/1994 it is the article that was repealed
    for t, day in (("l'[cpc#art_173|art. 173 del Codice di procedura civile] del 1940", "1950-10-17"),
                   ("l'[cpc#art_173|articolo 173 del codice di procedura civile], abrogato dall'articolo 77 della legge", "1994-01-20"),
                   ("l'articolo 173 del codice di procedura civile abrogato dalla legge", "1994-01-20"),
                   ("l'articolo 173 del codice di procedura civile abrogato con la legge", "1994-01-20"),
                   ("gli articoli 173 e 174 del codice di procedura civile abrogati nel 1994", "1995-01-20")):
        assert _coded(t, day)[0][:2] == ("cpc", 173), t


def test_the_act_named_after_a_code_says_which_code_it_is():
    # d.l. 142/2019, art. 1: Normattiva links every "codice dei contratti pubblici" to the code of 2006
    t = "ai sensi del [c06|codice dei contratti pubblici], di cui al [c16|decreto legislativo 18 aprile 2016, n. 50]"
    assert {r[0] for r in _coded(t)} == {"c16"}
    # l. 160/2019, art. 1 c. 31: the link stands on the name alone, or on the article and the name
    t = "di cui all'articolo 37 del [c06|codice dei contratti pubblici] di cui al decreto legislativo 31 marzo 2023, n. 36"
    assert _coded(t)[0][:2] == ("c23", 37)
    t = ("all'articolo 18 del codice dei contratti pubblici, di cui al decreto legislativo di attuazione della legge 21 giugno "
         "2022, n. 78, si")
    assert [r[:2] for r in _coded(t)] == [("c23", 18)]
    t = "all'[c06#art_37|articolo 37 del codice dei contratti pubblici], di cui al decreto legislativo n. 36 del 2023"
    assert [r[:2] for r in _coded(t)] == [("c23", 37)]
    # c.p.a., art. 121: the decree is named by the law it carries out
    t = ("prescritta dal [c06|codice dei contratti pubblici], di cui al decreto legislativo di attuazione della legge n. 78 "
         "del 2022;")
    assert [r[0] for r in _coded(t, "2010-07-02")] == ["c23"]
    # d.l. 189/2016, art. 6: the title goes on after the link
    t = ("dall'articolo 1, comma 2, del [c06|codice dei contratti pubblici] relativi a lavori, servizi e forniture, di cui "
         "al decreto legislativo 18 aprile 2016, n. 50.")
    assert _coded(t, "2016-10-17")[0][:2] == ("c16", 1)
    # l. 197/2022, art. 1 c. 683: the links stand on the numbers of a list
    t = ("in deroga agli articoli [c06#art_32|32], [c06#art_36|36], da 59 a 65 e 106 del [c06|codice dei contratti pubblici], di cui al "
         "decreto legislativo 18 aprile 2016, n. 50.")
    assert {r[0] for r in _coded(t, "2022-12-29")} == {"c16"}
    # d.lgs. 208/2021, art. 65: some of its articles, under the title of 2006
    t = ("della disciplina del [c06|codice dei contratti pubblici] relativi a lavori, servizi e forniture, di cui agli articoli "
         "4 e 17 del decreto legislativo 18 aprile 2016, n. 50.")
    assert {r[0] for r in _coded(t, "2021-11-08")} == {"c16"}
    t = "previste dal [c06|codice dei contratti pubblici], di cui agli articoli 4 e 5 del decreto-legge 16 luglio 2020, n. 76."
    assert _coded(t, "2010-11-08")[-1][0] == "c06"  # only a contracts code is named by its articles
    assert [r[0] for r in _coded("del [c06|codice dei contratti pubblici n. 163 del 2006].")] == ["c06"]
    # l. 91/1992, art. 3-bis: a list, and a code this index does not hold
    t = ("agli [cc#art_4|articoli 4], [cc#art_8|8] e [cc#art_9|9 del codice civile] approvato con regio decreto 25 giugno "
         "1865, n. 2358, e' considerato")
    assert [r[:2] for r in _coded(t, "1992-02-05")] == [(R.OUTSIDE, 4), (R.OUTSIDE, 8), (R.OUTSIDE, 9)]
    assert [r[0] for r in _coded("dal [cc|codice civile] approvato con regio decreto 25 giugno 1865, n. 2358")] == [R.OUTSIDE]


def test_the_act_whose_title_a_code_is_says_which_code_it_is():
    for t in ("il [c16|decreto legislativo 18 aprile 2016, n. 50], recante \u00ab[c06|Codice dei contratti pubblici]\u00bb;",
              "il [c16|decreto legislativo 18 aprile 2016, n. 50], e successive modificazioni, recante [c06|codice dei contratti pubblici].",
              "il [c16|decreto legislativo 18 aprile 2016, n. 50] ([c06|Codice dei contratti pubblici])",
              "il [c16|decreto legislativo 18 aprile 2016, n. 50] (nel seguito: \u00ab[c06|Codice dei contratti pubblici]\u00bb)",
              "del [c16|decreto legislativo 18 aprile 2016, n. 50], di seguito denominato \u00ab[c06|Codice dei contratti pubblici]\u00bb",
              "\u00ab[c06|Codice dei contratti pubblici]\u00bb: il [c16|decreto legislativo 18 aprile 2016, n. 50];"):
        assert {r[0] for r in _coded(t)} == {"c16"}, t
    t = "il [cpp|decreto del Presidente della Repubblica 22 settembre 1988, n. 447], recante il [cpp|codice di procedura penale]"
    assert {r[0] for r in _coded(t, "1989-07-28")} == {"cpp"}


def test_the_name_three_contracts_codes_share_does_not_say_which():
    t = "secondo le disposizioni del [c06|codice dei contratti pubblici]; c) le modalita'"
    assert [r[0] for r in _coded(t, "2024-12-16")] == [R.UNRES]  # l. 193/2024, art. 4
    assert [r[0] for r in _coded(t, "2010-07-02")] == ["c06"]  # only one had the name
    t = "disciplina del [c06|codice dei contratti pubblici] relativi a lavori, servizi e forniture"
    assert [r[0] for r in _coded(t, "2021-11-08")] == ["c06"]  # the title of 2006


def test_a_slip_in_the_date_or_the_number_after_a_code_leaves_the_code():
    t = "del [nav|codice della navigazione], approvato con regio decreto 30 marzo 1942, n. 237, e"
    assert [r[0] for r in _coded(t)] == ["nav"]
    t = "del [nav|codice della navigazione], approvato con regio decreto 30 marzo 1912, n. 327, e"
    assert [r[0] for r in _coded(t)] == ["nav"]
    t = "previsto dal [c06|codice dei contratti pubblici], di cui al decreto legislativo 16 aprile 2016, n. 50, in"  # l. 205/2017
    assert [r[0] for r in _coded(t)] == ["c16"]


def test_the_act_of_the_rules_that_carry_out_a_code_is_not_the_code():
    for t, code in (("delle norme di attuazione, di coordinamento e transitorie del [cpp|codice di procedura penale], di cui al "
                     "decreto legislativo 28 luglio 1989, n. 271", "cpp"),
                    ("dell'articolo 129 delle disposizioni attuative del [cpp|codice di procedura penale], di cui al decreto "
                     "legislativo 28 luglio 1989, n. 271", "cpp"),
                    ("nel regolamento di esecuzione e di attuazione del nuovo [strada|codice della strada], di cui al decreto "
                     "del Presidente della Repubblica 16 dicembre 1992, n. 495", "strada"),
                    ("al regolamento di attuazione del [c06|codice dei contratti pubblici], di cui al decreto del Presidente "
                     "della Repubblica 5 ottobre 2010, n. 207", "c06")):
        assert _coded(t)[-1][0] == code, t
    t = "in attuazione del [c06|codice dei contratti pubblici], di cui al decreto legislativo 18 aprile 2016, n. 50"
    assert [r[0] for r in _coded(t)] == ["c16"]


def test_the_code_of_1988_named_before_it_was_in_force():
    # d.lgs. 271/1989, art. 1 c. 2: the name alone meant the code of 1930 until 24 October 1989
    t = ("contestualmente al [cpp|codice di procedura penale], approvato con [cpp|decreto del Presidente della Repubblica "
         "22 settembre 1988, n. 447]")
    assert {r[0] for r in _coded(t, "1989-07-28")} == {"cpp"}
    assert [r[0] for r in _coded("a norma del [cpp|codice di procedura penale]", "1989-07-28")] == ["cpp30"]
    # l. 438/1978, art. 1: the code to come. An act of 1931 calls the code of 1930 new
    t = "e' delegato ad emanare il nuovo [cpp|codice di procedura penale], di cui alla legge 3 aprile 1974, n. 108"
    assert [r[0] for r in _coded("all'attuazione del nuovo [cpp|codice di procedura penale]", "1989-06-15")] == ["cpp"]
    assert _coded(t, "1978-08-01")[0][0] == "cpp"
    assert [r[0] for r in _coded("secondo il nuovo [cpp|codice di procedura penale]", "1931-09-05")] == ["cpp30"]
    assert [r[:2] for r in _coded("l'[cpp#art_5|articolo 5] del codice di procedura penale", "1975-05-22")] == [("cpp30", 5)]
    assert [r[:2] for r in _coded("l'[cpp#art_5|art. 5 c.p.p.]", "1975-05-22")] == [("cpp30", 5)]
    assert [r[0] for r in _coded("a norma del [cpp|codice di procedura penale]", "1990-01-01")] == ["cpp"]
    # l. 354/1975, art. 41-bis: words put in later, with the rules of the code of 1988; and the rules of the code of 1930
    t = "delle norme di attuazione del [cpp|codice di procedura penale], di cui al decreto legislativo 28 luglio 1989, n. 271"
    assert _coded(t, "1975-07-26")[-1][0] == "cpp"
    t = "delle disposizioni di attuazione del [cpp|codice di procedura penale], approvate con regio decreto 28 maggio 1931, n. 602"
    assert _coded(t, "1950-05-05")[-1][0] == "cpp30"
    t = "del regolamento di esecuzione del [cpp|codice di procedura penale], approvato con regio decreto 28 maggio 1931, n. 603"
    assert _coded(t, "1950-05-05")[-1][0] == "cpp30"


def _written(tmp_path, monkeypatch, commi, day):
    """What refs.process writes for an act of one article: ([(comma, the code or the act, article, comma cited, how,
    result)], [the acts its redirect clauses name])."""
    keys = dict(_CODES, x="legge:%s;77" % day)
    known, by_dn, by_kyn = {}, {}, {}
    for name, k in keys.items():
        kind, date, number = re.split("[:;]", k)
        arts = {(n, 0, 0, 0): (False, {}, "", {}) for n in range(1, 60)}
        known[k] = R.ixm.Act(kind, date, number, "Codice", "repealed" if name in ("cpp30", "c16") else "live", "",
                             [("", arts, 59, 0)])
        by_dn.setdefault((date, number), []).append(k)
        by_kyn.setdefault((kind, date[:4], number), []).append(k)
    monkeypatch.setattr(R, "IX", {"acts": known, "by_dn": by_dn, "by_kyn": by_kyn, "src": {}})
    read = []
    for i, text in enumerate(commi):
        t, tags = _linked(text)
        read.append({"e": "c%d" % (i + 1), "n": "%d." % (i + 1), "t": t, "r": tags})
    act = {"key": keys["x"], "title": "Disposizioni varie", "date": day, "mods": [],
           "parts": [{"name": "", "articles": [{"e": "art_1", "n": "Art. 1.", "c": read}]}]}
    (tmp_path / "refs").mkdir(exist_ok=True)
    with gzip.open(tmp_path / "w.jsonl.gz", "wt", encoding="utf-8") as f:
        f.write(json.dumps(act) + "\n")
    R.process((str(tmp_path / "w.jsonl.gz"), str(tmp_path / "refs" / "w.jsonl.gz")))
    names = {v: k for k, v in keys.items()}
    lines = lambda end: [json.loads(x) for x in gzip.open(tmp_path / "refs" / ("w" + end + ".jsonl.gz"), "rt", encoding="utf-8")]
    return ([(int(r[3][1:]), names.get(r[4], r[4]), r[6] and r[6][0], r[7] and r[7][0], r[8], r[9]) for r in lines("")],
            [names.get(r[3], r[3]) for r in lines(".redirects")])


def test_the_reader_of_an_act_goes_by_the_words(tmp_path, monkeypatch):
    # d.lgs. 271/1989, art. 1 c. 2, published as a reference to the repealed code of 1930
    refs, _ = _written(tmp_path, monkeypatch, [
        "entrano in vigore contestualmente al [cpp|codice di procedura penale], approvato con [cpp|decreto del Presidente "
        "della Repubblica 22 settembre 1988, n. 447].", "Si applica l'articolo 5 del codice di procedura penale approvato "
        "con decreto del Presidente della Repubblica 22 settembre 1988, n. 447.", "Resta fermo il [cpp|codice di procedura "
        "penale]; si applica l'articolo 9."], "1989-07-28")
    assert {(r[0], r[1], r[5]) for r in refs if r[0] < 3} == {(1, "cpp", "ok-act"), (2, "cpp", "ok")}
    assert (3, "cpp30", None, None, "tag-act", "act-repealed") in refs
    # d.l. 142/2019, art. 1 c. 1-quater, published as a reference to the code of 2006
    refs, _ = _written(tmp_path, monkeypatch, ["ai sensi del [c06|codice dei contratti pubblici], di cui al decreto legislativo 18 "
                                               "aprile 2016, n. 50, art. 3, e dell'[c06#art_37-com2|articolo 37 del "
                                               "codice dei contratti pubblici], di cui al decreto legislativo n. 36 del 2023."], "2019-12-16")
    assert ("c16", None, "act-repealed") in [(r[1], r[2], r[5]) for r in refs]
    # the link to another code confirms nothing, and its comma is not taken
    assert [(r[1], r[2], r[3], r[4]) for r in refs if r[2] == 37] == [("c23", 37, None, "words>tag")]


def test_the_same_decree_is_the_one_the_words_named(tmp_path, monkeypatch):
    same = lambda commi, day: [r[1] for r in _written(tmp_path, monkeypatch, commi, day)[0] if r[2] == 5]
    code = "secondo il [c06|codice dei contratti pubblici], di cui al decreto legislativo 31 marzo 2023, n. 36;"
    assert same([code, "ai sensi dell'articolo 5 del medesimo decreto legislativo."], "2024-01-01") == ["c23"]
    # the name of a code is not "regio decreto": the 1930 code is not the decree meant
    assert same(["Visto il [tulps|regio decreto 18 giugno 1931, n. 773]; visto il [cpp|codice di procedura penale];",
                 "ai sensi dell'articolo 5 del medesimo regio decreto."], "1975-05-05") == ["tulps"]
    assert same(["Visto il [strada-reg|decreto del Presidente della Repubblica 16 dicembre 1992, n. 495]; visto il "
                 "[cpp|codice di procedura penale];", "ai sensi dell'articolo 5 del medesimo d.P.R."], "1975-05-05") == ["strada-reg"]
    # an unresolved name may be the decree meant: no act before it is taken in its place
    assert same(["Visto il [cad|decreto legislativo 7 marzo 2005, n. 82]; visto il [c06|codice dei contratti pubblici];",
                 "ai sensi dell'articolo 5 del medesimo decreto legislativo."], "2024-01-01") == [R.UNRES]


def test_a_redirect_clause_names_the_code_of_the_words(tmp_path, monkeypatch):
    # d.lgs. 36/2023, art. 226 c. 5
    t = ("Ogni richiamo in disposizioni vigenti al [c06|codice dei contratti pubblici], di cui al [c16|decreto legislativo 18 "
         "aprile 2016, n. 50], si intende riferito alle corrispondenti disposizioni del presente decreto.")
    assert set(_written(tmp_path, monkeypatch, [t], "2023-03-30")[1]) == {"c16"}


def test_an_act_that_only_touches_a_code_is_not_the_code():
    t = "la riforma del [cpp|codice di procedura penale], di cui al [riforma|decreto legislativo 10 ottobre 2022, n. 150]"
    assert [r[0] for r in _coded(t, "2023-01-01")] == ["cpp", "riforma"]


def test_a_title_that_goes_on_is_another_acts():
    t = "dell'art. 286 del testo unico della finanza locale, approvato con regio decreto 14 settembre 1931, n. 1175, e"
    assert [r[:2] for r in _coded(t, "1973-11-05")] == [(R.OUTSIDE, 286)]
    assert [r[:2] for r in _coded("dell'art. 286 del testo unico della finanza locale.", "1973-11-05")] == [(R.UNRES, 286)]
    t = ("all'articolo 13 del [registro|testo unico delle disposizioni legislative in materia di imposta di registro] e altri "
         "tributi indiretti, di cui al decreto legislativo 1\u00b0 agosto 2025, n. 123.")
    assert [r[:2] for r in _coded(t, "2026-08-05")] == [("registro25", 13)]
    t = "alle norme del [registro|testo unico in materia di imposta di registro] e altri tributi indiretti."
    assert [r[0] for r in _coded(t, "2026-08-05")] == [R.UNRES]
    assert [r[0] for r in _coded("l'art. 15 del testo unico della finanza.")] == ["tuf"]


def test_an_acronym_names_its_own_act():
    old = R.IX
    R.IX = {"acts": {"decreto.legislativo:1993-09-01;385": None, "legge:1939-11-23;1966": None}, "by_dn": {}, "by_kyn": {}}
    try:
        ctx = R.Ctx({"key": "decreto.legislativo:2007-11-21;231", "date": "2007-11-21"}, 0, {}, set())
        t = "nell'albo previsto ai sensi dell'articolo 106 TUB, di cui alla legge 23 novembre 1939, n. 1966; b) i mediatori"
        assert R.act_at(t, t.index("TUB"), [], ctx, 0)[0] == "decreto.legislativo:1993-09-01;385"
    finally:
        R.IX = old


_LAW5 = "legge:1990-01-10;5"
_TO_LAW5 = "/akn/it/act/legge/stato/1990-01-10/5/!main"
_NAME5 = "legge 10 gennaio 1990, n. 5"


def _read(t, tags):
    """The references read in t, whose links are tags: [(the act, how it was found, its words)]."""
    old = R.IX
    R.IX = {"acts": {_LAW5: None, "legge:1991-03-01;8": None}, "by_dn": {}, "by_kyn": {}}
    try:
        ctx = R.Ctx({"key": "legge:2000-02-02;7", "date": "2000-02-02"}, 0, {}, set())
        return [(r["key"], r["how"][0], t[r["item"][0]:r["item"][1]]) for r in R.extract(ctx, 0, t, tags)]
    finally:
        R.IX = old


def _articles(t):
    """The articles read in t, a comma of l. 7/2000 with no link, each with the comma its words name: [(article,
    comma)]."""
    old = R.IX
    R.IX = {"acts": {}, "by_dn": {}, "by_kyn": {}}
    try:
        ctx = R.Ctx({"key": "legge:2000-02-02;7", "date": "2000-02-02"}, 0, {}, set())
        return [(DG.show(tuple(r["d"])), r["comma"] and r["comma"][0]) for r in R.extract(ctx, 0, t, []) if not r.get("also")]
    finally:
        R.IX = old


def _told(t):
    """The same with every comma that the words name of an article, as it is written."""
    old = R.IX
    R.IX = {"acts": {}, "by_dn": {}, "by_kyn": {}}
    try:
        ctx = R.Ctx({"key": "legge:2000-02-02;7", "date": "2000-02-02"}, 0, {}, set())
        return [DG.show(tuple(r["d"])) + (", " + DG.show_comma(r["comma"]) if r["comma"] else "") for r in R.extract(ctx, 0, t, [])]
    finally:
        R.IX = old


def test_the_commi_told_before_their_article_are_read():
    # "il comma 12 dell'articolo 106 del decreto" was read as article 106, and nobody looked at its comma
    assert _told("ai sensi del comma 12 dell'articolo 106 del decreto.") == ["106, 12"]
    assert _told("la lettera b) del comma 3 dell'art. 5 e' abrogata") == ["5, 3"]
    assert _told("di cui al comma 2, lettere a), b) e c-bis), dell'articolo 9") == ["9, 2"]
    assert _told("al comma 1-bis, primo periodo, dell'articolo 7") == ["7, 1-bis"]
    assert _told("ai sensi del secondo comma dell'articolo 36") == ["36, 2"]
    assert _told("ai sensi del 2° comma dell'art. 36") == ["36, 2"]
    assert _told("il comma 4 del medesimo articolo 8") == _told("il comma 4 dello stesso articolo 8") == ["8, 4"]
    # not of an article that it does not speak of
    assert _told("dell'articolo 3, comma 2, dell'articolo 4 e dell'articolo 6") == ["3, 2", "4", "6"]
    assert _told("il comma 1 degli articoli 3 e 5") == ["3", "5"]
    assert _told("dal comma 4 ovvero dal comma 6 dell'articolo 292") == ["292, 6"]
    assert _told("l'ultimo comma dell'articolo 9") == ["9"]
    assert _told("nel termine del comma 2 e nell'articolo 9") == ["9"]


@pytest.mark.parametrize("n, d", [("6", (6, 1)), ("2 ter", (2, 3)), ("3-bis", (3, 2)), ("(1)", (1, 1)), ("[4]", (4, 1)), ("[1.", (1, 1)), ("2-bis.", (2, 2))])
def test_the_number_of_a_comma_is_read_without_its_point(n, d):
    # l.r. Toscana 74/2004, art. 5: "1." to "5." and "6"; l.r. Piemonte 20/2007, art. 2: "2 ter"; the laws of Trentino-Alto Adige: "(1)"
    assert X.comma_desig({"n": n, "t": "Gli interventi"}) == d


@pytest.mark.parametrize("n", ["1)", "a.", "\"6 bis.", "4 bis 1.", "(Omissis)", "(1", "70voti."])
def test_a_point_of_a_list_or_a_quoted_comma_is_not_a_comma(n):
    assert X.comma_desig({"n": n, "t": "Gli interventi"}) is None


def test_a_comma_told_before_its_article_with_no_preposition_is_read():
    # "ai sensi della lettera a) comma 1, articolo 73, del d.lgs. 118/2011"
    assert _told("ai sensi della lettera a) comma 1, articolo 73, del decreto") == ["73, 1"]
    assert _told("di cui al 1° comma, art. 3;") == _told("di cui al 1 comma art. 3;") == ["3, 1"]
    # not where it may be of the article before it, or of none
    assert _told("dell'art. 5, lettera b), comma 2, art. 6 del decreto") == ["5, 2", "6"]
    assert _told("si applica il secondo comma\nArt. 3 Norma finale") == ["3"]
    assert _told("nel comma 1, art. 3, comma 2") == ["3, 2"]


def test_a_comma_with_a_roman_number_is_read():
    # "art. 1 - II comma - della L.R. n. 1" was article 1 of the law that says so
    assert _told("ai sensi del II comma dell'art. 47") == ["47, 2"]
    assert _told("ai sensi del I e II comma dell'art. 50") == _told("il I e il II comma dell'art. 50") == ["50, 1", "50, 2"]
    assert _told("dell'art. 31, IV comma, dello Statuto") == ["31, 4"]
    assert _named("dell'articolo 2 - II comma - della legge 6 agosto 1975, n. 427") == [("2", 2, "legge:1975-08-06;427")]


def test_what_stands_before_a_comma_is_not_a_comma():
    # l. 136/1999, art. 15: the number of a law was read as the first of two commi; d.P.R. 297/1997, art. 18: "e dell'articolo 16" adds an article
    assert _told("della legge n. 828, e dal secondo comma dell'articolo 23") == ["23, 2"]
    assert _told("dell'art. 5, e dal secondo comma dell'articolo 23") == ["5", "23, 2"]
    assert _told("al comma 2, lettere a) e b), e dell'articolo 16") == ["16"]
    assert _told("al comma 2, lettere a) ed e), dell'articolo 16") == ["16, 2"]


def test_the_articles_that_go_on_after_the_commi_of_the_first():
    # d.P.C.M. 226/2010, art. 3: articles 40-bis to 49 were not read, and then read as commi of article 40
    assert _told("gli articoli 40, commi 3-ter, 3-sexies, 40-bis, 43, 47-bis e 49 del decreto") == [
        "40, 3-ter", "40, 3-sexies", "40-bis", "43", "47-bis", "49"]
    assert _told("degli articoli 43, commi 4 e 71, del decreto") == ["43, 4", "71"]
    assert _told("dell'articolo 1, commi 4 e 71, del decreto") == ["1, 4", "1, 71"]
    # d.l. 124/2019, art. 40: commi whose numbers are above the article's from the first
    assert _told("agli articoli 9, commi 28 e 29, e 6, commi 7, 11 e 13, del decreto") == ["9, 28", "9, 29", "6, 7", "6, 11", "6, 13"]
    assert _told("agli articoli 9, commi 28 e 29, e 6, comma 7, del decreto") == ["9, 28", "9, 29", "6, 7"]


def test_the_commi_of_the_next_article_are_not_of_the_one_before():
    # "i commi 2, 3 e 4" were given to article 232
    assert _told("il comma 1 dell'articolo 232, i commi 2 e 4 dell'articolo 233") == ["232, 1", "233, 2", "233, 4"]
    assert _told("l'articolo 4 e il comma 3 dell'articolo 5") == ["4", "5, 3"]
    assert _told("l'articolo 4, comma 1, e il comma 3 dell'articolo 5") == ["4, 1", "5, 3"]


def test_every_comma_of_a_list_is_read():
    # of "commi 1, 4, 5 e 6" only the first was looked at
    assert _told("dell'articolo 1, commi 1, 4, 5 e 6") == ["1, 1", "1, 4", "1, 5", "1, 6"]
    assert _told("dei commi 1, 4-bis e 5 dell'articolo 1") == ["1, 1", "1, 4-bis", "1, 5"]
    assert _told("all'articolo 8, secondo e terzo comma") == _told("all'articolo 8, 2° e 3° comma") == ["8, 2", "8, 3"]
    assert _told("nel secondo e terzo comma dell'articolo 36") == ["36, 2", "36, 3"]
    assert _told("dell'articolo 9, comma 1, lettera a), e comma 3") == ["9, 1", "9, 3"]
    assert _told("dell'articolo 1, comma 2, e dell'articolo 3, commi 4 e 5") == ["1, 2", "3, 4", "3, 5"]
    assert _told("a norma dell'art. 3, commi 3/bis e 4") == ["3, 3-bis", "3, 4"]
    assert _told("degli articoli 71, commi 1, 2 e da 4 a 6, 72, comma 3") == ["71, 1", "71, 2", "72, 3"]
    # a range is one item, and a number of something else is no comma
    assert _told("dell'articolo 71, commi da 1 a 5") == ["71, 1"]
    assert _told("dei commi da 1 a 5 dell'articolo 71") == ["71, 1"]
    assert _told("dell'articolo 9, commi 1 e 2, 30 giorni prima") == ["9, 1", "9, 2"]
    assert _told("dell'articolo 9, commi 1 e 2, e 25 per cento") == ["9, 1", "9, 2"]
    assert _told("dell'articolo 9, commi 4 e 5, 2 e 3") == ["9, 4", "9, 5"]
    # a list is closed by its "e": art. 240-ter of the criminal code cites article 12-bis after the commi of article 12
    assert _told("all'articolo 12, commi 1, 3 e 3-ter, 12-bis del testo unico")[:3] == ["12, 1", "12, 3", "12, 3-ter"]
    assert "12, 12-bis" not in _told("all'articolo 12, commi 1, 3 e 3-ter, 12-bis del testo unico")
    # "comma 1, 2 e 3" may go on with articles
    assert _told("dell'articolo 9, comma 1, 2 e 3") == ["9, 1"]


def test_the_ordinal_of_a_comma_is_not_an_article():
    # "art. 29, 2° comma" was art. 29 with no comma, and art. 2 (#18)
    assert _articles("a norma dell'art. 29, 2° comma.") == [("29", 2)]
    assert _articles("a norma dell'art. 29, 2º comma.") == [("29", 2)]
    assert _articles("a norma dell'art. 29 2° comma.") == [("29", 2)]
    assert _articles("di cui all'art. 5, 1° comma, ed alle proposte di cui al 3° comma dello stesso articolo") == [("5", 1)]
    # as the words are read
    assert _articles("a norma dell'art. 29, secondo comma.") == _articles("a norma dell'art. 29, comma 2.") == [("29", 2)]


def test_ordinals_of_several_commi_or_of_another_division_are_not_articles():
    assert _articles("a norma dell'art. 29, 2° e 3° comma.") == [("29", 2)]
    assert _articles("a norma dell'art. 7, 2°, 3° e 4° comma.") == [("7", 2)]
    assert _articles("a norma dell'art. 29, 2° capoverso.") == [("29", None)]
    assert _articles("a norma dell'art. 29, 1° e 2° periodo.") == [("29", None)]
    assert _articles("all'art. 3, 1ª parte.") == [("3", None)]
    # the comma of two articles is of neither, with signs as with words
    assert _articles("a norma degli artt. 29 e 30, 2° comma.") == [("29", None), ("30", None)]
    assert _articles("a norma degli artt. 29 e 30, secondo comma.") == [("29", None), ("30", None)]


def test_an_article_written_with_the_ordinal_sign_is_still_an_article():
    assert _articles("a norma dell'art. 1° della presente legge.") == [("1", None)]
    assert _articles("a norma degli artt. 2, 3 e 4.") == [("2", None), ("3", None), ("4", None)]
    assert _articles("a norma degli artt. 12 e 13° della presente legge.") == [("12", None), ("13", None)]
    assert _articles("a norma degli artt. 12, 13° del titolo e 14° comma") == [("12", None), ("13", None)]


def test_an_article_written_with_a_slash_before_bis_is_the_bis():
    # "articoli 36 e 36/bis" was art. 36 twice (#18)
    assert _articles("agli articoli 36 e 36/bis.") == _articles("agli articoli 36 e 36-bis.") == [("36", None), ("36-bis", None)]
    assert _articles("a norma dell'articolo 36/bis.") == [("36-bis", None)]
    assert _articles("a norma dell'articolo 5 / ter.") == [("5-ter", None)]
    assert _articles("a norma dell'articolo 314/2.") == [("314/2", None)]


def _commi(t):
    """As _articles, with the comma whole: [(article, (number, rank of its Latin word))]."""
    old = R.IX
    R.IX = {"acts": {}, "by_dn": {}, "by_kyn": {}}
    try:
        ctx = R.Ctx({"key": "legge:2000-02-02;7", "date": "2000-02-02"}, 0, {}, set())
        return [(DG.show(tuple(r["d"])), r["comma"]) for r in R.extract(ctx, 0, t, []) if not r.get("also")]
    finally:
        R.IX = old


def test_of_several_commi_the_first_is_kept_with_words_as_with_signs_and_numbers():
    # with words it was the last: "secondo e terzo comma" was comma 3 (#27)
    assert _articles("a norma dell'art. 29, secondo e terzo comma.") == [("29", 2)]
    assert _articles("a norma dell'art. 29, primo, secondo e quarto comma.") == [("29", 1)]
    assert _articles("a norma dell'art. 29, 2° e 3° comma.") == [("29", 2)]
    assert _articles("a norma dell'art. 29, commi 2 e 3.") == [("29", 2)]
    assert _articles("a norma dell'art. 29, commi secondo e terzo.") == [("29", 2)]
    # one comma, and a division of it
    assert _articles("a norma dell'art. 29, terzo comma.") == [("29", 3)]
    assert _articles("a norma dell'art. 29, terzo comma, secondo periodo.") == [("29", 3)]
    assert _articles("a norma dell'art. 29, secondo periodo, terzo comma.") == [("29", 3)]


def test_a_list_of_articles_goes_on_after_the_commi_of_one():
    # the list stopped at the commi, and art. 30 was not read (#27)
    assert _articles("a norma degli artt. 29, secondo e terzo comma, e 30.") == [("29", 2), ("30", None)]
    assert _articles("a norma degli artt. 29, 2° e 3° comma, e 30.") == [("29", 2), ("30", None)]
    assert _articles("a norma degli artt. 29, comma 2, e 30.") == [("29", 2), ("30", None)]
    assert _articles("a norma degli articoli 22, commi 3 e 4, e 22-bis, comma 1.") == [("22", 3), ("22-bis", 1)]
    assert _articles("a norma degli articoli 3, 2° e 3° comma, 4 e 8.") == [("3", 2), ("4", None), ("8", None)]
    assert _articles("a norma degli articoli 12, commi 1 e 3, 12-bis e 14, comma 2.") == [
        ("12", 1), ("12-bis", None), ("14", 2)]
    # a number that does not go up is still a comma of the article before
    assert _articles("a norma dell'articolo 29, commi 2, 3 e 7.") == [("29", 2)]
    assert _articles("a norma dell'articolo 29-sexies, comma 9-bis, 9-bis.1.") == [("29-sexies", 9)]
    # the comma of two articles is of neither, with signs as with words, and the list goes on after it
    assert _articles("a norma degli artt. 29 e 30, 2° comma.") == [("29", None), ("30", None)]
    assert _articles("a norma degli artt. 29 e 30, secondo comma, e 31.") == [("29", None), ("30", None), ("31", None)]
    # an article with its own "articolo" is a reference of its own, as before
    assert _articles("a norma dell'articolo 4, commi 1 e 2, e dell'articolo 29, comma 3.") == [("4", 1), ("29", 3)]
    # a number before running words is not an article
    assert _articles("a norma dell'articolo 29, comma 2, e 25 per cento del totale.") == [("29", 2)]
    assert _articles("a norma dell'articolo 29, comma 2, 60 giorni dopo.") == [("29", 2)]


def test_the_commi_of_one_article_go_on_after_a_division_of_one_of_them():
    # "commi 1, lettere a) e b), 2, 3": the letters are of comma 1 and the commi go on; they were articles 2, 3 (#27)
    assert _articles("derivante dall'articolo 1, commi 1, lettere a) e b), 2, 3, 4, 5, e 7, del presente decreto.") == [
        ("1", 1)]
    assert _articles("previsto dall'articolo 3, commi 1, 2, 5, 6, primo periodo, 7, 8 e 9, del presente decreto.") == [
        ("3", 1)]
    assert _articles("a norma dell'articolo 2, commi 1, lettera a), 4 e 5.") == [("2", 1)]
    assert _articles("a norma degli articoli 2, commi 1, lettera a), 4 e 5, 6 e 7.") == [
        ("2", 1), ("6", None), ("7", None)]
    # one comma is closed by its number, and what follows its letters is the list of articles
    assert _articles("a norma degli articoli 2, comma 1, lettere a) e b), 6 e 7.") == [("2", 1), ("6", None), ("7", None)]
    assert _articles("a norma degli articoli 83, commi 3 e 4, 85, comma 2, e 86, comma 1.") == [
        ("83", 3), ("85", 2), ("86", 1)]
    # a number with a comma of its own is an article, also where the commi before it were not closed
    assert _articles("a norma degli articoli 2, commi 1, lettera a), e 3, comma 2.") == [("2", 1), ("3", 2)]
    assert _articles("previste dagli articoli 103, commi 1, 6, 7, 8 e 104, comma 1.") == [("103", 1), ("104", 1)]
    assert _articles("a norma degli articoli 2, commi 1, lettere a), b), 3, comma 2, 4 e 5.") == [
        ("2", 1), ("3", 2), ("4", None), ("5", None)]
    # the sentence of a comma has its ordinal before it, and the number after it is the next comma
    assert _articles("a norma degli articoli 3, commi 5, 6, primo periodo, e 7, 8 e 9.") == [
        ("3", 5), ("8", None), ("9", None)]


def test_after_one_article_a_number_is_another_only_with_a_comma_of_its_own():
    # "articolo 1, comma 1, 2 e 3": the words announce one article, and the numbers after its comma are as often
    # its commi as other articles (#27)
    assert _articles("gli sgravi di cui all'articolo 1, comma 1, 2 e 3, del presente decreto.") == [("1", 1)]
    assert _articles("a norma dell'articolo 1, commi 53, 218 e 219, e 360, della presente legge.") == [("1", 53)]
    assert _articles("(articolo 1, comma 126, 128, 129, 130, della presente legge)") == [("1", 126)]
    assert _articles("nei casi di cui all'art. 41, secondo comma, e 52, il ricorso ha effetto.") == [("41", 2)]
    # with a comma of its own it is an article, and the list of articles goes on from it
    assert _articles("a norma dell'articolo 310, comma 1, 310-bis, comma 1, e 311.") == [
        ("310", 1), ("310-bis", 1), ("311", None)]
    assert _articles("a norma dell'art. 3, secondo comma, e 6, settimo comma.") == [("3", 2), ("6", 7)]
    assert _articles("a norma dell'art. 17, comma 1, 19, 21, ultimo comma, e 84, primo comma.") == [
        ("17", 1), ("21", None), ("84", 1)]
    assert _articles("a norma dell'articolo 22, comma 4, 46 e 47, comma 2.") == [("22", 4), ("47", 2)]
    # "articoli" announce several, and so do two articles read before the comma
    assert _articles("a norma degli articoli 1, comma 1, 2 e 3.") == [("1", 1), ("2", None), ("3", None)]
    assert _articles("a norma dell'art. 7 e 8, comma 2, 9 e 11.") == [("7", None), ("8", None), ("9", None), ("11", None)]


def test_the_sentences_of_a_comma_do_not_close_the_list_of_commi():
    # "commi 1, primo e secondo periodo, 2, 3 e 4": the "e" joins the sentences, and the commi go on (#27)
    assert _articles("a norma degli articoli 1, commi 1, primo e secondo periodo, 2, 3 e 4, e 5.") == [
        ("1", 1), ("5", None)]
    assert _articles("a norma degli articoli 4, commi 4, primo periodo, 5, 5-bis, 5-ter, primo e secondo periodo, "
                     "6 e 7, e 60.") == [("4", 4), ("60", None)]
    # commi written as ordinals are closed by their "e"
    assert _articles("a norma degli articoli 1, commi terzo, quarto e sesto, 2-bis e 3.") == [
        ("1", 3), ("2-bis", None), ("3", None)]


def test_a_slash_before_the_latin_word_of_a_comma():
    # "comma 3/bis" was comma 3 (#27)
    assert _commi("a norma dell'art. 3, comma 3/bis.") == _commi("a norma dell'art. 3, comma 3-bis.") == [("3", (3, 2))]
    assert _commi("a norma dell'art. 3, commi 3/bis e 4.") == _commi("a norma dell'art. 3, commi 3-bis e 4.") == [
        ("3", (3, 2))]
    assert _commi("a norma dell'art. 17, comma 6 / ter, della presente legge.") == [("17", (6, 3))]
    assert _commi("a norma dell'art. 3, comma 3.") == [("3", (3, 1))]


def test_an_ordinal_of_a_comma_written_with_a_dot_or_as_a_plain_number():
    # l.r. Sardegna 50/1976 "1.o e 2.o comma", l.r. Umbria 9/1997 "10 comma": the ordinal was an article (#27)
    for t, want in [("all'articolo 5, 1.o e 2.o comma, della presente legge", [("5", 1)]),
                    ("all'articolo 5, 2.° comma, della presente legge", [("5", 2)]),
                    ("all'art. 10, 10 comma, della presente legge", [("10", 10)]),
                    ("all'art. 9, 7 comma della presente legge", [("9", 7)]),
                    ("all'art. 39, 1 e 11 comma, della presente legge", [("39", 1)]),
                    ("agli articoli 5, 2 comma, e 7, 3 comma, della presente legge", [("5", 2), ("7", 3)]),
                    ("agli articoli 5, comma 1, 7, 3 comma, e 9 della presente legge", [("5", 1), ("7", 3), ("9", None)]),
                    ("agli articoli 5, 7, 2 comma, della presente legge", [("5", None), ("7", None)]),
                    # a comma with its number after it is the comma of the article before it
                    ("agli articoli 5, 7 comma 3, della presente legge", [("5", None), ("7", None)]),
                    ("agli articoli 5 e 7 comma secondo, della presente legge", [("5", None), ("7", None)]),
                    ("agli articoli 5, comma 1, 7 comma 3, della presente legge", [("5", 1), ("7", 3)])]:
        assert _articles(t) == want, t
    # and a comma said another way than by a digit is said all the same: d.P.R. 114/2001 art. 23 "68 commi da 1 a 8",
    # l.r. Abruzzo 12/2016 "640 comma II", l. 283/2005 "comma (1)", l.r. Toscana 37/1994 "comma n. 3"
    for said in ("commi da 1 a 8", "comma II", "comma (1)", "comma n. 3", "commi nn. 1 e 2", "commi -3-4", "comma l", "comma a)", "comma b)",
                 "comma f.", "comma due", "comma sedicesimo"):
        assert [a for a, _ in _articles(f"agli articoli 5, 7 {said}, della presente legge")] == ["5", "7"], said
    assert _articles("agli articoli 5, 7 comma a della presente legge") == [("5", None), ("7", None)]
    for said in ("comma (1)", "comma n. 3", "comma b)"):
        assert [a for a, _ in _articles(f"agli articoli 5, comma 1, 7 {said}, della presente legge")] == ["5", "7"], said
    # what follows an ordinal is not a number of the comma: "10 comma - della legge", "3 comma lett. d)", "1 comma) che"
    for then in (" - della presente legge", " lett. d) della presente legge", ") della presente legge", " e dell'allegato",
                 " dell'allegato", " la Regione concede"):
        assert _articles(f"all'art. 10, 3 comma{then}") == [("10", 3)], then


def test_an_ordinal_of_a_comma_written_without_the_sign_or_with_a_space():
    # "2o comma", "2^ comma" and "2° c." were art. 29 with no comma, and art. 2 (#27)
    for words in ("2o comma", "2^ comma", "2° c.", "2° co.", "2º c.", "2 ° comma", "2°comma", "2 º comma"):
        assert _articles(f"a norma dell'art. 29, {words}, della presente legge.") == [("29", 2)], words
        assert _articles(f"a norma dell'art. 29, {words}.") == [("29", 2)], words
    assert _articles("a norma dell'art. 29, 2o e 3o comma.") == [("29", 2)]
    assert _articles("a norma degli artt. 29, 2o comma, e 30.") == [("29", 2), ("30", None)]
    # "o" between two articles is "or", and "c" after a number is a letter
    assert _articles("a norma degli artt. 2 o 3 della presente legge.") == [("2", None), ("3", None)]
    assert _articles("a norma dell'art. 5, lettera c.") == [("5", None)]


def _links(t, *pieces, after="", twice=False):
    """The references read in t, where each of pieces is a link: its words, or (words, address). The
    links follow one another in t, the first after the words given. twice: the source gives each link twice."""
    tags, at = [], t.index(after) + len(after)
    for p in pieces:
        words, href = p if isinstance(p, tuple) else (p, _TO_LAW5)
        s = t.index(words, at)
        at = s + len(words)
        tags += [[s, at, href]] * (2 if twice else 1)
    return _read(t, tags)


def test_a_link_cut_in_pieces_is_one_reference():
    # a source may cut one link in two or three, each piece with the same address: the preposition and
    # the name, or the name and the full stop after it. Read piece by piece, the act was cited two or three times
    t = "Si applicano le disposizioni della legge 10 gennaio 1990, n. 5."
    whole = [(_LAW5, "tag-act", _NAME5)]
    assert _links(t, _NAME5) == whole
    assert _links(t, _NAME5, ".") == whole
    assert _links(t, " ", _NAME5, ".", after="della") == whole
    assert _links(t, "della", _NAME5) == [(_LAW5, "tag-act", "della " + _NAME5)]
    assert _links(t, "legge", "10 gennaio 1990, n. 5") == whole
    # the Tuscan files give some links twice. Of a cut link they give one piece twice and the other once
    # ("della" once, the name twice); every piece twice is in none of the saved files, and is read the same way
    assert _links(t, _NAME5, twice=True) == whole
    s = t.index("della")
    name = [s + 6, s + 6 + len(_NAME5), _TO_LAW5]
    assert _read(t, [[s, s + 5, _TO_LAW5], name, name]) == [(_LAW5, "tag-act", "della " + _NAME5)]
    assert _links(t, "legge", "10 gennaio 1990, n. 5", twice=True) == whole
    assert _links(t, _NAME5, ".", twice=True) == whole
    # a name broken where a line ends
    t = "Si applicano le disposizioni della legge 10 gennaio 1990,\nn. 5."
    assert _links(t, "legge 10 gennaio 1990,", "n. 5") == [(_LAW5, "tag-act", "legge 10 gennaio 1990,\nn. 5")]


def test_the_pieces_of_a_link_come_in_any_order():
    t = "Si applicano le disposizioni della legge 10 gennaio 1990, n. 5."
    s = t.index("legge")
    first, second = [s, s + 5, _TO_LAW5], [s + 6, s + len(_NAME5), _TO_LAW5]
    assert _read(t, [second, first]) == [(_LAW5, "tag-act", _NAME5)]
    # and two links with words between them are two in any order
    t = "Le disposizioni della l. 5/1990 si applicano alle domande presentate ai fini della medesima l. 5/1990."
    s, s2 = t.index("l. 5/1990"), t.rindex("l. 5/1990")
    assert _read(t, [[s2, s2 + 9, _TO_LAW5], [s, s + 9, _TO_LAW5]]) == [(_LAW5, "tag-act", "l. 5/1990")] * 2


def test_two_links_to_one_act_with_more_than_a_blank_between_them_are_two_references():
    two = [(_LAW5, "tag-act", "l. 5/1990")] * 2
    t = "Le disposizioni della l. 5/1990 si applicano alle domande presentate ai fini della medesima l. 5/1990."
    assert _links(t, "l. 5/1990", "l. 5/1990") == two
    # two items of a list name the act twice
    assert _links("Sono abrogate:\n- l. 5/1990;\n- l. 5/1990.", "l. 5/1990", "l. 5/1990") == two
    # and so do an act and its other name in brackets, or a short name and the full one after a colon
    t = "Si applica la legge 10 gennaio 1990, n. 5 (l. 5/1990)."
    assert _links(t, _NAME5, "l. 5/1990") == [(_LAW5, "tag-act", _NAME5), (_LAW5, "tag-act", "l. 5/1990")]
    t = "Nella presente legge si intende per:\na) l. 5/1990: legge 10 gennaio 1990, n. 5;"
    assert _links(t, "l. 5/1990", _NAME5) == [(_LAW5, "tag-act", "l. 5/1990"), (_LAW5, "tag-act", _NAME5)]
    # two links that touch are two where their addresses differ
    t = "Si applicano la legge n. 5 del 1990, la legge n. 8 del 1991."
    assert _links(t, "legge n. 5 del 1990", (", ", "/akn/it/act/legge/stato/1991-03-01/8/!main")) == [
        (_LAW5, "tag-act", "legge n. 5 del 1990"), ("legge:1991-03-01;8", "tag-act", ", ")]


def test_a_cut_link_is_read_as_the_whole_link_is():
    # after "convertito ... dalla" the decree is meant and the link of the converting law is not read:
    # cut in two, its second piece no longer followed those words and was read
    t = "Resta fermo il decreto-legge n. 9 del 1989, convertito, con modificazioni, dalla legge 10 gennaio 1990, n. 5."
    assert _links(t, _NAME5) == []
    assert _links(t, "legge 10 gennaio", "1990, n. 5") == []
    # the next item of a list is no piece of that link, and is read
    t = ("Sono abrogati:\n- decreto-legge n. 9 del 1989, convertito, con modificazioni, dalla legge 10 gennaio 1990, n. 5;\n"
         "- legge 10 gennaio 1990, n. 5.")
    assert _links(t, _NAME5, _NAME5) == [(_LAW5, "tag-act", _NAME5)]
    # a link that stands round a cited article is that article's. Cut after "articolo", the piece that holds
    # only that word was read as a second reference, to the act; cut before "della" it was read right, and still is
    t = "Si applica l'articolo 3, terzo comma, della legge 10 gennaio 1990, n. 5."
    assert [r[2] for r in _links(t, "articolo 3, terzo comma, della " + _NAME5)] == ["3"]
    assert [r[2] for r in _links(t, "articolo", "3, terzo comma, della " + _NAME5)] == ["3"]
    assert [r[2] for r in _links(t, "articolo 3, terzo comma,", "della " + _NAME5)] == ["3"]


def test_a_link_on_the_name_of_an_act_belongs_to_the_article_before_it():
    # "articolo 3 [della][legge ..., n. 5][.]": the article took its act from one piece, and what was left over was
    # read as a reference to the act. The words name the act and the link names the same one: they are one
    # reference, however the source cut the link or gave it twice (#15)
    t = "Si applica l'articolo 3 della legge 10 gennaio 1990, n. 5."
    one = [(_LAW5, "tag+text", "3")]
    for pieces in ((_NAME5,), (_NAME5, "."), ("della", _NAME5), ("della", _NAME5, "."), ("della", "legge", "10 gennaio 1990, n. 5"),
                   ("della " + _NAME5,)):
        for twice in (False, True):
            assert _links(t, *pieces, twice=twice) == one, (pieces, twice)
    assert _links(t, "legge", "n. 5") == one  # two links on one name, with words not linked between them
    # a link to the same act further on is a reference of its own
    t = "Si applica l'articolo 3 della legge 10 gennaio 1990, n. 5, e resta ferma la l. 5/1990."
    assert _links(t, _NAME5, "l. 5/1990") == one + [(_LAW5, "tag-act", "l. 5/1990")]
    # so is a link to another act that stands on the words
    to8 = "/akn/it/act/legge/stato/1991-03-01/8/!main"
    assert _links("Si applica l'articolo 3 della predetta legge 10 gennaio 1990, n. 5.", (_NAME5, to8)) == [
        (_LAW5, "text", "3"), ("legge:1991-03-01;8", "tag-act", _NAME5)]
    # an act that is not in the corpus: the words confirm nothing
    assert _links("Si applica l'articolo 3 della legge 3 marzo 1992, n. 9.",
                  ("legge 3 marzo 1992, n. 9", "/akn/it/act/legge/stato/1992-03-03/9/!main")) == [(R.OUTSIDE, "tag", "3")]
    # the act a list hangs on, whose link runs past the words that name it up to the colon
    t = "Sono abrogate le seguenti disposizioni della legge 10 gennaio 1990, n. 5, sui comuni:\na) articolo 2;\nb) articolo 3;"
    assert _links(t, _NAME5 + ", sui comuni")[:2] == [(_LAW5, "lead-in", "2"), (_LAW5, "lead-in", "3")]


def test_the_act_that_approved_a_text_is_read_in_the_plural_and_after_col():
    # "Approvato con" was read, "approvato col" and "approvate con" were not, and the act after them was lost (#45)
    post, rules = "regio.decreto:1936-02-27;645", "decreto.legislativo:1989-07-28;271"
    def read(t, day="1995-02-02"):
        old = R.IX
        R.IX = {"acts": dict.fromkeys([post, rules, _LAW5, "decreto.del.presidente.della.repubblica:1973-03-29;156"]), "by_dn": {}, "by_kyn": {}}
        try:
            return [(r["d"][0], r["key"]) for r in R.extract(R.Ctx({"key": f"legge:{day};7", "date": day}, 0, {}, set()), 0, t, []) if r["d"]]
        finally:
            R.IX = old
    # l. 35/1949, art. 4: read as the postal code of 1973
    code = "agli articoli 304 e 334 del Codice postale e delle telecomunicazioni, approvato {} regio decreto 27 febbraio 1936, n. 645"
    for said in ("col", "con", "con il"):
        assert read(code.format(said), "1949-01-26") == [(304, post), (334, post)], said
    # l. 633/1941, art. 171-sexies: read as the code of criminal procedure
    norms = "dell'articolo 83 delle norme di attuazione, di coordinamento e transitorie del codice di procedura penale, {} decreto legislativo 28 luglio 1989, n. 271"
    for said in ("approvate con", "approvate col", "emanate con", "emanate col", "adottate con", "adottate col", "recate dal"):
        assert read(norms.format(said)) == [(83, rules)], said
    # d.P.R. 646/1958: "approvati", of the laws of the testo unico
    laws = "dell'articolo 100 del testo unico delle leggi sulla istruzione superiore, approvati {} regio decreto 27 febbraio 1936, n. 645"
    for said in ("con", "col"):
        assert read(laws.format(said)) == [(100, post)], said
    # the name of a second text stands between: the act follows it
    for said in ("recate dal regolamento di cui al", "approvate con regolamento emanato con", "recata dal testo unico approvato col"):
        assert read(f"dell'articolo 3 delle norme {said} regio decreto 27 febbraio 1936, n. 645") == [(3, post)], said
    law = "dell'articolo 3 {} legge 10 gennaio 1990, n. 5"
    for said in ("delle norme recate dalla", "delle norme approvate dalla", "del regolamento approvato con la", "del testo unico approvato colla", "della disciplina recata dalla"):
        assert read(law.format(said)) == [(3, _LAW5)], said
    # nor is a text with another article between the two: a source line of d.l.lgt. 1399/1917, art. 223
    t = "Art. 204 testo unico - Art. 20 norme approvate con legge 10 gennaio 1990, n. 5 - Art. 2 legge 10 gennaio 1990, n. 5."
    assert [n for n, k in read(t) if k == _LAW5] == [20, 2]
    # a text approved by a body, or under a law, is not of the act named after it
    for said in ("delle norme approvate dal Consiglio ai sensi della", "delle norme emanate ai sensi della"):
        assert read(law.format(said)) != [(3, _LAW5)], said


def test_the_first_item_of_a_list_is_of_the_act_the_list_hangs_on():
    # d.lgs. 192/2005: "Sono abrogate le seguenti norme della legge 9 gennaio 1991, n. 10: a) l'articolo 4 ...; b) ...". The
    # items after the first were read so, and the first as an article of the citing law (#48)
    act = f"Sono abrogate le seguenti disposizioni della {_NAME5}:"
    for t in (f"{act}\na) articolo 2;\nb) articolo 3;", f"{act}\na) l'articolo 2, comma 1;\nb) l'articolo 3;", f"{act}\na)  articolo 2;\n b) articolo 3;"):
        assert _links(t) == [(_LAW5, "lead-in", "2"), (_LAW5, "lead-in", "3")], t
    # the list that an item belongs to is its own, not one before it
    t = f"{act}\na) articolo 2;\nb) articolo 3.\nSi applicano inoltre:\na) articolo 4;\nb) articolo 5."
    assert [(k, n) for k, _, n in _links(t)] == [(_LAW5, "2"), (_LAW5, "3"), (R.SELF, "4"), (R.SELF, "5")]
    # an item that is no more than its words, and a list with no act before it
    assert [k for k, *_ in _links(f"{act}\na) sono fatti salvi gli atti di cui all'articolo 2.")] == [R.SELF]
    assert [k for k, *_ in _links("Sono abrogate le seguenti disposizioni:\na) articolo 2;")] == [R.SELF]


def test_a_list_hangs_on_the_act_and_not_on_those_its_title_or_its_amendments_name():
    # l. 96/2012: "le seguenti disposizioni della legge 10 dicembre 1993, n. 515, come da ultimo modificata dalla
    # presente legge: a) articolo 7, ...". The last act before the colon was taken for the one of the list (#48)
    other = "legge 3 marzo 1995, n. 30"
    for tail in (f" (Attuazione della {other})", f", come modificata dalla {other}", ", come da ultimo modificata dalla presente legge",
                 f" (Norme sui rifiuti: attuazione della {other}) da ultimo modificata dalla {other} e come attuata "
                 f"dall'articolo 3 della {other}"):
        t = f"Si applicano le seguenti disposizioni della {_NAME5}{tail}:\na) articolo 2;\nb) articolo 3;"
        assert _links(t)[-2:] == [(_LAW5, "lead-in", "2"), (_LAW5, "lead-in", "3")], t
    # l. 43/1995, art. 5, l.r. Abruzzo 44/2014, art. 6, l. 228/2012, art. 1, d.lgs. 507/1999, art. 66
    for t in (f"previste dalla {_NAME5}, e successive modificazioni:", f"della {_NAME5} (Norme sui rifiuti) e successive modifiche ed integrazioni:",
              f"della {_NAME5} \"Norme sui rifiuti\", modificata dalla {other}, e s.m.i.:", f"Alla {_NAME5}, convertita, con modificazioni, dalla {other}:",
              f"La {_NAME5}, convertita dalla {other}, e' cosi' modificata:",
              f"La {_NAME5}, modificata da ultimo con la {other}, e' modificata come segue:", f"della {_NAME5}, modificata dagli articoli 3 e 4 della {other}:",
              f"della {_NAME5}, come sostituita dall'articolo 1, commi 3 e 4, della {other}, e successivamente dalla L.R. 3 marzo 1996, n. 7:",
              # l.r. Toscana 74/2004, art. 14
              f"della {_NAME5} da ultimo modificata dalla {other} e come attuata dall' articolo 3 della {other}:",
              f"della {_NAME5}, ss.mm.ii.:", f"della {_NAME5} e ss. mm. e ii.:", f"della {_NAME5}, e successive modificazioni, convertita dalla {other}:",
              f"della {_NAME5}, convertita dalla {other}, e successive modifiche:"):
        assert _links(f"{t}\na) articolo 2;\nb) articolo 3;")[-2:] == [(_LAW5, "lead-in", "2"), (_LAW5, "lead-in", "3")], t
    # an act named before the one of the list is not its act
    for head in (f"In attuazione della {other}, come modificata dalla presente legge, si applicano le seguenti disposizioni",
                 f"Ai sensi della {other}, modificata dalla presente legge, sono abrogati gli articoli",
                 f"Ai fini della {other} (Norme sui rifiuti) si applicano le norme",
                 f"Si applica la {other}, come modificata dalla presente legge. Sono abrogati, nell'ambito", f"In attuazione della {other}, sono abrogate le norme",
                 f"In attuazione della {other}, come modificata dalla presente legge, sono abrogati, in tutto,",
                 f"In attuazione della {other}, e successive modificazioni, si applica l'articolo 9",
                 f"Ai fini della {other}, convertita dalla presente legge, i termini indicati nel citato articolo",
                 f"ai sensi della {other}, convertita dalla {other}, e"):
        t = f"{head} della {_NAME5}:\na) articolo 2;"
        assert _links(t)[-1] == (_LAW5, "lead-in", "2"), t
    # nor when the list is of something else: l. 1161/1971, art. 16, "convertito nella legge ..., e' dovuta ...:"
    for t in (f"Ai sensi della {_NAME5}, convertita, con modificazioni, dalla {other}, e' punito chi viola:",
              f"Fermo quanto previsto dalla {_NAME5}, modificata dalla {other}, entrano in vigore dal 1° gennaio 2009:",
              f"Ai sensi della {_NAME5}, convertita dalla {other}, per la sottoscrizione dei titoli:",
              f"y) {_NAME5}, convertita con {other}.\n2. Dal 13 gennaio 1996 (art. 10):"):
        assert _LAW5 not in {k for k, how, _ in _links(f"{t}\na) articolo 2;") if how == "lead-in"}, t


def test_the_link_of_an_act_that_a_conjunction_adds_is_read():
    # d.lgs. 58/1998: "negli articoli 30 e 30-bis e nel decreto legislativo 19 agosto 2005, n. 190". The articles are not
    # of that act, and its link was lost with them (#48)
    for t in (f"i principi stabiliti negli articoli 30 e 31 e nella {_NAME5}.", f"di cui all'articolo 30 e alla {_NAME5}.",
              f"previste dall'articolo 30 nonché dalla {_NAME5}."):
        got = _links(t, _NAME5)
        assert got[-1] == (_LAW5, "tag-act", _NAME5) and {k for k, *_ in got[:-1]} == {R.UNRES}, t
    # an article that takes its act from the link still uses it up
    got = _links(f"dell'articolo 3, comma 1, e dell'articolo 4 della {_NAME5}.", _NAME5)
    assert [(k, n) for k, _, n in got] == [(R.UNRES, "3"), (_LAW5, "4")]


def test_the_link_an_article_does_not_start_on_belongs_to_it_too():
    # "della predetta [legge ...]", "della[ legge ...]": the words were read and the link was not marked as theirs
    for t, name in (("Si applica l'articolo 3 della predetta legge 10 gennaio 1990, n. 5.", _NAME5),
                    ("Si applica l'articolo 3 della legge 10 gennaio 1990, n. 5.", " " + _NAME5)):
        assert [r[0] for r in _links(t, name)] == [_LAW5], t
    # the law named before the article and linked there is another reference
    t = "La legge 10 gennaio 1990, n. 5, si applica; vale l'articolo 3 della predetta legge 10 gennaio 1990, n. 5."
    assert len(_links(t, _NAME5)) == 2


def test_an_article_read_by_its_link_alone_is_read_with_the_words_after_it():
    # reg. Puglia 3/2004, art. 6: "allart.[10] della [l.r. n.42/80.]", an apostrophe lost in the source
    t = "Si applica allart.3 della legge 10 gennaio 1990, n. 5."
    s, n = t.index("3"), t.index("legge")
    assert [r[:2] for r in _read(t, [[s, s + 1, _TO_LAW5 + "#art_3"], [n, n + len(_NAME5), _TO_LAW5]])] == [(_LAW5, "tag+text")]
    assert [r[0] for r in _articles("Allart. 1, dellart. 3, comma 2, dallart. 6, sullart. 7 e nellarticolo 4; il quart. 5 no.")] == ["1", "3", "6", "7", "4"]


def _chained(t, own=range(1, 6), there=(3, 7, 8, 9), quoted=(), status="live"):
    """The references read in t, a comma of l. 7/2000, which has the articles own; l. 5/1990 has the articles there."""
    arts = {(n, 0, 0, 0): (False, {(1, 1): False}, "", {}) for n in there}
    act = {"key": "legge:2000-02-02;7", "date": "2000-02-02", "parts": [{"name": "", "articles": [{"d": [n, 0, 0, 0], "c": []} for n in own]}]}
    old = R.IX
    R.IX = {"acts": {_LAW5: X.Act("legge", "1990-01-10", "5", "", status, "", [("", arts, max(there), 0)] if there else [])}, "by_dn": {}, "by_kyn": {}}
    try:
        ctx = R.Ctx(act, 0, {}, set())
        ctx.quoted = {0: list(quoted)}
        return [(r["key"], DG.show(tuple(r["d"]))) for r in R.extract(ctx, 0, t, []) if r["d"]]
    finally:
        R.IX = old


def test_an_article_joined_to_another_is_of_the_same_act_where_it_can_be_of_no_other():
    """l.r. Lazio 13/1984, art. 4: "dall'articolo 532, comma 3 e dall'articolo 536, comma 1 del regolamento regionale n. 1". The act that the last
    article names is that of the one before too, when the citing act has no such article and the act named has it."""
    both = [(_LAW5, "8"), (_LAW5, "9")]
    assert _chained(f"prevista dall'articolo 8, comma 4, e dall'articolo 9, comma 1, della {_NAME5}.") == both
    assert _chained(f"Sono abrogati il comma 5 dell'articolo 8 e l'articolo 9 della {_NAME5}.") == both
    assert _chained(f"all'articolo 7, comma 1, all'articolo 8 e all'articolo 9 della {_NAME5}.") == [(_LAW5, "7"), *both]
    # of an act that is gone the source keeps no articles
    assert _chained(f"prevista dall'articolo 8 e dall'articolo 9 della {_NAME5}.", there=(), status="repealed") == both
    # the citing act has an article 3 too; l. 5/1990 has no article 12; a law is added to the article, and so is not its own
    assert _chained(f"Si applicano il comma 1 dell'articolo 3 e l'articolo 9 della {_NAME5}.") == [(R.UNRES, "3"), (_LAW5, "9")]
    assert _chained(f"prevista dall'articolo 12 e dall'articolo 9 della {_NAME5}.") == [(R.UNRES, "12"), (_LAW5, "9")]
    assert _chained(f"prevista dall'articolo 8 e dalla {_NAME5}.") == [(R.UNRES, "8")]
    assert _chained(f"in deroga al comma 1 del medesimo articolo 8, all'articolo 9 della {_NAME5}.") == [(R.UNRES, "8"), (_LAW5, "9")]
    # between quotation marks an act writes the words of another, whose articles are not its own
    t = f"è sostituito dal seguente: \"prevista dall'articolo 8 e dall'articolo 9 della {_NAME5}\"."
    assert _chained(t, quoted=[(t.index('"'), len(t))]) == [(R.UNRES, "8"), (_LAW5, "9")]
    # nor does an act whose articles are not known tell that it has none
    assert _chained(f"Si applicano il comma 1 dell'articolo 8 e l'articolo 9 della {_NAME5}.", own=()) == [(R.UNRES, "8"), (_LAW5, "9")]


def test_two_articles_told_with_the_same_words_are_of_one_act():
    """l.r. Lazio 27/2006, art. 40: "i principi di cui all'articolo 1, comma 4, ed all'articolo 5 della legge 8 novembre 2000, n. 328". The regional law has
    an article 1 too, and would call it "della presente legge"."""
    both = [(_LAW5, "3"), (_LAW5, "9")]
    assert _chained(f"prevista dall'articolo 3, comma 1, e dall'articolo 9 della {_NAME5}.") == both
    assert _chained(f"prevista dagli articoli 3 e 8 nonché dall'art. 9, comma 2, della {_NAME5}.") == [(_LAW5, "3"), (_LAW5, "8"), (_LAW5, "9")]
    # words that point back, another preposition, an article that l. 5/1990 has not
    assert _chained(f"prevista dal precedente articolo 3 e dall'articolo 9 della {_NAME5}.") == [(R.UNRES, "3"), (_LAW5, "9")]
    assert _chained(f"prevista dall'articolo 3 precedente e dall'articolo 9 della {_NAME5}.") == [(R.SELF, "3"), (_LAW5, "9")]
    assert _chained(f"prevista dall'articolo 3 per i casi dell'articolo 9 della {_NAME5}.")[0][0] in (R.SELF, R.UNRES)
    assert _chained(f"prevista dall'articolo 3, comma 1, e dall'articolo 9 della {_NAME5}.", there=(9,)) == [(R.UNRES, "3"), (_LAW5, "9")]


def test_an_article_is_not_of_the_act_that_a_conjunction_adds():
    # d.l. 376/1975: "ai sensi del citato articolo 1 e della legge 22 ottobre 1971, n. 865": two things are cited (#15)
    for before in ("citato articolo 1 e", "articolo 1, comma 2, nonché", "articolo 1, lettera b), o", "articolo 1, lettere a) ed"):
        t = f"Si provvede ai sensi dell'{before} della {_NAME5}."
        assert _read(t, []) == [(R.UNRES, "chain", "1")], before
        assert _links(t, _NAME5) == [(R.UNRES, "chain", "1"), (_LAW5, "tag-act", _NAME5)], before
    # "lettera e" is a letter, and the preposition "del" of the article's own comma does not end the list
    for before in ("articolo 1, lettera e", "articolo 1, comma 2, lett. e", "articolo 1, lettere c, d, e"):
        t = f"Si provvede ai sensi dell'{before} della {_NAME5}."
        assert _read(t, []) == [(_LAW5, "text", "1")], before
        assert _links(t, _NAME5) == [(_LAW5, "tag+text", "1")], before
    # the act itself, named after a conjunction, takes nothing from the article: it is still this act's
    assert _read("Ai fini dell'articolo 1 e del presente capo.", []) == [(R.SELF, "named", "1")]


def test_a_link_whose_words_do_not_name_its_act_is_not_read_with_them():
    # the words name another act, or none: the act is the link's alone, as before (#15)
    t = "Si applica l'articolo 3 della legge 11 gennaio 1991, n. 6."
    assert [r[:2] for r in _links(t, "legge 11 gennaio 1991, n. 6")] == [(_LAW5, "tag")]
    t = "Si applica l'articolo 3 della predetta norma."
    assert [r[:2] for r in _links(t, "predetta norma")] == [(_LAW5, "tag")]
    assert R.veto({"how": ("tag", 0), "item": (0, 1)}, t, "act-repealed", "") == ("unresolved", "link only")
    assert R.veto({"how": ("tag+text", "text"), "item": (0, 1)}, t, "act-repealed", "") == ("act-repealed", "")


def test_the_link_on_an_article_does_not_undo_the_words_and_the_link_on_the_act():
    # "articolo [3](law 8) della [legge 10 gennaio 1990, n. 5](law 5)": the words and the link after them agree
    t = "Si applica l'articolo 3 della legge 10 gennaio 1990, n. 5."
    s, n = t.index("3"), t.index("legge")
    to8 = "/akn/it/act/legge/stato/1991-03-01/8/!main#art_3"
    assert [r[:2] for r in _read(t, [[s, s + 1, to8], [n, n + len(_NAME5), _TO_LAW5]])] == [(_LAW5, "words>tag")]
    # nor does a link that said another act and was corrected ("="), and one that names the act adds nothing
    for h in ("=" + _LAW5 + "|art_3|law 8", _TO_LAW5 + "#art_3"):
        assert [r[:2] for r in _read(t, [[s, s + 1, h], [n, n + len(_NAME5), _TO_LAW5]])] == [(_LAW5, "tag+text")], h


def test_only_what_stands_between_the_pieces_parts_two_links():
    # the limit of the rule: it does not look at what the pieces hold. Two links to one act with blank
    # space alone between them are read as one: a short name next to the full one, two links that hold
    # their own semicolon or bracket, two links on two lines
    t = "Si applica la legge quadro legge 10 gennaio 1990, n. 5."
    assert _links(t, "legge quadro", _NAME5) == [(_LAW5, "tag-act", "legge quadro " + _NAME5)]
    t = "Sono abrogate: l. 5/1990; l. 5/1990."
    assert _links(t, "l. 5/1990;", "l. 5/1990.") == [(_LAW5, "tag-act", "l. 5/1990; l. 5/1990.")]
    t = "Si applica la legge 10 gennaio 1990, n. 5 (l. 5/1990)."
    assert _links(t, _NAME5, "(l. 5/1990)") == [(_LAW5, "tag-act", _NAME5 + " (l. 5/1990)")]
    t = "Sono abrogate:\nl. 5/1990\nl. 5/1990"
    assert _links(t, "l. 5/1990", "l. 5/1990") == [(_LAW5, "tag-act", "l. 5/1990\nl. 5/1990")]


def test_the_blank_between_two_pieces_is_any_white_space():
    for blank in (" ", "  ", "\t", "\u00a0", "\n", " \n "):
        t = "Si applicano le disposizioni della legge" + blank + "10 gennaio 1990, n. 5."
        words = "legge" + blank + "10 gennaio 1990, n. 5"
        assert _links(t, "legge", "10 gennaio 1990, n. 5") == [(_LAW5, "tag-act", words)], repr(blank)
    # a zero-width space is no blank: the two stay two
    t = "Si applicano la l. 5/1990\u200bl. 5/1990."
    assert _links(t, "l. 5/1990", "l. 5/1990") == [(_LAW5, "tag-act", "l. 5/1990")] * 2


def test_a_short_name_and_the_full_one_after_di_cui_al_are_one_reference():
    # "Codice dei contratti pubblici, di cui al decreto legislativo 12 aprile 2006, n. 163", a link on each
    # name, was two equal rows (#10)
    for said in (", di cui alla ", " di cui alla ", ", approvata con "):
        t = "Si applica lo statuto dei lavoratori" + said + _NAME5 + ", e il suo regolamento."
        whole = "statuto dei lavoratori" + said + _NAME5
        assert _links(t, "statuto dei lavoratori", _NAME5) == [(_LAW5, "tag-act", whole)], said
    # links to two acts stay two: which of them is right is not for this rule
    t = "Si applica lo statuto dei lavoratori, di cui alla " + _NAME5 + "."
    to8 = "/akn/it/act/legge/stato/1991-03-01/8/!main"
    assert [r[0] for r in _links(t, ("statuto dei lavoratori", to8), _NAME5)] == ["legge:1991-03-01;8", _LAW5]
    # so do two full names, and a short name that other words part from the full one
    t = "Si applica la l. 5/1990, di cui alla " + _NAME5 + "."
    assert len(_links(t, "l. 5/1990", _NAME5)) == 2
    t = "Si applicano lo statuto dei lavoratori e le norme di cui alla " + _NAME5 + "."
    assert len(_links(t, "statuto dei lavoratori", _NAME5)) == 2
    # Normattiva's link leaves out the end of the name of the 2006 code (d.l. 50/2022, art. 26)
    t = "Si applica il codice dei contratti pubblici relativi a lavori, servizi e forniture di cui alla " + _NAME5 + "."
    assert [r[:2] for r in _links(t, "codice dei contratti pubblici", _NAME5)] == [(_LAW5, "tag-act")]
    # an article takes its act from both names, and the full one is not a second reference (#15)
    t = "Si applica l'articolo 3 dello statuto dei lavoratori, di cui alla " + _NAME5 + "."
    assert [r[:2] for r in _links(t, "statuto dei lavoratori", _NAME5)] == [(_LAW5, "tag+text")]


def test_whole_links_gives_each_link_once_in_the_order_of_the_source():
    to8 = "/akn/it/act/legge/stato/1991-03-01/8/!main"
    t = "Vedi la l. 5/1990 e la legge 1 marzo 1991, n. 8."
    a, b, c, d = t.index("l. 5/1990"), t.index("legge 1"), t.index("1 marzo"), len(t) - 1
    # the source gives the pieces out of order: the full stop, the date and number, the other link, "legge"
    tags = [[d, d + 1, to8], [c, d, to8], [a, a + 9, _TO_LAW5], [b, b + 5, to8]]
    # a link is listed where its first piece is in the source, with its pieces in the order of the text,
    # and runs from the first piece that holds a word to the last that does: the full stop is left out
    assert R.whole_links(t, tags) == [([3, 1, 0], b, d, to8), ([2], a, a + 9, _TO_LAW5)]
    # a link that holds no word is itself
    assert R.whole_links(t, [[d, d + 1, to8]]) == [([0], d, d + 1, to8)]
    assert R.whole_links(t, []) == []


def test_a_codes_article_labelled_without_art_is_read():
    import parse as P
    t = " 149-bis. \n(Notificazione a mezzo posta elettronica certificata). \n \n L'ufficiale giudiziario esegue la notificazione."
    prefix, art = P.doc_article("CODICE DI PROCEDURA CIVILE-art. 149 bis", t, [])
    assert (prefix, art["n"]) == ("CODICE DI PROCEDURA CIVILE", "Art. 149-bis")
    assert P.doc_article("CODICE DI PROCEDURA CIVILE-art. 149 bis", " 150. \nAltro.", []) is None


def test_compiled_texts_and_reduplications_are_not_text_faults():
    assert T.compiled({"title": "Approvazione del testo unico delle disposizioni riguardanti le imposte straordinarie"})
    assert not T.compiled({"title": "Disposizioni urgenti in materia fiscale"})
    # the tax texts of 2024-2025 restate the laws in force too: "Entro il 21 marzo 2003 gli apparecchi ..."
    for title in ("Testo unico dei tributi erariali minori.", "Testo unico delle sanzioni tributarie amministrative e penali.",
                  "Testo unico della giustizia tributaria.", "Testo unico in materia di versamenti e di riscossione."):
        assert T.compiled({"title": title}), title
    assert not T.compiled({"title": "Testo unico in materia di societa' a partecipazione pubblica."})
    assert "tratto" in T._OLD_REDUPLICATIONS  # "visita tratto tratto i poderi": from time to time


def test_the_comma_of_a_listed_article_and_a_contract_period():
    assert R.comma_of(", 4, comma 2") == (2, 1)
    assert R.comma_of("; 210; 211, comma 2") is None  # "articolo 247; 210; 211, comma 2": the comma is 211's
    t = "ai sensi dell'articolo 6, comma 3, del secondo quadriennio normativo"
    e0 = t.index("articolo 6") + len("articolo 6")
    assert R.bare_elsewhere(t, t.index("articolo 6"), e0, (6, 0, 0, 0)) == "another text"


def test_the_act_is_looked_for_after_every_qualifier_of_the_list():
    # r.d.l. 1542/1937, art. 36: articles 10, 11 and 12 of another decree, not of the act itself (#27)
    for t, w, d, why in [
            ("le norme di cui agli articoli 8, primo comma, 10, primo e secondo comma, 11 e 12 del R. decreto 22 marzo "
             "1934-XII, n. 654, concernenti", "articoli 8", 12, "another text"),
            ("a norma degli articoli 3, lettere a), b) e d), e 7 del vecchio ordinamento", "articoli 3", 7, "another text"),
            ("a norma degli articoli 3, 2° e 3° comma, e 7 del presente decreto", "articoli 3", 7, ""),
            ("a norma degli articoli 3, primo e secondo comma, e 7 dell'Accordo", "articoli 3", 7, "another text"),
            # l.r. Calabria 36/2021, art. 5: a line of a table, with the title of another law's comma
            ("Legge di stabilita' regionale 2016 Art. 3, comma 12 - Gestione delle dighe regionali", "Art. 3", 3, "another text"),
            # what a conjunction adds is no act of the articles before it
            ("alle societa' di cui all'articolo 3, comma 6 e dell'ammontare del capitale conferito", "articolo 3", 3, ""),
            ("ai benefici di cui agli articoli 6, 7, 8 e 9, nonche' delle domande di agevolazione", "articoli 6, 7, 8 e 9",
             7, ""),
            # the act after a second citation is that citation's
            ("a norma dell'articolo 3, primo e secondo comma, e dell'articolo 7 delle vigenti istruzioni", "articolo 3", 3, "")]:
        assert R.bare_elsewhere(t, t.index(w), _after(t, w), (d, 0, 0, 0)) == why, t


def test_a_hidden_hyphen_before_the_latin_word_of_a_number():
    # d.lgs. 82/2005, art. 18-bis: "64, comma 3\u00adbis" was the repealed comma 3 (#27)
    t = "dagli articoli 64, comma 3\u00adbis, 64\u00adter del presente Codice, e' decreto\u00adlegge"
    c = R.clean(t)
    assert c == "dagli articoli 64, comma 3-bis, 64-ter del presente Codice, e' decreto\u00adlegge"
    assert len(c) == len(t)


@pytest.mark.parametrize("raw, read", [
    # d.lgs. 11/2010, artt. 33 and 27, whose dash came in another code (tools/signs.py); l.r. Puglia 7/2002
    ("ai sensi dell'articolo 114\u2013terdecies e", "ai sensi dell'articolo 114-terdecies e"),
    ("si applica l'articolo 114 \u2013 duodecies, comma 2", "si applica l'articolo 114 - duodecies, comma 2"),
    ("di cui all'articolo 114\u2014sexies", "di cui all'articolo 114-sexies"),
    ("all\u2019articolo 6 \u2013 ter: - al comma 2", "all\u2019articolo 6 - ter: - al comma 2"),
    # two numbers, and a dash that opens the text
    ("gli articoli 6 \u2013 7", "gli articoli 6 \u2013 7"), ("\u00abArt. 12. \u2013 1. In caso di", "\u00abArt. 12. \u2013 1. In caso di")])
def test_a_dash_before_the_latin_word_of_a_number(raw, read):
    assert R.clean(raw) == read
    assert len(read) == len(raw)


def test_the_words_after_a_long_list_are_read_in_no_time():
    # d.lgs. 285/1992, art. 202: "articoli 83, comma 6; 88, comma 3; ...": each article of the list doubled the time (#27)
    import time
    for item in ("; {}, comma 6", "; {}, comma 12", ", {} comma 3", " e {}", ", {}, lettera a)", ", {} numero 12)",
                 "; {}, n. 14", ", {} secondo comma", "; {}, comma 12-bis", "; {}, commi 12 e 13", ", {} comma numero 14"):
        for n in (8, 10, 12, 60):
            t = "previste dagli articoli 83" + "".join(item.format(100 + i) for i in range(n)) + ". Per tali violazioni"
            s0 = t.index("articoli")
            start = time.perf_counter()
            assert R.bare_elsewhere(t, s0, s0 + len("articoli 83"), (83, 0, 0, 0)) == ""
            assert time.perf_counter() - start < 0.5, (item, n)
            t = t.replace(". Per tali violazioni", " del decreto sui veicoli.")
            assert R.bare_elsewhere(t, s0, s0 + len("articoli 83"), (83, 0, 0, 0)) == "another text"


def test_the_words_that_amend_the_act_of_a_list_are_read_in_no_time():
    import time
    for words in ("dalla legge n. 3, ", "e e e e ", "da ultimo dalla legge ", "12345678901234567890 ", "1°, a) ", "e successive modificazioni ", "dall' articolo 3 ", "dell'", "ss.mm.ii. "):
        start = time.perf_counter()
        assert not R._ACT_TAIL.fullmatch(", come modificata " + words * 40 + "zz")
        assert time.perf_counter() - start < 0.5, words


def test_species_names_forms_and_done_by_an_agent_are_not_faults():
    def rep(t, w):
        s = t.index(w + " " + w.lower()) if w[0].isupper() else t.index(w + " " + w)
        w2s = s + len(w) + 1
        return {"w1": w, "w2": t[w2s:w2s + len(w)], "sep": " ", "span": (s, w2s + len(w))}
    t = "la starna (perdix perdix) e la lepre"
    assert T.species(t, rep(t, "perdix"))
    t = "l'anguilla (Anguilla anguilla) nelle acque"
    assert T.species(t, rep(t, "Anguilla"))
    t = "il funzionario incaricato e' tenuto a farlo"
    assert not T.species(t, {"w1": "Questo", "w2": "questo", "sep": " ", "span": (0, 13)})
    t = "Il/la sottoscritto/a nato/a il a cittadino/a residente in in possesso"
    assert T.blank_form(t, {"span": (t.index("in in"), t.index("in in") + 5)})
    t = "secondo le direttive approvate dal comitato di cui all'articolo 3 della legge n. 41 entro il 30 giugno 2001"
    assert T.done_by(t, t.index("30 giugno"))
    t = "il programma e' approvato dal CIPE entro il 30 giugno 2001"
    assert not T.done_by(t, t.index("30 giugno"))


def test_an_article_named_in_the_cited_act_is_matched_exactly():
    rx = R.desig_rx((3, 2, 0, 0))  # 3-bis
    assert rx.search("dopo l'articolo 3 e' inserito il seguente: \"Art. 3-bis. - 1.")
    assert not rx.search("l'articolo 13-bis") and not rx.search("articolo 3-ter")
    rx = R.desig_rx((131, 0, 0, 0))
    assert rx.search("ai sensi dell'art. 131 del testo unico")
    assert not rx.search("art. 131-bis") and not rx.search("articolo 1310")


def test_an_article_named_in_the_cited_act_with_a_slash_is_matched():
    # l.r. Umbria 31/1989 adds "Art. 42/ bis" to another law and its annex cites "art. 42/ bis": with the
    # slash read as the hyphen (#18) the article is 42-bis, and the act's own words still name it
    rx = R.desig_rx((42, 2, 0, 0))
    assert rx.search("e' aggiunto il seguente: \" Art. 42/ bis. (Comitato consultivo permanente")
    assert rx.search("all'art. 42/bis") and rx.search("all'art. 42 /bis") and rx.search("all'art. 42-bis")
    assert not rx.search("art. 142/bis") and not rx.search("art. 42/ter") and not rx.search("legge 3/42 bis")
    assert not R.desig_rx((42, 0, 0, 0)).search("all'art. 42/ bis")


def test_a_heading_the_source_left_in_a_comma_is_not_a_missing_article():
    # l.r. Campania 11/1984: the text of art. 14 holds "ART. 14/ter" and its rubric, which the source did not
    # split. Read as 14-ter (#18), the heading is not a reference to an article the law lacks
    old = R.IX
    R.IX = {"acts": {}, "by_dn": {}, "by_kyn": {}}
    try:
        ctx = R.Ctx({"key": "legge:2000-02-02;7", "date": "2000-02-02"}, 0, {}, set())
        for head, d in (("Art. 14-ter", (14, 3, 0, 0)), ("ART. 14/ter", (14, 3, 0, 0)), ("ART. 15", (15, 0, 0, 0))):
            t = f"ai sensi del successivo articolo 3 della presente legge.\n{head}\nNorma transitoria per il rimborso\n1. La Giunta"
            ref = [r for r in R.extract(ctx, 0, t, []) if tuple(r["d"]) == d][0]
            ref["_t"] = t
            assert R.missing_veto(ref, ctx, "legge:2000-02-02;7", d) == "heading", head
        t = "si applica l'art. 15. Il Ministro provvede"  # a citation that ends a sentence is not a heading
        ref = dict(R.extract(ctx, 0, t, [])[0], _t=t)
        assert R.missing_veto(ref, ctx, "legge:2000-02-02;7", (15, 0, 0, 0)) != "heading"
    finally:
        R.IX = old


# --- the generator's encodings ---

def test_identifiers_are_unique_per_act():
    assert G.ident("decreto.legislativo:1998-02-24;58") == "DLgs58_1998_02_24"
    assert G.ident("decreto.del.presidente.della.repubblica:1973-09-29;600") == "DPR600_1973_09_29"
    assert G.ident("regio.decreto:1942-03-16;267") == "RD267_1942_03_16"


def test_comma_designations_map_to_the_kernel_encoding():
    assert G.comma_d((2, 1)) == "⟨2, 0⟩"   # plain comma 2
    assert G.comma_d((2, 2)) == "⟨2, 2⟩"   # 2-bis
    assert G.comma_d((0, 1)) == "⟨0, 1⟩"   # comma 01, which is not ⟨1, 0⟩ (#11)
    assert G.comma_d((0, 2)) == "⟨0, 2⟩"   # comma 02


# --- comma 01, put before comma 1 by an amendment (#11) ---

def _commi_of(*commi):
    """The commi of an article as the index holds them. commi: (label, text), a repeal stub where the text says so."""
    art = {"e": "art_5", "n": "Art. 5.", "d": [5, 0, 0, 0],
           "c": [{"e": "", "n": n, "t": t, "x": t.startswith("COMMA ABROGATO")} for n, t in commi]}
    return X.article_map([art])[(5, 0, 0, 0)][1]


def test_comma_01_is_not_comma_1_in_the_index():
    assert X.comma_desig({"n": "1.", "t": "1. Testo."}) == (1, 1)
    assert X.comma_desig({"n": "01.", "t": "01. Testo."}) == (0, 1)
    assert X.comma_desig({"n": "02.", "t": "02. Testo."}) == (0, 2)
    assert X.comma_desig({"n": "", "t": "((0.1. Per l'anno 1991 l'ammontare"}) == (0, 1)  # d.l. 310/1990 art. 5
    assert X.comma_desig({"n": "", "t": "Testo.", "e": "art_5__para_01"}) == (0, 1)
    assert X.comma_desig({"n": "10.", "t": "10. Testo."}) == (10, 1)
    # a label the pair cannot hold is not read as another comma
    assert X.comma_desig({"n": "01-bis.", "t": "01-bis. Testo."}) is None
    assert X.comma_desig({"n": "001.", "t": "001. Testo."}) is None


def test_the_status_of_comma_01_does_not_stand_for_comma_1():
    gone = "COMMA ABROGATO DALLA L. 1 GENNAIO 2010, N. 1"
    assert _commi_of(("01.", gone), ("1.", "Testo.")) == {(0, 1): True, (1, 1): False}
    assert _commi_of(("01.", "Testo."), ("1.", gone)) == {(0, 1): False, (1, 1): True}
    # both live: two numbers, not one number used twice (the mark (0, 0)), so the article's commi are judged
    both = _commi_of(("01.", "Testo."), ("1.", "Testo."), ("2.", "Testo."))
    assert both == {(0, 1): False, (1, 1): False, (2, 1): False}
    assert R.trusted(both) and G.certain(both) and R.gapless(both)
    assert not R.trusted(_commi_of(("1.", "Testo."), ("1.", "Altro testo.")))


def test_commi_numbered_with_a_zero_leave_no_gap_and_hide_none():
    assert R.gapless({(0, 1): False, (0, 2): False, (1, 1): False, (2, 1): False})
    assert R.gapless({(1, 1): False, (0, 2): False, (2, 1): False})  # a comma 02 put before comma 2
    # "1.", "02.": the source writes comma 2 so (Sardegna, l.r. 28/1995 art. 42), or 02, ..., 05 are commi of a
    # quoted text that hides the comma 2 after them (Friuli-Venezia Giulia, l.r. 34/1997 art. 64)
    assert not R.gapless({(1, 1): False, (0, 2): False})
    assert not R.gapless({(1, 1): False, **{(0, n): False for n in range(2, 6)}})
    assert not R.gapless({(0, 1): False, (1, 1): False, (3, 1): False})
    assert not R.gapless({(0, 1): False, (1, 1): False, (1, 3): False})
    assert not R.trusted({(0, 1): False})  # no comma 1: the numbering does not start


def test_a_reference_to_comma_01_is_not_one_to_comma_1():
    assert R.comma_of(", comma 1") == (1, 1) and R.comma_of(", comma 01") == (0, 1)
    assert R.comma_of(", comma 02, lettera a)") == (0, 2)
    assert R.comma_of(", commi 01 e 1") == (0, 1) and R.comma_of(", commi 1 e 01") == (1, 1)
    assert R.comma_of(", comma 0.1.") == (0, 1) and R.comma_of(", commi 0.1 e 1") == (0, 1)
    assert R.comma_of(", comma 10") == (10, 1) and R.comma_of(", comma 1-bis") == (1, 2)
    # a comma the pair cannot hold is left unread, not read as another one; the article is still checked
    assert R.comma_of(", comma 01-bis") is None and R.comma_of(", comma 0.1-bis") is None
    assert R.comma_of(", comma 0") is None and R.comma_of(", comma 0.3.2") is None
    assert R.frag_target("art_161-com01") == ((161, 0, 0, 0), (0, 1))
    assert R.frag_target("art_161-com1") == ((161, 0, 0, 0), (1, 1))
    assert R.frag_target("art_43-com01bis") == ((43, 0, 0, 0), None)


def test_a_repealed_comma_01_is_reported_and_comma_1_beside_it_is_not():
    commi = _commi_of(("01.", "COMMA ABROGATO DALLA L. 1 GENNAIO 2010, N. 1"), ("1.", "Testo."), ("2.", "Testo."))
    old = R.IX
    key = "legge:2000-02-02;7"
    act = X.Act("legge", "2000-02-02", "7", "", "live", "", [("", {(5, 0, 0, 0): (False, commi, "", {}),
                                                                 (6, 0, 0, 0): (False, {}, "", {})}, 2, 0)])
    R.IX = {"acts": {key: act}, "by_dn": {}, "by_kyn": {}}
    try:
        def judged(t):
            ctx = R.Ctx({"key": key, "date": "2000-02-02", "title": "", "parts": []}, 0, {"e": "art_6", "c": []}, set())
            return [R.check({**r, "_t": t}, ctx)[0] for r in R.extract(ctx, 0, t, [])]
        assert judged("a norma dell'articolo 5, comma 01, della presente legge.") == ["comma-repealed"]
        assert judged("a norma dell'articolo 5, comma 1, della presente legge.") == ["ok"]
        assert judged("a norma dell'articolo 5, comma 02, della presente legge.") == ["comma-missing"]
    finally:
        R.IX = old


def test_the_dates_are_asked_of_comma_01():
    assert F._comma([0, 1]) == "01" and F._comma([1, 1]) == "1" and F._comma([25, 2]) == "25-bis"


def _of_list(xs):
    """Python mirror of ItLaw.Tree.ofList, as a literal in lean_tree's syntax."""
    def go(f, xs):
        if f == 0 or not xs:
            return ".nil"
        if len(xs) == 1:
            return f"(.leaf {xs[0]})"
        h = len(xs) // 2
        return f"(.node {h} {go(f - 1, xs[:h])} {go(f - 1, xs[h:])})"
    return go(len(xs), xs)


def test_tree_literals_have_the_shape_of_tree_of_list():
    for n in range(0, 40):
        xs = [str(i) for i in range(n)]
        assert G.lean_tree(xs) == _of_list(xs)


# --- the published results and the Lean files that prove them ---

def _theorem_ids():
    """Every finding id listed on the right of a StateGen theorem, with multiplicity."""
    out = {}
    for p in glob.glob(os.path.join(ROOT, "StateGen", "**", "*.lean"), recursive=True):
        if os.sep + "Text" + os.sep in p:
            continue  # text faults are numbered apart (T...)
        text = open(p, encoding="utf-8").read()
        # a long right side is a name: chunks "def x_0 : List Nat := [...]" joined by "def x : List Nat := x_0 ++ x_1"
        lists = {m.group(1): m.group(2) for m in re.finditer(r"^def (\w+) : List Nat := (\[[^\]]*\])", text, re.M | re.S)}
        for m in re.finditer(r"^def (\w+) : List Nat := (\w+(?: \+\+ \w+)*)$", text, re.M):
            lists[m.group(1)] = " ".join(lists[x] for x in m.group(2).split(" ++ "))
        # a theorem checked in pieces ends ":= by\n  rw [...]": its pieces list the same ids again
        for m in re.finditer(r"^theorem (\S+) : \w+ [^=\[\]]*? = (\[[^\]]*\]|\w+) := by", text, re.M):
            for i in re.findall(r"\d+", lists.get(m.group(2), m.group(2))):
                out[int(i)] = out.get(int(i), 0) + 1
    return out


def test_every_published_finding_has_a_kernel_theorem():
    path = os.path.join(RESULTS, "findings.csv")
    if not os.path.exists(path) or not os.path.isdir(os.path.join(ROOT, "StateGen")):
        pytest.skip("state results not generated")
    ids = _theorem_ids()
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    with open(os.path.join(RESULTS, "text-faults.csv"), newline="") as f:
        trows = list(csv.DictReader(f))
    missing = [r["id"] for r in rows if int(r["id"][1:]) not in ids]
    assert not missing, f"{len(missing)} findings without a theorem, e.g. {missing[:5]}"
    # finding ids (S...) and text-fault ids (T...) are numbered apart; both start at 1, so check
    # the text faults by their own shard files
    tids = set()
    for p in glob.glob(os.path.join(ROOT, "StateGen", "Text", "*.lean")):
        m = re.search(r"_faults : \w+ \w+ = (\[[^\]]*\])", open(p, encoding="utf-8").read(), re.S)
        tids |= {int(i) for i in re.findall(r"\d+", m.group(1))}
    assert {int(r["id"][1:]) for r in trows} == tids


def test_no_reference_judged_fine_fails_in_the_kernel():
    # judged references that are not findings carry id 0; a theorem's right side lists only
    # finding ids, so a 0 there would mean the kernel failed a reference the pipeline passed
    if not os.path.isdir(os.path.join(ROOT, "StateGen")):
        pytest.skip("state results not generated")
    assert 0 not in _theorem_ids()


def test_the_comma_table_trusts_what_refs_trusts():
    assert G.certain({(1, 1): False, (2, 1): False, (2, 2): True})
    assert not G.certain({})
    assert not G.certain({(0, 1): False})
    for commi in ({(1, 1): False, (2, 1): False, (2, 2): True}, {}, {(0, 1): False}, {(0, 0): False, (1, 1): False, (3, 2): True}):
        assert R.trusted(commi) == G.certain(commi)  # a repealed comma is judged only where the kernel's row is certain


def test_verdicts_reproduce_their_sample_and_arithmetic():
    if not os.path.exists(V.VERDICTS):
        pytest.skip("no verdicts yet")
    v = json.load(open(V.VERDICTS, encoding="utf-8"))
    assert v["judged_by"] == "Claude (AI), not a person" and v["seed"] == V.SEED
    pub = V.published()
    for cat, block in v["categories"].items():
        keys = V.sample(cat, pub)
        assert [r["key"] for r in block["rows"]] == keys, cat
        assert all(pub[cat][k]["id"] == r["id"] for k, r in zip(keys, block["rows"])), cat
        assert len({r["group"] for r in block["rows"]}) == len(keys), cat  # one row per group
        assert block["population_rows"] == len(pub.get(cat, {}))
        assert block["population_groups"] == len(V.groups(cat, pub))
        k = sum(r["verdict"] == "confirmed" for r in block["rows"])
        assert (block["confirmed"], block["read"]) == (k, len(keys))
        assert abs(block["wilson95_lower"] - V.wilson_lower(k, len(keys))) < 1e-3
        for r in block.get("read_before", []):  # rows read in an earlier round and no longer in the sample
            assert r["key"] not in keys and r["verdict"] in ("confirmed", "false positive", "uncertain"), cat
    h = v.get("held_out")
    if h:
        keys = V.held_out(pub, set(h["excluded_groups"]))
        assert (h["tier"], h["seed"], h["n"]) == (V.HELD_OUT["tier"], V.HELD_OUT["seed"], V.HELD_OUT["n"])
        assert [r["key"] for r in h["rows"]] == keys
        assert all(r["group"] == V.group_of(pub[f"{h['tier']}:{r['key'].rsplit('|', 1)[1]}"][r["key"]]) for r in h["rows"])
        # nothing in it was read before it was drawn: not in a sample of the tier, not in the sample read against
        # the text in force, not among the readings the rules were tuned on
        assert V.read_groups(pub, v) <= set(h["excluded_groups"]), "a row of the tier was read after the held-out draw"
        assert not {r["group"] for r in h["rows"]} & set(h["excluded_groups"])
        tier = [r for c, rows in pub.items() if c.startswith(h["tier"] + ":") for r in rows.values()]
        eligible = [r for r in tier if V.group_of(r) not in set(h["excluded_groups"])]
        assert h["population_groups"] == len({V.group_of(r) for r in tier})
        assert (h["eligible_rows"], h["eligible_groups"]) == (len(eligible), len({V.group_of(r) for r in eligible}))
        for r in h.get("read_before", []):
            assert r["key"] not in keys and r["verdict"] in ("confirmed", "false positive", "uncertain")
        assert h["population_rows"] == sum(len(rows) for c, rows in pub.items() if c.startswith(h["tier"] + ":"))
        k = sum(r["verdict"] == "confirmed" for r in h["rows"])
        assert (h["confirmed"], h["read"]) == (k, len(keys))
        assert abs(h["wilson95_lower"] - V.wilson_lower(k, len(keys))) < 1e-3


def test_the_acts_that_do_not_exist_and_the_groups_written_twice_are_read_in_full(tmp_path, monkeypatch):
    for name, cols, rows in (
            ("findings.csv", ["citing", "tier", "result"], []),
            ("text-faults.csv", ["id", "act", "part", "article", "comma", "kind", "surface", "w1", "sep", "w2"],
             [["T1", "decreto.legislativo:2005-03-07;82", "0", "[1]", "1", "repeat-group", "", "su un", " ", "su un"]]),
            ("cited-dates.csv", ["id", "result", "act", "part", "article", "comma", "cited", "surface"],
             [["N1", "no act", "decreto.legislativo:2006-04-03;152", "0", "[171]", "1", "legge:1990-06-26;1651", "legge ... 1651"],
              ["D1", "date", "decreto.legislativo:2017-07-03;117", "0", "[53]", "3", "legge:1990-08-09;241", "legge ... 241"],
              ["", "none", "legge:1871-01-01;1", "0", "[1]", "1", "legge:1859-11-13;3725", "legge ... 3725"]])):
        with open(tmp_path / name, "w", newline="") as f:
            csv.writer(f).writerows([cols] + rows)
    monkeypatch.setattr(V, "RESULTS", str(tmp_path))
    pub = V.published()
    assert {c: [r["id"] for r in rows.values()] for c, rows in pub.items()} == {
        "text:repeat-group": ["T1"], "citedate:no act": ["N1"], "citedate:date": ["D1"]}
    many = {"citedate:no act": {f"k{i}": {"cited": f"legge:1038-04-07;{i}"} for i in range(400)},
            "text:repeat-group": {f"k{i}": {"kind": "repeat-group", "act": f"a{i}", "surface": "", "w1": "a", "sep": " ", "w2": "a"}
                                  for i in range(400)}}
    assert len(V.sample("citedate:no act", many)) == len(V.sample("text:repeat-group", many)) == 400
    assert "A group of words written twice is confirmed when" in V.METHOD and "A citation of an act that does not exist is confirmed when" in V.METHOD


def test_a_row_read_in_an_earlier_round_is_kept_when_it_leaves_the_sample(tmp_path, monkeypatch):
    monkeypatch.setattr(V, "VERDICTS", str(tmp_path / "verdicts.json"))
    pub = {"spent:comma-repealed": {k: {"id": f"S{i}", "target": k, "d": "", "target_comma": ""}
                                    for i, k in enumerate(["k1", "k2", "k3"])}}
    monkeypatch.setattr(V, "published", lambda: pub)
    monkeypatch.setattr(V, "sample", lambda cat, p: sorted(p[cat]))
    V.record("spent:comma-repealed", [("confirmed", ""), ("uncertain", "part of it may still apply"), ("confirmed", "")])
    del pub["spent:comma-repealed"]["k2"]  # a rule moves k2 out of the tier
    V.record("spent:comma-repealed", [("confirmed", ""), ("confirmed", "")],
             earlier={"k9": ("false positive", "read in the first round")})
    block = json.load(open(V.VERDICTS))["categories"]["spent:comma-repealed"]
    assert [r["key"] for r in block["rows"]] == ["k1", "k3"]
    assert block["read_before"] == [{"key": "k2", "id": "S1", "verdict": "uncertain", "note": "part of it may still apply"},
                                    {"key": "k9", "id": "", "verdict": "false positive", "note": "read in the first round"}]


def test_the_held_out_sample_draws_groups_of_the_tier_none_of_whose_rows_was_read(monkeypatch):
    def row(i, target):
        return {"id": f"S{i}", "key": f"x{i}", "target": target, "d": "", "target_comma": ""}
    pub = {"expired:act-repealed": {f"a{i}": row(i, f"t{i // 2}") for i in range(80)},  # 40 groups of two rows
           "expired:comma-repealed": {f"c{i}": row(100 + i, f"u{i}") for i in range(5)},
           "fault:act-repealed": {"f": row(200, "t0")}}
    excluded = {"t1||", "u0||"}
    keys = V.held_out(pub, excluded)
    assert len(keys) == V.HELD_OUT["n"] and "f" not in keys
    tier = {**pub["expired:act-repealed"], **pub["expired:comma-repealed"]}
    gs = [V.group_of(tier[k]) for k in keys]
    assert len(set(gs)) == len(keys) and not set(gs) & excluded  # one row per group, none of a group read before
    assert gs == sorted(gs, key=V.held_rank)
    for k, g in zip(keys, gs):  # in each group the row with the smallest hash
        assert k == min((x for x, r in tier.items() if V.group_of(r) == g), key=V.held_rank)


def test_the_groups_read_before_the_held_out_draw_come_from_every_earlier_reading(tmp_path, monkeypatch):
    def row(i, target, key=None):
        return {"id": f"S{i}", "key": key or f"x{i}", "target": target, "d": "", "target_comma": ""}
    pub = {"expired:act-repealed": {f"a{i}": row(i, f"t{i}") for i in range(10)},
           "fault:act-repealed": {"f1": row(20, "t5"), "f2": row(21, "g2")}}
    # every row of the findings, the repeats of a reference ("#2") too, which the samples leave out
    monkeypatch.setattr(V, "findings_rows", lambda: [r for rows in pub.values() for r in rows.values()]
                        + [row(30, "t6", key="x6#2"), row(31, "t7", key="x7#2")])
    for name, keys in (("tuning.json", ["x20", "x6#2"]), ("sample.json", ["x21", "x7#2"])):
        (tmp_path / name).write_text(json.dumps({"rows": [{"key": k} for k in keys]}))
    monkeypatch.setattr(V, "TUNING", str(tmp_path / "tuning.json"))
    monkeypatch.setattr(V, "SAMPLE_READ", str(tmp_path / "sample.json"))
    v = {"categories": {"expired:act-repealed": {"rows": [{"key": "a1"}], "read_before": [{"key": "c|1|2|t9|||act-repealed"}]},
                        "spent:act-repealed": {"rows": [{"key": "a2"}]},  # read in another tier's sample, in this one now
                        "fault:act-repealed": {"rows": [{"key": "f2"}]},
                        "text:repeat": {"rows": [{"key": "act|p|1||repeat|di di"}]}},
         "held_out": {"rows": [{"key": "a3"}], "read_before": [{"key": "a4"}]}}
    # a sample of the tier, in it or read before (a row that left the tier still names its group); a row of another
    # tier's sample that is in this tier now; the earlier held-out rounds; the rules' tuning readings and the sample
    # read against the text in force, repeats included; not the held-out sample itself, and only the tier's groups
    assert V.read_groups(pub, v) == {"t1||", "t9||", "t2||", "t4||", "t5||", "t6||", "t7||"}
    (tmp_path / "sample.json").write_text(json.dumps({"rows": [{"key": "gone"}]}))
    with pytest.raises(SystemExit, match="sample.json: gone names no row of the findings"):
        V.read_groups(pub, v)
    # said to be gone, a key that is not the key of a reference names no provision: it would be left out unseen
    (tmp_path / "sample.json").write_text(json.dumps({"rows": [{"key": "gone", "gone": "the tools no longer report it"}]}))
    with pytest.raises(SystemExit, match="sample.json: not the key of a reference: 'gone'"):
        V.read_groups(pub, v)


def test_the_sentences_read_for_years_gone_by_are_read_before_the_held_out_draw(tmp_path, monkeypatch):
    def row(i, target, comma="1."):
        return {"id": f"S{i}", "key": f"x{i}", "target": target, "d": "", "target_comma": "", "citing": "legge:2001-03-07;62", "article": "Art. 4",
                "comma": comma}
    pub = {"expired:act-repealed": {f"a{i}": row(i, f"t{i}", comma=f"{i}.") for i in range(4)}, "fault:act-repealed": {"f1": row(20, "t3", comma="9.")}}
    monkeypatch.setattr(V, "findings_rows", lambda: [r for rows in pub.values() for r in rows.values()])
    for name in ("TUNING", "SAMPLE_READ"):
        (tmp_path / name).write_text(json.dumps({"rows": []}))
        monkeypatch.setattr(V, name, str(tmp_path / name))
    at = {"act": "legge:2001-03-07;62", "article": "Art. 4"}
    (tmp_path / "read.json").write_text(json.dumps({"sentences": [
        {**at, "comma": "1.", "verdict": "ended"}, {**at, "comma": "9.", "verdict": "lasts"}, {**at, "comma": "77.", "verdict": "ended"}]}))
    monkeypatch.setattr(V, "YEARS_READ", str(tmp_path / "read.json"))
    # the provision cited in a sentence that was read, set apart or not; a sentence that holds no finding any more names none
    assert V.read_groups(pub, {"categories": {}}) == {"t1||", "t3||"}


def test_a_reading_whose_row_is_no_longer_a_finding_still_names_its_group(tmp_path, monkeypatch):
    # a row of the sample read against the text in force, or of the tuning readings, that the tools no longer
    # report (#18: "art. 29, 2° comma" had been read as art. 2) says by its key which provision it was about: a
    # dead provision somebody read stays out of the held-out draw, and a row said to be gone does not stop the draw
    def row(i, target, d="", comma=""):
        return {"id": f"S{i}", "key": f"legge:1950-01-01;{i}~art1->{target}", "target": target, "d": d, "target_comma": comma}
    pub = {"expired:article-repealed": {"a1": row(1, "legge:1900-01-01;1", "[2, 0, 0, 0]"),
                                        "a2": row(2, "legge:1900-01-01;2", "[3, 2, 0, 0]", "[4, 1]")},
           "expired:act-repealed": {"a3": row(3, "legge:1900-01-01;3"), "a4": row(4, "legge:1900-01-01;4")}}
    monkeypatch.setattr(V, "findings_rows", lambda: [r for rows in pub.values() for r in rows.values()])
    gone = ["decreto.legislativo.luogotenenziale:1945-03-01;82~art30->legge:1900-01-01;1~art2",  # in the tier
            "legge:1960-01-01;5~ann1~art7~com2->legge:1900-01-01;2~ann1~art3-bis~com4#2",
            "legge:1960-01-01;5~art8->legge:1900-01-01;3",
            "legge:1960-01-01;5~art9->legge:1900-01-01;9~art1"]  # not a provision of the tier: no group of it
    said = "the tools no longer report it"
    (tmp_path / "tuning.json").write_text(json.dumps({"rows": [{"key": k, "gone": said} for k in gone[:2]]}))
    (tmp_path / "sample.json").write_text(json.dumps({"rows": [{"key": k, "gone": said} for k in gone[2:]]}))
    monkeypatch.setattr(V, "TUNING", str(tmp_path / "tuning.json"))
    monkeypatch.setattr(V, "SAMPLE_READ", str(tmp_path / "sample.json"))
    assert V.read_groups(pub, {"categories": {}}) == {"legge:1900-01-01;1|[2, 0, 0, 0]|", "legge:1900-01-01;2|[3, 2, 0, 0]|[4, 1]",
                                                      "legge:1900-01-01;3||"}
    assert "a4" in V.held_out(pub, V.read_groups(pub, {"categories": {}})) and len(V.held_out(pub, V.read_groups(pub, {"categories": {}}))) == 1


@pytest.mark.parametrize("reading, there", [
    # the row may be there under another key: the comma was not in the key and is now; the place among equal
    # references came or went; the text of the cited act was not said and is now (#14); the article came into the
    # key, or was read anew ("36/bis", #18); the citing comma came into the key
    ("legge:1960-01-01;5~art8->legge:1900-01-01;1~art5", "legge:1960-01-01;5~art8->legge:1900-01-01;1~art5~com2"),
    ("legge:1960-01-01;5~art8->legge:1900-01-01;1~art5#1", "legge:1960-01-01;5~art8->legge:1900-01-01;1~art5"),
    ("legge:1960-01-01;5~art8->legge:1900-01-01;1~art5", "legge:1960-01-01;5~art8->legge:1900-01-01;1~art5#2"),
    ("legge:1960-01-01;5~art8->legge:1900-01-01;1~art5~com1", "legge:1960-01-01;5~art8->legge:1900-01-01;1~ann1~art5~com1"),
    ("legge:1960-01-01;5~art8->legge:1900-01-01;1#2", "legge:1960-01-01;5~art8->legge:1900-01-01;1~art5"),
    ("legge:1960-01-01;5~art8->legge:1900-01-01;1~art36", "legge:1960-01-01;5~art8->legge:1900-01-01;1~art36-bis"),
    ("legge:1960-01-01;5~art8->legge:1900-01-01;1~art5", "legge:1960-01-01;5~art8~com3->legge:1900-01-01;1~art5~com2"),
    # or the row is gone, and the row at hand is another reference: another comma of the same article, another
    # article, another citing provision
    ("legge:1960-01-01;5~art8->legge:1900-01-01;1~art5~com2", "legge:1960-01-01;5~art8->legge:1900-01-01;1~art5~com3"),
    ("legge:1960-01-01;5~art8->legge:1900-01-01;1~art5", "legge:1960-01-01;5~art8->legge:1900-01-01;1~art6"),
    ("legge:1960-01-01;5~art8->legge:1900-01-01;1~art5", "legge:1960-01-01;5~art9->legge:1900-01-01;1~art5"),
])
def test_a_reading_that_names_no_row_stops_the_draw_until_it_says_its_row_is_gone(reading, there, tmp_path, monkeypatch):
    # whether a row is gone or is there under another key is not for the tools to say: by its old key a row under
    # another key would name the provision without its comma, and the group somebody read would come back into
    # the draw. The reading says it, and until it does the draw stops
    def row(i, key):
        target, d, comma = K.named(key)
        return {"id": f"S{i}", "key": key, "target": target, "d": d, "target_comma": comma}
    now = row(1, there)
    # another act names the provision the reading was about, so that provision has a group in the tier
    same = dict(row(2, reading), key="legge:1970-01-01;7~art1->" + reading.partition("->")[2].partition("#")[0])
    pub = {"expired:article-repealed": {"a1": now, "a2": same}}
    monkeypatch.setattr(V, "findings_rows", lambda: [now, same])
    (tmp_path / "tuning.json").write_text(json.dumps({"rows": []}))
    monkeypatch.setattr(V, "TUNING", str(tmp_path / "tuning.json"))
    monkeypatch.setattr(V, "SAMPLE_READ", str(tmp_path / "sample.json"))

    def groups(r):
        (tmp_path / "sample.json").write_text(json.dumps({"rows": [r]}))
        return V.read_groups(pub, {"categories": {}})
    with pytest.raises(SystemExit, match="names no row of the findings: if its row is there under another key"):
        groups({"key": reading})
    # said to be gone, it names the provision its key says; written by the key its row has now, the row's
    assert groups({"key": reading, "gone": "the tools no longer report it"}) == {V.group_of(same)}
    assert groups({"key": there}) == {V.group_of(now)}
    # and a reading can't say that a row of the findings is gone
    with pytest.raises(SystemExit, match="is said to be gone, and it is a row of the findings"):
        groups({"key": there, "gone": "the tools no longer report it"})


def test_every_reading_that_names_no_row_is_named_at_once_with_its_file(tmp_path, monkeypatch):
    # after the findings are made again several rows may have gone or changed key: one run says them all
    row = {"id": "S1", "key": "legge:1960-01-01;5~art8->legge:1900-01-01;1~art5", "target": "legge:1900-01-01;1",
           "d": "[5, 0, 0, 0]", "target_comma": ""}
    monkeypatch.setattr(V, "findings_rows", lambda: [row])
    missing = ["legge:1960-01-01;5~art8->legge:1900-01-01;1~art6", "legge:1960-01-01;5~art8->legge:1900-01-01;1~art7",
               "legge:1960-01-01;5~art8->legge:1900-01-01;1~art8"]
    (tmp_path / "tuning.json").write_text(json.dumps({"rows": [{"key": missing[0]}, {"key": row["key"]}]}))
    (tmp_path / "sample.json").write_text(json.dumps({"rows": [{"key": missing[1]}, {"key": row["key"], "gone": "why"},
                                                               {"key": missing[2]}]}))
    monkeypatch.setattr(V, "TUNING", str(tmp_path / "tuning.json"))
    monkeypatch.setattr(V, "SAMPLE_READ", str(tmp_path / "sample.json"))
    with pytest.raises(SystemExit) as e:
        V.read_groups({"expired:article-repealed": {"a1": row}}, {"categories": {}})
    said = str(e.value).splitlines()
    assert [x.split(" names no row")[0] for x in said if " names no row of the findings" in x] == [
        "tuning.json: " + missing[0], "sample.json: " + missing[1], "sample.json: " + missing[2]]
    assert f"sample.json: {row['key']} is said to be gone, and it is a row of the findings" in said and len(said) == 4


def test_the_held_out_sample_can_be_recorded_again_and_a_new_seed_starts_a_new_round(tmp_path, monkeypatch):
    def row(i):
        return {"id": f"S{i}", "key": f"x{i}", "target": f"t{i}", "d": "", "target_comma": "", "result": "act-repealed"}
    allrows = {f"a{i}": row(i) for i in range(80)}
    pub = {"expired:act-repealed": dict(allrows)}
    monkeypatch.setattr(V, "published", lambda: pub)
    monkeypatch.setattr(V, "read_groups", lambda p, v: {"t0||"} | {V.group_of(allrows[r["key"]])
                                                                   for r in v.get("held_out", {}).get("read_before", [])})
    monkeypatch.setattr(V, "VERDICTS", str(tmp_path / "verdicts.json"))
    (tmp_path / "verdicts.json").write_text(json.dumps({"categories": {}}))
    got = tmp_path / "held.json"
    got.write_text(json.dumps({k: ["confirmed", ""] for k in pub["expired:act-repealed"]}))
    V.record_held_out(str(got))
    first = json.load(open(V.VERDICTS))["held_out"]
    assert first["eligible_groups"] == 79 and first["eligible_rows"] == 79 and "read_before" not in first
    V.record_held_out(str(got))  # the same round again: the same rows, nothing read before
    assert json.load(open(V.VERDICTS))["held_out"] == first
    gone = first["rows"][0]
    del pub["expired:act-repealed"][gone["key"]]  # the findings made again: a drawn row leaves the tier
    V.record_held_out(str(got))
    again = json.load(open(V.VERDICTS))["held_out"]
    assert again["read_before"] == [{k: gone[k] for k in ("key", "id", "verdict", "note")}]  # kept, not dropped
    pub["expired:act-repealed"][gone["key"]] = row(int(gone["id"][1:]))
    V.record_held_out(str(got))  # back in the tier, but read before: its replacement stays
    last = json.load(open(V.VERDICTS))["held_out"]
    assert [r["key"] for r in last["rows"]] == [r["key"] for r in again["rows"]]
    monkeypatch.setitem(V.HELD_OUT, "seed", "another")
    V.record_held_out(str(got))  # a new round: every row read in the last one is read before it, and left out
    second = json.load(open(V.VERDICTS))["held_out"]
    read = {r["key"] for r in first["rows"]} | {r["key"] for r in last["rows"]}
    assert {r["key"] for r in second["read_before"]} == read and len(read) == 31
    assert not {r["key"] for r in second["rows"]} & read
    assert second["eligible_groups"] == 79 - 31


def test_re_recording_the_held_out_round_leaves_out_the_group_of_a_drawn_row_it_no_longer_draws(tmp_path, monkeypatch):
    def row(i, target):
        return {"id": f"S{i}", "key": f"x{i}", "target": target, "d": "", "target_comma": ""}
    allrows = {f"a{i}": row(i, f"t{i}") for i in range(80)}
    pub = {"expired:act-repealed": dict(allrows)}
    monkeypatch.setattr(V, "published", lambda: pub)
    monkeypatch.setattr(V, "read_groups", lambda p, v: {V.group_of(allrows[r["key"]])
                                                        for r in v.get("held_out", {}).get("read_before", [])})
    monkeypatch.setattr(V, "VERDICTS", str(tmp_path / "verdicts.json"))
    (tmp_path / "verdicts.json").write_text(json.dumps({"categories": {}}))
    got = tmp_path / "held.json"
    got.write_text(json.dumps({k: ["confirmed", ""] for k in list(allrows) + ["p"]}))
    V.record_held_out(str(got))
    gone = json.load(open(V.VERDICTS))["held_out"]["rows"][0]
    allrows["p"] = pub["expired:act-repealed"]["p"] = row(99, allrows[gone["key"]]["target"])
    del pub["expired:act-repealed"][gone["key"]]  # the drawn row leaves the tier; a row of its group stays
    V.record_held_out(str(got))
    again = json.load(open(V.VERDICTS))["held_out"]
    assert gone["group"] in again["excluded_groups"] and gone["group"] not in {r["group"] for r in again["rows"]}
    assert [r["key"] for r in again["read_before"]] == [gone["key"]]
    V.record_held_out(str(got))
    assert json.load(open(V.VERDICTS))["held_out"] == again  # and the round is stable from then on


def test_the_state_verdicts_say_what_confirmed_means_for_the_tiers_reported_apart():
    for tier in ("spent row", "expired row", "repeal-in-doubt row"):
        assert f"{tier} is confirmed when" in V.METHOD, tier
    for cat in ("spent:act-repealed", "spent:article-repealed", "spent:comma-repealed", "repeal in doubt:act-repealed",
                "repeal in doubt:article-repealed", "repeal in doubt:comma-repealed", "expired:act-repealed",
                "expired:article-repealed", "expired:comma-repealed"):
        assert cat in V.SIZES, cat
    if os.path.exists(V.VERDICTS):
        v = json.load(open(V.VERDICTS, encoding="utf-8"))
        assert v["method"] == V.METHOD
        assert set(V.SIZES) <= set(v["categories"])  # every tier sampled was read


def test_recording_a_state_category_takes_the_verdicts_by_row_and_keeps_the_method(tmp_path, monkeypatch):
    seen = {}
    monkeypatch.setattr(V, "published", lambda: {"spent:comma-repealed": {"k1": {"id": "S1"}, "k2": {"id": "S2"}}})
    monkeypatch.setattr(V, "sample", lambda cat, pub: ["k1", "k2"])
    monkeypatch.setattr(V, "record", lambda cat, out, method="", earlier=None: seen.update(cat=cat, out=out, method=method,
                                                                                        earlier=earlier))
    p = tmp_path / "v.json"
    p.write_text(json.dumps({"S1": ["confirmed", ""], "k2": ["uncertain", "part of it may still apply"]}))
    V.record_file("spent:comma-repealed", str(p))
    assert seen == {"cat": "spent:comma-repealed", "method": V.METHOD, "earlier": {},
                    "out": [("confirmed", ""), ("uncertain", "part of it may still apply")]}
    p.write_text(json.dumps({"S1": ["confirmed", ""]}))
    with pytest.raises(SystemExit):
        V.record_file("spent:comma-repealed", str(p))  # a sampled row nobody read


def test_an_earlier_reading_named_by_its_id_is_kept_not_dropped(tmp_path, monkeypatch):
    seen = {}
    pub = {"spent:comma-repealed": {"k1": {"id": "S1"}, "k2": {"id": "S2"}, "k3": {"id": "S3"}},
           "spent:act-repealed": {"j1": {"id": "S9"}}}
    monkeypatch.setattr(V, "published", lambda: pub)
    monkeypatch.setattr(V, "sample", lambda cat, pub: ["k1", "k2"])
    monkeypatch.setattr(V, "record", lambda cat, out, method="", earlier=None: seen.update(earlier=earlier))
    p = tmp_path / "v.json"
    p.write_text(json.dumps({"S1": ["confirmed", ""], "k2": ["confirmed", ""], "S3": ["false positive", "a class"],
                             "S9": ["confirmed", ""], "a|b|c|d|e|f|comma-repealed": ["uncertain", "left the tier"]}))
    V.record_file("spent:comma-repealed", str(p))
    # S3 is this category's, out of the sample; S9 is another category's, kept for its own record
    assert seen["earlier"] == {"k3": ("false positive", "a class"), "a|b|c|d|e|f|comma-repealed": ("uncertain", "left the tier")}
    # a row a rule moved to another tier, same result, by key or by id: read for this category, kept
    pub["fault:comma-repealed"] = {"m1|comma-repealed": {"id": "S5"}, "m2|comma-repealed": {"id": "S6"}}
    p.write_text(json.dumps({"S1": ["confirmed", ""], "k2": ["confirmed", ""], "m1|comma-repealed": ["confirmed", "a"],
                             "S6": ["uncertain", "b"]}))
    V.record_file("spent:comma-repealed", str(p))
    assert seen["earlier"] == {"m1|comma-repealed": ("confirmed", "a"), "m2|comma-repealed": ("uncertain", "b")}
    # a tier with no sample has no reading of its own to take it from
    monkeypatch.setattr(V, "sample", lambda cat, pub: ["m1|comma-repealed"] if not cat.startswith("spent") else ["k1", "k2"])
    pub["cured:comma-repealed"] = pub.pop("fault:comma-repealed")
    V.record_file("spent:comma-repealed", str(p))
    assert seen["earlier"] == {"m1|comma-repealed": ("confirmed", "a"), "m2|comma-repealed": ("uncertain", "b")}
    # but a row in the other tier's own sample is a reading of that sample, not of this one
    pub["fault:comma-repealed"] = pub.pop("cured:comma-repealed")
    with pytest.raises(SystemExit):
        V.record_file("spent:comma-repealed", str(p))
    p.write_text(json.dumps({"S1": ["confirmed", ""], "k2": ["confirmed", ""], "S404": ["confirmed", ""]}))
    with pytest.raises(SystemExit):
        V.record_file("spent:comma-repealed", str(p))  # an id that names no row: a reading that would be lost


def test_a_result_read_in_full_is_reported_by_its_reading_not_by_a_sample():
    # the fault tier of these results holds only what a reading confirmed: a sample of it confirms itself
    import report
    rows = [{"tier": "fault", "result": "comma-missing"}, {"tier": "fault", "result": "comma-missing"},
            {"tier": "unconfirmed", "result": "comma-missing"}, {"tier": "fault", "result": "article-missing"},
            {"tier": "fault", "result": "act-repealed"}]
    lines = report.read_in_full(rows)
    assert "| cites a comma the article does not have | 3 | 2 | 1 |" in lines
    assert "| cites an article the act never had | 1 | 1 | 0 |" in lines
    assert not any("repealed" in line for line in lines)
    assert report.read_in_full([{"tier": "fault", "result": "act-repealed"}]) == []


def test_a_confirmed_reading_stays_confirmed_when_its_provision_is_spent():
    # the reading confirmed the article is not there; that the citing words are a budget entry of years gone by
    # moves the reference out of the faults, not out of the confirmed readings
    import report
    rows = [{"tier": "fault", "result": "article-missing"}, {"tier": "spent", "result": "article-missing"},
            {"tier": "expired", "result": "article-missing"}, {"tier": "unconfirmed", "result": "article-missing"},
            {"tier": "cured", "result": "article-missing"}]
    lines = report.read_in_full(rows)
    assert lines[0] == "| Read in full | References read | Confirmed | Not confirmed |"
    assert "| cites an article the act never had | 5 | 4 | 1 |" in lines
    assert lines[-1] == ("Of the confirmed references 2 sit in a spent or expired provision and 1 is redirected by a clause of "
                         "the law: they are reported apart, not as faults.")
    assert report.read_in_full(rows[:2])[-1] == ("Of the confirmed references 1 sits in a spent or expired provision: it is "
                                                 "reported apart, not as a fault.")
    assert report.read_in_full([rows[0], rows[4], rows[4]])[-1] == (
        "Of the confirmed references 2 are redirected by a clause of the law: they are reported apart, not as faults.")
    plain = report.read_in_full([{"tier": "fault", "result": "article-missing"}])
    assert plain[-1] == "| cites an article the act never had | 1 | 1 | 0 |"  # no sentence when none is spent


def test_the_page_lists_spent_provisions_and_doubtful_repeals_apart_from_the_faults():
    import report
    row = {"citing": "legge:1962-10-31;1503", "article": "Art. 5.", "comma": ""}
    rows = [dict(row, tier="spent", result="act-repealed"), dict(row, tier="spent", result="act-repealed", comma="2."),
            dict(row, tier="repeal in doubt", result="article-repealed"), dict(row, tier="fault", result="act-repealed"),
            dict(row, tier="cured", result="act-repealed"), dict(row, tier="expired", result="comma-repealed")]
    lines = report.apart_table(rows)
    assert lines[:2] == ["| Tier | Result | References | Citing provisions |", "|---|---|--:|--:|"]
    tiers = [line.split("|")[1].split(":")[0].strip() for line in lines[2:]]
    assert tiers == ["cured", "spent", "expired", "repeal in doubt"]  # the faults are not in this table
    assert lines[3].endswith("| cites an act repealed in full | 2 | 2 |")
    assert "by its own words" in lines[4] and lines[4].endswith("| cites a repealed comma | 1 | 1 |")
    assert "data/state-repeal-reviews.json" in lines[5] and lines[5].endswith("| cites a repealed article | 1 | 1 |")


def test_no_sample_stands_in_for_a_full_reading():
    if not os.path.exists(V.VERDICTS):
        pytest.skip("no verdicts yet")
    v = json.load(open(V.VERDICTS, encoding="utf-8"))
    assert not [c for c in v["categories"] if c.split(":")[1] in F.READ]


def test_the_page_says_how_the_repeals_dated_before_the_citing_act_were_read():
    import report
    row = {"tier": "fault", "result": "article-repealed", "citing": "legge:1993-12-04;489", "repeal_date": "1993-09-01"}
    rows = [dict(row, timing="born broken"), dict(row, timing="broken later"), dict(row, timing="broken later"),
            dict(row, timing=""), dict(row, timing="broken later", repeal_date="1999-01-01"),
            dict(row, timing="born broken", tier="cured")]
    assert report.deferred(rows) == (
        "4 of the faults cite a text whose repeal was enacted before the citing act. Read in the text in force on "
        "the citing act's date (data/state-vigenza.json), 1 was already out of force (born broken), 2 were still in "
        "force (the repeal took effect later: broken later) and 1 is left without a timing.")
    assert report.deferred([dict(row, repeal_date="1999-01-01", timing="broken later")]) == ""


def test_the_page_says_how_many_cures_rest_on_a_condition_not_checked(tmp_path):
    import report
    code, cpp88 = "decreto.legislativo:2010-03-15;66", ["decreto.legislativo:1989-07-28;271", "art_208"]
    cures = _cures(tmp_path, [{"target": _CPP, "clause": cpp88, "covers": "all"}],
                   general=[{"repealed_by": code, "clause": [code, "art_2115"], "covers": "uncertain"}])
    row = {"tier": "cured", "result": "act-repealed", "citing": "legge:1975-07-26;354", "article": "Art. 4.", "comma": "",
           "target": _CPP, "d": "[5, 0, 0, 0]", "target_comma": "", "repealer": "", "cured_by": json.dumps(cpp88)}
    army = dict(row, target="legge:1958-02-27;295", d="", repealer=code, cured_by=json.dumps([code, "art_2115"]))
    fault = dict(row, tier="fault", cured_by="")
    assert report.cured_readings([row, row, army, fault], cures) == (
        "Of the 3 cured references, 2 are covered by the plain words of their redirect clause; for 1 the clause sets "
        "a condition, or can be read more narrowly, and that was not checked reference by reference "
        "(data/state-cures.json).")
    assert report.cured_readings([fault], cures) == ""


def test_the_state_page_reports_the_result_files():
    import report
    if not os.path.exists(report.DOC) or not os.path.exists(os.path.join(RESULTS, "findings.csv")):
        pytest.skip("no state results yet")
    doc = open(report.DOC, encoding="utf-8").read()
    a, b = doc.index(report.START) + len(report.START), doc.index(report.END)
    assert doc[a:b].strip() == report.block().strip()


def test_wilson_bound():
    assert V.wilson_lower(0, 0) == 0.0
    assert abs(V.wilson_lower(40, 40) - 0.9124) < 1e-3
    assert abs(V.wilson_lower(36, 40) - 0.7699) < 1e-3


def test_axioms_are_propext_at_most():
    path = os.path.join(RESULTS, "axioms.txt")
    if not os.path.exists(path):
        pytest.skip("audit not run")
    for line in open(path, encoding="utf-8"):
        assert line.rstrip().endswith("does not depend on any axioms") or line.rstrip().endswith("[propext]"), line


def test_the_state_page_says_what_was_read_in_earlier_rounds():
    import report
    v = {"categories": {"expired:comma-repealed": {"read_before": [
        {"verdict": "confirmed"}, {"verdict": "false positive"}, {"verdict": "uncertain"}, {"verdict": "false positive"}]},
                        "fault:act-repealed": {}},
         "held_out": {"tier": "expired", "read_before": [{"verdict": "confirmed"}] * 29 + [{"verdict": "uncertain"}]}}
    assert report.read_before(v) == (
        "Read in an earlier round and no longer in a sample, as a change of the rules took the row out of the tier or "
        "out of the sample (kept in results/state/verdicts.json under \"read_before\"): expired:comma-repealed 4 "
        "(1 confirmed, 2 false positives, 1 uncertain). Read in an earlier held-out round of the expired tier, drawn "
        "again with a new seed: 30 (29 confirmed, 1 uncertain).")
    assert report.read_before({"categories": {"fault:act-repealed": {}}}) == ""


def _named(t):
    """As _articles, with the act: [(article, comma, act)], "" for the law itself."""
    old = R.IX
    R.IX = {"acts": dict.fromkeys(["decreto.legislativo:2010-03-26;59", "legge:2021-12-30;234", "legge:1975-08-06;427"]),
            "by_dn": {}, "by_kyn": {}}
    try:
        ctx = R.Ctx({"key": "legge:2000-02-02;7", "date": "2000-02-02"}, 0, {}, set())
        return [(DG.show(tuple(r["d"])), r["comma"] and r["comma"][0], "" if r["key"] == R.SELF else r["key"])
                for r in R.extract(ctx, 0, t, []) if not r.get("also")]
    finally:
        R.IX = old


def test_the_act_is_read_after_a_range_of_commi():
    # l.r. Piemonte 3/2015 art. 2: art. 71 was read as one of the regional law (#36)
    dlgs, legge = "decreto.legislativo:2010-03-26;59", "legge:2021-12-30;234"
    assert _named("dell'articolo 71, commi da 1 a 5 del decreto legislativo 26 marzo 2010, n. 59") == [("71", 1, dlgs)]
    assert _named("dell'articolo 1, commi dal 687 al 689, della legge 30 dicembre 2021, n. 234") == [("1", 687, legge)]
    assert _named("dell'articolo 1, comma da 682 a 686 e comma 722, della legge 30 dicembre 2021, n. 234") == [("1", 682, legge)]
    for said, comma in (("commi da 2 a 2-quater e 2-septies", 2), ("commi da 8-sexies a 8-terdecies", 8), ("commi 1, da 3 a 5 e 7", 1),
                        ("commi dal primo al terzo", 1), ("commi da sesto a undicesimo", 6), ("i commi dal quarto all'ultimo", 4),
                        ("dal secondo al quarto comma", 2), ("dal 2° al 4° comma", 2), ("dal comma 2 al comma 4", 2),
                        ("comma 1, lettere da a) ad f)", 1), ("comma 1, lettere da c-bis) a c-quinquies)", 1), ("comma 1, lettere da A a D", 1),
                        ("comma 2, lettere dalla a) alla f)", 2), ("comma 4, dalla lettera a) alla lettera g)", 4),
                        ("comma 2, lettera a), numeri da 1) a 6)", 2), ("comma 1, punti da 2 a 6", 1), ("comma 2, periodi dal secondo al quarto", 2)):
        assert _named(f"dell'articolo 5, {said}, del decreto legislativo 26 marzo 2010, n. 59") == [("5", comma, dlgs)], said


def test_a_list_goes_on_after_a_range_of_commi():
    dlgs = "decreto.legislativo:2010-03-26;59"
    assert _named("degli articoli 71, commi da 1 a 5, 72, comma 2, e 73 del decreto legislativo 26 marzo 2010, n. 59") == [
        ("71", 1, dlgs), ("72", 2, dlgs), ("73", None, dlgs)]
    assert _named("degli articoli 30, comma 1, lettere da a) a l), 31 e 32, comma 1, lettera a), del decreto legislativo 26 marzo 2010, n. 59") == [
        ("30", 1, dlgs), ("31", None, dlgs), ("32", 1, dlgs)]
    # the numbers after a range are commi as they are after "commi 1, 5"
    assert _named("dell'articolo 71, commi da 1 a 5, 8 e 9, del decreto legislativo 26 marzo 2010, n. 59") == [("71", 1, dlgs)]


def test_a_range_of_articles_in_a_list_is_of_the_act_the_list_names():
    legge = "legge:1975-08-06;427"
    assert _named("dagli articoli 1, 2, e da 4 a 6 della legge 6 agosto 1975, n. 427") == [
        ("1", None, legge), ("2", None, legge), ("4", None, legge), ("5", None, legge), ("6", None, legge)]
    assert _named("dagli articoli 14, dal 16 al 18 della legge 6 agosto 1975, n. 427") == [
        ("14", None, legge), ("16", None, legge), ("17", None, legge), ("18", None, legge)]
    assert _named("dagli articoli da 1 a 2, da 5 a 6, 8 della legge 6 agosto 1975, n. 427") == [
        (n, None, legge) for n in ("1", "2", "5", "6", "8")]
    assert _named("dagli articoli 18, commi 3 e 3-bis, da 20 a 21 della legge 6 agosto 1975, n. 427") == [
        ("18", 3, legge), ("20", None, legge), ("21", None, legge)]


def test_what_is_no_range_of_the_article_stops_the_reader_as_before():
    # sums, years and what is to be done are not commi, nor articles
    for t in ("dell'articolo 17, comma 1, da 25 a 75 euro", "dell'articolo 17, da corrispondersi al fondo", "dell'articolo 17 da 3 a 5 anni",
              "degli articoli 16 e 17, da 25 a 75 euro", "dell'articolo 17, comma 1, da destinare al fondo"):
        got = _named(t)
        assert got[-1][0] == "17" and all(act == "" for _, _, act in got) and len(got) == t.count("16") + 1, t


def test_a_list_before_running_words_is_read_when_a_conjunction_joins_them():
    # d.lgs. 113/2022 art. 1: "35-duodecies e la relativa disciplina di attuazione" (#36)
    said = [("34", None, ""), ("35", 2, ""), ("35-bis", None, ""), ("36", 1, "")]
    for after in ("si applicano", "e la relativa disciplina", "nonche' le norme di attuazione", "o altre norme", "e, in quanto compatibile, il regolamento"):
        got = _named(f"gli articoli 34, 35, commi 2 e 3, 35-bis e 36, comma 1, {after}")
        assert [g[0] for g in got] == [g[0] for g in said] and got[2:] == said[2:], after
    # a number just before the running words is not an article, with or without the conjunction
    for t in ("l'articolo 17, comma 1, e 25 e la quota", "gli articoli 16 e 17, comma 1, e 25 e la quota"):
        assert _named(t)[-1][0] == "17", t


def _judged(t, gone=(), gone_commi=(), commi=6, status="live"):
    """The references of t to l. 427/1975, a law of 40 articles with six commi each, judged: [(article, comma, result)]. gone:
    its repealed articles; gone_commi: the repealed commi of each article."""
    law = "legge:1975-08-06;427"
    ds = [(n, r, 0, 0) for n in range(1, 41) for r in ((0, 2) if n in (3, 9) else (0,))]
    arts = {d: (d[:2] in gone, {(c, 1): c in gone_commi for c in range(1, commi + 1)}, "", {}) for d in ds}
    old = R.IX, R._TEXTS
    R.IX = {"acts": {law: R.ixm.Act("legge", "1975-08-06", "427", "", status, "", [("", arts, len(arts), 0)])}, "by_dn": {}, "by_kyn": {}}
    R._TEXTS = {law: ""}
    try:
        ctx = R.Ctx({"key": "legge:2000-02-02;7", "date": "2000-02-02", "parts": []}, 0, {}, set())
        refs = R.extract(ctx, 0, t, [])
        for r in refs:
            r["ci"], r["_t"] = 0, t
            r["_res"], r["_detail"] = R.check(r, ctx)
        R.judge_ranges(refs, t)
        return [(DG.show(tuple(r["d"])), r["comma"] and r["comma"][0], r["_res"]) for r in refs]
    finally:
        R.IX, R._TEXTS = old


def test_a_range_of_commi_holds_while_one_of_them_is_in_force():
    # d.l. 87/2018 art. 9: "commi da 1 a 5" was judged by the first comma alone (#36)
    law = "della legge 6 agosto 1975, n. 427"
    for said in ("commi da 2 a 5", "commi dal 2 al 5", "commi da 2 fino a 5", "commi da 2 sino al 5", "dal secondo al quinto comma", "commi dal secondo al quinto",
                 "dal 2° al 5° comma", "dal comma 2 al comma 5", "commi dall'2 al 5"):
        t = f"dell'articolo 7, {said}, {law}"
        assert _judged(t, gone_commi=(2, 3)) == [("7", 2, "ok-range")], said
        assert _judged(t, gone_commi=(2, 3, 4, 5)) == [("7", 2, "comma-repealed")], said
        assert _judged(t, gone_commi=(3, 4)) == [("7", 2, "ok")], said
    # the comma that holds stands outside the range, or the range is not one of commi
    assert _judged(f"dell'articolo 7, commi da 2 a 4, {law}", gone_commi=(2, 3, 4)) == [("7", 2, "comma-repealed")]
    assert _judged(f"dell'articolo 7, comma 2, lettere da a) a d), {law}", gone_commi=(2,)) == [("7", 2, "comma-repealed")]
    for said in ("commi 2 e da 4 a 6", "comma 2 e commi da 4 a 6"):
        assert _judged(f"dell'articolo 7, {said}, {law}", gone_commi=(2,)) == [("7", 2, "comma-repealed")], said
    # the whole article is gone, and with it every comma
    assert _judged(f"dell'articolo 7, commi da 2 a 5, {law}", gone=((7, 0),)) == [("7", 2, "article-repealed")]
    # a comma the article does not have, and none of the others
    assert _judged(f"dell'articolo 7, commi da 7 a 9, {law}") == [("7", 7, "comma-missing")]
    assert _judged(f"dell'articolo 7, commi da 5 a 9, {law}", gone_commi=(5,)) == [("7", 5, "ok-range")]
    # comma 01 stands before comma 1 (#11), and a range can begin with it
    assert R.commi_of("commi da 01 a 3") == {"comma": (0, 1), "comma_to": (3, 1)}


def test_a_range_of_articles_holds_while_one_of_them_is_in_force():
    law = "della legge 6 agosto 1975, n. 427"
    for said in ("articoli da 5 a 7", "articoli dal 5 al 7", "articoli dal 5 fino al 7", "articoli dall'5 al 7"):
        assert _judged(f"degli {said} {law}", gone=((5, 0), (6, 0))) == [("5", None, "ok-range"), ("6", None, "ok-range"), ("7", None, "ok")], said
        assert [r for *_, r in _judged(f"degli {said} {law}", gone=((5, 0), (6, 0), (7, 0)))] == ["article-repealed"] * 3, said
    # as an item of a list, however it begins ("dal", "da")
    for said in ("12, da 20 a 21", "12, dal 20 al 21", "12, comma 1, e dal 20 al 21"):
        got = _judged(f"degli articoli {said} {law}", gone=((12, 0), (20, 0)))
        assert [r for *_, r in got] == ["article-repealed", "ok-range", "ok"], said


def test_a_range_is_read_with_its_two_ends_and_the_numbers_between_them():
    law = "della legge 6 agosto 1975, n. 427"
    assert [d for d, _, _ in _judged(f"degli articoli da 3-bis a 6 {law}")] == ["3-bis", "4", "5", "6"]
    assert [d for d, _, _ in _judged(f"degli articoli 1, 2 e da 7 a 9-bis {law}")] == ["1", "2", "7", "8", "9", "9-bis"]
    # which others stand between them the act says: here art. 9-bis, in force
    gone = tuple((n, 0) for n in (8, 9, 10))
    assert [r for *_, r in _judged(f"degli articoli da 8 a 10 {law}", gone=gone)] == ["ok-range"] * 3
    assert [r for *_, r in _judged(f"degli articoli da 8 a 10 {law}", gone=gone + ((9, 2),))] == ["article-repealed"] * 3
    assert [r for *_, r in _judged(f"degli articoli da 8 a 9 {law}", gone=gone)] == ["article-repealed"] * 2
    assert [r for *_, r in _judged(f"degli articoli da 8 a 10 {law}", status="lapsed")] == ["act-lapsed"] * 3
    # with more than 50 numbers between them, the ends alone
    assert R.cite.range_articles("2", "60") == [(2, 0, 0, 0), (60, 0, 0, 0)] and len(R.cite.range_articles("2", "52")) == 51
    assert R.cite.range_articles("7", "7") == R.cite.range_articles("9", "7") == R.cite.range_articles("0", "7") == []


def test_the_articles_between_the_ends_of_a_range_are_of_the_act_the_links_give_the_ends():
    def read(t, own=(), linked=(0, -1), more=()):
        """The act of each article of the range in t, a law with the articles own. The numbers of the range whose places are in
        linked, and the words in more, are links to l. 5/1990."""
        numbers = list(re.finditer(r"\d+", t))
        tags = [[m.start(), m.end(), f"{_TO_LAW5}#art_{m.group()}"] for m in (numbers[i] for i in linked)]
        tags += [[t.index(w), t.index(w) + len(w), h] for w, h in more]
        arts = {(n, 0, 0, 0): (False, {}, "", {}) for n in own}
        old = R.IX
        R.IX = {"acts": {_LAW5: None, "legge:1991-03-01;8": None, "legge:2000-02-02;7": R.ixm.Act("legge", "2000-02-02", "7", "", "live", "", [("", arts, len(arts), 0)])},
                "by_dn": {}, "by_kyn": {}}
        try:
            ctx = R.Ctx({"key": "legge:2000-02-02;7", "date": "2000-02-02"}, 0, {}, set())
            return [(r["d"][0], r["key"], r["how"][0]) for r in R.extract(ctx, 0, t, tags) if r["d"]]
        finally:
            R.IX = old
    whole = [(n, _LAW5, "tag") for n in (87, 88, 89, 90)]
    # r.d. 1736/1933 in d.lgs. 73/2022: the act stands before the articles, and Normattiva links the ends alone (#36)
    assert read("gli articoli da 87 a 90 sono abrogati") == whole
    # words that name an act without its number ("del decreto del Ministro della giustizia 27 marzo 2000, n. 264")
    assert read("gli articoli da 87 a 90 del decreto del Ministro della giustizia") == whole
    assert read("gli articoli da 87 a 90 e l'articolo 95 della convenzione")[:4] == whole
    # words too long to follow to the act
    assert read(f"gli articoli da 87 a 90, commi {', '.join(map(str, range(1, 90)))}, della convenzione", linked=(0, 1)) == whole
    # the range alone, not the article before it, which this law has
    assert read("l'articolo 5 si applica; gli articoli da 87 a 90 sono abrogati", own=(5,), linked=(1, 2)) == [(5, R.SELF, "bare")] + whole
    # one link is enough
    assert read("gli articoli da 87 a 90 sono abrogati", linked=(0,)) == read("gli articoli da 87 a 90 sono abrogati", linked=(1,)) == whole
    # this law has both ends: the links and the bare numbers disagree on the whole range
    doubt = [(n, R.UNRES, "tag-conflict") for n in (87, 88, 89, 90)]
    assert read("gli articoli da 87 a 90 sono abrogati", own=(87, 88, 89, 90)) == doubt
    # no link, no change; and what the words say stands
    assert read("gli articoli da 87 a 90 sono abrogati", linked=()) == [(n, R.SELF, "bare") for n in (87, 88, 89, 90)]
    assert {k for _, k, _ in read("gli articoli da 87 a 90 della legge 1 marzo 1991, n. 8", linked=(0, 1))} == {"legge:1991-03-01;8"}
    # each end stands as its link says, and where the two do not say the same the articles between them are in doubt. This law
    # has one end: d.lgs. 71/2001, art. 3, "gli articoli da 1 a 24, ed i commi ... del regio decreto 3 giugno 1924, n. 969",
    # with both ends linked to another act
    t = "gli articoli da 87 a 90 sono abrogati"
    first, last = (87, _LAW5, "tag"), (90, _LAW5, "tag")
    assert read(t, own=(87,)) == read(t, own=(87, 88, 89)) == doubt[:3] + [last]
    assert read(t, own=(90,)) == [first] + doubt[1:]
    # the two ends are linked to two acts, of which this law has neither end, one or both
    law8 = [("90", "/akn/it/act/legge/stato/1991-03-01/8/!main#art_90")]
    assert read(t, linked=(0,), more=law8) == [first] + doubt[1:3] + [(90, "legge:1991-03-01;8", "tag")]
    assert read(t, own=(90,), linked=(0,), more=law8) == [first] + doubt[1:]
    assert read(t, own=(87, 88, 89, 90), linked=(0,), more=law8) == doubt
    # one of them is a link to this law
    this = [("90", "/akn/it/act/legge/stato/2000-02-02/7/!main#art_90")]
    assert read(t, own=(90,), linked=(0,), more=this) == [first] + doubt[1:3] + [(90, R.SELF, "bare")]
    assert read(t, own=(87, 90), linked=(), more=this) == [(n, R.SELF, "bare") for n in (87, 88, 89, 90)]
    # an end linked twice: to one act it is still a link alone, that the words do not confirm; to two acts it says neither
    again = [("87", f"{_TO_LAW5}#art_87")]
    assert read(t, linked=(0,), more=again)[1:] == read(t, more=again)[1:3] + [last] == whole[1:]
    assert read(t, linked=(0,), more=[("87", law8[0][1].replace("art_90", "art_87"))])[1:] == doubt[1:]
    # two acts outside the corpus are two acts, and one of them is one
    eu = [(str(n), f"/akn/it/act/regolamento//2016/{a}/!main#art_{n}") for n, a in ((87, 679), (90, 680))]
    assert [x[1:] for x in read(t, linked=(), more=eu)] == [(R.OUTSIDE, "tag"), (R.UNRES, "tag-conflict"), (R.UNRES, "tag-conflict"), (R.OUTSIDE, "tag")]
    eu[1] = ("90", eu[1][1].replace("680", "679"))
    assert [x[1:] for x in read(t, linked=(), more=eu)] == [(R.OUTSIDE, "tag")] * 4


def test_the_article_after_a_range_of_commi_is_an_article_where_the_words_announce_more():
    dlgs = "decreto.legislativo:2010-03-26;59"
    law = "del decreto legislativo 26 marzo 2010, n. 59"
    # "articoli" and one read so far: the number the conjunction adds is the next (#36)
    for said in ("71, commi da 1 a 5, e 72", "71, commi da 1 a 5 e 72", "71, commi dal 2 al 5, nonché 72"):
        assert [(a, act) for a, _, act in _named(f"degli articoli {said} {law}")] == [("71", dlgs), ("72", dlgs)], said
    assert [a for a, *_ in _named(f"degli articoli 2, commi da 9 a 9-quater, e 2-bis {law}")] == ["2", "2-bis"]
    # not after "articolo", nor where more than one was read, nor below the article
    for said in ("dell'articolo 71, commi da 1 a 5, e 72", "degli articoli 70, 71, commi da 1 a 5, e 72", "degli articoli 71, commi da 1 a 5, e 7",
                 "degli articoli 71, commi da 1 a 5, 72"):
        assert "72" not in [a for a, *_ in _named(f"{said} {law}")] and "7" not in [a for a, *_ in _named(f"{said} {law}")], said
    # the number that ends a list of commi is a comma, after a range as after any other
    for said in ("71, commi da 1 a 5, 7 e 72", "71, commi da 1 a 5 e 80° comma"):
        assert [a for a, *_ in _named(f"degli articoli {said} {law}")] == ["71"], said
    assert [a for a, *_ in _named(f"degli articoli 71, commi da 1 a 5, e 72, commi da 2 a 4 e 75 {law}")] == ["71", "72"]


def test_a_range_goes_up_from_the_article_before_it():
    law = "del decreto legislativo 26 marzo 2010, n. 59"
    read = lambda said: [(a, c) for a, c, _ in _named(f"{said} {law}")]
    # below the article, or after "articolo", or with nothing that joins it to the list, it is no range of articles
    assert read("degli articoli 12, comma 3, da 4 a 6") == [("12", 3)]
    assert read("dell'articolo 12, comma 3, da 20 a 22") == [("12", 3)]
    assert read("degli articoli 12, comma 3, lettera a) da 20 a 22") == [("12", 3)]
    # the list goes on above its last article
    assert read("degli articoli 2, da 4 a 6, 5 e 9") == [("2", None), ("4", None), ("5", None), ("6", None)]
    assert read("degli articoli da 1 a 2, 20 e 21") == read("degli articoli dal 1° al 2, 20 e 21") == [(n, None) for n in ("1", "2", "20", "21")]
    # the comma after a range is not one of each of its articles
    assert read("degli articoli 2, da 4 a 5, comma 2, e 9, comma 3") == [("2", None), ("4", None), ("5", None), ("9", 3)]
    # a range that a conjunction adds to a list of commi closes it, and the next number is an article
    assert read("degli articoli 71, commi 1, 2 e da 4 a 6, 72, comma 3") == [("71", 1), ("72", 3)]
    assert read("degli articoli 71, commi 1, 2 e da 4 a 6, 72") == [("71", 1), ("72", None)]
    assert read("degli articoli 5, 7 commi dal primo al terzo") == [("5", None), ("7", None)]
