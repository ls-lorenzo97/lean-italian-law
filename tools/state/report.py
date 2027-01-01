"""The numbers docs/state.md reports, computed from results/state.

  python3 -I tools/state/report.py           print the block
  python3 -I tools/state/report.py --write   replace the blocks in docs/state.md

The block sits between the markers <!-- numbers --> and <!-- /numbers --> and
tests/test_state.py checks it matches this output, so the page cannot drift
from the files it describes. A second block, between <!-- sample --> and
<!-- /sample -->, gives the sample of results/state/sample.json (tools/state/sample.py).
"""
import collections
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import findings as F  # noqa: E402
import putoff  # noqa: E402
import sample as S  # noqa: E402
RESULTS = os.path.join(ROOT, "results", "state")
DOC = os.path.join(ROOT, "docs", "state.md")
START, END = "<!-- numbers -->", "<!-- /numbers -->"
SAMPLE_START, SAMPLE_END = "<!-- sample -->", "<!-- /sample -->"

RESULT_NAMES = {
    "act-repealed": "cites an act repealed in full",
    "act-lapsed": "cites a decree-law that lapsed unconverted",
    "article-repealed": "cites a repealed article",
    "article-missing": "cites an article the act never had",
    "comma-repealed": "cites a repealed comma",
    "comma-missing": "cites a comma the article does not have",
    "act-repeal-listed": "cites an act Normattiva lists as repealed but still serves as in force",
}
ORDER = ["act-repealed", "act-lapsed", "article-repealed", "article-missing", "comma-repealed", "comma-missing"]
TEXT_NAMES = {"date": "impossible date", "deadline": "deadline already passed on the day the words were published",
              "repeat": "word written twice", "repeat-group": "group of words written twice"}


READ = ("article-missing", "comma-missing")  # results that count only once read (tools/state/findings.py)
REPEALS = ("act-repealed", "article-repealed", "comma-repealed")


def fmt(n: int) -> str:
    return f"{n:,}"


def read_in_full(rows: list) -> list:
    """The table of the results that are read one by one: how many the reading confirmed.
    Their fault tier holds only confirmed references, so no sample is drawn from it. A confirmed
    reference in a spent or expired provision (tools/state/apart.py), or that a clause redirects, is
    reported apart: the sentence says how many."""
    out, over, cured = [], 0, 0
    for res in READ:
        rs = [r for r in rows if r["result"] == res]
        if rs:
            ok = sum(1 for r in rs if r["tier"] != "unconfirmed")
            over += sum(1 for r in rs if r["tier"] not in ("fault", "unconfirmed", "cured"))
            cured += sum(1 for r in rs if r["tier"] == "cured")
            out.append(f"| {RESULT_NAMES[res]} | {fmt(len(rs))} | {fmt(ok)} | {fmt(len(rs) - ok)} |")
    if out:
        out = ["| Read in full | References read | Confirmed | Not confirmed |", "|---|--:|--:|--:|"] + out
    said = [f"{fmt(over)} {'sits' if over == 1 else 'sit'} in a spent or expired provision"] if over else []
    said += [f"{fmt(cured)} {'is' if cured == 1 else 'are'} redirected by a clause of the law"] if cured else []
    if said:
        out += ["", f"Of the confirmed references {' and '.join(said)}: " + (
            "it is reported apart, not as a fault." if over + cured == 1 else "they are reported apart, not as faults.")]
    return out


# the tiers reported apart, in the order the table lists them
APART = (("cured", "cured: the dead text is cited, but a clause of the law redirects the reference"),
         ("spent", "spent: the citing provision is an entry of a budget act for a year gone by, or a spending rule for "
                   "named years gone by"),
         ("expired", "expired: the sentence that holds the reference has run its course by its own words: an act about "
                     "one case, a term gone by, a class of past cases closed fifty years ago or more, a staff agreement "
                     "for years gone by, or a rule for named years gone by, where a reading says that it has nothing left "
                     "to do (data/state-expired-reviews.json)"),
         ("repeal in doubt", "repeal in doubt: Normattiva marks the cited provision as repealed, but its own note leaves part "
                             "of it in force, starts the repeal from an event it does not date, or says the repealing "
                             "provision was struck down (data/state-repeal-reviews.json)"),
         ("lapsed", "lapsed: mostly deliberate references within chains of reiterated decree-laws"),
         ("probable", "probable: Normattiva's own data disagree with themselves"),
         ("unconfirmed", "unconfirmed: the article or comma is absent from Normattiva's text, but a reading did not "
                         "confirm the reference is wrong (data/state-reviews.json)"))


def apart_table(rows: list) -> list:
    """The table of the references that are not counted as faults, by tier and result."""
    out = ["| Tier | Result | References | Citing provisions |", "|---|---|--:|--:|"]
    for tier, label in APART:
        for res in ORDER + ["act-repeal-listed"]:
            rs = [r for r in rows if r["tier"] == tier and r["result"] == res]
            if rs:
                out.append(f"| {label} | {RESULT_NAMES[res]} | {fmt(len(rs))} | "
                           f"{fmt(len({(r['citing'], r['article'], r['comma']) for r in rs}))} |")
    return out


def deferred(rows: list) -> str:
    """One sentence on the faults whose repeal is dated before the citing act: a repeal can
    take effect after it is enacted, so these are dated by a reading (tools/state/vigenza.py)."""
    rs = [r for r in rows if r["tier"] == "fault" and r["result"] in REPEALS and r["repeal_date"]
          and r["citing"].split(":")[-1].split(";")[0] > r["repeal_date"] and not putoff.day_of(r.get("detail"))]
    if not rs:
        return ""
    by = {k: sum(1 for r in rs if r["timing"] == k) for k in ("born broken", "broken later", "")}

    def be(n, one, many):
        return f"{fmt(n)} {one if n == 1 else many}"
    return (f"{fmt(len(rs))} of the faults cite a text whose repeal was enacted before the citing act. Read in the "
            f"text in force on the citing act's date (data/state-vigenza.json), {be(by['born broken'], 'was', 'were')} "
            f"already out of force (born broken), {be(by['broken later'], 'was', 'were')} still in force (the repeal "
            f"took effect later: broken later) and {be(by[''], 'is', 'are')} left without a timing.")


def put_off(rows: list) -> str:
    """What the page says of the faults that rest on a clause read (tools/state/putoff.py)."""
    ours = [r.get("target") for r in rows if r["tier"] == "fault" and putoff.day_of(r.get("detail"))]
    listed = sum(map({e["act"] for e in putoff.read().get("listed", ())}.__contains__, ours))
    n, out = len(ours) - listed, []
    if n:
        out.append(f"{fmt(n)} of the faults cite{'s' if n == 1 else ''} a text that Normattiva still serves as in force, though the day a "
                   f"clause put its repeal off to has come: the clause and the day are in {putoff.NAME}, read by Claude (AI).")
    if listed:
        out.append(f"{fmt(listed)} {'more' if n else 'of the faults'} cite{'s' if listed == 1 else ''} an act that Normattiva lists as "
                   f"repealed and still serves as in force: the clause that ended it is in "
                   + ("the same file." if n else f"{putoff.NAME}, read by Claude (AI)."))
    return " ".join(out)


def cured_readings(rows: list, cures: dict) -> str:
    """One sentence on the cured references: how many the words of their clause cover, and how
    many only on a condition the clause sets (the reading of each clause: data/state-cures.json)."""
    n = {"covered": 0, "uncertain": 0}
    for r in rows:
        if r["tier"] == "cured" and r.get("cured_by"):
            f = dict(r, d=json.loads(r["d"]) if r["d"] else None,
                     target_comma=json.loads(r["target_comma"]) if r["target_comma"] else None)
            reading = F.clause_reading(cures, f, json.loads(r["cured_by"]))
            n[reading if reading == "covered" else "uncertain"] += 1
    if not n["covered"] + n["uncertain"]:
        return ""

    def be(k):
        return f"{fmt(k)} {'is' if k == 1 else 'are'}"
    return (f"Of the {fmt(n['covered'] + n['uncertain'])} cured references, {be(n['covered'])} covered by the plain "
            f"words of their redirect clause; for {fmt(n['uncertain'])} the clause sets a condition, or can be read more "
            f"narrowly, and that was not checked reference by reference (data/state-cures.json).")


def dates_read(rows: list) -> str:
    """How many of the references tools/state/dates.py dates have a reading, how many of the readings asked a
    page (dates.unasked says which ask none), how many have a date, how many readings are of rows that are no fault
    now, and how many of the references name an article in no text of its act, by the reason (unplaced, #30)."""
    keys = [r["key"] for r in rows if F.dated(r)]
    got = F.load_dates()
    read = [got[k] for k in keys if k in got]
    if not got:
        return ""
    lost = len(set(got) - {r["key"] for r in rows})
    apart = sum(1 for r in rows if r["key"] in got and r["tier"] != "fault" and F.datable(r))
    kept = len(got) - len(read) - apart - lost
    asked = sum(1 for d in read if d["asked"])
    none = len(read) - asked
    why = collections.Counter(r["unplaced"] for r in rows if r.get("unplaced") and F.dated(r))
    return (f"Dates (tools/state/dates.py): {fmt(len(read))} of the {fmt(len(keys))} faults whose target names an "
            f"article have a reading (data/state-dates.jsonl): {fmt(asked)} asked Normattiva's article pages, and "
            f"{fmt(sum(1 for d in read if d['target_ended']))} of them have the day the cited provision ended"
            + (f"; {fmt(none)} asked no page, and say{'s' * (none == 1)} why" if none else "") + "."
            + (f" {fmt(apart)} more reading{' is of a reference' if apart == 1 else 's are of references'} reported "
               f"apart." if apart else "")
            + (f" {fmt(kept)} more reading, of a row that takes no dates now, stays in the file." if kept == 1 else
               f" {fmt(kept)} more readings, of rows that take no dates now, stay in the file." if kept else "")
            + (f" {fmt(lost)} reading{' is' if lost == 1 else 's are'} in no row of the findings." if lost else "")
            + (f" {fmt(sum(why.values()))} of the {fmt(len(keys))} name an article the tools placed in no text of its "
               f"act: " + ", ".join(f"{fmt(n)} `{w}`" for w, n in sorted(why.items(), key=lambda x: (-x[1], x[0])))
               + " (see \"Dates\")." if why else ""))


def timed_by_day(rows: list) -> str:
    """How many references are timed by the day a reading says the cited text ended (findings.timing_of), in how
    many that day comes before the date the note gives, and how many of these the note's date alone would not
    show to be born broken (#9)."""
    rs = [(r, r["citing"].split(":")[-1].split(";")[0]) for r in rows if r.get("target_ended")]
    if not rs:
        return ""
    one = len(rs) == 1
    none = sum(1 for r, _ in rs if not r["timing"])
    before = [(r, d) for r, d in rs if r["repeal_date"] and r["target_ended"] < r["repeal_date"]]
    born = sum(1 for r, d in before if r["target_ended"] <= d <= r["repeal_date"])
    return (f"{fmt(len(rs))} reference{' is' if one else 's are'} timed by the day a reading says the cited text ended, "
            f"not by the date of the act today's note names: every reference to a provision takes the day a reading of "
            f"one of them gives."
            + (f" {fmt(none)} of them {'has' if none == 1 else 'have'} no timing all the same: "
               f"{'its' if none == 1 else 'their'} words were put in by a later act, or the text has no note of a "
               f"repeal." if none else "")
            + (f" In {fmt(len(before))} that day comes before the note's date: an earlier repeal, or one with effect "
               f"from an earlier day." if before else "")
            + (f" {fmt(born)} of these {'was' if born == 1 else 'were'} born broken, which the note's date does not "
               f"show: the text was gone when the citing act was made." if born else ""))


def cited_dates(rows: list, counts: dict) -> list:
    """The table and sentences on the cited act's identity (tools/state/citedates.py): the wrong dates and
    the acts that do not exist, the hints on what is wrong, and what was set aside."""
    faults = [r for r in rows if r["result"] == "date"]
    none = [r for r in rows if r["result"] == "no act"]
    if not counts.get("citedate:checked"):
        return []
    n = {k: sum(1 for r in faults if k in r["likely"]) for k in ("number:", "year:")}
    typed = sum(1 for r in faults if "type" in json.loads(r["mismatch"]))

    aside = [(k, w) for k, w in (
        ("type", "name the date and number of an act of another type"),
        ("capitals", "are written in capitals (the titles that lists of acts to repeal quote)"),
        ("split number", "have a number whose digits run on past those read (\"n. 1.350\", \"n. 24-10\")"),
        ("none", "name a number and year under which Normattiva holds no act, which alone does not show that there "
                 "is none (an act of the States before 1861, a number Normattiva's exports lack, a year held in part, "
                 "a decree of the Italian Social Republic, the number of a ministry's register)"),
        ("several", "name a number and year under which it holds more than one"),
        ("two series", "name a year in which the collection had two series of numbers, or its supplementary series"),
        ("own series", "name a decree of the President of the Council, or a \"decreto presidenziale\", under a number the "
                       "collection gives an act of another type (the Presidency numbers its internal decrees apart)"),
    ) if counts.get(f"citedate:{k}")]
    clauses = [f"{fmt(counts[f'citedate:{k}'])} {w}" for k, w in aside]
    listed = "; ".join(clauses[:-1]) + ("; and " if len(clauses) > 1 else "") + clauses[-1] if clauses else "none"
    def line(label, rs):
        return f"| {label} | {fmt(len(rs))} | {fmt(len({r['act'] for r in rs}))} | {fmt(len({r['cited'] for r in rs}))} |"

    why = {k: sum(1 for r in none if json.loads(r["mismatch"]) == [k]) for k in ("number", "year")}
    return ["| Citation of an act by type, date and number | Citations | Citing acts | Identities cited |",
            "|---|--:|--:|--:|",
            line("the date is wrong: no act has that date and number, and the one act held under that number and year has "
                 "another day or month", faults),
            line("there is no such act: the number is beyond the last of its year, or no act of that type was numbered "
                 "in that year", none),
            "",
            f"Of the citations of an act that does not exist, {fmt(why['number'])} have a number beyond the last of its "
            f"year and {fmt(why['year'])} a year without acts of that type. For {fmt(sum(1 for r in none if r['likely']))} "
            f"the index holds one act that the words seem to mean: the same type and date and a number one digit away, or "
            f"the same number and day in a year one digit away or at most ten years off.",
            "",
            f"Of the wrong dates, {fmt(typed)} name another type than the act held there, too. For {fmt(n['number:'])} the index "
            f"holds one act of the cited type made on the cited day under another number, so the number may be what "
            f"is wrong; for {fmt(n['year:'])}, one with the cited number and day in a year at most ten years off. "
            f"Checked: {fmt(counts['citedate:checked'])} citations by type, date and number. Set aside, not counted: "
            f"{listed}."]


def load_dates() -> list:
    path = os.path.join(RESULTS, "cited-dates.csv")
    if not os.path.exists(path):
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def load():
    with open(os.path.join(RESULTS, "findings.csv"), newline="") as f:
        rows = list(csv.DictReader(f))
    with open(os.path.join(RESULTS, "text-faults.csv"), newline="") as f:
        texts = list(csv.DictReader(f))
    counts = json.load(open(os.path.join(RESULTS, "counts.json")))
    vp = os.path.join(RESULTS, "verdicts.json")
    verdicts = json.load(open(vp)) if os.path.exists(vp) else {"categories": {}}
    bp = os.path.join(RESULTS, "build-times.json")
    build = json.load(open(bp)) if os.path.exists(bp) else {}
    return rows, texts, counts, verdicts, build


def block() -> str:
    rows, texts, counts, verdicts, build = load()
    out = []
    if counts.get("corpus:all"):
        out.append(f"Corpus: {fmt(counts['corpus:all'])} acts ({fmt(counts.get('corpus:live', 0))} live, "
                   f"{fmt(counts.get('corpus:repealed', 0))} repealed in full, {fmt(counts.get('corpus:lapsed', 0))} "
                   f"decree-laws lapsed unconverted, {fmt(counts.get('corpus:repeal-listed', 0))} listed as repealed "
                   f"but served as in force). {fmt(counts.get('corpus:unreadable-files', 0))} files of the exports were "
                   f"not read as XML and are left out (see Limits).")
        out.append("")
    faults = [r for r in rows if r["tier"] == "fault"]
    out.append("| Fault | Born broken | Broken later | Timing unknown | Total | Citing provisions | Dead provisions |")
    out.append("|---|--:|--:|--:|--:|--:|--:|")
    tot = {"born broken": 0, "broken later": 0, "": 0}
    for res in ORDER:
        rs = [r for r in faults if r["result"] == res]
        if not rs:
            continue
        by = {k: sum(1 for r in rs if r["timing"] == k) for k in tot}
        for k in tot:
            tot[k] += by[k]
        citing = {(r["citing"], r["article"], r["comma"]) for r in rs}
        dead = {(r["target"], r["d"], r["target_comma"]) for r in rs}
        out.append(f"| {RESULT_NAMES[res]} | {fmt(by['born broken'])} | {fmt(by['broken later'])} | {fmt(by[''])} | "
                   f"{fmt(len(rs))} | {fmt(len(citing))} | {fmt(len(dead))} |")
    citing = {(r["citing"], r["article"], r["comma"]) for r in faults}
    dead = {(r["target"], r["d"], r["target_comma"]) for r in faults}
    acts = {r["citing"] for r in faults}
    out.append(f"| **all faults** | **{fmt(tot['born broken'])}** | **{fmt(tot['broken later'])}** | **{fmt(tot[''])}** | "
               f"**{fmt(len(faults))}** | **{fmt(len(citing))}** | **{fmt(len(dead))}** |")
    out.append("")
    out.append(f"The faults sit in {fmt(len(acts))} live acts. Judged references: {fmt(counts.get('judged:all', 0))} "
               f"({fmt(counts.get('judged:ok', 0))} to an article that is there, and to its comma where the "
               f"article's commi are numbered without doubt, "
               f"{fmt(counts.get('judged:ok-act', 0))} to a live act as a whole).")
    if deferred(rows):
        out.append("")
        out.append(deferred(rows))
    if put_off(rows):
        out.append("")
        out.append(put_off(rows))
    out.append("")
    out.append("Reported apart, not in the headline:")
    out.append("")
    out.extend(apart_table(rows))
    conditional = cured_readings(rows, F.load_cures())
    if conditional:
        out.append("")
        out.append(conditional)
    if read_in_full(rows):
        out.append("")
        out.extend(read_in_full(rows))
    if dates_read(rows):
        out += ["", dates_read(rows)]
        if timed_by_day(rows):
            out += ["", timed_by_day(rows)]
    out.append("")
    out.append("| Text fault | Occurrences | Acts |")
    out.append("|---|--:|--:|")
    for kind in TEXT_NAMES:
        ts = [t for t in texts if t["kind"] == kind]
        out.append(f"| {TEXT_NAMES[kind]} | {fmt(len(ts))} | {fmt(len({t['act'] for t in ts}))} |")
    dates = cited_dates(load_dates(), counts)
    if dates:
        out.append("")
        out.extend(dates)
    cats = verdicts.get("categories", {})
    if cats:
        out.append("")
        out.append("| Sample | Population (distinct references / groups) | Read | Confirmed | Wilson 95% lower bound |")
        out.append("|---|--:|--:|--:|--:|")
        for cat in sorted(cats, key=lambda c: (c.split(":")[0] != "fault", c.split(":")[0] != "text", c)):
            b = cats[cat]
            out.append(f"| {cat} | {fmt(b['population_rows'])} / {fmt(b['population_groups'])} | {b['read']} | "
                       f"{b['confirmed']} | {b['wilson95_lower']:.3f} |")
        h = verdicts.get("held_out")
        if h:  # drawn from the groups of the tier nobody had read, after its rules were last changed (verdicts.py)
            out.append(f"| {h['tier']}, held out (the groups none of whose rows was read before) | "
                       f"{fmt(h['eligible_rows'])} / {fmt(h['eligible_groups'])} | "
                       f"{h['read']} | {h['confirmed']} | {h['wilson95_lower']:.3f} |")
        if read_before(verdicts):
            out.append("")
            out.append(read_before(verdicts))
    if build:
        out.append("")
        out.append("| Stage | Wall time |")
        out.append("|---|--:|")
        for stage, secs in build.get("stages", {}).items():
            m, s = divmod(int(round(secs)), 60)
            out.append(f"| {stage} | {m} min {s:02d} s |")
        if build.get("machine"):
            out.append("")
            out.append(f"Measured on {build['machine']}. " + " ".join(build.get("notes", [])))
    return "\n".join(out)


def read_before(verdicts: dict) -> str:
    """The rows read in an earlier round that are no longer in a sample, per sample, with their verdicts."""
    def counts(rows):
        n = {}
        for r in rows:
            n[r["verdict"]] = n.get(r["verdict"], 0) + 1
        return ", ".join(f"{n[v]} {v + 's' if v == 'false positive' and n[v] > 1 else v}"
                         for v in ("confirmed", "false positive", "uncertain") if n.get(v))
    parts = [f"{cat} {len(b['read_before'])} ({counts(b['read_before'])})"
             for cat, b in sorted(verdicts.get("categories", {}).items()) if b.get("read_before")]
    out = []
    if parts:
        out.append("Read in an earlier round and no longer in a sample, as a change of the rules took the row out of "
                   "the tier or out of the sample (kept in results/state/verdicts.json under \"read_before\"): "
                   + "; ".join(parts) + ".")
    h = verdicts.get("held_out", {})
    if h.get("read_before"):
        out.append(f"Read in an earlier held-out round of the {h['tier']} tier, drawn again with a new seed: "
                   f"{len(h['read_before'])} ({counts(h['read_before'])}).")
    return " ".join(out)


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def now_block(s: dict) -> list:
    """The fault tier as it is now: the rows of the sample that left it, and the confirmed ones still in it set
    against its size now (tools/state/sample.py, now). The rows a rule set apart and the rows the tools no
    longer report at all are counted each on its own: no rule took the second ones out."""
    w = s.get("now")
    if not w or w["rows_in_tier"] == s["n"]:
        return []
    gone = sum(w.get("gone", {}).values())
    moved = s["n"] - w["rows_in_tier"] - gone

    def name(k):
        verdict, kind = k.split(": ", 1)
        return verdict if kind == "-" else f"{verdict} ({kind})"

    def listed(counts):
        return ", ".join(f"{c} {name(k)}" for k, c in sorted(counts.items(), key=lambda kc: (-kc[1], kc[0])))
    what = listed(w["moved"])
    lost = (f"no longer among the findings, as the tools no longer report {'it' if gone == 1 else 'them'}: "
            f"{listed(w.get('gone', {}))}.")
    sh, ww, total, pop = w["shares"], w["weighted"], w["fault_total"], s["population_total"]

    def line(label, b):
        return (f"| {label} | {b['k']} | {fmt(b['estimate'])} ({fmt(b['estimate_low'])}-{fmt(b['estimate_high'])}) | "
                f"{pct(b['of_tier'])} ({pct(b['of_tier_low'])}-{pct(b['of_tier_high'])}) |")
    left = "; ".join(f"the {fmt(c)} that {RESULT_NAMES[k].replace('cites ', 'cite ', 1)}"
                     for k, c in ww["left_out"].items())
    if moved:
        intro = (f"Since the draw, rules that set more rows apart (the expired tier) have taken {moved} of the {s['n']} "
                 f"rows out of the fault tier: {what}; {w['confirmed_moved'] or 'none'} of them confirmed. "
                 + (f"{gone} more {'row is' if gone == 1 else 'rows are'} {lost} " if gone else "") +
                 f"Those rules were written from the readings of this sample, so the rows they took out are not "
                 f"independent of it ({pct(moved / s['n'])} of the sample), and the share among the {w['rows_in_tier']} rows left would flatter the "
                 f"result. The count is therefore estimated")
    else:
        intro = (f"Since the draw, {gone} of the {s['n']} rows {'is' if gone == 1 else 'are'} {lost} The count is "
                 f"estimated")
    return ["", f"{intro} over the {fmt(pop)} the sample was drawn from, from the confirmed rows still in "
                f"the fault tier, and set against the {fmt(total)} references the tier holds now. Rows that entered the "
                f"tier after the draw could not be drawn: they are in that total and not in the estimate, so the count "
                f"and the share are on the low side.", "",
            f"| Fault tier now | Rows | Implied (95% interval) | Share of the {fmt(total)} |", "|---|--:|--:|--:|",
            line("**confirmed**", sh["confirmed"]),
            line("of which in a rule still applied", sh["confirmed, rule still applied"]), "",
            f"Weighting each result by its own size gives {fmt(ww['confirmed'])} confirmed, "
            f"{fmt(ww['confirmed, rule still applied'])} of them in a rule still applied"
            + (f" ({left} drew no row and are left out)." if left else ".")]


def sample_block() -> str:
    """The sample read against the text in force: verdicts, shares with their Wilson 95% intervals, and
    the count each share implies over the population the sample was drawn from."""
    s = json.load(open(os.path.join(RESULTS, "sample.json"), encoding="utf-8"))
    pop, n, sh = s["population_total"], s["n"], s["shares"]

    def line(label, b):
        return (f"| {label} | {b['k']} | {pct(b['share'])} ({pct(b['low'])}-{pct(b['high'])}) | "
                f"{fmt(b['estimate'])} ({fmt(b['estimate_low'])}-{fmt(b['estimate_high'])}) |")

    def bare(label, k):
        p, lo, hi = S.wilson(k, n)
        return (f"| {label} | {k} | {pct(p)} ({pct(lo)}-{pct(hi)}) | "
                f"{fmt(round(p * pop))} ({fmt(round(lo * pop))}-{fmt(round(hi * pop))}) |")

    v = s["verdicts"]
    fp, spent = sh["false positive"], sh["false positive, spent rule"]
    out = [f"Sample: {n} of the {fmt(pop)} references of the fault tier at commit {s['drawn_at']}, seed {s['seed']}, "
           f"read against Normattiva's text in force on {s['read_on']}.", "",
           f"| Verdict | Rows | Share (95% interval) | Implied over the {fmt(pop)} |", "|---|--:|--:|--:|",
           line("**confirmed**", sh["confirmed"]),
           line("of which in a rule still applied", sh["confirmed, rule still applied"]),
           line("of which in a rule overtaken in practice", sh["confirmed, rule overtaken in practice"]),
           line("false positive", fp),
           line("of which a spent rule", spent),
           bare("of which for another reason", fp["k"] - spent["k"])]
    for verdict in ("doubtful", "saved by a clause", "superseded", "not verifiable"):
        out.append(bare(verdict, v[verdict]))
    w = s["weighted"]
    left = "; ".join(f"the {fmt(c)} that {RESULT_NAMES[k].replace('cites ', 'cite ', 1)}"
                     for k, c in w["left_out"].items())
    out += ["", f"The rows are shared among the results in proportion to their size, rounded. Weighting each result by "
                f"its own size instead gives {fmt(w['confirmed'])} confirmed, {fmt(w['confirmed, rule still applied'])} "
                f"of them in a rule still applied" + (f" ({left} drew no row and are left out)." if left else ".")]
    out += now_block(s)
    m = sh["mechanical checks hold"]
    out += ["", f"The checks the tools make (the citing words in force, the cited provision repealed or absent, no "
                f"redirect clause, the reference read right and not an enacting formula or a description) hold in "
                f"{m['k']} of {n} rows ({pct(m['share'])}, {pct(m['low'])}-{pct(m['high'])}).", "",
            "| Why a false positive | Rows |", "|---|--:|"]
    for p in ("one-off", "deadline", "closed class", "past years"):
        out.append(f"| spent: {p} | {s['patterns'][p]} |")
    for kind in ("enacting formula", "descriptive", "misread", "delegation exercised", "not repealed"):
        c = s["kinds"].get(f"false positive: {kind}", 0)
        if c:
            out.append(f"| {kind} | {c} |")
    out += ["", "| Result | Read | Confirmed |", "|---|--:|--:|"]
    for res in ORDER:
        b = s["by_result"].get(res)
        if b:
            out.append(f"| {RESULT_NAMES[res]} | {b['read']} | {b['confirmed']} |")
    out += ["", "| Citing act made | Read | Confirmed | Share (95% interval) |", "|---|--:|--:|--:|"]
    for era, b in s["by_era"].items():
        out.append(f"| {era} | {b['read']} | {b['confirmed']} | {pct(b['share'])} ({pct(b['low'])}-{pct(b['high'])}) |")
    return "\n".join(out)


def write() -> None:
    doc = open(DOC, encoding="utf-8").read()
    a, b = doc.index(START) + len(START), doc.index(END)
    doc = doc[:a] + "\n" + block() + "\n" + doc[b:]
    if SAMPLE_START in doc and os.path.exists(os.path.join(RESULTS, "sample.json")):
        a, b = doc.index(SAMPLE_START) + len(SAMPLE_START), doc.index(SAMPLE_END)
        doc = doc[:a] + "\n" + sample_block() + "\n" + doc[b:]
    with open(DOC, "w", encoding="utf-8") as f:
        f.write(doc)


if __name__ == "__main__":
    if "--write" in sys.argv:
        write()
    else:
        print(block())
